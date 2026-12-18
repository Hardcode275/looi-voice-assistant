"""Punto de entrada principal del asistente de voz tipo LOOI con sesiones por usuario."""

import argparse
import asyncio
import base64
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import socket
import threading
import time
from typing import Any, Optional
import uuid
import webbrowser
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import uvicorn
from fastapi import WebSocket

from audio import SpeechRecognizer, TextToSpeechPlayer, is_local_audio_available
from config import Settings
from face import FaceHub, create_app
from llm import GeminiAssistant
from storage import UserRecord, UserStore


_SPANISH_DAYS = (
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
)
_SPANISH_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def _format_user_time(
    tz_name: str = "",
    utc_offset_minutes: Optional[int] = None,
) -> str:
    """Devuelve fecha y hora legible en la zona horaria real del usuario."""
    now_local: Optional[datetime] = None
    tz_label = tz_name.strip()

    if tz_label:
        try:
            now_local = datetime.now(ZoneInfo(tz_label))
        except (ZoneInfoNotFoundError, ValueError):
            now_local = None

    if now_local is None and utc_offset_minutes is not None:
        # JS getTimezoneOffset() devuelve minutos al oeste de UTC (ej. UTC-6 => +360)
        offset = timedelta(minutes=-int(utc_offset_minutes))
        now_local = datetime.now(timezone(offset))
        if not tz_label:
            hours, mins = divmod(abs(int(utc_offset_minutes)), 60)
            sign = "-" if int(utc_offset_minutes) >= 0 else "+"
            tz_label = f"UTC{sign}{hours:02d}:{mins:02d}"

    if now_local is None:
        now_local = datetime.now().astimezone()
        if not tz_label:
            tz_label = now_local.tzname() or "hora local"

    day_name = _SPANISH_DAYS[now_local.weekday()]
    month_name = _SPANISH_MONTHS[now_local.month - 1]
    hour_12 = now_local.hour % 12 or 12
    period = "a. m." if now_local.hour < 12 else "p. m."
    return (
        f"{day_name} {now_local.day} de {month_name} de {now_local.year}, "
        f"{hour_12}:{now_local.minute:02d} {period} ({now_local.strftime('%H:%M')}, {tz_label})"
    )


def _get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


@dataclass
class UserVoiceSession:
    """Estado aislado de conversación, TTS y tarea activa para un usuario."""

    user: UserRecord
    llm: GeminiAssistant
    tts: TextToSpeechPlayer
    active_task: Optional[asyncio.Task[None]] = None
    stop_event: threading.Event = field(default_factory=threading.Event)
    last_level_sent: float = 0.0


