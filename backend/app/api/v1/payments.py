"""Payment transfers and payment history endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.user import User
from app.schemas.payment import TransferReceiptResponse, TransferRequest
from app.schemas.transaction import PaginatedTransactionsResponse, TransactionItemResponse
from app.services.payment_service import execute_internal_transfer
from app.services.transaction_service import get_transaction_detail, list_user_transactions

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/transfer", response_model=TransferReceiptResponse, status_code=status.HTTP_201_CREATED)
async def transfer_funds(
    payload: TransferRequest,
    request: Request,
    current_user: User = Depends(require_permissions("payments:transfer_own")),
    db: AsyncSession = Depends(get_db),
) -> TransferReceiptResponse:
    return await execute_internal_transfer(
        db,
        actor=current_user,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/history", response_model=PaginatedTransactionsResponse)
async def payment_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    direction: str | None = Query(default=None, pattern="^(DEBIT|CREDIT)$"),
    tx_status: str | None = Query(default=None, alias="status"),
    reference_id: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    current_user: User = Depends(require_permissions("payments:read_own")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedTransactionsResponse:
    return await list_user_transactions(
        db,
        user=current_user,
        direction=direction,
        status=tx_status,
        reference_id=reference_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )


@router.get("/{payment_id}", response_model=TransactionItemResponse)
async def get_payment(
    payment_id: uuid.UUID,
    current_user: User = Depends(require_permissions("payments:read_own")),
    db: AsyncSession = Depends(get_db),
) -> TransactionItemResponse:
    return await get_transaction_detail(db, user=current_user, transaction_id=payment_id)
