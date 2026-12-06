"""ANVESHAN Supervisor Editor: Educational Qualifications, Teaching Experience,
Administrative Roles, VIDWAN ID, and Ph.D. Completion Status/Year.

Revision ID: 8b29c54e1053
Revises: 8b29c54e1052
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1053"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1052"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(inspector: sa.Inspector, table: str, column: str) -> bool:
    if not inspector.has_table(table):
        return False
    return any(col["name"] == column for col in inspector.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("anveshan_supervisor_profile_details"):
        if not _has_column(inspector, "anveshan_supervisor_profile_details", "vidwan_id"):
            op.add_column(
                "anveshan_supervisor_profile_details",
                sa.Column("vidwan_id", sa.String(length=64), nullable=True),
            )
        if not _has_column(
            inspector, "anveshan_supervisor_profile_details", "educational_qualifications_json"
        ):
            op.add_column(
                "anveshan_supervisor_profile_details",
                sa.Column(
                    "educational_qualifications_json",
                    postgresql.JSONB(astext_type=sa.Text()),
                    nullable=True,
                ),
            )
        if not _has_column(
            inspector, "anveshan_supervisor_profile_details", "teaching_experience_json"
        ):
            op.add_column(
                "anveshan_supervisor_profile_details",
                sa.Column(
                    "teaching_experience_json",
                    postgresql.JSONB(astext_type=sa.Text()),
                    nullable=True,
                ),
            )
        if not _has_column(
            inspector, "anveshan_supervisor_profile_details", "administrative_roles_json"
        ):
            op.add_column(
                "anveshan_supervisor_profile_details",
                sa.Column(
                    "administrative_roles_json",
                    postgresql.JSONB(astext_type=sa.Text()),
                    nullable=True,
                ),
            )

    if inspector.has_table("anveshan_supervisor_historical_scholars"):
        if not _has_column(
            inspector, "anveshan_supervisor_historical_scholars", "completion_year"
        ):
            op.add_column(
                "anveshan_supervisor_historical_scholars",
                sa.Column("completion_year", sa.Integer(), nullable=True),
            )

    if inspector.has_table("anveshan_scholar_supervisions"):
        if not _has_column(
            inspector, "anveshan_scholar_supervisions", "completion_status_override"
        ):
            op.add_column(
                "anveshan_scholar_supervisions",
                sa.Column("completion_status_override", sa.String(length=16), nullable=True),
            )
        if not _has_column(
            inspector, "anveshan_scholar_supervisions", "completion_year_override"
        ):
            op.add_column(
                "anveshan_scholar_supervisions",
                sa.Column("completion_year_override", sa.Integer(), nullable=True),
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for col in ("completion_year_override", "completion_status_override"):
        if _has_column(inspector, "anveshan_scholar_supervisions", col):
            op.drop_column("anveshan_scholar_supervisions", col)

    if _has_column(inspector, "anveshan_supervisor_historical_scholars", "completion_year"):
        op.drop_column("anveshan_supervisor_historical_scholars", "completion_year")

    for col in (
        "administrative_roles_json",
        "teaching_experience_json",
        "educational_qualifications_json",
        "vidwan_id",
    ):
        if _has_column(inspector, "anveshan_supervisor_profile_details", col):
            op.drop_column("anveshan_supervisor_profile_details", col)
