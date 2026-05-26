"""WebSocket endpoint replacing the old Laravel/Pusher realtime channels.

Clients connect to /ws/vendor/{vendor_id}?token=<jwt>. Each connection joins a
vendor-scoped channel; the campaign/webhook workers can publish events via the
`broadcaster` instance.
"""
import asyncio
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.security import decode_token

router = APIRouter(prefix="/ws", tags=["realtime"])


class VendorBroadcaster:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, vendor_id: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._connections[vendor_id].add(ws)

    async def disconnect(self, vendor_id: str, ws: WebSocket) -> None:
        async with self._lock:
            self._connections[vendor_id].discard(ws)
            if not self._connections[vendor_id]:
                self._connections.pop(vendor_id, None)

    async def broadcast(self, vendor_id: str, message: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections.get(vendor_id, ()))
        for ws in targets:
            try:
                await ws.send_json(message)
            except Exception:
                pass


broadcaster = VendorBroadcaster()


@router.websocket("/vendor/{vendor_id}")
async def vendor_socket(ws: WebSocket, vendor_id: str, token: str | None = None):
    if not token:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    try:
        payload = decode_token(token)
    except ValueError:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    if payload.get("type") != "access" or payload.get("vendor_id") != vendor_id:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await broadcaster.connect(vendor_id, ws)
    try:
        await ws.send_json({"event": "connected", "vendor_id": vendor_id})
        while True:
            # Keep alive: echo pings for now.
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        await broadcaster.disconnect(vendor_id, ws)
