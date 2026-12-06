"""Add SAMIKSHA Ph.D. Process Management foundation tables (sama_phd_*)

Revision ID: 8b29c54e1040
Revises: 8b29c54e1039
Create Date: 2026-12-03 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1040"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1039"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_fk(inspector: sa.Inspector, table_name: str, fk_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return any(fk.get("name") == fk_name for fk in inspector.get_foreign_keys(table_name))


def _create_index_if_absent(
    inspector: sa.Inspector,
    table_name: str,
    index_name: str,
    columns,
    *,
    unique: bool = False,
    postgresql_where=None,
) -> None:
    existing = {ix.get("name") for ix in inspector.get_indexes(table_name)} if _has_table(inspector, table_name) else set()
    if index_name not in existing:
        op.create_index(
            index_name,
            table_name,
            columns,
            unique=unique,
            postgresql_where=postgresql_where,
        )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Research Centres master registry
    if not _has_table(inspector, "sama_phd_research_centres"):
        op.create_table(
            "sama_phd_research_centres",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("centre_code", sa.String(length=40), nullable=True),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("centre_type", sa.String(length=40), server_default="UNIVERSITY_DEPARTMENT", nullable=False),
            sa.Column("city_or_campus", sa.String(length=120), nullable=True),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.CheckConstraint("length(trim(name)) >= 2", name="ck_sama_phd_rc_name_len"),
            sa.CheckConstraint(
                "centre_type IN ('UNIVERSITY_DEPARTMENT', 'AFFILIATED_COLLEGE_CENTRE', 'OTHER')",
                name="ck_sama_phd_rc_type",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_research_centres",
        "uq_sama_phd_rc_name_norm",
        [sa.text("lower(trim(name))"), "centre_type"],
        unique=True,
    )
    _create_index_if_absent(
        inspector,
        "sama_phd_research_centres",
        "uq_sama_phd_rc_code_norm",
        [sa.text("lower(trim(centre_code))")],
        unique=True,
        postgresql_where=sa.text("centre_code IS NOT NULL"),
    )
    _create_index_if_absent(inspector, "sama_phd_research_centres", "ix_sama_phd_rc_active", ["is_active"])

    # 2. Supervisors master registry
    if not _has_table(inspector, "sama_phd_supervisors"):
        op.create_table(
            "sama_phd_supervisors",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("full_name", sa.String(length=200), nullable=False),
            sa.Column("designation", sa.String(length=120), nullable=True),
            sa.Column("employee_or_faculty_code", sa.String(length=64), nullable=True),
            sa.Column("email", sa.String(length=255), nullable=True),
            sa.Column("phone", sa.String(length=30), nullable=True),
            sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("research_centre_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("affiliation_name", sa.String(length=255), nullable=True),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(["subject_id"], ["nivaran_subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["research_centre_id"], ["sama_phd_research_centres.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.CheckConstraint("length(trim(full_name)) >= 2", name="ck_sama_phd_sup_name_len"),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_supervisors",
        "uq_sama_phd_sup_code_norm",
        [sa.text("lower(trim(employee_or_faculty_code))")],
        unique=True,
        postgresql_where=sa.text("employee_or_faculty_code IS NOT NULL"),
    )
    _create_index_if_absent(inspector, "sama_phd_supervisors", "ix_sama_phd_sup_name", ["full_name"])
    _create_index_if_absent(inspector, "sama_phd_supervisors", "ix_sama_phd_sup_centre", ["research_centre_id"])
    _create_index_if_absent(inspector, "sama_phd_supervisors", "ix_sama_phd_sup_subject", ["subject_id"])
    _create_index_if_absent(inspector, "sama_phd_supervisors", "ix_sama_phd_sup_active", ["is_active"])

    # 3. Candidates dossier root (without circular fk_sama_phd_cand_dispatch_doc yet)
    if not _has_table(inspector, "sama_phd_candidates"):
        op.create_table(
            "sama_phd_candidates",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("case_code", sa.String(length=40), nullable=False),
            sa.Column("registration_number", sa.String(length=80), nullable=False),
            sa.Column("enrollment_number", sa.String(length=80), nullable=True),
            sa.Column("candidate_name", sa.String(length=200), nullable=False),
            sa.Column("candidate_email", sa.String(length=255), nullable=False),
            sa.Column("candidate_phone", sa.String(length=30), nullable=True),
            sa.Column("subject_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("subject_name_snapshot", sa.String(length=200), nullable=False),
            sa.Column("subject_cluster_id_snapshot", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("research_centre_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("research_centre_name_snapshot", sa.String(length=255), nullable=False),
            sa.Column("supervisor_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("supervisor_name_snapshot", sa.String(length=200), nullable=False),
            sa.Column("supervisor_email_snapshot", sa.String(length=255), nullable=True),
            sa.Column("supervisor_designation_snapshot", sa.String(length=120), nullable=True),
            sa.Column("co_supervisor_name", sa.String(length=200), nullable=True),
            sa.Column("admission_batch", sa.String(length=60), nullable=False),
            sa.Column("admission_date", sa.Date(), nullable=True),
            sa.Column("research_mode", sa.String(length=30), server_default="FULL_TIME", nullable=False),
            sa.Column("thesis_title", sa.Text(), nullable=True),
            sa.Column("vyasa_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("applicant_profile_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("workflow_stage", sa.String(length=40), server_default="QC_DRAFT", nullable=False),
            sa.Column("step1_status", sa.String(length=40), server_default="NOT_SUBMITTED", nullable=False),
            sa.Column("step2_status", sa.String(length=40), server_default="NOT_STARTED", nullable=False),
            sa.Column("thesis_sent_date", sa.Date(), nullable=True),
            sa.Column("thesis_dispatch_reference", sa.String(length=150), nullable=True),
            sa.Column("thesis_dispatch_remarks", sa.Text(), nullable=True),
            sa.Column("thesis_dispatch_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("is_cancelled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("cancelled_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("cancellation_reason", sa.Text(), nullable=True),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("closed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("case_code"),
            sa.ForeignKeyConstraint(["subject_id"], ["nivaran_subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["research_centre_id"], ["sama_phd_research_centres.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["supervisor_id"], ["sama_phd_supervisors.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["vyasa_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["applicant_profile_id"], ["applicant_profiles.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["cancelled_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["closed_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.CheckConstraint("research_mode IN ('FULL_TIME', 'PART_TIME', 'OTHER')", name="ck_sama_phd_cand_research_mode"),
            sa.CheckConstraint(
                "workflow_stage IN ('QC_DRAFT','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN',"
                "'DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED',"
                "'REPORTS_PENDING','READY_FOR_VIVA','CLOSED','CANCELLED')",
                name="ck_sama_phd_cand_workflow_stage",
            ),
            sa.CheckConstraint(
                "step1_status IN ('NOT_SUBMITTED','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN',"
                "'DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED')",
                name="ck_sama_phd_cand_step1_status",
            ),
            sa.CheckConstraint(
                "step2_status IN ('NOT_STARTED','REPORTS_IN_PROGRESS','READY_FOR_VIVA','VIVA_SCHEDULED')",
                name="ck_sama_phd_cand_step2_status",
            ),
            sa.CheckConstraint(
                "(is_cancelled = FALSE) OR (cancelled_at IS NOT NULL AND cancellation_reason IS NOT NULL)",
                name="ck_sama_phd_cand_cancel_meta",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_candidates",
        "uq_sama_phd_cand_reg_no_norm",
        [sa.text("lower(trim(registration_number))")],
        unique=True,
    )
    _create_index_if_absent(
        inspector,
        "sama_phd_candidates",
        "ix_sama_phd_cand_subject_stage",
        ["subject_id", "workflow_stage"],
    )
    _create_index_if_absent(
        inspector,
        "sama_phd_candidates",
        "ix_sama_phd_cand_stage_created",
        ["workflow_stage", sa.text("created_at DESC")],
    )
    _create_index_if_absent(inspector, "sama_phd_candidates", "ix_sama_phd_cand_batch", ["admission_batch"])
    _create_index_if_absent(
        inspector,
        "sama_phd_candidates",
        "ix_sama_phd_cand_thesis_sent",
        ["thesis_sent_date"],
        postgresql_where=sa.text("thesis_sent_date IS NOT NULL"),
    )

    # 4. Append-only candidate stage history
    if not _has_table(inspector, "sama_phd_candidate_stage_history"):
        op.create_table(
            "sama_phd_candidate_stage_history",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("event_category", sa.String(length=30), nullable=False),
            sa.Column("step_domain", sa.String(length=30), nullable=False),
            sa.Column("from_stage", sa.String(length=40), nullable=True),
            sa.Column("to_stage", sa.String(length=40), nullable=False),
            sa.Column("action_name", sa.String(length=80), nullable=False),
            sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("actor_authority_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("actor_role_snapshot", sa.String(length=60), nullable=False),
            sa.Column("actor_name_snapshot", sa.String(length=180), nullable=False),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["actor_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.CheckConstraint(
                "event_category IN ('STAGE_TRANSITION', 'SAME_STAGE_ACTION', 'ADMINISTRATIVE_LOG')",
                name="ck_sama_phd_hist_event_cat",
            ),
            sa.CheckConstraint(
                "step_domain IN ('ONBOARDING','SUBJECT_CORRECTION','STEP1_DEAN','STEP1_VC_EOFFICE',"
                "'STEP2_DISPATCH','STEP2_EXPERT','STEP2_REPORT','VIVA_CLOSURE','CANCELLATION')",
                name="ck_sama_phd_hist_step_domain",
            ),
            sa.CheckConstraint(
                "(event_category = 'STAGE_TRANSITION' AND (from_stage IS DISTINCT FROM to_stage)) "
                "OR (event_category IN ('SAME_STAGE_ACTION', 'ADMINISTRATIVE_LOG'))",
                name="ck_sama_phd_hist_stage_diff",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_candidate_stage_history",
        "ix_sama_phd_hist_cand_time",
        ["candidate_id", "created_at"],
    )
    _create_index_if_absent(
        inspector,
        "sama_phd_candidate_stage_history",
        "ix_sama_phd_hist_cat",
        ["candidate_id", "event_category"],
    )

    # 5. Versioned Private Vault Documents + close circular dispatch document FK on candidates
    if not _has_table(inspector, "sama_phd_documents"):
        op.create_table(
            "sama_phd_documents",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("category", sa.String(length=50), nullable=False),
            sa.Column("document_group_key", sa.String(length=120), nullable=False),
            sa.Column("version_number", sa.Integer(), nullable=False),
            sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("replaces_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("original_filename", sa.String(length=255), nullable=False),
            sa.Column("stored_filename", sa.String(length=255), nullable=False),
            sa.Column("storage_key", sa.String(length=512), nullable=False),
            sa.Column("mime_type", sa.String(length=120), nullable=False),
            sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
            sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
            sa.Column("uploaded_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("uploaded_by_role_snapshot", sa.String(length=60), nullable=False),
            sa.Column("is_archived", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("archived_reason", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("storage_key"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_doc_cand_id"),
            sa.UniqueConstraint("candidate_id", "document_group_key", "version_number", name="uq_sama_phd_doc_group_ver"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "replaces_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_doc_replaces",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint(
                "category IN ('QUALITY_CHECK_DOSSIER','COMMITTEE_REVIEW_MINUTES','PLAGIARISM_REPORT',"
                "'DEAN_SUPPORTING','VC_EOFFICE_PROOF','THESIS_DISPATCH_PROOF','EXPERT_DISPATCH_PROOF',"
                "'EXPERT_REPORT','REPLACED_EXPERT_LATE_REPORT','DIRECTIVE_ATTACHMENT','VIVA_SUPPORTING','OTHER')",
                name="ck_sama_phd_doc_category",
            ),
            sa.CheckConstraint("version_number >= 1", name="ck_sama_phd_doc_ver_pos"),
            sa.CheckConstraint("file_size_bytes > 0", name="ck_sama_phd_doc_size_pos"),
            sa.CheckConstraint(
                "(version_number = 1 AND replaces_document_id IS NULL) "
                "OR (version_number > 1 AND replaces_document_id IS NOT NULL)",
                name="ck_sama_phd_doc_ver_chain",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_documents",
        "uq_sama_phd_doc_one_current_per_group",
        ["candidate_id", "document_group_key"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
    )
    _create_index_if_absent(
        inspector,
        "sama_phd_documents",
        "ix_sama_phd_doc_cat_curr",
        ["candidate_id", "category", "is_current"],
    )
    if not _has_fk(inspector, "sama_phd_candidates", "fk_sama_phd_cand_dispatch_doc"):
        op.create_foreign_key(
            "fk_sama_phd_cand_dispatch_doc",
            "sama_phd_candidates",
            "sama_phd_documents",
            ["id", "thesis_dispatch_document_id"],
            ["candidate_id", "id"],
            ondelete="RESTRICT",
        )

    # 6. Step 1 Committee Reviews, Step 1 Dean Approvals, and VC e-Office Records
    if not _has_table(inspector, "sama_phd_committee_reviews"):
        op.create_table(
            "sama_phd_committee_reviews",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("review_cycle_number", sa.Integer(), nullable=False),
            sa.Column("committee_name", sa.String(length=200), nullable=False),
            sa.Column("meeting_date", sa.Date(), nullable=False),
            sa.Column(
                "committee_members_json",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                comment="Structured committee roster for this review meeting",
            ),
            sa.Column("review_outcome", sa.String(length=50), nullable=False),
            sa.Column("remarks", sa.Text(), nullable=False),
            sa.Column("supporting_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("recorded_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_comm_cand_id"),
            sa.UniqueConstraint("candidate_id", "review_cycle_number", name="uq_sama_phd_comm_cycle"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "supporting_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_comm_supp_doc",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("review_cycle_number >= 1", name="ck_sama_phd_comm_cycle_pos"),
            sa.CheckConstraint(
                "review_outcome IN ('RECOMMENDED','RECOMMENDED_WITH_MODIFICATIONS','DEFERRED','NOT_RECOMMENDED')",
                name="ck_sama_phd_comm_outcome",
            ),
        )

    if not _has_table(inspector, "sama_phd_step1_approvals"):
        op.create_table(
            "sama_phd_step1_approvals",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("round_number", sa.Integer(), nullable=False),
            sa.Column("committee_review_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("submitted_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("submitted_by_authority_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("submission_remarks", sa.Text(), nullable=True),
            sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("decision", sa.String(length=30), server_default="PENDING", nullable=False),
            sa.Column("decided_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("decided_by_authority_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("decided_by_name_snapshot", sa.String(length=180), nullable=True),
            sa.Column("decision_remarks", sa.Text(), nullable=True),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_step1_cand_id"),
            sa.UniqueConstraint("candidate_id", "round_number", name="uq_sama_phd_step1_round"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["submitted_by_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["decided_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["decided_by_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "committee_review_id"],
                ["sama_phd_committee_reviews.candidate_id", "sama_phd_committee_reviews.id"],
                name="fk_sama_phd_step1_comm_review",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("round_number >= 1", name="ck_sama_phd_step1_round_pos"),
            sa.CheckConstraint(
                "decision IN ('PENDING', 'APPROVED', 'RETURNED', 'REJECTED')",
                name="ck_sama_phd_step1_decision",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_step1_approvals",
        "uq_sama_phd_step1_one_pending",
        ["candidate_id"],
        unique=True,
        postgresql_where=sa.text("decision = 'PENDING'"),
    )

    if not _has_table(inspector, "sama_phd_vc_eoffice_records"):
        op.create_table(
            "sama_phd_vc_eoffice_records",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("eoffice_round_number", sa.Integer(), nullable=False),
            sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("step1_approval_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("eoffice_file_number", sa.String(length=120), nullable=False),
            sa.Column("sent_to_vc_date", sa.Date(), nullable=False),
            sa.Column("initiation_remarks", sa.Text(), nullable=True),
            sa.Column("initiated_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("initiated_by_role_snapshot", sa.String(length=60), nullable=False),
            sa.Column("initiated_by_name_snapshot", sa.String(length=180), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("vc_status", sa.String(length=30), server_default="VC_EOFFICE_PENDING", nullable=False),
            sa.Column("vc_decision_date", sa.Date(), nullable=True),
            sa.Column("decision_remarks", sa.Text(), nullable=True),
            sa.Column("proof_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("decided_recorded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("decided_recorded_by_role_snapshot", sa.String(length=60), nullable=True),
            sa.Column("decided_recorded_by_name_snapshot", sa.String(length=180), nullable=True),
            sa.Column("decided_recorded_at", sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "eoffice_round_number", name="uq_sama_phd_vce_round"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["initiated_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["decided_recorded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "step1_approval_id"],
                ["sama_phd_step1_approvals.candidate_id", "sama_phd_step1_approvals.id"],
                name="fk_sama_phd_vce_step1_approval",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "proof_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_vce_proof_doc",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("eoffice_round_number >= 1", name="ck_sama_phd_vce_round_pos"),
            sa.CheckConstraint(
                "vc_status IN ('VC_EOFFICE_PENDING', 'VC_APPROVED', 'VC_RETURNED', 'VC_REJECTED')",
                name="ck_sama_phd_vce_status",
            ),
            sa.CheckConstraint(
                "(vc_status = 'VC_EOFFICE_PENDING' AND vc_decision_date IS NULL AND decided_recorded_at IS NULL) "
                "OR (vc_status IN ('VC_APPROVED','VC_RETURNED','VC_REJECTED') "
                "AND vc_decision_date IS NOT NULL AND decided_recorded_at IS NOT NULL)",
                name="ck_sama_phd_vce_outcome_consistency",
            ),
            sa.CheckConstraint(
                "(vc_status != 'VC_APPROVED') OR (proof_document_id IS NOT NULL)",
                name="ck_sama_phd_vce_approved_proof",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_vc_eoffice_records",
        "uq_sama_phd_vce_one_current",
        ["candidate_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
    )

    # 7. Step 2 Expert Assignments, Evaluations, Reminder Events/Attempts, VIVA Schedules, and Directives
    if not _has_table(inspector, "sama_phd_expert_assignments"):
        op.create_table(
            "sama_phd_expert_assignments",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("slot_number", sa.SmallInteger(), nullable=False),
            sa.Column("assignment_sequence", sa.Integer(), nullable=False),
            sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("expert_name", sa.String(length=200), nullable=False),
            sa.Column("expert_designation", sa.String(length=150), nullable=True),
            sa.Column("expert_institution", sa.String(length=255), nullable=False),
            sa.Column("expert_email", sa.String(length=255), nullable=False),
            sa.Column("expert_phone", sa.String(length=30), nullable=True),
            sa.Column("expert_specialization", sa.String(length=200), nullable=True),
            sa.Column("expert_category", sa.String(length=30), nullable=True),
            sa.Column("dispatch_date", sa.Date(), nullable=False),
            sa.Column("dispatch_reference", sa.String(length=150), nullable=True),
            sa.Column("dispatch_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("assigned_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("replaced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("replaced_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("replacement_reason", sa.Text(), nullable=True),
            sa.Column("replaced_by_assignment_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_exp_cand_id"),
            sa.UniqueConstraint("candidate_id", "slot_number", "assignment_sequence", name="uq_sama_phd_exp_slot_seq"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["assigned_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["replaced_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "dispatch_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_exp_dispatch_doc",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "replaced_by_assignment_id"],
                ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
                name="fk_sama_phd_exp_replaced_by",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("slot_number IN (1, 2, 3)", name="ck_sama_phd_exp_slot"),
            sa.CheckConstraint("assignment_sequence >= 1", name="ck_sama_phd_exp_seq_pos"),
            sa.CheckConstraint(
                "(is_current = TRUE AND replaced_at IS NULL) OR (is_current = FALSE AND replaced_at IS NOT NULL)",
                name="ck_sama_phd_exp_current_replaced_sync",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_expert_assignments",
        "uq_sama_phd_exp_one_current_per_slot",
        ["candidate_id", "slot_number"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
    )

    if not _has_table(inspector, "sama_phd_expert_evaluations"):
        op.create_table(
            "sama_phd_expert_evaluations",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("expert_assignment_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("report_status", sa.String(length=40), server_default="PENDING", nullable=False),
            sa.Column("report_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("first_report_received_date", sa.Date(), nullable=True),
            sa.Column("report_received_date", sa.Date(), nullable=True),
            sa.Column("recommendation", sa.String(length=50), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.Column("last_correction_reason", sa.Text(), nullable=True),
            sa.Column("report_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("recorded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("late_report_received_date", sa.Date(), nullable=True),
            sa.Column("late_report_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("late_report_remarks", sa.Text(), nullable=True),
            sa.Column("late_report_recorded_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("late_report_recorded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_eval_cand_id"),
            sa.UniqueConstraint("expert_assignment_id", name="uq_sama_phd_eval_assignment"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["late_report_recorded_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "expert_assignment_id"],
                ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
                name="fk_sama_phd_eval_assignment",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "report_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_eval_report_doc",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "late_report_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_eval_late_doc",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint(
                "report_status IN ('PENDING', 'RECEIVED', 'SUPERSEDED_BY_REPLACEMENT')",
                name="ck_sama_phd_eval_status",
            ),
            sa.CheckConstraint("report_version >= 0", name="ck_sama_phd_eval_ver_nonneg"),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_expert_evaluations",
        "ix_sama_phd_eval_pending",
        ["report_status", "candidate_id"],
        postgresql_where=sa.text("report_status = 'PENDING'"),
    )

    if not _has_table(inspector, "sama_phd_reminder_events"):
        op.create_table(
            "sama_phd_reminder_events",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("expert_assignment_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("reminder_date_ist", sa.Date(), nullable=False),
            sa.Column("baseline_policy_used", sa.String(length=40), nullable=False),
            sa.Column("baseline_date", sa.Date(), nullable=False),
            sa.Column("days_pending_at_event", sa.Integer(), nullable=False),
            sa.Column("subject_id_snapshot", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("cluster_id_snapshot", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("event_status", sa.String(length=30), server_default="PENDING_DISPATCH", nullable=False),
            sa.Column("resolved_recipient_authority_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("resolved_recipient_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("final_notification_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("attempt_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("evaluation_id", "reminder_date_ist", name="uq_sama_phd_rem_evt_eval_date"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["subject_id_snapshot"], ["nivaran_subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["cluster_id_snapshot"], ["nivaran_subject_clusters.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["resolved_recipient_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["resolved_recipient_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["final_notification_id"], ["notifications.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "expert_assignment_id"],
                ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
                name="fk_sama_phd_rem_evt_assignment",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "evaluation_id"],
                ["sama_phd_expert_evaluations.candidate_id", "sama_phd_expert_evaluations.id"],
                name="fk_sama_phd_rem_evt_evaluation",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint(
                "baseline_policy_used IN ('INITIAL_THESIS_SENT_DATE','REPLACEMENT_THESIS_SENT_DATE','REPLACEMENT_EXPERT_DISPATCH_DATE')",
                name="ck_sama_phd_rem_evt_policy",
            ),
            sa.CheckConstraint("days_pending_at_event > 15", name="ck_sama_phd_rem_evt_gt15"),
            sa.CheckConstraint(
                "event_status IN ('PENDING_DISPATCH','DISPATCHED','FAILED_NEEDS_RETRY','BLOCKED_UNROUTABLE')",
                name="ck_sama_phd_rem_evt_status",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_reminder_events",
        "ix_sama_phd_rem_evt_retryable",
        ["reminder_date_ist", "event_status"],
        postgresql_where=sa.text(
            "event_status IN ('PENDING_DISPATCH', 'FAILED_NEEDS_RETRY', 'BLOCKED_UNROUTABLE')"
        ),
    )

    if not _has_table(inspector, "sama_phd_reminder_attempts"):
        op.create_table(
            "sama_phd_reminder_attempts",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("reminder_event_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("attempt_number", sa.Integer(), nullable=False),
            sa.Column("attempt_outcome", sa.String(length=40), nullable=False),
            sa.Column("resolved_authority_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("resolved_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("recipient_name_snapshot", sa.String(length=180), nullable=True),
            sa.Column("recipient_email_snapshot", sa.String(length=255), nullable=True),
            sa.Column("notification_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("email_outbox_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("error_detail", sa.String(length=500), nullable=True),
            sa.Column("attempted_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("reminder_event_id", "attempt_number", name="uq_sama_phd_rem_att_num"),
            sa.ForeignKeyConstraint(["reminder_event_id"], ["sama_phd_reminder_events.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["resolved_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["resolved_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["notification_id"], ["notifications.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["email_outbox_id"], ["email_outbox.id"], ondelete="SET NULL"),
            sa.CheckConstraint("attempt_number >= 1", name="ck_sama_phd_rem_att_num_pos"),
            sa.CheckConstraint(
                "attempt_outcome IN ('DISPATCHED_IN_APP_AND_EMAIL','DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF',"
                "'BLOCKED_UNASSIGNED_CLUSTER','BLOCKED_INACTIVE_AUTHORITY','BLOCKED_INACTIVE_USER',"
                "'NOTIFICATION_ENGINE_ERROR','MANUAL_EMAIL_RETRY_QUEUED')",
                name="ck_sama_phd_rem_att_outcome",
            ),
        )

    if not _has_table(inspector, "sama_phd_viva_schedules"):
        op.create_table(
            "sama_phd_viva_schedules",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("reschedule_sequence", sa.Integer(), nullable=False),
            sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("previous_schedule_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("selected_expert_assignment_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("selected_expert_name_snapshot", sa.String(length=200), nullable=False),
            sa.Column("selected_expert_institution_snapshot", sa.String(length=255), nullable=False),
            sa.Column("viva_date", sa.Date(), nullable=False),
            sa.Column("viva_venue_or_mode", sa.String(length=200), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.Column("change_reason", sa.Text(), nullable=True),
            sa.Column("supporting_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("all_three_reports_verified", sa.Boolean(), nullable=False),
            sa.Column("scheduled_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("scheduled_by_role_snapshot", sa.String(length=60), nullable=False),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_viva_cand_id"),
            sa.UniqueConstraint("candidate_id", "reschedule_sequence", name="uq_sama_phd_viva_cand_seq"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["scheduled_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "selected_expert_assignment_id"],
                ["sama_phd_expert_assignments.candidate_id", "sama_phd_expert_assignments.id"],
                name="fk_sama_phd_viva_selected_expert",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "supporting_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_viva_supp_doc",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "previous_schedule_id"],
                ["sama_phd_viva_schedules.candidate_id", "sama_phd_viva_schedules.id"],
                name="fk_sama_phd_viva_prev_schedule",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("reschedule_sequence >= 1", name="ck_sama_phd_viva_seq_pos"),
            sa.CheckConstraint("all_three_reports_verified = TRUE", name="ck_sama_phd_viva_3_reports"),
            sa.CheckConstraint(
                "(reschedule_sequence = 1 AND previous_schedule_id IS NULL) "
                "OR (reschedule_sequence > 1 AND previous_schedule_id IS NOT NULL AND change_reason IS NOT NULL)",
                name="ck_sama_phd_viva_resched_chain",
            ),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_viva_schedules",
        "uq_sama_phd_viva_one_current",
        ["candidate_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
    )

    if not _has_table(inspector, "sama_phd_directives"):
        op.create_table(
            "sama_phd_directives",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("directive_code", sa.String(length=40), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("subject_title", sa.String(length=255), nullable=False),
            sa.Column("priority", sa.String(length=20), server_default="NORMAL", nullable=False),
            sa.Column("status", sa.String(length=30), server_default="OPEN", nullable=False),
            sa.Column("initiated_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("initiated_by_authority_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("initiated_by_name_snapshot", sa.String(length=180), nullable=False),
            sa.Column("target_authority_id_snapshot", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("target_name_snapshot", sa.String(length=180), nullable=True),
            sa.Column("last_activity_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("closed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("closure_remarks", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("directive_code"),
            sa.UniqueConstraint("candidate_id", "id", name="uq_sama_phd_dir_cand_id"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["initiated_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["initiated_by_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["target_authority_id_snapshot"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["closed_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.CheckConstraint("priority IN ('NORMAL', 'HIGH', 'URGENT')", name="ck_sama_phd_dir_priority"),
            sa.CheckConstraint("status IN ('OPEN', 'RESPONDED', 'UNDER_REVIEW', 'CLOSED')", name="ck_sama_phd_dir_status"),
        )
    inspector = sa.inspect(bind)
    _create_index_if_absent(
        inspector,
        "sama_phd_directives",
        "ix_sama_phd_dir_cand_status",
        ["candidate_id", "status"],
    )

    if not _has_table(inspector, "sama_phd_directive_messages"):
        op.create_table(
            "sama_phd_directive_messages",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("candidate_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("directive_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("sequence_no", sa.Integer(), nullable=False),
            sa.Column("message_type", sa.String(length=40), nullable=False),
            sa.Column("sender_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("sender_authority_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("sender_role_snapshot", sa.String(length=40), nullable=False),
            sa.Column("sender_name_snapshot", sa.String(length=180), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("attachment_document_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("directive_id", "sequence_no", name="uq_sama_phd_dir_msg_seq"),
            sa.ForeignKeyConstraint(["candidate_id"], ["sama_phd_candidates.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["sender_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["sender_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["candidate_id", "directive_id"],
                ["sama_phd_directives.candidate_id", "sama_phd_directives.id"],
                name="fk_sama_phd_dir_msg_directive",
                ondelete="RESTRICT",
            ),
            sa.ForeignKeyConstraint(
                ["candidate_id", "attachment_document_id"],
                ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
                name="fk_sama_phd_dir_msg_attachment",
                ondelete="RESTRICT",
            ),
            sa.CheckConstraint("sequence_no >= 1", name="ck_sama_phd_dir_msg_seq_pos"),
            sa.CheckConstraint(
                "message_type IN ('DIRECTIVE_ISSUED','ASSISTANT_DEAN_RESPONSE','DEAN_FOLLOWUP','DIRECTIVE_CLOSED')",
                name="ck_sama_phd_dir_msg_type",
            ),
            sa.CheckConstraint("sender_role_snapshot IN ('DEAN', 'ASSISTANT_DEAN')", name="ck_sama_phd_dir_msg_role"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Break circular FK on candidates -> documents before dropping child tables
    if _has_fk(inspector, "sama_phd_candidates", "fk_sama_phd_cand_dispatch_doc"):
        op.drop_constraint("fk_sama_phd_cand_dispatch_doc", "sama_phd_candidates", type_="foreignkey")

    for table_name in (
        "sama_phd_directive_messages",
        "sama_phd_directives",
        "sama_phd_viva_schedules",
        "sama_phd_reminder_attempts",
        "sama_phd_reminder_events",
        "sama_phd_expert_evaluations",
        "sama_phd_expert_assignments",
        "sama_phd_vc_eoffice_records",
        "sama_phd_step1_approvals",
        "sama_phd_committee_reviews",
        "sama_phd_documents",
        "sama_phd_candidate_stage_history",
        "sama_phd_candidates",
        "sama_phd_supervisors",
        "sama_phd_research_centres",
    ):
        inspector = sa.inspect(bind)
        if _has_table(inspector, table_name):
            op.drop_table(table_name)
