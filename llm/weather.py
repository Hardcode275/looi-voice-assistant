"""Servicios gratuitos de geolocalización y clima en tiempo real (Open-Meteo / IP)."""

from dataclasses import dataclass
import ipaddress
import threading
import time
from typing import Any, Optional
import unicodedata

import requests

_CACHE_LOCK = threading.Lock()
_GEO_CACHE: dict[str, tuple[float, Optional["GeoLocation"]]] = {}
_WEATHER_CACHE: dict[tuple[float, float], tuple[float, Optional[dict[str, Any]]]] = {}
_IP_CACHE: dict[str, tuple[float, Optional["GeoLocation"]]] = {}

_GEO_TTL = 3600.0
_IP_TTL = 1800.0
_WEATHER_TTL = 300.0

_WMO_ES: dict[int, tuple[str, str]] = {
    0: ("cielo despejado", "happy"),
    1: ("cielo mayormente despejado", "happy"),
    2: ("cielo parcialmente nublado", "happy"),
    3: ("cielo nublado", "neutral"),
    45: ("neblina", "curious"),
    48: ("neblina densa", "curious"),
    51: ("llovizna ligera", "oops"),
    53: ("llovizna moderada", "oops"),
    55: ("llovizna intensa", "oops"),
    56: ("llovizna helada ligera", "oops"),
    57: ("llovizna helada intensa", "oops"),
    61: ("lluvia ligera", "sad"),
    63: ("lluvia moderada", "sad"),
    65: ("lluvia fuerte", "sad"),
    66: ("lluvia helada ligera", "sad"),
    67: ("lluvia helada fuerte", "sad"),
    71: ("nevada ligera", "surprised"),
    73: ("nevada moderada", "surprised"),
    75: ("nevada fuerte", "surprised"),
    77: ("granizo menudo", "surprised"),
    80: ("chubascos ligeros", "oops"),
    81: ("chubascos moderados", "sad"),
    82: ("chubascos fuertes", "sad"),
    85: ("chubascos de nieve", "surprised"),
    86: ("chubascos fuertes de nieve", "surprised"),
    95: ("tormenta eléctrica", "shock"),
    96: ("tormenta eléctrica con granizo", "shock"),
    99: ("tormenta eléctrica fuerte con granizo", "shock"),
}


@dataclass(frozen=True)
class GeoLocation:
    """Ubicación geográfica resuelta con nombre legible y coordenadas."""

    name: str
    lat: float
    lon: float
    source: str = "saved"


def _normalize_key(text: str) -> str:
    norm = unicodedata.normalize("NFKD", (text or "").strip())
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower()


def _format_place(city: str, region: str = "", country: str = "") -> str:
    parts: list[str] = []
    for item in (city, country if country and country.lower() != city.lower() else ""):
        clean = (item or "").strip()
        if clean and clean not in parts:
            parts.append(clean)
    if not parts and region:
        parts.append(region.strip())
    return ", ".join(parts) or "tu ubicación"


def _is_public_ip(raw_ip: str) -> bool:
    clean = (raw_ip or "").strip()
    if not clean:
        return False
    try:
        ip_obj = ipaddress.ip_address(clean)
        return not (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
        )
    except ValueError:
        return False


def resolve_city_coordinates(city_query: str) -> Optional[GeoLocation]:
    """Busca coordenadas y nombre normalizado de una ciudad usando Open-Meteo Geocoding."""
    clean = (city_query or "").strip()[:120]
    if not clean:
        return None
    cache_key = _normalize_key(clean)
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _GEO_CACHE.get(cache_key)
        if cached and now - cached[0] < _GEO_TTL:
            return cached[1]

    result: Optional[GeoLocation] = None
    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": clean, "count": 1, "language": "es", "format": "json"},
            timeout=3.5,
        )
        if resp.status_code == 200:
            items = resp.json().get("results") or []
            if items:
                top = items[0]
                lat = float(top["latitude"])
                lon = float(top["longitude"])
                label = _format_place(
                    str(top.get("name", "") or clean),
                    str(top.get("admin1", "") or ""),
                    str(top.get("country", "") or ""),
                )
                result = GeoLocation(name=label, lat=lat, lon=lon, source="geocoding")
    except Exception:
        result = None

    with _CACHE_LOCK:
        _GEO_CACHE[cache_key] = (now, result)
    return result


