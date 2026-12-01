"""Transaction lookup endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.user import User
from app.schemas.transaction import TransactionItemResponse
from app.services.transaction_service import get_transaction_detail

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("/{transaction_id}", response_model=TransactionItemResponse)
async def get_transaction(
    transaction_id: uuid.UUID,
    current_user: User = Depends(require_permissions("payments:read_own")),
    db: AsyncSession = Depends(get_db),
) -> TransactionItemResponse:
    return await get_transaction_detail(db, user=current_user, transaction_id=transaction_id)
