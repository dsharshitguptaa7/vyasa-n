"""
Service layer for SHODHSETU Scholar Reviews, Scholar Consent & Audit, and
Supervisor Connection Requests.

Enforces:
- Strict authenticated Supervisor ownership via SupervisorActorContext (`PhdSupervisor.user_id == current_user.id`).
- Verified supervisor–scholar association via `AnveshanScholarSupervision`.
- Scholar-only consent approval/decline/withdrawal with immutable audit trail.
- Publication blocked unless `consent_status == 'APPROVED'`.
- Consent withdrawal automatically unpublishes the review.
- Public endpoint returns ONLY published + approved reviews with no private scholar data.
- Connection requests detect existing supervisions, prevent duplicate PENDING requests,
  notify the supervisor via `Notification`, and never auto-create PhD supervisions on accept.
"""
from datetime import datetime, timezone
from typing import List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.applicant_profile import ApplicantProfile
from app.models.notification import Notification
from app.models.user import User
from app.modules.anveshan.dependencies import SupervisorActorContext
from app.modules.anveshan.models import AnveshanPublicProfile, AnveshanScholarSupervision
from app.modules.anveshan.profile_extended_schemas import extract_youtube_video_id
from app.modules.anveshan.scholar_review_models import (
    AnveshanScholarReviewConsentAudit,
    AnveshanSupervisorConnectionRequest,
    AnveshanSupervisorScholarReview,
)
from app.modules.anveshan.scholar_review_schemas import (
    ConnectionRequestCreateIn,
    ConnectionRequestDecisionIn,
    EligibleReviewScholarOut,
    PublicScholarReviewOut,
    PublicSupervisorConnectionStatusOut,
    ReviewConsentActionIn,
    ScholarConsentRequestOut,
    ScholarReviewConsentAuditOut,
    SupervisorConnectionRequestOut,
    SupervisorScholarReviewCreateIn,
    SupervisorScholarReviewOut,
    SupervisorScholarReviewUpdateIn,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.sama_veda.phd.exceptions import PhdDomainError
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdSupervisor


class ScholarReviewService:
    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _notify_user(
        db: Session,
        *,
        user_id: Optional[uuid.UUID],
        title: str,
        message: str,
        notif_type: str,
        event_type: str,
    ) -> None:
        if user_id is None:
            return
        db.add(
            Notification(
                id=uuid.uuid4(),
                user_id=user_id,
                source_pillar="SHODHSETU",
                event_type=event_type,
                title=title,
                message=message,
                type=notif_type,
                is_read=False,
            )
        )

    @staticmethod
    def _verify_scholar_supervision(
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        applicant_profile_id: Optional[uuid.UUID],
        phd_candidate_id: Optional[uuid.UUID],
    ) -> Tuple[bool, Optional[uuid.UUID], Optional[str]]:
        """
        Verify whether the given scholar is associated with `supervisor_id` via
        `AnveshanScholarSupervision`, and resolve `(is_verified, scholar_user_id, display_name)`.
        """
        if applicant_profile_id is None and phd_candidate_id is None:
            return False, None, None

        stmt = select(AnveshanScholarSupervision).where(
            AnveshanScholarSupervision.supervisor_id == supervisor_id
        )
        if applicant_profile_id is not None and phd_candidate_id is not None:
            stmt = stmt.where(
                (AnveshanScholarSupervision.applicant_profile_id == applicant_profile_id)
                | (AnveshanScholarSupervision.phd_candidate_id == phd_candidate_id)
            )
        elif applicant_profile_id is not None:
            stmt = stmt.where(
                AnveshanScholarSupervision.applicant_profile_id == applicant_profile_id
            )
        else:
            stmt = stmt.where(
                AnveshanScholarSupervision.phd_candidate_id == phd_candidate_id
            )

        supv = db.scalars(stmt).first()
        if supv is None:
            return False, None, None

        scholar_user_id: Optional[uuid.UUID] = None
        display_name: Optional[str] = None

        if applicant_profile_id is not None:
            ap = db.scalar(
                select(ApplicantProfile).where(ApplicantProfile.id == applicant_profile_id)
            )
            if ap is not None:
                scholar_user_id = ap.user_id
                if ap.user_id is not None:
                    u = db.scalar(select(User).where(User.id == ap.user_id))
                    if u is not None:
                        display_name = (
                            f"{u.first_name or ''} {u.last_name or ''}".strip()
                            or u.login_id
                            or None
                        )

        if display_name is None and phd_candidate_id is not None:
            cand = db.scalar(
                select(PhdCandidate).where(PhdCandidate.id == phd_candidate_id)
            )
            if cand is not None:
                display_name = (cand.full_name or "").strip() or None
                if scholar_user_id is None and getattr(cand, "applicant_profile_id", None):
                    ap2 = db.scalar(
                        select(ApplicantProfile).where(
                            ApplicantProfile.id == cand.applicant_profile_id
                        )
                    )
                    if ap2 is not None:
                        scholar_user_id = ap2.user_id

        return True, scholar_user_id, display_name

    @classmethod
    def _to_supervisor_out(
        cls, db: Session, rev: AnveshanSupervisorScholarReview
    ) -> SupervisorScholarReviewOut:
        verified, _, display_name = cls._verify_scholar_supervision(
            db,
            supervisor_id=rev.supervisor_id,
            applicant_profile_id=rev.scholar_applicant_profile_id,
            phd_candidate_id=rev.scholar_phd_candidate_id,
        )
        return SupervisorScholarReviewOut(
            id=rev.id,
            supervisor_id=rev.supervisor_id,
            review_type=rev.review_type,  # type: ignore[arg-type]
            title=rev.title,
            content=rev.content,
            youtube_url=rev.youtube_url,
            youtube_video_id=extract_youtube_video_id(rev.youtube_url),
            scholar_applicant_profile_id=rev.scholar_applicant_profile_id,
            scholar_phd_candidate_id=rev.scholar_phd_candidate_id,
            scholar_display_name=display_name if verified else None,
            scholar_verified_association=verified,
            consent_status=rev.consent_status,  # type: ignore[arg-type]
            visibility_status=rev.visibility_status,  # type: ignore[arg-type]
            consent_requested_at=rev.consent_requested_at,
            consent_responded_at=rev.consent_responded_at,
            published_at=rev.published_at,
            created_at=rev.created_at,
            updated_at=rev.updated_at,
        )

    @classmethod
    def _get_owned_review(
        cls, db: Session, supervisor_id: uuid.UUID, review_id: uuid.UUID
    ) -> AnveshanSupervisorScholarReview:
        rev = db.scalar(
            select(AnveshanSupervisorScholarReview).where(
                AnveshanSupervisorScholarReview.id == review_id
            )
        )
        if rev is None:
            raise PhdDomainError("Scholar review not found.", status_code=404)
        if rev.supervisor_id != supervisor_id:
            raise PhdDomainError(
                "You are not authorized to access or modify another supervisor's scholar review.",
                status_code=403,
            )
        return rev

    @classmethod
    def list_eligible_scholars(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> List[EligibleReviewScholarOut]:
        supvs = db.scalars(
            select(AnveshanScholarSupervision)
            .where(AnveshanScholarSupervision.supervisor_id == sup_actor.supervisor_id)
            .order_by(
                AnveshanScholarSupervision.is_current.desc(),
                AnveshanScholarSupervision.assigned_from.desc(),
            )
        ).all()
        seen: set[tuple[Optional[uuid.UUID], Optional[uuid.UUID]]] = set()
        out: List[EligibleReviewScholarOut] = []
        for sv in supvs:
            key = (sv.applicant_profile_id, sv.phd_candidate_id)
            if key in seen:
                continue
            seen.add(key)
            _, user_id, display_name = cls._verify_scholar_supervision(
                db,
                supervisor_id=sup_actor.supervisor_id,
                applicant_profile_id=sv.applicant_profile_id,
                phd_candidate_id=sv.phd_candidate_id,
            )
            reg_no: Optional[str] = None
            dept: Optional[str] = None
            if sv.applicant_profile_id:
                ap = db.scalar(
                    select(ApplicantProfile).where(ApplicantProfile.id == sv.applicant_profile_id)
                )
                if ap is not None:
                    reg_no = ap.phd_registration_number
                    dept = ap.subject_name or ap.department
            out.append(
                EligibleReviewScholarOut(
                    applicant_profile_id=sv.applicant_profile_id,
                    phd_candidate_id=sv.phd_candidate_id,
                    full_name=display_name or "Research Scholar",
                    registration_number=reg_no,
                    department=dept,
                    is_current=bool(sv.is_current),
                    has_user_account=user_id is not None,
                )
            )
        return out

    @classmethod
    def list_supervisor_reviews(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> List[SupervisorScholarReviewOut]:
        rows = db.scalars(
            select(AnveshanSupervisorScholarReview)
            .where(AnveshanSupervisorScholarReview.supervisor_id == sup_actor.supervisor_id)
            .order_by(AnveshanSupervisorScholarReview.created_at.desc())
        ).all()
        return [cls._to_supervisor_out(db, r) for r in rows]

    @classmethod
    def create_review(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        payload: SupervisorScholarReviewCreateIn,
    ) -> SupervisorScholarReviewOut:
        if payload.scholar_applicant_profile_id is not None or payload.scholar_phd_candidate_id is not None:
            verified, _, _ = cls._verify_scholar_supervision(
                db,
                supervisor_id=sup_actor.supervisor_id,
                applicant_profile_id=payload.scholar_applicant_profile_id,
                phd_candidate_id=payload.scholar_phd_candidate_id,
            )
            if not verified:
                raise PhdDomainError(
                    "Selected scholar is not linked to your supervision records.",
                    status_code=400,
                )

        rev = AnveshanSupervisorScholarReview(
            id=uuid.uuid4(),
            supervisor_id=sup_actor.supervisor_id,
            scholar_applicant_profile_id=payload.scholar_applicant_profile_id,
            scholar_phd_candidate_id=payload.scholar_phd_candidate_id,
            review_type=payload.review_type,
            title=payload.title,
            content=payload.content,
            youtube_url=payload.youtube_url,
            consent_status="NOT_REQUESTED",
            visibility_status="DRAFT",
        )
        db.add(rev)
        db.commit()
        db.refresh(rev)
        return cls._to_supervisor_out(db, rev)

    @classmethod
    def update_review(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        review_id: uuid.UUID,
        payload: SupervisorScholarReviewUpdateIn,
    ) -> SupervisorScholarReviewOut:
        rev = cls._get_owned_review(db, sup_actor.supervisor_id, review_id)

        next_ap = (
            payload.scholar_applicant_profile_id
            if "scholar_applicant_profile_id" in payload.model_fields_set
            else rev.scholar_applicant_profile_id
        )
        next_cand = (
            payload.scholar_phd_candidate_id
            if "scholar_phd_candidate_id" in payload.model_fields_set
            else rev.scholar_phd_candidate_id
        )
        if next_ap is not None or next_cand is not None:
            verified, _, _ = cls._verify_scholar_supervision(
                db,
                supervisor_id=sup_actor.supervisor_id,
                applicant_profile_id=next_ap,
                phd_candidate_id=next_cand,
            )
            if not verified:
                raise PhdDomainError(
                    "Selected scholar is not linked to your supervision records.",
                    status_code=400,
                )

        next_title = payload.title if payload.title is not None else rev.title
        next_content = payload.content if "content" in payload.model_fields_set else rev.content
        next_yt = payload.youtube_url if "youtube_url" in payload.model_fields_set else rev.youtube_url

        if rev.review_type == "WRITTEN":
            if not next_content or len(next_content.strip()) < 10:
                raise PhdDomainError(
                    "Written reviews require at least 10 characters of review content.",
                    status_code=400,
                )
            if next_yt is not None:
                raise PhdDomainError("Written reviews cannot include a YouTube URL.", status_code=400)
        else:
            if not next_yt:
                raise PhdDomainError(
                    "Video testimonials require a valid YouTube URL.",
                    status_code=400,
                )

        substantive_changed = (
            next_title != rev.title
            or next_content != rev.content
            or next_yt != rev.youtube_url
            or next_ap != rev.scholar_applicant_profile_id
            or next_cand != rev.scholar_phd_candidate_id
        )

        rev.title = next_title
        rev.content = next_content
        rev.youtube_url = next_yt
        rev.scholar_applicant_profile_id = next_ap
        rev.scholar_phd_candidate_id = next_cand

        # Prevent post-consent modification of published/approved content
        if substantive_changed and rev.consent_status != "NOT_REQUESTED":
            rev.consent_status = "NOT_REQUESTED"
            rev.consent_requested_at = None
            rev.consent_responded_at = None
            if rev.visibility_status == "PUBLISHED":
                rev.visibility_status = "UNPUBLISHED"
                rev.published_at = None

        db.commit()
        db.refresh(rev)
        return cls._to_supervisor_out(db, rev)

    @classmethod
    def delete_review(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        review_id: uuid.UUID,
    ) -> None:
        rev = cls._get_owned_review(db, sup_actor.supervisor_id, review_id)
        db.delete(rev)
        db.commit()

    @classmethod
    def request_consent(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        review_id: uuid.UUID,
    ) -> SupervisorScholarReviewOut:
        rev = cls._get_owned_review(db, sup_actor.supervisor_id, review_id)
        verified, scholar_user_id, _ = cls._verify_scholar_supervision(
            db,
            supervisor_id=sup_actor.supervisor_id,
            applicant_profile_id=rev.scholar_applicant_profile_id,
            phd_candidate_id=rev.scholar_phd_candidate_id,
        )
        if not verified or scholar_user_id is None:
            raise PhdDomainError(
                "A verified scholar with an active user account must be associated before requesting consent.",
                status_code=400,
            )
        if rev.consent_status == "APPROVED":
            raise PhdDomainError("Scholar consent has already been approved for this review.", status_code=400)
        if rev.consent_status == "PENDING":
            raise PhdDomainError("A consent request is already pending for this review.", status_code=400)

        prev_status = rev.consent_status
        now = cls._now()
        rev.consent_status = "PENDING"
        rev.consent_requested_at = now
        rev.consent_responded_at = None
        if rev.visibility_status == "PUBLISHED":
            rev.visibility_status = "UNPUBLISHED"
            rev.published_at = None

        db.add(
            AnveshanScholarReviewConsentAudit(
                id=uuid.uuid4(),
                review_id=rev.id,
                supervisor_id=sup_actor.supervisor_id,
                scholar_applicant_profile_id=rev.scholar_applicant_profile_id,
                scholar_phd_candidate_id=rev.scholar_phd_candidate_id,
                action="CONSENT_REQUESTED",
                previous_consent_status=prev_status,
                new_consent_status="PENDING",
                actor_user_id=sup_actor.user_id,
                actor_role="SUPERVISOR",
                notes="Supervisor requested scholar consent for public review attribution.",
            )
        )
        cls._notify_user(
            db,
            user_id=scholar_user_id,
            title="Scholar Review Consent Requested",
            message=(
                f"{sup_actor.display_name} has requested your consent to publish a "
                f"{'video testimonial' if rev.review_type == 'VIDEO' else 'written review'} "
                f"titled \"{rev.title}\"."
            ),
            notif_type="workflow",
            event_type="shodhsetu.scholar_review.consent_requested",
        )
        db.commit()
        db.refresh(rev)
        return cls._to_supervisor_out(db, rev)

    @classmethod
    def publish_review(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        review_id: uuid.UUID,
    ) -> SupervisorScholarReviewOut:
        rev = cls._get_owned_review(db, sup_actor.supervisor_id, review_id)
        verified, _, _ = cls._verify_scholar_supervision(
            db,
            supervisor_id=sup_actor.supervisor_id,
            applicant_profile_id=rev.scholar_applicant_profile_id,
            phd_candidate_id=rev.scholar_phd_candidate_id,
        )
        if not verified:
            raise PhdDomainError(
                "Review must be associated with a verified scholar record before publishing.",
                status_code=400,
            )
        if rev.consent_status != "APPROVED":
            raise PhdDomainError(
                "Cannot publish review without explicit scholar consent approval.",
                status_code=400,
            )
        rev.visibility_status = "PUBLISHED"
        rev.published_at = cls._now()
        db.commit()
        db.refresh(rev)
        return cls._to_supervisor_out(db, rev)

    @classmethod
    def unpublish_review(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        review_id: uuid.UUID,
    ) -> SupervisorScholarReviewOut:
        rev = cls._get_owned_review(db, sup_actor.supervisor_id, review_id)
        rev.visibility_status = "UNPUBLISHED"
        rev.published_at = None
        db.commit()
        db.refresh(rev)
        return cls._to_supervisor_out(db, rev)

    # ------------------------------------------------------------------
    # Scholar Consent APIs
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_scholar_identities(
        db: Session, current_user: User
    ) -> Tuple[Optional[uuid.UUID], Optional[uuid.UUID]]:
        ap = db.scalar(select(ApplicantProfile).where(ApplicantProfile.user_id == current_user.id))
        ap_id = ap.id if ap is not None else None
        cand_id: Optional[uuid.UUID] = None
        if ap_id is not None:
            cand = db.scalar(
                select(PhdCandidate).where(PhdCandidate.applicant_profile_id == ap_id)
            )
            if cand is not None:
                cand_id = cand.id
        return ap_id, cand_id

    @classmethod
    def _verify_scholar_review_ownership(
        cls,
        db: Session,
        current_user: User,
        review_id: uuid.UUID,
    ) -> Tuple[AnveshanSupervisorScholarReview, Optional[uuid.UUID], Optional[uuid.UUID]]:
        rev = db.scalar(
            select(AnveshanSupervisorScholarReview).where(
                AnveshanSupervisorScholarReview.id == review_id
            )
        )
        if rev is None:
            raise PhdDomainError("Scholar review not found.", status_code=404)

        ap_id, cand_id = cls._resolve_scholar_identities(db, current_user)
        matches_ap = ap_id is not None and rev.scholar_applicant_profile_id == ap_id
        matches_cand = cand_id is not None and rev.scholar_phd_candidate_id == cand_id
        if not (matches_ap or matches_cand):
            raise PhdDomainError(
                "Access denied. Only the associated scholar may respond to this consent request.",
                status_code=403,
            )
        return rev, ap_id, cand_id

    @classmethod
    def list_scholar_consents(
        cls, db: Session, current_user: User
    ) -> List[ScholarConsentRequestOut]:
        ap_id, cand_id = cls._resolve_scholar_identities(db, current_user)
        if ap_id is None and cand_id is None:
            return []

        stmt = select(AnveshanSupervisorScholarReview)
        if ap_id is not None and cand_id is not None:
            stmt = stmt.where(
                (AnveshanSupervisorScholarReview.scholar_applicant_profile_id == ap_id)
                | (AnveshanSupervisorScholarReview.scholar_phd_candidate_id == cand_id)
            )
        elif ap_id is not None:
            stmt = stmt.where(
                AnveshanSupervisorScholarReview.scholar_applicant_profile_id == ap_id
            )
        else:
            stmt = stmt.where(
                AnveshanSupervisorScholarReview.scholar_phd_candidate_id == cand_id
            )

        reviews = db.scalars(
            stmt.where(AnveshanSupervisorScholarReview.consent_status != "NOT_REQUESTED")
            .order_by(AnveshanSupervisorScholarReview.created_at.desc())
        ).all()

        out: List[ScholarConsentRequestOut] = []
        for rev in reviews:
            sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == rev.supervisor_id))
            audits = db.scalars(
                select(AnveshanScholarReviewConsentAudit)
                .where(AnveshanScholarReviewConsentAudit.review_id == rev.id)
                .order_by(AnveshanScholarReviewConsentAudit.created_at.desc())
            ).all()
            out.append(
                ScholarConsentRequestOut(
                    review_id=rev.id,
                    supervisor_id=rev.supervisor_id,
                    supervisor_name=sup.full_name if sup else "Supervisor",
                    supervisor_designation=sup.designation if sup else None,
                    review_type=rev.review_type,  # type: ignore[arg-type]
                    title=rev.title,
                    content=rev.content,
                    youtube_url=rev.youtube_url,
                    youtube_video_id=extract_youtube_video_id(rev.youtube_url),
                    consent_status=rev.consent_status,  # type: ignore[arg-type]
                    visibility_status=rev.visibility_status,  # type: ignore[arg-type]
                    consent_requested_at=rev.consent_requested_at,
                    consent_responded_at=rev.consent_responded_at,
                    audit_history=[
                        ScholarReviewConsentAuditOut(
                            id=a.id,
                            review_id=a.review_id,
                            action=a.action,  # type: ignore[arg-type]
                            previous_consent_status=a.previous_consent_status,  # type: ignore[arg-type]
                            new_consent_status=a.new_consent_status,  # type: ignore[arg-type]
                            actor_user_id=a.actor_user_id,
                            actor_role=a.actor_role,  # type: ignore[arg-type]
                            notes=a.notes,
                            created_at=a.created_at,
                        )
                        for a in audits
                    ],
                )
            )
        return out

    @classmethod
    def respond_to_consent(
        cls,
        db: Session,
        current_user: User,
        review_id: uuid.UUID,
        decision: str,
        payload: Optional[ReviewConsentActionIn] = None,
    ) -> ScholarConsentRequestOut:
        rev, ap_id, cand_id = cls._verify_scholar_review_ownership(db, current_user, review_id)
        prev_status = rev.consent_status
        now = cls._now()

        if decision == "APPROVE":
            if prev_status != "PENDING":
                raise PhdDomainError(
                    "Only pending consent requests can be approved.", status_code=400
                )
            new_status = "APPROVED"
            audit_action = "CONSENT_APPROVED"
        elif decision == "DECLINE":
            if prev_status != "PENDING":
                raise PhdDomainError(
                    "Only pending consent requests can be declined.", status_code=400
                )
            new_status = "DECLINED"
            audit_action = "CONSENT_DECLINED"
            if rev.visibility_status == "PUBLISHED":
                rev.visibility_status = "UNPUBLISHED"
                rev.published_at = None
        elif decision == "WITHDRAW":
            if prev_status != "APPROVED":
                raise PhdDomainError(
                    "Only previously approved consent can be withdrawn.", status_code=400
                )
            new_status = "WITHDRAWN"
            audit_action = "CONSENT_WITHDRAWN"
            if rev.visibility_status == "PUBLISHED":
                rev.visibility_status = "UNPUBLISHED"
            rev.published_at = None
        else:
            raise PhdDomainError("Unsupported consent action.", status_code=400)

        rev.consent_status = new_status
        rev.consent_responded_at = now

        db.add(
            AnveshanScholarReviewConsentAudit(
                id=uuid.uuid4(),
                review_id=rev.id,
                supervisor_id=rev.supervisor_id,
                scholar_applicant_profile_id=ap_id or rev.scholar_applicant_profile_id,
                scholar_phd_candidate_id=cand_id or rev.scholar_phd_candidate_id,
                action=audit_action,
                previous_consent_status=prev_status,
                new_consent_status=new_status,
                actor_user_id=current_user.id,
                actor_role="SCHOLAR",
                notes=payload.notes if payload else None,
            )
        )

        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == rev.supervisor_id))
        if sup is not None and sup.user_id is not None:
            cls._notify_user(
                db,
                user_id=sup.user_id,
                title=f"Scholar Review Consent {new_status.title()}",
                message=(
                    f"Scholar consent for your review \"{rev.title}\" was "
                    f"{new_status.lower()}."
                ),
                notif_type="workflow",
                event_type=f"shodhsetu.scholar_review.{audit_action.lower()}",
            )

        db.commit()
        db.refresh(rev)
        items = cls.list_scholar_consents(db, current_user)
        for item in items:
            if item.review_id == rev.id:
                return item
        raise PhdDomainError("Unable to load updated consent record.", status_code=500)

    # ------------------------------------------------------------------
    # Public Read-Only Reviews Endpoint
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_public_supervisor(db: Session, id_or_slug: str) -> PhdSupervisor:
        pub_prof = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, id_or_slug)
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == uuid.UUID(pub_prof.id)))
        if sup is None:
            raise PhdDomainError("Public supervisor profile unavailable.", status_code=404)
        return sup

    @classmethod
    def list_public_supervisor_reviews(
        cls, db: Session, id_or_slug: str
    ) -> List[PublicScholarReviewOut]:
        sup = cls._resolve_public_supervisor(db, id_or_slug)

        rows = db.scalars(
            select(AnveshanSupervisorScholarReview)
            .where(
                AnveshanSupervisorScholarReview.supervisor_id == sup.id,
                AnveshanSupervisorScholarReview.visibility_status == "PUBLISHED",
                AnveshanSupervisorScholarReview.consent_status == "APPROVED",
            )
            .order_by(
                AnveshanSupervisorScholarReview.published_at.desc(),
                AnveshanSupervisorScholarReview.created_at.desc(),
            )
        ).all()

        out: List[PublicScholarReviewOut] = []
        for rev in rows:
            verified, _, display_name = cls._verify_scholar_supervision(
                db,
                supervisor_id=sup.id,
                applicant_profile_id=rev.scholar_applicant_profile_id,
                phd_candidate_id=rev.scholar_phd_candidate_id,
            )
            if not verified:
                continue
            out.append(
                PublicScholarReviewOut(
                    id=rev.id,
                    review_type=rev.review_type,  # type: ignore[arg-type]
                    title=rev.title,
                    content=rev.content,
                    youtube_url=rev.youtube_url,
                    youtube_video_id=extract_youtube_video_id(rev.youtube_url),
                    scholar_display_name=display_name,
                    scholar_verified_attribution=True,
                    published_at=rev.published_at,
                    created_at=rev.created_at,
                )
            )
        return out

    # ------------------------------------------------------------------
    # Supervisor Connection Request APIs
    # ------------------------------------------------------------------

    @staticmethod
    def _has_existing_supervision(
        db: Session, supervisor_id: uuid.UUID, applicant_profile_id: Optional[uuid.UUID]
    ) -> bool:
        if applicant_profile_id is None:
            return False
        supv = db.scalars(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.supervisor_id == supervisor_id,
                AnveshanScholarSupervision.applicant_profile_id == applicant_profile_id,
            )
        ).first()
        return supv is not None

    @classmethod
    def get_public_connection_status(
        cls,
        db: Session,
        id_or_slug: str,
        current_user: Optional[User],
    ) -> PublicSupervisorConnectionStatusOut:
        sup = cls._resolve_public_supervisor(db, id_or_slug)

        if current_user is None:
            return PublicSupervisorConnectionStatusOut(state="CONNECT")

        ap = db.scalar(select(ApplicantProfile).where(ApplicantProfile.user_id == current_user.id))
        ap_id = ap.id if ap is not None else None
        if cls._has_existing_supervision(db, sup.id, ap_id):
            return PublicSupervisorConnectionStatusOut(
                state="CONNECTED",
                is_existing_supervision=True,
                status_message="You are already associated with this supervisor.",
            )

        latest = db.scalars(
            select(AnveshanSupervisorConnectionRequest)
            .where(
                AnveshanSupervisorConnectionRequest.supervisor_id == sup.id,
                AnveshanSupervisorConnectionRequest.applicant_user_id == current_user.id,
            )
            .order_by(AnveshanSupervisorConnectionRequest.created_at.desc())
        ).first()

        if latest is None:
            return PublicSupervisorConnectionStatusOut(state="CONNECT")
        if latest.status == "PENDING":
            return PublicSupervisorConnectionStatusOut(
                state="PENDING",
                request_id=latest.id,
                status_message="Connection request is pending supervisor review.",
            )
        if latest.status == "ACCEPTED":
            return PublicSupervisorConnectionStatusOut(
                state="CONNECTED",
                request_id=latest.id,
                status_message="Your connection request was accepted.",
            )
        return PublicSupervisorConnectionStatusOut(
            state="DECLINED",
            request_id=latest.id,
            status_message="Your previous connection request was declined.",
        )

    @classmethod
    def create_connection_request(
        cls,
        db: Session,
        id_or_slug: str,
        current_user: User,
        payload: ConnectionRequestCreateIn,
    ) -> SupervisorConnectionRequestOut:
        sup = cls._resolve_public_supervisor(db, id_or_slug)

        ap = db.scalar(select(ApplicantProfile).where(ApplicantProfile.user_id == current_user.id))
        ap_id = ap.id if ap is not None else None

        if cls._has_existing_supervision(db, sup.id, ap_id):
            raise PhdDomainError(
                "You already have an existing supervision relationship with this supervisor.",
                status_code=409,
            )

        existing_pending = db.scalars(
            select(AnveshanSupervisorConnectionRequest).where(
                AnveshanSupervisorConnectionRequest.supervisor_id == sup.id,
                AnveshanSupervisorConnectionRequest.applicant_user_id == current_user.id,
                AnveshanSupervisorConnectionRequest.status == "PENDING",
            )
        ).first()
        if existing_pending is not None:
            raise PhdDomainError(
                "A connection request to this supervisor is already pending.",
                status_code=409,
            )

        req = AnveshanSupervisorConnectionRequest(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            applicant_user_id=current_user.id,
            applicant_profile_id=ap_id,
            message=payload.message,
            status="PENDING",
        )
        db.add(req)

        applicant_name = (
            f"{current_user.first_name or ''} {current_user.last_name or ''}".strip()
            or current_user.login_id
            or "Research Scholar"
        )
        if sup.user_id is not None:
            cls._notify_user(
                db,
                user_id=sup.user_id,
                title="New Scholar Connection Request",
                message=f"{applicant_name} has requested to connect with you regarding research supervision.",
                notif_type="workflow",
                event_type="shodhsetu.supervisor.connection_requested",
            )

        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdDomainError(
                "A connection request to this supervisor is already pending.",
                status_code=409,
            ) from exc
        db.refresh(req)
        return cls._to_connection_out(db, req, sup=sup, applicant_user=current_user, applicant_profile=ap)

    @staticmethod
    def _to_connection_out(
        db: Session,
        req: AnveshanSupervisorConnectionRequest,
        *,
        sup: Optional[PhdSupervisor] = None,
        applicant_user: Optional[User] = None,
        applicant_profile: Optional[ApplicantProfile] = None,
    ) -> SupervisorConnectionRequestOut:
        sup_obj = sup or db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == req.supervisor_id))
        user_obj = applicant_user or db.scalar(select(User).where(User.id == req.applicant_user_id))
        ap_obj = applicant_profile or (
            db.scalar(select(ApplicantProfile).where(ApplicantProfile.id == req.applicant_profile_id))
            if req.applicant_profile_id
            else None
        )
        applicant_name = (
            f"{user_obj.first_name or ''} {user_obj.last_name or ''}".strip()
            or user_obj.login_id
            or "Research Scholar"
            if user_obj
            else "Research Scholar"
        )
        return SupervisorConnectionRequestOut(
            id=req.id,
            supervisor_id=req.supervisor_id,
            supervisor_name=sup_obj.full_name if sup_obj else None,
            applicant_user_id=req.applicant_user_id,
            applicant_profile_id=req.applicant_profile_id,
            applicant_name=applicant_name,
            applicant_department=ap_obj.department if ap_obj else None,
            message=req.message,
            status=req.status,  # type: ignore[arg-type]
            supervisor_response_note=req.supervisor_response_note,
            responded_at=req.responded_at,
            created_at=req.created_at,
            updated_at=req.updated_at,
        )

    @classmethod
    def list_supervisor_connection_requests(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> List[SupervisorConnectionRequestOut]:
        rows = db.scalars(
            select(AnveshanSupervisorConnectionRequest)
            .where(AnveshanSupervisorConnectionRequest.supervisor_id == sup_actor.supervisor_id)
            .order_by(AnveshanSupervisorConnectionRequest.created_at.desc())
        ).all()
        return [cls._to_connection_out(db, r, sup=sup_actor.supervisor) for r in rows]

    @classmethod
    def list_applicant_connection_requests(
        cls, db: Session, current_user: User
    ) -> List[SupervisorConnectionRequestOut]:
        rows = db.scalars(
            select(AnveshanSupervisorConnectionRequest)
            .where(AnveshanSupervisorConnectionRequest.applicant_user_id == current_user.id)
            .order_by(AnveshanSupervisorConnectionRequest.created_at.desc())
        ).all()
        return [cls._to_connection_out(db, r, applicant_user=current_user) for r in rows]

    @classmethod
    def respond_to_connection_request(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        request_id: uuid.UUID,
        decision: str,
        payload: Optional[ConnectionRequestDecisionIn] = None,
    ) -> SupervisorConnectionRequestOut:
        req = db.scalar(
            select(AnveshanSupervisorConnectionRequest).where(
                AnveshanSupervisorConnectionRequest.id == request_id
            )
        )
        if req is None:
            raise PhdDomainError("Connection request not found.", status_code=404)
        if req.supervisor_id != sup_actor.supervisor_id:
            raise PhdDomainError(
                "You are not authorized to respond to another supervisor's connection request.",
                status_code=403,
            )
        if req.status != "PENDING":
            raise PhdDomainError(
                "This connection request has already been processed.", status_code=400
            )

        if decision not in {"ACCEPTED", "DECLINED"}:
            raise PhdDomainError("Invalid connection request decision.", status_code=400)

        req.status = decision
        req.supervisor_response_note = payload.response_note if payload else None
        req.responded_at = cls._now()
        req.responded_by_user_id = sup_actor.user_id

        cls._notify_user(
            db,
            user_id=req.applicant_user_id,
            title=f"Supervisor Connection Request {decision.title()}",
            message=f"{sup_actor.display_name} has {decision.lower()} your connection request.",
            notif_type="workflow",
            event_type=f"shodhsetu.supervisor.connection_{decision.lower()}",
        )

        db.commit()
        db.refresh(req)
        return cls._to_connection_out(db, req, sup=sup_actor.supervisor)
