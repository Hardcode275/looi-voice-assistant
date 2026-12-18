"""Servidor FastAPI + WebSocket para sincronizar el rostro animado."""

from pathlib import Path
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).resolve().parent / "static"


class FaceHub:
    """Administra las pantallas conectadas por WebSocket y difunde estados."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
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

    async def broadcast(self) -> None:
        if not self._connections:
            return
        payload = self._payload()
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self._connections.discard(ws)


def create_app(
    hub: FaceHub,
    on_action: Callable[[str], Awaitable[None]],
) -> FastAPI:
    """Crea la aplicación FastAPI con la interfaz web y el canal WebSocket."""
    app = FastAPI(title="LOOI Voice Assistant Face")
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await hub.connect(websocket)
        try:
            while True:
                data = await websocket.receive_json()
                action = str(data.get("action", "")).strip()
                if action:
                    await on_action(action)
        except WebSocketDisconnect:
            hub.disconnect(websocket)
        except Exception:
            hub.disconnect(websocket)

    return app
