"""Pydantic schemas for ANVESHAN Scopus Author linking, sync, public profiles, and analytics."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


class CandidateScopusSubmitRequest(BaseModel):
    scopus_author_id: str = Field(..., min_length=8, max_length=20)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("scopus_author_id", "notes")
    @classmethod
    def _clean(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class ManagerScopusLinkRequest(BaseModel):
    scopus_author_id: str = Field(..., min_length=8, max_length=20)
    verify_immediately: bool = False
    is_public_enabled: bool = False
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("scopus_author_id", "notes")
    @classmethod
    def _clean(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class ManagerScopusVerifyRequest(BaseModel):
    approve: bool = True
    is_public_enabled: bool = True
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("notes")
    @classmethod
    def _clean(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class ManagerScopusUnlinkRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def _clean(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class ScopusPreviewPublicationOut(BaseModel):
    title: str
    source_title: Optional[str] = None
    publication_year: Optional[int] = None
    cited_by_count: int = 0
    doi: Optional[str] = None
    scopus_eid: Optional[str] = None


class ScopusAuthorPreviewOut(BaseModel):
    scopus_author_id: str
    lookup_performed: bool
    lookup_status: str
    scopus_author_name: Optional[str] = None
    scopus_affiliation_name: Optional[str] = None
    scopus_subject_areas: List[str] = Field(default_factory=list)
    scopus_profile_url: Optional[str] = None
    orcid: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    metrics_entitlement_status: str = "UNKNOWN"
    author_retrieval_entitlement_status: str = "UNKNOWN"
    publication_derived_metrics: bool = False
    http_status: Optional[int] = None
    elsevier_error_code: Optional[str] = None
    elsevier_error_message: Optional[str] = None
    entitlement_note: Optional[str] = None
    possible_mismatch_warning: Optional[str] = None
    duplicate_conflict_scholar_id: Optional[str] = None
    duplicate_conflict_scholar_name: Optional[str] = None
    duplicate_is_same_person: bool = False
    duplicate_conflict_role: Optional[str] = None
    recent_publications: List[ScopusPreviewPublicationOut] = Field(default_factory=list)
    co_authors: List[str] = Field(default_factory=list)


class ScopusLinkHistoryOut(BaseModel):
    id: uuid.UUID
    action_type: str
    previous_scopus_id: Optional[str] = None
    new_scopus_id: Optional[str] = None
    previous_status: Optional[str] = None
    new_status: Optional[str] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    matched_author_snapshot: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScopusPublicationOut(BaseModel):
    id: uuid.UUID
    scopus_eid: Optional[str] = None
    scopus_pub_id: Optional[str] = None
    doi: Optional[str] = None
    title: str
    source_title: Optional[str] = None
    issn: Optional[str] = None
    publication_date: Optional[date] = None
    publication_year: Optional[int] = None
    document_type: Optional[str] = None
    cited_by_count: int = 0
    co_authors: List[Dict[str, Any]] = Field(default_factory=list)
    scopus_link_url: Optional[str] = None
    open_access_flag: Optional[bool] = None
    data_source: str = "SCOPUS"


class ScopusYearCountOut(BaseModel):
    year: int
    publications: int = 0
    citations: Optional[int] = None


class ScopusMetricSnapshotOut(BaseModel):
    id: uuid.UUID
    snapshot_date: date
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    yearly_publications_json: Optional[Dict[str, int]] = None
    yearly_citations_json: Optional[Dict[str, int]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ScopusSyncLogOut(BaseModel):
    id: uuid.UUID
    scopus_profile_id: Optional[uuid.UUID] = None
    scopus_author_id: Optional[str] = None
    trigger_type: str
    status: str
    publications_fetched: int = 0
    publications_upserted: int = 0
    api_requests_made: int = 0
    retries_attempted: int = 0
    http_status: Optional[int] = None
    rate_limit_limit: Optional[int] = None
    rate_limit_remaining: Optional[int] = None
    rate_limit_reset_at: Optional[datetime] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    started_at: datetime
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ScholarScopusSummaryOut(BaseModel):
    profile_id: Optional[uuid.UUID] = None
    verification_status: str = "UNLINKED"
    candidate_submitted_scopus_id: Optional[str] = None
    candidate_submitted_at: Optional[datetime] = None
    pending_review_scopus_id: Optional[str] = None
    verified_scopus_id: Optional[str] = None
    verified_at: Optional[datetime] = None
    verification_notes: Optional[str] = None
    possible_mismatch_warning: Optional[str] = None
    scopus_author_name: Optional[str] = None
    scopus_affiliation_name: Optional[str] = None
    scopus_subject_areas: List[str] = Field(default_factory=list)
    scopus_profile_url: Optional[str] = None
    orcid: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    metrics_entitlement_status: str = "UNKNOWN"
    citations_entitlement_status: str = "UNKNOWN"
    last_entitlement_note: Optional[str] = None
    sync_status: str = "NEVER_SYNCED"
    last_sync_attempt_at: Optional[datetime] = None
    last_successful_sync_at: Optional[datetime] = None
    next_scheduled_sync_at: Optional[datetime] = None
    last_sync_error: Optional[str] = None
    is_public_enabled: bool = True
    is_public_visible: bool = False
    data_source: str = "SCOPUS"
    attribution: str = "Source: Scopus (Elsevier)"


class ScholarScopusDetailOut(ScholarScopusSummaryOut):
    scholar_id: str
    scholar_name: str
    target_type: str = "SCHOLAR"
    supervisor_id: Optional[str] = None
    shared_with_supervisor: bool = False
    shared_with_scholar: bool = False
    publications: List[ScopusPublicationOut] = Field(default_factory=list)
    yearly_trends: List[ScopusYearCountOut] = Field(default_factory=list)
    link_history: List[ScopusLinkHistoryOut] = Field(default_factory=list)
    metric_snapshots: List[ScopusMetricSnapshotOut] = Field(default_factory=list)
    sync_logs: List[ScopusSyncLogOut] = Field(default_factory=list)


class PublicResearcherSummaryOut(BaseModel):
    scholar_id: str
    full_name: str
    directory_role: str = "SCHOLAR"
    supervisor_id: Optional[str] = None
    designation: Optional[str] = None
    department: Optional[str] = None
    subject_name: Optional[str] = None
    research_centre_name: Optional[str] = None
    campus_or_college: Optional[str] = None
    research_area: Optional[str] = None
    research_status: str
    supervisor_name: Optional[str] = None
    scopus_author_id: str
    scopus_profile_url: Optional[str] = None
    orcid: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    last_successful_sync_at: Optional[datetime] = None
    data_source: str = "SCOPUS"
    attribution: str = "Source: Scopus (Elsevier)"


class PublicScopusMetricSnapshotOut(BaseModel):
    snapshot_date: date
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None


class PublicGoogleScholarMetricsOut(BaseModel):
    google_scholar_user_id: str
    profile_url: str
    h_index_all: Optional[int] = None
    h_index_since_2021: Optional[int] = None
    citations_all: Optional[int] = None
    citations_since_2021: Optional[int] = None
    i10_index_all: Optional[int] = None
    i10_index_since_2021: Optional[int] = None
    source: str = "GOOGLE_SCHOLAR"
    retrieval_method: str
    fetched_at: datetime


class PublicResearcherProfileOut(PublicResearcherSummaryOut):
    scopus_indexed_publications: Optional[int] = None
    total_all_publications: Optional[int] = None
    scopus_subject_areas: List[str] = Field(default_factory=list)
    scopus_affiliation_name: Optional[str] = None
    metrics_entitlement_status: str = "UNKNOWN"
    citations_entitlement_status: str = "UNKNOWN"
    annual_citations_available: bool = False
    publications: List[ScopusPublicationOut] = Field(default_factory=list)
    yearly_trends: List[ScopusYearCountOut] = Field(default_factory=list)
    metric_snapshots: List[PublicScopusMetricSnapshotOut] = Field(default_factory=list)
    google_scholar_metrics: Optional[PublicGoogleScholarMetricsOut] = None


class ScopusResearcherMetricRowOut(BaseModel):
    scholar_id: str
    scholar_name: str
    directory_role: str = "RESEARCH_SCHOLAR"
    scopus_author_id: str
    subject_name: Optional[str] = None
    research_centre_name: Optional[str] = None
    supervisor_name: Optional[str] = None
    total_publications: int = 0
    total_citations: int = 0
    h_index: Optional[int] = None
    last_successful_sync_at: Optional[datetime] = None


class ScopusHIndexBucketOut(BaseModel):
    bucket: str
    count: int = 0


class ScopusSupervisorOutputRowOut(BaseModel):
    supervisor_id: uuid.UUID
    supervisor_name: str
    designation: Optional[str] = None
    research_centre_name: Optional[str] = None
    verified_scholars_count: int = 0
    distinct_publications: int = 0
    distinct_citations: int = 0


class ScopusCentreOutputRowOut(BaseModel):
    research_centre_id: uuid.UUID
    research_centre_name: str
    centre_code: Optional[str] = None
    campus_or_college: Optional[str] = None
    verified_scholars_count: int = 0
    distinct_publications: int = 0
    distinct_citations: int = 0


class AnveshanScopusAnalyticsOut(BaseModel):
    data_source: str = "SCOPUS"
    attribution: str = "Source: Scopus (Elsevier)"
    verified_researchers: int = 0
    shared_profiles_count: int = 0
    pending_verification_researchers: int = 0
    synced_researchers: int = 0
    unique_publications: int = 0
    aggregate_citations: int = 0
    last_university_sync_at: Optional[datetime] = None
    year_trends: List[ScopusYearCountOut] = Field(default_factory=list)
    h_index_distribution: List[ScopusHIndexBucketOut] = Field(default_factory=list)
    researcher_metrics: List[ScopusResearcherMetricRowOut] = Field(default_factory=list)
    supervisor_outputs: List[ScopusSupervisorOutputRowOut] = Field(default_factory=list)
    centre_outputs: List[ScopusCentreOutputRowOut] = Field(default_factory=list)
    note: str = (
        "University-wide counts deduplicate co-authored Scopus publications by EID/DOI so "
        "no publication or citation total is double-counted. No synthetic researcher rankings are computed."
    )
