"""
Internal Employee Messaging Service (Server-Mediated AES-256-GCM).

Clearly labelled as server-mediated authenticated encryption in Phase 1:
- Derives per-(conversation_id, key_version) keys via HKDF-SHA256 from a protected
  server-managed Message KEK stored outside PostgreSQL.
- Enforces strict participant membership before reading or sending in any conversation.
- Keeps QKD completely out of this module in Phase 1.
"""

from __future__ import annotations

import base64
import os
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import get_user_role_names
from app.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from app.crypto.aes_gcm import decrypt, encrypt
from app.crypto.hkdf import derive_key
from app.crypto.key_store import ProtectedKeyStore
from app.models.conversation import Conversation, ConversationParticipant
from app.models.employee_message import EmployeeMessage, MessageAttachment
from app.models.user import User
from app.schemas.message import (
    AttachmentMetadataResponse,
    ConversationResponse,
    CreateConversationRequest,
    MessageResponse,
    SendMessageRequest,
)
from app.services.audit_service import record_audit_log
from app.services.employee_service import EMPLOYEE_ROLES
from app.utils.time import utc_now
from app.websocket.employee_chat import broadcast_conversation_message

MESSAGE_KEK_ID = "qvault_employee_msg_kek_v1"
ENCRYPTION_MODE_LABEL = "SERVER_MEDIATED_AES_256_GCM"


def _get_or_init_message_kek(key_store: ProtectedKeyStore) -> bytes:
    try:
        return key_store.load_private_key(MESSAGE_KEK_ID)
    except Exception:
        kek = os.urandom(32)
        key_store.store_private_key(
            MESSAGE_KEK_ID,
            kek,
            metadata={"purpose": "employee-messaging-kek", "mode": ENCRYPTION_MODE_LABEL},
        )
        return kek


def _derive_conversation_key(
    key_store: ProtectedKeyStore,
    *,
    conversation_id: uuid.UUID,
    key_version: int,
) -> tuple[str, bytes]:
    kek = _get_or_init_message_kek(key_store)
    context = f"conv:{conversation_id}:v{key_version}".encode("utf-8")
    key = derive_key(kek, purpose="msg-encryption", transcript_hash=context, length=32)
    return f"msgkey-{conversation_id}-v{key_version}", key


