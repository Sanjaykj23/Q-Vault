"""Beneficiary management endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import require_permissions
from app.database import get_db
from app.models.user import User
from app.schemas.beneficiary import BeneficiaryResponse, CreateBeneficiaryRequest
from app.services.beneficiary_service import add_beneficiary, list_beneficiaries, remove_beneficiary
from app.utils.ids import mask_account_number

router = APIRouter(prefix="/beneficiaries", tags=["Beneficiaries"])


@router.get("", response_model=list[BeneficiaryResponse])
async def get_beneficiaries(
    current_user: User = Depends(require_permissions("beneficiaries:manage_own")),
    db: AsyncSession = Depends(get_db),
) -> list[BeneficiaryResponse]:
    rows = await list_beneficiaries(db, user=current_user)
    return [
        BeneficiaryResponse(
            id=b.id,
            nickname=b.nickname,
            beneficiary_name=b.beneficiary_name,
            account_number=b.account_number,
            masked_account_number=mask_account_number(b.account_number),
            bank_code=b.bank_code,
            created_at=b.created_at,
        )
        for b in rows
    ]


@router.post("", response_model=BeneficiaryResponse, status_code=status.HTTP_201_CREATED)
async def create_beneficiary(
    payload: CreateBeneficiaryRequest,
    request: Request,
    current_user: User = Depends(require_permissions("beneficiaries:manage_own")),
    db: AsyncSession = Depends(get_db),
) -> BeneficiaryResponse:
    b = await add_beneficiary(
        db,
        user=current_user,
        nickname=payload.nickname,
        account_number=payload.account_number,
        request_id=getattr(request.state, "request_id", None),
    )
    return BeneficiaryResponse(
        id=b.id,
        nickname=b.nickname,
        beneficiary_name=b.beneficiary_name,
        account_number=b.account_number,
        masked_account_number=mask_account_number(b.account_number),
        bank_code=b.bank_code,
        created_at=b.created_at,
    )


@router.delete("/{beneficiary_id}", status_code=status.HTTP_200_OK)
async def delete_beneficiary(
    beneficiary_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permissions("beneficiaries:manage_own")),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    await remove_beneficiary(
        db,
        user=current_user,
        beneficiary_id=beneficiary_id,
        request_id=getattr(request.state, "request_id", None),
    )
    return {"message": "Beneficiary removed."}
