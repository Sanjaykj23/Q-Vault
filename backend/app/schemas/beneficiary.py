"""Beneficiary schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CreateBeneficiaryRequest(BaseModel):
    nickname: str = Field(min_length=2, max_length=100)
    account_number: str = Field(min_length=10, max_length=32)


class BeneficiaryResponse(BaseModel):
    id: uuid.UUID
    nickname: str
    beneficiary_name: str
    account_number: str
    masked_account_number: str
    bank_code: str
    created_at: datetime
