"""User profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authentication import get_current_user
from app.core.authorization import get_user_permissions, get_user_role_names
from app.database import get_db
from app.models.user import User
from app.schemas.user import UpdateProfileRequest, UserProfileResponse
from app.services.user_service import update_user_profile

router = APIRouter(prefix="/users", tags=["Users"])


def _map_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        status=user.status,
        email_verified=user.email_verified,
        roles=sorted(get_user_role_names(user)),
        permissions=sorted(get_user_permissions(user)),
        department=user.department,
        branch=user.branch,
        employee_code=user.employee_code,
        created_at=user.created_at,
    )


@router.get("/me", response_model=UserProfileResponse)
async def get_my_profile(current_user: User = Depends(get_current_user)) -> UserProfileResponse:
    return _map_profile(current_user)


@router.patch("/me", response_model=UserProfileResponse)
async def patch_my_profile(
    payload: UpdateProfileRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    updated = await update_user_profile(
        db,
        user=current_user,
        full_name=payload.full_name,
        phone=payload.phone,
        request_id=getattr(request.state, "request_id", None),
    )
    return _map_profile(updated)
