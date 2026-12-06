"""anveshan r1 defect remediation dob review backfill and phd tracking scholar fields

Revision ID: 8b29c54e1047
Revises: 8b29c54e1046
Create Date: 2026-12-05 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8b29c54e1047"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1046"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply DEF-03 DOB review backfill and DEF-04 additive PhD tracking metadata columns."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # DEF-03: Flag existing implausible DOBs (< 18 years old, future date, or < 1920-01-01)
    # without altering date_of_birth, superannuation dates, or override audit history.
    sup_cols = {c["name"] for c in inspector.get_columns("sama_phd_supervisors")}
    if {"date_of_birth", "superannuation_review_required", "is_superannuation_overridden"}.issubset(sup_cols):
        op.execute(
            sa.text(
                """
                UPDATE sama_phd_supervisors
                SET superannuation_review_required = true
                WHERE date_of_birth IS NOT NULL
                  AND COALESCE(is_superannuation_overridden, false) = false
                  AND (
                      date_of_birth > (CURRENT_DATE - interval '18 years')::date
                      OR date_of_birth < DATE '1920-01-01'
                  )
                """
            )
        )

    # DEF-04: Additive non-workflow ANVESHAN status/active metadata on sama_phd_candidates
    # so PHD_TRACKING-only records can be updated without creating duplicate ApplicantProfile rows
    # and without mutating Ph.D. Process Tracking workflow stages.
    cand_cols = {c["name"] for c in inspector.get_columns("sama_phd_candidates")}
    if "anveshan_is_active" not in cand_cols:
        op.add_column(
            "sama_phd_candidates",
            sa.Column(
                "anveshan_is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
        )
    if "anveshan_research_status" not in cand_cols:
        op.add_column(
            "sama_phd_candidates",
            sa.Column("anveshan_research_status", sa.String(length=32), nullable=True),
        )
    if "anveshan_department" not in cand_cols:
        op.add_column(
            "sama_phd_candidates",
            sa.Column("anveshan_department", sa.String(length=150), nullable=True),
        )
    if "anveshan_campus_or_college" not in cand_cols:
        op.add_column(
            "sama_phd_candidates",
            sa.Column("anveshan_campus_or_college", sa.String(length=200), nullable=True),
        )
    if "anveshan_research_area" not in cand_cols:
        op.add_column(
            "sama_phd_candidates",
            sa.Column("anveshan_research_area", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    """Revert additive DEF-04 columns cleanly without disturbing Ph.D. dossiers or DOBs."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cand_cols = {c["name"] for c in inspector.get_columns("sama_phd_candidates")}
    for col_name in (
        "anveshan_research_area",
        "anveshan_campus_or_college",
        "anveshan_department",
        "anveshan_research_status",
        "anveshan_is_active",
    ):
        if col_name in cand_cols:
            op.drop_column("sama_phd_candidates", col_name)
