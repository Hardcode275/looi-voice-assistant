"""Punto de entrada principal del asistente de voz tipo LOOI."""

import argparse
import asyncio
import base64
import socket
import threading
import time
from typing import Any, Optional
import uuid
import webbrowser

import uvicorn
from fastapi import WebSocket

from audio import SpeechRecognizer, TextToSpeechPlayer, is_local_audio_available
from config import Settings
from face import FaceHub, create_app
from llm import GeminiAssistant


def _get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class AssistantOrchestrator:
    """Coordina el ciclo Escuchar -> Pensar (Gemini) -> Hablar (TTS) y el rostro."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        if settings.audio_mode == "browser":
            self.audio_mode = "browser"
        elif settings.audio_mode == "local":
            self.audio_mode = "local"
        else:
            self.audio_mode = "local" if is_local_audio_available() else "browser"

        self.hub = FaceHub(audio_mode=self.audio_mode)
        self.stt = SpeechRecognizer(
            language=settings.stt_language,
            sample_rate=settings.sample_rate,
            silence_threshold=settings.silence_threshold,
            silence_duration=settings.silence_duration,
            max_record_seconds=settings.max_record_seconds,
        )
        self.tts = TextToSpeechPlayer(
            voice=settings.tts_voice,
            provider=settings.tts_provider,
            gemini_api_key=settings.gemini_api_key,
            gemini_tts_model=settings.gemini_tts_model,
            gemini_tts_voice=settings.gemini_tts_voice,
        )
        self.llm = GeminiAssistant(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
            system_instruction=settings.system_instruction,
        )
        self._active_task: asyncio.Task[None] | None = None
        self._stop_event = threading.Event()
        self._last_level_sent = 0.0

    def _throttled_level_callback(self, level: float) -> None:
        now = time.monotonic()
        if now - self._last_level_sent < 0.035 and level > 0.0:
            return
        self._last_level_sent = now
        asyncio.create_task(self.hub.set_level(level))

    async def handle_action(
        self,
        payload: dict[str, Any],
        websocket: Optional[WebSocket] = None,
    ) -> None:
        """Procesa acciones enviadas desde la interfaz web (Espacio / clic / audio)."""
        action = str(payload.get("action", "")).strip()

        if action == "toggle_listen":
            if self.audio_mode == "browser":
                return
            if self._active_task is not None and not self._active_task.done():
                # Si ya está escuchando, permite detener manualmente la captura
                if self.hub.state == "listening":
                    self._stop_event.set()
                return

            self._stop_event.clear()
            self._active_task = asyncio.create_task(self._run_voice_turn())

        elif action == "browser_audio":
            if self._active_task is not None and not self._active_task.done():
                return
            pcm_b64 = str(payload.get("pcm_b64", ""))
            if not pcm_b64:
                return
            try:
                pcm_bytes = base64.b64decode(pcm_b64)
                sample_rate = int(payload.get("sample_rate", self.settings.sample_rate))
            except Exception:
                await self.hub.set_state(
                    "idle",
                    0.0,
                    "No se pudo leer el audio enviado. Intenta de nuevo",
                )
                return
            self._active_task = asyncio.create_task(
                self._run_browser_voice_turn(pcm_bytes, sample_rate, websocket)
            )

        elif action == "speech_ended":
            if self.hub.state == "speaking":
                await self.hub.set_state(
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )

        elif action == "interrupt":
            if self._active_task is not None and not self._active_task.done():
                self._stop_event.set()
                if self.audio_mode == "browser":
                    self._active_task.cancel()
            if self.audio_mode == "browser":
                await self.hub.set_state(
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )

        elif action == "reset":
            self.llm.reset_conversation()
            await self.hub.set_state(
                "idle",
                0.0,
                "Conversación reiniciada. Pulsa Espacio para hablar",
            )

    @staticmethod
    def _format_hud_error(exc: Exception) -> str:
        detail = str(exc).strip()
        if "503" in detail or "UNAVAILABLE" in detail:
            return "Gemini está saturado temporalmente (503). Intenta de nuevo"
        if "504" in detail or "DEADLINE_EXCEEDED" in detail:
            return "Gemini tardó demasiado (504). Intenta de nuevo"
        if not detail:
            return "Ocurrió un error. Revisa la consola y vuelve a intentar"
        return detail if len(detail) <= 95 else f"{detail[:92]}..."

    async def _run_browser_voice_turn(
        self,
        pcm_bytes: bytes,
        sample_rate: int,
        websocket: Optional[WebSocket] = None,
    ) -> None:
        try:
            await self.hub.set_state("thinking", 0.0, "Transcribiendo...")
            user_text = await self.stt.transcribe_pcm(pcm_bytes, sample_rate)

            if not user_text.strip():
                await self.hub.set_state(
                    "idle",
                    0.0,
                    "No te escuché bien. Pulsa Espacio para intentar de nuevo",
                )
                return

            print(f"\n[Tú]: {user_text}")
            await self.hub.set_state("thinking", 0.0, "Pensando...")

            reply = await self.llm.ask(user_text)
            print(f"[Lumi]: {reply}")

            audio_bytes, mime_type = await self.tts.synthesize(reply)
            if not audio_bytes:
                await self.hub.set_state(
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )
                return

            await self.hub.set_state("speaking", 0.0, "Hablando...")
            event_payload = {
                "type": "speak_audio",
                "turn_id": uuid.uuid4().hex,
                "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
                "mime_type": mime_type,
                "text": reply,
            }
            if websocket is not None:
                await self.hub.send_to(websocket, event_payload)
            else:
                await self.hub.broadcast_event(event_payload)
        except asyncio.CancelledError:
            await self.hub.set_state(
                "idle",
                0.0,
                "Pulsa Espacio o toca para hablar",
            )
        except Exception as exc:
            print(f"[Error]: {exc}")
            await self.hub.set_state(
                "idle",
                0.0,
                self._format_hud_error(exc),
            )

    async def _run_voice_turn(self) -> None:
        try:
            await self.hub.set_state(
                "listening",
                0.0,
                "Escuchando... habla ahora (o Espacio para enviar)",
            )
            user_text = await self.stt.listen_and_transcribe(
                stop_event=self._stop_event,
                on_level=self._throttled_level_callback,
            )

            if not user_text.strip():
                await self.hub.set_state(
                    "idle",
                    0.0,
                    "No te escuché bien. Pulsa Espacio para intentar de nuevo",
                )
                return

            print(f"\n[Tú]: {user_text}")
            await self.hub.set_state("thinking", 0.0, "Pensando...")

            reply = await self.llm.ask(user_text)
            print(f"[Lumi]: {reply}")

            self._stop_event.clear()
            await self.hub.set_state("speaking", 0.0, "Hablando...")
            await self.tts.speak(
                reply,
                stop_event=self._stop_event,
                on_level=self._throttled_level_callback,
            )

            await self.hub.set_state(
                "idle",
                0.0,
                "Pulsa Espacio o toca para hablar",
            )
        except Exception as exc:
            print(f"[Error]: {exc}")
            await self.hub.set_state(
                "idle",
                0.0,
                self._format_hud_error(exc),
            )


async def _open_browser_when_ready(url: str) -> None:
    await asyncio.sleep(1.0)
    webbrowser.open(url)


async def async_main(open_browser: bool) -> None:
    settings = Settings.from_env()
    orchestrator = AssistantOrchestrator(settings)
    app = create_app(orchestrator.hub, orchestrator.handle_action)

    local_url = f"http://127.0.0.1:{settings.port}"
    lan_url = f"http://{_get_local_ip()}:{settings.port}"

    print("=" * 56)
    print("  Lumi — Asistente de Voz LOOI con Gemini")
    print(f"  Modo de audio   : {orchestrator.audio_mode}")
    print(f"  PC (Windows 11) : {local_url}")
    print(f"  Red local/Móvil : {lan_url}")
    print("  Atajos          : [Espacio] Hablar | [F] Pantalla completa")
    print("=" * 56)

    if open_browser:
        asyncio.create_task(_open_browser_when_ready(local_url))

    config = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    await server.serve()


def main() -> None:
    parser = argparse.ArgumentParser(description="Asistente de voz LOOI con Gemini")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="No abrir el navegador automáticamente al iniciar.",
    )
    args = parser.parse_args()

    try:
        asyncio.run(async_main(open_browser=not args.no_browser))
    except KeyboardInterrupt:
        print("\nAsistente detenido.")


if __name__ == "__main__":
    main()
