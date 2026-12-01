"""Shared FastAPI dependencies."""

from app.core.authentication import (
    get_auth_context,
    get_current_session,
    get_current_user,
)
from app.core.authorization import require_permissions, require_roles
from app.database import get_db

__all__ = [
    "get_db",
    "get_auth_context",
    "get_current_user",
    "get_current_session",
    "require_permissions",
    "require_roles",
]
