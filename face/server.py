"""Servidor FastAPI + WebSocket con sesiones aisladas por cliente/usuario y seguridad reforzada."""

import asyncio
from collections import deque
import hashlib
import hmac
from pathlib import Path
import secrets
import time
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urlencode, urlparse
import uuid

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests

from storage import ALLOWED_VOICES, UserRecord, UserStore, hash_session_token

STATIC_DIR = Path(__file__).resolve().parent / "static"
SESSION_COOKIE = "chuzy_session"
OAUTH_STATE_COOKIE = "chuzy_oauth_state"
SESSION_MAX_AGE_SECONDS = 90 * 24 * 3600


class RegisterRequest(BaseModel):
    username: str
    password: str
    display_name: str = ""
    remember_me: bool = True


class LoginRequest(BaseModel):
    username: str
    password: str
    remember_me: bool = True


class ProfileUpdateRequest(BaseModel):
    display_name: str
    tts_voice: str = "Orus"
    custom_notes: str = ""
    face_color: Optional[str] = None
    face_hat: Optional[str] = None
    face_mustache: Optional[str] = None
    face_visor: Optional[str] = None
    location_name: Optional[str] = None
    location_lat: Optional[float] = None
    location_lon: Optional[float] = None


class LocationSaveRequest(BaseModel):
    lat: float
    lon: float
    location_name: Optional[str] = None


class ChatApiRequest(BaseModel):
    texto: str
    device_id: str = ""
    timezone: str = ""
    utc_offset_minutes: Optional[int] = None
    location_lat: Optional[float] = None
    location_lon: Optional[float] = None


class TaskCreateRequest(BaseModel):
    title: str
    priority: str = "normal"
    due_at: Optional[str] = None


class TaskUpdateRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None


class HabitCreateRequest(BaseModel):
    name: str


class TimerCreateRequest(BaseModel):
    duration_minutes: int = 25
    label: str = "Pomodoro"
    mode: str = "focus"


class _AuthRateLimiter:
    """Limita intentos fallidos/repetidos de autenticación por IP en ventana móvil."""

    def __init__(self, max_attempts: int = 12, window_seconds: int = 300) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}

    def check_and_record(self, key: str) -> bool:
        now = time.monotonic()
        bucket = self._hits.setdefault(key, deque())
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_attempts:
            return False
        bucket.append(now)
        return True


def _extract_client_ip(conn: Any) -> str:
    """Obtiene la IP real del cliente considerando proxies (Render) o conexión directa."""
    try:
        headers = conn.headers
        xff = str(headers.get("x-forwarded-for", "") or "").strip()
        if xff:
            return xff.split(",")[0].strip()
        xri = str(headers.get("x-real-ip", "") or "").strip()
        if xri:
            return xri
    except Exception:
        pass
    try:
        if conn.client and conn.client.host:
            return str(conn.client.host).strip()
    except Exception:
        pass
    return ""


