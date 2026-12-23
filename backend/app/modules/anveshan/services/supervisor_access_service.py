"""
Manager-controlled Supervisor Self-Service Account Activation, Credential Management,
and Scoped Self-Service Profile Service (ANVESHAN Phase 1).

Reuses VYASA Core User, PBKDF2-HMAC-SHA256 password hashing, CSPRNG temporary credentials,
must_change_password onboarding, token_version revocation, and CentralAuditService.
"""
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import generate_temporary_password, hash_password
from app.models.audit import AuditLog
from app.models.role import Role
from app.models.user import User
from app.modules.anveshan.dependencies import SupervisorActorContext
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
from app.modules.anveshan.services.scholar_service import AnveshanScholarService
from app.modules.anveshan.supervisor_access_schemas import (
    SupervisorAccessActionReasonRequest,
    SupervisorAccessAuditItemOut,
    SupervisorAccessEnableRequest,
    SupervisorAccessStatusOut,
    SupervisorCredentialIssuanceOut,
    SupervisorSelfAccessStatusOut,
    SupervisorSelfProfileOut,
)
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdConflictError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdValidationError,
)
SUPERVISOR_ACCESS_AUDIT_MODULE = "ANVESHAN_SUPERVISOR_ACCESS"


def _audit_service():
    from app.services.audit_service import CentralAuditService

    return CentralAuditService
REISSUE_RATE_LIMIT_MAX = 5
REISSUE_RATE_LIMIT_WINDOW_MINUTES = 15


def _split_full_name(full_name: str) -> Tuple[str, str]:
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "Supervisor", "User"
    if len(parts) == 1:
        return parts[0][:100], "-"
    return parts[0][:100], " ".join(parts[1:])[:100]


def _supports_row_locking(db: Session) -> bool:
    bind = getattr(db, "bind", None)
    if bind is None and hasattr(db, "get_bind"):
        try:
            bind = db.get_bind()
        except Exception:
            bind = None
    dialect_name = getattr(getattr(bind, "dialect", None), "name", "")
    return dialect_name == "postgresql"


def _get_supervisor_or_404(
    db: Session, supervisor_id: uuid.UUID, *, for_update: bool = False
) -> PhdSupervisor:
    stmt = select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id)
    if for_update and _supports_row_locking(db):
        stmt = stmt.with_for_update()
    sup = db.scalar(stmt)
    if sup is None:
        raise PhdNotFoundError(f"Supervisor '{supervisor_id}' not found.")
    return sup


def _get_user_by_id(
    db: Session, user_id: uuid.UUID, *, for_update: bool = False
) -> Optional[User]:
    stmt = select(User).where(User.id == user_id)
    if for_update and _supports_row_locking(db):
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def _get_or_create_supervisor_role(db: Session) -> Role:
    for role in db.scalars(select(Role)).all():
        if (role.name or "").strip().lower() == "supervisor":
            return role
    role = Role(
        id=uuid.uuid4(),
        name="supervisor",
        description="SHODHSETU Ph.D. Supervisor / Faculty Researcher accessing self-service research profile",
        is_system=True,
    )
    db.add(role)
    db.flush()
    return role


def _compute_access_state(user: Optional[User]) -> str:
    if user is None or getattr(user, "is_deleted", False):
        return "NOT_PROVISIONED"
    if not user.is_active:
        return "SUSPENDED"
    if getattr(user, "must_change_password", False):
        return "PENDING_PASSWORD_CHANGE"
    return "ACTIVE"


def _recent_access_audits(
    db: Session,
    supervisor_id: uuid.UUID,
    user_id: Optional[uuid.UUID],
) -> List[SupervisorAccessAuditItemOut]:
    target_ids = [str(supervisor_id)]
    if user_id is not None:
        target_ids.append(str(user_id))
    rows = list(
        db.scalars(
            select(AuditLog)
            .where(
                AuditLog.module == SUPERVISOR_ACCESS_AUDIT_MODULE,
                AuditLog.entity_id.in_(target_ids),
            )
            .order_by(AuditLog.created_at.desc())
            .limit(20)
        ).all()
    )
    return [
        SupervisorAccessAuditItemOut(
            id=r.id,
            action=r.action,
            actor_user_id=r.user_id,
            details=dict(r.details or {}),
            created_at=r.created_at,
        )
        for r in rows
    ]


