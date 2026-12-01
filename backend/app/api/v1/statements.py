"""Authoritative PDF and CSV bank statement download endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.user import User
from app.reports.csv_generator import generate_statement_csv
from app.reports.pdf_generator import generate_statement_pdf
from app.schemas.statement import StatementResponse
from app.services.statement_service import build_account_statement

router = APIRouter(tags=["Statements"])


@router.get("/accounts/{account_id}/statement", response_model=None)
async def download_statement(
    account_id: uuid.UUID,
    fmt: str = Query(default="pdf", alias="format", pattern="^(pdf|csv|json)$"),
    period_start: datetime | None = Query(default=None),
    period_end: datetime | None = Query(default=None),
    current_user: User = Depends(require_permissions("statements:download_own")),
    db: AsyncSession = Depends(get_db),
) -> Response | StatementResponse:
    stmt = await build_account_statement(
        db,
        user=current_user,
        account_id=account_id,
        period_start=period_start,
        period_end=period_end,
    )
    if fmt == "json":
        return stmt
    if fmt == "csv":
        data = generate_statement_csv(stmt)
        return Response(
            content=data,
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="qvault-statement-{account_id}.csv"',
                "Cache-Control": "no-store",
            },
        )
    pdf_bytes = generate_statement_pdf(stmt)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="qvault-statement-{account_id}.pdf"',
            "Cache-Control": "no-store",
        },
    )
