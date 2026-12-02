"""applicant_directory_account_management

Revision ID: 8b29c54e1036
Revises: 8b29c54e1035
Create Date: 2026-12-02 14:30:00.000000+00:00

Adds soft-deletion / archival and suspension metadata columns to `users`
to support the Applicant Directory & Account Management workflows while
preserving all existing applicant profiles, grievances, E-Files, and audit logs.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1036"
down_revision: Union[str, None] = "8b29c54e1035"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    columns = {c["name"] for c in insp.get_columns("users")}
    indexes = {idx["name"] for idx in insp.get_indexes("users")}

    if "is_deleted" not in columns:
        op.add_column(
            "users",
            sa.Column(
                "is_deleted",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )
    if "ix_users_is_deleted" not in indexes:
        op.create_index(op.f("ix_users_is_deleted"), "users", ["is_deleted"], unique=False)

    if "deleted_at" not in columns:
        op.add_column(
            "users",
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "deleted_by_user_id" not in columns:
        op.add_column(
            "users",
            sa.Column(
                "deleted_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
    if "deletion_reason" not in columns:
        op.add_column(
            "users",
            sa.Column("deletion_reason", sa.Text(), nullable=True),
        )
    if "suspended_at" not in columns:
        op.add_column(
            "users",
            sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "suspended_by_user_id" not in columns:
        op.add_column(
            "users",
            sa.Column(
                "suspended_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
        )
    if "suspension_reason" not in columns:
        op.add_column(
            "users",
            sa.Column("suspension_reason", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    columns = {c["name"] for c in insp.get_columns("users")}
    indexes = {idx["name"] for idx in insp.get_indexes("users")}

    for col in (
        "suspension_reason",
        "suspended_by_user_id",
        "suspended_at",
        "deletion_reason",
        "deleted_by_user_id",
        "deleted_at",
    ):
        if col in columns:
            op.drop_column("users", col)

    if "ix_users_is_deleted" in indexes:
        op.drop_index(op.f("ix_users_is_deleted"), table_name="users")
    if "is_deleted" in columns:
        op.drop_column("users", "is_deleted")
