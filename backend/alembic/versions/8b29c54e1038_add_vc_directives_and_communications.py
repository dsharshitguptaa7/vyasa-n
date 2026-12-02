"""add_vc_directives_and_communications

Revision ID: 8b29c54e1038
Revises: 8b29c54e1037
Create Date: 2026-12-02 15:45:00.000000+00:00

Phase 2B: Adds vc_directive_conversations, vc_directive_messages, and
vc_directive_attachments tables for two-way VC-to-authority executive
directives with permanent historical preservation.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1038"
down_revision: Union[str, None] = "8b29c54e1037"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    if "vc_directive_conversations" not in existing_tables:
        op.create_table(
            "vc_directive_conversations",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("directive_code", sa.String(length=40), nullable=False),
            sa.Column(
                "vc_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column(
                "participant_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column(
                "participant_authority_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("nivaran_authorities.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("participant_role_snapshot", sa.String(length=100), nullable=False),
            sa.Column("participant_name_snapshot", sa.String(length=150), nullable=False),
            sa.Column("participant_designation_snapshot", sa.String(length=150), nullable=True),
            sa.Column("participant_pillar_snapshot", sa.String(length=120), nullable=True),
            sa.Column("subject", sa.String(length=255), nullable=False),
            sa.Column(
                "directive_category",
                sa.String(length=64),
                nullable=False,
                server_default=sa.text("'GENERAL_DIRECTIVE'"),
            ),
            sa.Column(
                "priority",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'NORMAL'"),
            ),
            sa.Column(
                "status",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'ACTIVE'"),
            ),
            sa.Column(
                "is_terminated",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column("terminated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "terminated_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("termination_reason", sa.Text(), nullable=True),
            sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.CheckConstraint(
                "status IN ('ACTIVE', 'ACKNOWLEDGED', 'ACTION_IN_PROGRESS', 'TERMINATED')",
                name="ck_vc_dir_conv_status",
            ),
        )
        op.create_index(
            op.f("ix_vc_directive_conversations_directive_code"),
            "vc_directive_conversations",
            ["directive_code"],
            unique=True,
        )
        op.create_index(
            op.f("ix_vc_directive_conversations_vc_user_id"),
            "vc_directive_conversations",
            ["vc_user_id"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vc_directive_conversations_participant_user_id"),
            "vc_directive_conversations",
            ["participant_user_id"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vc_directive_conversations_status"),
            "vc_directive_conversations",
            ["status"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vc_directive_conversations_is_terminated"),
            "vc_directive_conversations",
            ["is_terminated"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vc_directive_conversations_last_message_at"),
            "vc_directive_conversations",
            ["last_message_at"],
            unique=False,
        )
        op.create_index(
            "ix_vc_dir_conv_vc_status_last",
            "vc_directive_conversations",
            ["vc_user_id", "status", sa.text("last_message_at DESC")],
            unique=False,
        )
        op.create_index(
            "ix_vc_dir_conv_part_status_last",
            "vc_directive_conversations",
            ["participant_user_id", "status", sa.text("last_message_at DESC")],
            unique=False,
        )

    if "vc_directive_messages" not in existing_tables:
        op.create_table(
            "vc_directive_messages",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "conversation_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("vc_directive_conversations.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column(
                "sender_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("sender_role_label", sa.String(length=64), nullable=False),
            sa.Column("sender_name_snapshot", sa.String(length=150), nullable=False),
            sa.Column("message_text", sa.Text(), nullable=False),
            sa.Column(
                "message_type",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'MESSAGE'"),
            ),
            sa.Column(
                "delivery_status",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'SENT'"),
            ),
            sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index(
            op.f("ix_vc_directive_messages_conversation_id"),
            "vc_directive_messages",
            ["conversation_id"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vc_directive_messages_sender_user_id"),
            "vc_directive_messages",
            ["sender_user_id"],
            unique=False,
        )
        op.create_index(
            "ix_vc_dir_msg_conv_created",
            "vc_directive_messages",
            ["conversation_id", sa.text("created_at ASC")],
            unique=False,
        )

    if "vc_directive_attachments" not in existing_tables:
        op.create_table(
            "vc_directive_attachments",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "conversation_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("vc_directive_conversations.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column(
                "message_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("vc_directive_messages.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column(
                "uploaded_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="RESTRICT"),
                nullable=False,
            ),
            sa.Column("original_filename", sa.String(length=255), nullable=False),
            sa.Column("storage_key", sa.String(length=500), nullable=False),
            sa.Column("mime_type", sa.String(length=120), nullable=False),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False),
            sa.Column("content_hash", sa.String(length=64), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
        )
        op.create_index(
            op.f("ix_vc_directive_attachments_conversation_id"),
            "vc_directive_attachments",
            ["conversation_id"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vc_directive_attachments_message_id"),
            "vc_directive_attachments",
            ["message_id"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    if "vc_directive_attachments" in existing_tables:
        op.drop_table("vc_directive_attachments")
    if "vc_directive_messages" in existing_tables:
        op.drop_table("vc_directive_messages")
    if "vc_directive_conversations" in existing_tables:
        op.drop_table("vc_directive_conversations")
