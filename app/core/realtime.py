"""WebSocket connection manager for real-time features."""
from __future__ import annotations

import asyncio
import logging
from typing import Dict, Set
from uuid import UUID
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: Dict[UUID, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, user_id: UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.setdefault(user_id, set()).add(websocket)

    async def disconnect(self, user_id: UUID, websocket: WebSocket) -> None:
        async with self._lock:
            conns = self._connections.get(user_id)
            if not conns:
                return
            conns.discard(websocket)
            if not conns:
                self._connections.pop(user_id, None)

    async def send_to_user(self, user_id: UUID, payload: dict) -> None:
        async with self._lock:
            conns = list(self._connections.get(user_id, set()))

        if not conns:
            return

        stale = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception as exc:
                logger.warning("WS send failed: %s", exc)
                stale.append(ws)

        if stale:
            async with self._lock:
                conns_set = self._connections.get(user_id, set())
                for ws in stale:
                    conns_set.discard(ws)
                if not conns_set:
                    self._connections.pop(user_id, None)

    async def broadcast(self, payload: dict) -> None:
        async with self._lock:
            users = list(self._connections.keys())
        for user_id in users:
            await self.send_to_user(user_id, payload)


notifications_manager = ConnectionManager()
chat_manager = ConnectionManager()
