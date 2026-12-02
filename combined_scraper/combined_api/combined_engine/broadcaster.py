import asyncio
import json
from typing import Any, Dict, List


class BroadcastHub:
    """Manages active WebSocket & SSE subscribers for live multi-platform updates."""

    def __init__(self) -> None:
        self.clients: List[Any] = []
        self.sse_clients: List[asyncio.Queue] = []

    async def connect(self, websocket: Any) -> None:
        await websocket.accept()
        self.clients.append(websocket)

    def disconnect(self, websocket: Any) -> None:
        if websocket in self.clients:
            self.clients.remove(websocket)

    async def broadcast(self, event: str, data: Dict[str, Any]) -> None:
        payload = json.dumps({"event": event, "data": data})
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

        for q in list(self.sse_clients):
            try:
                q.put_nowait(payload)
            except Exception:
                pass


hub = BroadcastHub()
