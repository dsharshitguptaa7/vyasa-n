"""add_vc_identity_login_id_and_token_version

Revision ID: 8b29c54e1037
Revises: 8b29c54e1036
Create Date: 2026-12-02 15:25:00.000000+00:00

Phase 2A: Adds `users.login_id` (nullable VARCHAR(100), unique, indexed) and
`users.token_version` (NOT NULL INTEGER, server_default 1) while preserving all
existing user records.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1037"
down_revision: Union[str, None] = "8b29c54e1036"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    columns = {c["name"] for c in insp.get_columns("users")}
    indexes = {idx["name"] for idx in insp.get_indexes("users")}

    if "login_id" not in columns:
        op.add_column(
            "users",
            sa.Column("login_id", sa.String(length=100), nullable=True),
        )

    if "ix_users_login_id" not in indexes:
        op.create_index(
            op.f("ix_users_login_id"),
            "users",
            ["login_id"],
            unique=True,
        )

    if "token_version" not in columns:
        op.add_column(
            "users",
            sa.Column(
                "token_version",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("1"),
            ),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    columns = {c["name"] for c in insp.get_columns("users")}
    indexes = {idx["name"] for idx in insp.get_indexes("users")}

    if "token_version" in columns:
        op.drop_column("users", "token_version")

    if "ix_users_login_id" in indexes:
        op.drop_index(op.f("ix_users_login_id"), table_name="users")

    if "login_id" in columns:
        op.drop_column("users", "login_id")
