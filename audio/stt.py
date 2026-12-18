"""Captura de micrófono con detección de silencio y transcripción a texto (STT)."""

import asyncio
from collections import deque
import threading
from typing import Callable, Optional

import numpy as np
import sounddevice as sd
import speech_recognition as sr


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

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=block_size,
        ) as stream:
            for _ in range(max_blocks):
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
                    if rms >= self.silence_threshold:
                        speech_started = True
                        recorded_chunks.extend(pre_roll)
                        silent_blocks = 0
                else:
                    recorded_chunks.append(mono)
                    if rms < self.silence_threshold:
                        silent_blocks += 1
                        if silent_blocks >= silence_blocks_limit:
                            break
                    else:
                        silent_blocks = 0

        if not recorded_chunks:
            return b""

        audio_array = np.concatenate(recorded_chunks)
        return audio_array.tobytes()

    async def listen_and_transcribe(
        self,
        stop_event: threading.Event,
        on_level: Optional[Callable[[float], None]] = None,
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
        )

        if not pcm_bytes:
            return ""

        audio_data = sr.AudioData(pcm_bytes, self.sample_rate, 2)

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

        return await asyncio.to_thread(_transcribe)
