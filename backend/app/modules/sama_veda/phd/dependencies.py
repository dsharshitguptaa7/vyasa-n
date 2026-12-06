"""
RBAC, persona isolation, and cluster-scope dependencies for SAMIKSHA Ph.D. Process Management.

Enforces P1R3-FC1 institutional RBAC boundaries:
- Allowed actors: MANAGER, ASSISTANT_DEAN (cluster-scoped), DEAN, VICE_CHANCELLOR (read-only).
- Explicitly excluded: super_admin platform accounts, applicants, candidates, ASSOCIATE_DEAN, GUEST_MEMBER, and inactive users/authorities.
"""
from dataclasses import dataclass
from typing import Iterable, Optional, Tuple
import uuid

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.sama_veda.phd.exceptions import PhdPermissionError
from app.modules.sama_veda.phd.models.candidate import PhdCandidate


ALLOWED_PHD_AUTHORITY_ROLES = {
    NivaranRole.MANAGER,
    NivaranRole.ASSISTANT_DEAN,
    NivaranRole.DEAN,
}


@dataclass(frozen=True)
class PhdActorContext:
    """Resolved institutional actor context for Ph.D. process authorization."""

    user: User
    user_id: uuid.UUID
    actor_role: str
    authority: Optional[NivaranAuthority]
    authority_id: Optional[uuid.UUID]
    display_name: str
    assigned_cluster_ids: Tuple[uuid.UUID, ...] = ()

    @property
    def is_manager(self) -> bool:
        return self.actor_role == "MANAGER"

    @property
    def is_assistant_dean(self) -> bool:
        return self.actor_role == "ASSISTANT_DEAN"

    @property
    def is_dean(self) -> bool:
        return self.actor_role == "DEAN"

    @property
    def is_vice_chancellor(self) -> bool:
        return self.actor_role == "VICE_CHANCELLOR"


@dataclass(frozen=True)
class RequestAuditMeta:
    ip_address: Optional[str]
    user_agent: Optional[str]


def get_request_audit_meta(request: Request) -> RequestAuditMeta:
    """Extracts client IP and user-agent safely for CentralAuditService logging."""
    ip_addr = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    if user_agent and len(user_agent) > 500:
        user_agent = user_agent[:500]
    return RequestAuditMeta(ip_address=ip_addr, user_agent=user_agent)


def _format_user_name(user: User, authority: Optional[NivaranAuthority] = None) -> str:
    if authority and getattr(authority, "name_snapshot", None):
        return authority.name_snapshot
    full = f"{getattr(user, 'first_name', '') or ''} {getattr(user, 'last_name', '') or ''}".strip()
    return full or getattr(user, "email", "Unknown Authority")


