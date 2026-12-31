"""Captura de micrófono con detección de silencio y transcripción a texto (STT)."""

import asyncio
from collections import deque
from difflib import SequenceMatcher
import re
import threading
from typing import Callable, Optional
import unicodedata

import numpy as np
import speech_recognition as sr

try:
    import sounddevice as sd
except (ImportError, OSError):
    sd = None


def is_local_audio_available() -> bool:
    """Indica si PortAudio/sounddevice está disponible para audio local."""
    return sd is not None


_WAKE_WORD_RE = re.compile(
    r"\b(?:hola\s+|oye\s+|hey\s+)?"
    r"(?:chuzy|chuzi|chusi|chusy|chussy|chuzzy|chuci|chuchi|chucky|chuki|choosy|choosey|chewy|juicy|sushi|suzy|susy|susi|chuy|chui|chus|tusi|tuzi|yusi|jusi)\b",
    re.IGNORECASE,
)


def matches_wake_word(text: str) -> bool:
    """Detecta variaciones fonéticas de 'hola chuzy' o 'chuzy'."""
    if not text:
        return False
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()
    if _WAKE_WORD_RE.search(ascii_text):
        return True

    words = re.findall(r"[a-z]+", ascii_text)
    for w in words:
        if len(w) >= 4 and (
            SequenceMatcher(None, w, "chuzy").ratio() >= 0.70
            or SequenceMatcher(None, w, "chusi").ratio() >= 0.72
            or SequenceMatcher(None, w, "choosy").ratio() >= 0.75
        ):
            return True
    return False


