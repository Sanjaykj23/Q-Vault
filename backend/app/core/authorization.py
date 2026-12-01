"""Role-Based Access Control (RBAC) definitions and permission checks."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import Depends

from app.core.exceptions import AuthorizationError

if TYPE_CHECKING:
    from app.models.user import User

ROLE_DESCRIPTIONS: dict[str, str] = {
    "CUSTOMER": "Retail digital banking customer",
    "BRANCH_TELLER": "Branch operations teller with masked customer lookup and messaging",
    "INTERBANK_TREASURY_OFFICER": "Interbank treasury and settlement operations officer",
    "SECURITY_AUDITOR": "Security auditor with access to audit logs, security events, simulations, and quantum estimator",
    "ADMIN": "Platform administrator with full governance and cryptographic key management permissions",
}

PERMISSION_DESCRIPTIONS: dict[str, str] = {
    "accounts:read_own": "View own bank accounts and balances",
    "accounts:read_masked": "View masked customer account summaries",
    "payments:transfer_own": "Initiate transfers from own active accounts",
    "payments:read_own": "View own transaction history",
    "beneficiaries:manage_own": "Create, list, and delete own beneficiaries",
    "statements:download_own": "Download PDF/CSV statements for own accounts",
    "employees:read": "View employee directory and own employee profile",
    "messages:access": "Access internal encrypted employee messaging",
    "treasury:read": "View interbank treasury overview and liquidity metrics",
    "treasury:settle": "Initiate treasury simulation/settlement workflows",
    "security:read": "View security events and monitoring dashboard",
    "security:simulate": "Run isolated attack simulations and HNDL captures",
    "audit:read": "Read full tamper-evident audit logs",
    "audit:read_limited": "Read operational audit summaries",
    "pqc:read_status": "View PQC algorithm and key metadata status",
    "pqc:handshake": "Initiate and complete PQC handshakes",
    "pqc:manage_keys": "Generate, rotate, and revoke PQC keys",
    "quantum:read": "Access quantum crack-time estimator",
    "roles:manage": "Modify user role assignments",
}

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "CUSTOMER": [
        "accounts:read_own",
        "payments:transfer_own",
        "payments:read_own",
        "beneficiaries:manage_own",
        "statements:download_own",
        "pqc:read_status",
        "pqc:handshake",
    ],
    "BRANCH_TELLER": [
        "employees:read",
        "messages:access",
        "accounts:read_masked",
        "audit:read_limited",
        "pqc:read_status",
    ],
    "INTERBANK_TREASURY_OFFICER": [
        "employees:read",
        "messages:access",
        "treasury:read",
        "treasury:settle",
        "pqc:read_status",
        "pqc:handshake",
    ],
    "SECURITY_AUDITOR": [
        "employees:read",
        "messages:access",
        "security:read",
        "security:simulate",
        "audit:read",
        "pqc:read_status",
        "pqc:handshake",
        "quantum:read",
    ],
    "ADMIN": list(PERMISSION_DESCRIPTIONS.keys()),
}


def get_user_role_names(user: User) -> set[str]:
    return {role.name for role in user.roles}


def get_user_permissions(user: User) -> set[str]:
    perms: set[str] = set()
    for role in user.roles:
        for perm in role.permissions:
            perms.add(perm.permission_name)
    return perms


def has_permission(user: User, permission: str) -> bool:
    return permission in get_user_permissions(user)


def require_permissions(*required: str) -> Callable[..., User]:
    """Dependency factory enforcing one or more backend permissions."""
    from app.core.authentication import get_current_user

    async def _checker(current_user: User = Depends(get_current_user)) -> User:
        user_perms = get_user_permissions(current_user)
        missing = [p for p in required if p not in user_perms]
        if missing:
            raise AuthorizationError(
                "You do not have permission to perform this action.",
                details={"missing_permissions": missing},
            )
        return current_user

    return _checker


def require_roles(*required_roles: str) -> Callable[..., User]:
    """Dependency factory enforcing at least one matching role."""
    from app.core.authentication import get_current_user

    async def _checker(current_user: User = Depends(get_current_user)) -> User:
        user_roles = get_user_role_names(current_user)
        if not user_roles.intersection(required_roles):
            raise AuthorizationError("Insufficient role privileges.")
        return current_user

    return _checker
