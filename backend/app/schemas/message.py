"""Internal employee messaging schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AttachmentMetadataInput(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=3, max_length=128)
    size_bytes: int = Field(gt=0, le=25_000_000)
    sha256_digest: str = Field(min_length=64, max_length=64)


class CreateConversationRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    conversation_type: str = Field(default="DIRECT", pattern="^(DIRECT|GROUP|DEPARTMENT)$")
    department: str | None = Field(default=None, max_length=100)
    participant_ids: list[uuid.UUID] = Field(min_length=1)


class SendMessageRequest(BaseModel):
    conversation_id: uuid.UUID
    content: str = Field(min_length=1, max_length=4000)
    message_type: str = Field(default="TEXT", pattern="^(TEXT|ALERT)$")
    attachments: list[AttachmentMetadataInput] = Field(default_factory=list)


class AttachmentMetadataResponse(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256_digest: str
    created_at: datetime


class MessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    sender_name: str
    sender_roles: list[str]
    content: str
    encryption_mode: str
    key_id: str
    message_type: str
    read_by: list[str]
    attachments: list[AttachmentMetadataResponse] = []
    created_at: datetime


class ConversationResponse(BaseModel):
    id: uuid.UUID
    title: str
    conversation_type: str
    department: str | None
    key_version: int
    participant_ids: list[uuid.UUID]
    participant_names: list[str]
    last_message_preview: str | None = None
    last_message_at: datetime | None = None
    created_at: datetime
