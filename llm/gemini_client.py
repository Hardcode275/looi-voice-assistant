"""Integración con Gemini (`google-genai`), control de tokens, JSON con emoción y enrutador local."""

import asyncio
from dataclasses import dataclass
from datetime import datetime
import json
import re
from typing import Any, Optional
import unicodedata

from google import genai
from google.genai import types
import requests

ALLOWED_EMOTIONS = (
    "happy",
    "laugh",
    "neutral",
    "curious",
    "surprised",
    "shock",
    "shy",
    "complicit",
    "confident",
    "oops",
    "angry",
    "sad",
    "thinking",
    "love",
    "starry",
    "dizzy",
    "sleepy",
    "skeptical",
    "cool",
)
ALLOWED_ACTIONS = (
    "none",
    "add_task",
    "complete_task",
    "add_habit",
    "check_habit",
    "start_timer",
    "cancel_timer",
    "weather",
    "get_location",
    "set_location",
)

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


@dataclass(frozen=True)
class AssistantReply:
    """Respuesta estructurada del asistente con métricas reales/estimadas de consumo."""

    texto: str
    emocion: str = "neutral"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    source: str = "llm"
    provider: str = ""
    accion: Optional[dict[str, Any]] = None


@dataclass(frozen=True)
class LocalRouteResult:
    """Respuesta instantánea resuelta localmente sin gastar tokens de API."""

    texto: str
    emocion: str = "neutral"
    action: Optional[str] = None
    accion: Optional[dict[str, Any]] = None


def _clean_for_speech(text: str) -> str:
    """Elimina símbolos markdown para que el TTS suene completamente natural."""
    cleaned = re.sub(r"[*_`#>]+", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def _normalize_query(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text or "")
    ascii_only = "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", ascii_only)
    return re.sub(r"\s+", " ", cleaned).strip()


def _format_spoken_time(now_local: datetime) -> str:
    hour_12 = now_local.hour % 12 or 12
    minute = now_local.minute
    if now_local.hour < 12:
        period = "de la mañana"
    elif now_local.hour < 19:
        period = "de la tarde"
    else:
        period = "de la noche"
    verb = "Es la" if hour_12 == 1 else "Son las"
    if minute == 0:
        return f"{verb} {hour_12} en punto {period}."
    return f"{verb} {hour_12} y {minute:02d} {period}."


def _format_spoken_date(now_local: datetime) -> str:
    day_name = _SPANISH_DAYS[now_local.weekday()]
    month_name = _SPANISH_MONTHS[now_local.month - 1]
    return f"Hoy es {day_name} {now_local.day} de {month_name} de {now_local.year}."


