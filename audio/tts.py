"""Síntesis de voz con Gemini TTS (voz por defecto) o Edge TTS y lip-sync RMS."""

import asyncio
import io
import re
import threading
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
    """Convierte texto a voz (Gemini TTS por defecto) y lo reproduce con amplitud en vivo."""

    def __init__(
        self,
        voice: str = "es-MX-JorgeNeural",
        provider: str = "gemini",
        gemini_api_key: str = "",
        gemini_tts_model: str = "gemini-3.8-flash-tts",
        gemini_tts_voice: str = "Nova",
    ) -> None:
        self.voice = voice
        self.provider = provider
        self.gemini_tts_model = gemini_tts_model
        self.gemini_tts_voice = gemini_tts_voice
        self._genai_client = (
            genai.Client(
                api_key=gemini_api_key,
                http_options=types.HttpOptions(api_version="v1beta", timeout=20000),
            )
            if gemini_api_key
            else None
        )

    def _synthesize_gemini_sync(self, text: str) -> tuple[bytes, str]:
        if self._genai_client is None:
            raise RuntimeError("No hay cliente de Gemini configurado para TTS.")

        config_kwargs: dict[str, object] = {"response_modalities": ["AUDIO"]}
        if self.gemini_tts_voice:
            config_kwargs["speech_config"] = types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=self.gemini_tts_voice
                    )
                )
            )

        response = self._genai_client.models.generate_content(
            model=self.gemini_tts_model,
            contents=text,
            config=types.GenerateContentConfig(**config_kwargs),
        )

        if response.candidates:
            for part in response.candidates[0].content.parts or []:
                if part.inline_data and part.inline_data.data:
                    return part.inline_data.data, (part.inline_data.mime_type or "audio/wav")

        raise RuntimeError("Gemini TTS no devolvió datos de audio.")

    async def _synthesize_edge_mp3(self, text: str) -> bytes:
        communicate = edge_tts.Communicate(text=text, voice=self.voice)
        audio_buffer = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.extend(chunk["data"])
        return bytes(audio_buffer)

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

        # PCM lineal sin cabecera (p. ej. audio/L16;codec=pcm;rate=24000)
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

        frame_size = max(256, int(sample_rate * 0.04))  # 40 ms para lip-sync fluido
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

    async def synthesize(self, text: str) -> tuple[bytes, str]:
        """Sintetiza el texto y devuelve bytes listos para reproducir (WAV o MP3)."""
        if not text.strip():
            return b"", "audio/wav"

        audio_bytes = b""
        mime_type = "audio/wav"

        if self.provider == "gemini":
            try:
                audio_bytes, mime_type = await asyncio.to_thread(
                    self._synthesize_gemini_sync, text
                )
                label = self.gemini_tts_voice or "por defecto"
                print(f"[TTS] Gemini ({self.gemini_tts_model} / {label})")
            except Exception as exc:
                print(
                    f"[TTS] Gemini TTS no disponible ({exc}). "
                    f"Usando respaldo Edge TTS ({self.voice}).",
                    flush=True,
                )

        if not audio_bytes:
            audio_bytes = await self._synthesize_edge_mp3(text)
            mime_type = "audio/mpeg"

        mime_lower = mime_type.lower()
        if audio_bytes and "wav" not in mime_lower and "mpeg" not in mime_lower and "mp3" not in mime_lower:
            rate_match = re.search(r"rate=(\d+)", mime_lower)
            sample_rate = int(rate_match.group(1)) if rate_match else 24000
            audio_bytes = self._pcm_to_wav_bytes(audio_bytes, sample_rate)
            mime_type = "audio/wav"

        return audio_bytes, mime_type

    async def speak(
        self,
        text: str,
        stop_event: threading.Event,
        on_level: Optional[Callable[[float], None]] = None,
    ) -> None:
        """Sintetiza el texto con Gemini TTS (o Edge TTS) y lo reproduce localmente."""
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
