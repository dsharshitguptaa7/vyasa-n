"""
Super Admin Vice Chancellor (VC) Account Governance Service (Phase 2A).

Enforces:
- Exclusive Super Admin creation, suspension, reactivation, and credential reset.
- Independent `vice_chancellor` role isolation (never `authority`, `super_admin`, or `NivaranAuthority`).
- Immediate session invalidation via monotonic `users.token_version` increment.
- Immutable administrative audit logging without credential leakage.
"""
from datetime import datetime, timezone
from typing import Optional, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.security import generate_temporary_password, hash_password
from app.models.role import Role
from app.models.user import User
from app.schemas.vc_admin import (
    VcAccountCreateRequest,
    VcAccountListResponse,
    VcAccountOut,
    VcAccountProvisionResponse,
    VcAccountResetCredentialsRequest,
    VcAccountSummary,
)
from app.services.audit_service import CentralAuditService
from app.services.seed_service import seed_roles_and_permissions


def _split_full_name(full_name: str) -> Tuple[str, str]:
    parts = full_name.strip().split()
    if len(parts) == 1:
        return parts[0], "-"
    return " ".join(parts[:-1]), parts[-1]


def _to_vc_account_out(user: User) -> VcAccountOut:
    role_names = [r.name for r in (user.roles or [])]
    full_name = f"{user.first_name} {user.last_name}".strip()
    if full_name.endswith(" -"):
        full_name = user.first_name
    return VcAccountOut(
        id=user.id,
        login_id=getattr(user, "login_id", None),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        full_name=full_name,
        phone=user.phone,
        roles=role_names,
        is_active=user.is_active,
        is_verified=user.is_verified,
        must_change_password=bool(getattr(user, "must_change_password", False)),
        token_version=getattr(user, "token_version", 1) or 1,
        suspended_at=getattr(user, "suspended_at", None),
        suspension_reason=getattr(user, "suspension_reason", None),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def _ensure_vc_role(db: Session) -> Role:
    role = db.scalar(select(Role).where(func.lower(Role.name) == "vice_chancellor"))
    if role:
        return role
    seed_roles_and_permissions(db)
    role = db.scalar(select(Role).where(func.lower(Role.name) == "vice_chancellor"))
    if not role:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="System role 'vice_chancellor' is not configured.",
        )
    return role


def _get_vc_user_or_404(db: Session, user_id: uuid.UUID) -> User:
    stmt = (
        select(User)
        .options(joinedload(User.roles))
        .where(User.id == user_id, User.is_deleted.is_(False))
    )
    user = db.execute(stmt).unique().scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vice Chancellor account '{user_id}' was not found.",
        )
    roles = {r.name.lower() for r in (user.roles or [])}
    if "vice_chancellor" not in roles:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{user_id}' is not a Vice Chancellor account.",
        )
    return user


