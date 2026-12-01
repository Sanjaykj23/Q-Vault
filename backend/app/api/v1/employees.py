"""Employee portal and directory endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.employee import EmployeeDashboardResponse, EmployeeResponse
from app.services.employee_service import (
    _to_employee_response,
    get_employee_dashboard,
    list_employees,
)
from app.utils.ids import mask_account_number

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.get("", response_model=list[EmployeeResponse])
async def get_employee_directory(
    _current_user: User = Depends(require_permissions("employees:read")),
    db: AsyncSession = Depends(get_db),
) -> list[EmployeeResponse]:
    return await list_employees(db)


@router.get("/me", response_model=EmployeeResponse)
async def get_employee_self(
    current_user: User = Depends(require_permissions("employees:read")),
) -> EmployeeResponse:
    return _to_employee_response(current_user)


@router.get("/dashboard", response_model=EmployeeDashboardResponse)
async def get_dashboard(
    current_user: User = Depends(require_permissions("employees:read")),
    db: AsyncSession = Depends(get_db),
) -> EmployeeDashboardResponse:
    return await get_employee_dashboard(db, user=current_user)


@router.get("/treasury/overview")
async def get_treasury_overview(
    _current_user: User = Depends(require_permissions("treasury:read")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    total_liquidity = (
        await db.execute(select(func.coalesce(func.sum(Account.balance_paise), 0)))
    ).scalar_one()
    account_count = (await db.execute(select(func.count(Account.id)))).scalar_one()
    recent_tx = (
        await db.execute(
            select(Transaction).order_by(Transaction.created_at.desc()).limit(10)
        )
    ).scalars().all()
    accounts_map = {
        a.id: a
        for a in (await db.execute(select(Account))).scalars().all()
    }
    return {
        "total_system_liquidity_paise": int(total_liquidity),
        "currency": "INR",
        "active_accounts": int(account_count),
        "recent_settlements": [
            {
                "reference_id": t.reference_id,
                "amount_paise": t.amount_paise,
                "status": t.status,
                "sender_masked": (
                    mask_account_number(accounts_map[t.sender_account_id].account_number)
                    if t.sender_account_id and t.sender_account_id in accounts_map
                    else "SYSTEM"
                ),
                "receiver_masked": (
                    mask_account_number(accounts_map[t.receiver_account_id].account_number)
                    if t.receiver_account_id in accounts_map
                    else "****"
                ),
                "created_at": t.created_at.isoformat(),
            }
            for t in recent_tx
        ],
    }
