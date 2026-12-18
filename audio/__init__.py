"""Módulos de entrada (STT) y salida (TTS) de audio."""

from .stt import SpeechRecognizer, is_local_audio_available
from .tts import TextToSpeechPlayer

__all__ = ["SpeechRecognizer", "TextToSpeechPlayer", "is_local_audio_available"]
