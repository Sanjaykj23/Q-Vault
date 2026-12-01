"""Customer bank account endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.schemas.account import (
    AccountBalanceResponse,
    AccountResponse,
    AccountSummaryDashboard,
    CreateAccountRequest,
)
from app.schemas.transaction import PaginatedTransactionsResponse
from app.services.account_service import (
    create_additional_account,
    get_monthly_flow_totals,
    get_owned_account,
    list_user_accounts,
)
from app.services.transaction_service import list_user_transactions
from app.utils.ids import mask_account_number
from app.utils.time import utc_now

router = APIRouter(prefix="/accounts", tags=["Accounts"])


def _map_account(a: Account) -> AccountResponse:
    return AccountResponse(
        id=a.id,
        user_id=a.user_id,
        account_number=a.account_number,
        masked_account_number=mask_account_number(a.account_number),
        account_type=a.account_type,
        currency=a.currency,
        balance_paise=a.balance_paise,
        status=a.status,
        created_at=a.created_at,
    )


@router.get("", response_model=list[AccountResponse])
async def get_accounts(
    current_user: User = Depends(require_permissions("accounts:read_own")),
    db: AsyncSession = Depends(get_db),
) -> list[AccountResponse]:
    accounts = await list_user_accounts(db, user=current_user)
    return [_map_account(a) for a in accounts]


@router.post("", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
async def open_account(
    payload: CreateAccountRequest,
    request: Request,
    current_user: User = Depends(require_permissions("accounts:read_own")),
    db: AsyncSession = Depends(get_db),
) -> AccountResponse:
    acct = await create_additional_account(
        db,
        user=current_user,
        account_type=payload.account_type,
        request_id=getattr(request.state, "request_id", None),
    )
    return _map_account(acct)


@router.get("/summary", response_model=AccountSummaryDashboard)
async def get_accounts_summary(
    current_user: User = Depends(require_permissions("accounts:read_own")),
    db: AsyncSession = Depends(get_db),
) -> AccountSummaryDashboard:
    accounts = await list_user_accounts(db, user=current_user)
    sent_paise, received_paise = await get_monthly_flow_totals(
        db, account_ids=[a.id for a in accounts]
    )
    total_balance = sum(a.balance_paise for a in accounts)
    return AccountSummaryDashboard(
        total_balance_paise=total_balance,
        currency="INR",
        accounts=[_map_account(a) for a in accounts],
        sent_this_month_paise=sent_paise,
        received_this_month_paise=received_paise,
    )


@router.get("/{account_id}", response_model=AccountResponse)
async def get_account_detail(
    account_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permissions("accounts:read_own")),
    db: AsyncSession = Depends(get_db),
) -> AccountResponse:
    acct = await get_owned_account(
        db,
        account_id=account_id,
        user=current_user,
        request_id=getattr(request.state, "request_id", None),
        record_access_audit=True,
    )
    return _map_account(acct)


@router.get("/{account_id}/balance", response_model=AccountBalanceResponse)
async def get_account_balance(
    account_id: uuid.UUID,
    current_user: User = Depends(require_permissions("accounts:read_own")),
    db: AsyncSession = Depends(get_db),
) -> AccountBalanceResponse:
    acct = await get_owned_account(db, account_id=account_id, user=current_user)
    return AccountBalanceResponse(
        account_id=acct.id,
        masked_account_number=mask_account_number(acct.account_number),
        currency=acct.currency,
        balance_paise=acct.balance_paise,
        status=acct.status,
        as_of=utc_now(),
    )


@router.get("/{account_id}/transactions", response_model=PaginatedTransactionsResponse)
async def get_account_transactions(
    account_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    direction: str | None = Query(default=None, pattern="^(DEBIT|CREDIT)$"),
    current_user: User = Depends(require_permissions("payments:read_own")),
    db: AsyncSession = Depends(get_db),
) -> PaginatedTransactionsResponse:
    return await list_user_transactions(
        db,
        user=current_user,
        account_id=account_id,
        direction=direction,
        page=page,
        page_size=page_size,
    )
