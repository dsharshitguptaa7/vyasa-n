import uuid
from typing import Generator, Optional, Dict, Any
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.schemas.common import PaginationQuery


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency yielding a managed database session.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


from app.models.user import User


def get_pagination(
    skip: int = 0,
    limit: int = 50,
) -> PaginationQuery:
    """
    Standard pagination query parameter validator.
    """
    if skip < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Skip cannot be negative",
        )
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Limit must be between 1 and 100",
        )
    return PaginationQuery(skip=skip, limit=limit)


def get_optional_auth_payload(
    authorization: Optional[str] = Header(None),
) -> Optional[Dict[str, Any]]:
    """
    Authentication foundation helper: parses Bearer token if provided.
    Does not strictly enforce auth yet (full auth milestone to come).
    """
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split("Bearer ", 1)[1].strip()
    return decode_access_token(token)


def is_token_version_valid(payload: Dict[str, Any], user: User) -> bool:
    """
    Validate JWT `tv` claim against `user.token_version` for immediate session revocation.
    Legacy tokens lacking `tv` remain accepted only while `user.token_version == 1`.
    """
    token_tv = payload.get("tv")
    raw_current_tv = getattr(user, "token_version", None)
    current_tv = raw_current_tv if isinstance(raw_current_tv, int) else 1

    if token_tv is None:
        return current_tv <= 1
    try:
        return int(token_tv) == current_tv
    except (TypeError, ValueError):
        return False


def get_optional_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """
    Optional authentication dependency. Resolves active user if valid Bearer token is provided;
    returns None if no token or invalid token is provided, without raising 401.
    """
    if not authorization or not authorization.startswith("Bearer "):
        return None

    token = authorization.split("Bearer ", 1)[1].strip()
    payload = decode_access_token(token, verify_issuer=True)
    if not payload or not payload.get("sub"):
        return None

    try:
        user_uuid = uuid.UUID(payload["sub"])
    except (ValueError, AttributeError):
        return None

    stmt = select(User).options(joinedload(User.roles)).where(User.id == user_uuid)
    user = db.execute(stmt).unique().scalar_one_or_none()
    if (
        user
        and user.is_active
        and not getattr(user, "is_deleted", False)
        and is_token_version_valid(payload, user)
    ):
        return user
    return None


def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> User:
    """
    Strict authentication dependency resolving the active VYASA Core User from Bearer token.
    Validates token authenticity, signature, issuer, expiration, and user active status.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header. Bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization.split("Bearer ", 1)[1].strip()
    payload = decode_access_token(token, verify_issuer=True)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim ('sub').",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_uuid = uuid.UUID(sub)
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject ('sub') is not a valid UUID.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    stmt = select(User).options(joinedload(User.roles)).where(User.id == user_uuid)
    user = db.execute(stmt).unique().scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User associated with this token does not exist.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if getattr(user, "is_deleted", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account has been deleted.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is deactivated.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not is_token_version_valid(payload, user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been invalidated. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if getattr(user, "must_change_password", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password change required before accessing platform resources. [PASSWORD_CHANGE_REQUIRED]",
            headers={"X-Error-Code": "PASSWORD_CHANGE_REQUIRED"},
        )

    return user


def require_applicant_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Ensure the authenticated caller possesses the generic 'applicant' platform role.
    """
    roles = [r.name.lower() for r in current_user.roles]
    if "applicant" not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to applicants only.",
        )
    return current_user


def require_super_admin_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Ensure the authenticated caller possesses the central 'super_admin' platform role.
    Strictly accepts only 'super_admin'. Legacy 'administrator' or 'admin' roles are NOT accepted.
    """
    roles = [r.name.lower() for r in current_user.roles]
    if "super_admin" not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Super Admin only.",
        )
    return current_user


def require_vice_chancellor(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    Strict RBAC guard for the Vice Chancellor (Supreme Executive Authority).
    Permits ONLY active users carrying the 'vice_chancellor' system role.
    Never grants access to Super Admin, Dean, or generic Authority accounts.
    """
    roles = [r.name.lower() for r in current_user.roles]
    if "vice_chancellor" not in roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access restricted to Vice Chancellor only.",
        )
    return current_user


# Canonical SADMIN dependency alias ensuring backward and forward compatibility
require_sadmin = require_super_admin_user


def require_admin_user(
    current_user: User = Depends(require_super_admin_user),
) -> User:
    """
    Ensure the authenticated caller possesses administrative platform privileges.
    Strictly delegates to require_super_admin_user.
    """
    return current_user


def require_permission(permission_name: str):
    """
    Factory dependency checking if the caller possesses the specified granular permission
    through their assigned roles, or possesses the overarching 'super_admin' platform role.
    """
    def _permission_guard(
        current_user: User = Depends(get_current_user),
    ) -> User:
        roles = [r.name.lower() for r in current_user.roles]
        if "super_admin" in roles:
            return current_user

        assigned_permissions = set()
        for r in current_user.roles:
            if hasattr(r, "permissions") and r.permissions:
                for p in r.permissions:
                    assigned_permissions.add(p.name)

        if permission_name not in assigned_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Missing required permission: '{permission_name}'.",
            )
        return current_user

    return _permission_guard


def require_executive_dean(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """
    Centralized RBAC guard for VYASAᴺ Multi-Pillar Executive Intelligence & Reporting.
    Permits access ONLY to:
    - The appointed institutional Dean (`NivaranAuthority` with `role == DEAN` and `is_active == True`), OR
    - Explicit core executive roles (`dean`, `dean_rd`, `vice_chancellor`).
    Rejects Assistant Deans, Associate Deans, Managers, Applicants, Editors, and Finance Officers.
    """
    from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
    from app.modules.atharva_veda.nivaran.models.enums import NivaranRole

    authority = db.scalar(
        select(NivaranAuthority)
        .where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.role == NivaranRole.DEAN,
            NivaranAuthority.is_active.is_(True),
        )
        .order_by(
            NivaranAuthority.updated_at.desc()
            if hasattr(NivaranAuthority, "updated_at")
            else NivaranAuthority.id.desc()
        )
    )
    if authority:
        setattr(current_user, "active_authority", authority)
        return current_user

    roles = {r.name.lower() for r in getattr(current_user, "roles", [])}
    if roles & {"dean", "dean_rd", "vice_chancellor"}:
        return current_user

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access restricted to appointed University Dean or Executive Leadership.",
    )