def reverse_geocode_coords(lat: float, lon: float) -> str:
    """Convierte coordenadas GPS (lat, lon) en 'Ciudad, País' sin requerir API key."""
    try:
        resp = requests.get(
            "https://api.bigdatacloud.net/data/reverse-geocode-client",
            params={"latitude": round(lat, 4), "longitude": round(lon, 4), "localityLanguage": "es"},
            timeout=3.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            city = str(
                data.get("city")
                or data.get("locality")
                or data.get("principalSubdivision")
                or ""
            ).strip()
            country = str(data.get("countryName") or "").strip()
            if city or country:
                return _format_place(city or country, "", country)
    except Exception:
        pass

    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "format": "jsonv2",
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "accept-language": "es",
            },
            headers={"User-Agent": "ChuzyVoiceAssistant/1.0"},
            timeout=3.0,
        )
        if resp.status_code == 200:
            addr = resp.json().get("address") or {}
            city = str(
                addr.get("city")
                or addr.get("town")
                or addr.get("village")
                or addr.get("state")
                or ""
            ).strip()
            country = str(addr.get("country") or "").strip()
            if city or country:
                return _format_place(city or country, "", country)
    except Exception:
        pass

    return f"{lat:.2f}, {lon:.2f}"


def detect_ip_location(client_ip: str = "") -> Optional[GeoLocation]:
    """Detecta ciudad aproximada por IP pública del cliente (o ISP local en 127.0.0.1)."""
    clean_ip = (client_ip or "").strip()
    is_pub = _is_public_ip(clean_ip)
    cache_key = clean_ip if is_pub else "__local_isp__"
    now = time.monotonic()

    with _CACHE_LOCK:
        cached = _IP_CACHE.get(cache_key)
        if cached and now - cached[0] < _IP_TTL:
            return cached[1]

    result: Optional[GeoLocation] = None
    target_who = f"https://ipwho.is/{clean_ip}" if is_pub else "https://ipwho.is/"
    try:
        resp = requests.get(target_who, timeout=2.5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("success") and data.get("latitude") is not None and data.get("longitude") is not None:
                label = _format_place(
                    str(data.get("city") or ""),
                    str(data.get("region") or ""),
                    str(data.get("country") or ""),
                )
                result = GeoLocation(
                    name=label,
                    lat=float(data["latitude"]),
                    lon=float(data["longitude"]),
                    source="ip",
                )
    except Exception:
        result = None

    if result is None:
        target_ipapi = (
            f"http://ip-api.com/json/{clean_ip}?fields=status,city,regionName,country,lat,lon&lang=es"
            if is_pub
            else "http://ip-api.com/json/?fields=status,city,regionName,country,lat,lon&lang=es"
        )
        try:
            resp = requests.get(target_ipapi, timeout=2.5)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "success" and data.get("lat") is not None:
                    label = _format_place(
                        str(data.get("city") or ""),
                        str(data.get("regionName") or ""),
                        str(data.get("country") or ""),
                    )
                    result = GeoLocation(
                        name=label,
                        lat=float(data["lat"]),
                        lon=float(data["lon"]),
                        source="ip",
                    )
        except Exception:
            result = None

    with _CACHE_LOCK:
        _IP_CACHE[cache_key] = (now, result)
    return result


def infer_location_from_timezone(tz_name: str = "") -> Optional[GeoLocation]:
    """Respaldo aproximado a partir de la zona horaria IANA (ej. America/El_Salvador)."""
    clean = (tz_name or "").strip()
    if "/" not in clean:
        return None
    city_part = clean.split("/")[-1].replace("_", " ").strip()
    if not city_part or city_part.lower() in ("utc", "gmt"):
        return None
    loc = resolve_city_coordinates(city_part)
    if loc is not None:
        return GeoLocation(name=loc.name, lat=loc.lat, lon=loc.lon, source="timezone")
    return None


def fetch_live_weather(lat: float, lon: float) -> Optional[dict[str, Any]]:
    """Consulta el clima actual y pronóstico de hoy en Open-Meteo sin API key."""
    key = (round(float(lat), 2), round(float(lon), 2))
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _WEATHER_CACHE.get(key)
        if cached and now - cached[0] < _WEATHER_TTL:
            return cached[1]

    data: Optional[dict[str, Any]] = None
    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": key[0],
                "longitude": key[1],
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 1,
            },
            timeout=4.0,
        )
        if resp.status_code == 200:
            payload = resp.json()
            if isinstance(payload, dict) and payload.get("current"):
                data = payload
    except Exception:
        data = None

    with _CACHE_LOCK:
        _WEATHER_CACHE[key] = (now, data)
    return data


