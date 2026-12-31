"""Configuración centralizada del asistente de voz tipo LOOI."""

from dataclasses import dataclass
import hashlib
import os
from dotenv import load_dotenv

load_dotenv()


DEFAULT_SYSTEM_INSTRUCTION = (
    "Eres Chuzy, un asistente robótico personal amigable, claro y muy inteligente. "
    "Responde en español natural, cálido y directo en máximo 1 o 2 oraciones cortas para ser escuchadas en voz alta. "
    "No uses listas, viñetas, markdown, asteriscos ni emojis."
)

DEFAULT_GEMINI_TTS_STYLE = (
    "warm, friendly, natural, confident and firm Spanish voice, clear and approachable"
)


def _clean_env(name: str, default: str = "") -> str:
    raw = os.getenv(name, default).strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        raw = raw[1:-1].strip()
    return raw


@dataclass(frozen=True)
class Settings:
    """Parámetros de ejecución cargados desde variables de entorno."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    llm_provider: str = "auto"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-chat"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""
    history_limit: int = 8
    stt_language: str = "es-MX"
    tts_provider: str = "edge"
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
    database_url: str = ""
    max_output_tokens: int = 150
    daily_message_limit: int = 50
    price_input_per_1m: float = 0.075
    price_output_per_1m: float = 0.30
    price_tts_per_1m_chars: float = 4.00
    google_client_id: str = ""
    google_client_secret: str = ""
    public_base_url: str = ""
    session_secret: str = ""
    device_api_key: str = ""
    system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = _clean_env("GEMINI_API_KEY")
        groq_api_key = _clean_env("GROQ_API_KEY")
        deepseek_api_key = _clean_env("DEEPSEEK_API_KEY")
        llm_api_key = _clean_env("LLM_API_KEY")
        llm_base_url = _clean_env("LLM_BASE_URL").rstrip("/")
        if not any((api_key, groq_api_key, deepseek_api_key, llm_api_key)):
            raise RuntimeError(
                "No se encontró ninguna API key de IA (GEMINI_API_KEY, GROQ_API_KEY, DEEPSEEK_API_KEY o LLM_API_KEY). "
                "Configura al menos una en .env o en las variables de entorno."
            )

        google_client_id = _clean_env("GOOGLE_CLIENT_ID")
        google_client_secret = _clean_env("GOOGLE_CLIENT_SECRET")
        explicit_secret = _clean_env("CHUZY_SESSION_SECRET") or _clean_env("SESSION_SECRET")
        seed_material = api_key or groq_api_key or deepseek_api_key or llm_api_key
        derived_secret = (
            explicit_secret
            or hashlib.sha256(
                f"chuzy-session-v1:{seed_material}:{google_client_secret}".encode("utf-8")
            ).hexdigest()
        )

        host = _clean_env("HOST", "0.0.0.0") or "0.0.0.0"
        if os.getenv("RENDER", "").strip() and host not in ("0.0.0.0", "::"):
            print(
                f"[Config] En Render HOST='{host}' impediría detectar el puerto; usando '0.0.0.0'.",
                flush=True,
            )
            host = "0.0.0.0"

        raw_port = _clean_env("PORT", "8000") or "8000"
        try:
            port = int(raw_port)
        except ValueError:
            print(f"[Config] PORT inválido ({raw_port!r}); usando 8000.", flush=True)
            port = 8000

        llm_provider = (_clean_env("LLM_PROVIDER", "auto") or "auto").lower()
        if llm_provider not in ("auto", "gemini", "groq", "deepseek", "openai", "openai_compat"):
            llm_provider = "auto"

        tts_provider = (_clean_env("TTS_PROVIDER", "edge") or "edge").lower()
        if tts_provider not in ("edge", "gemini"):
            tts_provider = "edge"

        return cls(
            gemini_api_key=api_key,
            gemini_model=_clean_env("GEMINI_MODEL", "gemini-3.1-flash-lite") or "gemini-3.1-flash-lite",
            llm_provider=llm_provider,
            groq_api_key=groq_api_key,
            groq_model=_clean_env("GROQ_MODEL", "llama-3.3-70b-versatile") or "llama-3.3-70b-versatile",
            deepseek_api_key=deepseek_api_key,
            deepseek_model=_clean_env("DEEPSEEK_MODEL", "deepseek-chat") or "deepseek-chat",
            llm_api_key=llm_api_key,
            llm_base_url=llm_base_url,
            llm_model=_clean_env("LLM_MODEL"),
            history_limit=max(2, int((_clean_env("HISTORY_CONTEXT_LIMIT", "8") or "8"))),
            stt_language=_clean_env("STT_LANGUAGE", "es-MX") or "es-MX",
            tts_provider=tts_provider,
            gemini_tts_model=_clean_env("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview") or "gemini-3.1-flash-tts-preview",
            gemini_tts_voice=_clean_env("GEMINI_TTS_VOICE", "Orus") or "Orus",
            gemini_tts_style=_clean_env("GEMINI_TTS_STYLE", DEFAULT_GEMINI_TTS_STYLE),
            tts_voice=_clean_env("TTS_VOICE", "es-MX-JorgeNeural") or "es-MX-JorgeNeural",
            tts_allow_edge_fallback=_clean_env("TTS_ALLOW_EDGE_FALLBACK", "true").lower() not in ("0", "false", "no", "off"),
            host=host,
            port=port,
            audio_mode=(_clean_env("AUDIO_MODE", "auto") or "auto").lower(),
            wake_word_enabled=_clean_env("WAKE_WORD_ENABLED", "true").lower() not in ("0", "false", "no", "off"),
            db_path=(_clean_env("CHUZY_DB_PATH", "data/chuzy.db") or "data/chuzy.db"),
            database_url=_clean_env("DATABASE_URL"),
            max_output_tokens=max(50, int((_clean_env("MAX_OUTPUT_TOKENS", "150") or "150"))),
            daily_message_limit=max(1, int((_clean_env("DAILY_MESSAGE_LIMIT", "50") or "50"))),
            price_input_per_1m=max(0.0, float((_clean_env("PRICE_INPUT_PER_1M", "0.075") or "0.075"))),
            price_output_per_1m=max(0.0, float((_clean_env("PRICE_OUTPUT_PER_1M", "0.30") or "0.30"))),
            price_tts_per_1m_chars=max(0.0, float((_clean_env("PRICE_TTS_PER_1M_CHARS", "4.00") or "4.00"))),
            google_client_id=google_client_id,
            google_client_secret=google_client_secret,
            public_base_url=_clean_env("PUBLIC_BASE_URL").rstrip("/"),
            session_secret=derived_secret,
            device_api_key=_clean_env("DEVICE_API_KEY"),
        )
