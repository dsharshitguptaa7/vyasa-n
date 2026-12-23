"""
Normalized internal master registries for Ph.D. Research Centres and Supervisors.
"""
import uuid
from datetime import date, datetime
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.modules.sama_veda.phd.models.enums import PhdResearchCentreType

if TYPE_CHECKING:
    from app.models.user import User
    from app.modules.atharva_veda.nivaran.models.taxonomy import Subject


class PhdResearchCentre(Base):
    """Normalized internal directory of university departments and recognized research centres."""

    __tablename__ = "sama_phd_research_centres"
    __table_args__ = (
        CheckConstraint("length(trim(name)) >= 2", name="ck_sama_phd_rc_name_len"),
        CheckConstraint(
            "centre_type IN ('UNIVERSITY_DEPARTMENT', 'AFFILIATED_COLLEGE_CENTRE', 'OTHER')",
            name="ck_sama_phd_rc_type",
        ),
        Index(
            "uq_sama_phd_rc_name_norm",
            text("lower(trim(name))"),
            "centre_type",
            unique=True,
        ),
        Index(
            "uq_sama_phd_rc_code_norm",
            text("lower(trim(centre_code))"),
            unique=True,
            postgresql_where=text("centre_code IS NOT NULL"),
        ),
        Index("ix_sama_phd_rc_active", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    centre_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    centre_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=PhdResearchCentreType.UNIVERSITY_DEPARTMENT.value,
        server_default=PhdResearchCentreType.UNIVERSITY_DEPARTMENT.value,
    )
    city_or_campus: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    supervisors: Mapped[list["PhdSupervisor"]] = relationship("PhdSupervisor", back_populates="research_centre")


class PhdSupervisor(Base):
    """Normalized internal directory of university faculty researchers & Ph.D. supervisors (decoupled from sama_research_authors)."""

    __tablename__ = "sama_phd_supervisors"
    __table_args__ = (
        CheckConstraint("length(trim(full_name)) >= 2", name="ck_sama_phd_sup_name_len"),
        CheckConstraint(
            "date_of_superannuation IS NULL OR date_of_birth IS NULL OR date_of_superannuation > date_of_birth",
            name="ck_sama_phd_sup_dates_order",
        ),
        CheckConstraint(
            "faculty_category IN ('SUPERVISOR', 'FACULTY_RESEARCHER')",
            name="ck_sama_phd_sup_faculty_category",
        ),
        Index(
            "uq_sama_phd_sup_code_norm",
            text("lower(trim(employee_or_faculty_code))"),
            unique=True,
            postgresql_where=text("employee_or_faculty_code IS NOT NULL"),
        ),
        Index(
            "uq_sama_phd_sup_user_id",
            "user_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index("ix_sama_phd_sup_name", "full_name"),
        Index("ix_sama_phd_sup_centre", "research_centre_id"),
        Index("ix_sama_phd_sup_subject", "subject_id"),
        Index("ix_sama_phd_sup_campus", "campus_or_college"),
        Index("ix_sama_phd_sup_active", "is_active"),
        Index("ix_sama_phd_sup_category", "faculty_category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL", name="fk_sama_phd_sup_user_id"),
        nullable=True,
    )
    faculty_category: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="SUPERVISOR",
        server_default="SUPERVISOR",
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    designation: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    employee_or_faculty_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    date_of_superannuation: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    calculated_superannuation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_superannuation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_superannuation_overridden: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    superannuation_override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    superannuation_override_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    superannuation_override_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    superannuation_review_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    subject_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_subjects.id", ondelete="RESTRICT"),
        nullable=True,
    )
    campus_or_college: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    research_centre_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_research_centres.id", ondelete="RESTRICT"),
        nullable=True,
    )
    affiliation_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    academic_qualifications: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    research_expertise: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    research_interests: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    research_centre: Mapped[Optional["PhdResearchCentre"]] = relationship(
        "PhdResearchCentre", back_populates="supervisors"
    )
    subject: Mapped[Optional["Subject"]] = relationship("Subject", foreign_keys=[subject_id])
    subject_links: Mapped[list["PhdSupervisorSubject"]] = relationship(
        "PhdSupervisorSubject",
        back_populates="supervisor",
        cascade="all, delete-orphan",
        order_by="PhdSupervisorSubject.created_at.asc()",
    )
    subjects: Mapped[list["Subject"]] = relationship(
        "Subject",
        secondary="sama_phd_supervisor_subjects",
        viewonly=True,
        order_by="Subject.name.asc()",
    )
    user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])


class PhdSupervisorSubject(Base):
    """Normalized many-to-many association between Ph.D. Supervisors and NIVARAN Subjects."""

    __tablename__ = "sama_phd_supervisor_subjects"
    __table_args__ = (
        UniqueConstraint("supervisor_id", "subject_id", name="uq_sama_phd_sup_subj_pair"),
        Index("ix_sama_phd_sup_subj_supervisor", "supervisor_id"),
        Index("ix_sama_phd_sup_subj_subject", "subject_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("nivaran_subjects.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    supervisor: Mapped["PhdSupervisor"] = relationship("PhdSupervisor", back_populates="subject_links")
    subject: Mapped["Subject"] = relationship("Subject", foreign_keys=[subject_id])
