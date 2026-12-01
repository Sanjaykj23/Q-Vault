"""Bank account schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AccountResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    account_number: str
    masked_account_number: str
    account_type: str
    currency: str
    balance_paise: int
    status: str
    created_at: datetime


class AccountBalanceResponse(BaseModel):
    account_id: uuid.UUID
    masked_account_number: str
    currency: str
    balance_paise: int
    status: str
    as_of: datetime


class AccountSummaryDashboard(BaseModel):
    total_balance_paise: int
    currency: str
    accounts: list[AccountResponse]
    sent_this_month_paise: int
    received_this_month_paise: int


class CreateAccountRequest(BaseModel):
    account_type: str = Field(default="CURRENT", pattern="^(SAVINGS|CURRENT)$")