async def _verify_membership(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Conversation:
    conv = (
        await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    ).scalar_one_or_none()
    if conv is None:
        raise NotFoundError("Conversation not found.")
    participant_ids = {p.user_id for p in conv.participants}
    if user_id not in participant_ids:
        raise AuthorizationError("You are not a participant in this conversation.")
    return conv


async def list_user_conversations(
    db: AsyncSession,
    *,
    user: User,
) -> list[ConversationResponse]:
    conv_ids = (
        await db.execute(
            select(ConversationParticipant.conversation_id).where(
                ConversationParticipant.user_id == user.id
            )
        )
    ).scalars().all()
    if not conv_ids:
        return []

    convs = (
        await db.execute(
            select(Conversation)
            .where(Conversation.id.in_(list(conv_ids)))
            .order_by(Conversation.updated_at.desc())
        )
    ).scalars().all()

    all_user_ids: set[uuid.UUID] = set()
    for c in convs:
        for p in c.participants:
            all_user_ids.add(p.user_id)
    users_map: dict[uuid.UUID, User] = {}
    if all_user_ids:
        rows = (
            await db.execute(select(User).where(User.id.in_(list(all_user_ids))))
        ).scalars().all()
        users_map = {u.id: u for u in rows}

    results: list[ConversationResponse] = []
    for c in convs:
        last_msg = (
            await db.execute(
                select(EmployeeMessage)
                .where(EmployeeMessage.conversation_id == c.id)
                .order_by(EmployeeMessage.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        p_ids = [p.user_id for p in c.participants]
        p_names = [users_map[uid].full_name for uid in p_ids if uid in users_map]
        results.append(
            ConversationResponse(
                id=c.id,
                title=c.title,
                conversation_type=c.conversation_type,
                department=c.department,
                key_version=c.key_version,
                participant_ids=p_ids,
                participant_names=p_names,
                last_message_preview="Encrypted message" if last_msg else None,
                last_message_at=last_msg.created_at if last_msg else None,
                created_at=c.created_at,
            )
        )
    return results


async def create_conversation(
    db: AsyncSession,
    *,
    creator: User,
    req: CreateConversationRequest,
    request_id: str | None = None,
) -> ConversationResponse:
    participant_set = set(req.participant_ids)
    participant_set.add(creator.id)

    users = (
        await db.execute(select(User).where(User.id.in_(list(participant_set))))
    ).scalars().all()
    if len(users) != len(participant_set):
        raise ValidationError("One or more participant user IDs do not exist.")
    for u in users:
        if not get_user_role_names(u).intersection(EMPLOYEE_ROLES):
            raise AuthorizationError(
                f"User '{u.full_name}' is not an authorized employee for internal messaging."
            )

    conv = Conversation(
        title=req.title.strip(),
        conversation_type=req.conversation_type,
        department=req.department,
        created_by=creator.id,
        key_version=1,
    )
    db.add(conv)
    await db.flush()

    for uid in participant_set:
        db.add(ConversationParticipant(conversation_id=conv.id, user_id=uid))

    await record_audit_log(
        db,
        actor_user_id=creator.id,
        action="CONVERSATION_CREATED",
        resource_type="CONVERSATION",
        resource_id=str(conv.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"conversation_type": req.conversation_type, "participant_count": len(participant_set)},
    )
    await db.commit()
    await db.refresh(conv)

    return ConversationResponse(
        id=conv.id,
        title=conv.title,
        conversation_type=conv.conversation_type,
        department=conv.department,
        key_version=conv.key_version,
        participant_ids=[u.id for u in users],
        participant_names=[u.full_name for u in users],
        created_at=conv.created_at,
    )


async def get_conversation_messages(
    db: AsyncSession,
    *,
    user: User,
    conversation_id: uuid.UUID,
) -> list[MessageResponse]:
    conv = await _verify_membership(db, conversation_id=conversation_id, user_id=user.id)
    msgs = (
        await db.execute(
            select(EmployeeMessage)
            .where(EmployeeMessage.conversation_id == conv.id)
            .order_by(EmployeeMessage.created_at.asc())
        )
    ).scalars().all()

    sender_ids = {m.sender_id for m in msgs}
    senders_map: dict[uuid.UUID, User] = {}
    if sender_ids:
        rows = (
            await db.execute(select(User).where(User.id.in_(list(sender_ids))))
        ).scalars().all()
        senders_map = {u.id: u for u in rows}

    key_store = ProtectedKeyStore()
    uid_str = str(user.id)
    responses: list[MessageResponse] = []
    updated_read = False

    for msg in msgs:
        # Derive key matching the version encoded in msg.key_id
        try:
            ver = int(msg.key_id.rsplit("-v", 1)[-1])
        except ValueError:
            ver = conv.key_version
        _, conv_key = _derive_conversation_key(
            key_store, conversation_id=conv.id, key_version=ver
        )
        aad = f"{conv.id}|{ver}|{msg.sender_id}".encode("utf-8")
        plaintext = decrypt(
            base64.b64decode(msg.encrypted_content),
            conv_key,
            base64.b64decode(msg.nonce),
            aad,
        ).decode("utf-8")

        read_list = list(msg.read_by or [])
        if uid_str not in read_list:
            read_list.append(uid_str)
            msg.read_by = read_list
            updated_read = True

        sender = senders_map.get(msg.sender_id)
        responses.append(
            MessageResponse(
                id=msg.id,
                conversation_id=msg.conversation_id,
                sender_id=msg.sender_id,
                sender_name=sender.full_name if sender else "Unknown",
                sender_roles=sorted(get_user_role_names(sender)) if sender else [],
                content=plaintext,
                encryption_mode=ENCRYPTION_MODE_LABEL,
                key_id=msg.key_id,
                message_type=msg.message_type,
                read_by=read_list,
                attachments=[
                    AttachmentMetadataResponse(
                        id=a.id,
                        filename=a.filename,
                        content_type=a.content_type,
                        size_bytes=a.size_bytes,
                        sha256_digest=a.sha256_digest,
                        created_at=a.created_at,
                    )
                    for a in msg.attachments
                ],
                created_at=msg.created_at,
            )
        )

    if updated_read:
        await db.commit()
    return responses


async def send_employee_message(
    db: AsyncSession,
    *,
    sender: User,
    req: SendMessageRequest,
    request_id: str | None = None,
) -> MessageResponse:
    conv = await _verify_membership(db, conversation_id=req.conversation_id, user_id=sender.id)

    key_store = ProtectedKeyStore()
    key_id, conv_key = _derive_conversation_key(
        key_store, conversation_id=conv.id, key_version=conv.key_version
    )
    aad = f"{conv.id}|{conv.key_version}|{sender.id}".encode("utf-8")
    nonce, ciphertext = encrypt(req.content.encode("utf-8"), conv_key, aad)

    now = utc_now()
    msg = EmployeeMessage(
        conversation_id=conv.id,
        sender_id=sender.id,
        encrypted_content=base64.b64encode(ciphertext).decode("ascii"),
        nonce=base64.b64encode(nonce).decode("ascii"),
        key_id=key_id,
        message_type=req.message_type,
        read_by=[str(sender.id)],
        created_at=now,
    )
    db.add(msg)
    await db.flush()

    att_responses: list[AttachmentMetadataResponse] = []
    for att in req.attachments:
        att_row = MessageAttachment(
            message_id=msg.id,
            filename=att.filename,
            content_type=att.content_type,
            size_bytes=att.size_bytes,
            sha256_digest=att.sha256_digest,
        )
        db.add(att_row)
        await db.flush()
        att_responses.append(
            AttachmentMetadataResponse(
                id=att_row.id,
                filename=att_row.filename,
                content_type=att_row.content_type,
                size_bytes=att_row.size_bytes,
                sha256_digest=att_row.sha256_digest,
                created_at=att_row.created_at,
            )
        )

    conv.updated_at = now
    await record_audit_log(
        db,
        actor_user_id=sender.id,
        action="EMPLOYEE_MESSAGE_SENT",
        resource_type="CONVERSATION",
        resource_id=str(conv.id),
        request_id=request_id,
        outcome="SUCCESS",
        metadata={"encryption_mode": ENCRYPTION_MODE_LABEL, "key_id": key_id},
    )
    await db.commit()

    resp = MessageResponse(
        id=msg.id,
        conversation_id=conv.id,
        sender_id=sender.id,
        sender_name=sender.full_name,
        sender_roles=sorted(get_user_role_names(sender)),
        content=req.content,
        encryption_mode=ENCRYPTION_MODE_LABEL,
        key_id=key_id,
        message_type=msg.message_type,
        read_by=msg.read_by,
        attachments=att_responses,
        created_at=msg.created_at,
    )

    participant_ids = [p.user_id for p in conv.participants]
    await broadcast_conversation_message(participant_ids, resp.model_dump(mode="json"))
    return resp
