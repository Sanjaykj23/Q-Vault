"""Authenticated WebSocket connection manager."""

from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class WebSocketConnectionManager:
    """Manages authenticated WebSocket connections for employee chat and security monitoring."""

    def __init__(self) -> None:
        self._user_connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)
        self._security_connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect_user(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._user_connections[user_id].add(websocket)

    async def disconnect_user(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        async with self._lock:
            conns = self._user_connections.get(user_id)
            if conns:
                conns.discard(websocket)
                if not conns:
                    self._user_connections.pop(user_id, None)

    async def send_to_users(self, user_ids: list[uuid.UUID], payload: dict[str, Any]) -> None:
        async with self._lock:
            targets: list[tuple[uuid.UUID, WebSocket]] = []
            for uid in user_ids:
                for ws in self._user_connections.get(uid, ()):
                    targets.append((uid, ws))

        stale: list[tuple[uuid.UUID, WebSocket]] = []
        for uid, ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append((uid, ws))

        if stale:
            async with self._lock:
                for uid, ws in stale:
                    conns = self._user_connections.get(uid)
                    if conns:
                        conns.discard(ws)

    async def connect_security_stream(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._security_connections.add(websocket)

    async def disconnect_security_stream(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._security_connections.discard(websocket)

    async def broadcast_security(self, payload: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._security_connections)
        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        if stale:
            async with self._lock:
                for ws in stale:
                    self._security_connections.discard(ws)


ws_manager = WebSocketConnectionManager()
