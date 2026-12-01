"""Employee directory and operational dashboard service."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import get_user_role_names
from app.crypto.algorithms import ALGORITHM_SUITE
from app.models.account import Account
from app.models.conversation import ConversationParticipant
from app.models.employee_message import EmployeeMessage
from app.models.security_event import SecurityEvent
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.employee import EmployeeDashboardResponse, EmployeeResponse

EMPLOYEE_ROLES = frozenset(
    {"BRANCH_TELLER", "INTERBANK_TREASURY_OFFICER", "SECURITY_AUDITOR", "ADMIN"}
)


def _to_employee_response(user: User) -> EmployeeResponse:
    return EmployeeResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        employee_code=user.employee_code,
        department=user.department,
        branch=user.branch,
        roles=sorted(get_user_role_names(user)),
        status=user.status,
    )


async def list_employees(db: AsyncSession) -> list[EmployeeResponse]:
    users = (await db.execute(select(User).order_by(User.full_name.asc()))).scalars().all()
    employees: list[EmployeeResponse] = []
    for u in users:
        if get_user_role_names(u).intersection(EMPLOYEE_ROLES):
            employees.append(_to_employee_response(u))
    return employees


async def get_employee_dashboard(db: AsyncSession, *, user: User) -> EmployeeDashboardResponse:
    conv_ids = (
        await db.execute(
            select(ConversationParticipant.conversation_id).where(
                ConversationParticipant.user_id == user.id
            )
        )
    ).scalars().all()

    unread_count = 0
    if conv_ids:
        msgs = (
            await db.execute(
                select(EmployeeMessage).where(EmployeeMessage.conversation_id.in_(list(conv_ids)))
            )
        ).scalars().all()
        uid_str = str(user.id)
        unread_count = sum(1 for m in msgs if uid_str not in (m.read_by or []))

    high_alerts = (
        await db.execute(
            select(func.count(SecurityEvent.id)).where(
                SecurityEvent.severity.in_(["HIGH", "CRITICAL"])
            )
        )
    ).scalar_one()
    total_events = (await db.execute(select(func.count(SecurityEvent.id)))).scalar_one()
    total_accounts = (await db.execute(select(func.count(Account.id)))).scalar_one()
    total_tx = (
        await db.execute(
            select(func.count(Transaction.id)).where(Transaction.status == "COMPLETED")
        )
    ).scalar_one()

    return EmployeeDashboardResponse(
        employee=_to_employee_response(user),
        unread_messages_count=unread_count,
        active_security_alerts_count=int(high_alerts),
        recent_security_events_count=int(total_events),
        total_accounts_count=int(total_accounts),
        total_completed_transfers_count=int(total_tx),
        pqc_algorithm_suite=ALGORITHM_SUITE,
    )