def try_local_route(
    user_text: str,
    now_local: Optional[datetime] = None,
    display_name: str = "",
) -> Optional[LocalRouteResult]:
    """Resuelve consultas simples (hora, fecha, saludos, cierre, reinicio) con cero gasto de LLM."""
    q = _normalize_query(user_text)
    if not q:
        return None

    ref_now = now_local or datetime.now().astimezone()
    first_name = (display_name or "").strip().split()[0] if display_name.strip() else ""

    # Comandos simples de reinicio
    if q in (
        "reiniciar",
        "reinicia",
        "reiniciar conversacion",
        "reinicia la conversacion",
        "nueva conversacion",
        "borrar historial",
        "borra el historial",
        "empezar de nuevo",
        "reset",
    ):
        return LocalRouteResult(
            texto="Listo, reinicié nuestra conversación. ¿En qué te ayudo ahora?",
            emocion="happy",
            action="reset",
        )

    # Hora actual local
    if re.fullmatch(
        r"(?:chuzy\s+|oye\s+|hey\s+)?(?:que hora es|que horas son|dime la hora|me dices la hora|tienes la hora|cual es la hora|hora actual)(?:\s+por favor)?",
        q,
    ):
        return LocalRouteResult(texto=_format_spoken_time(ref_now), emocion="confident")

    # Fecha / día actual local
    if re.fullmatch(
        r"(?:chuzy\s+|oye\s+|hey\s+)?(?:que fecha es|que fecha es hoy|cual es la fecha|cual es la fecha de hoy|que dia es|que dia es hoy|a que estamos hoy|en que dia estamos|fecha actual)(?:\s+por favor)?",
        q,
    ):
        return LocalRouteResult(texto=_format_spoken_date(ref_now), emocion="curious")

    # Saludos cortos simples
    if q in (
        "hola",
        "hola chuzy",
        "oye chuzy",
        "hey chuzy",
        "chuzy",
        "buenos dias",
        "buenos dias chuzy",
        "buenas tardes",
        "buenas tardes chuzy",
        "buenas noches",
        "buenas noches chuzy",
    ):
        if "buenos dias" in q:
            saludo = "¡Buenos días!"
        elif "buenas tardes" in q:
            saludo = "¡Buenas tardes!"
        elif "buenas noches" in q:
            saludo = "¡Buenas noches!"
        else:
            saludo = f"¡Hola{', ' + first_name if first_name and q == 'hola' else ''}!"
        return LocalRouteResult(texto=f"{saludo} ¿En qué te ayudo?", emocion="laugh")

    # Agradecimientos
    if q in (
        "gracias",
        "muchas gracias",
        "mil gracias",
        "gracias chuzy",
        "te lo agradezco",
    ):
        return LocalRouteResult(
            texto="Con mucho gusto. Aquí sigo por si necesitas algo más.",
            emocion="shy",
        )

    # Despedidas
    if q in (
        "adios",
        "adios chuzy",
        "hasta luego",
        "nos vemos",
        "chao",
        "chau",
        "bye",
        "hasta pronto",
    ):
        return LocalRouteResult(
            texto="¡Hasta luego! Aquí estaré cuando me necesites.",
            emocion="sad",
        )

    # Pomodoro / Temporizador (0 tokens)
    m_pom = re.fullmatch(
        r"(?:chuzy\s+)?(?:(?:inicia|empieza|pon|arranca|activa)(?:\s+un|\s+el)?\s+)?"
        r"(?:pomodoro|modo concentracion|enfoque|temporizador|timer|descanso)"
        r"(?:\s+(?:de\s+)?(\d{1,3})\s*(?:min|minuto|minutos))?",
        q,
    )
    if m_pom:
        is_break = "descanso" in q
        default_mins = 5 if is_break else 25
        mins = int(m_pom.group(1)) if (m_pom and m_pom.group(1)) else default_mins
        mins = max(1, min(180, mins))
        label = "Descanso" if is_break else ("Enfoque" if ("pomodoro" in q or "concentracion" in q or "enfoque" in q) else "Temporizador")
        mode = "break" if is_break else ("focus" if label == "Enfoque" else "timer")
        return LocalRouteResult(
            texto=f"Listo, inicié {label.lower()} de {mins} minutos.",
            emocion="happy" if is_break else "confident",
            action="start_timer",
            accion={"tipo": "start_timer", "titulo": label, "mode": mode, "minutos": mins},
        )

    if q in (
        "cuanto falta",
        "cuanto falta del pomodoro",
        "cuanto queda del pomodoro",
        "cuanto falta del temporizador",
        "tiempo restante",
        "como va el pomodoro",
        "como va el temporizador",
    ):
        return LocalRouteResult(texto="", emocion="curious", action="status_timer")

    if q in (
        "cancela el temporizador",
        "cancela el pomodoro",
        "deten el pomodoro",
        "para el pomodoro",
        "cancela el timer",
        "quita el temporizador",
    ):
        return LocalRouteResult(
            texto="Temporizador cancelado.",
            emocion="oops",
            action="cancel_timer",
            accion={"tipo": "cancel_timer"},
        )

    # Tareas y hábitos rápidos (0 tokens)
    if q in (
        "que tareas tengo",
        "que tareas tengo pendientes",
        "cuales son mis tareas",
        "mis tareas",
        "mis pendientes",
        "pendientes de hoy",
    ):
        return LocalRouteResult(texto="", emocion="neutral", action="list_tasks")

    if q in (
        "limpia tareas completadas",
        "borra tareas completadas",
        "elimina tareas completadas",
    ):
        return LocalRouteResult(texto="", emocion="happy", action="clear_completed_tasks")

    if q in (
        "mis habitos",
        "mis habitos de hoy",
        "que habitos tengo",
        "como van mis habitos",
    ):
        return LocalRouteResult(texto="", emocion="neutral", action="list_habits")

    m_add_task = re.match(r"^(?:chuzy\s+)?(?:agrega|anade|anota|crea)\s+(?:la\s+|una\s+)?tarea\s+(.+)$", q)
    if m_add_task and m_add_task.group(1).strip():
        titulo = m_add_task.group(1).strip().capitalize()
        return LocalRouteResult(
            texto=f"Anoté la tarea: {titulo}.",
            emocion="happy",
            action="add_task",
            accion={"tipo": "add_task", "titulo": titulo},
        )

    # Guardar ubicación por voz (ej. "vivo en San Salvador", "estoy en Madrid")
    m_set_loc = re.match(
        r"^(?:chuzy\s+|oye\s+|hey\s+)?(?:yo\s+)?(?:vivo en|estoy en|me encuentro en|mi ubicacion es|mi ciudad es|cambia mi ubicacion a|guarda mi ubicacion en|actualiza mi ubicacion a)\s+(.+)$",
        q,
    )
    if m_set_loc:
        candidate_place = m_set_loc.group(1).strip()
        non_places = {
            "casa",
            "mi casa",
            "la casa",
            "trabajo",
            "el trabajo",
            "oficina",
            "la oficina",
            "clase",
            "clases",
            "la escuela",
            "escuela",
            "reunion",
            "cama",
            "la cama",
            "problemas",
            "silencio",
            "linea",
            "camino",
        }
        if (
            candidate_place
            and candidate_place not in non_places
            and not any(w in candidate_place for w in ("clima", "temperatura", "grados"))
            and len(candidate_place.split()) <= 6
        ):
            return LocalRouteResult(
                texto="",
                emocion="confident",
                action="set_location",
                accion={"tipo": "set_location", "titulo": candidate_place},
            )

    # Consultar ubicación actual
    if re.fullmatch(
        r"(?:chuzy\s+|oye\s+|hey\s+)?(?:donde estoy|donde estamos|en que ciudad estoy|en que pais estoy|cual es mi ubicacion|sabes donde estoy|sabes donde vivo|sabes mi ubicacion|mi ubicacion actual|mi ubicacion)(?:\s+por favor)?",
        q,
    ):
        return LocalRouteResult(texto="", emocion="curious", action="get_location")

    # Clima / temperatura en tiempo real (0 tokens de LLM)
    is_weather_q = (
        any(
            kw in q
            for kw in (
                "temperatura",
                "cuantos grados",
                "a cuantos grados",
                "que grados",
                "clima",
                "va a llover",
                "llovera",
                "esta lloviendo",
                "probabilidad de lluvia",
                "pronostico",
                "como esta el tiempo",
                "como esta hoy el tiempo",
                "que tiempo hace",
                "hace calor",
                "hace mucho calor",
                "hace frio",
                "hace mucho frio",
                "humedad",
            )
        )
        and "pomodoro" not in q
        and "temporizador" not in q
        and "cpu" not in q
        and "gpu" not in q
    )
    if is_weather_q:
        city_query = ""
        m_city = re.search(
            r"(?:temperatura|grados|clima|tiempo|llover|llovera|lluvia|lloviendo|calor|frio|pronostico|humedad)"
            r"(?:\s+(?:hace|hay|esta|hacia|sera|actual|hoy|ahora))*\s+en\s+([a-z0-9\s]+)$",
            q,
        )
        if m_city:
            raw_city = re.sub(
                r"\b(?:hoy|ahora|ahorita|actualmente|por favor|en este momento)\b",
                "",
                m_city.group(1),
            ).strip()
            if raw_city and raw_city not in ("mi ciudad", "mi ubicacion", "mi zona", "aqui", "este lugar"):
                city_query = raw_city
        return LocalRouteResult(
            texto="",
            emocion="happy",
            action="weather",
            accion={"tipo": "weather", "titulo": city_query} if city_query else None,
        )

    return None


