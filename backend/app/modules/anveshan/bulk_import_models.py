"""
SHODHSETU (ANVESHAN) Bulk Import Batch & Row Audit Models.

Persists previewed and executed bulk import batches for Research Centres,
Supervisors / Faculty Researchers, and Research Scholars without duplicating
canonical domain records or storing sensitive credentials/PII in logs.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AnveshanImportBatch(Base):
    """Ledger for SHODHSETU Bulk Entry preview and execution runs."""

    __tablename__ = "anveshan_import_batches"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('RESEARCH_CENTRE', 'SUPERVISOR', 'RESEARCH_SCHOLAR')",
            name="ck_anv_imp_batch_entity_type",
        ),
        CheckConstraint(
            "file_format IN ('XLSX', 'JSON')",
            name="ck_anv_imp_batch_file_format",
        ),
        CheckConstraint(
            "status IN ('PREVIEWED', 'COMPLETED', 'COMPLETED_WITH_ERRORS', 'FAILED')",
            name="ck_anv_imp_batch_status",
        ),
        Index("ix_anv_imp_batch_entity_status", "entity_type", "status"),
        Index("ix_anv_imp_batch_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    batch_number: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    uploaded_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    uploaded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    uploaded_by_name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PREVIEWED", server_default=text("'PREVIEWED'")
    )

    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    review_required_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    successful_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reused_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    approve_warnings: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    summary_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    executed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rows: Mapped[List["AnveshanImportBatchRow"]] = relationship(
        "AnveshanImportBatchRow",
        back_populates="batch",
        cascade="all, delete-orphan",
        order_by="AnveshanImportBatchRow.row_number.asc()",
    )


class AnveshanImportBatchRow(Base):
    """Row-level validation, match, and execution outcome for an import batch."""

    __tablename__ = "anveshan_import_batch_rows"
    __table_args__ = (
        CheckConstraint(
            "validation_status IN ('VALID', 'WARNING', 'INVALID', 'DUPLICATE', 'REVIEW_REQUIRED')",
            name="ck_anv_imp_row_val_status",
        ),
        CheckConstraint(
            "result_status IN ('PENDING', 'CREATED', 'REUSED', 'SKIPPED', 'FAILED')",
            name="ck_anv_imp_row_res_status",
        ),
        Index("ix_anv_imp_row_batch_row", "batch_id", "row_number"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    batch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_import_batches.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    entity_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    primary_identifier: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)

    validation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    result_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING", server_default=text("'PENDING'")
    )
    proposed_action: Mapped[str] = mapped_column(String(64), nullable=False)

    errors_json: Mapped[List[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    warnings_json: Mapped[List[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    duplicate_match_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB, nullable=True
    )
    normalized_payload_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB, nullable=True
    )

    created_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    canonical_researcher_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )

    batch: Mapped["AnveshanImportBatch"] = relationship(
        "AnveshanImportBatch", back_populates="rows"
    )
