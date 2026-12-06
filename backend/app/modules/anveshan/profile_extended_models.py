"""
ANVESHAN Extended Supervisor Academic & Research Profile Normalized Models.

Reuses canonical `PhdSupervisor` (`sama_phd_supervisors`), `AnveshanPublicProfile`
(`anveshan_public_profiles`), `AnveshanScopusProfile`, `AnveshanScholarSupervision`,
and `AnveshanSupervisorDocument` without duplicating identity or institutional records.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AnveshanSupervisorProfileDetail(Base):
    """
    1:1 extended academic metadata & visibility flags for a canonical PhdSupervisor.
    Holds Research Areas/Keywords, Academic Links (ORCID/WoS/Google Scholar/manual Scopus ID),
    and Professional Recognitions without mutating Scopus verification or HR identity.
    """

    __tablename__ = "anveshan_supervisor_profile_details"
    __table_args__ = (
        UniqueConstraint("supervisor_id", name="uq_anv_sup_prof_detail_sup_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )

    primary_research_area: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    research_areas_list: Mapped[Optional[List[str]]] = mapped_column(JSONB, nullable=True)
    research_keywords_list: Mapped[Optional[List[str]]] = mapped_column(JSONB, nullable=True)

    orcid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    scopus_author_id_link: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    wos_researcher_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    google_scholar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    vidwan_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    educational_qualifications_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB, nullable=True
    )
    teaching_experience_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB, nullable=True
    )
    administrative_roles_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(
        JSONB, nullable=True
    )

    professional_recognitions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Manager-controlled section visibility flags (default False — never auto-published)
    is_identifiers_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_projects_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_ip_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_awards_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_historical_scholars_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorPublication(Base):
    """Manually entered publications owned by a PhdSupervisor (deduplicated against Scopus)."""

    __tablename__ = "anveshan_supervisor_publications"
    __table_args__ = (
        CheckConstraint(
            "publication_type IN ('JOURNAL', 'BOOK', 'BOOK_CHAPTER', 'CONFERENCE_PAPER')",
            name="ck_anv_sup_pub_type",
        ),
        CheckConstraint(
            "indexing IN ('SCOPUS', 'WEB_OF_SCIENCE', 'UGC_CARE', 'OTHER')",
            name="ck_anv_sup_pub_indexing",
        ),
        Index("ix_anv_sup_pub_supervisor", "supervisor_id"),
        Index("ix_anv_sup_pub_year", "publication_year"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    publication_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[str] = mapped_column(Text, nullable=False)
    venue_name: Mapped[str] = mapped_column(String(500), nullable=False)
    publisher: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    publication_year: Mapped[int] = mapped_column(Integer, nullable=False)
    volume: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    issue: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    page_numbers: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    doi: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    indexing: Mapped[str] = mapped_column(String(32), nullable=False, default="OTHER")
    issn_isbn: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    publication_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorProject(Base):
    """Research Projects & Grants owned by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_projects"
    __table_args__ = (
        CheckConstraint(
            "role IN ('PRINCIPAL_INVESTIGATOR', 'CO_PI', 'COLLABORATOR')",
            name="ck_anv_sup_proj_role",
        ),
        CheckConstraint(
            "status IN ('ONGOING', 'COMPLETED')",
            name="ck_anv_sup_proj_status",
        ),
        Index("ix_anv_sup_proj_supervisor", "supervisor_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    funding_agency: Mapped[str] = mapped_column(String(255), nullable=False)
    sanctioned_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    duration: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ONGOING")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorPatent(Base):
    """Patents owned/invented by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_patents"
    __table_args__ = (Index("ix_anv_sup_patent_supervisor", "supervisor_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    patent_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    inventors: Mapped[str] = mapped_column(Text, nullable=False)
    filing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    grant_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    current_status: Mapped[str] = mapped_column(String(64), nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False, default="India")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorCopyright(Base):
    """Copyrights registered by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_copyrights"
    __table_args__ = (Index("ix_anv_sup_copyright_supervisor", "supervisor_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    registration_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    registration_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorConsultancy(Base):
    """Consultancy projects undertaken by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_consultancies"
    __table_args__ = (Index("ix_anv_sup_consult_supervisor", "supervisor_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    organization: Mapped[str] = mapped_column(String(255), nullable=False)
    supervisor_role: Mapped[str] = mapped_column(String(120), nullable=False)
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    duration: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorHistoricalScholar(Base):
    """
    Self-reported historical/external Ph.D. supervision records for scholars not
    present in canonical VYASA institutional PhD records. Never modifies official
    PhdCandidate or AnveshanScholarSupervision records.
    """

    __tablename__ = "anveshan_supervisor_historical_scholars"
    __table_args__ = (
        CheckConstraint(
            "current_status IN ('CURRENTLY_ENROLLED', 'THESIS_SUBMITTED', 'DEGREE_AWARDED')",
            name="ck_anv_sup_hist_sch_status",
        ),
        Index("ix_anv_sup_hist_sch_supervisor", "supervisor_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    scholar_name: Mapped[str] = mapped_column(String(200), nullable=False)
    registration_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    research_topic: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    supervision_role: Mapped[str] = mapped_column(String(64), nullable=False, default="SUPERVISOR")
    registration_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    thesis_submission_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    degree_award_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    current_status: Mapped[str] = mapped_column(String(32), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorAward(Base):
    """Academic Awards received by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_awards"
    __table_args__ = (Index("ix_anv_sup_award_supervisor", "supervisor_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    award_name: Mapped[str] = mapped_column(String(300), nullable=False)
    awarding_organization: Mapped[str] = mapped_column(String(255), nullable=False)
    award_year: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorFellowship(Base):
    """Academic Fellowships awarded to a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_fellowships"
    __table_args__ = (Index("ix_anv_sup_fellow_supervisor", "supervisor_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    fellowship_name: Mapped[str] = mapped_column(String(300), nullable=False)
    funding_organization: Mapped[str] = mapped_column(String(255), nullable=False)
    award_year: Mapped[int] = mapped_column(Integer, nullable=False)
    duration: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class AnveshanSupervisorMembership(Base):
    """Professional Memberships held by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_memberships"
    __table_args__ = (Index("ix_anv_sup_member_supervisor", "supervisor_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    organization: Mapped[str] = mapped_column(String(255), nullable=False)
    membership_type: Mapped[str] = mapped_column(String(120), nullable=False)
    membership_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    current_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )



class AnveshanGoogleScholarMetricSnapshot(Base):
    """
    Historical point-in-time Google Scholar metrics snapshot for a PhdSupervisor.
    Strictly separated from Scopus metrics (`anveshan_scopus_profiles` / `anveshan_scopus_metric_snapshots`).
    """

    __tablename__ = "anveshan_google_scholar_metric_snapshots"
    __table_args__ = (
        Index("ix_anv_gs_snap_sup_fetched", "supervisor_id", "fetched_at"),
        Index("ix_anv_gs_snap_sup_status", "supervisor_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    google_scholar_user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_url: Mapped[str] = mapped_column(String(500), nullable=False)

    h_index_all: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    h_index_since_2021: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    citations_all: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    citations_since_2021: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    i10_index_all: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    i10_index_since_2021: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    source: Mapped[str] = mapped_column(String(32), nullable=False, default="GOOGLE_SCHOLAR")
    retrieval_method: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confirmed_by_supervisor: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AnveshanSupervisorTalk(Base):
    """Invited Talks & Lectures delivered by a PhdSupervisor."""

    __tablename__ = "anveshan_supervisor_talks"
    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('INVITED_TALK', 'LECTURE')",
            name="ck_anv_sup_talk_entry_type",
        ),
        Index("ix_anv_sup_talk_supervisor", "supervisor_id"),
        Index("ix_anv_sup_talk_sup_date", "supervisor_id", "event_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    youtube_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    organizer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    venue: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