class FaceHub:
    """Administra conexiones WebSocket y estado visual aislado por cliente."""

    def __init__(self, audio_mode: str = "local") -> None:
        self._clients: dict[str, WebSocket] = {}
        self._client_user: dict[str, int] = {}
        self._client_session: dict[str, str] = {}
        self._client_ips: dict[str, str] = {}
        self._client_states: dict[str, dict[str, Any]] = {}
        self._user_clients: dict[int, set[str]] = {}
        self._session_clients: dict[str, set[str]] = {}
        self.audio_mode: str = audio_mode

    def get_client_ip(self, client_id: str) -> str:
        return self._client_ips.get(client_id, "")

    def set_client_ip(self, client_id: str, client_ip: str) -> None:
        if client_ip:
            self._client_ips[client_id] = client_ip

    @staticmethod
    def _default_state() -> dict[str, Any]:
        return {
            "state": "idle",
            "level": 0.0,
            "status_text": "Pulsa Espacio o toca la pantalla para hablar",
        }

    def get_state_name(self, client_id: str) -> str:
        return str(self._client_states.get(client_id, {}).get("state", "idle"))

    def get_user_client_ids(self, user_id: int) -> list[str]:
        return list(self._user_clients.get(user_id, set()))

    def _payload(self, client_id: str) -> dict[str, Any]:
        st = self._client_states.get(client_id) or self._default_state()
        return {
            "state": st["state"],
            "level": round(float(st["level"]), 3),
            "status_text": st["status_text"],
            "audio_mode": self.audio_mode,
        }

    async def connect(self, websocket: WebSocket, user_id: int, session_hash: str) -> str:
        await websocket.accept()
        client_id = uuid.uuid4().hex
        self._clients[client_id] = websocket
        self._client_user[client_id] = user_id
        self._client_session[client_id] = session_hash
        self._client_ips[client_id] = _extract_client_ip(websocket)
        self._client_states[client_id] = self._default_state()
        self._user_clients.setdefault(user_id, set()).add(client_id)
        self._session_clients.setdefault(session_hash, set()).add(client_id)
        await websocket.send_json(self._payload(client_id))
        return client_id

    def disconnect(self, client_id: str) -> None:
        self._clients.pop(client_id, None)
        self._client_states.pop(client_id, None)
        self._client_ips.pop(client_id, None)
        user_id = self._client_user.pop(client_id, None)
        if user_id is not None:
            u_set = self._user_clients.get(user_id)
            if u_set is not None:
                u_set.discard(client_id)
                if not u_set:
                    self._user_clients.pop(user_id, None)
        session_hash = self._client_session.pop(client_id, None)
        if session_hash is not None:
            s_set = self._session_clients.get(session_hash)
            if s_set is not None:
                s_set.discard(client_id)
                if not s_set:
                    self._session_clients.pop(session_hash, None)

    async def close_session_clients(self, session_hash: str, code: int = 4401) -> None:
        """Cierra inmediatamente los WebSockets ligados a una sesión revocada."""
        client_ids = list(self._session_clients.get(session_hash, set()))
        for cid in client_ids:
            ws = self._clients.get(cid)
            if ws is not None:
                try:
                    await ws.close(code=code)
                except Exception:
                    pass
            self.disconnect(cid)

    async def set_state(
        self,
        client_id: str,
        state: str,
        level: float = 0.0,
        status_text: str | None = None,
    ) -> None:
        st = self._client_states.get(client_id)
        if st is None:
            return
        st["state"] = state
        st["level"] = max(0.0, min(1.0, level))
        if status_text is not None:
            st["status_text"] = status_text
        await self.send_state(client_id)

    async def set_level(self, client_id: str, level: float) -> None:
        st = self._client_states.get(client_id)
        if st is None:
            return
        st["level"] = max(0.0, min(1.0, level))
        await self.send_state(client_id)

    async def send_state(self, client_id: str) -> None:
        await self.send_event(client_id, self._payload(client_id))

    async def send_event(self, client_id: str, payload: dict[str, Any]) -> None:
        """Envía un evento únicamente al cliente WebSocket específico."""
        ws = self._clients.get(client_id)
        if ws is None:
            return
        try:
            await ws.send_json(payload)
        except Exception:
            self.disconnect(client_id)


def _request_proto_and_host(request_or_ws: Request | WebSocket) -> tuple[str, str]:
    proto = (
        request_or_ws.headers.get("x-forwarded-proto")
        or request_or_ws.url.scheme
        or "http"
    ).split(",")[0].strip()
    host = (
        request_or_ws.headers.get("x-forwarded-host")
        or request_or_ws.headers.get("host")
        or request_or_ws.url.netloc
    ).split(",")[0].strip()
    return proto, host


def _normalize_host(host: str) -> str:
    h = host.strip().lower()
    if h.endswith(":80"):
        h = h[:-3]
    elif h.endswith(":443"):
        h = h[:-4]
    return h


def _is_valid_origin(request_or_ws: Request | WebSocket, public_base_url: str) -> bool:
    origin = request_or_ws.headers.get("origin", "").strip()
    if not origin:
        return True
    parsed_origin = urlparse(origin)
    origin_host = _normalize_host(parsed_origin.netloc)
    if not origin_host:
        return False

    _, req_host = _request_proto_and_host(request_or_ws)
    allowed_hosts = {_normalize_host(req_host)}
    if public_base_url:
        pub_host = _normalize_host(urlparse(public_base_url).netloc)
        if pub_host:
            allowed_hosts.add(pub_host)
    return origin_host in allowed_hosts


def _build_redirect_uri(request: Request, public_base_url: str) -> str:
    if public_base_url:
        base = public_base_url.rstrip("/")
        if base.endswith("/api/auth/google/callback"):
            return base
        return f"{base}/api/auth/google/callback"
    proto, host = _request_proto_and_host(request)
    return f"{proto}://{host}/api/auth/google/callback"


