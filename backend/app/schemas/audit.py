"""Audit log schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    sequence_number: int
    actor_user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    timestamp: datetime
    request_id: str | None
    outcome: str
    metadata: dict[str, Any]
    prev_hash: str
    entry_hash: str


class AuditChainVerificationResponse(BaseModel):
    valid: bool
    checked_entries: int
    total_entries: int
    broken_at_sequence: int | None
    checkpoint_hash: str
    limitation_note: str


class PaginatedAuditLogsResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int
    chain_verification: AuditChainVerificationResponse
