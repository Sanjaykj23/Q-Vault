"""Internal employee encrypted messaging REST and WebSocket endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authentication import ACCESS_COOKIE_NAME, authenticate_websocket_token
from app.core.authorization import has_permission, require_permissions
from app.database import get_db, get_session_factory
from app.models.user import User
from app.schemas.message import (
    ConversationResponse,
    CreateConversationRequest,
    MessageResponse,
    SendMessageRequest,
)
from app.services.messaging_service import (
    create_conversation,
    get_conversation_messages,
    list_user_conversations,
    send_employee_message,
)
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Employee Messaging"])


@router.get("/messages", response_model=list[ConversationResponse])
async def list_conversations(
    current_user: User = Depends(require_permissions("messages:access")),
    db: AsyncSession = Depends(get_db),
) -> list[ConversationResponse]:
    return await list_user_conversations(db, user=current_user)


@router.post("/messages/conversations", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_new_conversation(
    payload: CreateConversationRequest,
    request: Request,
    current_user: User = Depends(require_permissions("messages:access")),
    db: AsyncSession = Depends(get_db),
) -> ConversationResponse:
    return await create_conversation(
        db,
        creator=current_user,
        req=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def post_message(
    payload: SendMessageRequest,
    request: Request,
    current_user: User = Depends(require_permissions("messages:access")),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    return await send_employee_message(
        db,
        sender=current_user,
        req=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/messages/{conversation_id}", response_model=list[MessageResponse])
async def get_messages_history(
    conversation_id: uuid.UUID,
    current_user: User = Depends(require_permissions("messages:access")),
    db: AsyncSession = Depends(get_db),
) -> list[MessageResponse]:
    return await get_conversation_messages(
        db, user=current_user, conversation_id=conversation_id
    )


@router.websocket("/ws/messages")
async def websocket_employee_messages(websocket: WebSocket) -> None:
    token = websocket.cookies.get(ACCESS_COOKIE_NAME) or websocket.query_params.get("token")
    factory = get_session_factory()
    async with factory() as db:
        try:
            user, _ = await authenticate_websocket_token(db, token=token)
            if not has_permission(user, "messages:access"):
                await websocket.close(code=4403, reason="Forbidden")
                return
        except Exception:
            await websocket.close(code=4401, reason="Unauthorized")
            return

    await ws_manager.connect_user(user.id, websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("action") == "ping":
                await websocket.send_json({"type": "PONG"})
                continue
            if data.get("action") == "send":
                async with factory() as db:
                    req = SendMessageRequest(
                        conversation_id=uuid.UUID(str(data["conversation_id"])),
                        content=str(data["content"]),
                        message_type=str(data.get("message_type", "TEXT")),
                    )
                    await send_employee_message(db, sender=user, req=req)
    except WebSocketDisconnect:
        await ws_manager.disconnect_user(user.id, websocket)
    except Exception:
        await ws_manager.disconnect_user(user.id, websocket)