class SupervisorAccessService:
    """Service managing Manager-controlled Supervisor self-service activation & scoped profile reads."""

    @classmethod
    def get_access_status(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> SupervisorAccessStatusOut:
        sup = _get_supervisor_or_404(db, supervisor_id)
        user = (
            db.scalar(select(User).where(User.id == sup.user_id))
            if sup.user_id is not None
            else None
        )
        if user is not None and getattr(user, "is_deleted", False):
            user = None

        status_str = _compute_access_state(user)
        return SupervisorAccessStatusOut(
            supervisor_id=sup.id,
            full_name=sup.full_name,
            faculty_category=sup.faculty_category or "SUPERVISOR",
            employee_or_faculty_code=sup.employee_or_faculty_code,
            status=status_str,  # type: ignore[arg-type]
            is_provisioned=user is not None,
            is_active=bool(user and user.is_active),
            must_change_password=bool(user and user.must_change_password),
            token_version=getattr(user, "token_version", None) if user else None,
            linked_user_id=user.id if user else None,
            linked_login_id=user.login_id if user else None,
            linked_email=user.email if user else None,
            suspended_at=getattr(user, "suspended_at", None) if user else None,
            suspension_reason=getattr(user, "suspension_reason", None) if user else None,
            recent_activity=_recent_access_audits(db, sup.id, user.id if user else None),
        )

    @classmethod
    def enable_self_service_access(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: SupervisorAccessEnableRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorCredentialIssuanceOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may enable Supervisor self-service access."
            )

        sup = _get_supervisor_or_404(db, supervisor_id, for_update=True)

        if sup.user_id is not None:
            existing_linked = _get_user_by_id(db, sup.user_id)
            if existing_linked is not None and not getattr(existing_linked, "is_deleted", False):
                raise PhdConflictError(
                    "Self-service access is already enabled for this Supervisor. "
                    "Use Reissue Credential or Suspend/Restore instead.",
                    code="SUPERVISOR_ALREADY_PROVISIONED",
                )

        emp_code = (sup.employee_or_faculty_code or "").strip()
        if not emp_code:
            raise PhdValidationError(
                "Employee / Faculty Code is required on the Supervisor profile before enabling self-service access."
            )

        # Ensure Employee ID is unique across other PhdSupervisor records and active/existing users.login_id
        emp_norm = emp_code.lower()
        dup_sup = db.scalar(
            select(PhdSupervisor)
            .where(
                PhdSupervisor.id != sup.id,
                func.lower(func.trim(PhdSupervisor.employee_or_faculty_code)) == emp_norm,
            )
            .limit(1)
        )
        if dup_sup is not None:
            raise PhdConflictError(
                f"Employee / Faculty Code '{emp_code}' is duplicated on another Supervisor record.",
                code="SUPERVISOR_DUPLICATE_EMPLOYEE_ID",
            )

        dup_login_user = db.scalar(
            select(User)
            .where(func.lower(func.trim(User.login_id)) == emp_norm)
            .limit(1)
        )
        if dup_login_user is not None:
            raise PhdConflictError(
                f"Login identifier '{emp_code}' is already assigned to another platform account.",
                code="SUPERVISOR_LOGIN_ID_CONFLICT",
            )

        # Q2 Approved Policy: Official email optional; Employee ID is primary login.
        # User.email is NOT NULL + UNIQUE; never invent synthetic email or auto-link by email.
        candidate_email = (
            str(payload.alternate_email).strip().lower()
            if payload.alternate_email is not None
            else (sup.email or "").strip().lower() or None
        )
        if not candidate_email:
            raise PhdValidationError(
                "No email is available on this Supervisor record. Platform accounts require a unique "
                "non-null email address (Employee ID remains the primary login). Provide a unique "
                "verified alternate email to activate self-service access."
            )

        dup_email_user = db.scalar(
            select(User)
            .where(func.lower(func.trim(User.email)) == candidate_email)
            .limit(1)
        )
        if dup_email_user is not None:
            raise PhdConflictError(
                f"Email '{candidate_email}' is already registered to an existing platform account. "
                "Automatic account linking is disabled for security; provide a unique verified "
                "alternate email for Supervisor self-service provisioning.",
                code="SUPERVISOR_EMAIL_CONFLICT",
            )

        first_name, last_name = _split_full_name(sup.full_name)
        temp_credential = generate_temporary_password(16)
        sup_role = _get_or_create_supervisor_role(db)

        user = User(
            id=uuid.uuid4(),
            email=candidate_email,
            login_id=emp_code,
            password_hash=hash_password(temp_credential),
            first_name=first_name,
            last_name=last_name,
            phone=(sup.phone or "")[:20] or None,
            is_active=True,
            is_verified=True,
            must_change_password=True,
            token_version=1,
            is_deleted=False,
        )
        user.roles.append(sup_role)
        try:
            db.add(user)
            db.flush()

            sup.user_id = user.id
            db.add(sup)
            db.flush()

            _audit_service().log_event(
                db,
                action="SUPERVISOR_SELF_SERVICE_ENABLED",
                module=SUPERVISOR_ACCESS_AUDIT_MODULE,
                entity_name="sama_phd_supervisors",
                entity_id=str(sup.id),
                actor_user_id=actor.user_id,
                details={
                    "linked_user_id": str(user.id),
                    "login_id": emp_code,
                    "linked_email": candidate_email,
                    "used_alternate_email": bool(payload.alternate_email),
                    "role_assigned": "supervisor",
                    "notes": payload.notes,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
                commit=False,
            )
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Self-service provisioning conflicted with an existing account or concurrent request.",
                code="SUPERVISOR_PROVISIONING_CONFLICT",
            ) from exc

        return SupervisorCredentialIssuanceOut(
            access_status=cls.get_access_status(db, sup.id),
            login_identifier=emp_code,
            temporary_credential=temp_credential,
        )

    @classmethod
    def reissue_credential(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: SupervisorAccessActionReasonRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorCredentialIssuanceOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may reissue Supervisor credentials."
            )

        sup = _get_supervisor_or_404(db, supervisor_id, for_update=True)
        if sup.user_id is None:
            raise PhdValidationError("Self-service access is not enabled for this Supervisor.")

        user = _get_user_by_id(db, sup.user_id, for_update=True)
        if user is None or getattr(user, "is_deleted", False):
            raise PhdValidationError("Linked Supervisor account has been revoked.")

        if not user.is_active:
            raise PhdValidationError(
                "Cannot reissue credentials for a suspended Supervisor account. "
                "Restore self-service access first."
            )

        # Rate limit credential reissuance per supervisor (serialized by row locks on sup & user)
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=REISSUE_RATE_LIMIT_WINDOW_MINUTES)
        recent_reissues = list(
            db.scalars(
                select(AuditLog).where(
                    AuditLog.module == SUPERVISOR_ACCESS_AUDIT_MODULE,
                    AuditLog.action == "SUPERVISOR_CREDENTIAL_REISSUED",
                    AuditLog.entity_id == str(sup.id),
                    AuditLog.created_at >= cutoff,
                )
            ).all()
        )
        if len(recent_reissues) >= REISSUE_RATE_LIMIT_MAX:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Credential reissue limit reached ({REISSUE_RATE_LIMIT_MAX} per "
                    f"{REISSUE_RATE_LIMIT_WINDOW_MINUTES} minutes). Please try again later."
                ),
            )

        temp_credential = generate_temporary_password(16)
        user.password_hash = hash_password(temp_credential)
        user.must_change_password = True
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1
        db.add(user)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_CREDENTIAL_REISSUED",
            module=SUPERVISOR_ACCESS_AUDIT_MODULE,
            entity_name="sama_phd_supervisors",
            entity_id=str(sup.id),
            actor_user_id=actor.user_id,
            details={
                "linked_user_id": str(user.id),
                "login_id": user.login_id,
                "token_version": user.token_version,
                "reason": payload.reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()

        return SupervisorCredentialIssuanceOut(
            access_status=cls.get_access_status(db, sup.id),
            login_identifier=user.login_id or sup.employee_or_faculty_code or user.email,
            temporary_credential=temp_credential,
        )

    @classmethod
    def suspend_access(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: SupervisorAccessActionReasonRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorAccessStatusOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may suspend Supervisor self-service access."
            )

        sup = _get_supervisor_or_404(db, supervisor_id, for_update=True)
        if sup.user_id is None:
            raise PhdValidationError("Self-service access is not enabled for this Supervisor.")

        user = _get_user_by_id(db, sup.user_id, for_update=True)
        if user is None or getattr(user, "is_deleted", False):
            raise PhdValidationError("Linked Supervisor account has already been revoked.")
        if not user.is_active:
            raise PhdValidationError("Supervisor self-service access is already suspended.")

        user.is_active = False
        user.suspended_at = datetime.now(timezone.utc)
        user.suspended_by_user_id = actor.user_id
        user.suspension_reason = payload.reason
        user.token_version = (getattr(user, "token_version", 1) or 1) + 1
        db.add(user)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_SELF_SERVICE_SUSPENDED",
            module=SUPERVISOR_ACCESS_AUDIT_MODULE,
            entity_name="sama_phd_supervisors",
            entity_id=str(sup.id),
            actor_user_id=actor.user_id,
            details={
                "linked_user_id": str(user.id),
                "login_id": user.login_id,
                "token_version": user.token_version,
                "reason": payload.reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls.get_access_status(db, sup.id)

    @classmethod
    def restore_access(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: SupervisorAccessActionReasonRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorAccessStatusOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may restore Supervisor self-service access."
            )

        sup = _get_supervisor_or_404(db, supervisor_id, for_update=True)
        if sup.user_id is None:
            raise PhdValidationError("Self-service access is not enabled for this Supervisor.")

        user = _get_user_by_id(db, sup.user_id, for_update=True)
        if user is None or getattr(user, "is_deleted", False):
            raise PhdValidationError("Revoked accounts cannot be restored; re-enable access instead.")
        if user.is_active:
            raise PhdValidationError("Supervisor self-service access is already active.")

        user.is_active = True
        user.suspended_at = None
        user.suspended_by_user_id = None
        user.suspension_reason = None
        db.add(user)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_SELF_SERVICE_RESTORED",
            module=SUPERVISOR_ACCESS_AUDIT_MODULE,
            entity_name="sama_phd_supervisors",
            entity_id=str(sup.id),
            actor_user_id=actor.user_id,
            details={
                "linked_user_id": str(user.id),
                "login_id": user.login_id,
                "reason": payload.reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls.get_access_status(db, sup.id)

    @classmethod
    def revoke_access(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: SupervisorAccessActionReasonRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorAccessStatusOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may revoke Supervisor self-service access."
            )

        sup = _get_supervisor_or_404(db, supervisor_id, for_update=True)
        if sup.user_id is None:
            raise PhdValidationError("Self-service access is not currently provisioned for this Supervisor.")

        user = _get_user_by_id(db, sup.user_id, for_update=True)
        orig_login_id = user.login_id if user else None
        orig_email = user.email if user else None
        archived_email = f"revoked+{user.id.hex}@revoked.anveshan.invalid" if user else None
        if user is not None:
            user.is_active = False
            user.is_deleted = True
            user.deleted_at = datetime.now(timezone.utc)
            user.deleted_by_user_id = actor.user_id
            user.deletion_reason = payload.reason
            user.token_version = (getattr(user, "token_version", 1) or 1) + 1
            # Release institutional login_id & email cleanly so the Supervisor can be re-enabled later
            # without modifying unrelated users or weakening User uniqueness constraints.
            user.login_id = None
            user.email = archived_email  # type: ignore[assignment]
            db.add(user)

        prev_user_id = sup.user_id
        sup.user_id = None
        db.add(sup)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_SELF_SERVICE_REVOKED",
            module=SUPERVISOR_ACCESS_AUDIT_MODULE,
            entity_name="sama_phd_supervisors",
            entity_id=str(sup.id),
            actor_user_id=actor.user_id,
            details={
                "revoked_user_id": str(prev_user_id),
                "login_id": orig_login_id,
                "revoked_email": orig_email,
                "archived_email": archived_email,
                "token_version": user.token_version if user else None,
                "reason": payload.reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls.get_access_status(db, sup.id)

    @classmethod
    def get_self_access_status(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> SupervisorSelfAccessStatusOut:
        sup = sup_actor.supervisor
        user = sup_actor.user
        status_str = _compute_access_state(user)
        if status_str == "NOT_PROVISIONED":
            status_str = "SUSPENDED"
        return SupervisorSelfAccessStatusOut(
            supervisor_id=sup.id,
            full_name=sup.full_name,
            faculty_category=sup.faculty_category or "SUPERVISOR",
            employee_or_faculty_code=sup.employee_or_faculty_code,
            login_id=user.login_id,
            linked_email=user.email,
            status=status_str,  # type: ignore[arg-type]
            is_active=bool(user.is_active),
            must_change_password=bool(user.must_change_password),
            account_created_at=getattr(user, "created_at", None),
        )

    @classmethod
    def get_self_profile(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> SupervisorSelfProfileOut:
        sup = sup_actor.supervisor
        from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
            batch_load_supervisor_subjects,
        )

        sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
        primary_subj = next((s for s in sup_subjs if s.id == sup.subject_id), None)
        rc = (
            db.scalar(
                select(PhdResearchCentre).where(PhdResearchCentre.id == sup.research_centre_id)
            )
            if sup.research_centre_id
            else None
        )
        sc = db.scalar(
            select(AnveshanScopusProfile).where(AnveshanScopusProfile.supervisor_id == sup.id)
        )
        pub = db.scalar(
            select(AnveshanPublicProfile)
            .where(
                AnveshanPublicProfile.supervisor_id == sup.id,
                AnveshanPublicProfile.target_type.in_(("SUPERVISOR", "FACULTY_RESEARCHER")),
            )
            .limit(1)
        )

        bundles = AnveshanScholarService._build_universe(db, include_incomplete=False)
        buckets = AnveshanScholarService._compute_supervisor_buckets(bundles)
        bkt = buckets.get(sup.id, {"current": []})

        return SupervisorSelfProfileOut(
            supervisor_id=sup.id,
            full_name=sup.full_name,
            faculty_category=sup.faculty_category or "SUPERVISOR",
            employee_or_faculty_code=sup.employee_or_faculty_code,
            designation=sup.designation,
            email=sup.email,
            phone=sup.phone,
            subject_id=sup.subject_id,
            subject_name=primary_subj.name if primary_subj else None,
            subject_ids=[s.id for s in sup_subjs],
            subject_names=[s.name for s in sup_subjs],
            research_centre_id=sup.research_centre_id,
            research_centre_name=rc.name if rc else None,
            campus_or_college=sup.campus_or_college or (rc.city_or_campus if rc else None),
            affiliation_name=sup.affiliation_name,
            academic_qualifications=sup.academic_qualifications,
            research_expertise=sup.research_expertise,
            research_interests=sup.research_interests,
            effective_superannuation_date=sup.effective_superannuation_date or sup.date_of_superannuation,
            is_superannuation_overridden=bool(sup.is_superannuation_overridden),
            scopus_verification_status=sc.verification_status if sc else "UNLINKED",
            verified_scopus_id=sc.verified_scopus_id if sc else None,
            active_scholars_count=len(bkt.get("current", [])),
            is_active=bool(sup.is_active),
            is_public_visible=bool(pub.is_public_visible) if pub else False,
            upcoming_phases_notice=[
                "Phase 2: Secure CV & profile photograph upload, contact/bio updates, and Manager approval workflow",
                "Phase 3: Co-supervision relationship views and multi-source publications management",
                "Phase 4: Research grants, patents, consultancy, awards, and academic contributions",
            ],
        )
