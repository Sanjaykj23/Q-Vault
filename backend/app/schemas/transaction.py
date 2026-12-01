"""Transaction and ledger history schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class LedgerEntryResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    entry_type: str
    amount_paise: int
    currency: str
    created_at: datetime


class TransactionItemResponse(BaseModel):
    id: uuid.UUID
    reference_id: str
    transaction_type: str
    status: str
    direction: str  # DEBIT | CREDIT | INTERNAL
    sender_account_id: uuid.UUID | None
    sender_masked_account: str | None
    receiver_account_id: uuid.UUID
    receiver_masked_account: str
    amount_paise: int
    currency: str
    description: str
    crypto_envelope_ref: str | None
    created_at: datetime
    completed_at: datetime | None
    ledger_entries: list[LedgerEntryResponse] = []


class PaginatedTransactionsResponse(BaseModel):
    items: list[TransactionItemResponse]
    total: int
    page: int
    page_size: int