def get_phd_actor(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PhdActorContext:
    """
    Resolves and validates the authenticated caller as an internal Ph.D. workflow actor.
    Super Admins and non-PhD roles (applicants, Associate Deans, etc.) are strictly rejected.
    """
    if not getattr(current_user, "is_active", False) or getattr(current_user, "is_deleted", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated account is inactive or deleted.",
        )

    role_names = {
        str(getattr(r, "name", "")).strip().lower()
        for r in (getattr(current_user, "roles", None) or [])
    }
    if "super_admin" in role_names:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Super Admin platform accounts are excluded from internal SAMIKSHA Ph.D. "
                "Process Management operations and candidate records."
            ),
        )

    authority = db.scalar(
        select(NivaranAuthority)
        .where(
            NivaranAuthority.vyasa_user_id == current_user.id,
            NivaranAuthority.is_active.is_(True),
        )
        .order_by(NivaranAuthority.updated_at.desc(), NivaranAuthority.id.desc())
    )

    if authority is not None:
        raw_role = authority.role.value if hasattr(authority.role, "value") else str(authority.role)
        if authority.role in ALLOWED_PHD_AUTHORITY_ROLES or raw_role in {
            r.value for r in ALLOWED_PHD_AUTHORITY_ROLES
        }:
            cluster_ids: Tuple[uuid.UUID, ...] = ()
            if raw_role == NivaranRole.ASSISTANT_DEAN.value:
                rows = db.scalars(
                    select(SubjectCluster.id)
                    .where(
                        SubjectCluster.assistant_dean_id == authority.id,
                        SubjectCluster.is_active.is_(True),
                    )
                    .order_by(SubjectCluster.cluster_number.asc())
                ).all()
                cluster_ids = tuple(rows)

            return PhdActorContext(
                user=current_user,
                user_id=current_user.id,
                actor_role=raw_role,
                authority=authority,
                authority_id=authority.id,
                display_name=_format_user_name(current_user, authority),
                assigned_cluster_ids=cluster_ids,
            )

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Authority role '{raw_role}' is not authorized for SAMIKSHA Ph.D. Process Management.",
        )

    if "vice_chancellor" in role_names:
        return PhdActorContext(
            user=current_user,
            user_id=current_user.id,
            actor_role="VICE_CHANCELLOR",
            authority=None,
            authority_id=None,
            display_name=_format_user_name(current_user),
            assigned_cluster_ids=(),
        )

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=(
            "Access restricted to active institutional Ph.D. authorities "
            "(Manager, Assistant Dean, Dean, or Vice Chancellor)."
        ),
    )


def require_phd_roles(*allowed_roles: str):
    """Dependency factory enforcing exact Ph.D. actor role membership."""
    allowed_set = set(allowed_roles)

    def _guard(actor: PhdActorContext = Depends(get_phd_actor)) -> PhdActorContext:
        if actor.actor_role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Operation restricted to {', '.join(sorted(allowed_set))}. "
                    f"Caller role '{actor.actor_role}' is not permitted."
                ),
            )
        return actor

    return _guard


require_phd_manager = require_phd_roles("MANAGER")
require_phd_dean = require_phd_roles("DEAN")
require_phd_manager_or_assistant_dean = require_phd_roles("MANAGER", "ASSISTANT_DEAN")
require_phd_all_actors = require_phd_roles("MANAGER", "ASSISTANT_DEAN", "DEAN", "VICE_CHANCELLOR")


def resolve_candidate_live_cluster_id(db: Session, subject_id: uuid.UUID) -> Optional[uuid.UUID]:
    """Looks up the live active SubjectCluster ID for a Subject without trusting historical snapshots."""
    return db.scalar(
        select(SubjectCluster.id)
        .join(Subject, Subject.subject_cluster_id == SubjectCluster.id)
        .where(
            Subject.id == subject_id,
            SubjectCluster.is_active.is_(True),
        )
    )


def is_cluster_in_actor_scope(actor: PhdActorContext, live_cluster_id: Optional[uuid.UUID]) -> bool:
    if not actor.is_assistant_dean:
        return True
    if live_cluster_id is None:
        return False
    return live_cluster_id in actor.assigned_cluster_ids


def assert_candidate_scope(
    actor: PhdActorContext,
    candidate: PhdCandidate,
    db: Session,
) -> None:
    """
    Enforces strict cluster scoping for Assistant Deans using live Subject -> SubjectCluster mapping.
    Managers, Dean, and Vice Chancellor have institutional read visibility across clusters.
    """
    if not actor.is_assistant_dean:
        return

    if not actor.assigned_cluster_ids:
        raise PhdPermissionError(
            "Assistant Dean has no active Subject Cluster assignments and cannot access candidate dossiers."
        )

    matched_cluster_id = db.scalar(
        select(SubjectCluster.id)
        .join(Subject, Subject.subject_cluster_id == SubjectCluster.id)
        .where(
            Subject.id == candidate.subject_id,
            SubjectCluster.is_active.is_(True),
            SubjectCluster.assistant_dean_id == actor.authority_id,
        )
    )
    if matched_cluster_id is None:
        raise PhdPermissionError(
            "Access denied: candidate belongs to a Subject Cluster outside your Assistant Dean jurisdiction."
        )