class VcAdminService:
    @staticmethod
    def list_vc_accounts(db: Session) -> VcAccountListResponse:
        stmt = (
            select(User)
            .join(User.roles)
            .options(joinedload(User.roles))
            .where(
                func.lower(Role.name) == "vice_chancellor",
                User.is_deleted.is_(False),
            )
            .order_by(User.created_at.desc())
        )
        users = db.execute(stmt).unique().scalars().all()
        mapped = [_to_vc_account_out(u) for u in users]
        active_count = sum(1 for u in mapped if u.is_active)
        return VcAccountListResponse(
            accounts=mapped,
            summary=VcAccountSummary(
                total=len(mapped),
                active=active_count,
                disabled=len(mapped) - active_count,
            ),
        )

    @staticmethod
    def create_vc_account(
        db: Session,
        payload: VcAccountCreateRequest,
        actor_user: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> VcAccountProvisionResponse:
        vc_role = _ensure_vc_role(db)

        clean_email = payload.email.strip().lower()
        clean_login_id = payload.login_id.strip()
        norm_login_id = clean_login_id.lower()

        # Check email collision (including login_id collisions to keep identifier resolution unambiguous)
        existing_email = db.scalar(
            select(User).where(
                or_(
                    func.lower(User.email) == clean_email,
                    func.lower(User.login_id) == clean_email,
                )
            )
        )
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An account using '{clean_email}' already exists.",
            )

        existing_login = db.scalar(
            select(User).where(
                or_(
                    func.lower(User.login_id) == norm_login_id,
                    func.lower(User.email) == norm_login_id,
                )
            )
        )
        if existing_login:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Login ID '{clean_login_id}' is already in use.",
            )

        generated_temp: Optional[str] = None
        if payload.initial_password:
            raw_password = payload.initial_password
        else:
            generated_temp = generate_temporary_password(16)
            raw_password = generated_temp

        first_name, last_name = _split_full_name(payload.full_name)

        new_user = User(
            id=uuid.uuid4(),
            email=clean_email,
            login_id=clean_login_id,
            password_hash=hash_password(raw_password),
            first_name=first_name,
            last_name=last_name,
            phone=payload.phone,
            is_active=True,
            is_verified=True,
            must_change_password=bool(payload.require_password_change),
            token_version=1,
        )
        new_user.roles.append(vc_role)

        db.add(new_user)
        db.flush()

        CentralAuditService.log(
            db=db,
            actor_user_id=actor_user.id,
            module="governance_identity",
            action="CREATE_VC_ACCOUNT",
            entity_name="User",
            entity_id=str(new_user.id),
            details={
                "login_id": new_user.login_id,
                "email": new_user.email,
                "full_name": payload.full_name,
                "role": "vice_chancellor",
                "credential_mode": "generated_temporary" if generated_temp else "admin_supplied",
                "must_change_password": new_user.must_change_password,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )

        db.commit()
        db.refresh(new_user)

        return VcAccountProvisionResponse(
            account=_to_vc_account_out(new_user),
            generated_temporary_password=generated_temp,
            sessions_invalidated=False,
        )

    @staticmethod
    def disable_vc_account(
        db: Session,
        user_id: uuid.UUID,
        actor_user: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> VcAccountOut:
        user = _get_vc_user_or_404(db, user_id)

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Vice Chancellor account is already disabled.",
            )

        user.is_active = False
        user.suspended_at = datetime.now(timezone.utc)
        user.suspended_by_user_id = actor_user.id
        user.suspension_reason = reason
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1

        db.add(user)
        CentralAuditService.log(
            db=db,
            actor_user_id=actor_user.id,
            module="governance_identity",
            action="DISABLE_VC_ACCOUNT",
            entity_name="User",
            entity_id=str(user.id),
            details={
                "login_id": user.login_id,
                "email": user.email,
                "reason": reason,
                "new_token_version": user.token_version,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )

        db.commit()
        db.refresh(user)
        return _to_vc_account_out(user)

    @staticmethod
    def reactivate_vc_account(
        db: Session,
        user_id: uuid.UUID,
        actor_user: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> VcAccountOut:
        user = _get_vc_user_or_404(db, user_id)

        if user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Vice Chancellor account is already active.",
            )

        user.is_active = True
        user.suspended_at = None
        user.suspended_by_user_id = None
        user.suspension_reason = None

        db.add(user)
        CentralAuditService.log(
            db=db,
            actor_user_id=actor_user.id,
            module="governance_identity",
            action="REACTIVATE_VC_ACCOUNT",
            entity_name="User",
            entity_id=str(user.id),
            details={
                "login_id": user.login_id,
                "email": user.email,
                "reason": reason,
                "token_version": user.token_version,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )

        db.commit()
        db.refresh(user)
        return _to_vc_account_out(user)

    @staticmethod
    def reset_vc_credentials(
        db: Session,
        user_id: uuid.UUID,
        payload: VcAccountResetCredentialsRequest,
        actor_user: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> VcAccountProvisionResponse:
        user = _get_vc_user_or_404(db, user_id)

        previous_login_id = user.login_id
        if payload.new_login_id and payload.new_login_id.lower() != (user.login_id or "").lower():
            norm_new_id = payload.new_login_id.lower()
            conflict = db.scalar(
                select(User).where(
                    User.id != user.id,
                    or_(
                        func.lower(User.login_id) == norm_new_id,
                        func.lower(User.email) == norm_new_id,
                    ),
                )
            )
            if conflict:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Login ID '{payload.new_login_id}' is already in use.",
                )
            user.login_id = payload.new_login_id

        generated_temp: Optional[str] = None
        if payload.new_password:
            raw_password = payload.new_password
        else:
            generated_temp = generate_temporary_password(16)
            raw_password = generated_temp

        user.password_hash = hash_password(raw_password)
        user.must_change_password = bool(payload.require_password_change)
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1

        db.add(user)
        CentralAuditService.log(
            db=db,
            actor_user_id=actor_user.id,
            module="governance_identity",
            action="RESET_VC_CREDENTIALS",
            entity_name="User",
            entity_id=str(user.id),
            details={
                "login_id": user.login_id,
                "previous_login_id": previous_login_id,
                "login_id_changed": user.login_id != previous_login_id,
                "email": user.email,
                "credential_mode": "generated_temporary" if generated_temp else "admin_supplied",
                "must_change_password": user.must_change_password,
                "new_token_version": user.token_version,
                "reason": payload.reason,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )

        db.commit()
        db.refresh(user)

        return VcAccountProvisionResponse(
            account=_to_vc_account_out(user),
            generated_temporary_password=generated_temp,
            sessions_invalidated=True,
        )
