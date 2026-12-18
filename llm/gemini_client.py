"""Integración con la API oficial de Gemini usando google-genai."""

import asyncio
import re

from google import genai
from google.genai import types


def _clean_for_speech(text: str) -> str:
    """Elimina símbolos markdown para que el TTS suene completamente natural."""
    cleaned = re.sub(r"[*_`#>]+", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


class GeminiAssistant:
    """Gestiona una sesión conversacional con personalidad breve para voz."""

    def __init__(
        self,
        api_key: str,
        model: str,
        system_instruction: str,
    ) -> None:
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=20000),
        )
        self._model = model
        self._system_instruction = system_instruction
        self._chat = self._create_chat()

    def _create_chat(self):
        return self._client.chats.create(
            model=self._model,
            config=types.GenerateContentConfig(
                system_instruction=self._system_instruction,
                temperature=0.7,
                max_output_tokens=220,
            ),
        )

    def reset_conversation(self) -> None:
        """Reinicia el historial de la conversación."""
        self._chat = self._create_chat()

    async def ask(self, prompt: str) -> str:
        """Envía el texto transcrito a Gemini y devuelve la respuesta limpia."""
        response = await asyncio.to_thread(self._chat.send_message, prompt)
        raw_text = response.text or "No pude generar una respuesta en este momento."
        return _clean_for_speech(raw_text)
