"""
Core Ph.D. candidate dossier, append-only stage history, and versioned private vault models.
"""
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.modules.sama_veda.phd.models.enums import (
    PhdResearchMode,
    PhdStep1Status,
    PhdStep2Status,
    PhdWorkflowStage,
)

if TYPE_CHECKING:
    from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
    from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor


class PhdCandidate(Base):
    """
    Core internal Ph.D. candidate dossier.
    Intentionally requires NO VYASA user account (vyasa_user_id and applicant_profile_id are optional).
    """

    __tablename__ = "sama_phd_candidates"
    __table_args__ = (
        CheckConstraint(
            "research_mode IN ('FULL_TIME', 'PART_TIME', 'OTHER')",
            name="ck_sama_phd_cand_research_mode",
        ),
        CheckConstraint(
            "workflow_stage IN ('QC_DRAFT','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN',"
            "'DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED',"
            "'REPORTS_PENDING','READY_FOR_VIVA','CLOSED','CANCELLED')",
            name="ck_sama_phd_cand_workflow_stage",
        ),
        CheckConstraint(
            "step1_status IN ('NOT_SUBMITTED','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN',"
            "'DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED')",
            name="ck_sama_phd_cand_step1_status",
        ),
        CheckConstraint(
            "step2_status IN ('NOT_STARTED','REPORTS_IN_PROGRESS','READY_FOR_VIVA','VIVA_SCHEDULED')",
            name="ck_sama_phd_cand_step2_status",
        ),
        CheckConstraint(
            "(is_cancelled = FALSE) OR (cancelled_at IS NOT NULL AND cancellation_reason IS NOT NULL)",
            name="ck_sama_phd_cand_cancel_meta",
        ),
        ForeignKeyConstraint(
            ["id", "thesis_dispatch_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_cand_dispatch_doc",
            ondelete="RESTRICT",
            use_alter=True,
        ),
        Index(
            "uq_sama_phd_cand_reg_no_norm",
            text("lower(trim(registration_number))"),
            unique=True,
        ),
        Index("ix_sama_phd_cand_subject_stage", "subject_id", "workflow_stage"),
        Index("ix_sama_phd_cand_stage_created", "workflow_stage", text("created_at DESC")),
        Index("ix_sama_phd_cand_batch", "admission_batch"),
        Index(
            "ix_sama_phd_cand_thesis_sent",
            "thesis_sent_date",
            postgresql_where=text("thesis_sent_date IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    case_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    registration_number: Mapped[str] = mapped_column(String(80), nullable=False)
    enrollment_number: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    candidate_name: Mapped[str] = mapped_column(String(200), nullable=False)
    candidate_email: Mapped[str] = mapped_column(String(255), nullable=False)
    candidate_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    # Mandatory reuse of NIVARAN subject mapping + controlled historical snapshots
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_subjects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_cluster_id_snapshot: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    research_centre_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_research_centres.id", ondelete="RESTRICT"),
        nullable=True,
    )
    research_centre_name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)

    supervisor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="RESTRICT"),
        nullable=True,
    )
    supervisor_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    supervisor_email_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    supervisor_designation_snapshot: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    co_supervisor_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    admission_batch: Mapped[str] = mapped_column(String(60), nullable=False)
    admission_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    research_mode: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PhdResearchMode.FULL_TIME.value,
        server_default=PhdResearchMode.FULL_TIME.value,
    )
    thesis_title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Optional cross-reference only; candidate never logs in
    vyasa_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
        nullable=True,
    )

    workflow_stage: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=PhdWorkflowStage.QC_DRAFT.value,
        server_default=PhdWorkflowStage.QC_DRAFT.value,
    )
    step1_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=PhdStep1Status.NOT_SUBMITTED.value,
        server_default=PhdStep1Status.NOT_SUBMITTED.value,
    )
    step2_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=PhdStep2Status.NOT_STARTED.value,
        server_default=PhdStep2Status.NOT_STARTED.value,
    )

    # Step 2 dispatch anchor
    thesis_sent_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    thesis_dispatch_reference: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    thesis_dispatch_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    thesis_dispatch_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    is_cancelled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )

    # ANVESHAN directory metadata for PHD_TRACKING-only scholars (never mutates Ph.D. workflow stages)
    anveshan_is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    anveshan_research_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    anveshan_department: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    anveshan_campus_or_college: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    anveshan_research_area: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    updated_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    subject: Mapped["Subject"] = relationship("Subject", foreign_keys=[subject_id])
    research_centre: Mapped[Optional["PhdResearchCentre"]] = relationship(
        "PhdResearchCentre", foreign_keys=[research_centre_id]
    )
    supervisor: Mapped[Optional["PhdSupervisor"]] = relationship(
        "PhdSupervisor", foreign_keys=[supervisor_id]
    )
    stage_history: Mapped[List["PhdCandidateStageHistory"]] = relationship(
        "PhdCandidateStageHistory",
        back_populates="candidate",
        order_by="PhdCandidateStageHistory.created_at.asc()",
    )
    documents: Mapped[List["PhdCandidateDocument"]] = relationship(
        "PhdCandidateDocument",
        back_populates="candidate",
        foreign_keys="PhdCandidateDocument.candidate_id",
        order_by="PhdCandidateDocument.created_at.asc()",
    )


