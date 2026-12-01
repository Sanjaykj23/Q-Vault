"""WebSocket security event broadcaster for Security Auditor & Admin consoles."""

from __future__ import annotations

from typing import Any

from app.websocket.manager import ws_manager


async def broadcast_security_event(event_payload: dict[str, Any]) -> None:
    """Broadcast real-time security event notification to authorized auditor WebSockets."""
    await ws_manager.broadcast_security({"type": "SECURITY_EVENT", "data": event_payload})
