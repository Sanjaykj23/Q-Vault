"""Payment transfer request and receipt schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class TransferRequest(BaseModel):
    sender_account_id: uuid.UUID | None = None
    receiver_account_number: str = Field(min_length=10, max_length=32)
    amount_paise: int = Field(gt=0, le=10_000_000)
    currency: str = Field(default="INR", pattern="^INR$")
    description: str = Field(default="", max_length=255)
    idempotency_key: str = Field(min_length=8, max_length=128)
    crypto_envelope_ref: str | None = Field(default=None, max_length=128)
    pqc_session_id: str | None = Field(default=None, max_length=128)


class TransferReceiptResponse(BaseModel):
    transaction_id: uuid.UUID
    reference_id: str
    status: str
    sender_account_id: uuid.UUID
    sender_masked_account: str
    receiver_account_id: uuid.UUID
    receiver_masked_account: str
    amount_paise: int
    currency: str
    description: str
    idempotency_key: str | None
    crypto_envelope_ref: str | None
    idempotent_replay: bool = False
    created_at: datetime
    completed_at: datetime | None
