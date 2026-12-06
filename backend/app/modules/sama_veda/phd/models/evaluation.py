"""
Step 2 Thesis Evaluation, Overdue Reminder Event/Attempt, and VIVA Scheduling models.
"""
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.modules.sama_veda.phd.models.enums import PhdEvaluationReportStatus, PhdReminderEventStatus


class PhdExpertAssignment(Base):
    """
    Per-candidate manual 3-slot expert assignment ledger preserving full replacement history.
    At most one current assignment exists per (candidate_id, slot_number) via partial unique index.
    """

    __tablename__ = "sama_phd_expert_assignments"
    __table_args__ = (
        CheckConstraint("slot_number IN (1, 2, 3)", name="ck_sama_phd_exp_slot"),
        CheckConstraint("assignment_sequence >= 1", name="ck_sama_phd_exp_seq_pos"),
        CheckConstraint(
            "(is_current = TRUE AND replaced_at IS NULL) OR (is_current = FALSE AND replaced_at IS NOT NULL)",
            name="ck_sama_phd_exp_current_replaced_sync",
        ),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_exp_cand_id"),
        UniqueConstraint("candidate_id", "slot_number", "assignment_sequence", name="uq_sama_phd_exp_slot_seq"),
        ForeignKeyConstraint(
            ["candidate_id", "dispatch_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_exp_dispatch_doc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "replaced_by_assignment_id"],
            ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
            name="fk_sama_phd_exp_replaced_by",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_sama_phd_exp_one_current_per_slot",
            "candidate_id",
            "slot_number",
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
    slot_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    assignment_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))

    expert_name: Mapped[str] = mapped_column(String(200), nullable=False)
    expert_designation: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    expert_institution: Mapped[str] = mapped_column(String(255), nullable=False)
    expert_email: Mapped[str] = mapped_column(String(255), nullable=False)
    expert_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    expert_specialization: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    expert_category: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    dispatch_date: Mapped[date] = mapped_column(Date, nullable=False)
    dispatch_reference: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    dispatch_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    assigned_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    replaced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    replacement_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    replaced_by_assignment_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)


