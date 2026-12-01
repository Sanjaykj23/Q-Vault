"""Bank statement schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class StatementLineItem(BaseModel):
    date: datetime
    reference_id: str
    description: str
    debit_paise: int
    credit_paise: int
    running_balance_paise: int


class StatementResponse(BaseModel):
    account_id: uuid.UUID
    customer_name: str
    masked_account_number: str
    account_type: str
    currency: str
    period_start: datetime
    period_end: datetime
    opening_balance_paise: int
    closing_balance_paise: int
    items: list[StatementLineItem]
