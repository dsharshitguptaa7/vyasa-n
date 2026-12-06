"""Enhance SAMIKSHA Ph.D. Supervisor directory with profile dates and campus/college

Revision ID: 8b29c54e1041
Revises: 8b29c54e1040
Create Date: 2026-12-04 13:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1041"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1040"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(col.get("name") == column_name for col in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(ix.get("name") == index_name for ix in inspector.get_indexes(table_name))


def _has_check(inspector: sa.Inspector, table_name: str, constraint_name: str) -> bool:
    return any(ck.get("name") == constraint_name for ck in inspector.get_check_constraints(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "sama_phd_supervisors" not in inspector.get_table_names():
        return

    if not _has_column(inspector, "sama_phd_supervisors", "date_of_birth"):
        op.add_column("sama_phd_supervisors", sa.Column("date_of_birth", sa.Date(), nullable=True))

    if not _has_column(inspector, "sama_phd_supervisors", "date_of_superannuation"):
        op.add_column(
            "sama_phd_supervisors",
            sa.Column("date_of_superannuation", sa.Date(), nullable=True),
        )

    if not _has_column(inspector, "sama_phd_supervisors", "campus_or_college"):
        op.add_column(
            "sama_phd_supervisors",
            sa.Column("campus_or_college", sa.String(length=200), nullable=True),
        )

    inspector = sa.inspect(bind)
    if not _has_index(inspector, "sama_phd_supervisors", "ix_sama_phd_sup_campus"):
        op.create_index("ix_sama_phd_sup_campus", "sama_phd_supervisors", ["campus_or_college"])

    if not _has_check(inspector, "sama_phd_supervisors", "ck_sama_phd_sup_dates_order"):
        op.create_check_constraint(
            "ck_sama_phd_sup_dates_order",
            "sama_phd_supervisors",
            "date_of_superannuation IS NULL OR date_of_birth IS NULL OR date_of_superannuation > date_of_birth",
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if "sama_phd_supervisors" not in inspector.get_table_names():
        return

    if _has_check(inspector, "sama_phd_supervisors", "ck_sama_phd_sup_dates_order"):
        op.drop_constraint("ck_sama_phd_sup_dates_order", "sama_phd_supervisors", type_="check")

    inspector = sa.inspect(bind)
    if _has_index(inspector, "sama_phd_supervisors", "ix_sama_phd_sup_campus"):
        op.drop_index("ix_sama_phd_sup_campus", table_name="sama_phd_supervisors")

    inspector = sa.inspect(bind)
    for col in ("campus_or_college", "date_of_superannuation", "date_of_birth"):
        if _has_column(inspector, "sama_phd_supervisors", col):
            op.drop_column("sama_phd_supervisors", col)
