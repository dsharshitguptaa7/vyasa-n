"""Add website_contacts and website_enquiries tables for Contact Us module.

Revision ID: 8b29c54e1057
Revises: 8b29c54e1056
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1057"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1056"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("website_contacts"):
        op.create_table(
            "website_contacts",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("designation", sa.String(length=200), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
            sa.Column(
                "display_order",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("0"),
            ),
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
        )
        op.create_index("ix_website_contacts_is_active", "website_contacts", ["is_active"])
        op.create_index("ix_website_contacts_display_order", "website_contacts", ["display_order"])
        op.create_index(
            "ix_website_contacts_active_order",
            "website_contacts",
            ["is_active", "display_order"],
        )

    if not inspector.has_table("website_enquiries"):
        op.create_table(
            "website_enquiries",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("subject", sa.String(length=250), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column(
                "status",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'NEW'"),
            ),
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
                "status IN ('NEW', 'IN_PROGRESS', 'RESOLVED')",
                name="ck_website_enquiries_status",
            ),
        )
        op.create_index("ix_website_enquiries_email", "website_enquiries", ["email"])
        op.create_index("ix_website_enquiries_status", "website_enquiries", ["status"])
        op.create_index("ix_website_enquiries_created_at", "website_enquiries", ["created_at"])
        op.create_index(
            "ix_website_enquiries_status_created_at",
            "website_enquiries",
            ["status", "created_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("website_enquiries"):
        op.drop_index("ix_website_enquiries_status_created_at", table_name="website_enquiries")
        op.drop_index("ix_website_enquiries_created_at", table_name="website_enquiries")
        op.drop_index("ix_website_enquiries_status", table_name="website_enquiries")
        op.drop_index("ix_website_enquiries_email", table_name="website_enquiries")
        op.drop_table("website_enquiries")

    if inspector.has_table("website_contacts"):
        op.drop_index("ix_website_contacts_active_order", table_name="website_contacts")
        op.drop_index("ix_website_contacts_display_order", table_name="website_contacts")
        op.drop_index("ix_website_contacts_is_active", table_name="website_contacts")
        op.drop_table("website_contacts")
