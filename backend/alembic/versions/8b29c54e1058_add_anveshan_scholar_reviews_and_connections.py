"""SHODHSETU: Add scholar reviews, consent audits, and supervisor connection requests.

Revision ID: 8b29c54e1058
Revises: 8b29c54e1057
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1058"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1057"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("anveshan_supervisor_scholar_reviews"):
        op.create_table(
            "anveshan_supervisor_scholar_reviews",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "scholar_applicant_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "scholar_phd_candidate_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_candidates.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("review_type", sa.String(length=16), nullable=False),
            sa.Column("title", sa.String(length=300), nullable=False),
            sa.Column("content", sa.Text(), nullable=True),
            sa.Column("youtube_url", sa.String(length=500), nullable=True),
            sa.Column(
                "consent_status",
                sa.String(length=24),
                nullable=False,
                server_default=sa.text("'NOT_REQUESTED'"),
            ),
            sa.Column(
                "visibility_status",
                sa.String(length=24),
                nullable=False,
                server_default=sa.text("'DRAFT'"),
            ),
            sa.Column("consent_requested_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("consent_responded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "review_type IN ('WRITTEN', 'VIDEO')",
                name="ck_anv_sup_rev_type",
            ),
            sa.CheckConstraint(
                "consent_status IN ('NOT_REQUESTED', 'PENDING', 'APPROVED', 'DECLINED', 'WITHDRAWN')",
                name="ck_anv_sup_rev_consent_status",
            ),
            sa.CheckConstraint(
                "visibility_status IN ('DRAFT', 'PUBLISHED', 'UNPUBLISHED')",
                name="ck_anv_sup_rev_visibility_status",
            ),
            sa.CheckConstraint(
                "(visibility_status != 'PUBLISHED') OR (consent_status = 'APPROVED')",
                name="ck_anv_sup_rev_published_requires_consent",
            ),
        )
        op.create_index(
            "ix_anv_sup_rev_supervisor",
            "anveshan_supervisor_scholar_reviews",
            ["supervisor_id"],
        )
        op.create_index(
            "ix_anv_sup_rev_sup_vis_consent",
            "anveshan_supervisor_scholar_reviews",
            ["supervisor_id", "visibility_status", "consent_status"],
        )
        op.create_index(
            "ix_anv_sup_rev_applicant_profile",
            "anveshan_supervisor_scholar_reviews",
            ["scholar_applicant_profile_id"],
        )
        op.create_index(
            "ix_anv_sup_rev_phd_candidate",
            "anveshan_supervisor_scholar_reviews",
            ["scholar_phd_candidate_id"],
        )

    if not inspector.has_table("anveshan_scholar_review_consent_audits"):
        op.create_table(
            "anveshan_scholar_review_consent_audits",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "review_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_supervisor_scholar_reviews.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "scholar_applicant_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "scholar_phd_candidate_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_candidates.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("previous_consent_status", sa.String(length=24), nullable=True),
            sa.Column("new_consent_status", sa.String(length=24), nullable=False),
            sa.Column(
                "actor_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("actor_role", sa.String(length=32), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "action IN ('CONSENT_REQUESTED', 'CONSENT_APPROVED', 'CONSENT_DECLINED', 'CONSENT_WITHDRAWN')",
                name="ck_anv_rev_consent_audit_action",
            ),
            sa.CheckConstraint(
                "actor_role IN ('SUPERVISOR', 'SCHOLAR')",
                name="ck_anv_rev_consent_audit_actor_role",
            ),
        )
        op.create_index(
            "ix_anv_rev_consent_audit_review",
            "anveshan_scholar_review_consent_audits",
            ["review_id", "created_at"],
        )
        op.create_index(
            "ix_anv_rev_consent_audit_app",
            "anveshan_scholar_review_consent_audits",
            ["scholar_applicant_profile_id"],
        )

    if not inspector.has_table("anveshan_supervisor_connection_requests"):
        op.create_table(
            "anveshan_supervisor_connection_requests",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "applicant_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "applicant_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("applicant_profiles.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("message", sa.Text(), nullable=True),
            sa.Column(
                "status",
                sa.String(length=24),
                nullable=False,
                server_default=sa.text("'PENDING'"),
            ),
            sa.Column("supervisor_response_note", sa.Text(), nullable=True),
            sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "responded_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "status IN ('PENDING', 'ACCEPTED', 'DECLINED')",
                name="ck_anv_sup_conn_status",
            ),
        )
        op.create_index(
            "uq_anv_sup_conn_pending",
            "anveshan_supervisor_connection_requests",
            ["supervisor_id", "applicant_user_id"],
            unique=True,
            postgresql_where=sa.text("status = 'PENDING'"),
        )
        op.create_index(
            "ix_anv_sup_conn_supervisor",
            "anveshan_supervisor_connection_requests",
            ["supervisor_id", "status"],
        )
        op.create_index(
            "ix_anv_sup_conn_applicant",
            "anveshan_supervisor_connection_requests",
            ["applicant_user_id", "status"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("anveshan_supervisor_connection_requests"):
        op.drop_index("ix_anv_sup_conn_applicant", table_name="anveshan_supervisor_connection_requests")
        op.drop_index("ix_anv_sup_conn_supervisor", table_name="anveshan_supervisor_connection_requests")
        op.drop_index("uq_anv_sup_conn_pending", table_name="anveshan_supervisor_connection_requests")
        op.drop_table("anveshan_supervisor_connection_requests")

    if inspector.has_table("anveshan_scholar_review_consent_audits"):
        op.drop_index("ix_anv_rev_consent_audit_app", table_name="anveshan_scholar_review_consent_audits")
        op.drop_index("ix_anv_rev_consent_audit_review", table_name="anveshan_scholar_review_consent_audits")
        op.drop_table("anveshan_scholar_review_consent_audits")

    if inspector.has_table("anveshan_supervisor_scholar_reviews"):
        op.drop_index("ix_anv_sup_rev_phd_candidate", table_name="anveshan_supervisor_scholar_reviews")
        op.drop_index("ix_anv_sup_rev_applicant_profile", table_name="anveshan_supervisor_scholar_reviews")
        op.drop_index("ix_anv_sup_rev_sup_vis_consent", table_name="anveshan_supervisor_scholar_reviews")
        op.drop_index("ix_anv_sup_rev_supervisor", table_name="anveshan_supervisor_scholar_reviews")
        op.drop_table("anveshan_supervisor_scholar_reviews")
