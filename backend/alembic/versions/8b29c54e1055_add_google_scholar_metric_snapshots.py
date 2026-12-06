"""SHODHSETU: Add anveshan_google_scholar_metric_snapshots table.

Revision ID: 8b29c54e1055
Revises: 8b29c54e1054
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1055"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1054"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("anveshan_google_scholar_metric_snapshots"):
        op.create_table(
            "anveshan_google_scholar_metric_snapshots",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("google_scholar_user_id", sa.String(length=64), nullable=False),
            sa.Column("profile_url", sa.String(length=500), nullable=False),
            sa.Column("h_index_all", sa.Integer(), nullable=True),
            sa.Column("h_index_since_2021", sa.Integer(), nullable=True),
            sa.Column("citations_all", sa.Integer(), nullable=True),
            sa.Column("citations_since_2021", sa.Integer(), nullable=True),
            sa.Column("i10_index_all", sa.Integer(), nullable=True),
            sa.Column("i10_index_since_2021", sa.Integer(), nullable=True),
            sa.Column(
                "source",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'GOOGLE_SCHOLAR'"),
            ),
            sa.Column("retrieval_method", sa.String(length=32), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column(
                "confirmed_by_supervisor",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
            sa.Column(
                "fetched_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
        )
        op.create_index(
            "ix_anv_gs_snap_sup_fetched",
            "anveshan_google_scholar_metric_snapshots",
            ["supervisor_id", "fetched_at"],
        )
        op.create_index(
            "ix_anv_gs_snap_sup_status",
            "anveshan_google_scholar_metric_snapshots",
            ["supervisor_id", "status"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("anveshan_google_scholar_metric_snapshots"):
        op.drop_index("ix_anv_gs_snap_sup_status", table_name="anveshan_google_scholar_metric_snapshots")
        op.drop_index("ix_anv_gs_snap_sup_fetched", table_name="anveshan_google_scholar_metric_snapshots")
        op.drop_table("anveshan_google_scholar_metric_snapshots")
