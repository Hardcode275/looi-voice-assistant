"""Servidor FastAPI + WebSocket con sesiones aisladas por cliente/usuario y seguridad reforzada."""

import asyncio
from collections import deque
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
SESSION_MAX_AGE_SECONDS = 30 * 24 * 3600


class RegisterRequest(BaseModel):
    username: str
    password: str
    display_name: str = ""


class LoginRequest(BaseModel):
    username: str
    password: str


class ProfileUpdateRequest(BaseModel):
    display_name: str
    tts_voice: str = "Orus"
    custom_notes: str = ""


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


class FaceHub:
    """Administra conexiones WebSocket y estado visual aislado por cliente."""

    def __init__(self, audio_mode: str = "local") -> None:
        self._clients: dict[str, WebSocket] = {}
        self._client_user: dict[str, int] = {}
        self._client_session: dict[str, str] = {}
        self._client_states: dict[str, dict[str, Any]] = {}
        self._user_clients: dict[int, set[str]] = {}
        self._session_clients: dict[str, set[str]] = {}
        self.audio_mode: str = audio_mode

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
        self._client_states[client_id] = self._default_state()
        self._user_clients.setdefault(user_id, set()).add(client_id)
        self._session_clients.setdefault(session_hash, set()).add(client_id)
        await websocket.send_json(self._payload(client_id))
        return client_id

    def disconnect(self, client_id: str) -> None:
        self._clients.pop(client_id, None)
        self._client_states.pop(client_id, None)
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


def _is_valid_origin(request_or_ws: Request | WebSocket, public_base_url: str) -> bool:
    origin = request_or_ws.headers.get("origin", "").strip()
    if not origin:
        return True
    parsed_origin = urlparse(origin)
    origin_host = parsed_origin.netloc.lower()
    if not origin_host:
        return False

    _, req_host = _request_proto_and_host(request_or_ws)
    allowed_hosts = {req_host.lower()}
    if public_base_url:
        pub_host = urlparse(public_base_url).netloc.lower()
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


def _set_session_cookie(response: Response, token: str, request: Request) -> None:
    proto, _ = _request_proto_and_host(request)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        secure=(proto == "https"),
        max_age=SESSION_MAX_AGE_SECONDS,
        path="/",
    )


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
    google_client_id: str = "",
    google_client_secret: str = "",
    public_base_url: str = "",
) -> FastAPI:
    """Crea la aplicación FastAPI con Google OAuth, perfiles, CSRF/Origin y WebSocket aislado."""
    app = FastAPI(title="Chuzy Voice Assistant")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    google_enabled = bool(google_client_id and google_client_secret)
    rate_limiter = _AuthRateLimiter(max_attempts=12, window_seconds=300)

    @app.middleware("http")
    async def disable_static_cache(request: Request, call_next):
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            response.headers["Pragma"] = "no-cache"
        return response

    def get_current_user(request: Request) -> Optional[UserRecord]:
        token = request.cookies.get(SESSION_COOKIE, "")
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
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "audio_mode": hub.audio_mode}

    @app.get("/api/auth/me")
    async def auth_me(request: Request) -> dict[str, Any]:
        user = get_current_user(request)
        return {
            "authenticated": user is not None,
            "user": user.to_public_dict() if user is not None else None,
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
        oauth_state = f"{prefix}{secrets.token_urlsafe(24)}"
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
            secure=(proto == "https"),
            max_age=600,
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
        if not state or not cookie_state or not hmac.compare_digest(state, cookie_state):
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
                email_verified=bool(userinfo.get("email_verified", False)),
            )
        except Exception as exc:
            print(f"[Auth Google Error]: {exc}")
            return RedirectResponse(url="/?auth_error=google_failed", status_code=302)

        old_token = request.cookies.get(SESSION_COOKIE, "")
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
        _set_session_cookie(resp, session_token, request)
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

        old_token = request.cookies.get(SESSION_COOKIE, "")
        if old_token:
            store.delete_session(old_token)
            await hub.close_session_clients(hash_session_token(old_token))

        token = store.create_session(user.id)
        _set_session_cookie(response, token, request)
        return {"user": user.to_public_dict(), "allowed_voices": list(ALLOWED_VOICES)}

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

        old_token = request.cookies.get(SESSION_COOKIE, "")
        if old_token:
            store.delete_session(old_token)
            await hub.close_session_clients(hash_session_token(old_token))

        token = store.create_session(user.id)
        _set_session_cookie(response, token, request)
        return {"user": user.to_public_dict(), "allowed_voices": list(ALLOWED_VOICES)}

    @app.post("/api/auth/logout")
    async def auth_logout(request: Request, response: Response) -> dict[str, bool]:
        if not _is_valid_origin(request, public_base_url):
            raise HTTPException(status_code=403, detail="Origen no autorizado.")
        token = request.cookies.get(SESSION_COOKIE, "")
        if token:
            store.delete_session(token)
            await hub.close_session_clients(hash_session_token(token))
        response.delete_cookie(key=SESSION_COOKIE, path="/")
        return {"ok": True}

    @app.put("/api/profile")
    async def update_profile(body: ProfileUpdateRequest, request: Request) -> dict[str, Any]:
        user = require_user(request)
        try:
            updated = store.update_user_profile(
                user_id=user.id,
                display_name=body.display_name,
                tts_voice=body.tts_voice,
                custom_notes=body.custom_notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        await on_profile_updated(updated)
        return {"user": updated.to_public_dict()}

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

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        if not _is_valid_origin(websocket, public_base_url):
            await websocket.accept()
            await websocket.close(code=4403)
            return

        token = websocket.cookies.get(SESSION_COOKIE, "")
        user = store.get_user_by_session(token)
        if user is None:
            await websocket.accept()
            await websocket.close(code=4401)
            return

        session_hash = hash_session_token(token)
        client_id = await hub.connect(websocket, user.id, session_hash)
        try:
            while True:
                data = await websocket.receive_json()
                if isinstance(data, dict) and str(data.get("action", "")).strip():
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
