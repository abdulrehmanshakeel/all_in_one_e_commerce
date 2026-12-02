import asyncio
import json
from typing import Set, Dict, Any, Optional
from fastapi import WebSocket


class BroadcastHub:
    def __init__(self):
        self.active_websockets: Set[WebSocket] = set()
        self.sse_queues: Set[asyncio.Queue] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    async def connect_ws(self, websocket: WebSocket):
        await websocket.accept()
        self.active_websockets.add(websocket)

    def disconnect_ws(self, websocket: WebSocket):
        self.active_websockets.discard(websocket)

    async def broadcast_ws(self, message: Dict[str, Any]):
        if not self.active_websockets:
            return
        payload = json.dumps(message)
        dead = set()
        for ws in list(self.active_websockets):
            try:
                await ws.send_text(payload)
            except Exception:
                dead.add(ws)
        self.active_websockets -= dead

    async def broadcast_sse(self, message: Dict[str, Any]):
        payload = json.dumps(message)
        dead = set()
        for q in list(self.sse_queues):
            try:
                q.put_nowait(payload)
            except Exception:
                dead.add(q)
        self.sse_queues -= dead

    async def broadcast_product_item(self, item: Dict[str, Any]):
        msg = {
            "event": "new_product",
            "data": item,
        }
        await self.broadcast_ws(msg)
        await self.broadcast_sse(msg)

    def push_from_sync(self, item: Dict[str, Any]):
        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast_product_item(item), self._loop)


hub = BroadcastHub()