class AssistantOrchestrator:
    """Coordina sesiones aisladas Escuchar -> Pensar (Gemini) -> Hablar (TTS) por usuario."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        if settings.audio_mode == "browser":
            self.audio_mode = "browser"
        elif settings.audio_mode == "local":
            self.audio_mode = "local"
        else:
            self.audio_mode = "local" if is_local_audio_available() else "browser"

        self.store = UserStore(
            db_path=settings.db_path,
            default_voice=settings.gemini_tts_voice,
        )
        self.hub = FaceHub(audio_mode=self.audio_mode)
        self.stt = SpeechRecognizer(
            language=settings.stt_language,
            sample_rate=settings.sample_rate,
            silence_threshold=settings.silence_threshold,
            silence_duration=settings.silence_duration,
            max_record_seconds=settings.max_record_seconds,
        )
        self._sessions: dict[int, UserVoiceSession] = {}
        self._local_audio_lock = asyncio.Lock()

    def _get_or_create_session(self, user: UserRecord) -> UserVoiceSession:
        session = self._sessions.get(user.id)
        if session is None:
            history = self.store.get_recent_messages(user.id, limit=24)
            llm = GeminiAssistant(
                api_key=self.settings.gemini_api_key,
                model=self.settings.gemini_model,
                system_instruction=self.settings.system_instruction,
                display_name=user.display_name,
                custom_notes=user.custom_notes,
                initial_messages=history,
            )
            tts = TextToSpeechPlayer(
                voice=self.settings.tts_voice,
                provider=self.settings.tts_provider,
                gemini_api_key=self.settings.gemini_api_key,
                gemini_tts_model=self.settings.gemini_tts_model,
                gemini_tts_voice=user.tts_voice or self.settings.gemini_tts_voice,
                gemini_tts_style=self.settings.gemini_tts_style,
            )
            session = UserVoiceSession(user=user, llm=llm, tts=tts)
            self._sessions[user.id] = session
        else:
            session.user = user
            session.llm.update_user_context(user.display_name, user.custom_notes)
            session.tts.gemini_tts_voice = user.tts_voice or self.settings.gemini_tts_voice
        return session

    async def on_profile_updated(self, user: UserRecord) -> None:
        session = self._sessions.get(user.id)
        if session is not None:
            session.user = user
            session.llm.update_user_context(user.display_name, user.custom_notes)
            session.tts.gemini_tts_voice = user.tts_voice or self.settings.gemini_tts_voice
        await self.hub.set_state(
            user.id,
            "idle",
            0.0,
            f"Perfil de {user.display_name} guardado",
        )

    async def on_history_cleared(self, user_id: int) -> None:
        session = self._sessions.get(user_id)
        if session is not None:
            session.llm.reset_conversation()
        await self.hub.set_state(
            user_id,
            "idle",
            0.0,
            "Conversación reiniciada. Pulsa Espacio para hablar",
        )

    def _make_level_callback(self, session: UserVoiceSession):
        user_id = session.user.id

        def _callback(level: float) -> None:
            now = time.monotonic()
            if now - session.last_level_sent < 0.035 and level > 0.0:
                return
            session.last_level_sent = now
            asyncio.create_task(self.hub.set_level(user_id, level))

        return _callback

    async def handle_action(
        self,
        user: UserRecord,
        payload: dict[str, Any],
        websocket: Optional[WebSocket] = None,
    ) -> None:
        """Procesa acciones enviadas por un usuario autenticado."""
        session = self._get_or_create_session(user)
        action = str(payload.get("action", "")).strip()

        if action == "toggle_listen":
            if self.audio_mode == "browser":
                return
            if session.active_task is not None and not session.active_task.done():
                if self.hub.get_state_name(user.id) == "listening":
                    session.stop_event.set()
                return

            session.stop_event.clear()
            session.active_task = asyncio.create_task(self._run_voice_turn(session))

        elif action == "browser_audio":
            if session.active_task is not None and not session.active_task.done():
                return
            pcm_b64 = str(payload.get("pcm_b64", ""))
            if not pcm_b64:
                return
            try:
                pcm_bytes = base64.b64decode(pcm_b64)
                sample_rate = int(payload.get("sample_rate", self.settings.sample_rate))
                tz_name = str(payload.get("timezone", "") or "").strip()
                raw_offset = payload.get("utc_offset_minutes")
                utc_offset = int(raw_offset) if raw_offset is not None else None
            except Exception:
                await self.hub.set_state(
                    user.id,
                    "idle",
                    0.0,
                    "No se pudo leer el audio enviado. Intenta de nuevo",
                )
                return
            session.active_task = asyncio.create_task(
                self._run_browser_voice_turn(
                    session,
                    pcm_bytes,
                    sample_rate,
                    websocket,
                    tz_name,
                    utc_offset,
                )
            )

        elif action == "speech_ended":
            if self.hub.get_state_name(user.id) == "speaking":
                await self.hub.set_state(
                    user.id,
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )

        elif action == "interrupt":
            if session.active_task is not None and not session.active_task.done():
                session.stop_event.set()
                if self.audio_mode == "browser":
                    session.active_task.cancel()
            if self.audio_mode == "browser":
                await self.hub.set_state(
                    user.id,
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )

        elif action == "reset":
            self.store.clear_messages(user.id)
            session.llm.reset_conversation()
            await self.hub.set_state(
                user.id,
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
        session: UserVoiceSession,
        pcm_bytes: bytes,
        sample_rate: int,
        websocket: Optional[WebSocket] = None,
        tz_name: str = "",
        utc_offset_minutes: Optional[int] = None,
    ) -> None:
        user = session.user
        try:
            await self.hub.set_state(user.id, "thinking", 0.0, "Transcribiendo...")
            user_text = await self.stt.transcribe_pcm(pcm_bytes, sample_rate)

            if not user_text.strip():
                await self.hub.set_state(
                    user.id,
                    "idle",
                    0.0,
                    "No te escuché bien. Pulsa Espacio para intentar de nuevo",
                )
                return

            print(f"\n[{user.username}]: {user_text}")
            await self.hub.set_state(user.id, "thinking", 0.0, "Pensando...")

            time_context = _format_user_time(tz_name, utc_offset_minutes)
            reply = await session.llm.ask(user_text, time_context=time_context)
            print(f"[Chuzy -> {user.username}]: {reply}")

            self.store.add_message(user.id, "user", user_text)
            self.store.add_message(user.id, "model", reply)

            audio_bytes, mime_type = await session.tts.synthesize(reply)
            if not audio_bytes:
                await self.hub.set_state(
                    user.id,
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )
                return

            await self.hub.set_state(user.id, "speaking", 0.0, "Hablando...")
            event_payload = {
                "type": "speak_audio",
                "turn_id": uuid.uuid4().hex,
                "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
                "mime_type": mime_type,
                "text": reply,
            }
            if websocket is not None:
                await self.hub.send_to(user.id, websocket, event_payload)
            else:
                await self.hub.broadcast_event(user.id, event_payload)
        except asyncio.CancelledError:
            await self.hub.set_state(
                user.id,
                "idle",
                0.0,
                "Pulsa Espacio o toca para hablar",
            )
        except Exception as exc:
            print(f"[Error {user.username}]: {exc}")
            await self.hub.set_state(
                user.id,
                "idle",
                0.0,
                self._format_hud_error(exc),
            )

    async def _run_voice_turn(self, session: UserVoiceSession) -> None:
        user = session.user
        level_cb = self._make_level_callback(session)
        try:
            async with self._local_audio_lock:
                await self.hub.set_state(
                    user.id,
                    "listening",
                    0.0,
                    "Escuchando... habla ahora (o Espacio para enviar)",
                )
                user_text = await self.stt.listen_and_transcribe(
                    stop_event=session.stop_event,
                    on_level=level_cb,
                )

                if not user_text.strip():
                    await self.hub.set_state(
                        user.id,
                        "idle",
                        0.0,
                        "No te escuché bien. Pulsa Espacio para intentar de nuevo",
                    )
                    return

                print(f"\n[{user.username}]: {user_text}")
                await self.hub.set_state(user.id, "thinking", 0.0, "Pensando...")

                reply = await session.llm.ask(user_text, time_context=_format_user_time())
                print(f"[Chuzy -> {user.username}]: {reply}")

                self.store.add_message(user.id, "user", user_text)
                self.store.add_message(user.id, "model", reply)

                session.stop_event.clear()
                await self.hub.set_state(user.id, "speaking", 0.0, "Hablando...")
                await session.tts.speak(
                    reply,
                    stop_event=session.stop_event,
                    on_level=level_cb,
                )

                await self.hub.set_state(
                    user.id,
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )
        except Exception as exc:
            print(f"[Error {user.username}]: {exc}")
            await self.hub.set_state(
                user.id,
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
    app = create_app(
        hub=orchestrator.hub,
        store=orchestrator.store,
        on_action=orchestrator.handle_action,
        on_profile_updated=orchestrator.on_profile_updated,
        on_history_cleared=orchestrator.on_history_cleared,
        google_client_id=settings.google_client_id,
        google_client_secret=settings.google_client_secret,
        public_base_url=settings.public_base_url,
    )

    local_url = f"http://127.0.0.1:{settings.port}"
    lan_url = f"http://{_get_local_ip()}:{settings.port}"

    print("=" * 56)
    print("  Chuzy — Asistente de Voz LOOI con Gemini")
    print(f"  Modo de audio   : {orchestrator.audio_mode}")
    print(f"  Base de datos   : {settings.db_path}")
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
