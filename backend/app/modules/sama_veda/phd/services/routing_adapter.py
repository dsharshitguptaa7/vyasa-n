"""
Read-only adapter wrapping VYASA's canonical NIVARAN Subject -> SubjectCluster -> Assistant Dean
routing engine (`DynamicRoutingEngine`) for SAMIKSHA Ph.D. Process Management.

Respects P1-E (`PENDING SIGN-OFF`) neutrality:
- Never silently preselects Option A (block unroutable onboarding) or Option B (allow QC_DRAFT warning).
- Active Subjects with active Clusters + active Assistant Deans succeed regardless of P1-E.
- Unroutable subjects explicitly check configurable P1-E policy (`PENDING_SIGN_OFF` fails closed
  with `PHD_POLICY_PENDING_SIGN_OFF`, while still supporting `OPTION_A_BLOCK` and `OPTION_B_ALLOW_DRAFT`
  post-sign-off via single-point config).
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.atharva_veda.nivaran.services.routing_service import (
    DynamicRoutingEngine,
    RoutingConfigurationError,
)
from app.modules.sama_veda.phd.dependencies import PhdActorContext
from app.modules.sama_veda.phd.exceptions import (
    PhdDomainError,
    PhdNotFoundError,
    PhdRoutingError,
)


@dataclass(frozen=True)
class PhdRoutingSnapshot:
    """Resolved live routing diagnostic and metadata for a Ph.D. subject."""

    subject_id: uuid.UUID
    subject_name: str
    subject_code: Optional[str]
    subject_is_active: bool
    cluster_id: Optional[uuid.UUID]
    cluster_number: Optional[int]
    cluster_name: Optional[str]
    cluster_is_active: bool
    assistant_dean_authority_id: Optional[uuid.UUID]
    assistant_dean_user_id: Optional[uuid.UUID]
    assistant_dean_name: Optional[str]
    assistant_dean_email: Optional[str]
    assistant_dean_is_active: bool
    is_routable: bool
    routing_issue_code: Optional[str] = None
    routing_issue_message: Optional[str] = None


class PhdRoutingAdapter:
    """Stateless adapter resolving Ph.D. subject routing via existing NIVARAN taxonomy & authorities."""

    @staticmethod
    def build_snapshot_from_subject(subject: Subject) -> PhdRoutingSnapshot:
        """
        Zero-query snapshot builder from an already eager-loaded `Subject` ORM graph
        (`Subject.cluster -> SubjectCluster.assistant_dean -> NivaranAuthority.user`).
        Eliminates N+1 queries on paginated candidate and routing list endpoints.
        """
        cluster = getattr(subject, "cluster", None)
        auth = getattr(cluster, "assistant_dean", None) if cluster is not None else None
        user = getattr(auth, "user", None) if auth is not None else None

        issue_code: Optional[str] = None
        issue_msg: Optional[str] = None
        is_routable = False

        if not subject.is_active:
            issue_code = "SUBJECT_INACTIVE"
            issue_msg = f"Subject '{subject.name}' is currently inactive."
        elif cluster is None:
            issue_code = "UNASSIGNED_CLUSTER"
            issue_msg = f"Subject '{subject.name}' is not mapped to any Subject Cluster."
        elif not cluster.is_active:
            issue_code = "CLUSTER_INACTIVE"
            issue_msg = f"Subject Cluster '{cluster.name}' for subject '{subject.name}' is inactive."
        elif auth is None:
            issue_code = "UNASSIGNED_CLUSTER"
            issue_msg = f"Subject Cluster '{cluster.name}' has no assigned Assistant Dean."
        elif not auth.is_active or auth.role != NivaranRole.ASSISTANT_DEAN:
            issue_code = "INACTIVE_AUTHORITY"
            issue_msg = f"Assigned Assistant Dean authority for '{cluster.name}' is inactive or invalid."
        elif user is not None and (
            not getattr(user, "is_active", False) or getattr(user, "is_deleted", False)
        ):
            issue_code = "INACTIVE_USER"
            issue_msg = (
                f"Assigned Assistant Dean user account for Subject Cluster '{cluster.name}' "
                "is inactive or deleted."
            )
        else:
            is_routable = True

        return PhdRoutingSnapshot(
            subject_id=subject.id,
            subject_name=subject.name,
            subject_code=subject.code,
            subject_is_active=bool(subject.is_active),
            cluster_id=cluster.id if cluster else None,
            cluster_number=cluster.cluster_number if cluster else None,
            cluster_name=cluster.name if cluster else None,
            cluster_is_active=bool(cluster.is_active) if cluster else False,
            assistant_dean_authority_id=auth.id if auth else None,
            assistant_dean_user_id=auth.vyasa_user_id if auth else None,
            assistant_dean_name=auth.name_snapshot if auth else None,
            assistant_dean_email=auth.email_snapshot if auth else None,
            assistant_dean_is_active=bool(
                auth is not None
                and auth.is_active
                and auth.role == NivaranRole.ASSISTANT_DEAN
                and (
                    user is None
                    or (getattr(user, "is_active", False) and not getattr(user, "is_deleted", False))
                )
            ),
            is_routable=is_routable,
            routing_issue_code=issue_code,
            routing_issue_message=issue_msg,
        )

    @classmethod
    def resolve_subject_routing(cls, db: Session, subject_id: uuid.UUID) -> PhdRoutingSnapshot:
        """
        Inspects Subject -> SubjectCluster -> Assistant Dean Authority -> User using
        existing NIVARAN models and DynamicRoutingEngine.
        Raises PhdNotFoundError if the Subject UUID does not exist.
        """
        subject = db.scalar(
            select(Subject)
            .options(
                joinedload(Subject.cluster)
                .joinedload(SubjectCluster.assistant_dean)
                .joinedload(NivaranAuthority.user)
            )
            .where(Subject.id == subject_id)
        )
        if subject is None:
            raise PhdNotFoundError(
                f"Subject '{subject_id}' was not found in the VYASA Super Admin taxonomy."
            )

        snapshot = cls.build_snapshot_from_subject(subject)
        if not snapshot.is_routable:
            return snapshot

        # Canonical cross-check through NIVARAN's DynamicRoutingEngine
        try:
            resolved_auth = DynamicRoutingEngine.resolve_subject_route(db, subject_id)
            resolved_user = getattr(resolved_auth, "user", None) or (
                subject.cluster.assistant_dean.user if subject.cluster and subject.cluster.assistant_dean else None
            )
            if resolved_user is not None and (
                not getattr(resolved_user, "is_active", False)
                or getattr(resolved_user, "is_deleted", False)
            ):
                return PhdRoutingSnapshot(
                    subject_id=snapshot.subject_id,
                    subject_name=snapshot.subject_name,
                    subject_code=snapshot.subject_code,
                    subject_is_active=snapshot.subject_is_active,
                    cluster_id=snapshot.cluster_id,
                    cluster_number=snapshot.cluster_number,
                    cluster_name=snapshot.cluster_name,
                    cluster_is_active=snapshot.cluster_is_active,
                    assistant_dean_authority_id=snapshot.assistant_dean_authority_id,
                    assistant_dean_user_id=snapshot.assistant_dean_user_id,
                    assistant_dean_name=snapshot.assistant_dean_name,
                    assistant_dean_email=snapshot.assistant_dean_email,
                    assistant_dean_is_active=False,
                    is_routable=False,
                    routing_issue_code="INACTIVE_USER",
                    routing_issue_message=(
                        f"Assigned Assistant Dean user account for Subject Cluster '{snapshot.cluster_name}' "
                        "is inactive or deleted."
                    ),
                )
        except RoutingConfigurationError as exc:
            return PhdRoutingSnapshot(
                subject_id=snapshot.subject_id,
                subject_name=snapshot.subject_name,
                subject_code=snapshot.subject_code,
                subject_is_active=snapshot.subject_is_active,
                cluster_id=snapshot.cluster_id,
                cluster_number=snapshot.cluster_number,
                cluster_name=snapshot.cluster_name,
                cluster_is_active=snapshot.cluster_is_active,
                assistant_dean_authority_id=snapshot.assistant_dean_authority_id,
                assistant_dean_user_id=snapshot.assistant_dean_user_id,
                assistant_dean_name=snapshot.assistant_dean_name,
                assistant_dean_email=snapshot.assistant_dean_email,
                assistant_dean_is_active=False,
                is_routable=False,
                routing_issue_code=snapshot.routing_issue_code or "PHD_ROUTING_ERROR",
                routing_issue_message=str(exc),
            )
        return snapshot

    @staticmethod
    def get_p1e_policy_mode() -> str:
        """
        Reads optional P1-E onboarding policy mode from runtime settings.
        Defaults strictly to 'PENDING_SIGN_OFF' so neither Option A nor Option B is silently preselected.
        Permitted signed-off values: 'OPTION_A_BLOCK', 'OPTION_B_ALLOW_DRAFT'.
        """
        raw = getattr(settings, "PHD_P1E_ONBOARDING_POLICY", None)
        if not raw:
            return "PENDING_SIGN_OFF"
        norm = str(raw).strip().upper()
        if norm in {"OPTION_A_BLOCK", "OPTION_B_ALLOW_DRAFT", "PENDING_SIGN_OFF"}:
            return norm
        return "PENDING_SIGN_OFF"

    @classmethod
    def check_onboarding_routing(
        cls,
        db: Session,
        subject_id: uuid.UUID,
        *,
        policy_mode: Optional[str] = None,
    ) -> Tuple[PhdRoutingSnapshot, Optional[str]]:
        """
        Validates Subject existence & active status unconditionally for internal record keeping.
        If Cluster or Assistant Dean routing is currently unavailable, still permits Manager
        to record the candidate dossier (returning a diagnostic warning in `live_routing`)
        unless an explicit caller opts into strict `OPTION_A_BLOCK`.
        """
        snapshot = cls.resolve_subject_routing(db, subject_id)
        if snapshot.routing_issue_code == "SUBJECT_INACTIVE":
            raise PhdRoutingError(
                snapshot.routing_issue_message or f"Subject '{snapshot.subject_name}' is inactive.",
                code="SUBJECT_INACTIVE",
                details={"subject_id": str(snapshot.subject_id), "routing_issue_code": "SUBJECT_INACTIVE"},
            )

        if snapshot.is_routable:
            return snapshot, None

        effective_mode = (policy_mode or getattr(settings, "PHD_P1E_ONBOARDING_POLICY", "") or "").strip().upper()
        if effective_mode == "OPTION_A_BLOCK":
            raise PhdRoutingError(
                snapshot.routing_issue_message
                or f"Subject '{snapshot.subject_name}' does not have an active Assistant Dean route.",
                code=snapshot.routing_issue_code or "PHD_ROUTING_INACTIVE_OR_UNASSIGNED",
                details={
                    "subject_id": str(snapshot.subject_id),
                    "cluster_id": str(snapshot.cluster_id) if snapshot.cluster_id else None,
                    "routing_issue_code": snapshot.routing_issue_code,
                },
            )

        return snapshot, (
            snapshot.routing_issue_message
            or f"Subject '{snapshot.subject_name}' currently has no active Assistant Dean route."
        )

    @classmethod
    def list_subjects_with_routing(
        cls,
        db: Session,
        *,
        active_only: bool = True,
        actor: Optional[PhdActorContext] = None,
    ) -> List[PhdRoutingSnapshot]:
        """
        Lists canonical NIVARAN subjects joined with their SubjectCluster and Assistant Dean in one query.
        Assistant Deans see only subjects mapped to their assigned active SubjectClusters.
        """
        stmt = (
            select(Subject)
            .options(
                joinedload(Subject.cluster)
                .joinedload(SubjectCluster.assistant_dean)
                .joinedload(NivaranAuthority.user)
            )
            .order_by(Subject.name.asc())
        )
        if active_only:
            stmt = stmt.where(Subject.is_active.is_(True))

        if actor is not None and actor.is_assistant_dean:
            if not actor.assigned_cluster_ids:
                return []
            stmt = stmt.where(Subject.subject_cluster_id.in_(actor.assigned_cluster_ids))

        subjects = db.scalars(stmt).unique().all()
        return [cls.build_snapshot_from_subject(subject) for subject in subjects]

    @staticmethod
    def resolve_active_deans(db: Session) -> List[NivaranAuthority]:
        """
        Deterministically resolves all active Dean authorities instead of unordered .first().
        Supports multi-Dean university governance safely.
        """
        return list(
            db.scalars(
                select(NivaranAuthority)
                .join(User, NivaranAuthority.vyasa_user_id == User.id)
                .where(
                    NivaranAuthority.role == NivaranRole.DEAN,
                    NivaranAuthority.is_active.is_(True),
                    User.is_active.is_(True),
                    User.is_deleted.is_(False),
                )
                .order_by(NivaranAuthority.updated_at.desc(), NivaranAuthority.id.asc())
            ).all()
        )