class SpeechRecognizer:
    """Graba voz desde el micrófono sin PyAudio y la transcribe a español."""

    def __init__(
        self,
        language: str = "es-MX",
        sample_rate: int = 16000,
        silence_threshold: float = 0.015,
        silence_duration: float = 1.25,
        max_record_seconds: float = 12.0,
    ) -> None:
        self.language = language
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.max_record_seconds = max_record_seconds
        self._recognizer = sr.Recognizer()

    def _record_until_silence(
        self,
        stop_event: threading.Event,
        on_level: Optional[Callable[[float], None]] = None,
        no_speech_timeout: float = 5.5,
    ) -> bytes:
        block_duration = 0.05  # 50 ms por bloque
        block_size = int(self.sample_rate * block_duration)
        max_blocks = int(self.max_record_seconds / block_duration)
        silence_blocks_limit = max(1, int(self.silence_duration / block_duration))
        pre_roll_blocks = int(0.4 / block_duration)

        pre_roll: deque[np.ndarray] = deque(maxlen=pre_roll_blocks)
        recorded_chunks: list[np.ndarray] = []
        speech_started = False
        silent_blocks = 0
        no_speech_blocks_limit = max(1, int(no_speech_timeout / block_duration))
        noise_floor = self.silence_threshold * 0.6
        speech_peak = 0.0

        if sd is None:
            raise RuntimeError("sounddevice/PortAudio no está disponible en este entorno.")

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=block_size,
        ) as stream:
            for block_idx in range(max_blocks):
                if stop_event.is_set():
                    break

                chunk, _overflowed = stream.read(block_size)
                mono = chunk[:, 0].copy()

                # Nivel RMS normalizado (0.0 a 1.0) para la animación de escucha
                float_chunk = mono.astype(np.float32) / 32768.0
                rms = float(np.sqrt(np.mean(np.square(float_chunk))))
                if on_level is not None:
                    on_level(min(1.0, rms * 8.0))

                if not speech_started:
                    pre_roll.append(mono)
                    if block_idx < 6:
                        noise_floor = noise_floor * 0.7 + rms * 0.3
                    else:
                        noise_floor = noise_floor * 0.94 + min(rms, noise_floor * 1.5) * 0.06
                    onset_threshold = max(self.silence_threshold, min(0.06, noise_floor * 2.2))

                    if rms >= onset_threshold and block_idx >= 3:
                        speech_started = True
                        speech_peak = rms
                        recorded_chunks.extend(pre_roll)
                        silent_blocks = 0
                    elif block_idx >= no_speech_blocks_limit:
                        break
                else:
                    recorded_chunks.append(mono)
                    if rms > speech_peak:
                        speech_peak = rms
                    end_threshold = max(
                        self.silence_threshold,
                        min(0.07, max(noise_floor * 2.1, speech_peak * 0.22)),
                    )
                    if rms < end_threshold:
                        silent_blocks += 1
                        if silent_blocks >= silence_blocks_limit:
                            break
                    else:
                        silent_blocks = 0

        if not recorded_chunks:
            return b""

        audio_array = np.concatenate(recorded_chunks)
        return audio_array.tobytes()

    async def transcribe_pcm(
        self,
        pcm_bytes: bytes,
        sample_rate: Optional[int] = None,
    ) -> str:
        """Transcribe audio PCM Int16 mono a texto en el idioma configurado."""
        if not pcm_bytes:
            return ""

        rate = sample_rate or self.sample_rate
        audio_data = sr.AudioData(pcm_bytes, rate, 2)

        def _transcribe() -> str:
            try:
                return self._recognizer.recognize_google(
                    audio_data, language=self.language
                )
            except sr.UnknownValueError:
                return ""
            except sr.RequestError as exc:
                raise RuntimeError(
                    f"Error en el servicio de reconocimiento de voz: {exc}"
                ) from exc

        try:
            return await asyncio.wait_for(asyncio.to_thread(_transcribe), timeout=15.0)
        except asyncio.TimeoutError as exc:
            raise RuntimeError(
                "El reconocimiento de voz tardó demasiado. Intenta hablar de nuevo."
            ) from exc

    async def listen_and_transcribe(
        self,
        stop_event: threading.Event,
        on_level: Optional[Callable[[float], None]] = None,
        no_speech_timeout: float = 5.5,
    ) -> str:
        """Graba voz hasta detectar silencio o parada manual y devuelve el texto."""
        loop = asyncio.get_running_loop()

        def safe_level(level: float) -> None:
            if on_level is not None:
                loop.call_soon_threadsafe(on_level, level)

        pcm_bytes = await asyncio.to_thread(
            self._record_until_silence,
            stop_event,
            safe_level if on_level is not None else None,
            no_speech_timeout,
        )

        return await self.transcribe_pcm(pcm_bytes, self.sample_rate)

    def _record_wake_phrase(self, stop_event: threading.Event) -> bytes:
        block_duration = 0.05
        block_size = int(self.sample_rate * block_duration)
        max_phrase_blocks = int(2.2 / block_duration)
        silence_blocks_limit = int(0.65 / block_duration)
        pre_roll_blocks = int(0.35 / block_duration)

        if sd is None:
            return b""

        pre_roll: deque[np.ndarray] = deque(maxlen=pre_roll_blocks)
        recorded_chunks: list[np.ndarray] = []
        speech_started = False
        silent_blocks = 0

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=block_size,
        ) as stream:
            while not stop_event.is_set():
                chunk, _ = stream.read(block_size)
                mono = chunk[:, 0].copy()
                float_chunk = mono.astype(np.float32) / 32768.0
                rms = float(np.sqrt(np.mean(np.square(float_chunk))))

                if not speech_started:
                    pre_roll.append(mono)
                    if rms >= self.silence_threshold:
                        speech_started = True
                        recorded_chunks.extend(pre_roll)
                        silent_blocks = 0
                else:
                    recorded_chunks.append(mono)
                    if len(recorded_chunks) >= max_phrase_blocks:
                        break
                    if rms < self.silence_threshold:
                        silent_blocks += 1
                        if silent_blocks >= silence_blocks_limit:
                            break
                    else:
                        silent_blocks = 0

        if not recorded_chunks:
            return b""
        return np.concatenate(recorded_chunks).tobytes()

    async def listen_once_for_wake_word(self, stop_event: threading.Event) -> bool:
        """Escucha en segundo plano hasta detectar 'hola chuzy' o 'chuzy'."""
        pcm_bytes = await asyncio.to_thread(self._record_wake_phrase, stop_event)
        if not pcm_bytes or stop_event.is_set():
            return False
        try:
            text = await asyncio.wait_for(
                self.transcribe_pcm(pcm_bytes, self.sample_rate),
                timeout=6.0,
            )
        except Exception:
            return False
        if matches_wake_word(text):
            print(f"[Wake Word] Detectado: {text}", flush=True)
            return True
        if text.strip():
            print(f"[Wake Word] Oído sin coincidencia: {text}", flush=True)
        return False
