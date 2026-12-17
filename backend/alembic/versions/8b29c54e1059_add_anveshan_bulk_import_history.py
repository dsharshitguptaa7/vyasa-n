"""SHODHSETU: Add bulk import batch and row history tables.

Revision ID: 8b29c54e1059
Revises: 8b29c54e1058
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b29c54e1059"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1058"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("anveshan_import_batches"):
        op.create_table(
            "anveshan_import_batches",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("batch_number", sa.String(length=80), nullable=False),
            sa.Column("entity_type", sa.String(length=32), nullable=False),
            sa.Column("uploaded_filename", sa.String(length=255), nullable=False),
            sa.Column("file_format", sa.String(length=16), nullable=False),
            sa.Column(
                "uploaded_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("uploaded_by_name", sa.String(length=200), nullable=False),
            sa.Column(
                "status",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'PREVIEWED'"),
            ),
            sa.Column("total_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("valid_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("warning_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("invalid_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("duplicate_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column(
                "review_required_rows", sa.Integer(), nullable=False, server_default=sa.text("0")
            ),
            sa.Column("successful_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("failed_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("skipped_rows", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("created_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column("reused_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
            sa.Column(
                "approve_warnings", sa.Boolean(), nullable=False, server_default=sa.text("false")
            ),
            sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("batch_number", name="uq_anv_imp_batch_number"),
            sa.CheckConstraint(
                "entity_type IN ('RESEARCH_CENTRE', 'SUPERVISOR', 'RESEARCH_SCHOLAR')",
                name="ck_anv_imp_batch_entity_type",
            ),
            sa.CheckConstraint(
                "file_format IN ('XLSX', 'JSON')",
                name="ck_anv_imp_batch_file_format",
            ),
            sa.CheckConstraint(
                "status IN ('PREVIEWED', 'COMPLETED', 'COMPLETED_WITH_ERRORS', 'FAILED')",
                name="ck_anv_imp_batch_status",
            ),
        )
        op.create_index(
            "ix_anv_imp_batch_entity_status",
            "anveshan_import_batches",
            ["entity_type", "status"],
        )
        op.create_index(
            "ix_anv_imp_batch_created_at",
            "anveshan_import_batches",
            ["created_at"],
        )
        op.create_index(
            "ix_anv_imp_batch_uploaded_by",
            "anveshan_import_batches",
            ["uploaded_by_user_id"],
        )

    if not inspector.has_table("anveshan_import_batch_rows"):
        op.create_table(
            "anveshan_import_batch_rows",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
            sa.Column(
                "batch_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_import_batches.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("row_number", sa.Integer(), nullable=False),
            sa.Column("entity_name", sa.String(length=255), nullable=True),
            sa.Column("primary_identifier", sa.String(length=150), nullable=True),
            sa.Column("validation_status", sa.String(length=32), nullable=False),
            sa.Column(
                "result_status",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'PENDING'"),
            ),
            sa.Column("proposed_action", sa.String(length=64), nullable=False),
            sa.Column(
                "errors_json",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
            sa.Column(
                "warnings_json",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
            sa.Column("duplicate_match_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column(
                "normalized_payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
            ),
            sa.Column("created_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("canonical_researcher_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.CheckConstraint(
                "validation_status IN ('VALID', 'WARNING', 'INVALID', 'DUPLICATE', 'REVIEW_REQUIRED')",
                name="ck_anv_imp_row_val_status",
            ),
            sa.CheckConstraint(
                "result_status IN ('PENDING', 'CREATED', 'REUSED', 'SKIPPED', 'FAILED')",
                name="ck_anv_imp_row_res_status",
            ),
        )
        op.create_index(
            "ix_anv_imp_row_batch_row",
            "anveshan_import_batch_rows",
            ["batch_id", "row_number"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("anveshan_import_batch_rows"):
        op.drop_table("anveshan_import_batch_rows")
    if inspector.has_table("anveshan_import_batches"):
        op.drop_table("anveshan_import_batches")
