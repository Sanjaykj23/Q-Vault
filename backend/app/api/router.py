"""Root API v1 router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    accounts,
    audit,
    auth,
    beneficiaries,
    employees,
    messages,
    payments,
    pqc,
    qkd,
    security,
    statements,
    transactions,
    users,
)

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(accounts.router)
api_v1_router.include_router(payments.router)
api_v1_router.include_router(transactions.router)
api_v1_router.include_router(beneficiaries.router)
api_v1_router.include_router(statements.router)
api_v1_router.include_router(employees.router)
api_v1_router.include_router(messages.router)
api_v1_router.include_router(audit.router)
api_v1_router.include_router(security.router)
api_v1_router.include_router(pqc.router)
api_v1_router.include_router(qkd.router)
