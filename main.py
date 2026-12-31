"""Punto de entrada principal del asistente de voz tipo LOOI con sesiones individuales."""

import argparse
import asyncio
import base64
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import os
import socket
import threading
import time
import traceback
from typing import Any, Optional
import uuid
import webbrowser
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import uvicorn

from audio import SpeechRecognizer, TextToSpeechPlayer, is_local_audio_available
from audio.stt import matches_wake_word
from config import Settings
from face import FaceHub, create_app
from llm import (
    AssistantReply,
    GeminiAssistant,
    GeoLocation,
    detect_ip_location,
    fetch_live_weather,
    format_weather_reply,
    infer_location_from_timezone,
    resolve_city_coordinates,
    reverse_geocode_coords,
    try_local_route,
)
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


def _resolve_user_datetime(
    tz_name: str = "",
    utc_offset_minutes: Optional[int] = None,
) -> tuple[datetime, str]:
    """Devuelve datetime en la zona horaria del usuario y etiqueta legible."""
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

    return now_local, tz_label


def _format_user_time(
    tz_name: str = "",
    utc_offset_minutes: Optional[int] = None,
) -> str:
    """Devuelve fecha y hora legible en la zona horaria real del usuario."""
    now_local, tz_label = _resolve_user_datetime(tz_name, utc_offset_minutes)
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
class ClientVoiceSession:
    """Estado completamente aislado por cliente conectado y usuario autenticado."""

    client_id: str
    user: UserRecord
    llm: GeminiAssistant
    tts: TextToSpeechPlayer
    active_task: Optional[asyncio.Task[None]] = None
    greeting_task: Optional[asyncio.Task[None]] = None
    wake_task: Optional[asyncio.Task[None]] = None
    stop_event: threading.Event = field(default_factory=threading.Event)
    wake_stop_event: threading.Event = field(default_factory=threading.Event)
    wake_enabled: bool = True
    last_level_sent: float = 0.0
    greeted: bool = False
    timezone: str = ""
    location_lat: Optional[float] = None
    location_lon: Optional[float] = None
    location_name: str = ""