def _set_session_cookie(
    response: Response,
    token: str,
    request: Request,
    persistent: bool = True,
    public_base_url: str = "",
) -> None:
    proto, _ = _request_proto_and_host(request)
    is_https = proto == "https" or public_base_url.startswith("https://")
    cookie_kwargs: dict[str, Any] = {
        "key": SESSION_COOKIE,
        "value": token,
        "httponly": True,
        "samesite": "lax",
        "secure": is_https,
        "path": "/",
    }
    if persistent:
        cookie_kwargs["max_age"] = SESSION_MAX_AGE_SECONDS
    response.set_cookie(**cookie_kwargs)


def _extract_session_token(request: Request) -> str:
    cookie_tok = request.cookies.get(SESSION_COOKIE, "").strip()
    if cookie_tok:
        return cookie_tok
    auth_header = request.headers.get("authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return ""


def _sign_oauth_state(prefix: str, secret: str) -> str:
    ts = str(int(time.time()))
    nonce = secrets.token_urlsafe(12)
    body = f"{prefix}{ts}.{nonce}"
    sig = hmac.new(secret.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"{body}.{sig}"


def _verify_oauth_state(state: str, cookie_state: str, secret: str) -> bool:
    if not state:
        return False
    if cookie_state and hmac.compare_digest(state, cookie_state):
        return True
    # Respaldo firmado por tiempo si el navegador móvil bloqueó la cookie temporal OAuth
    parts = state.split(".")
    if len(parts) != 4:
        return False
    prefix_ts = f"{parts[0]}.{parts[1]}"
    nonce = parts[2]
    sig = parts[3]
    body = f"{prefix_ts}.{nonce}"
    expected = hmac.new(secret.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(sig, expected):
        return False
    try:
        issued_at = int(parts[1])
    except ValueError:
        return False
    return 0 <= (time.time() - issued_at) <= 900


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def create_app(
    hub: FaceHub,
    store: UserStore,
    on_action: Callable[[UserRecord, str, dict[str, Any]], Awaitable[None]],
    on_client_disconnected: Callable[[str], Awaitable[None]],
    on_profile_updated: Callable[[UserRecord], Awaitable[None]],
    on_history_cleared: Callable[[int], Awaitable[None]],
    on_device_chat: Optional[
        Callable[[UserRecord, str, str, Optional[int]], Awaitable[dict[str, Any]]]
    ] = None,
    on_productivity_changed: Optional[Callable[[int], Awaitable[None]]] = None,
    google_client_id: str = "",
    google_client_secret: str = "",
    public_base_url: str = "",
    session_secret: str = "",
    device_api_key: str = "",
    usage_config: Optional[dict[str, Any]] = None,
) -> FastAPI:
    """Crea la aplicación FastAPI con Google OAuth, perfiles, métricas de uso, /api/chat y /ws."""
    app = FastAPI(title="Chuzy Voice Assistant")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    google_enabled = bool(google_client_id and google_client_secret)
    oauth_hmac_secret = session_secret or secrets.token_urlsafe(32)
    rate_limiter = _AuthRateLimiter(max_attempts=15, window_seconds=300)
    u_cfg = usage_config or {}
    daily_limit = int(u_cfg.get("daily_limit", 50))
    price_in = float(u_cfg.get("price_input_per_1m", 0.075))
    price_out = float(u_cfg.get("price_output_per_1m", 0.30))
    price_tts = float(u_cfg.get("price_tts_per_1m_chars", 4.00))

    @app.middleware("http")
    async def disable_static_cache(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    def get_current_user(request: Request) -> Optional[UserRecord]:
        token = _extract_session_token(request)
        return store.get_user_by_session(token)

    def require_user(request: Request) -> UserRecord:
        if not _is_valid_origin(request, public_base_url):
            raise HTTPException(status_code=403, detail="Origen no autorizado.")
        user = get_current_user(request)
        if user is None:
            raise HTTPException(status_code=401, detail="Sesión no iniciada.")
        return user

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(
            STATIC_DIR / "index.html",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
            },
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "audio_mode": hub.audio_mode}

    @app.get("/api/auth/me")
    async def auth_me(request: Request, response: Response) -> dict[str, Any]:
        token = _extract_session_token(request)
        user = store.get_user_by_session(token) if token else None
        usage_data = None
        if user is not None and token:
            # Renueva cookie de forma deslizante para mantener la sesión viva en el dispositivo
            _set_session_cookie(response, token, request, persistent=True, public_base_url=public_base_url)
            usage_data = store.get_usage_summary(
                user.id,
                daily_limit=daily_limit,
                price_input_per_1m=price_in,
                price_output_per_1m=price_out,
                price_tts_per_1m_chars=price_tts,
            )
        return {
            "authenticated": user is not None,
            "user": user.to_public_dict() if user is not None else None,
            "session_token": token if (user is not None and token) else "",
            "usage": usage_data,
            "active_timer": store.get_active_timer(user.id) if user is not None else None,
            "pending_tasks_count": store.count_pending_tasks(user.id) if user is not None else 0,
            "allowed_voices": list(ALLOWED_VOICES),
            "audio_mode": hub.audio_mode,
            "google_oauth_enabled": google_enabled,
            "google_redirect_uri": _build_redirect_uri(request, public_base_url),
        }

    @app.get("/api/auth/google/login")
    async def google_login(request: Request, popup: int = 0) -> Response:
        if not google_enabled:
            return RedirectResponse(url="/?auth_error=google_not_configured", status_code=302)

        prefix = "p." if popup else "r."
        oauth_state = _sign_oauth_state(prefix, oauth_hmac_secret)
        redirect_uri = _build_redirect_uri(request, public_base_url)
        print(f"[Auth Google] redirect_uri = {redirect_uri}", flush=True)
        params = urlencode(
            {
                "client_id": google_client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": oauth_state,
                "prompt": "select_account",
            }
        )
        resp = RedirectResponse(
            url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}",
            status_code=302,
        )
        proto, _ = _request_proto_and_host(request)
        resp.set_cookie(
            key=OAUTH_STATE_COOKIE,
            value=oauth_state,
            httponly=True,
            samesite="lax",
            secure=(proto == "https" or public_base_url.startswith("https://")),
            max_age=900,
            path="/",
        )
        return resp

    @app.get("/api/auth/google/callback")
    async def google_callback(
        request: Request,
        code: str = "",
        state: str = "",
        error: str = "",
    ) -> Response:
        if error:
            return RedirectResponse(url="/?auth_error=google_cancelled", status_code=302)

        cookie_state = request.cookies.get(OAUTH_STATE_COOKIE, "")
        if not _verify_oauth_state(state, cookie_state, oauth_hmac_secret):
            return RedirectResponse(url="/?auth_error=google_state_invalid", status_code=302)

        if not code or not google_enabled:
            return RedirectResponse(url="/?auth_error=google_failed", status_code=302)

        redirect_uri = _build_redirect_uri(request, public_base_url)

        def _exchange_and_fetch() -> dict[str, Any]:
            token_resp = requests.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": google_client_id,
                    "client_secret": google_client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=15,
            )
            token_resp.raise_for_status()
            access_token = token_resp.json().get("access_token", "")
            if not access_token:
                raise RuntimeError("No se recibió access_token de Google.")

            info_resp = requests.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=15,
            )
            info_resp.raise_for_status()
            return info_resp.json()

        try:
            userinfo = await asyncio.to_thread(_exchange_and_fetch)
            user = store.upsert_google_user(
                google_sub=str(userinfo.get("sub", "")),
                email=str(userinfo.get("email", "")),
                display_name=str(userinfo.get("name", "")),
                avatar_url=str(userinfo.get("picture", "")),
                email_verified=bool(userinfo.get("email_verified", True)),
            )
        except Exception as exc:
            print(f"[Auth Google Error]: {exc}")
            return RedirectResponse(url="/?auth_error=google_failed", status_code=302)

        old_token = _extract_session_token(request)
        if old_token:
            store.delete_session(old_token)
            await hub.close_session_clients(hash_session_token(old_token))

        session_token = store.create_session(user.id)
        if state.startswith("p."):
            html = """<!DOCTYPE html>
<html lang="es"><body style="background:#000;color:#00E5FF;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
<p>Sesión iniciada. Regresando a Chuzy...</p>
<script>
try { if (window.opener) window.opener.postMessage({type:"chuzy_google_auth_ok"}, window.location.origin); } catch(_) {}
try { var bc = new BroadcastChannel("chuzy_auth"); bc.postMessage("ok"); bc.close(); } catch(_) {}
try { localStorage.setItem("chuzy_auth_ts", String(Date.now())); } catch(_) {}
window.close();
setTimeout(function(){ window.location.replace("/"); }, 350);
</script></body></html>"""
            resp: Response = HTMLResponse(content=html)
        else:
            resp = RedirectResponse(url="/", status_code=302)
        resp.delete_cookie(key=OAUTH_STATE_COOKIE, path="/")
        _set_session_cookie(resp, session_token, request, persistent=True, public_base_url=public_base_url)
        return resp

    @app.post("/api/auth/register")
    async def auth_register(
        body: RegisterRequest,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        if not _is_valid_origin(request, public_base_url):
            raise HTTPException(status_code=403, detail="Origen no autorizado.")
        if not rate_limiter.check_and_record(f"reg:{_client_ip(request)}"):
            raise HTTPException(
                status_code=429,
                detail="Demasiados intentos. Espera unos minutos antes de volver a intentar.",
            )

        try:
            user = store.register_user(
                username=body.username,
                password=body.password,
                display_name=body.display_name,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        old_token = _extract_session_token(request)
        if old_token:
            store.delete_session(old_token)
            await hub.close_session_clients(hash_session_token(old_token))

        token = store.create_session(user.id)
        _set_session_cookie(response, token, request, persistent=body.remember_me, public_base_url=public_base_url)
        return {
            "user": user.to_public_dict(),
            "session_token": token,
            "persistent": body.remember_me,
            "allowed_voices": list(ALLOWED_VOICES),
        }

    @app.post("/api/auth/login")
    async def auth_login(
        body: LoginRequest,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        if not _is_valid_origin(request, public_base_url):
            raise HTTPException(status_code=403, detail="Origen no autorizado.")
        if not rate_limiter.check_and_record(f"login:{_client_ip(request)}"):
            raise HTTPException(
                status_code=429,
                detail="Demasiados intentos de inicio de sesión. Espera unos minutos.",
            )

        user = store.authenticate(body.username, body.password)
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Usuario o contraseña incorrectos.",
            )

        old_token = _extract_session_token(request)
        if old_token:
            store.delete_session(old_token)
            await hub.close_session_clients(hash_session_token(old_token))

        token = store.create_session(user.id)
        _set_session_cookie(response, token, request, persistent=body.remember_me, public_base_url=public_base_url)
        return {
            "user": user.to_public_dict(),
            "session_token": token,
            "persistent": body.remember_me,
            "allowed_voices": list(ALLOWED_VOICES),
        }

    @app.post("/api/auth/logout")
    async def auth_logout(request: Request, response: Response) -> dict[str, bool]:
        if not _is_valid_origin(request, public_base_url):
            raise HTTPException(status_code=403, detail="Origen no autorizado.")
        token = _extract_session_token(request)
        if token:
            store.delete_session(token)
            await hub.close_session_clients(hash_session_token(token))
        response.delete_cookie(key=SESSION_COOKIE, path="/")
        return {"ok": True}

    @app.put("/api/profile")
    async def update_profile(
        body: ProfileUpdateRequest,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        from llm import resolve_city_coordinates

        user = require_user(request)
        loc_name = body.location_name
        loc_lat = body.location_lat
        loc_lon = body.location_lon
        if loc_name is not None and loc_name.strip() and (loc_lat is None or loc_lon is None):
            resolved = await asyncio.to_thread(resolve_city_coordinates, loc_name.strip())
            if resolved is not None:
                loc_name = resolved.name
                loc_lat = resolved.lat
                loc_lon = resolved.lon

        try:
            updated = store.update_user_profile(
                user_id=user.id,
                display_name=body.display_name,
                tts_voice=body.tts_voice,
                custom_notes=body.custom_notes,
                face_color=body.face_color,
                face_hat=body.face_hat,
                face_mustache=body.face_mustache,
                face_visor=body.face_visor,
                location_name=loc_name,
                location_lat=loc_lat,
                location_lon=loc_lon,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Emite token actualizado para que preferencias y voz sobrevivan reinicios en la nube
        new_token = store.create_session(updated.id)
        _set_session_cookie(response, new_token, request, persistent=True, public_base_url=public_base_url)
        await on_profile_updated(updated)
        return {"user": updated.to_public_dict(), "session_token": new_token}

    @app.post("/api/location")
    async def save_location_api(
        body: LocationSaveRequest,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        from llm import reverse_geocode_coords

        user = require_user(request)
        if not (-90.0 <= body.lat <= 90.0 and -180.0 <= body.lon <= 180.0):
            raise HTTPException(status_code=400, detail="Coordenadas fuera de rango.")
        label = (body.location_name or "").strip()
        if not label:
            label = await asyncio.to_thread(reverse_geocode_coords, body.lat, body.lon)
        updated = store.update_user_location(user.id, label, body.lat, body.lon)
        new_token = store.create_session(updated.id)
        _set_session_cookie(response, new_token, request, persistent=True, public_base_url=public_base_url)
        await on_profile_updated(updated)
        return {"user": updated.to_public_dict(), "session_token": new_token}

    @app.get("/api/history")
    async def get_history(request: Request) -> dict[str, Any]:
        user = require_user(request)
        messages = store.get_recent_messages(user.id, limit=40)
        return {"messages": messages}

    @app.post("/api/history/clear")
    async def clear_history(request: Request) -> dict[str, bool]:
        user = require_user(request)
        store.clear_messages(user.id)
        await on_history_cleared(user.id)
        return {"ok": True}

    @app.get("/api/usage")
    async def get_usage(request: Request) -> dict[str, Any]:
        user = require_user(request)
        return store.get_usage_summary(
            user.id,
            daily_limit=daily_limit,
            price_input_per_1m=price_in,
            price_output_per_1m=price_out,
            price_tts_per_1m_chars=price_tts,
        )

    @app.post("/api/chat")
    async def device_chat(body: ChatApiRequest, request: Request) -> dict[str, Any]:
        if not _is_valid_origin(request, public_base_url):
            raise HTTPException(status_code=403, detail="Origen no autorizado.")

        user = get_current_user(request)
        if user is None:
            # Permite llave dedicada para hardware IoT (ESP32-S3 / Raspberry Pi) sin cookies
            x_key = request.headers.get("x-device-key", "").strip()
            bearer = _extract_session_token(request)
            presented = x_key or bearer
            if device_api_key and presented and hmac.compare_digest(presented, device_api_key):
                user = store.get_or_create_device_user(body.device_id or "esp32")

        if user is None:
            raise HTTPException(status_code=401, detail="No autorizado.")
        if not body.texto.strip():
            raise HTTPException(status_code=400, detail="El campo 'texto' no puede estar vacío.")
        if on_device_chat is None:
            raise HTTPException(status_code=503, detail="Servicio de chat no disponible.")

        client_ip = _extract_client_ip(request)
        try:
            return await on_device_chat(
                user,
                body.texto.strip(),
                body.timezone.strip(),
                body.utc_offset_minutes,
                location_lat=body.location_lat,
                location_lon=body.location_lon,
                client_ip=client_ip,
            )
        except TypeError:
            return await on_device_chat(
                user,
                body.texto.strip(),
                body.timezone.strip(),
                body.utc_offset_minutes,
            )

    @app.get("/api/tasks")
    async def list_tasks_api(request: Request) -> dict[str, Any]:
        user = require_user(request)
        return {
            "tasks": store.list_tasks(user.id),
            "pending_count": store.count_pending_tasks(user.id),
        }

    @app.post("/api/tasks")
    async def create_task_api(body: TaskCreateRequest, request: Request) -> dict[str, Any]:
        user = require_user(request)
        try:
            task = store.create_task(user.id, body.title, priority=body.priority, due_at=body.due_at)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"task": task}

    @app.patch("/api/tasks/{task_id}")
    async def update_task_api(task_id: int, body: TaskUpdateRequest, request: Request) -> dict[str, Any]:
        user = require_user(request)
        updated = store.update_task(
            user.id, task_id, title=body.title, status=body.status, priority=body.priority
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Tarea no encontrada.")
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"task": updated}

    @app.delete("/api/tasks/{task_id}")
    async def delete_task_api(task_id: int, request: Request) -> dict[str, bool]:
        user = require_user(request)
        if not store.delete_task(user.id, task_id):
            raise HTTPException(status_code=404, detail="Tarea no encontrada.")
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"ok": True}

    @app.get("/api/habits")
    async def list_habits_api(request: Request) -> dict[str, Any]:
        user = require_user(request)
        return {"habits": store.list_habits(user.id)}

    @app.post("/api/habits")
    async def create_habit_api(body: HabitCreateRequest, request: Request) -> dict[str, Any]:
        user = require_user(request)
        try:
            habit = store.create_habit(user.id, body.name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"habit": habit}

    @app.post("/api/habits/{habit_id}/checkin")
    async def checkin_habit_api(habit_id: int, request: Request) -> dict[str, Any]:
        user = require_user(request)
        habit = store.checkin_habit(user.id, habit_id)
        if habit is None:
            raise HTTPException(status_code=404, detail="Hábito no encontrado.")
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"habit": habit}

    @app.delete("/api/habits/{habit_id}")
    async def delete_habit_api(habit_id: int, request: Request) -> dict[str, bool]:
        user = require_user(request)
        if not store.delete_habit(user.id, habit_id):
            raise HTTPException(status_code=404, detail="Hábito no encontrado.")
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"ok": True}

    @app.get("/api/timers/active")
    async def get_active_timer_api(request: Request) -> dict[str, Any]:
        user = require_user(request)
        return {"active_timer": store.get_active_timer(user.id)}

    @app.post("/api/timers")
    async def start_timer_api(body: TimerCreateRequest, request: Request) -> dict[str, Any]:
        user = require_user(request)
        mins = max(1, min(180, int(body.duration_minutes)))
        timer = store.start_timer(user.id, mins * 60, label=body.label, mode=body.mode)
        if on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"active_timer": timer}

    @app.post("/api/timers/cancel")
    async def cancel_timer_api(request: Request) -> dict[str, bool]:
        user = require_user(request)
        cancelled = store.cancel_active_timer(user.id)
        if cancelled and on_productivity_changed is not None:
            await on_productivity_changed(user.id)
        return {"ok": True, "cancelled": cancelled}

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        if not _is_valid_origin(websocket, public_base_url):
            await websocket.accept()
            await websocket.close(code=4403)
            return

        token = websocket.cookies.get(SESSION_COOKIE, "").strip()
        user = store.get_user_by_session(token) if token else None

        if user is None:
            # Si el navegador/WebView omitió la cookie en el handshake WS, aceptamos auth por mensaje
            await websocket.accept()
            try:
                await websocket.send_json({"type": "auth_required"})
                auth_msg = await asyncio.wait_for(websocket.receive_json(), timeout=6.0)
                if isinstance(auth_msg, dict) and auth_msg.get("action") == "auth":
                    token = str(auth_msg.get("token", "")).strip()
                    user = store.get_user_by_session(token) if token else None
            except Exception:
                user = None

            if user is None:
                try:
                    await websocket.close(code=4401)
                except Exception:
                    pass
                return

            session_hash = hash_session_token(token)
            client_id = uuid.uuid4().hex
            hub._clients[client_id] = websocket
            hub._client_user[client_id] = user.id
            hub._client_session[client_id] = session_hash
            hub.set_client_ip(client_id, _extract_client_ip(websocket))
            hub._client_states[client_id] = hub._default_state()
            hub._user_clients.setdefault(user.id, set()).add(client_id)
            hub._session_clients.setdefault(session_hash, set()).add(client_id)
            await websocket.send_json(hub._payload(client_id))
            await websocket.send_json({
                "type": "ws_ready",
                "active_timer": store.get_active_timer(user.id),
                "pending_tasks_count": store.count_pending_tasks(user.id),
            })
        else:
            session_hash = hash_session_token(token)
            client_id = await hub.connect(websocket, user.id, session_hash)
            await websocket.send_json({
                "type": "ws_ready",
                "active_timer": store.get_active_timer(user.id),
                "pending_tasks_count": store.count_pending_tasks(user.id),
            })

        try:
            while True:
                data = await websocket.receive_json()
                if isinstance(data, dict):
                    action = str(data.get("action", "")).strip()
                    if not action or action == "auth":
                        continue
                    fresh_user = store.get_user_by_session(token)
                    if fresh_user is None:
                        await websocket.close(code=4401)
                        break
                    await on_action(fresh_user, client_id, data)
        except WebSocketDisconnect:
            pass
        except Exception:
            pass
        finally:
            hub.disconnect(client_id)
            await on_client_disconnected(client_id)

    return app
