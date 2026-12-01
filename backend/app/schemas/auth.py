"""Authentication and session schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=24)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class SessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime
    revoked_at: datetime | None
    device_information: str
    ip_address: str
    is_current: bool = False


class AuthUserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str
    status: str
    email_verified: bool
    roles: list[str]
    permissions: list[str]
    department: str | None = None
    branch: str | None = None
    employee_code: str | None = None
    csrf_token: str | None = None


class AuthTokenResponse(BaseModel):
    user: AuthUserResponse
    access_token_expires_at: datetime
    session_id: uuid.UUID
    csrf_token: str
