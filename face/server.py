"""Servidor FastAPI + WebSocket para sincronizar el rostro animado."""

from pathlib import Path
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"


class FaceHub:
    """Administra las pantallas conectadas por WebSocket y difunde estados."""

    def __init__(self, audio_mode: str = "local") -> None:
        self._connections: set[WebSocket] = set()
        self.audio_mode: str = audio_mode
        self.state: str = "idle"
        self.level: float = 0.0
        self.status_text: str = "Pulsa Espacio o toca la pantalla para hablar"

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)
        await websocket.send_json(self._payload())

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    def _payload(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "level": round(self.level, 3),
            "status_text": self.status_text,
            "audio_mode": self.audio_mode,
        }

    async def set_state(
        self,
        state: str,
        level: float = 0.0,
        status_text: str | None = None,
    ) -> None:
        self.state = state
        self.level = max(0.0, min(1.0, level))
        if status_text is not None:
            self.status_text = status_text
        await self.broadcast()

    async def set_level(self, level: float) -> None:
        self.level = max(0.0, min(1.0, level))
        await self.broadcast()

    async def _broadcast_payload(self, payload: dict[str, Any]) -> None:
        if not self._connections:
            return
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._connections.discard(ws)

    async def broadcast(self) -> None:
        await self._broadcast_payload(self._payload())

    async def broadcast_event(self, payload: dict[str, Any]) -> None:
        await self._broadcast_payload(payload)

    async def send_to(self, websocket: WebSocket, payload: dict[str, Any]) -> None:
        """Envía un evento únicamente a la conexión WebSocket que lo originó."""
        try:
            await websocket.send_json(payload)
        except Exception:
            self._connections.discard(websocket)


def create_app(
    hub: FaceHub,
    on_action: Callable[[dict[str, Any], WebSocket], Awaitable[None]],
) -> FastAPI:
    """Crea la aplicación FastAPI con la interfaz web y el canal WebSocket."""
    app = FastAPI(title="LOOI Voice Assistant Face")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "audio_mode": hub.audio_mode}

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await hub.connect(websocket)
        try:
            while True:
                data = await websocket.receive_json()
                if isinstance(data, dict) and str(data.get("action", "")).strip():
                    await on_action(data, websocket)
        except WebSocketDisconnect:
            hub.disconnect(websocket)
        except Exception:
            hub.disconnect(websocket)

    return app