class AssistantOrchestrator:
    """Coordina sesiones individuales por cliente/usuario y memoria persistente en SQLite."""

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
            session_secret=settings.session_secret,
            database_url=settings.database_url,
        )
        self.hub = FaceHub(audio_mode=self.audio_mode)
        self.stt = SpeechRecognizer(
            language=settings.stt_language,
            sample_rate=settings.sample_rate,
            silence_threshold=settings.silence_threshold,
            silence_duration=settings.silence_duration,
            max_record_seconds=settings.max_record_seconds,
        )
        self._sessions: dict[str, ClientVoiceSession] = {}
        self._device_llms: dict[int, GeminiAssistant] = {}
        self._local_audio_lock = asyncio.Lock()

    def _create_user_llm(self, user: UserRecord, history: list[dict[str, str]]) -> GeminiAssistant:
        return GeminiAssistant(
            api_key=self.settings.gemini_api_key,
            model=self.settings.gemini_model,
            system_instruction=self.settings.system_instruction,
            display_name=user.display_name,
            custom_notes=user.custom_notes,
            initial_messages=history,
            max_output_tokens=self.settings.max_output_tokens,
            history_limit=self.settings.history_limit,
            llm_provider=self.settings.llm_provider,
            groq_api_key=self.settings.groq_api_key,
            groq_model=self.settings.groq_model,
            deepseek_api_key=self.settings.deepseek_api_key,
            deepseek_model=self.settings.deepseek_model,
            llm_api_key=self.settings.llm_api_key,
            llm_base_url=self.settings.llm_base_url,
            llm_model=self.settings.llm_model,
        )

    def _get_or_create_session(self, user: UserRecord, client_id: str) -> ClientVoiceSession:
        session = self._sessions.get(client_id)
        if session is None or session.user.id != user.id:
            history = self.store.get_recent_messages(user.id, limit=self.settings.history_limit)
            llm = self._create_user_llm(user, history)
            tts = TextToSpeechPlayer(
                voice=self.settings.tts_voice,
                provider=self.settings.tts_provider,
                gemini_api_key=self.settings.gemini_api_key,
                gemini_tts_model=self.settings.gemini_tts_model,
                gemini_tts_voice=user.tts_voice or self.settings.gemini_tts_voice,
                gemini_tts_style=self.settings.gemini_tts_style,
                allow_edge_fallback=self.settings.tts_allow_edge_fallback,
            )
            session = ClientVoiceSession(
                client_id=client_id,
                user=user,
                llm=llm,
                tts=tts,
                wake_enabled=self.settings.wake_word_enabled,
            )
            self._sessions[client_id] = session
        else:
            session.user = user
            session.llm.update_user_context(user.display_name, user.custom_notes)
            session.tts.gemini_tts_voice = user.tts_voice or self.settings.gemini_tts_voice
        return session

    async def on_client_disconnected(self, client_id: str) -> None:
        session = self._sessions.pop(client_id, None)
        if session is not None:
            session.stop_event.set()
            session.wake_stop_event.set()
            for task in (session.greeting_task, session.active_task, session.wake_task):
                if task is not None and not task.done():
                    task.cancel()

    def _start_local_wake_loop(self, session: ClientVoiceSession) -> None:
        if self.audio_mode != "local" or not session.wake_enabled:
            return
        if session.wake_task is not None and not session.wake_task.done():
            return
        session.wake_stop_event.clear()
        session.wake_task = asyncio.create_task(self._local_wake_loop(session))

    async def _stop_local_wake_loop(self, session: ClientVoiceSession) -> None:
        session.wake_stop_event.set()
        task = session.wake_task
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        session.wake_task = None

    async def _local_wake_loop(self, session: ClientVoiceSession) -> None:
        cid = session.client_id
        try:
            while session.wake_enabled and cid in self._sessions:
                if (
                    self.hub.get_state_name(cid) != "idle"
                    or (session.active_task is not None and not session.active_task.done())
                    or (session.greeting_task is not None and not session.greeting_task.done())
                    or self._local_audio_lock.locked()
                ):
                    await asyncio.sleep(0.25)
                    continue

                detected = False
                async with self._local_audio_lock:
                    if session.wake_stop_event.is_set() or self.hub.get_state_name(cid) != "idle":
                        await asyncio.sleep(0.15)
                        continue
                    detected = await self.stt.listen_once_for_wake_word(session.wake_stop_event)

                if detected and session.wake_enabled and cid in self._sessions:
                    session.stop_event.clear()
                    session.active_task = asyncio.create_task(self._run_voice_turn(session))
                    return
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            return

    @staticmethod
    def _cancel_task(task: Optional[asyncio.Task[None]]) -> None:
        if task is not None and not task.done():
            task.cancel()

    async def on_profile_updated(self, user: UserRecord) -> None:
        for cid in self.hub.get_user_client_ids(user.id):
            session = self._sessions.get(cid)
            if session is not None:
                session.user = user
                session.llm.update_user_context(user.display_name, user.custom_notes)
                session.tts.gemini_tts_voice = user.tts_voice or self.settings.gemini_tts_voice
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                f"Perfil de {user.display_name} guardado",
            )

    async def broadcast_productivity(self, user_id: int) -> None:
        """Sincroniza timer activo y conteo de tareas pendientes en todas las pestañas del usuario."""
        cids = self.hub.get_user_client_ids(user_id)
        if not cids:
            return
        payload = {
            "type": "productivity_sync",
            "active_timer": self.store.get_active_timer(user_id),
            "pending_tasks_count": self.store.count_pending_tasks(user_id),
        }
        for cid in cids:
            await self.hub.send_event(cid, payload)

    async def run_timer_watcher(self) -> None:
        """Vigila temporizadores/Pomodoro terminados y notifica por WebSocket y voz."""
        while True:
            try:
                await asyncio.sleep(1.5)
                expired_list = self.store.pop_newly_expired_timers()
                for item in expired_list:
                    user_id = int(item["user_id"])
                    label = str(item["label"] or "Pomodoro")
                    notice_text = f"Tiempo terminado. Finalizó tu sesión de {label}."
                    cids = self.hub.get_user_client_ids(user_id)
                    if not cids:
                        continue
                    pending_count = self.store.count_pending_tasks(user_id)
                    for cid in cids:
                        await self.hub.send_event(
                            cid,
                            {
                                "type": "timer_finished",
                                "timer": item,
                                "text": notice_text,
                                "active_timer": None,
                                "pending_tasks_count": pending_count,
                            },
                        )
                        session = self._sessions.get(cid)
                        if session is not None and self.hub.get_state_name(cid) == "idle":
                            try:
                                if self.audio_mode == "browser":
                                    audio_bytes, mime_type = await session.tts.synthesize(notice_text)
                                    if audio_bytes:
                                        if not session.tts.last_from_cache and session.tts.last_provider == "gemini":
                                            self.store.record_usage(user_id, tts_chars=len(notice_text))
                                        await self.hub.send_event(
                                            cid,
                                            {
                                                "type": "speak_audio",
                                                "turn_id": uuid.uuid4().hex,
                                                "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
                                                "mime_type": mime_type,
                                                "text": notice_text,
                                                "emotion": "happy",
                                            },
                                        )
                                elif not self._local_audio_lock.locked():
                                    level_cb = self._make_level_callback(session)
                                    async with self._local_audio_lock:
                                        await self.hub.set_state(cid, "speaking", 0.0, notice_text)
                                        await session.tts.speak(
                                            notice_text,
                                            stop_event=session.stop_event,
                                            on_level=level_cb,
                                        )
                                        await self.hub.set_state(
                                            cid,
                                            "idle",
                                            0.0,
                                            "Di 'Hola Chuzy' o pulsa Espacio para hablar",
                                        )
                            except Exception:
                                pass
            except asyncio.CancelledError:
                return
            except Exception as exc:
                print(f"[Timer Watcher aviso]: {exc}", flush=True)

    async def on_history_cleared(self, user_id: int) -> None:
        for cid in self.hub.get_user_client_ids(user_id):
            session = self._sessions.get(cid)
            if session is not None:
                session.llm.reset_conversation()
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                "Conversación reiniciada. Pulsa Espacio para hablar",
            )

    def _make_level_callback(self, session: ClientVoiceSession):
        client_id = session.client_id

        def _callback(level: float) -> None:
            now = time.monotonic()
            if now - session.last_level_sent < 0.035 and level > 0.0:
                return
            session.last_level_sent = now
            asyncio.create_task(self.hub.set_level(client_id, level))

        return _callback

    async def handle_action(
        self,
        user: UserRecord,
        client_id: str,
        payload: dict[str, Any],
    ) -> None:
        """Procesa acciones enviadas por un cliente autenticado."""
        session = self._get_or_create_session(user, client_id)
        action = str(payload.get("action", "")).strip()

        if action == "greet":
            if (
                session.greeted
                or (session.greeting_task is not None and not session.greeting_task.done())
                or (session.active_task is not None and not session.active_task.done())
            ):
                return
            session.greeted = True
            tz_name = str(payload.get("timezone", "") or "").strip()
            raw_offset = payload.get("utc_offset_minutes")
            try:
                utc_offset = int(raw_offset) if raw_offset is not None else None
            except (TypeError, ValueError):
                utc_offset = None
            self._capture_client_location_meta(session, payload, tz_name)
            session.stop_event.clear()
            session.greeting_task = asyncio.create_task(
                self._run_greeting_turn(session, tz_name, utc_offset)
            )

        elif action == "toggle_listen":
            if self.audio_mode == "browser":
                return
            self._cancel_task(session.greeting_task)
            await self._stop_local_wake_loop(session)
            if session.active_task is not None and not session.active_task.done():
                if self.hub.get_state_name(client_id) == "listening":
                    session.stop_event.set()
                return

            session.stop_event.clear()
            session.active_task = asyncio.create_task(self._run_voice_turn(session))

        elif action == "set_wake_word":
            enabled = bool(payload.get("enabled", True))
            session.wake_enabled = enabled
            if self.audio_mode == "local":
                if enabled:
                    self._start_local_wake_loop(session)
                else:
                    await self._stop_local_wake_loop(session)

        elif action == "wake_audio":
            if (
                self.hub.get_state_name(client_id) != "idle"
                or (session.active_task is not None and not session.active_task.done())
            ):
                return
            pcm_b64 = str(payload.get("pcm_b64", ""))
            if not pcm_b64:
                return
            try:
                pcm_bytes = base64.b64decode(pcm_b64)
                sample_rate = int(payload.get("sample_rate", self.settings.sample_rate))
            except Exception:
                return
            asyncio.create_task(self._check_browser_wake_audio(session, pcm_bytes, sample_rate))

        elif action == "browser_audio":
            # El usuario habló: cancelamos saludo o turno previo colgado para nunca quedar atrapados
            session.stop_event.set()
            self._cancel_task(session.greeting_task)
            if session.active_task is not None and not session.active_task.done():
                session.active_task.cancel()
            session.stop_event.clear()

            pcm_b64 = str(payload.get("pcm_b64", ""))
            if not pcm_b64:
                await self.hub.set_state(
                    client_id,
                    "idle",
                    0.0,
                    "No se recibió audio. Pulsa Espacio para intentar de nuevo",
                )
                return
            try:
                pcm_bytes = base64.b64decode(pcm_b64)
                sample_rate = int(payload.get("sample_rate", self.settings.sample_rate))
                tz_name = str(payload.get("timezone", "") or "").strip()
                raw_offset = payload.get("utc_offset_minutes")
                utc_offset = int(raw_offset) if raw_offset is not None else None
                self._capture_client_location_meta(session, payload, tz_name)
            except Exception:
                await self.hub.set_state(
                    client_id,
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
                    tz_name,
                    utc_offset,
                )
            )

        elif action == "speech_ended":
            if self.hub.get_state_name(client_id) == "speaking":
                await self.hub.set_state(
                    client_id,
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )

        elif action in ("interrupt", "stop_and_reset"):
            session.stop_event.set()
            self._cancel_task(session.greeting_task)
            await self._stop_local_wake_loop(session)
            if session.active_task is not None and not session.active_task.done():
                session.active_task.cancel()
            session.active_task = None
            session.greeting_task = None
            status_msg = (
                "Proceso detenido. Di 'Hola Chuzy' o pulsa Espacio"
                if action == "stop_and_reset"
                else "Di 'Hola Chuzy' o pulsa Espacio para hablar"
            )
            await self.hub.set_state(client_id, "idle", 0.0, status_msg)
            self._start_local_wake_loop(session)

        elif action == "reset":
            self.store.clear_messages(user.id)
            session.llm.reset_conversation()
            await self.hub.set_state(
                client_id,
                "idle",
                0.0,
                "Conversación reiniciada. Pulsa Espacio para hablar",
            )

    @staticmethod
    def _reply_expects_followup(text: str) -> bool:
        """Indica si Chuzy cerró su respuesta con una pregunta para mantener el micrófono abierto."""
        cleaned = (text or "").strip().rstrip('"\'”»)')
        if not cleaned:
            return False
        if cleaned.endswith("?"):
            return True
        last_clause = cleaned.split(".")[-1].split("!")[-1]
        return "?" in last_clause

    @staticmethod
    def _format_hud_error(exc: Exception) -> str:
        detail = str(exc).strip()
        if "402" in detail or "prepayment" in detail.lower():
            return "Créditos de IA agotados (402). Configura Groq/DeepSeek o recarga AI Studio"
        if "429" in detail or "RESOURCE_EXHAUSTED" in detail:
            return "Cuota temporal de IA alcanzada (429). Intenta en un momento"
        if "503" in detail or "UNAVAILABLE" in detail:
            return "El modelo está saturado temporalmente (503). Intenta de nuevo"
        if "504" in detail or "DEADLINE_EXCEEDED" in detail:
            return "El modelo tardó demasiado (504). Intenta de nuevo"
        if not detail:
            return "Ocurrió un error. Revisa la consola y vuelve a intentar"
        return detail if len(detail) <= 95 else f"{detail[:92]}..."

    async def _run_greeting_turn(
        self,
        session: ClientVoiceSession,
        tz_name: str = "",
        utc_offset_minutes: Optional[int] = None,
    ) -> None:
        user = session.user
        cid = session.client_id
        first_name = (user.display_name or user.username).split()[0]
        try:
            has_history = bool(self.store.get_recent_messages(user.id, limit=1))
            time_context = _format_user_time(tz_name, utc_offset_minutes)
            greeting = await session.llm.generate_greeting(
                is_returning=has_history,
                time_context=time_context,
            )
            print(f"[Chuzy saludo -> {user.username}]: {greeting}")

            try:
                if self.audio_mode == "browser":
                    audio_bytes, mime_type = await session.tts.synthesize(greeting)
                    if not session.tts.last_from_cache and audio_bytes and session.tts.last_provider == "gemini":
                        self.store.record_usage(user.id, tts_chars=len(greeting))
                    if audio_bytes:
                        await self.hub.set_state(cid, "speaking", 0.0, greeting)
                        await self.hub.send_event(
                            cid,
                            {
                                "type": "speak_audio",
                                "turn_id": uuid.uuid4().hex,
                                "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
                                "mime_type": mime_type,
                                "text": greeting,
                                "emotion": "happy",
                                "is_greeting": True,
                            },
                        )
                        return
                else:
                    level_cb = self._make_level_callback(session)
                    async with self._local_audio_lock:
                        await self.hub.set_state(cid, "speaking", 0.0, greeting)
                        await session.tts.speak(
                            greeting,
                            stop_event=session.stop_event,
                            on_level=level_cb,
                        )
                        if not session.tts.last_from_cache and greeting:
                            self.store.record_usage(user.id, tts_chars=len(greeting))
                        await self.hub.set_state(
                            cid,
                            "idle",
                            0.0,
                            f"Hola {first_name}, pulsa Espacio o toca para hablar",
                        )
                        return
            except Exception as tts_exc:
                print(f"[Saludo TTS aviso {user.username}]: {tts_exc}")

            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                f"{greeting} (Di 'Hola Chuzy' o pulsa Espacio)",
            )
        except asyncio.CancelledError:
            await self.hub.set_state(cid, "idle", 0.0, "Di 'Hola Chuzy' o pulsa Espacio")
        except Exception as exc:
            print(f"[Saludo aviso {user.username}]: {exc}")
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                f"Hola {first_name}, di 'Hola Chuzy' o pulsa Espacio",
            )
        finally:
            self._start_local_wake_loop(session)

    async def _check_browser_wake_audio(
        self,
        session: ClientVoiceSession,
        pcm_bytes: bytes,
        sample_rate: int,
    ) -> None:
        cid = session.client_id
        try:
            text = await asyncio.wait_for(
                self.stt.transcribe_pcm(pcm_bytes, sample_rate),
                timeout=6.0,
            )
            if text and matches_wake_word(text):
                print(f"[Wake Audio {session.user.username}] Detectado: {text}", flush=True)
                await self.hub.send_event(cid, {"type": "wake_detected", "transcript": text})
        except Exception:
            pass

    def _usage_summary(self, user_id: int) -> dict[str, Any]:
        return self.store.get_usage_summary(
            user_id=user_id,
            daily_limit=self.settings.daily_message_limit,
            price_input_per_1m=self.settings.price_input_per_1m,
            price_output_per_1m=self.settings.price_output_per_1m,
            price_tts_per_1m_chars=self.settings.price_tts_per_1m_chars,
        )

    async def _apply_productivity_action(
        self,
        user_id: int,
        action_dict: Optional[dict[str, Any]],
        local_action: Optional[str] = None,
    ) -> tuple[Optional[str], bool]:
        """Ejecuta acciones de tareas/hábitos/timers y devuelve (texto_respuesta, hubo_cambio)."""
        if local_action == "status_timer":
            t = self.store.get_active_timer(user_id)
            if t is None:
                return "No tienes ningún temporizador activo en este momento.", False
            rem = int(t["remaining_seconds"])
            mins, secs = divmod(rem, 60)
            label = str(t["label"]).lower()
            if mins > 0:
                return f"Quedan {mins} minutos y {secs} segundos de {label}.", False
            return f"Quedan {secs} segundos de {label}.", False

        if local_action == "list_tasks":
            pending = self.store.list_tasks(user_id, status="pending", limit=5)
            if not pending:
                return "No tienes tareas pendientes por ahora.", False
            names = ", ".join(t["title"] for t in pending[:3])
            extra = f" y {len(pending) - 3} más" if len(pending) > 3 else ""
            return f"Tienes {len(pending)} tareas pendientes: {names}{extra}.", False

        if local_action == "clear_completed_tasks":
            removed = self.store.clear_completed_tasks(user_id)
            if removed == 0:
                return "No había tareas completadas para limpiar.", False
            return f"Listo, limpié {removed} tareas completadas.", True

        if local_action == "list_habits":
            habits = self.store.list_habits(user_id)
            if not habits:
                return "Aún no tienes hábitos registrados.", False
            done_cnt = sum(1 for h in habits if h["done_today"])
            pending_h = [h["name"] for h in habits if not h["done_today"]]
            if not pending_h:
                return f"¡Excelente! Ya completaste tus {len(habits)} hábitos de hoy.", False
            return (
                f"Llevas {done_cnt} de {len(habits)} hábitos hoy. Te falta {', '.join(pending_h[:2])}.",
                False,
            )

        if not action_dict:
            return None, False

        tipo = str(action_dict.get("tipo", "none"))
        titulo = str(action_dict.get("titulo", "") or "").strip()
        minutos = int(action_dict.get("minutos", 25) or 25)
        mode = str(action_dict.get("mode", "focus") or "focus")

        if tipo == "add_task" and titulo:
            self.store.create_task(user_id, titulo)
            return None, True
        if tipo == "complete_task":
            done_task = self.store.complete_task_by_query(user_id, titulo)
            if done_task is not None:
                return None, True
            return None, False
        if tipo == "add_habit" and titulo:
            self.store.create_habit(user_id, titulo)
            return None, True
        if tipo == "check_habit":
            checked = self.store.checkin_habit_by_query(user_id, titulo)
            if checked is not None:
                return None, True
            return None, False
        if tipo == "start_timer":
            self.store.start_timer(user_id, minutos * 60, label=titulo or "Pomodoro", mode=mode)
            return None, True
        if tipo == "cancel_timer":
            cancelled = self.store.cancel_active_timer(user_id)
            return None, cancelled
        return None, False

    @staticmethod
    def _capture_client_location_meta(
        session: ClientVoiceSession,
        payload: dict[str, Any],
        tz_name: str,
    ) -> None:
        if tz_name:
            session.timezone = tz_name
        raw_lat = payload.get("location_lat")
        raw_lon = payload.get("location_lon")
        try:
            if raw_lat is not None and raw_lon is not None:
                lat_val = float(raw_lat)
                lon_val = float(raw_lon)
                if -90.0 <= lat_val <= 90.0 and -180.0 <= lon_val <= 180.0:
                    session.location_lat = round(lat_val, 5)
                    session.location_lon = round(lon_val, 5)
        except (TypeError, ValueError):
            pass

    async def _resolve_user_geo(
        self,
        user: UserRecord,
        explicit_city: str = "",
        tz_name: str = "",
        live_lat: Optional[float] = None,
        live_lon: Optional[float] = None,
        client_ip: str = "",
        session: Optional[ClientVoiceSession] = None,
    ) -> Optional[GeoLocation]:
        """Resuelve ubicación real por prioridad: ciudad pedida -> GPS -> perfil -> IP -> zona horaria."""
        if explicit_city:
            return await asyncio.to_thread(resolve_city_coordinates, explicit_city)

        eff_lat = live_lat if (live_lat is not None and live_lon is not None) else user.location_lat
        eff_lon = live_lon if (live_lat is not None and live_lon is not None) else user.location_lon
        if eff_lat is None or eff_lon is None:
            if session is not None and session.location_lat is not None and session.location_lon is not None:
                eff_lat = session.location_lat
                eff_lon = session.location_lon

        if eff_lat is not None and eff_lon is not None:
            label = user.location_name or (session.location_name if session else "")
            if not label:
                label = await asyncio.to_thread(reverse_geocode_coords, eff_lat, eff_lon)
                if session is not None:
                    session.location_name = label
            return GeoLocation(name=label or "tu ubicación", lat=eff_lat, lon=eff_lon, source="gps")

        if user.location_name:
            geo = await asyncio.to_thread(resolve_city_coordinates, user.location_name)
            if geo is not None:
                return geo

        geo_ip = await asyncio.to_thread(detect_ip_location, client_ip)
        if geo_ip is not None:
            return geo_ip

        eff_tz = tz_name or (session.timezone if session else "")
        if eff_tz:
            return await asyncio.to_thread(infer_location_from_timezone, eff_tz)
        return None

    async def _handle_weather_or_location_route(
        self,
        local_hit: Any,
        user: UserRecord,
        user_text: str,
        tz_name: str = "",
        live_lat: Optional[float] = None,
        live_lon: Optional[float] = None,
        client_ip: str = "",
        session: Optional[ClientVoiceSession] = None,
    ) -> tuple[str, str]:
        act = local_hit.action
        explicit_city = str((local_hit.accion or {}).get("titulo", "") or "").strip()

        if act == "set_location" and explicit_city:
            geo = await asyncio.to_thread(resolve_city_coordinates, explicit_city)
            if geo is None:
                return (
                    f"No encontré la ciudad {explicit_city}. Intenta decir el nombre con tu país o escríbela en Tu perfil.",
                    "oops",
                )
            updated = self.store.update_user_location(user.id, geo.name, geo.lat, geo.lon)
            if session is not None:
                session.user = updated
                session.location_name = geo.name
                session.location_lat = geo.lat
                session.location_lon = geo.lon
            await self.on_profile_updated(updated)
            return f"Perfecto, guardé tu ubicación en {geo.name}.", "confident"

        geo = await self._resolve_user_geo(
            user=user,
            explicit_city=explicit_city if act == "weather" else "",
            tz_name=tz_name,
            live_lat=live_lat,
            live_lon=live_lon,
            client_ip=client_ip,
            session=session,
        )

        if act == "get_location":
            if geo is None:
                return (
                    "Todavía no tengo tu ubicación exacta. Puedes activar Detectar en Tu perfil o decirme en qué ciudad vives.",
                    "curious",
                )
            return f"Según tengo registrado, estás en {geo.name}.", "happy"

        if geo is None:
            return (
                "Todavía no sé en qué ciudad estás. Dime en qué ciudad vives o toca Detectar ubicación en Tu perfil para darte el clima exacto.",
                "curious",
            )

        weather_data = await asyncio.to_thread(fetch_live_weather, geo.lat, geo.lon)
        if weather_data is None:
            return (
                f"Sé que estás en {geo.name}, pero no pude conectar con el servicio de clima ahora mismo.",
                "oops",
            )
        return format_weather_reply(geo.name, weather_data, user_text)

    async def process_text_turn(
        self,
        user: UserRecord,
        llm: GeminiAssistant,
        user_text: str,
        tz_name: str = "",
        utc_offset_minutes: Optional[int] = None,
        live_lat: Optional[float] = None,
        live_lon: Optional[float] = None,
        client_ip: str = "",
        session: Optional[ClientVoiceSession] = None,
    ) -> tuple[AssistantReply, dict[str, Any]]:
        """Ejecuta enrutador local sin costo -> límite diario -> Gemini LLM y registra uso."""
        now_dt, _ = _resolve_user_datetime(tz_name, utc_offset_minutes)
        local_hit = try_local_route(user_text, now_local=now_dt, display_name=user.display_name)
        if local_hit is not None:
            if local_hit.action in ("weather", "get_location", "set_location"):
                w_text, w_emo = await self._handle_weather_or_location_route(
                    local_hit=local_hit,
                    user=user,
                    user_text=user_text,
                    tz_name=tz_name,
                    live_lat=live_lat,
                    live_lon=live_lon,
                    client_ip=client_ip,
                    session=session,
                )
                self.store.record_usage(user.id, free_local_requests=1)
                reply = AssistantReply(
                    texto=w_text,
                    emocion=w_emo,
                    prompt_tokens=0,
                    completion_tokens=0,
                    source="local_router",
                    provider="local",
                    accion=local_hit.accion,
                )
                return reply, self._usage_summary(user.id)

            if local_hit.action == "reset":
                self.store.clear_messages(user.id)
                llm.reset_conversation()
            override_txt, changed = await self._apply_productivity_action(
                user.id, local_hit.accion, local_action=local_hit.action
            )
            if changed:
                await self.broadcast_productivity(user.id)
            self.store.record_usage(user.id, free_local_requests=1)
            reply = AssistantReply(
                texto=override_txt or local_hit.texto,
                emocion=local_hit.emocion,
                prompt_tokens=0,
                completion_tokens=0,
                source="local_router",
                provider="local",
                accion=local_hit.accion,
            )
            return reply, self._usage_summary(user.id)

        used_today = self.store.get_today_llm_count(user.id)
        if used_today >= self.settings.daily_message_limit:
            reply = AssistantReply(
                texto=(
                    f"Has alcanzado tu límite diario de {self.settings.daily_message_limit} consultas. "
                    "Podrás seguir hablando conmigo mañana."
                ),
                emocion="neutral",
                prompt_tokens=0,
                completion_tokens=0,
                source="limit_reached",
            )
            return reply, self._usage_summary(user.id)

        time_context = _format_user_time(tz_name, utc_offset_minutes)
        loc_context = user.location_name or (session.location_name if session else "") or None
        if not loc_context:
            geo_hint = await self._resolve_user_geo(
                user=user,
                tz_name=tz_name,
                live_lat=live_lat,
                live_lon=live_lon,
                client_ip=client_ip,
                session=session,
            )
            if geo_hint is not None:
                loc_context = geo_hint.name
                if session is not None and not session.location_name:
                    session.location_name = geo_hint.name
                    session.location_lat = geo_hint.lat
                    session.location_lon = geo_hint.lon
        reply = await asyncio.wait_for(
            llm.ask(user_text, time_context=time_context, location_context=loc_context),
            timeout=18.0,
        )
        if reply.accion:
            _, changed = await self._apply_productivity_action(user.id, reply.accion)
            if changed:
                await self.broadcast_productivity(user.id)

        self.store.add_message(user.id, "user", user_text)
        self.store.add_message(user.id, "model", reply.texto)
        self.store.record_usage(
            user.id,
            llm_requests=1,
            prompt_tokens=reply.prompt_tokens,
            completion_tokens=reply.completion_tokens,
        )
        return reply, self._usage_summary(user.id)

    async def handle_device_chat(
        self,
        user: UserRecord,
        texto: str,
        tz_name: str = "",
        utc_offset_minutes: Optional[int] = None,
        location_lat: Optional[float] = None,
        location_lon: Optional[float] = None,
        client_ip: str = "",
    ) -> dict[str, Any]:
        """Endpoint REST liviano para hardware IoT (ESP32-S3 / Raspberry Pi)."""
        llm = self._device_llms.get(user.id)
        if llm is None:
            history = self.store.get_recent_messages(user.id, limit=self.settings.history_limit)
            llm = self._create_user_llm(user, history)
            self._device_llms[user.id] = llm
        else:
            llm.update_user_context(user.display_name, user.custom_notes)

        reply, usage = await self.process_text_turn(
            user,
            llm,
            texto,
            tz_name,
            utc_offset_minutes,
            live_lat=location_lat,
            live_lon=location_lon,
            client_ip=client_ip,
        )
        return {
            "texto": reply.texto,
            "emocion": reply.emocion,
            "source": "llm" if reply.source == "llm" else "local_router",
            "provider": reply.provider or reply.source,
            "usage": {
                "used_today": usage["used_today"],
                "limit_today": usage["limit_today"],
            },
        }

    async def _run_browser_voice_turn(
        self,
        session: ClientVoiceSession,
        pcm_bytes: bytes,
        sample_rate: int,
        tz_name: str = "",
        utc_offset_minutes: Optional[int] = None,
    ) -> None:
        user = session.user
        cid = session.client_id
        t_start = time.monotonic()
        try:
            await self.hub.set_state(cid, "thinking", 0.0, "Transcribiendo...")
            user_text = await asyncio.wait_for(
                self.stt.transcribe_pcm(pcm_bytes, sample_rate),
                timeout=14.0,
            )

            if not user_text.strip():
                await self.hub.set_state(
                    cid,
                    "idle",
                    0.0,
                    "No te escuché bien. Pulsa Espacio para intentar de nuevo",
                )
                return

            print(f"\n[{user.username}]: {user_text}", flush=True)
            await self.hub.set_state(cid, "thinking", 0.0, "Pensando...")

            reply_obj, usage = await self.process_text_turn(
                user,
                session.llm,
                user_text,
                tz_name,
                utc_offset_minutes,
                live_lat=session.location_lat,
                live_lon=session.location_lon,
                client_ip=self.hub.get_client_ip(cid),
                session=session,
            )
            print(
                f"[Chuzy ({reply_obj.source}/{reply_obj.emocion}) -> {user.username}]: {reply_obj.texto}",
                flush=True,
            )

            await self.hub.set_state(cid, "thinking", 0.0, "Generando voz...")
            audio_bytes, mime_type = await asyncio.wait_for(
                session.tts.synthesize(reply_obj.texto),
                timeout=28.0,
            )
            if not session.tts.last_from_cache and audio_bytes and session.tts.last_provider == "gemini":
                self.store.record_usage(user.id, tts_chars=len(reply_obj.texto))
                usage = self._usage_summary(user.id)

            if not audio_bytes:
                await self.hub.set_state(
                    cid,
                    "idle",
                    0.0,
                    "Pulsa Espacio o toca para hablar",
                )
                return

            print(
                f"[Turn OK {user.username}] total={time.monotonic()-t_start:.2f}s bytes={len(audio_bytes)}",
                flush=True,
            )
            await self.hub.set_state(cid, "speaking", 0.0, "Hablando...")
            await self.hub.send_event(
                cid,
                {
                    "type": "speak_audio",
                    "turn_id": uuid.uuid4().hex,
                    "audio_b64": base64.b64encode(audio_bytes).decode("ascii"),
                    "mime_type": mime_type,
                    "text": reply_obj.texto,
                    "user_text": user_text,
                    "emotion": reply_obj.emocion,
                    "source": reply_obj.source,
                    "provider": reply_obj.provider or reply_obj.source,
                    "tts_provider": session.tts.last_provider,
                    "expect_followup": self._reply_expects_followup(reply_obj.texto),
                    "usage": {
                        "used_today": usage["used_today"],
                        "limit_today": usage["limit_today"],
                    },
                },
            )
        except asyncio.TimeoutError:
            print(f"[Timeout {user.username}] after {time.monotonic()-t_start:.2f}s", flush=True)
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                "Tardó demasiado en responder. Pulsa Espacio o toca para hablar",
            )
        except asyncio.CancelledError:
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                "Pulsa Espacio o toca para hablar",
            )
        except Exception as exc:
            print(f"[Error {user.username}]: {exc}")
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                self._format_hud_error(exc),
            )

    async def _run_voice_turn(self, session: ClientVoiceSession) -> None:
        user = session.user
        cid = session.client_id
        level_cb = self._make_level_callback(session)
        try:
            async with self._local_audio_lock:
                for turn_idx in range(6):
                    is_followup = turn_idx > 0
                    listen_prompt = (
                        "Te escucho... responde a la pregunta"
                        if is_followup
                        else "Escuchando... habla ahora (o Espacio para enviar)"
                    )
                    await self.hub.set_state(
                        cid,
                        "listening",
                        0.0,
                        listen_prompt,
                    )
                    user_text = await self.stt.listen_and_transcribe(
                        stop_event=session.stop_event,
                        on_level=level_cb,
                        no_speech_timeout=8.5 if is_followup else 5.5,
                    )

                    if not user_text.strip():
                        await self.hub.set_state(
                            cid,
                            "idle",
                            0.0,
                            (
                                "Di 'Hola Chuzy' o pulsa Espacio para hablar"
                                if is_followup
                                else "No te escuché bien. Pulsa Espacio para intentar de nuevo"
                            ),
                        )
                        return

                    print(f"\n[{user.username}]: {user_text}")
                    await self.hub.set_state(cid, "thinking", 0.0, "Pensando...")

                    reply_obj, usage = await self.process_text_turn(
                        user,
                        session.llm,
                        user_text,
                        session=session,
                    )
                    prov_label = reply_obj.provider or reply_obj.source
                    print(
                        f"[Chuzy ({prov_label}/{reply_obj.emocion}) -> {user.username}]: {reply_obj.texto}"
                    )

                    await self.hub.send_event(
                        cid,
                        {
                            "type": "turn_meta",
                            "user_text": user_text,
                            "text": reply_obj.texto,
                            "emotion": reply_obj.emocion,
                            "source": reply_obj.source,
                            "provider": prov_label,
                            "tts_provider": self.settings.tts_provider,
                            "usage": {
                                "used_today": usage["used_today"],
                                "limit_today": usage["limit_today"],
                            },
                        },
                    )

                    session.stop_event.clear()
                    await self.hub.set_state(cid, "speaking", 0.0, "Hablando...")
                    await session.tts.speak(
                        reply_obj.texto,
                        stop_event=session.stop_event,
                        on_level=level_cb,
                    )
                    if not session.tts.last_from_cache and reply_obj.texto and session.tts.last_provider == "gemini":
                        self.store.record_usage(user.id, tts_chars=len(reply_obj.texto))

                    if (
                        not session.stop_event.is_set()
                        and self._reply_expects_followup(reply_obj.texto)
                        and turn_idx < 5
                    ):
                        session.stop_event.clear()
                        await asyncio.sleep(0.35)
                        if not session.stop_event.is_set():
                            continue

                    await self.hub.set_state(
                        cid,
                        "idle",
                        0.0,
                        "Di 'Hola Chuzy' o pulsa Espacio para hablar",
                    )
                    break
        except Exception as exc:
            print(f"[Error {user.username}]: {exc}")
            await self.hub.set_state(
                cid,
                "idle",
                0.0,
                self._format_hud_error(exc),
            )
        finally:
            self._start_local_wake_loop(session)


