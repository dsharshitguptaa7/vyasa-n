import enum
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class ExecutiveReportScopeType(str, enum.Enum):
    ECOSYSTEM = "ECOSYSTEM"
    PILLAR = "PILLAR"
    SECTION = "SECTION"


class ExecutiveReportStatus(str, enum.Enum):
    GENERATING = "GENERATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ExecutiveReport(Base):
    """
    Centralized VYASAⁿ institutional registry of generated Dean Executive Reports
    across all registered governance pillars and complete ecosystem rollups.

    Preserves point-in-time report metadata, selected filters, frozen summary snapshots,
    and secure storage keys for immutable historical PDF viewing and downloading.
    """

    __tablename__ = "vyasa_executive_reports"
    __table_args__ = (
        Index(
            "ix_vyasa_exec_rpt_pillar_status",
            "pillar_key",
            "status",
            "created_at",
        ),
        Index(
            "ix_vyasa_exec_rpt_scope_type",
            "scope_type",
            "report_type",
            "created_at",
        ),
        Index(
            "ix_vyasa_exec_rpt_section",
            "pillar_key",
            "section_type",
            "section_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    report_code: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        comment="Sequential institutional reference e.g. VYASA/RPT/2026/000001 or legacy NVR/RPT/...",
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    scope_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ExecutiveReportScopeType.PILLAR.value,
        server_default=text("'PILLAR'"),
        comment="ECOSYSTEM, PILLAR, or SECTION",
    )
    pillar_key: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        index=True,
        comment="Registered pillar identifier e.g. atharva_veda_nivaran, sama_veda_samiksha, yajur_veda_anudaan; NULL for ECOSYSTEM",
    )
    pillar_name_snapshot: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )
    report_type: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Provider-defined report type or ECOSYSTEM_CONSOLIDATED",
    )
    section_type: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
        comment="Provider-defined section type when scope_type == SECTION",
    )
    section_id: Mapped[Optional[str]] = mapped_column(
        String(128),
        nullable=True,
        comment="Server-validated section identifier (UUID or canonical key string)",
    )
    section_name_snapshot: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
    )
    period_preset: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
    )
    period_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    period_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    filters_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    selected_components: Mapped[List[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    generated_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    generated_by_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    generated_by_name_snapshot: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    status: Mapped[ExecutiveReportStatus] = mapped_column(
        Enum(ExecutiveReportStatus, name="executive_report_status"),
        default=ExecutiveReportStatus.GENERATING,
        nullable=False,
    )
    error_details: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    storage_key: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )
    file_name: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    file_size_bytes: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    content_hash: Mapped[Optional[str]] = mapped_column(
        String(64),
        nullable=True,
    )
    page_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    summary_metrics_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Frozen point-in-time executive metrics and metadata snapshot",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    generated_by_user = relationship("User", foreign_keys=[generated_by_user_id])
    generated_by_authority = relationship(
        "NivaranAuthority", foreign_keys=[generated_by_authority_id]
    )
