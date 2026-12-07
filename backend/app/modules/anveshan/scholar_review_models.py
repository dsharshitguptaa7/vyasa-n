"""
SHODHSETU (ANVESHAN) Scholar Reviews, Consent Audit, and Supervisor Connection Request Models.

Reuses canonical:
- `PhdSupervisor` (`sama_phd_supervisors`)
- `ApplicantProfile` (`applicant_profiles`)
- `PhdCandidate` (`sama_phd_candidates`)
- `AnveshanScholarSupervision` (`anveshan_scholar_supervisions`)
- `User` (`users`)
"""
from datetime import datetime
from typing import Any, Dict, Optional
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AnveshanSupervisorScholarReview(Base):
    """
    Written scholar reviews and YouTube video testimonials managed by an
    authenticated Supervisor, subject to verified scholar association and
    explicit scholar consent prior to public visibility.
    """

    __tablename__ = "anveshan_supervisor_scholar_reviews"
    __table_args__ = (
        CheckConstraint(
            "review_type IN ('WRITTEN', 'VIDEO')",
            name="ck_anv_sup_rev_type",
        ),
        CheckConstraint(
            "consent_status IN ('NOT_REQUESTED', 'PENDING', 'APPROVED', 'DECLINED', 'WITHDRAWN')",
            name="ck_anv_sup_rev_consent_status",
        ),
        CheckConstraint(
            "visibility_status IN ('DRAFT', 'PUBLISHED', 'UNPUBLISHED')",
            name="ck_anv_sup_rev_visibility_status",
        ),
        CheckConstraint(
            "(visibility_status != 'PUBLISHED') OR (consent_status = 'APPROVED')",
            name="ck_anv_sup_rev_published_requires_consent",
        ),
        Index("ix_anv_sup_rev_supervisor", "supervisor_id"),
        Index(
            "ix_anv_sup_rev_sup_vis_consent",
            "supervisor_id",
            "visibility_status",
            "consent_status",
        ),
        Index("ix_anv_sup_rev_applicant_profile", "scholar_applicant_profile_id"),
        Index("ix_anv_sup_rev_phd_candidate", "scholar_phd_candidate_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    scholar_applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    scholar_phd_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="SET NULL"),
        nullable=True,
    )

    review_type: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    youtube_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    consent_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="NOT_REQUESTED",
        server_default=text("'NOT_REQUESTED'"),
    )
    visibility_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="DRAFT",
        server_default=text("'DRAFT'"),
    )

    consent_requested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])
    applicant_profile = relationship("ApplicantProfile", foreign_keys=[scholar_applicant_profile_id])
    phd_candidate = relationship("PhdCandidate", foreign_keys=[scholar_phd_candidate_id])
    consent_audits = relationship(
        "AnveshanScholarReviewConsentAudit",
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="AnveshanScholarReviewConsentAudit.created_at.desc()",
    )


class AnveshanScholarReviewConsentAudit(Base):
    """Immutable audit log of all scholar consent requests and scholar decisions."""

    __tablename__ = "anveshan_scholar_review_consent_audits"
    __table_args__ = (
        CheckConstraint(
            "action IN ('CONSENT_REQUESTED', 'CONSENT_APPROVED', 'CONSENT_DECLINED', 'CONSENT_WITHDRAWN')",
            name="ck_anv_rev_consent_audit_action",
        ),
        CheckConstraint(
            "actor_role IN ('SUPERVISOR', 'SCHOLAR')",
            name="ck_anv_rev_consent_audit_actor_role",
        ),
        Index("ix_anv_rev_consent_audit_review", "review_id", "created_at"),
        Index("ix_anv_rev_consent_audit_app", "scholar_applicant_profile_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_supervisor_scholar_reviews.id", ondelete="CASCADE"),
        nullable=False,
    )
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    scholar_applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    scholar_phd_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_consent_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    new_consent_status: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    review = relationship("AnveshanSupervisorScholarReview", back_populates="consent_audits")


class AnveshanSupervisorConnectionRequest(Base):
    """
    Connection requests initiated by authenticated prospective/current scholars
    to explore research guidance with a Supervisor.
    Accepting a request does NOT automatically create an AnveshanScholarSupervision record.
    """

    __tablename__ = "anveshan_supervisor_connection_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'DECLINED')",
            name="ck_anv_sup_conn_status",
        ),
        Index(
            "uq_anv_sup_conn_pending",
            "supervisor_id",
            "applicant_user_id",
            unique=True,
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index("ix_anv_sup_conn_supervisor", "supervisor_id", "status"),
        Index("ix_anv_sup_conn_applicant", "applicant_user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    applicant_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="PENDING",
        server_default=text("'PENDING'"),
    )
    supervisor_response_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    responded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    responded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])
    applicant_user = relationship("User", foreign_keys=[applicant_user_id])
    applicant_profile = relationship("ApplicantProfile", foreign_keys=[applicant_profile_id])