async def _open_browser_when_ready(url: str) -> None:
    await asyncio.sleep(1.0)
    webbrowser.open(url)


def _build_runtime():
    """Construye la configuración, orquestador y app FastAPI."""
    t0 = time.monotonic()
    print("[Boot] Cargando configuración y conectando almacenamiento...", flush=True)
    settings = Settings.from_env()
    orchestrator = AssistantOrchestrator(settings)
    fastapi_app = create_app(
        hub=orchestrator.hub,
        store=orchestrator.store,
        on_action=orchestrator.handle_action,
        on_client_disconnected=orchestrator.on_client_disconnected,
        on_profile_updated=orchestrator.on_profile_updated,
        on_history_cleared=orchestrator.on_history_cleared,
        on_device_chat=orchestrator.handle_device_chat,
        on_productivity_changed=orchestrator.broadcast_productivity,
        google_client_id=settings.google_client_id,
        google_client_secret=settings.google_client_secret,
        public_base_url=settings.public_base_url,
        session_secret=settings.session_secret,
        device_api_key=settings.device_api_key,
        usage_config={
            "daily_limit": settings.daily_message_limit,
            "price_input_per_1m": settings.price_input_per_1m,
            "price_output_per_1m": settings.price_output_per_1m,
            "price_tts_per_1m_chars": settings.price_tts_per_1m_chars,
        },
    )
    elapsed = time.monotonic() - t0
    db_desc = "PostgreSQL (Neon)" if orchestrator.store.backend == "postgres" else settings.db_path
    print(f"[Boot] Runtime inicializado en {elapsed:.2f}s (DB: {db_desc})", flush=True)
    return settings, orchestrator, fastapi_app