def _normalize_action(raw_action: Any) -> Optional[dict[str, Any]]:
    if not isinstance(raw_action, dict):
        return None
    tipo = str(raw_action.get("tipo", "none") or "none").strip().lower()
    if tipo not in ALLOWED_ACTIONS or tipo == "none":
        return None
    out: dict[str, Any] = {"tipo": tipo}
    titulo = str(raw_action.get("titulo", "") or "").strip()[:140]
    if titulo:
        out["titulo"] = titulo
    if "minutos" in raw_action and raw_action["minutos"] is not None:
        try:
            out["minutos"] = max(1, min(180, int(raw_action["minutos"])))
        except (TypeError, ValueError):
            pass
    if "mode" in raw_action and raw_action["mode"] in ("focus", "break", "timer"):
        out["mode"] = raw_action["mode"]
    return out


def _parse_structured_reply(raw_text: str) -> tuple[str, str, Optional[dict[str, Any]]]:
    """Extrae texto limpio, emoción y acción opcional desde JSON."""
    raw = (raw_text or "").strip()
    if not raw:
        return "No pude generar una respuesta en este momento.", "neutral", None

    candidate = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
    try:
        obj = json.loads(candidate)
        if isinstance(obj, dict):
            texto = _clean_for_speech(str(obj.get("texto", "") or obj.get("text", "")))
            emocion = str(obj.get("emocion", "") or obj.get("emotion", "neutral")).strip().lower()
            if emocion not in ALLOWED_EMOTIONS:
                emocion = "neutral"
            accion = _normalize_action(obj.get("accion") or obj.get("action"))
            if texto:
                return texto, emocion, accion
    except Exception:
        pass

    # Respaldo si el límite de tokens cortó el JSON a mitad de la salida
    m_txt = re.search(r'"texto"\s*:\s*"((?:\\.|[^"\\])*)', candidate)
    m_emo = re.search(r'"emocion"\s*:\s*"([a-z]+)"', candidate, re.IGNORECASE)
    if m_txt:
        extracted = m_txt.group(1).replace('\\"', '"').replace("\\n", " ")
        texto = _clean_for_speech(extracted)
        emocion = m_emo.group(1).lower() if m_emo and m_emo.group(1).lower() in ALLOWED_EMOTIONS else "neutral"
        if texto:
            return texto, emocion, None

    return _clean_for_speech(candidate), "neutral", None


