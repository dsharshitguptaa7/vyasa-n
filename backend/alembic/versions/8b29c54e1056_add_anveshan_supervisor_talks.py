"""SHODHSETU: Add anveshan_supervisor_talks table for Invited Talks & Lectures.

Revision ID: 8b29c54e1056
Revises: 8b29c54e1055
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1056"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1055"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("anveshan_supervisor_talks"):
        op.create_table(
            "anveshan_supervisor_talks",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("entry_type", sa.String(length=32), nullable=False),
            sa.Column("title", sa.String(length=500), nullable=False),
            sa.Column("event_date", sa.Date(), nullable=False),
            sa.Column("youtube_url", sa.String(length=500), nullable=True),
            sa.Column("organizer", sa.String(length=255), nullable=True),
            sa.Column("venue", sa.String(length=255), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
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
                "entry_type IN ('INVITED_TALK', 'LECTURE')",
                name="ck_anv_sup_talk_entry_type",
            ),
        )
        op.create_index(
            "ix_anv_sup_talk_supervisor",
            "anveshan_supervisor_talks",
            ["supervisor_id"],
        )
        op.create_index(
            "ix_anv_sup_talk_sup_date",
            "anveshan_supervisor_talks",
            ["supervisor_id", "event_date"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("anveshan_supervisor_talks"):
        op.drop_index("ix_anv_sup_talk_sup_date", table_name="anveshan_supervisor_talks")
        op.drop_index("ix_anv_sup_talk_supervisor", table_name="anveshan_supervisor_talks")
        op.drop_table("anveshan_supervisor_talks")