def _print_banner(settings: Settings, orchestrator: AssistantOrchestrator) -> str:
    local_url = f"http://127.0.0.1:{settings.port}"
    lan_url = f"http://{_get_local_ip()}:{settings.port}"
    db_desc = "PostgreSQL (Neon)" if orchestrator.store.backend == "postgres" else settings.db_path

    print("=" * 56, flush=True)
    print("  Chuzy — Asistente de Voz LOOI Optimizado", flush=True)
    print(f"  Proveedor IA/TTS: LLM={settings.llm_provider} | TTS={settings.tts_provider}", flush=True)
    print(f"  Modo de audio   : {orchestrator.audio_mode}", flush=True)
    print(f"  Base de datos   : {db_desc}", flush=True)
    print(f"  Límite diario   : {settings.daily_message_limit} msg/día | ctx={settings.history_limit} | max={settings.max_output_tokens} tok", flush=True)
    print(f"  Bind HTTP/WS    : {settings.host}:{settings.port}", flush=True)
    print(f"  PC (Windows 11) : {local_url}", flush=True)
    print(f"  Red local/Móvil : {lan_url}", flush=True)
    print("  Atajos          : [Espacio] Hablar | [F] Pantalla completa", flush=True)
    print("=" * 56, flush=True)
    return local_url