def _has_any_word(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{w}\b", text) for w in words)


def _infer_natural_emotion(user_text: str, reply_text: str, model_emotion: str) -> str:
    """Valida que la emoción sea coherente con el diálogo y evita gestos extremos fuera de lugar."""
    u = _normalize_query(user_text)
    r = _normalize_query(reply_text)
    combined = f"{u} {r}"

    # 1. Pistas fuertes por palabras completas (no subcadenas)
    cue_emotion: Optional[str] = None
    if _has_any_word(combined, ("te quiero", "te amo", "me encantas", "te adoro", "carino")):
        cue_emotion = "love"
    elif _has_any_word(combined, ("jajaja", "jaja", "hehe", "jiji", "chiste", "divertido", "felicidades")):
        cue_emotion = "laugh"
    elif _has_any_word(combined, ("ups", "perdon", "disculpa", "lo siento", "me equivoque", "olvide")):
        cue_emotion = "oops"
    elif _has_any_word(combined, ("buenas noches", "tengo sueno", "a dormir", "descansa", "bostezo")):
        cue_emotion = "sleepy"
    elif _has_any_word(combined, ("mareado", "que enredo", "me perdi", "confundido")):
        cue_emotion = "dizzy"
    elif _has_any_word(combined, ("triste", "mal dia", "que pena", "lamento mucho", "desanimado")):
        cue_emotion = "sad"
    elif _has_any_word(combined, ("enojado", "molesto", "que rabia", "indignado", "harto")):
        cue_emotion = "angry"
    elif _has_any_word(u, ("guapo", "inteligente", "eres el mejor", "lindo", "genio", "increible eres")):
        cue_emotion = "shy"
    elif _has_any_word(combined, ("no puede ser", "impactante", "asombroso", "wow", "increible")):
        cue_emotion = "surprised"
    elif _has_any_word(combined, ("entre nos", "secreto", "complice", "truco")):
        cue_emotion = "complicit"
    elif _has_any_word(combined, ("hmm", "dudo", "en serio", "sospechoso")):
        cue_emotion = "skeptical"

    # 2. Si el modelo eligió una emoción intensa sin motivo real en el diálogo, la suavizamos
    extreme_emotions = {
        "love",
        "shock",
        "surprised",
        "shy",
        "angry",
        "sad",
        "dizzy",
        "sleepy",
        "laugh",
        "starry",
        "skeptical",
        "complicit",
        "oops",
    }
    if model_emotion in extreme_emotions and cue_emotion is None:
        if "?" in reply_text:
            return "curious"
        if "!" in reply_text:
            return "happy"
        return "neutral"

    if model_emotion not in ("neutral", "happy"):
        return model_emotion

    if cue_emotion is not None:
        return cue_emotion
    if "?" in reply_text:
        return "curious"
    if _has_any_word(r, ("listo", "claro", "anotado", "por supuesto", "perfecto")):
        return "confident"
    return model_emotion


def _extract_token_counts(response: Any, prompt: str, raw_text: str) -> tuple[int, int]:
    meta = getattr(response, "usage_metadata", None)
    prompt_tok = int(getattr(meta, "prompt_token_count", 0) or 0) if meta else 0
    comp_tok = int(getattr(meta, "candidates_token_count", 0) or 0) if meta else 0
    if prompt_tok <= 0:
        prompt_tok = max(1, (len(prompt) // 4) + 45)
    if comp_tok <= 0:
        comp_tok = max(1, len(raw_text) // 4)
    return prompt_tok, comp_tok


class GeminiAssistant:
    """Gestiona una sesión conversacional por usuario con presupuesto de tokens y emoción."""

    FALLBACK_MODELS = (
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite-preview",
    )
    GROQ_FALLBACK_MODELS = (
        "openai/gpt-oss-20b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-120b",
    )
    _DEPRECATED_GROQ_MODELS = {
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "llama3-70b-8192",
        "llama3-8b-8192",
    }

    def __init__(
        self,
        api_key: str,
        model: str,
        system_instruction: str,
        display_name: str = "",
        custom_notes: str = "",
        initial_messages: Optional[list[dict[str, str]]] = None,
        max_output_tokens: int = 120,
        history_limit: int = 8,
        llm_provider: str = "auto",
        groq_api_key: str = "",
        groq_model: str = "openai/gpt-oss-20b",
        deepseek_api_key: str = "",
        deepseek_model: str = "deepseek-chat",
        llm_api_key: str = "",
        llm_base_url: str = "",
        llm_model: str = "",
    ) -> None:
        self._client = (
            genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=12000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
            if api_key.strip()
            else None
        )
        self._model = model
        self._active_model = model
        self._system_instruction = system_instruction
        self._display_name = display_name.strip()
        self._custom_notes = custom_notes.strip()
        self._max_output_tokens = max(50, int(max_output_tokens))
        self._history_limit = max(2, int(history_limit))

        self._llm_provider = (llm_provider or "auto").strip().lower()
        self._groq_api_key = groq_api_key.strip()
        raw_groq = groq_model.strip() or "openai/gpt-oss-20b"
        self._groq_model = "openai/gpt-oss-20b" if raw_groq in self._DEPRECATED_GROQ_MODELS else raw_groq
        self._deepseek_api_key = deepseek_api_key.strip()
        self._deepseek_model = deepseek_model.strip() or "deepseek-chat"
        self._llm_api_key = llm_api_key.strip()
        self._llm_base_url = llm_base_url.strip().rstrip("/")
        self._llm_model = llm_model.strip()
        self._active_target: Optional[tuple[str, str]] = None

        self._history: list[dict[str, str]] = [
            {"role": m["role"], "content": str(m.get("content", "")).strip()}
            for m in (initial_messages or [])
            if m.get("role") in ("user", "model") and str(m.get("content", "")).strip()
        ][-self._history_limit :]
        self._chat = (
            self._create_chat(self._model, history=self._build_initial_history(self._history))
            if self._client
            else None
        )

    @staticmethod
    def _build_initial_history(messages: list[dict[str, str]]) -> Optional[list[types.Content]]:
        contents: list[types.Content] = []
        for msg in messages:
            role = msg.get("role", "")
            text = msg.get("content", "").strip()
            if role in ("user", "model") and text:
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=text)],
                    )
                )
        return contents or None

    def update_user_context(self, display_name: str, custom_notes: str) -> None:
        """Actualiza nombre y preferencias del usuario para los siguientes turnos."""
        self._display_name = display_name.strip()
        self._custom_notes = custom_notes.strip()

    def _build_system_text(
        self,
        extra_context: Optional[str] = None,
        *,
        json_mode: bool = True,
    ) -> str:
        blocks = [self._system_instruction]
        if self._display_name:
            blocks.append(
                f"Usuario: {self._display_name}. Usa su nombre solo en saludo o si pregunta."
            )
        if self._custom_notes:
            blocks.append(f"Notas: {self._custom_notes}")
        if extra_context:
            blocks.append(extra_context)
        blocks.append(
            "Nunca inventes temperaturas, pronósticos del clima ni datos en tiempo real que no figuren en el contexto."
        )
        if json_mode:
            blocks.append(
                "Elige 'emocion' coherente con el mensaje: usa 'neutral' o 'happy' en respuestas normales, "
                "'curious' si preguntas o explicas algo intrigante, 'confident'/'cool' al confirmar tareas, y reserva "
                "'love','starry','laugh','shy','oops','surprised','shock','skeptical','dizzy','sleepy','sad','angry' "
                "SOLO cuando el contexto realmente lo exprese. "
                'Responde SOLO JSON válido sin markdown: '
                '{"texto":"<1-2 oraciones cortas para voz>",'
                '"emocion":"happy|laugh|love|starry|cool|neutral|curious|skeptical|surprised|shock|shy|complicit|confident|oops|dizzy|sleepy|angry|sad|thinking",'
                '"accion":{"tipo":"none|add_task|complete_task|add_habit|check_habit|start_timer|cancel_timer",'
                '"titulo":"<opcional>","minutos":25}}'
            )
        return "\n\n".join(blocks)

    def _build_config(
        self,
        extra_context: Optional[str] = None,
        *,
        json_mode: bool = True,
    ) -> types.GenerateContentConfig:
        sys_text = self._build_system_text(extra_context, json_mode=json_mode)
        if json_mode:
            return types.GenerateContentConfig(
                system_instruction=sys_text,
                temperature=0.65,
                max_output_tokens=self._max_output_tokens,
                response_mime_type="application/json",
            )
        return types.GenerateContentConfig(
            system_instruction=sys_text,
            temperature=0.65,
            max_output_tokens=min(90, self._max_output_tokens),
        )

    def _create_chat(self, model: str, history=None):
        if self._client is None:
            return None
        return self._client.chats.create(
            model=model,
            config=self._build_config(json_mode=True),
            history=history,
        )

    def reset_conversation(self) -> None:
        """Reinicia el historial de la conversación en memoria."""
        self._history = []
        if self._client is not None:
            self._chat = self._create_chat(self._active_model)

    def _append_turn_history(self, user_text: str, model_text: str) -> None:
        if user_text.strip():
            self._history.append({"role": "user", "content": user_text.strip()})
        if model_text.strip():
            self._history.append({"role": "model", "content": model_text.strip()})
        if len(self._history) > self._history_limit:
            self._history = self._history[-self._history_limit :]

    def _build_provider_targets(self) -> list[tuple[str, str, str, str, str]]:
        """Ordena proveedores/modelos según LLM_PROVIDER (auto prioriza opciones económicas)."""
        targets: list[tuple[str, str, str, str, str]] = []
        seen: set[tuple[str, str]] = set()

        def add_target(kind: str, model: str, url: str = "", token: str = "", label: str = "") -> None:
            tag = label or kind
            key = (tag, model)
            if model and key not in seen:
                seen.add(key)
                targets.append((kind, model, url, token, tag))

        def add_groq() -> None:
            if self._groq_api_key:
                url = "https://api.groq.com/openai/v1/chat/completions"
                add_target("openai", self._groq_model, url, self._groq_api_key, "groq")
                for gm in self.GROQ_FALLBACK_MODELS:
                    add_target("openai", gm, url, self._groq_api_key, "groq")

        def add_deepseek() -> None:
            if self._deepseek_api_key:
                url = "https://api.deepseek.com/chat/completions"
                add_target("openai", self._deepseek_model, url, self._deepseek_api_key, "deepseek")

        def add_custom_openai() -> None:
            if self._llm_api_key and self._llm_base_url:
                base = self._llm_base_url
                url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"
                add_target("openai", self._llm_model or "gpt-4o-mini", url, self._llm_api_key, "openai")

        def add_gemini() -> None:
            if self._client is not None:
                for m in (self._active_model, self._model, *self.FALLBACK_MODELS):
                    if m:
                        add_target("gemini", m, "", "", "gemini")

        pref = self._llm_provider
        if pref == "groq":
            for fn in (add_groq, add_deepseek, add_custom_openai, add_gemini):
                fn()
        elif pref == "deepseek":
            for fn in (add_deepseek, add_groq, add_custom_openai, add_gemini):
                fn()
        elif pref in ("openai", "openai_compat"):
            for fn in (add_custom_openai, add_groq, add_deepseek, add_gemini):
                fn()
        elif pref == "gemini":
            for fn in (add_gemini, add_groq, add_deepseek, add_custom_openai):
                fn()
        else:
            for fn in (add_groq, add_deepseek, add_custom_openai, add_gemini):
                fn()
        return targets

    def _call_openai_compat_sync(
        self,
        url: str,
        token: str,
        model: str,
        system_text: str,
        messages_history: list[dict[str, str]],
        prompt: str,
        *,
        json_mode: bool = True,
        max_tokens: Optional[int] = None,
    ) -> tuple[str, int, int]:
        msgs: list[dict[str, str]] = [{"role": "system", "content": system_text}]
        for item in messages_history:
            role = "assistant" if item.get("role") == "model" else "user"
            content = str(item.get("content", "")).strip()
            if content:
                msgs.append({"role": role, "content": content})
        msgs.append({"role": "user", "content": prompt})

        eff_max_tokens = max_tokens or self._max_output_tokens
        payload: dict[str, Any] = {
            "model": model,
            "messages": msgs,
            "temperature": 0.6,
            "max_tokens": max(eff_max_tokens, 160) if "gpt-oss" in model.lower() else eff_max_tokens,
        }
        if "gpt-oss" in model.lower():
            payload["reasoning_effort"] = "low"
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=14)
        if resp.status_code == 400 and json_mode:
            payload.pop("response_format", None)
            resp = requests.post(url, json=payload, headers=headers, timeout=14)
        if resp.status_code >= 400:
            raise RuntimeError(f"{resp.status_code} {resp.text[:240]}")

        data = resp.json()
        raw_text = str(data["choices"][0]["message"]["content"] or "")
        usage = data.get("usage") or {}
        p_tok = int(usage.get("prompt_tokens") or max(1, (len(system_text) + len(prompt)) // 4))
        c_tok = int(usage.get("completion_tokens") or max(1, len(raw_text) // 4))
        return raw_text, p_tok, c_tok

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        msg = str(exc)
        return any(
            token in msg
            for token in (
                "503",
                "UNAVAILABLE",
                "504",
                "DEADLINE_EXCEEDED",
                "429",
                "402",
                "RESOURCE_EXHAUSTED",
                "404",
                "NOT_FOUND",
                "500",
                "INTERNAL",
                "timed out",
                "timeout",
            )
        )

    async def ask(
        self,
        prompt: str,
        time_context: Optional[str] = None,
        location_context: Optional[str] = None,
    ) -> AssistantReply:
        """Envía el texto al proveedor LLM activo devolviendo texto corto, emoción y tokens."""
        targets = self._build_provider_targets()
        if not targets:
            raise RuntimeError("No hay ningún proveedor de IA configurado.")

        trimmed_history = self._history[-self._history_limit :]
        ctx_parts: list[str] = []
        if time_context:
            ctx_parts.append(f"Fecha/hora local: {time_context}")
        if location_context:
            ctx_parts.append(f"Ubicación del usuario: {location_context}")
        extra_ctx = "\n".join(ctx_parts) if ctx_parts else None
        sys_text = self._build_system_text(extra_ctx, json_mode=True)
        last_exc: Exception | None = None
        gemini_billing_blocked = False

        for kind, model_name, url, token, label in targets:
            if kind == "gemini" and gemini_billing_blocked:
                continue
            try:
                if kind == "openai":
                    raw_text, p_tok, c_tok = await asyncio.wait_for(
                        asyncio.to_thread(
                            self._call_openai_compat_sync,
                            url,
                            token,
                            model_name,
                            sys_text,
                            trimmed_history,
                            prompt,
                            json_mode=True,
                        ),
                        timeout=15.0,
                    )
                else:
                    turn_config = self._build_config(extra_ctx, json_mode=True)
                    history_obj = self._build_initial_history(trimmed_history)
                    chat = self._create_chat(model_name, history=history_obj)
                    response = await asyncio.wait_for(
                        asyncio.to_thread(chat.send_message, prompt, config=turn_config),
                        timeout=13.0,
                    )
                    self._chat = chat
                    if model_name != self._active_model:
                        self._active_model = model_name
                    raw_text = response.text or ""
                    p_tok, c_tok = _extract_token_counts(response, prompt, raw_text)

                if self._active_target != (label, model_name):
                    print(f"[LLM] Activo: {label}/{model_name}", flush=True)
                    self._active_target = (label, model_name)

                texto, raw_emocion, accion = _parse_structured_reply(raw_text)
                emocion = _infer_natural_emotion(prompt, texto, raw_emocion)
                self._append_turn_history(prompt, texto)
                return AssistantReply(
                    texto=texto,
                    emocion=emocion,
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    source="llm",
                    provider=f"{label}:{model_name}",
                    accion=accion,
                )
            except Exception as exc:
                last_exc = exc
                err_str = str(exc)
                if kind == "gemini" and ("402" in err_str or "prepayment" in err_str.lower()):
                    gemini_billing_blocked = True
                print(f"[LLM] {label}/{model_name} falló ({type(exc).__name__}): {err_str[:120]}", flush=True)
                if not isinstance(exc, asyncio.TimeoutError) and not self._is_retryable_error(exc):
                    raise

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No se pudo obtener respuesta del modelo.")

    async def generate_greeting(
        self,
        is_returning: bool = False,
        time_context: Optional[str] = None,
    ) -> str:
        """Genera un saludo breve personalizado usando el nombre registrado del usuario."""
        name = self._display_name or "amigo"
        first_name = name.split()[0]
        if is_returning:
            prompt = (
                f"{name} acaba de entrar. Salúdalo usando su nombre ({first_name}) "
                "una sola vez en 1 oración muy corta y amigable."
            )
        else:
            prompt = (
                f"{name} acaba de registrarse. Preséntate brevemente como Chuzy usando su nombre ({first_name}) "
                "una sola vez en 1 o 2 oraciones muy cortas."
            )

        extra_ctx = f"Fecha/hora local: {time_context}" if time_context else None
        sys_text = self._build_system_text(extra_ctx, json_mode=False)
        targets = self._build_provider_targets()
        if targets:
            kind, model_name, url, token, label = targets[0]
            try:
                if kind == "openai":
                    raw_text, _, _ = await asyncio.wait_for(
                        asyncio.to_thread(
                            self._call_openai_compat_sync,
                            url,
                            token,
                            model_name,
                            sys_text,
                            [],
                            prompt,
                            json_mode=False,
                            max_tokens=min(90, self._max_output_tokens),
                        ),
                        timeout=10.0,
                    )
                    text = _clean_for_speech(raw_text)
                else:
                    turn_config = self._build_config(extra_ctx, json_mode=False)
                    response = await asyncio.wait_for(
                        asyncio.to_thread(
                            self._client.models.generate_content,
                            model=model_name,
                            contents=prompt,
                            config=turn_config,
                        ),
                        timeout=10.0,
                    )
                    text = _clean_for_speech(response.text or "")
                if text:
                    return text
            except Exception:
                pass

        if is_returning:
            return f"¡Hola de nuevo, {first_name}! Soy Chuzy. ¿En qué te ayudo hoy?"
        return f"¡Hola, {first_name}! Soy Chuzy, tu asistente personal. ¿En qué puedo ayudarte hoy?"
