"""SHODHSETU: Add canonical optional batch column to applicant_profiles.

Revision ID: 8b29c54e1054
Revises: 8b29c54e1053
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "8b29c54e1054"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1053"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector: sa.Inspector, table: str, column: str) -> bool:
    if not inspector.has_table(table):
        return False
    return any(col["name"] == column for col in inspector.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("applicant_profiles") and not _has_column(
        inspector, "applicant_profiles", "batch"
    ):
        op.add_column(
            "applicant_profiles",
            sa.Column("batch", sa.String(length=60), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if _has_column(inspector, "applicant_profiles", "batch"):
        op.drop_column("applicant_profiles", "batch")
