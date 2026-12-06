"""ANVESHAN Research Scholars Directory & supervision history

Revision ID: 8b29c54e1042
Revises: 8b29c54e1041
Create Date: 2026-12-04 19:35:00.000000

Non-destructive, additive migration:
- Extends canonical `applicant_profiles` with optional research scholar metadata
  (research centre, campus/college, co-supervisor, registration date, research area,
  current research status, and award/completion date).
- Creates `anveshan_scholar_supervisions` to preserve full historical supervisor
  assignments without overwriting past supervision records.
- Backfills active supervision history records for existing linked/tracked
  `sama_phd_candidates` rows that already reference a supervisor.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1042"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1041"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in set(inspector.get_table_names())


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(col.get("name") == column_name for col in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(ix.get("name") == index_name for ix in inspector.get_indexes(table_name))


def _has_fk(inspector: sa.Inspector, table_name: str, fk_name: str) -> bool:
    return any(fk.get("name") == fk_name for fk in inspector.get_foreign_keys(table_name))


def _has_check(inspector: sa.Inspector, table_name: str, constraint_name: str) -> bool:
    return any(ck.get("name") == constraint_name for ck in inspector.get_check_constraints(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if _has_table(inspector, "applicant_profiles"):
        has_centres = _has_table(inspector, "sama_phd_research_centres")

        if not _has_column(inspector, "applicant_profiles", "research_centre_id"):
            op.add_column(
                "applicant_profiles",
                sa.Column("research_centre_id", postgresql.UUID(as_uuid=True), nullable=True),
            )
        if not _has_column(inspector, "applicant_profiles", "campus_or_college"):
            op.add_column(
                "applicant_profiles",
                sa.Column("campus_or_college", sa.String(length=200), nullable=True),
            )
        if not _has_column(inspector, "applicant_profiles", "co_supervisor_name"):
            op.add_column(
                "applicant_profiles",
                sa.Column("co_supervisor_name", sa.String(length=200), nullable=True),
            )
        if not _has_column(inspector, "applicant_profiles", "registration_date"):
            op.add_column(
                "applicant_profiles",
                sa.Column("registration_date", sa.Date(), nullable=True),
            )
        if not _has_column(inspector, "applicant_profiles", "research_area"):
            op.add_column(
                "applicant_profiles",
                sa.Column("research_area", sa.Text(), nullable=True),
            )
        if not _has_column(inspector, "applicant_profiles", "research_status"):
            op.add_column(
                "applicant_profiles",
                sa.Column("research_status", sa.String(length=32), nullable=True),
            )
        if not _has_column(inspector, "applicant_profiles", "award_or_completion_date"):
            op.add_column(
                "applicant_profiles",
                sa.Column("award_or_completion_date", sa.Date(), nullable=True),
            )

        inspector = sa.inspect(bind)
        if has_centres and not _has_fk(inspector, "applicant_profiles", "fk_app_prof_research_centre"):
            op.create_foreign_key(
                "fk_app_prof_research_centre",
                "applicant_profiles",
                "sama_phd_research_centres",
                ["research_centre_id"],
                ["id"],
                ondelete="SET NULL",
            )
        if not _has_index(inspector, "applicant_profiles", "ix_applicant_profiles_research_centre_id"):
            op.create_index(
                "ix_applicant_profiles_research_centre_id",
                "applicant_profiles",
                ["research_centre_id"],
            )
        if not _has_index(inspector, "applicant_profiles", "ix_applicant_profiles_research_status"):
            op.create_index(
                "ix_applicant_profiles_research_status",
                "applicant_profiles",
                ["research_status"],
            )
        if not _has_check(inspector, "applicant_profiles", "ck_app_prof_research_status"):
            op.create_check_constraint(
                "ck_app_prof_research_status",
                "applicant_profiles",
                (
                    "research_status IS NULL OR research_status IN "
                    "('REGISTERED','COURSEWORK','IN_PROGRESS','THESIS_SUBMITTED','AWARDED','COMPLETED','DISCONTINUED')"
                ),
            )
        if not _has_check(inspector, "applicant_profiles", "ck_app_prof_dates_order"):
            op.create_check_constraint(
                "ck_app_prof_dates_order",
                "applicant_profiles",
                "award_or_completion_date IS NULL OR registration_date IS NULL OR award_or_completion_date >= registration_date",
            )

    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_scholar_supervisions"):
        op.create_table(
            "anveshan_scholar_supervisions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "applicant_profile_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column(
                "phd_candidate_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_candidates.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("assigned_from", sa.Date(), nullable=False),
            sa.Column("ended_at", sa.Date(), nullable=True),
            sa.Column("change_reason", sa.Text(), nullable=True),
            sa.Column(
                "assigned_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "ended_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.CheckConstraint(
                "applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL",
                name="ck_anv_supv_target_present",
            ),
            sa.CheckConstraint(
                "ended_at IS NULL OR ended_at >= assigned_from",
                name="ck_anv_supv_dates_order",
            ),
        )
        op.create_index(
            "ix_anveshan_scholar_supervisions_applicant_profile_id",
            "anveshan_scholar_supervisions",
            ["applicant_profile_id"],
        )
        op.create_index(
            "ix_anveshan_scholar_supervisions_phd_candidate_id",
            "anveshan_scholar_supervisions",
            ["phd_candidate_id"],
        )
        op.create_index(
            "ix_anveshan_scholar_supervisions_supervisor_id",
            "anveshan_scholar_supervisions",
            ["supervisor_id"],
        )
        op.create_index(
            "ix_anveshan_scholar_supervisions_is_current",
            "anveshan_scholar_supervisions",
            ["is_current"],
        )
        op.create_index(
            "uq_anv_supv_one_current_applicant",
            "anveshan_scholar_supervisions",
            ["applicant_profile_id"],
            unique=True,
            postgresql_where=sa.text("is_current IS TRUE AND applicant_profile_id IS NOT NULL"),
        )
        op.create_index(
            "uq_anv_supv_one_current_candidate",
            "anveshan_scholar_supervisions",
            ["phd_candidate_id"],
            unique=True,
            postgresql_where=sa.text("is_current IS TRUE AND phd_candidate_id IS NOT NULL"),
        )

    inspector = sa.inspect(bind)
    if _has_table(inspector, "sama_phd_candidates") and _has_table(inspector, "anveshan_scholar_supervisions"):
        op.execute(
            sa.text(
                """
                INSERT INTO anveshan_scholar_supervisions (
                    id,
                    applicant_profile_id,
                    phd_candidate_id,
                    supervisor_id,
                    is_current,
                    assigned_from,
                    change_reason,
                    assigned_by_user_id,
                    created_at,
                    updated_at
                )
                SELECT
                    c.id,
                    COALESCE(c.applicant_profile_id, ap.id),
                    c.id,
                    c.supervisor_id,
                    true,
                    COALESCE(c.admission_date, (c.created_at AT TIME ZONE 'UTC')::date),
                    'Initial supervision backfill from Ph.D. Process Tracking',
                    c.created_by_user_id,
                    c.created_at,
                    c.updated_at
                FROM sama_phd_candidates c
                LEFT JOIN applicant_profiles ap
                    ON (c.applicant_profile_id IS NULL AND c.vyasa_user_id IS NOT NULL AND ap.user_id = c.vyasa_user_id)
                WHERE c.supervisor_id IS NOT NULL
                  AND NOT EXISTS (
                    SELECT 1 FROM anveshan_scholar_supervisions s
                    WHERE s.phd_candidate_id = c.id
                  )
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if _has_table(inspector, "anveshan_scholar_supervisions"):
        for ix_name in (
            "uq_anv_supv_one_current_candidate",
            "uq_anv_supv_one_current_applicant",
            "ix_anveshan_scholar_supervisions_is_current",
            "ix_anveshan_scholar_supervisions_supervisor_id",
            "ix_anveshan_scholar_supervisions_phd_candidate_id",
            "ix_anveshan_scholar_supervisions_applicant_profile_id",
        ):
            if _has_index(inspector, "anveshan_scholar_supervisions", ix_name):
                op.drop_index(ix_name, table_name="anveshan_scholar_supervisions")
        op.drop_table("anveshan_scholar_supervisions")

    inspector = sa.inspect(bind)
    if _has_table(inspector, "applicant_profiles"):
        for ck_name in ("ck_app_prof_dates_order", "ck_app_prof_research_status"):
            if _has_check(inspector, "applicant_profiles", ck_name):
                op.drop_constraint(ck_name, "applicant_profiles", type_="check")

        inspector = sa.inspect(bind)
        for ix_name in ("ix_applicant_profiles_research_status", "ix_applicant_profiles_research_centre_id"):
            if _has_index(inspector, "applicant_profiles", ix_name):
                op.drop_index(ix_name, table_name="applicant_profiles")

        inspector = sa.inspect(bind)
        if _has_fk(inspector, "applicant_profiles", "fk_app_prof_research_centre"):
            op.drop_constraint("fk_app_prof_research_centre", "applicant_profiles", type_="foreignkey")

        inspector = sa.inspect(bind)
        for col in (
            "award_or_completion_date",
            "research_status",
            "research_area",
            "registration_date",
            "co_supervisor_name",
            "campus_or_college",
            "research_centre_id",
        ):
            if _has_column(inspector, "applicant_profiles", col):
                op.drop_column("applicant_profiles", col)
