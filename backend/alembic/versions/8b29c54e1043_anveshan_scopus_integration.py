"""ANVESHAN Scopus integration tables and audit/metric storage

Revision ID: 8b29c54e1043
Revises: 8b29c54e1042
Create Date: 2026-12-04 21:30:00.000000

Non-destructive, additive migration:
- Creates `anveshan_scopus_profiles`
- Creates `anveshan_scopus_link_history`
- Creates `anveshan_scopus_publications`
- Creates `anveshan_scopus_publication_links`
- Creates `anveshan_scopus_metric_snapshots`
- Creates `anveshan_scopus_sync_logs`
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1043"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1042"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCOPUS_TABLES = (
    "anveshan_scopus_sync_logs",
    "anveshan_scopus_metric_snapshots",
    "anveshan_scopus_publication_links",
    "anveshan_scopus_publications",
    "anveshan_scopus_link_history",
    "anveshan_scopus_profiles",
)


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in set(inspector.get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not _has_table(inspector, "anveshan_scopus_profiles"):
        op.create_table(
            "anveshan_scopus_profiles",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column(
                "applicant_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
                nullable=True,
                unique=True,
            ),
            sa.Column(
                "phd_candidate_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_candidates.id", ondelete="CASCADE"),
                nullable=True,
                unique=True,
            ),
            sa.Column("candidate_submitted_scopus_id", sa.String(length=50), nullable=True),
            sa.Column("candidate_submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("pending_review_scopus_id", sa.String(length=50), nullable=True),
            sa.Column("verified_scopus_id", sa.String(length=50), nullable=True),
            sa.Column(
                "verification_status",
                sa.String(length=32),
                server_default="UNLINKED",
                nullable=False,
            ),
            sa.Column(
                "verified_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("verification_notes", sa.Text(), nullable=True),
            sa.Column("possible_mismatch_warning", sa.Text(), nullable=True),
            sa.Column("scopus_author_eid", sa.String(length=64), nullable=True),
            sa.Column("scopus_author_name", sa.String(length=255), nullable=True),
            sa.Column("scopus_affiliation_name", sa.String(length=255), nullable=True),
            sa.Column("scopus_affiliation_id", sa.String(length=64), nullable=True),
            sa.Column("scopus_subject_areas", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("scopus_profile_url", sa.String(length=500), nullable=True),
            sa.Column("orcid", sa.String(length=64), nullable=True),
            sa.Column("total_publications", sa.Integer(), nullable=True),
            sa.Column("total_citations", sa.Integer(), nullable=True),
            sa.Column("h_index", sa.Integer(), nullable=True),
            sa.Column("citation_count_by_year", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column(
                "metrics_entitlement_status",
                sa.String(length=32),
                server_default="UNKNOWN",
                nullable=False,
            ),
            sa.Column(
                "citations_entitlement_status",
                sa.String(length=32),
                server_default="UNKNOWN",
                nullable=False,
            ),
            sa.Column("last_entitlement_note", sa.Text(), nullable=True),
            sa.Column("sync_status", sa.String(length=32), server_default="NEVER_SYNCED", nullable=False),
            sa.Column("last_sync_attempt_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_successful_sync_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("next_scheduled_sync_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_sync_error", sa.Text(), nullable=True),
            sa.Column("consecutive_failures", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("is_public_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.CheckConstraint(
                "applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL",
                name="ck_anv_scopus_target_present",
            ),
        )
        op.create_index("ix_anveshan_scopus_profiles_user_id", "anveshan_scopus_profiles", ["user_id"])
        op.create_index("ix_anveshan_scopus_profiles_verified_scopus_id", "anveshan_scopus_profiles", ["verified_scopus_id"])
        op.create_index("ix_anveshan_scopus_profiles_verification_status", "anveshan_scopus_profiles", ["verification_status"])
        op.create_index("ix_anveshan_scopus_profiles_sync_status", "anveshan_scopus_profiles", ["sync_status"])
        op.create_index("ix_anveshan_scopus_profiles_next_scheduled_sync_at", "anveshan_scopus_profiles", ["next_scheduled_sync_at"])
        op.create_index(
            "uq_anv_scopus_verified_id",
            "anveshan_scopus_profiles",
            ["verified_scopus_id"],
            unique=True,
            postgresql_where=sa.text(
                "verification_status = 'VERIFIED' AND verified_scopus_id IS NOT NULL AND trim(verified_scopus_id) != ''"
            ),
        )

    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_scopus_link_history"):
        op.create_table(
            "anveshan_scopus_link_history",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "scopus_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_scopus_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action_type", sa.String(length=48), nullable=False),
            sa.Column("previous_scopus_id", sa.String(length=50), nullable=True),
            sa.Column("new_scopus_id", sa.String(length=50), nullable=True),
            sa.Column("previous_status", sa.String(length=32), nullable=True),
            sa.Column("new_status", sa.String(length=32), nullable=True),
            sa.Column(
                "actor_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("actor_role", sa.String(length=64), nullable=True),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("matched_author_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        )
        op.create_index(
            "ix_anveshan_scopus_link_history_scopus_profile_id",
            "anveshan_scopus_link_history",
            ["scopus_profile_id"],
        )
        op.create_index(
            "ix_anveshan_scopus_link_history_created_at",
            "anveshan_scopus_link_history",
            ["created_at"],
        )

    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_scopus_publications"):
        op.create_table(
            "anveshan_scopus_publications",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("scopus_eid", sa.String(length=100), nullable=True),
            sa.Column("scopus_pub_id", sa.String(length=64), nullable=True),
            sa.Column("doi", sa.String(length=255), nullable=True),
            sa.Column("title", sa.Text(), nullable=False),
            sa.Column("source_title", sa.String(length=500), nullable=True),
            sa.Column("issn", sa.String(length=32), nullable=True),
            sa.Column("publication_date", sa.Date(), nullable=True),
            sa.Column("publication_year", sa.Integer(), nullable=True),
            sa.Column("document_type", sa.String(length=100), nullable=True),
            sa.Column("cited_by_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("co_authors_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("scopus_link_url", sa.String(length=500), nullable=True),
            sa.Column("open_access_flag", sa.Boolean(), nullable=True),
            sa.Column("data_source", sa.String(length=32), server_default="SCOPUS", nullable=False),
            sa.Column("last_synced_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        )
        op.create_index("ix_anveshan_scopus_publications_scopus_pub_id", "anveshan_scopus_publications", ["scopus_pub_id"])
        op.create_index("ix_anveshan_scopus_publications_publication_year", "anveshan_scopus_publications", ["publication_year"])
        op.create_index(
            "uq_anv_scopus_pub_eid",
            "anveshan_scopus_publications",
            ["scopus_eid"],
            unique=True,
            postgresql_where=sa.text("scopus_eid IS NOT NULL AND trim(scopus_eid) != ''"),
        )
        op.create_index(
            "uq_anv_scopus_pub_doi_norm",
            "anveshan_scopus_publications",
            [sa.text("lower(trim(doi))")],
            unique=True,
            postgresql_where=sa.text("doi IS NOT NULL AND trim(doi) != ''"),
        )

    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_scopus_publication_links"):
        op.create_table(
            "anveshan_scopus_publication_links",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "scopus_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_scopus_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "publication_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_scopus_publications.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("author_position", sa.Integer(), nullable=True),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.UniqueConstraint("scopus_profile_id", "publication_id", name="uq_anv_scopus_pub_link"),
        )
        op.create_index("ix_anveshan_scopus_publication_links_scopus_profile_id", "anveshan_scopus_publication_links", ["scopus_profile_id"])
        op.create_index("ix_anveshan_scopus_publication_links_publication_id", "anveshan_scopus_publication_links", ["publication_id"])

    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_scopus_metric_snapshots"):
        op.create_table(
            "anveshan_scopus_metric_snapshots",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "scopus_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_scopus_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("scopus_author_id", sa.String(length=50), nullable=False),
            sa.Column("snapshot_date", sa.Date(), nullable=False),
            sa.Column("total_publications", sa.Integer(), nullable=True),
            sa.Column("total_citations", sa.Integer(), nullable=True),
            sa.Column("h_index", sa.Integer(), nullable=True),
            sa.Column("yearly_publications_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("yearly_citations_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("source_views_used", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        )
        op.create_index("ix_anveshan_scopus_metric_snapshots_scopus_profile_id", "anveshan_scopus_metric_snapshots", ["scopus_profile_id"])
        op.create_index("ix_anveshan_scopus_metric_snapshots_snapshot_date", "anveshan_scopus_metric_snapshots", ["snapshot_date"])

    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_scopus_sync_logs"):
        op.create_table(
            "anveshan_scopus_sync_logs",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "scopus_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_scopus_profiles.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("scopus_author_id", sa.String(length=50), nullable=True),
            sa.Column("trigger_type", sa.String(length=48), nullable=False),
            sa.Column(
                "triggered_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("publications_fetched", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("publications_upserted", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("api_requests_made", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("retries_attempted", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("http_status", sa.Integer(), nullable=True),
            sa.Column("rate_limit_limit", sa.Integer(), nullable=True),
            sa.Column("rate_limit_remaining", sa.Integer(), nullable=True),
            sa.Column("rate_limit_reset_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("error_code", sa.String(length=64), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_anveshan_scopus_sync_logs_scopus_profile_id", "anveshan_scopus_sync_logs", ["scopus_profile_id"])
        op.create_index("ix_anveshan_scopus_sync_logs_status", "anveshan_scopus_sync_logs", ["status"])
        op.create_index("ix_anveshan_scopus_sync_logs_started_at", "anveshan_scopus_sync_logs", ["started_at"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for tbl in SCOPUS_TABLES:
        if _has_table(inspector, tbl):
            op.drop_table(tbl)
            inspector = sa.inspect(bind)