class PhdExpertEvaluation(Base):
    """Independent 1:1 evaluation tracking record per expert assignment."""

    __tablename__ = "sama_phd_expert_evaluations"
    __table_args__ = (
        CheckConstraint(
            "report_status IN ('PENDING', 'RECEIVED', 'SUPERSEDED_BY_REPLACEMENT')",
            name="ck_sama_phd_eval_status",
        ),
        CheckConstraint("report_version >= 0", name="ck_sama_phd_eval_ver_nonneg"),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_eval_cand_id"),
        UniqueConstraint("expert_assignment_id", name="uq_sama_phd_eval_assignment"),
        ForeignKeyConstraint(
            ["candidate_id", "expert_assignment_id"],
            ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
            name="fk_sama_phd_eval_assignment",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "report_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_eval_report_doc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "late_report_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_eval_late_doc",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_sama_phd_eval_pending",
            "report_status",
            "candidate_id",
            postgresql_where=text("report_status = 'PENDING'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    expert_assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    report_status: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=PhdEvaluationReportStatus.PENDING.value,
        server_default=PhdEvaluationReportStatus.PENDING.value,
    )
    report_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    first_report_received_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    report_received_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    recommendation: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_correction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    report_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    recorded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Optional archival fields kept nullable until P1-D is finalized
    late_report_received_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    late_report_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    late_report_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    late_report_recorded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    late_report_recorded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class PhdReminderEvent(Base):
    """Idempotent daily reminder obligation keyed by (evaluation_id, reminder_date_ist)."""

    __tablename__ = "sama_phd_reminder_events"
    __table_args__ = (
        CheckConstraint(
            "baseline_policy_used IN ('INITIAL_THESIS_SENT_DATE','REPLACEMENT_THESIS_SENT_DATE','REPLACEMENT_EXPERT_DISPATCH_DATE')",
            name="ck_sama_phd_rem_evt_policy",
        ),
        CheckConstraint("days_pending_at_event > 15", name="ck_sama_phd_rem_evt_gt15"),
        CheckConstraint(
            "event_status IN ('PENDING_DISPATCH','DISPATCHED','FAILED_NEEDS_RETRY','BLOCKED_UNROUTABLE')",
            name="ck_sama_phd_rem_evt_status",
        ),
        UniqueConstraint("evaluation_id", "reminder_date_ist", name="uq_sama_phd_rem_evt_eval_date"),
        ForeignKeyConstraint(
            ["candidate_id", "expert_assignment_id"],
            ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
            name="fk_sama_phd_rem_evt_assignment",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "evaluation_id"],
            ["sama_phd_expert_evaluations.candidate_id", "sama_phd_expert_evaluations.id"],
            name="fk_sama_phd_rem_evt_evaluation",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_sama_phd_rem_evt_retryable",
            "reminder_date_ist",
            "event_status",
            postgresql_where=text(
                "event_status IN ('PENDING_DISPATCH', 'FAILED_NEEDS_RETRY', 'BLOCKED_UNROUTABLE')"
            ),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    expert_assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    evaluation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reminder_date_ist: Mapped[date] = mapped_column(Date, nullable=False)
    baseline_policy_used: Mapped[str] = mapped_column(String(40), nullable=False)
    baseline_date: Mapped[date] = mapped_column(Date, nullable=False)
    days_pending_at_event: Mapped[int] = mapped_column(Integer, nullable=False)

    subject_id_snapshot: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_subjects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    cluster_id_snapshot: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_subject_clusters.id", ondelete="RESTRICT"),
        nullable=True,
    )
    event_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PhdReminderEventStatus.PENDING_DISPATCH.value,
        server_default=PhdReminderEventStatus.PENDING_DISPATCH.value,
    )
    resolved_recipient_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    resolved_recipient_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    final_notification_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="SET NULL"),
        nullable=True,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    last_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class PhdReminderAttempt(Base):
    """Append-only delivery or routing-block attempt attached to a daily reminder event."""

    __tablename__ = "sama_phd_reminder_attempts"
    __table_args__ = (
        CheckConstraint("attempt_number >= 1", name="ck_sama_phd_rem_att_num_pos"),
        CheckConstraint(
            "attempt_outcome IN ('DISPATCHED_IN_APP_AND_EMAIL','DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF',"
            "'BLOCKED_UNASSIGNED_CLUSTER','BLOCKED_INACTIVE_AUTHORITY','BLOCKED_INACTIVE_USER',"
            "'NOTIFICATION_ENGINE_ERROR','MANUAL_EMAIL_RETRY_QUEUED')",
            name="ck_sama_phd_rem_att_outcome",
        ),
        UniqueConstraint("reminder_event_id", "attempt_number", name="uq_sama_phd_rem_att_num"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    reminder_event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_reminder_events.id", ondelete="RESTRICT"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt_outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    resolved_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    resolved_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    recipient_name_snapshot: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    recipient_email_snapshot: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notification_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("notifications.id", ondelete="SET NULL"),
        nullable=True,
    )
    email_outbox_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("email_outbox.id", ondelete="SET NULL"),
        nullable=True,
    )
    error_detail: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PhdVivaSchedule(Base):
    """
    VIVA scheduling record selecting 1 of the candidate's 3 active verified experts.
    Policy-conditional PBD-08 override columns/FKs are intentionally deferred until PBD-08 sign-off.
    """

    __tablename__ = "sama_phd_viva_schedules"
    __table_args__ = (
        CheckConstraint("reschedule_sequence >= 1", name="ck_sama_phd_viva_seq_pos"),
        CheckConstraint("all_three_reports_verified = TRUE", name="ck_sama_phd_viva_3_reports"),
        CheckConstraint(
            "(reschedule_sequence = 1 AND previous_schedule_id IS NULL) "
            "OR (reschedule_sequence > 1 AND previous_schedule_id IS NOT NULL AND change_reason IS NOT NULL)",
            name="ck_sama_phd_viva_resched_chain",
        ),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_viva_cand_id"),
        UniqueConstraint("candidate_id", "reschedule_sequence", name="uq_sama_phd_viva_cand_seq"),
        ForeignKeyConstraint(
            ["candidate_id", "selected_expert_assignment_id"],
            ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
            name="fk_sama_phd_viva_selected_expert",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "supporting_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_viva_supp_doc",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "previous_schedule_id"],
            ["sama_phd_viva_schedules.candidate_id", "sama_phd_viva_schedules.id"],
            name="fk_sama_phd_viva_prev_schedule",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_sama_phd_viva_one_current",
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
    reschedule_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    previous_schedule_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    selected_expert_assignment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    selected_expert_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    selected_expert_institution_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)

    viva_date: Mapped[date] = mapped_column(Date, nullable=False)
    viva_venue_or_mode: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    change_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    supporting_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    all_three_reports_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)

    scheduled_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    scheduled_by_role_snapshot: Mapped[str] = mapped_column(String(60), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