def format_weather_reply(place_label: str, weather_data: dict[str, Any], user_text: str = "") -> tuple[str, str]:
    """Formatea una respuesta corta y natural de clima + emoción acorde."""
    current = weather_data.get("current") or {}
    daily = weather_data.get("daily") or {}

    temp = current.get("temperature_2m")
    feels = current.get("apparent_temperature")
    humidity = current.get("relative_humidity_2m")
    wind = current.get("wind_speed_10m")
    code = int(current.get("weather_code", 0) or 0)

    desc, emotion = _WMO_ES.get(code, ("clima variable", "neutral"))
    temp_i = round(float(temp)) if temp is not None else None
    feels_i = round(float(feels)) if feels is not None else None

    tmax_list = daily.get("temperature_2m_max") or []
    tmin_list = daily.get("temperature_2m_min") or []
    rain_list = daily.get("precipitation_probability_max") or []
    tmax_i = round(float(tmax_list[0])) if tmax_list and tmax_list[0] is not None else None
    tmin_i = round(float(tmin_list[0])) if tmin_list and tmin_list[0] is not None else None
    rain_i = round(float(rain_list[0])) if rain_list and rain_list[0] is not None else None

    if temp_i is not None and emotion in ("happy", "neutral"):
        if temp_i >= 34 or temp_i <= 8:
            emotion = "surprised"

    q_norm = _normalize_key(user_text)
    if any(k in q_norm for k in ("lluv", "llover", "paragua", "tormenta", "aguacero")):
        rain_part = (
            f"con {rain_i} por ciento de probabilidad de lluvia hoy"
            if rain_i is not None
            else f"con {desc}"
        )
        temp_part = f"y {temp_i} grados" if temp_i is not None else ""
        return f"En {place_label} hay {desc} {temp_part}, {rain_part}.".replace("  ", " ").strip(), emotion

    if any(k in q_norm for k in ("humedad", "viento")):
        hum_part = f"humedad del {round(float(humidity))} por ciento" if humidity is not None else ""
        wind_part = f"viento de {round(float(wind))} kilómetros por hora" if wind is not None else ""
        extra = " y ".join(p for p in (hum_part, wind_part) if p)
        if temp_i is not None and extra:
            return f"En {place_label} estamos a {temp_i} grados con {extra}.", emotion

    if temp_i is None:
        return f"No pude leer la temperatura actual para {place_label}.", "oops"

    extra_parts: list[str] = [f"con {desc}"]
    if feels_i is not None and abs(feels_i - temp_i) >= 2:
        extra_parts.append(f"sensación térmica de {feels_i} grados")
    if tmax_i is not None and tmin_i is not None:
        extra_parts.append(f"máxima de {tmax_i} y mínima de {tmin_i}")
    elif tmax_i is not None:
        extra_parts.append(f"máxima de {tmax_i} grados")

    return f"En {place_label} estamos a {temp_i} grados, {', '.join(extra_parts)}.", emotion
