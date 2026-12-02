import enum
import uuid
from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class VcDirectiveStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    ACTION_IN_PROGRESS = "ACTION_IN_PROGRESS"
    TERMINATED = "TERMINATED"


class VcDirectiveCategory(str, enum.Enum):
    GENERAL_DIRECTIVE = "GENERAL_DIRECTIVE"
    REVIEW_REQUEST = "REVIEW_REQUEST"
    POLICY_COMPLIANCE = "POLICY_COMPLIANCE"
    URGENT_CLARIFICATION = "URGENT_CLARIFICATION"
    PERFORMANCE_REVIEW = "PERFORMANCE_REVIEW"


class VcDirectivePriority(str, enum.Enum):
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


class VcDirectiveMessageType(str, enum.Enum):
    DIRECTIVE = "DIRECTIVE"
    MESSAGE = "MESSAGE"
    STATUS_UPDATE = "STATUS_UPDATE"
    SYSTEM_TERMINATION = "SYSTEM_TERMINATION"


class VcDirectiveDeliveryStatus(str, enum.Enum):
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    READ = "READ"


class VcDirectiveConversation(Base):
    """
    Two-way executive directive conversation initiated by the Vice Chancellor
    with any eligible active institutional authority.
    Strictly independent of grievance/application ownership and routing.
    """

    __tablename__ = "vc_directive_conversations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'ACKNOWLEDGED', 'ACTION_IN_PROGRESS', 'TERMINATED')",
            name="ck_vc_dir_conv_status",
        ),
        Index(
            "ix_vc_dir_conv_vc_status_last",
            "vc_user_id",
            "status",
            text("last_message_at DESC"),
        ),
        Index(
            "ix_vc_dir_conv_part_status_last",
            "participant_user_id",
            "status",
            text("last_message_at DESC"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    directive_code: Mapped[str] = mapped_column(
        String(40),
        unique=True,
        nullable=False,
        index=True,
        comment="Sequential institutional directive code e.g. VC/DIR/2026/000001",
    )
    vc_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    participant_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    participant_authority_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_authorities.id", ondelete="SET NULL"),
        nullable=True,
    )
    participant_role_snapshot: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    participant_name_snapshot: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    participant_designation_snapshot: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )
    participant_pillar_snapshot: Mapped[Optional[str]] = mapped_column(
        String(120),
        nullable=True,
    )
    subject: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    directive_category: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=VcDirectiveCategory.GENERAL_DIRECTIVE.value,
        server_default=text("'GENERAL_DIRECTIVE'"),
    )
    priority: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=VcDirectivePriority.NORMAL.value,
        server_default=text("'NORMAL'"),
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VcDirectiveStatus.ACTIVE.value,
        server_default=text("'ACTIVE'"),
        index=True,
    )
    is_terminated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        index=True,
    )
    terminated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    terminated_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    termination_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    last_message_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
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

    vc_user = relationship("User", foreign_keys=[vc_user_id])
    participant_user = relationship("User", foreign_keys=[participant_user_id])
    terminated_by_user = relationship("User", foreign_keys=[terminated_by_user_id])
    messages: Mapped[List["VcDirectiveMessage"]] = relationship(
        "VcDirectiveMessage",
        back_populates="conversation",
        order_by="VcDirectiveMessage.created_at.asc()",
        passive_deletes=True,
    )
    attachments: Mapped[List["VcDirectiveAttachment"]] = relationship(
        "VcDirectiveAttachment",
        back_populates="conversation",
        passive_deletes=True,
    )


class VcDirectiveMessage(Base):
    """Immutable historical message within a VC directive conversation."""

    __tablename__ = "vc_directive_messages"
    __table_args__ = (
        Index(
            "ix_vc_dir_msg_conv_created",
            "conversation_id",
            text("created_at ASC"),
        ),
        Index(
            "ix_vc_dir_msg_unread_conv_sender",
            "conversation_id",
            "sender_user_id",
            "delivery_status",
            "message_type",
            postgresql_where=text("read_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vc_directive_conversations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sender_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sender_role_label: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    sender_name_snapshot: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    message_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    message_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=VcDirectiveMessageType.MESSAGE.value,
        server_default=text("'MESSAGE'"),
    )
    delivery_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=VcDirectiveDeliveryStatus.SENT.value,
        server_default=text("'SENT'"),
    )
    delivered_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    read_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    conversation: Mapped["VcDirectiveConversation"] = relationship(
        "VcDirectiveConversation",
        back_populates="messages",
    )
    sender_user = relationship("User", foreign_keys=[sender_user_id])
    attachments: Mapped[List["VcDirectiveAttachment"]] = relationship(
        "VcDirectiveAttachment",
        back_populates="message",
        passive_deletes=True,
    )


class VcDirectiveAttachment(Base):
    """Immutable attachment linked to a VC directive message stored privately via storage_service."""

    __tablename__ = "vc_directive_attachments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vc_directive_conversations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vc_directive_messages.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    mime_type: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
    )
    file_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    conversation: Mapped["VcDirectiveConversation"] = relationship(
        "VcDirectiveConversation",
        back_populates="attachments",
    )
    message: Mapped["VcDirectiveMessage"] = relationship(
        "VcDirectiveMessage",
        back_populates="attachments",
    )
    uploaded_by_user = relationship("User", foreign_keys=[uploaded_by_user_id])
