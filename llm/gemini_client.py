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


def _infer_natural_emotion(user_text: str, reply_text: str, model_emotion: str) -> str:
    """Refuerza la expresividad natural cuando Gemini devuelve neutro/genérico."""
    if model_emotion not in ("neutral", "happy"):
        return model_emotion

    u = _normalize_query(user_text)
    r = _normalize_query(reply_text)
    combined = f"{u} {r}"

    if any(w in combined for w in ("te quiero", "me encantas", "te amo", "hermoso", "adoro", "corazon", "amor")):
        return "love"
    if any(w in combined for w in ("increible", "asombroso", "emoción", "emocionante", "super", "espectacular", "estrella", "fantastico")):
        return "starry"
    if any(w in combined for w in ("mareado", "enredo", "confuso", "confundido", "me perdi", "complicadisimo", "vueltas")):
        return "dizzy"
    if any(w in combined for w in ("buenas noches", "tengo sueno", "cansado", "dormir", "descansa", "bostezo")):
        return "sleepy"
    if any(w in combined for w in ("en serio?", "seguro?", "hmm", "dudo", "raro", "sospechoso", "tal vez")):
        return "skeptical"
    if any(w in combined for w in ("pan comido", "todo bien", "facil", "genial", "que pro", "relajate")):
        return "cool"
    if any(w in combined for w in ("jajaja", "hehe", "jiji", "chiste", "gracioso", "divertido", "excelente", "felicidades")):
        return "laugh"
    if any(w in combined for w in ("ups", "perdon", "disculpa", "lo siento", "error", "olvide", "vaya")):
        return "oops"
    if any(w in combined for w in ("guapo", "inteligente", "eres el mejor", "lindo", "gracias", "halago", "apena")):
        return "shy"
    if any(w in combined for w in ("no puede ser", "impactante", "cuidado", "wow")):
        return "shock" if "no puede ser" in combined or "wow" in combined else "surprised"
    if any(w in combined for w in ("triste", "mal dia", "lamento", "que pena", "duro", "extrano", "solo")):
        return "sad"
    if any(w in combined for w in ("enoj", "molest", "odio", "terrible", "injusto", "harto")):
        return "angry"
    if any(w in combined for w in ("secreto", "entre nos", "truco", "guiño", "picaro", "complice")):
        return "complicit"
    if "?" in reply_text or any(w in combined for w in ("interesante", "depende", "por que", "como funciona", "sabias que")):
        return "curious"
    if any(w in combined for w in ("claro", "por supuesto", "seguro", "anotado", "listo", "lograr", "animo")):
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

    def __init__(
        self,
        api_key: str,
        model: str,
        system_instruction: str,
        display_name: str = "",
        custom_notes: str = "",
        initial_messages: Optional[list[dict[str, str]]] = None,
        max_output_tokens: int = 120,
    ) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=12000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self._model = model
        self._active_model = model
        self._system_instruction = system_instruction
        self._display_name = display_name.strip()
        self._custom_notes = custom_notes.strip()
        self._max_output_tokens = max(50, int(max_output_tokens))

        history = self._build_initial_history(initial_messages or [])
        self._chat = self._create_chat(self._model, history=history)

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

    def _build_config(
        self,
        extra_context: Optional[str] = None,
        *,
        json_mode: bool = True,
    ) -> types.GenerateContentConfig:
        blocks = [self._system_instruction]
        if self._display_name:
            blocks.append(
                f"Nombre del usuario: {self._display_name}. "
                "No repitas su nombre en respuestas normales; úsalo solo si te pregunta cómo se llama o en el saludo."
            )
        if self._custom_notes:
            blocks.append(f"Preferencias del usuario: {self._custom_notes}")
        if extra_context:
            blocks.append(extra_context)
        if json_mode:
            blocks.append(
                "Elige siempre una 'emocion' viva, variada y acorde al diálogo real (evita repetir 'neutral'): "
                "usa 'laugh' al reír o celebrar, 'happy' si estás alegre, 'love' por cariño o gratitud profunda, "
                "'starry' ante algo fascinante/emocionante, 'cool' con actitud relajada o confiada, "
                "'confident' si afirmas o animas, 'curious' si explicas o preguntas, 'skeptical' si dudas, "
                "'complicit' si haces un comentario cómplice/ingenioso, 'dizzy' ante algo confuso o enredado, "
                "'sleepy' si hablan de dormir o descanso, 'surprised' o 'shock' ante algo impactante, "
                "'oops' o 'shy' si te disculpas o recibes un halago, 'sad' ante algo triste y 'angry' si finges enfado juguetón.\n"
                'Responde ÚNICAMENTE con un objeto JSON válido sin markdown: '
                '{"texto":"<máximo 1 o 2 oraciones cortas para leer en voz alta>",'
                '"emocion":"happy|laugh|love|starry|cool|neutral|curious|skeptical|surprised|shock|shy|complicit|confident|oops|dizzy|sleepy|angry|sad|thinking",'
                '"accion":{"tipo":"none|add_task|complete_task|add_habit|check_habit|start_timer|cancel_timer",'
                '"titulo":"<opcional>","minutos":25}}'
            )
            return types.GenerateContentConfig(
                system_instruction="\n\n".join(blocks),
                temperature=0.65,
                max_output_tokens=self._max_output_tokens,
                response_mime_type="application/json",
            )
        return types.GenerateContentConfig(
            system_instruction="\n\n".join(blocks),
            temperature=0.65,
            max_output_tokens=min(90, self._max_output_tokens),
        )

    def _create_chat(self, model: str, history=None):
        return self._client.chats.create(
            model=model,
            config=self._build_config(json_mode=True),
            history=history,
        )

    def reset_conversation(self) -> None:
        """Reinicia el historial de la conversación en memoria."""
        self._chat = self._create_chat(self._active_model)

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
                "RESOURCE_EXHAUSTED",
                "404",
                "NOT_FOUND",
                "500",
                "INTERNAL",
                "timed out",
                "timeout",
            )
        )

    async def ask(self, prompt: str, time_context: Optional[str] = None) -> AssistantReply:
        """Envía el texto a Gemini devolviendo texto corto, emoción y conteo de tokens."""
        candidate_models: list[str] = []
        for m in (self._active_model, self._model, *self.FALLBACK_MODELS):
            if m and m not in candidate_models:
                candidate_models.append(m)

        history = self._chat.get_history()
        turn_config = self._build_config(
            f"Fecha/hora local: {time_context}" if time_context else None,
            json_mode=True,
        )
        last_exc: Exception | None = None

        for model_name in candidate_models:
            try:
                chat = (
                    self._chat
                    if model_name == self._active_model
                    else self._create_chat(model_name, history=history)
                )
                response = await asyncio.wait_for(
                    asyncio.to_thread(chat.send_message, prompt, config=turn_config),
                    timeout=13.0,
                )
                self._chat = chat
                if model_name != self._active_model:
                    print(f"[LLM] Cambiando a modelo rápido: {model_name}", flush=True)
                    self._active_model = model_name
                raw_text = response.text or ""
                texto, raw_emocion, accion = _parse_structured_reply(raw_text)
                emocion = _infer_natural_emotion(prompt, texto, raw_emocion)
                p_tok, c_tok = _extract_token_counts(response, prompt, raw_text)
                return AssistantReply(
                    texto=texto,
                    emocion=emocion,
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    source="llm",
                    accion=accion,
                )
            except Exception as exc:
                last_exc = exc
                print(f"[LLM] {model_name} falló ({type(exc).__name__}): {str(exc)[:120]}", flush=True)
                if not isinstance(exc, asyncio.TimeoutError) and not self._is_retryable_error(exc):
                    raise

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No se pudo obtener respuesta de Gemini.")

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

        turn_config = self._build_config(
            f"Fecha/hora local: {time_context}" if time_context else None,
            json_mode=False,
        )
        try:
            response = await asyncio.to_thread(
                self._client.models.generate_content,
                model=self._model,
                contents=prompt,
                config=turn_config,
            )
            text = _clean_for_speech(response.text or "")
            if text:
                return text
        except Exception:
            pass

        if is_returning:
            return f"¡Hola de nuevo, {first_name}! Soy Chuzy. ¿En qué te ayudo hoy?"
        return f"¡Hola, {first_name}! Soy Chuzy, tu asistente personal. ¿En qué puedo ayudarte hoy?"
