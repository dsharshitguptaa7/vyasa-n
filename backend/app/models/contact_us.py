import enum
import uuid
from datetime import datetime
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class EnquiryStatus(str, enum.Enum):
    """Supported status values for public website visitor enquiries."""

    NEW = "NEW"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"


class WebsiteContact(Base):
    """
    Authorized VYASAᴺ official contact persons displayed on the public Contact Us page.
    Managed exclusively through the Sadmin Website Management panel.
    """

    __tablename__ = "website_contacts"
    __table_args__ = (
        Index("ix_website_contacts_active_order", "is_active", "display_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Full name of the official contact person",
    )
    designation: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Official institutional designation/title",
    )
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="Official institutional email address",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        index=True,
        comment="Whether this contact is visible on the public Contact Us page",
    )
    display_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        index=True,
        comment="Ascending sort order for public display",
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

    def __repr__(self) -> str:
        return f"<WebsiteContact id={self.id} name={self.name!r} active={self.is_active}>"


class WebsiteEnquiry(Base):
    """
    Visitor enquiries submitted from the public Contact Us form.
    Accessible only to authorized Sadmin users for triage and resolution.
    """

    __tablename__ = "website_enquiries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('NEW', 'IN_PROGRESS', 'RESOLVED')",
            name="ck_website_enquiries_status",
        ),
        Index("ix_website_enquiries_status_created_at", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Visitor full name",
    )
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="Visitor email address",
    )
    subject: Mapped[str] = mapped_column(
        String(250),
        nullable=False,
        comment="Enquiry subject line",
    )
    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Complete enquiry message body",
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=EnquiryStatus.NEW.value,
        server_default=EnquiryStatus.NEW.value,
        index=True,
        comment="Triage status: NEW, IN_PROGRESS, or RESOLVED",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<WebsiteEnquiry id={self.id} email={self.email!r} status={self.status}>"
