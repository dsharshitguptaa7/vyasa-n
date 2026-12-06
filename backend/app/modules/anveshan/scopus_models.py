"""
ANVESHAN Scopus Integration Domain Models.

Stores verified/candidate Scopus Author ID links, immutable linking/reassignment
history, deduplicated Scopus bibliographic publications, historical metric
snapshots, and sync/quota/entitlement logs separately from institutional records.
"""
from datetime import date, datetime
from enum import Enum as PyEnum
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
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ScopusVerificationStatus(str, PyEnum):
    UNLINKED = "UNLINKED"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    CONFLICT = "CONFLICT"


class ScopusSyncStatus(str, PyEnum):
    NEVER_SYNCED = "NEVER_SYNCED"
    QUEUED = "QUEUED"
    SYNCING = "SYNCING"
    SYNCED = "SYNCED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    RATE_LIMITED = "RATE_LIMITED"


class ScopusEntitlementStatus(str, PyEnum):
    UNKNOWN = "UNKNOWN"
    AVAILABLE = "AVAILABLE"
    ENTITLEMENT_RESTRICTED = "ENTITLEMENT_RESTRICTED"


class AnveshanScopusProfile(Base):
    """
    Canonical Scopus Author ID link & cached author-level metrics per researcher/scholar.
    Maintains strict separation between candidate-submitted IDs and Manager-verified IDs.
    """

    __tablename__ = "anveshan_scopus_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    applicant_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    phd_candidate_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_candidates.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )
    supervisor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=True,
        unique=True,
    )

    candidate_submitted_scopus_id: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    candidate_submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    pending_review_scopus_id: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    verified_scopus_id: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        index=True,
    )
    verification_status: Mapped[str] = mapped_column(
        String(32),
        default=ScopusVerificationStatus.UNLINKED.value,
        server_default=ScopusVerificationStatus.UNLINKED.value,
        nullable=False,
        index=True,
    )
    verified_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    verification_notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    possible_mismatch_warning: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    # Scopus-sourced cached metadata (clearly distinct from institutional records)
    scopus_author_eid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    scopus_author_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    scopus_affiliation_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    scopus_affiliation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    scopus_subject_areas: Mapped[Optional[List[str]]] = mapped_column(JSONB, nullable=True)
    scopus_profile_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    orcid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    total_publications: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_citations: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    h_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    citation_count_by_year: Mapped[Optional[Dict[str, int]]] = mapped_column(JSONB, nullable=True)
    metrics_entitlement_status: Mapped[str] = mapped_column(
        String(32),
        default=ScopusEntitlementStatus.UNKNOWN.value,
        server_default=ScopusEntitlementStatus.UNKNOWN.value,
        nullable=False,
    )
    citations_entitlement_status: Mapped[str] = mapped_column(
        String(32),
        default=ScopusEntitlementStatus.UNKNOWN.value,
        server_default=ScopusEntitlementStatus.UNKNOWN.value,
        nullable=False,
    )
    last_entitlement_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    sync_status: Mapped[str] = mapped_column(
        String(32),
        default=ScopusSyncStatus.NEVER_SYNCED.value,
        server_default=ScopusSyncStatus.NEVER_SYNCED.value,
        nullable=False,
        index=True,
    )
    last_sync_attempt_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_successful_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_scheduled_sync_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    last_sync_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    is_public_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL OR supervisor_id IS NOT NULL",
            name="ck_anv_scopus_target_present",
        ),
        Index(
            "uq_anv_scopus_verified_id",
            "verified_scopus_id",
            unique=True,
            postgresql_where=text(
                "verification_status = 'VERIFIED' AND verified_scopus_id IS NOT NULL AND trim(verified_scopus_id) != ''"
            ),
        ),
    )


class AnveshanScopusLinkHistory(Base):
    """Immutable audit trail of Scopus Author ID submissions, verifications, and reassignments."""

    __tablename__ = "anveshan_scopus_link_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scopus_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_scopus_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    action_type: Mapped[str] = mapped_column(String(48), nullable=False)
    previous_scopus_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    new_scopus_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    previous_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    matched_author_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )


class AnveshanScopusPublication(Base):
    """
    Deduplicated bibliographic records retrieved from Scopus APIs.
    Shared via `anveshan_scopus_publication_links` across VYASA co-authors so
    university-wide aggregates never double-count publications or citations.
    """

    __tablename__ = "anveshan_scopus_publications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scopus_eid: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    scopus_pub_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    doi: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    issn: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    publication_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    document_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    cited_by_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    co_authors_json: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(JSONB, nullable=True)
    scopus_link_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    open_access_flag: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    data_source: Mapped[str] = mapped_column(
        String(32), default="SCOPUS", server_default="SCOPUS", nullable=False
    )
    last_synced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index(
            "uq_anv_scopus_pub_eid",
            "scopus_eid",
            unique=True,
            postgresql_where=text("scopus_eid IS NOT NULL AND trim(scopus_eid) != ''"),
        ),
        Index(
            "uq_anv_scopus_pub_doi_norm",
            text("lower(trim(doi))"),
            unique=True,
            postgresql_where=text("doi IS NOT NULL AND trim(doi) != ''"),
        ),
    )


class AnveshanScopusPublicationLink(Base):
    """Links verified Scopus author profiles to deduplicated Scopus publications."""

    __tablename__ = "anveshan_scopus_publication_links"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scopus_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_scopus_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    publication_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_scopus_publications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("scopus_profile_id", "publication_id", name="uq_anv_scopus_pub_link"),
    )


class AnveshanScopusMetricSnapshot(Base):
    """Historical point-in-time author metrics & yearly publication/citation trends."""

    __tablename__ = "anveshan_scopus_metric_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scopus_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_scopus_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scopus_author_id: Mapped[str] = mapped_column(String(50), nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    total_publications: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_citations: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    h_index: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    yearly_publications_json: Mapped[Optional[Dict[str, int]]] = mapped_column(JSONB, nullable=True)
    yearly_citations_json: Mapped[Optional[Dict[str, int]]] = mapped_column(JSONB, nullable=True)
    source_views_used: Mapped[Optional[List[str]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AnveshanScopusSyncLog(Base):
    """Operational sync history, quota headers, retry counts, and entitlement error logs."""

    __tablename__ = "anveshan_scopus_sync_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scopus_profile_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("anveshan_scopus_profiles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    scopus_author_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    trigger_type: Mapped[str] = mapped_column(String(48), nullable=False)
    triggered_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    publications_fetched: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    publications_upserted: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    api_requests_made: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    retries_attempted: Mapped[int] = mapped_column(
        Integer, default=0, server_default=text("0"), nullable=False
    )
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rate_limit_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rate_limit_remaining: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rate_limit_reset_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
