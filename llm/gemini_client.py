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
    """Gestiona una sesión conversacional con personalidad breve para voz."""

    FALLBACK_MODELS = (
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
    ) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=35000),
        )
        self._model = model
        self._system_instruction = system_instruction
        self._chat = self._create_chat(self._model)

    def _build_config(self, extra_context: Optional[str] = None) -> types.GenerateContentConfig:
        instruction = self._system_instruction
        if extra_context:
            instruction = f"{instruction}\n\n{extra_context}"
        return types.GenerateContentConfig(
            system_instruction=instruction,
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
        """Reinicia el historial de la conversación."""
        self._chat = self._create_chat(self._model)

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
        """Envía el texto transcrito a Gemini con reintentos, respaldo y hora local."""
        candidate_models: list[str] = []
        for m in (self._model, *self.FALLBACK_MODELS):
            if m and m not in candidate_models:
                candidate_models.append(m)

        history = self._chat.get_history()
        turn_config = (
            self._build_config(f"Fecha y hora actual del usuario: {time_context}")
            if time_context
            else None
        )
        last_exc: Exception | None = None

        for idx, model_name in enumerate(candidate_models):
            attempts = 2 if idx == 0 else 1
            for attempt in range(attempts):
                try:
                    chat = (
                        self._chat
                        if model_name == self._model and attempt == 0
                        else self._create_chat(model_name, history=history)
                    )
                    response = await asyncio.to_thread(
                        chat.send_message, prompt, config=turn_config
                    )
                    self._chat = chat
                    if model_name != self._model:
                        print(f"[LLM] Respaldo activo: {model_name}")
                    raw_text = response.text or "No pude generar una respuesta en este momento."
                    return _clean_for_speech(raw_text)
                except Exception as exc:
                    last_exc = exc
                    if not self._is_retryable_error(exc):
                        raise
                    if attempt == 0 and idx == 0:
                        await asyncio.sleep(0.8)

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No se pudo obtener respuesta de Gemini.")
