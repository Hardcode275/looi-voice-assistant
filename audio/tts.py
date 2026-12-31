"""Síntesis de voz consistente con Gemini TTS (voz fija por usuario) y lip-sync RMS."""

import asyncio
from collections import OrderedDict
import io
import re
import threading
import time
from typing import Callable, Optional
import wave

import edge_tts
from google import genai
from google.genai import types
import numpy as np

try:
    import sounddevice as sd
except (ImportError, OSError):
    sd = None

try:
    import soundfile as sf
except (ImportError, OSError):
    sf = None


class TextToSpeechPlayer:
    """Convierte texto a voz manteniendo una voz consistente y determinista en Gemini TTS."""

    FALLBACK_GEMINI_TTS_MODELS = (
        "gemini-3.1-flash-tts-preview",
        "gemini-2.5-flash-preview-tts",
        "gemini-3.8-flash-lite-tts",
        "gemini-3.8-flash-tts",
    )

    _EDGE_VOICE_MAP = {
        "Orus": "es-MX-JorgeNeural",
        "Charon": "es-ES-AlvaroNeural",
        "Kore": "es-MX-DaliaNeural",
        "Zephyr": "es-ES-ElviraNeural",
        "Nova": "es-MX-DaliaNeural",
    }

    _CACHE_MAX_ITEMS = 64
    _CACHE_MAX_TEXT_LEN = 140
    _shared_audio_cache: "OrderedDict[tuple[str, str], tuple[bytes, str]]" = OrderedDict()
    _cache_lock = threading.Lock()

    def __init__(
        self,
        voice: str = "es-MX-JorgeNeural",
        provider: str = "edge",
        gemini_api_key: str = "",
        gemini_tts_model: str = "gemini-3.1-flash-tts-preview",
        gemini_tts_voice: str = "Orus",
        gemini_tts_style: str = "",
        allow_edge_fallback: bool = True,
    ) -> None:
        self.voice = voice
        self.provider = (provider or "edge").strip().lower()
        self.gemini_tts_model = gemini_tts_model
        self._active_tts_model = gemini_tts_model
        self.gemini_tts_voice = gemini_tts_voice
        self.gemini_tts_style = gemini_tts_style
        self.allow_edge_fallback = allow_edge_fallback
        self.last_notice = ""
        self.last_from_cache = False
        self.last_provider = "edge" if self.provider == "edge" else "gemini"
        self._quota_fallback_until = 0.0
        self._genai_client = (
            genai.Client(
                api_key=gemini_api_key,
                http_options=types.HttpOptions(
                    api_version="v1beta",
                    timeout=18000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
            if gemini_api_key
            else None
        )

    def _synthesize_gemini_sync(self, text: str, model: Optional[str] = None) -> tuple[bytes, str]:
        if self._genai_client is None:
            raise RuntimeError("No hay cliente de Gemini configurado para TTS.")

        target_model = (model or self._active_tts_model or self.gemini_tts_model).strip()
        voice_name = (self.gemini_tts_voice or "Orus").strip() or "Orus"

        # Usamos generate_content con temperature=0.0 y seed=42 de forma uniforme
        # para evitar variaciones aleatorias de tono o cambios de timbre entre turnos.
        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            temperature=0.0,
            seed=42,
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=voice_name
                    )
                )
            ),
        )

        response = self._genai_client.models.generate_content(
            model=target_model,
            contents=text,
            config=config,
        )

        if response.candidates:
            for part in response.candidates[0].content.parts or []:
                if part.inline_data and part.inline_data.data:
                    return part.inline_data.data, (part.inline_data.mime_type or "audio/wav")

        raise RuntimeError("Gemini TTS no devolvió datos de audio.")

    @staticmethod
    def _pcm_to_wav_bytes(raw_bytes: bytes, sample_rate: int) -> bytes:
        """Envuelve PCM Int16 mono sin cabecera en un archivo WAV estándar."""
        bio = io.BytesIO()
        with wave.open(bio, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(raw_bytes)
        return bio.getvalue()

    @staticmethod
    def _decode_audio(raw_bytes: bytes, mime_type: str) -> tuple[np.ndarray, int]:
        mime_lower = mime_type.lower()
        if "wav" in mime_lower or "mpeg" in mime_lower or "mp3" in mime_lower:
            if sf is None:
                raise RuntimeError("soundfile no está disponible para decodificar audio local.")
            bio = io.BytesIO(raw_bytes)
            bio.name = "speech.mp3" if ("mpeg" in mime_lower or "mp3" in mime_lower) else "speech.wav"
            samples, sample_rate = sf.read(bio, dtype="float32", always_2d=True)
            return samples, int(sample_rate)

        rate_match = re.search(r"rate=(\d+)", mime_lower)
        sample_rate = int(rate_match.group(1)) if rate_match else 24000
        pcm = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        return pcm.reshape(-1, 1), sample_rate

    def _play_audio_bytes(
        self,
        raw_bytes: bytes,
        mime_type: str,
        stop_event: threading.Event,
        on_level: Optional[Callable[[float], None]] = None,
    ) -> None:
        if sd is None:
            raise RuntimeError("sounddevice/PortAudio no está disponible en este entorno.")

        samples, sample_rate = self._decode_audio(raw_bytes, mime_type)

        frame_size = max(256, int(sample_rate * 0.04))
        total_frames = len(samples)

        try:
            with sd.OutputStream(
                samplerate=sample_rate,
                channels=samples.shape[1],
                dtype="float32",
            ) as stream:
                for start in range(0, total_frames, frame_size):
                    if stop_event.is_set():
                        break

                    chunk = samples[start : start + frame_size]
                    rms = float(np.sqrt(np.mean(np.square(chunk))))
                    if on_level is not None:
                        on_level(min(1.0, rms * 5.0))

                    stream.write(chunk)
        finally:
            if on_level is not None:
                on_level(0.0)

    async def _synthesize_edge_mp3(self, text: str, voice_name: str) -> bytes:
        edge_voice = self._EDGE_VOICE_MAP.get(voice_name, self.voice) or "es-MX-JorgeNeural"
        communicate = edge_tts.Communicate(text=text, voice=edge_voice)
        audio_buffer = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.extend(chunk["data"])
        return bytes(audio_buffer)

    @staticmethod
    def _cache_key(voice_name: str, text: str) -> tuple[str, str]:
        normalized = re.sub(r"\s+", " ", text.strip().lower())
        return (voice_name, normalized)

    def _get_cached_audio(self, voice_name: str, text: str) -> Optional[tuple[bytes, str]]:
        if len(text.strip()) > self._CACHE_MAX_TEXT_LEN:
            return None
        key = self._cache_key(voice_name, text)
        with self._cache_lock:
            item = self._shared_audio_cache.get(key)
            if item is not None:
                self._shared_audio_cache.move_to_end(key)
            return item

    def _put_cached_audio(self, voice_name: str, text: str, audio_bytes: bytes, mime_type: str) -> None:
        if not audio_bytes or len(text.strip()) > self._CACHE_MAX_TEXT_LEN:
            return
        key = self._cache_key(voice_name, text)
        with self._cache_lock:
            self._shared_audio_cache[key] = (audio_bytes, mime_type)
            self._shared_audio_cache.move_to_end(key)
            while len(self._shared_audio_cache) > self._CACHE_MAX_ITEMS:
                self._shared_audio_cache.popitem(last=False)

    async def synthesize(self, text: str) -> tuple[bytes, str]:
        """Sintetiza el texto usando Edge TTS ($0) o Gemini TTS con caché en memoria."""
        self.last_notice = ""
        self.last_from_cache = False
        if not text.strip():
            return b"", "audio/wav"

        voice_name = (self.gemini_tts_voice or "Orus").strip() or "Orus"
        cache_key_voice = f"{self.provider}:{voice_name}"

        cached = self._get_cached_audio(cache_key_voice, text)
        if cached is not None:
            self.last_from_cache = True
            self.last_provider = "edge" if self.provider == "edge" else "gemini"
            return cached

        # Modo gratuito por defecto: Edge TTS ($0 por carácter) con voz consistente y caché
        if self.provider == "edge":
            try:
                mp3_bytes = await asyncio.wait_for(self._synthesize_edge_mp3(text, voice_name), timeout=12.0)
                if mp3_bytes:
                    self.last_provider = "edge"
                    print(f"[TTS] Edge ({voice_name})", flush=True)
                    self._put_cached_audio(cache_key_voice, text, mp3_bytes, "audio/mpeg")
                    return mp3_bytes, "audio/mpeg"
            except Exception as exc:
                if self._genai_client is None:
                    raise RuntimeError(f"Error en Edge TTS: {exc}") from exc
                print(f"[TTS] Edge TTS falló ({exc}); intentando respaldo Gemini TTS...", flush=True)

        # Si toda la cuota gratuita de Gemini TTS se agotó recientemente, evita alternar voces cada turno
        if self.allow_edge_fallback and time.monotonic() < self._quota_fallback_until:
            try:
                mp3_bytes = await asyncio.wait_for(self._synthesize_edge_mp3(text, voice_name), timeout=12.0)
                if mp3_bytes:
                    self.last_provider = "edge"
                    self.last_notice = "Cuota de Gemini TTS agotada; usando voz gratuita"
                    self._put_cached_audio(f"edge:{voice_name}", text, mp3_bytes, "audio/mpeg")
                    return mp3_bytes, "audio/mpeg"
            except Exception:
                pass

        candidate_models: list[str] = []
        for m in (self._active_tts_model, self.gemini_tts_model, *self.FALLBACK_GEMINI_TTS_MODELS):
            if m and m not in candidate_models:
                candidate_models.append(m)

        last_exc: Optional[Exception] = None
        audio_bytes = b""
        mime_type = "audio/wav"
        used_model = self._active_tts_model

        for model_name in candidate_models:
            # Reintenta 1 vez sobre el mismo modelo ante saturación/timeout antes de cambiar de modelo
            attempts = 2 if model_name == self._active_tts_model else 1
            for attempt in range(attempts):
                try:
                    audio_bytes, mime_type = await asyncio.wait_for(
                        asyncio.to_thread(self._synthesize_gemini_sync, text, model_name),
                        timeout=18.5,
                    )
                    used_model = model_name
                    self._active_tts_model = model_name
                    break
                except Exception as exc:
                    last_exc = exc
                    msg = str(exc)
                    is_quota = "RESOURCE_EXHAUSTED" in msg or "429" in msg
                    is_transient_or_missing = isinstance(exc, asyncio.TimeoutError) or any(
                        token in msg
                        for token in (
                            "RESOURCE_EXHAUSTED",
                            "429",
                            "NOT_FOUND",
                            "404",
                            "UNAVAILABLE",
                            "503",
                            "DEADLINE_EXCEEDED",
                            "504",
                            "INTERNAL",
                            "500",
                            "timed out",
                            "timeout",
                        )
                    )
                    if not is_transient_or_missing:
                        raise
                    if not is_quota and attempt + 1 < attempts:
                        await asyncio.sleep(0.45)
                        continue
                    break
            if audio_bytes:
                break

        if not audio_bytes:
            msg = str(last_exc or "")
            if self.allow_edge_fallback and (
                "RESOURCE_EXHAUSTED" in msg or "429" in msg or "402" in msg or "503" in msg or "UNAVAILABLE" in msg
            ):
                try:
                    mp3_bytes = await asyncio.wait_for(self._synthesize_edge_mp3(text, voice_name), timeout=12.0)
                    if mp3_bytes:
                        self._quota_fallback_until = time.monotonic() + 300.0
                        self.last_provider = "edge"
                        self.last_notice = "Cuota de voz Gemini en pausa; usando respaldo gratuito"
                        print(f"[TTS] Respaldo Edge TTS por cuota agotada ({voice_name})", flush=True)
                        return mp3_bytes, "audio/mpeg"
                except Exception:
                    pass

            if "RESOURCE_EXHAUSTED" in msg or "429" in msg or "402" in msg:
                raise RuntimeError(
                    f"Se alcanzó temporalmente la cuota de voz ({voice_name}). "
                    "Espera unos segundos o activa TTS_PROVIDER=edge."
                ) from last_exc
            if "503" in msg or "UNAVAILABLE" in msg or "504" in msg or "DEADLINE_EXCEEDED" in msg:
                raise RuntimeError(
                    "Los servidores de voz de Gemini están saturados temporalmente. Intenta de nuevo."
                ) from last_exc
            if last_exc is not None:
                raise last_exc
            raise RuntimeError("Gemini TTS no devolvió datos de audio.")

        self.last_provider = "gemini"
        print(f"[TTS] Gemini ({used_model} / {voice_name})", flush=True)

        mime_lower = mime_type.lower()
        if audio_bytes and "wav" not in mime_lower and "mpeg" not in mime_lower and "mp3" not in mime_lower:
            rate_match = re.search(r"rate=(\d+)", mime_lower)
            sample_rate = int(rate_match.group(1)) if rate_match else 24000
            audio_bytes = self._pcm_to_wav_bytes(audio_bytes, sample_rate)
            mime_type = "audio/wav"

        self._put_cached_audio(cache_key_voice, text, audio_bytes, mime_type)
        return audio_bytes, mime_type

    async def speak(
        self,
        text: str,
        stop_event: threading.Event,
        on_level: Optional[Callable[[float], None]] = None,
    ) -> None:
        """Sintetiza el texto con Gemini TTS y lo reproduce localmente."""
        if not text.strip() or stop_event.is_set():
            return

        audio_bytes, mime_type = await self.synthesize(text)
        if not audio_bytes or stop_event.is_set():
            return

        loop = asyncio.get_running_loop()

        def safe_level(level: float) -> None:
            if on_level is not None:
                loop.call_soon_threadsafe(on_level, level)

        await asyncio.to_thread(
            self._play_audio_bytes,
            audio_bytes,
            mime_type,
            stop_event,
            safe_level if on_level is not None else None,
        )
