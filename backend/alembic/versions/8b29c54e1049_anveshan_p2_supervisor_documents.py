"""anveshan p2 supervisor photo, academic cv and document vault

Revision ID: 8b29c54e1049
Revises: 8b29c54e1048
Create Date: 2026-12-06 02:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "8b29c54e1049"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1048"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create ANVESHAN Phase 2 document container and immutable version tables."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "anveshan_supervisor_documents" not in tables:
        op.create_table(
            "anveshan_supervisor_documents",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("document_kind", sa.String(length=32), nullable=False),
            sa.Column("category", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("latest_version_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("current_approved_version_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column(
                "is_public_opted_in",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column("public_opted_in_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "is_archived",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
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
                "document_kind IN ('PROFILE_PHOTO', 'ACADEMIC_CV', 'VAULT_DOCUMENT')",
                name="ck_anv_sup_doc_kind",
            ),
            sa.CheckConstraint(
                "(document_kind != 'VAULT_DOCUMENT') OR (is_public_opted_in = false)",
                name="ck_anv_sup_doc_vault_never_public",
            ),
        )
        op.create_index(
            "ix_anveshan_supervisor_documents_supervisor_id",
            "anveshan_supervisor_documents",
            ["supervisor_id"],
        )
        op.create_index(
            "uq_anv_sup_doc_singleton_kind",
            "anveshan_supervisor_documents",
            ["supervisor_id", "document_kind"],
            unique=True,
            postgresql_where=sa.text(
                "document_kind IN ('PROFILE_PHOTO', 'ACADEMIC_CV') AND is_archived = false"
            ),
        )
        op.create_index(
            "ix_anv_sup_doc_sup_kind_arch",
            "anveshan_supervisor_documents",
            ["supervisor_id", "document_kind", "is_archived"],
        )

    if "anveshan_supervisor_document_versions" not in tables:
        op.create_table(
            "anveshan_supervisor_document_versions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column(
                "document_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("anveshan_supervisor_documents.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "supervisor_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("version_number", sa.Integer(), nullable=False),
            sa.Column("storage_provider", sa.String(length=16), nullable=False),
            sa.Column("storage_key", sa.String(length=500), nullable=False),
            sa.Column("original_filename", sa.String(length=255), nullable=False),
            sa.Column("detected_mime_type", sa.String(length=120), nullable=False),
            sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
            sa.Column("sha256_checksum", sa.String(length=64), nullable=False),
            sa.Column(
                "review_status",
                sa.String(length=32),
                nullable=False,
                server_default="UPLOADED",
            ),
            sa.Column(
                "uploaded_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "reviewed_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("review_comment", sa.Text(), nullable=True),
            sa.Column(
                "is_archived",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "archived_by_user_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("archive_reason", sa.Text(), nullable=True),
            sa.Column(
                "is_deleted",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.UniqueConstraint("document_id", "version_number", name="uq_anv_sup_doc_ver_num"),
            sa.CheckConstraint("file_size_bytes > 0", name="ck_anv_sup_doc_ver_size_pos"),
            sa.CheckConstraint(
                "review_status IN ('UPLOADED', 'SUBMITTED', 'APPROVED', 'REJECTED', "
                "'CORRECTIONS_REQUESTED', 'SUPERSEDED', 'ARCHIVED')",
                name="ck_anv_sup_doc_ver_status",
            ),
        )
        op.create_index(
            "ix_anveshan_supervisor_document_versions_document_id",
            "anveshan_supervisor_document_versions",
            ["document_id"],
        )
        op.create_index(
            "ix_anveshan_supervisor_document_versions_supervisor_id",
            "anveshan_supervisor_document_versions",
            ["supervisor_id"],
        )
        op.create_index(
            "ix_anv_sup_doc_ver_review_queue",
            "anveshan_supervisor_document_versions",
            ["review_status", "submitted_at"],
            postgresql_where=sa.text("is_deleted = false AND is_archived = false"),
        )

    doc_fks = {fk.get("name") for fk in inspector.get_foreign_keys("anveshan_supervisor_documents")}
    if "fk_anv_sup_doc_latest_ver" not in doc_fks:
        op.create_foreign_key(
            "fk_anv_sup_doc_latest_ver",
            "anveshan_supervisor_documents",
            "anveshan_supervisor_document_versions",
            ["latest_version_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "fk_anv_sup_doc_approved_ver" not in doc_fks:
        op.create_foreign_key(
            "fk_anv_sup_doc_approved_ver",
            "anveshan_supervisor_documents",
            "anveshan_supervisor_document_versions",
            ["current_approved_version_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    """Safely drop Phase 2 supervisor document tables without touching existing tables."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "anveshan_supervisor_documents" in tables:
        doc_fks = {
            fk.get("name") for fk in inspector.get_foreign_keys("anveshan_supervisor_documents")
        }
        if "fk_anv_sup_doc_approved_ver" in doc_fks:
            op.drop_constraint(
                "fk_anv_sup_doc_approved_ver",
                "anveshan_supervisor_documents",
                type_="foreignkey",
            )
        if "fk_anv_sup_doc_latest_ver" in doc_fks:
            op.drop_constraint(
                "fk_anv_sup_doc_latest_ver",
                "anveshan_supervisor_documents",
                type_="foreignkey",
            )

    if "anveshan_supervisor_document_versions" in tables:
        op.drop_table("anveshan_supervisor_document_versions")
    if "anveshan_supervisor_documents" in tables:
        op.drop_table("anveshan_supervisor_documents")