_asgi_runtime: Optional[tuple[Settings, AssistantOrchestrator, Any]] = None
_asgi_error: Optional[str] = None
_asgi_ready: Optional[asyncio.Event] = None
_asgi_init_task: Optional[asyncio.Task[None]] = None
_asgi_watcher: Optional[asyncio.Task[None]] = None


async def _send_raw_response(send: Any, status: int, body: bytes, content_type: str) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", content_type.encode("ascii")),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"cache-control", b"no-store"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


async def _init_runtime_worker() -> None:
    global _asgi_runtime, _asgi_error, _asgi_watcher
    try:
        runtime = await asyncio.to_thread(_build_runtime)
        _asgi_runtime = runtime
        settings, orchestrator, _ = runtime
        _print_banner(settings, orchestrator)
        _asgi_watcher = asyncio.create_task(orchestrator.run_timer_watcher())
    except Exception as exc:
        _asgi_error = f"{type(exc).__name__}: {exc}"
        print(f"[Boot ERROR] {_asgi_error}", flush=True)
        traceback.print_exc()
    finally:
        if _asgi_ready is not None:
            _asgi_ready.set()


async def _ensure_background_init() -> None:
    global _asgi_ready, _asgi_init_task
    if _asgi_ready is None:
        _asgi_ready = asyncio.Event()
    if _asgi_init_task is None:
        _asgi_init_task = asyncio.create_task(_init_runtime_worker())


