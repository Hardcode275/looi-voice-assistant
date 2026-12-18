"""Síntesis de voz fija con Gemini TTS (voz Nova) y lip-sync RMS."""

import asyncio
import base64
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
    """Convierte texto a voz usando exclusivamente Gemini TTS (Nova)."""

    def __init__(
        self,
        voice: str = "es-MX-JorgeNeural",
        provider: str = "gemini",
        gemini_api_key: str = "",
        gemini_tts_model: str = "gemini-3.8-flash-tts",
        gemini_tts_voice: str = "Orus",
        gemini_tts_style: str = "",
    ) -> None:
        self.voice = voice
        self.provider = provider
        self.gemini_tts_model = gemini_tts_model
        self.gemini_tts_voice = gemini_tts_voice
        self.gemini_tts_style = gemini_tts_style
        self._genai_client = (
            genai.Client(
                api_key=gemini_api_key,
                http_options=types.HttpOptions(api_version="v1beta", timeout=15000),
            )
            if gemini_api_key
            else None
        )

    FALLBACK_GEMINI_TTS_MODELS = (
        "gemini-3.8-flash-lite-tts",
        "gemini-3.1-flash-tts-preview",
        "gemini-2.5-flash-preview-tts",
    )

    def _synthesize_gemini_sync(self, text: str, model: Optional[str] = None) -> tuple[bytes, str]:
        if self._genai_client is None:
            raise RuntimeError("No hay cliente de Gemini configurado para TTS.")

        target_model = (model or self.gemini_tts_model).strip()
        voice_name = (self.gemini_tts_voice or "Orus").strip() or "Orus"

        # En gemini-3.8-flash-tts usamos Interactions API para aplicar speech_metadata.style
        if self.gemini_tts_style and target_model.startswith("gemini-3.8"):
            try:
                interaction = self._genai_client.interactions.create(
                    model=target_model,
                    input=[
                        {
                            "type": "user_input",
                            "content": [
                                {
                                    "type": "text",
                                    "text": text,
                                    "annotations": [
                                        {
                                            "type": "speech_metadata",
                                            "style": self.gemini_tts_style,
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                    response_format={"type": "audio"},
                    generation_config={"speech_config": [{"voice": voice_name}]},
                )
                output_audio = getattr(interaction, "output_audio", None)
                if output_audio and output_audio.data:
                    raw_data = output_audio.data
                    audio_bytes = (
                        base64.b64decode(raw_data)
                        if isinstance(raw_data, str)
                        else bytes(raw_data)
                    )
                    return audio_bytes, (getattr(output_audio, "mime_type", None) or "audio/wav")
            except Exception as exc:
                msg = str(exc)
                if any(t in msg for t in ("RESOURCE_EXHAUSTED", "429", "503", "UNAVAILABLE", "504", "DEADLINE_EXCEEDED")):
                    raise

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

    async def _synthesize_edge_mp3(self, text: str) -> bytes:
        communicate = edge_tts.Communicate(text=text, voice=self.voice)
        audio_buffer = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.extend(chunk["data"])
        return bytes(audio_buffer)

    async def synthesize(self, text: str) -> tuple[bytes, str]:
        """Sintetiza el texto con Gemini TTS (con respaldo automático si se agota la cuota)."""
        if not text.strip():
            return b"", "audio/wav"

        voice_name = (self.gemini_tts_voice or "Orus").strip() or "Orus"
        candidate_models: list[str] = []
        for m in (self.gemini_tts_model, *self.FALLBACK_GEMINI_TTS_MODELS):
            if m and m not in candidate_models:
                candidate_models.append(m)

        last_exc: Optional[Exception] = None
        audio_bytes = b""
        mime_type = "audio/wav"
        used_model = self.gemini_tts_model

        for idx, model_name in enumerate(candidate_models):
            attempts = 2 if idx == 0 else 1
            for attempt in range(attempts):
                try:
                    audio_bytes, mime_type = await asyncio.to_thread(
                        self._synthesize_gemini_sync, text, model_name
                    )
                    used_model = model_name
                    break
                except Exception as exc:
                    last_exc = exc
                    msg = str(exc)
                    is_transient_or_missing = any(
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
                    if attempt == 0 and any(
                        t in msg for t in ("503", "UNAVAILABLE", "504", "DEADLINE_EXCEEDED")
                    ):
                        await asyncio.sleep(0.7)
                    else:
                        break
            if audio_bytes:
                break

        if not audio_bytes:
            # Respaldo de emergencia con Edge TTS si todos los modelos Gemini TTS están saturados o sin cuota
            try:
                mp3_bytes = await asyncio.wait_for(self._synthesize_edge_mp3(text), timeout=12.0)
                if mp3_bytes:
                    print(f"[TTS] Respaldo Edge TTS ({self.voice})", flush=True)
                    return mp3_bytes, "audio/mpeg"
            except Exception:
                pass

            msg = str(last_exc or "")
            if "RESOURCE_EXHAUSTED" in msg or "429" in msg:
                raise RuntimeError(
                    f"Se alcanzó la cuota de Gemini TTS (voz {voice_name}). "
                    "Espera a que se renueve o revisa tu plan en Google AI Studio."
                ) from last_exc
            if "503" in msg or "UNAVAILABLE" in msg or "504" in msg or "DEADLINE_EXCEEDED" in msg:
                raise RuntimeError(
                    "Los servidores de voz de Gemini están saturados o tardaron demasiado (503/504). Intenta de nuevo."
                ) from last_exc
            if last_exc is not None:
                raise last_exc
            raise RuntimeError("Gemini TTS no devolvió datos de audio.")

        print(f"[TTS] Gemini ({used_model} / {voice_name})")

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
