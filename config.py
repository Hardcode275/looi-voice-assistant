"""Configuración centralizada del asistente de voz tipo LOOI."""

from dataclasses import dataclass
import hashlib
import os
from dotenv import load_dotenv

load_dotenv()


DEFAULT_SYSTEM_INSTRUCTION = (
    "Eres Chuzy, un asistente robótico personal amigable, claro, cercano y muy inteligente. "
    "Responde siempre en español con un tono cálido, seguro y natural. "
    "Tus respuestas se escucharán en voz alta, así que mantenlas breves (máximo 2 o 3 oraciones cortas). "
    "No uses listas con viñetas, encabezados, markdown, asteriscos ni emojis."
)

DEFAULT_GEMINI_TTS_STYLE = (
    "warm, friendly, natural, confident and firm Spanish voice, clear and approachable"
)


@dataclass(frozen=True)
class Settings:
    """Parámetros de ejecución cargados desde variables de entorno."""

    gemini_api_key: str
    gemini_model: str = "gemini-3.1-flash-lite"
    stt_language: str = "es-MX"
    tts_provider: str = "gemini"
    gemini_tts_model: str = "gemini-3.1-flash-tts-preview"
    gemini_tts_voice: str = "Orus"
    gemini_tts_style: str = DEFAULT_GEMINI_TTS_STYLE
    tts_voice: str = "es-MX-JorgeNeural"
    tts_allow_edge_fallback: bool = True
    sample_rate: int = 16000
    silence_threshold: float = 0.015
    silence_duration: float = 1.0
    max_record_seconds: float = 12.0
    host: str = "0.0.0.0"
    port: int = 8000
    audio_mode: str = "auto"
    wake_word_enabled: bool = True
    db_path: str = "data/chuzy.db"
    google_client_id: str = ""
    google_client_secret: str = ""
    public_base_url: str = ""
    session_secret: str = ""
    system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError(
                "No se encontró la variable de entorno GEMINI_API_KEY. "
                "Configúrala en PowerShell ($env:GEMINI_API_KEY='tu_clave') o en un archivo .env."
            )

        google_client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        google_client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
        explicit_secret = (
            os.getenv("CHUZY_SESSION_SECRET", "").strip()
            or os.getenv("SESSION_SECRET", "").strip()
        )
        derived_secret = (
            explicit_secret
            or hashlib.sha256(
                f"chuzy-session-v1:{api_key}:{google_client_secret}".encode("utf-8")
            ).hexdigest()
        )

        return cls(
            gemini_api_key=api_key,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip(),
            stt_language=os.getenv("STT_LANGUAGE", "es-MX").strip(),
            tts_provider="gemini",
            gemini_tts_model=os.getenv("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview").strip(),
            gemini_tts_voice=os.getenv("GEMINI_TTS_VOICE", "Orus").strip(),
            gemini_tts_style=os.getenv("GEMINI_TTS_STYLE", DEFAULT_GEMINI_TTS_STYLE).strip(),
            tts_voice=os.getenv("TTS_VOICE", "es-MX-JorgeNeural").strip(),
            tts_allow_edge_fallback=os.getenv("TTS_ALLOW_EDGE_FALLBACK", "true").strip().lower() not in ("0", "false", "no", "off"),
            host=(os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0"),
            port=int((os.getenv("PORT", "8000").strip() or "8000")),
            audio_mode=os.getenv("AUDIO_MODE", "auto").strip().lower(),
            wake_word_enabled=os.getenv("WAKE_WORD_ENABLED", "true").strip().lower() not in ("0", "false", "no", "off"),
            db_path=(os.getenv("CHUZY_DB_PATH", "data/chuzy.db").strip() or "data/chuzy.db"),
            google_client_id=google_client_id,
            google_client_secret=google_client_secret,
            public_base_url=os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/"),
            session_secret=derived_secret,
        )