async def app(scope: dict[str, Any], receive: Any, send: Any) -> None:
    """Entrypoint ASGI que abre el puerto al instante y termina de inicializar en segundo plano."""
    global _asgi_watcher, _asgi_init_task, _asgi_runtime
    scope_type = scope.get("type")
    if scope_type == "lifespan":
        while True:
            message = await receive()
            msg_type = message.get("type")
            if msg_type == "lifespan.startup":
                await _ensure_background_init()
                await send({"type": "lifespan.startup.complete"})
            elif msg_type == "lifespan.shutdown":
                if _asgi_init_task is not None and not _asgi_init_task.done():
                    _asgi_init_task.cancel()
                if _asgi_watcher is not None and not _asgi_watcher.done():
                    _asgi_watcher.cancel()
                if _asgi_runtime is not None:
                    _asgi_runtime[1].store.close()
                await send({"type": "lifespan.shutdown.complete"})
                return
        return

    if _asgi_runtime is None:
        if scope_type == "http" and scope.get("path") == "/health":
            if _asgi_error:
                payload = json.dumps({"status": "error", "detail": _asgi_error}).encode("utf-8")
                await _send_raw_response(send, 503, payload, "application/json")
            else:
                payload = json.dumps({"status": "starting"}).encode("utf-8")
                await _send_raw_response(send, 200, payload, "application/json")
            return

        await _ensure_background_init()
        if _asgi_ready is not None and not _asgi_ready.is_set():
            try:
                await asyncio.wait_for(_asgi_ready.wait(), timeout=25.0)
            except asyncio.TimeoutError:
                pass

    if _asgi_runtime is None:
        detail = _asgi_error or "Chuzy sigue iniciando, recarga en unos segundos."
        if scope_type == "http":
            payload = json.dumps({"status": "starting", "detail": detail}).encode("utf-8")
            await _send_raw_response(send, 503, payload, "application/json")
        elif scope_type == "websocket":
            await send({"type": "websocket.close", "code": 1011})
        return

    await _asgi_runtime[2](scope, receive, send)


async def async_main(open_browser: bool) -> None:
    settings = Settings.from_env()
    print(
        f"[Boot] Abriendo servidor HTTP/WS en {settings.host}:{settings.port} "
        f"(RENDER={os.getenv('RENDER', '')!r})...",
        flush=True,
    )

    if open_browser:
        asyncio.create_task(_open_browser_when_ready(f"http://127.0.0.1:{settings.port}"))

    log_level = (os.getenv("UVICORN_LOG_LEVEL", "info").strip().lower() or "info")
    config = uvicorn.Config(
        app,
        host=settings.host,
        port=settings.port,
        log_level=log_level,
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
