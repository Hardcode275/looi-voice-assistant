"""Módulos de entrada (STT) y salida (TTS) de audio."""

from .stt import SpeechRecognizer
from .tts import TextToSpeechPlayer

__all__ = ["SpeechRecognizer", "TextToSpeechPlayer"]
