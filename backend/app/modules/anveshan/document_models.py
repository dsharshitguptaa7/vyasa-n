"""
ANVESHAN Phase 2 Supervisor Document, Academic CV, Profile Photo & Vault Models.

All binary files are stored privately via `app.core.storage.storage_service`
(never in PostgreSQL BYTEA and never exposed via raw storage keys or public ACLs).
"""
from datetime import datetime
from enum import Enum as PyEnum
from typing import List, Optional
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class SupervisorDocumentKind(str, PyEnum):
    PROFILE_PHOTO = "PROFILE_PHOTO"
    ACADEMIC_CV = "ACADEMIC_CV"
    VAULT_DOCUMENT = "VAULT_DOCUMENT"


class SupervisorVaultCategory(str, PyEnum):
    HIGHEST_QUALIFICATION = "HIGHEST_QUALIFICATION"
    PHD_MPHIL_CERTIFICATE = "PHD_MPHIL_CERTIFICATE"
    EXPERIENCE_CERTIFICATE = "EXPERIENCE_CERTIFICATE"
    APPOINTMENT_EMPLOYMENT = "APPOINTMENT_EMPLOYMENT"
    RESEARCH_AWARD_FELLOWSHIP = "RESEARCH_AWARD_FELLOWSHIP"
    PROFESSIONAL_MEMBERSHIP = "PROFESSIONAL_MEMBERSHIP"
    OTHER_ACADEMIC_DOCUMENT = "OTHER_ACADEMIC_DOCUMENT"


class SupervisorDocumentReviewStatus(str, PyEnum):
    UPLOADED = "UPLOADED"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CORRECTIONS_REQUESTED = "CORRECTIONS_REQUESTED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"


VALID_VAULT_CATEGORIES = {c.value for c in SupervisorVaultCategory}
VALID_DOCUMENT_KINDS = {k.value for k in SupervisorDocumentKind}
VALID_REVIEW_STATUSES = {s.value for s in SupervisorDocumentReviewStatus}
PII_VERIFIED_GENERATED_CV_MARKER = "[PII_VERIFIED_GENERATED_CV]"


def is_cv_version_publicly_verified(
    ver: Optional["AnveshanSupervisorDocumentVersion"],
) -> bool:
    """Only system-generated PII-safe Academic CVs (explicitly marked) are publicly downloadable."""
    if ver is None or ver.is_deleted or ver.is_archived:
        return False
    if ver.review_status != SupervisorDocumentReviewStatus.APPROVED.value:
        return False
    comment = (ver.review_comment or "").strip()
    return comment.startswith(PII_VERIFIED_GENERATED_CV_MARKER)


class AnveshanSupervisorDocument(Base):
    """
    Logical document container owned by a canonical `PhdSupervisor`.

    Singleton per Supervisor for `PROFILE_PHOTO` and `ACADEMIC_CV` (active, non-archived),
    and multi-item categorized vault entries for `VAULT_DOCUMENT`.
    `current_approved_version_id` is updated ONLY upon Manager approval (or direct photo upload)
    so pending/rejected replacements never overwrite or displace approved public content.
    """

    __tablename__ = "anveshan_supervisor_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    latest_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "anveshan_supervisor_document_versions.id",
            ondelete="SET NULL",
            name="fk_anv_sup_doc_latest_ver",
            use_alter=True,
        ),
        nullable=True,
    )
    current_approved_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "anveshan_supervisor_document_versions.id",
            ondelete="SET NULL",
            name="fk_anv_sup_doc_approved_ver",
            use_alter=True,
        ),
        nullable=True,
    )

    is_public_opted_in: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    public_opted_in_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])
    versions: Mapped[List["AnveshanSupervisorDocumentVersion"]] = relationship(
        "AnveshanSupervisorDocumentVersion",
        back_populates="document",
        foreign_keys="AnveshanSupervisorDocumentVersion.document_id",
        order_by="AnveshanSupervisorDocumentVersion.version_number.desc()",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "document_kind IN ('PROFILE_PHOTO', 'ACADEMIC_CV', 'VAULT_DOCUMENT')",
            name="ck_anv_sup_doc_kind",
        ),
        CheckConstraint(
            "(document_kind != 'VAULT_DOCUMENT') OR (is_public_opted_in = false)",
            name="ck_anv_sup_doc_vault_never_public",
        ),
        Index(
            "uq_anv_sup_doc_singleton_kind",
            "supervisor_id",
            "document_kind",
            unique=True,
            postgresql_where=text(
                "document_kind IN ('PROFILE_PHOTO', 'ACADEMIC_CV') AND is_archived = false"
            ),
        ),
        Index(
            "ix_anv_sup_doc_sup_kind_arch",
            "supervisor_id",
            "document_kind",
            "is_archived",
        ),
    )


class AnveshanSupervisorDocumentVersion(Base):
    """Immutable version and review/archival record for Supervisor documents."""

    __tablename__ = "anveshan_supervisor_document_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_supervisor_documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_provider: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    detected_mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)

    review_status: Mapped[str] = mapped_column(
        String(32),
        default="UPLOADED",
        server_default="UPLOADED",
        nullable=False,
    )
    uploaded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    review_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_archived: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    archived_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    archive_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    document: Mapped["AnveshanSupervisorDocument"] = relationship(
        "AnveshanSupervisorDocument",
        back_populates="versions",
        foreign_keys=[document_id],
    )
    supervisor = relationship("PhdSupervisor", foreign_keys=[supervisor_id])

    __table_args__ = (
        UniqueConstraint("document_id", "version_number", name="uq_anv_sup_doc_ver_num"),
        CheckConstraint("file_size_bytes > 0", name="ck_anv_sup_doc_ver_size_pos"),
        CheckConstraint(
            "review_status IN ('UPLOADED', 'SUBMITTED', 'APPROVED', 'REJECTED', "
            "'CORRECTIONS_REQUESTED', 'SUPERSEDED', 'ARCHIVED')",
            name="ck_anv_sup_doc_ver_status",
        ),
        Index(
            "ix_anv_sup_doc_ver_review_queue",
            "review_status",
            "submitted_at",
            postgresql_where=text("is_deleted = false AND is_archived = false"),
        ),
    )
