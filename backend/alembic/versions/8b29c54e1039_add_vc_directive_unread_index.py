"""add_vc_directive_unread_index

Revision ID: 8b29c54e1039
Revises: 8b29c54e1038
Create Date: 2026-12-02 16:12:00.000000+00:00

Adds a partial composite index on vc_directive_messages for fast unread COUNT queries
per recipient without scanning full historical message rows.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "8b29c54e1039"
down_revision: Union[str, None] = "8b29c54e1038"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "vc_directive_messages" not in insp.get_table_names():
        return

    existing_indexes = {idx["name"] for idx in insp.get_indexes("vc_directive_messages")}
    if "ix_vc_dir_msg_unread_conv_sender" not in existing_indexes:
        op.create_index(
            "ix_vc_dir_msg_unread_conv_sender",
            "vc_directive_messages",
            ["conversation_id", "sender_user_id", "delivery_status", "message_type"],
            unique=False,
            postgresql_where=sa.text("read_at IS NULL"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "vc_directive_messages" not in insp.get_table_names():
        return

    existing_indexes = {idx["name"] for idx in insp.get_indexes("vc_directive_messages")}
    if "ix_vc_dir_msg_unread_conv_sender" in existing_indexes:
        op.drop_index("ix_vc_dir_msg_unread_conv_sender", table_name="vc_directive_messages")
