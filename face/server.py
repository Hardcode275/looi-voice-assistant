"""Servidor FastAPI + WebSocket con sesiones por usuario y Google OAuth."""

import asyncio
import hmac
from pathlib import Path
import secrets
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urlencode

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests

from storage import ALLOWED_VOICES, UserRecord, UserStore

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


class FaceHub:
    """Administra conexiones WebSocket y estado visual aislado por usuario."""

    def __init__(self, audio_mode: str = "local") -> None:
        self._user_connections: dict[int, set[WebSocket]] = {}
        self._user_states: dict[int, dict[str, Any]] = {}
        self.audio_mode: str = audio_mode

    def _default_state(self) -> dict[str, Any]:
        return {
            "state": "idle",
            "level": 0.0,
            "status_text": "Pulsa Espacio o toca la pantalla para hablar",
        }

    def get_state_name(self, user_id: int) -> str:
        return str(self._user_states.get(user_id, {}).get("state", "idle"))

    def _payload(self, user_id: int) -> dict[str, Any]:
        st = self._user_states.get(user_id) or self._default_state()
        return {
            "state": st["state"],
            "level": round(float(st["level"]), 3),
            "status_text": st["status_text"],
            "audio_mode": self.audio_mode,
        }

    async def connect(self, websocket: WebSocket, user_id: int) -> None:
        await websocket.accept()
        self._user_connections.setdefault(user_id, set()).add(websocket)
        self._user_states.setdefault(user_id, self._default_state())
        await websocket.send_json(self._payload(user_id))

    def disconnect(self, websocket: WebSocket, user_id: int) -> None:
        conns = self._user_connections.get(user_id)
        if conns is not None:
            conns.discard(websocket)
            if not conns:
                self._user_connections.pop(user_id, None)

    async def set_state(
        self,
        user_id: int,
        state: str,
        level: float = 0.0,
        status_text: str | None = None,
    ) -> None:
        st = self._user_states.setdefault(user_id, self._default_state())
        st["state"] = state
        st["level"] = max(0.0, min(1.0, level))
        if status_text is not None:
            st["status_text"] = status_text
        await self.broadcast(user_id)

    async def set_level(self, user_id: int, level: float) -> None:
        st = self._user_states.setdefault(user_id, self._default_state())
        st["level"] = max(0.0, min(1.0, level))
        await self.broadcast(user_id)

    async def _broadcast_payload(self, user_id: int, payload: dict[str, Any]) -> None:
        conns = self._user_connections.get(user_id)
        if not conns:
            return
        stale: list[WebSocket] = []
        for ws in list(conns):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws, user_id)

    async def broadcast(self, user_id: int) -> None:
        await self._broadcast_payload(user_id, self._payload(user_id))

    async def broadcast_event(self, user_id: int, payload: dict[str, Any]) -> None:
        await self._broadcast_payload(user_id, payload)

    async def send_to(self, user_id: int, websocket: WebSocket, payload: dict[str, Any]) -> None:
        """Envía un evento únicamente a la conexión WebSocket que lo originó."""
        try:
            await websocket.send_json(payload)
        except Exception:
            self.disconnect(websocket, user_id)


def _request_proto_and_host(request: Request) -> tuple[str, str]:
    proto = (
        request.headers.get("x-forwarded-proto") or request.url.scheme or "http"
    ).split(",")[0].strip()
    host = (
        request.headers.get("x-forwarded-host")
        or request.headers.get("host")
        or request.url.netloc
    ).split(",")[0].strip()
    return proto, host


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


def create_app(
    hub: FaceHub,
    store: UserStore,
    on_action: Callable[[UserRecord, dict[str, Any], WebSocket], Awaitable[None]],
    on_profile_updated: Callable[[UserRecord], Awaitable[None]],
    on_history_cleared: Callable[[int], Awaitable[None]],
    google_client_id: str = "",
    google_client_secret: str = "",
    public_base_url: str = "",
) -> FastAPI:
    """Crea la aplicación FastAPI con Google OAuth, perfiles y WebSocket por usuario."""
    app = FastAPI(title="Chuzy Voice Assistant")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    google_enabled = bool(google_client_id and google_client_secret)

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
    async def google_login(request: Request) -> Response:
        if not google_enabled:
            return RedirectResponse(url="/?auth_error=google_not_configured", status_code=302)

        oauth_state = secrets.token_urlsafe(24)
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
            )
        except Exception as exc:
            print(f"[Auth Google Error]: {exc}")
            return RedirectResponse(url="/?auth_error=google_failed", status_code=302)

        session_token = store.create_session(user.id)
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
        try:
            user = store.register_user(
                username=body.username,
                password=body.password,
                display_name=body.display_name,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        token = store.create_session(user.id)
        _set_session_cookie(response, token, request)
        return {"user": user.to_public_dict(), "allowed_voices": list(ALLOWED_VOICES)}

    @app.post("/api/auth/login")
    async def auth_login(
        body: LoginRequest,
        request: Request,
        response: Response,
    ) -> dict[str, Any]:
        user = store.authenticate(body.username, body.password)
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Usuario o contraseña incorrectos.",
            )
        token = store.create_session(user.id)
        _set_session_cookie(response, token, request)
        return {"user": user.to_public_dict(), "allowed_voices": list(ALLOWED_VOICES)}

    @app.post("/api/auth/logout")
    async def auth_logout(request: Request, response: Response) -> dict[str, bool]:
        token = request.cookies.get(SESSION_COOKIE, "")
        store.delete_session(token)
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
        token = websocket.cookies.get(SESSION_COOKIE, "")
        user = store.get_user_by_session(token)
        if user is None:
            await websocket.accept()
            await websocket.close(code=4401)
            return

        await hub.connect(websocket, user.id)
        try:
            while True:
                data = await websocket.receive_json()
                if isinstance(data, dict) and str(data.get("action", "")).strip():
                    fresh_user = store.get_user_by_session(token)
                    if fresh_user is None:
                        await websocket.close(code=4401)
                        break
                    await on_action(fresh_user, data, websocket)
        except WebSocketDisconnect:
            hub.disconnect(websocket, user.id)
        except Exception:
            hub.disconnect(websocket, user.id)

    return app
