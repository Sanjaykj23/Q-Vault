"""Employee portal schemas."""

from __future__ import annotations

import uuid

from pydantic import BaseModel


class EmployeeResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    employee_code: str | None
    department: str | None
    branch: str | None
    roles: list[str]
    status: str


class EmployeeDashboardResponse(BaseModel):
    employee: EmployeeResponse
    unread_messages_count: int
    active_security_alerts_count: int
    recent_security_events_count: int
    total_accounts_count: int
    total_completed_transfers_count: int
    pqc_algorithm_suite: str
