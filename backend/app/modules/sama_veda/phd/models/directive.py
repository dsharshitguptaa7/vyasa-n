"""
Formal candidate-linked Dean <-> Assistant Dean administrative directives models.
"""
import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.modules.sama_veda.phd.models.enums import PhdDirectivePriority, PhdDirectiveStatus


class PhdDirective(Base):
    """Formal Dean -> Assistant Dean administrative directive scoped to a Ph.D. candidate."""

    __tablename__ = "sama_phd_directives"
    __table_args__ = (
        CheckConstraint("priority IN ('NORMAL', 'HIGH', 'URGENT')", name="ck_sama_phd_dir_priority"),
        CheckConstraint("status IN ('OPEN', 'RESPONDED', 'UNDER_REVIEW', 'CLOSED')", name="ck_sama_phd_dir_status"),
        UniqueConstraint("candidate_id", "id", name="uq_sama_phd_dir_cand_id"),
        Index("ix_sama_phd_dir_cand_status", "candidate_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    directive_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    subject_title: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=PhdDirectivePriority.NORMAL.value,
        server_default=PhdDirectivePriority.NORMAL.value,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PhdDirectiveStatus.OPEN.value,
        server_default=PhdDirectiveStatus.OPEN.value,
    )
    initiated_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    initiated_by_authority_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    initiated_by_name_snapshot: Mapped[str] = mapped_column(String(180), nullable=False)
    target_authority_id_snapshot: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=True,
    )
    target_name_snapshot: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    closure_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    messages: Mapped[List["PhdDirectiveMessage"]] = relationship(
        "PhdDirectiveMessage",
        back_populates="directive",
        foreign_keys="PhdDirectiveMessage.directive_id",
        order_by="PhdDirectiveMessage.sequence_no.asc()",
    )


class PhdDirectiveMessage(Base):
    """Immutable ordered message or formal response inside a Ph.D. directive."""

    __tablename__ = "sama_phd_directive_messages"
    __table_args__ = (
        CheckConstraint("sequence_no >= 1", name="ck_sama_phd_dir_msg_seq_pos"),
        CheckConstraint(
            "message_type IN ('DIRECTIVE_ISSUED','ASSISTANT_DEAN_RESPONSE','DEAN_FOLLOWUP','DIRECTIVE_CLOSED')",
            name="ck_sama_phd_dir_msg_type",
        ),
        CheckConstraint("sender_role_snapshot IN ('DEAN', 'ASSISTANT_DEAN')", name="ck_sama_phd_dir_msg_role"),
        UniqueConstraint("directive_id", "sequence_no", name="uq_sama_phd_dir_msg_seq"),
        ForeignKeyConstraint(
            ["candidate_id", "directive_id"],
            ["sama_phd_directives.candidate_id", "sama_phd_directives.id"],
            name="fk_sama_phd_dir_msg_directive",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "attachment_document_id"],
            ["sama_phd_documents.candidate_id", "sama_phd_documents.id"],
            name="fk_sama_phd_dir_msg_attachment",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="RESTRICT"),
        nullable=False,
    )
    directive_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    message_type: Mapped[str] = mapped_column(String(40), nullable=False)
    sender_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sender_authority_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sender_role_snapshot: Mapped[str] = mapped_column(String(40), nullable=False)
    sender_name_snapshot: Mapped[str] = mapped_column(String(180), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_document_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    directive: Mapped["PhdDirective"] = relationship(
        "PhdDirective", back_populates="messages", foreign_keys=[directive_id]
    )
