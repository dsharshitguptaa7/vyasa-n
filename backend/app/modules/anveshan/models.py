"""
ANVESHAN (Rig Veda — Research & Knowledge Creation) Domain Models.

Stores historical and active supervisor-scholar assignment records without
duplicating canonical scholar (`applicant_profiles`, `users`, `sama_phd_candidates`)
or supervisor (`sama_phd_supervisors`) entities.
"""
from datetime import date, datetime
from enum import Enum as PyEnum
from typing import Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ScholarResearchStatus(str, PyEnum):
    """Canonical lifecycle status values for university Research Scholars."""

    REGISTERED = "REGISTERED"
    COURSEWORK = "COURSEWORK"
    IN_PROGRESS = "IN_PROGRESS"
    THESIS_SUBMITTED = "THESIS_SUBMITTED"
    AWARDED = "AWARDED"
    COMPLETED = "COMPLETED"
    DISCONTINUED = "DISCONTINUED"


ACTIVE_SCHOLAR_STATUSES = {
    ScholarResearchStatus.REGISTERED.value,
    ScholarResearchStatus.COURSEWORK.value,
    ScholarResearchStatus.IN_PROGRESS.value,
    ScholarResearchStatus.THESIS_SUBMITTED.value,
}

COMPLETED_SCHOLAR_STATUSES = {
    ScholarResearchStatus.AWARDED.value,
    ScholarResearchStatus.COMPLETED.value,
}

VALID_SCHOLAR_STATUS_VALUES = {status.value for status in ScholarResearchStatus}


class AnveshanScholarSupervision(Base):
    """
    Temporal assignment linking a Research Scholar (`applicant_profiles` and/or
    `sama_phd_candidates`) to an institutional Supervisor (`sama_phd_supervisors`).

    Historical rows (`is_current = False`) are preserved permanently whenever a
    scholar changes supervisors so Supervisor profiles can accurately report
    Currently Guided, Previously Guided, Completed / Awarded, and Total Scholars.
    """

    __tablename__ = "anveshan_scholar_supervisions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    phd_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    supervision_role: Mapped[str] = mapped_column(
        String(32),
        default="SUPERVISOR",
        server_default=text("'SUPERVISOR'"),
        nullable=False,
        index=True,
    )
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
        index=True,
    )
    assigned_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    ended_at: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
    )
    change_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    completion_status_override: Mapped[Optional[str]] = mapped_column(
        String(16),
        nullable=True,
    )
    completion_year_override: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    assigned_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    ended_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    applicant_profile = relationship("ApplicantProfile", foreign_keys=[applicant_profile_id])
    phd_candidate = relationship("PhdCandidate", foreign_keys=[phd_candidate_id])
    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])

    __table_args__ = (
        CheckConstraint(
            "applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL",
            name="ck_anv_supv_target_present",
        ),
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= assigned_from",
            name="ck_anv_supv_dates_order",
        ),
        CheckConstraint(
            "supervision_role IN ('SUPERVISOR', 'CO_SUPERVISOR')",
            name="ck_anv_supv_role_valid",
        ),
        Index(
            "uq_anv_supv_active_sup_app_role",
            "supervisor_id",
            "applicant_profile_id",
            "supervision_role",
            unique=True,
            postgresql_where=text("is_current IS TRUE AND applicant_profile_id IS NOT NULL"),
        ),
        Index(
            "uq_anv_supv_active_sup_cand_role",
            "supervisor_id",
            "phd_candidate_id",
            "supervision_role",
            unique=True,
            postgresql_where=text("is_current IS TRUE AND phd_candidate_id IS NOT NULL"),
        ),
        Index(
            "uq_anv_supv_one_current_primary_app",
            "applicant_profile_id",
            unique=True,
            postgresql_where=text(
                "is_current IS TRUE AND applicant_profile_id IS NOT NULL AND supervision_role = 'SUPERVISOR'"
            ),
        ),
        Index(
            "uq_anv_supv_one_current_primary_cand",
            "phd_candidate_id",
            unique=True,
            postgresql_where=text(
                "is_current IS TRUE AND phd_candidate_id IS NOT NULL AND supervision_role = 'SUPERVISOR'"
            ),
        ),
    )


class AnveshanPublicProfile(Base):
    """
    Public visibility & showcase metadata for canonical Supervisor (`sama_phd_supervisors`)
    and Research Scholar (`applicant_profiles` / `sama_phd_candidates`) entities.

    Supervisor (`SUPERVISOR`, `FACULTY_RESEARCHER`) profiles are automatically public upon
    creation. Research Scholar (`SCHOLAR`) profiles remain manager-controlled (`False` by
    default). Private contact details, DOB, internal notes, and unverified Scopus IDs are
    never exposed publicly.
    """

    __tablename__ = "anveshan_public_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    target_type: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        index=True,
    )
    supervisor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    phd_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    public_slug: Mapped[Optional[str]] = mapped_column(
        String(220),
        nullable=True,
        unique=True,
        index=True,
    )
    is_public_visible: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
        index=True,
    )
    public_photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_photo_public: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    academic_qualifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_qualifications_public: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    research_interests: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    research_expertise: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_interests_public: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    is_co_supervisor_public: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    research_achievements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_achievements_public: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    public_bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    approved_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])
    applicant_profile = relationship("ApplicantProfile", foreign_keys=[applicant_profile_id])
    phd_candidate = relationship("PhdCandidate", foreign_keys=[phd_candidate_id])

    __table_args__ = (
        CheckConstraint(
            "target_type IN ('SUPERVISOR', 'FACULTY_RESEARCHER', 'SCHOLAR')",
            name="ck_anv_pub_target_type",
        ),
        CheckConstraint(
            "(target_type IN ('SUPERVISOR', 'FACULTY_RESEARCHER') AND supervisor_id IS NOT NULL "
            "AND applicant_profile_id IS NULL AND phd_candidate_id IS NULL) OR "
            "(target_type = 'SCHOLAR' AND supervisor_id IS NULL "
            "AND (applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL))",
            name="ck_anv_pub_target_integrity",
        ),
    )


class AnveshanSuperannuationOverrideHistory(Base):
    """Audit trail of calculated superannuation dates, DOB changes, and Manager overrides."""

    __tablename__ = "anveshan_superannuation_override_history"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    previous_dob: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    new_dob: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    previous_calculated_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    new_calculated_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    previous_effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    new_effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])
