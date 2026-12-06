"""ANVESHAN Scopus Supervisor linkage & shared researcher profile support

Revision ID: 8b29c54e1044
Revises: 8b29c54e1043
Create Date: 2026-12-04 22:30:00.000000

Non-destructive, additive migration:
- Adds nullable unique `supervisor_id` FK (`sama_phd_supervisors.id`) to `anveshan_scopus_profiles`
- Updates `ck_anv_scopus_target_present` so a profile may link to a scholar, PhD candidate, supervisor, or shared combination
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1044"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_names(inspector: sa.Inspector, table_name: str) -> set[str]:
    if table_name not in set(inspector.get_table_names()):
        return set()
    return {col["name"] for col in inspector.get_columns(table_name)}


def _check_names(inspector: sa.Inspector, table_name: str) -> set[str]:
    if table_name not in set(inspector.get_table_names()):
        return set()
    return {chk["name"] for chk in inspector.get_check_constraints(table_name) if chk.get("name")}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = _column_names(inspector, "anveshan_scopus_profiles")

    if cols and "supervisor_id" not in cols:
        op.add_column(
            "anveshan_scopus_profiles",
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=True,
            ),
        )
        op.create_unique_constraint(
            "uq_anv_scopus_supervisor_id",
            "anveshan_scopus_profiles",
            ["supervisor_id"],
        )

    checks = _check_names(inspector, "anveshan_scopus_profiles")
    if "ck_anv_scopus_target_present" in checks:
        op.drop_constraint(
            "ck_anv_scopus_target_present",
            "anveshan_scopus_profiles",
            type_="check",
        )
    if cols:
        op.create_check_constraint(
            "ck_anv_scopus_target_present",
            "anveshan_scopus_profiles",
            "applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL OR supervisor_id IS NOT NULL",
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    cols = _column_names(inspector, "anveshan_scopus_profiles")

    checks = _check_names(inspector, "anveshan_scopus_profiles")
    if "ck_anv_scopus_target_present" in checks:
        op.drop_constraint(
            "ck_anv_scopus_target_present",
            "anveshan_scopus_profiles",
            type_="check",
        )

    if cols:
        op.create_check_constraint(
            "ck_anv_scopus_target_present",
            "anveshan_scopus_profiles",
            "applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL",
        )

    if "supervisor_id" in cols:
        op.drop_constraint(
            "uq_anv_scopus_supervisor_id",
            "anveshan_scopus_profiles",
            type_="unique",
        )
        op.drop_column("anveshan_scopus_profiles", "supervisor_id")
