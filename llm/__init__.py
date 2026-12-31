"""Cliente de lenguaje natural conectado a Gemini y enrutador local sin costo."""

from .gemini_client import (
    ALLOWED_EMOTIONS,
    AssistantReply,
    GeminiAssistant,
    LocalRouteResult,
    try_local_route,
)
from .weather import (
    GeoLocation,
    detect_ip_location,
    fetch_live_weather,
    format_weather_reply,
    infer_location_from_timezone,
    resolve_city_coordinates,
    reverse_geocode_coords,
)

__all__ = [
    "ALLOWED_EMOTIONS",
    "AssistantReply",
    "GeminiAssistant",
    "GeoLocation",
    "LocalRouteResult",
    "detect_ip_location",
    "fetch_live_weather",
    "format_weather_reply",
    "infer_location_from_timezone",
    "resolve_city_coordinates",
    "reverse_geocode_coords",
    "try_local_route",
]
