"""Integración con la API oficial de Gemini usando google-genai."""

import asyncio
import re
from typing import Optional

from google import genai
from google.genai import types


def _clean_for_speech(text: str) -> str:
    """Elimina símbolos markdown para que el TTS suene completamente natural."""
    cleaned = re.sub(r"[*_`#>]+", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


class GeminiAssistant:
    """Gestiona una sesión conversacional por usuario con historial persistente."""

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

    def _build_config(self, extra_context: Optional[str] = None) -> types.GenerateContentConfig:
        blocks = [self._system_instruction]
        if self._display_name:
            blocks.append(
                f"El nombre registrado del usuario es {self._display_name}. "
                "IMPORTANTE: no menciones ni repitas su nombre en tus respuestas normales; "
                "úsalo únicamente si te pregunta explícitamente cómo se llama (o en el saludo inicial)."
            )
        if self._custom_notes:
            blocks.append(f"Información y preferencias guardadas del usuario: {self._custom_notes}")
        if extra_context:
            blocks.append(extra_context)
        return types.GenerateContentConfig(
            system_instruction="\n\n".join(blocks),
            temperature=0.7,
            max_output_tokens=220,
        )

    def _create_chat(self, model: str, history=None):
        return self._client.chats.create(
            model=model,
            config=self._build_config(),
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

    async def ask(self, prompt: str, time_context: Optional[str] = None) -> str:
        """Envía el texto transcrito a Gemini con failover rápido y contexto del usuario."""
        candidate_models: list[str] = []
        for m in (self._active_model, self._model, *self.FALLBACK_MODELS):
            if m and m not in candidate_models:
                candidate_models.append(m)

        history = self._chat.get_history()
        turn_config = self._build_config(
            f"Fecha y hora actual del usuario: {time_context}" if time_context else None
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
                raw_text = response.text or "No pude generar una respuesta en este momento."
                return _clean_for_speech(raw_text)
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
                f"El usuario {name} acaba de iniciar sesión de nuevo. "
                f"Para este saludo inicial sí usa su nombre ({first_name}) una sola vez en una o dos "
                "oraciones muy cortas y pregúntale en qué puedes ayudarlo hoy."
            )
        else:
            prompt = (
                f"El usuario {name} acaba de registrarse e iniciar sesión por primera vez. "
                f"Preséntate brevemente como Chuzy y para este saludo inicial sí usa su nombre ({first_name}) "
                "una sola vez en una o dos oraciones cortas, amigables y seguras."
            )

        turn_config = self._build_config(
            f"Fecha y hora actual del usuario: {time_context}" if time_context else None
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
            return f"¡Hola de nuevo, {first_name}! Soy Chuzy, qué gusto verte. ¿En qué te ayudo hoy?"
        return f"¡Hola, {first_name}! Soy Chuzy, tu asistente personal. ¿En qué puedo ayudarte hoy?"