class PhdCandidateStageHistory(Base):
    """Append-only candidate milestone and stage-transition log."""

    __tablename__ = "sama_phd_candidate_stage_history"
    __table_args__ = (
        CheckConstraint(
            "event_category IN ('STAGE_TRANSITION', 'SAME_STAGE_ACTION', 'ADMINISTRATIVE_LOG')",
            name="ck_sama_phd_hist_event_cat",
        ),
        CheckConstraint(
            "step_domain IN ('ONBOARDING','SUBJECT_CORRECTION','STEP1_DEAN','STEP1_VC_EOFFICE',"
            "'STEP2_DISPATCH','STEP2_EXPERT','STEP2_REPORT','VIVA_CLOSURE','CANCELLATION')",
            name="ck_sama_phd_hist_step_domain",
        ),
        CheckConstraint(
            "(event_category = 'STAGE_TRANSITION' AND (from_stage IS DISTINCT FROM to_stage)) "
            "OR (event_category IN ('SAME_STAGE_ACTION', 'ADMINISTRATIVE_LOG'))",
            name="ck_sama_phd_hist_stage_diff",
        ),
        Index("ix_sama_phd_hist_cand_time", "candidate_id", "created_at"),
        Index("ix_sama_phd_hist_cat", "candidate_id", "event_category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_category: Mapped[str] = mapped_column(String(30), nullable=False)
    step_domain: Mapped[str] = mapped_column(String(30), nullable=False)
    from_stage: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    to_stage: Mapped[str] = mapped_column(String(40), nullable=False)
    action_name: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    actor_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_role_snapshot: Mapped[str] = mapped_column(String(60), nullable=False)
    actor_name_snapshot: Mapped[str] = mapped_column(String(180), nullable=False)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    candidate: Mapped["PhdCandidate"] = relationship("PhdCandidate", back_populates="stage_history")


class PhdCandidateDocument(Base):
    """
    Private vault document metadata backed by VYASA centralized storage_service.
    Enforces single current version per (candidate_id, document_group_key).
    (Named PhdCandidateDocument to avoid declarative class registry collision with phd_rag.models.PhdDocument.)
    """

    __tablename__ = "sama_phd_documents"
    __table_args__ = (
        CheckConstraint(
            "category IN ('QUALITY_CHECK_DOSSIER','COMMITTEE_REVIEW_MINUTES','PLAGIARISM_REPORT',"
            "'DEAN_SUPPORTING','VC_EOFFICE_PROOF','THESIS_DISPATCH_PROOF','EXPERT_DISPATCH_PROOF',"
            "'EXPERT_REPORT','REPLACED_EXPERT_LATE_REPORT','DIRECTIVE_ATTACHMENT','VIVA_SUPPORTING','OTHER')",
            name="ck_sama_phd_doc_category",
        ),
        CheckConstraint("version_number >= 1", name="ck_sama_phd_doc_ver_pos"),
        CheckConstraint("file_size_bytes > 0", name="ck_sama_phd_doc_size_pos"),
        CheckConstraint(
            "(version_number = 1 AND replaces_document_id IS NULL) "
            "OR (version_number > 1 AND replaces_document_id IS NOT NULL)",
            name="ck_sama_phd_doc_ver_chain",
        ),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_doc_cand_id"),
        UniqueConstraint("candidate_id", "document_group_key", "version_number", name="uq_sama_phd_doc_group_ver"),
        ForeignKeyConstraint(
            ["candidate_id", "replaces_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_doc_replaces",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_sama_phd_doc_one_current_per_group",
            "candidate_id",
            "document_group_key",
            unique=True,
            postgresql_where=text("is_current IS TRUE"),
        ),
        Index("ix_sama_phd_doc_cat_curr", "candidate_id", "category", "is_current"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    document_group_key: Mapped[str] = mapped_column(String(120), nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    replaces_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    uploaded_by_role_snapshot: Mapped[str] = mapped_column(String(60), nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    archived_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    candidate: Mapped["PhdCandidate"] = relationship(
        "PhdCandidate", back_populates="documents", foreign_keys=[candidate_id]
    )
