"""WebSocket employee chat notification helpers."""

from __future__ import annotations

import uuid
from typing import Any

from app.websocket.manager import ws_manager


async def broadcast_conversation_message(
    participant_ids: list[uuid.UUID],
    message_payload: dict[str, Any],
) -> None:
    """Deliver encrypted message notification ONLY to authorized conversation participants."""
    await ws_manager.send_to_users(
        participant_ids,
        {"type": "NEW_MESSAGE", "data": message_payload},
    )
