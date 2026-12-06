"""
Step 1 Pre-PhD Quality Check models: Committee Reviews, Dean Approval Rounds,
and Immutable Multi-Round VC e-Office Tracking.
"""
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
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
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.modules.sama_veda.phd.models.enums import PhdStep1ApprovalDecision, PhdVcEofficeStatus


class PhdCommitteeReview(Base):
    """Structured Step 1 Quality Check / RAC committee review record per cycle."""

    __tablename__ = "sama_phd_committee_reviews"
    __table_args__ = (
        CheckConstraint("review_cycle_number >= 1", name="ck_sama_phd_comm_cycle_pos"),
        CheckConstraint(
            "review_outcome IN ('RECOMMENDED','RECOMMENDED_WITH_MODIFICATIONS','DEFERRED','NOT_RECOMMENDED')",
            name="ck_sama_phd_comm_outcome",
        ),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_comm_cand_id"),
        UniqueConstraint("candidate_id", "review_cycle_number", name="uq_sama_phd_comm_cycle"),
        ForeignKeyConstraint(
            ["candidate_id", "supporting_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_comm_supp_doc",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    review_cycle_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    committee_name: Mapped[str] = mapped_column(String(200), nullable=False)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False)
    committee_members_json: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        comment="Structured committee roster for this review meeting",
    )
    review_outcome: Mapped[str] = mapped_column(String(50), nullable=False)
    remarks: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    recorded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class PhdStep1Approval(Base):
    """Step 1 Manager -> Dean submission and determination round."""

    __tablename__ = "sama_phd_step1_approvals"
    __table_args__ = (
        CheckConstraint("round_number >= 1", name="ck_sama_phd_step1_round_pos"),
        CheckConstraint(
            "decision IN ('PENDING', 'APPROVED', 'RETURNED', 'REJECTED')",
            name="ck_sama_phd_step1_decision",
        ),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_step1_cand_id"),
        UniqueConstraint("candidate_id", "round_number", name="uq_sama_phd_step1_round"),
        ForeignKeyConstraint(
            ["candidate_id", "committee_review_id"],
            ["sama_phd_committee_reviews.candidate_id", "sama_phd_committee_reviews.id"],
            name="fk_sama_phd_step1_comm_review",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_sama_phd_step1_one_pending",
            "candidate_id",
            unique=True,
            postgresql_where=text("decision = 'PENDING'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    committee_review_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    submitted_by_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    submission_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    decision: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PhdStep1ApprovalDecision.PENDING.value,
        server_default=PhdStep1ApprovalDecision.PENDING.value,
    )
    decided_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    decided_by_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    decided_by_name_snapshot: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    decision_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PhdVcEofficeRecord(Base):
    """
    Immutable multi-round manual VC e-Office tracking record.
    Submission fields + initiation_remarks are immutable from INSERT; outcome fields are write-once.
    """

    __tablename__ = "sama_phd_vc_eoffice_records"
    __table_args__ = (
        CheckConstraint("eoffice_round_number >= 1", name="ck_sama_phd_vce_round_pos"),
        CheckConstraint(
            "vc_status IN ('VC_EOFFICE_PENDING', 'VC_APPROVED', 'VC_RETURNED', 'VC_REJECTED')",
            name="ck_sama_phd_vce_status",
        ),
        CheckConstraint(
            "(vc_status = 'VC_EOFFICE_PENDING' AND vc_decision_date IS NULL AND decided_recorded_at IS NULL) "
            "OR (vc_status IN ('VC_APPROVED','VC_RETURNED','VC_REJECTED') "
            "AND vc_decision_date IS NOT NULL AND decided_recorded_at IS NOT NULL)",
            name="ck_sama_phd_vce_outcome_consistency",
        ),
        CheckConstraint(
            "(vc_status != 'VC_APPROVED') OR (proof_document_id IS NOT NULL)",
            name="ck_sama_phd_vce_approved_proof",
        ),
        UniqueConstraint("candidate_id", "eoffice_round_number", name="uq_sama_phd_vce_round"),
        ForeignKeyConstraint(
            ["candidate_id", "step1_approval_id"],
            ["sama_phd_step1_approvals.candidate_id", "sama_phd_step1_approvals.id"],
            name="fk_sama_phd_vce_step1_approval",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "proof_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_vce_proof_doc",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_sama_phd_vce_one_current",
            "candidate_id",
            unique=True,
            postgresql_where=text("is_current IS TRUE"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    eoffice_round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))

    # Immutable submission details
    step1_approval_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    eoffice_file_number: Mapped[str] = mapped_column(String(120), nullable=False)
    sent_to_vc_date: Mapped[date] = mapped_column(Date, nullable=False)
    initiation_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    initiated_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    initiated_by_role_snapshot: Mapped[str] = mapped_column(String(60), nullable=False)
    initiated_by_name_snapshot: Mapped[str] = mapped_column(String(180), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Write-once outcome fields
    vc_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PhdVcEofficeStatus.VC_EOFFICE_PENDING.value,
        server_default=PhdVcEofficeStatus.VC_EOFFICE_PENDING.value,
    )
    vc_decision_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    decision_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    proof_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    decided_recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    decided_recorded_by_role_snapshot: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    decided_recorded_by_name_snapshot: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    decided_recorded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
