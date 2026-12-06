"""anveshan supervisor profile secret keys

Revision ID: 8b29c54e1050
Revises: 8b29c54e1049
Create Date: 2026-12-06 03:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "8b29c54e1050"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1049"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create ANVESHAN Supervisor Profile Secret Key table."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "anveshan_supervisor_profile_keys" not in tables:
        op.create_table(
            "anveshan_supervisor_profile_keys",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("key_hash", sa.String(length=255), nullable=True),
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column(
                "key_version",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            ),
            sa.Column("active_session_jti", sa.String(length=64), nullable=True),
            sa.Column("active_session_expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "issued_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "revoked_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "failed_attempts",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            ),
            sa.Column("first_failed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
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
            sa.UniqueConstraint(
                "supervisor_id", name="uq_anv_sup_profile_key_supervisor_id"
            ),
        )
        op.create_index(
            "ix_anv_sup_profile_key_active",
            "anveshan_supervisor_profile_keys",
            ["is_active"],
        )


def downgrade() -> None:
    """Drop ANVESHAN Supervisor Profile Secret Key table."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "anveshan_supervisor_profile_keys" in tables:
        op.drop_index(
            "ix_anv_sup_profile_key_active",
            table_name="anveshan_supervisor_profile_keys",
        )
        op.drop_table("anveshan_supervisor_profile_keys")
