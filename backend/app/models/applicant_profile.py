import uuid
from datetime import date, datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class ApplicantProfile(Base):
    __tablename__ = "applicant_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=True,
    )
    phd_registration_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=True,
    )
    university_roll_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        index=True,
        nullable=True,
    )
    department: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )
    subject_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )
    subject_name: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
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
    research_centre_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_research_centres.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    campus_or_college: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
    )
    co_supervisor_name: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
    )
    batch: Mapped[Optional[str]] = mapped_column(
        String(60),
        nullable=True,
    )
    registration_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
    )
    research_area: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    research_status: Mapped[Optional[str]] = mapped_column(
        String(32),
        nullable=True,
        index=True,
    )
    award_or_completion_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
    )
    manual_full_name: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
    )
    manual_email: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    manual_contact_number: Mapped[Optional[str]] = mapped_column(
        String(30),
        nullable=True,
    )
    research_title: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    profile_photo_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    user: Mapped[Optional["User"]] = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="applicant_profile",
    )
    research_centre = relationship(
        "PhdResearchCentre",
        foreign_keys=[research_centre_id],
    )

    __table_args__ = (
        CheckConstraint(
            "research_status IS NULL OR research_status IN "
            "('REGISTERED','COURSEWORK','IN_PROGRESS','THESIS_SUBMITTED','AWARDED','COMPLETED','DISCONTINUED')",
            name="ck_app_prof_research_status",
        ),
        CheckConstraint(
            "award_or_completion_date IS NULL OR registration_date IS NULL OR award_or_completion_date >= registration_date",
            name="ck_app_prof_dates_order",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<ApplicantProfile(id={self.id}, user_id={self.user_id}, "
            f"phd_registration_number='{self.phd_registration_number}', subject_name='{self.subject_name}')>"
        )
