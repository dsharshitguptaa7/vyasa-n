"""ANVESHAN public directory visibility controls & approved public showcase profiles

Revision ID: 8b29c54e1045
Revises: 8b29c54e1044
Create Date: 2026-12-05 07:15:00.000000

Non-destructive, additive migration:
- Creates `anveshan_public_profiles` table linking optional Manager-approved public visibility
  toggles and public fields to canonical Supervisors (`sama_phd_supervisors`) and Research
  Scholars (`applicant_profiles` / `sama_phd_candidates`), defaulting `is_public_visible = false`.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1045"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1044"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in set(inspector.get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not _has_table(inspector, "anveshan_public_profiles"):
        op.create_table(
            "anveshan_public_profiles",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("target_type", sa.String(length=24), nullable=False),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=True,
                unique=True,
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
            sa.Column("public_slug", sa.String(length=220), nullable=True, unique=True),
            sa.Column(
                "is_public_visible",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column("public_photo_url", sa.String(length=500), nullable=True),
            sa.Column(
                "is_photo_public",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column("academic_qualifications", sa.Text(), nullable=True),
            sa.Column(
                "is_qualifications_public",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column("research_interests", sa.Text(), nullable=True),
            sa.Column(
                "is_interests_public",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column(
                "is_co_supervisor_public",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column("research_achievements", sa.Text(), nullable=True),
            sa.Column(
                "is_achievements_public",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
            ),
            sa.Column("public_bio", sa.Text(), nullable=True),
            sa.Column("review_notes", sa.Text(), nullable=True),
            sa.Column(
                "approved_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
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
                "target_type IN ('SUPERVISOR', 'SCHOLAR')",
                name="ck_anv_pub_target_type",
            ),
            sa.CheckConstraint(
                "(target_type = 'SUPERVISOR' AND supervisor_id IS NOT NULL "
                "AND applicant_profile_id IS NULL AND phd_candidate_id IS NULL) OR "
                "(target_type = 'SCHOLAR' AND supervisor_id IS NULL "
                "AND (applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL))",
                name="ck_anv_pub_target_integrity",
            ),
        )
        op.create_index("ix_anv_pub_target_type", "anveshan_public_profiles", ["target_type"])
        op.create_index("ix_anv_pub_visible", "anveshan_public_profiles", ["is_public_visible"])
        op.create_index("ix_anv_pub_slug", "anveshan_public_profiles", ["public_slug"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if _has_table(inspector, "anveshan_public_profiles"):
        op.drop_table("anveshan_public_profiles")
