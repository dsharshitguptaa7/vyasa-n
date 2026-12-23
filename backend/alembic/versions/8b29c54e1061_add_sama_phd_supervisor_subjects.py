"""SHODHSETU: Add normalized sama_phd_supervisor_subjects M2M association table.

Revision ID: 8b29c54e1061
Revises: 8b29c54e1060
Create Date: 2026-12-23

Safe, reversible migration:
- Creates `sama_phd_supervisor_subjects` with unique (supervisor_id, subject_id).
- Backfills every existing non-null `sama_phd_supervisors.subject_id` using conflict-safe
  `INSERT ... ON CONFLICT DO NOTHING`.
- Retains `sama_phd_supervisors.subject_id` as the backward-compatible primary subject.
- `downgrade()` drops `sama_phd_supervisor_subjects` without modifying `sama_phd_supervisors.subject_id`.
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1061"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1060"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sama_phd_supervisor_subjects",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "supervisor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subject_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("nivaran_subjects.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("supervisor_id", "subject_id", name="uq_sama_phd_sup_subj_pair"),
    )
    op.create_index(
        "ix_sama_phd_sup_subj_supervisor",
        "sama_phd_supervisor_subjects",
        ["supervisor_id"],
    )
    op.create_index(
        "ix_sama_phd_sup_subj_subject",
        "sama_phd_supervisor_subjects",
        ["subject_id"],
    )

    # Conflict-safe backfill of existing non-null supervisor.subject_id
    op.execute(
        sa.text(
            """
            INSERT INTO sama_phd_supervisor_subjects (
                id,
                supervisor_id,
                subject_id,
                created_by_user_id,
                created_at
            )
            SELECT
                gen_random_uuid(),
                s.id,
                s.subject_id,
                s.created_by_user_id,
                COALESCE(s.created_at, now())
            FROM sama_phd_supervisors s
            WHERE s.subject_id IS NOT NULL
            ON CONFLICT (supervisor_id, subject_id) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_sama_phd_sup_subj_subject", table_name="sama_phd_supervisor_subjects")
    op.drop_index("ix_sama_phd_sup_subj_supervisor", table_name="sama_phd_supervisor_subjects")
    op.drop_table("sama_phd_supervisor_subjects")
