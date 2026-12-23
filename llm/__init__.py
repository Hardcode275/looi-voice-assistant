"""Cliente de lenguaje natural conectado a Gemini y enrutador local sin costo."""

from .gemini_client import (
    ALLOWED_EMOTIONS,
    AssistantReply,
    GeminiAssistant,
    LocalRouteResult,
    try_local_route,
)

__all__ = [
    "ALLOWED_EMOTIONS",
    "AssistantReply",
    "GeminiAssistant",
    "LocalRouteResult",
    "try_local_route",
]
