"""
Strict allow-list Pydantic schemas for ANVESHAN Public Directories, Public Profiles,
Public Repository, and Manager Public Visibility Controls.

Public response schemas intentionally omit ALL private/internal fields (mobile numbers,
private emails, dates of birth, superannuation dates, employee codes, roll numbers,
internal stage histories, verification notes, and unverified Scopus submissions).
"""
from datetime import datetime
import re
from typing import List, Literal, Optional
from app.modules.anveshan.branding import SHODHSETU_NAME_EN, SHODHSETU_NAME_HI
import uuid

from pydantic import BaseModel, Field, field_validator

from app.modules.anveshan.scopus_schemas import (
    PublicGoogleScholarMetricsOut,
    PublicScopusMetricSnapshotOut,
    ScopusYearCountOut,
)


def _clean_text(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


class ManagerPublicSettingsUpdate(BaseModel):
    is_public_visible: Optional[bool] = None
    public_photo_url: Optional[str] = Field(default=None, max_length=500)
    is_photo_public: Optional[bool] = None
    academic_qualifications: Optional[str] = Field(default=None, max_length=2000)
    is_qualifications_public: Optional[bool] = None
    research_interests: Optional[str] = Field(default=None, max_length=2000)
    research_expertise: Optional[str] = Field(default=None, max_length=2000)
    is_interests_public: Optional[bool] = None
    is_co_supervisor_public: Optional[bool] = None
    research_achievements: Optional[str] = Field(default=None, max_length=4000)
    is_achievements_public: Optional[bool] = None
    public_bio: Optional[str] = Field(default=None, max_length=4000)
    review_notes: Optional[str] = Field(default=None, max_length=1000)
    is_identifiers_public: Optional[bool] = None
    is_projects_public: Optional[bool] = None
    is_ip_public: Optional[bool] = None
    is_awards_public: Optional[bool] = None
    is_historical_scholars_public: Optional[bool] = None

    @field_validator(
        "public_photo_url",
        "academic_qualifications",
        "research_interests",
        "research_expertise",
        "research_achievements",
        "public_bio",
        "review_notes",
    )
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_text(v)

    @field_validator("public_photo_url")
    @classmethod
    def _validate_photo_url(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _clean_text(v)
        if cleaned is None:
            return None
        if not re.match(r"^(https?://|/uploads/|/assets/)", cleaned, re.IGNORECASE):
            raise ValueError(
                "Photo URL must begin with http://, https://, /uploads/, or /assets/."
            )
        return cleaned


class ManagerPublicSettingsOut(BaseModel):
    target_type: Literal["SUPERVISOR", "FACULTY_RESEARCHER", "SCHOLAR"]
    target_id: str
    target_name: str
    public_slug: Optional[str] = None
    is_public_visible: bool = False
    public_photo_url: Optional[str] = None
    is_photo_public: bool = False
    academic_qualifications: Optional[str] = None
    is_qualifications_public: bool = False
    research_interests: Optional[str] = None
    research_expertise: Optional[str] = None
    is_interests_public: bool = False
    is_co_supervisor_public: bool = False
    research_achievements: Optional[str] = None
    is_achievements_public: bool = False
    public_bio: Optional[str] = None
    review_notes: Optional[str] = None
    approved_at: Optional[datetime] = None
    is_identifiers_public: bool = True
    is_projects_public: bool = False
    is_ip_public: bool = False
    is_awards_public: bool = False
    is_historical_scholars_public: bool = False


class ManagerGovernanceDocumentSummaryOut(BaseModel):
    has_cv_uploaded: bool = False
    cv_review_status: Optional[str] = None
    cv_latest_version_id: Optional[str] = None
    cv_latest_version_number: Optional[int] = None
    cv_latest_filename: Optional[str] = None
    cv_latest_review_comment: Optional[str] = None
    cv_approved_version_id: Optional[str] = None
    cv_approved_version_number: Optional[int] = None
    cv_is_public_opted_in: bool = False
    cv_is_publicly_accessible: bool = False
    cv_updated_at: Optional[datetime] = None
    vault_total_count: int = 0
    vault_approved_count: int = 0
    vault_categories: List[str] = Field(default_factory=list)


class ManagerSupervisorGovernanceOut(BaseModel):
    settings: ManagerPublicSettingsOut
    faculty_category: Literal["SUPERVISOR", "FACULTY_RESEARCHER"] = "SUPERVISOR"
    designation: Optional[str] = None
    department_or_subject: Optional[str] = None
    research_centre_name: Optional[str] = None
    campus_or_college: Optional[str] = None
    primary_research_area: Optional[str] = None
    research_areas: List[str] = Field(default_factory=list)
    research_keywords: List[str] = Field(default_factory=list)
    scopus_verification_status: str = "NOT_LINKED"
    verified_scopus_id: Optional[str] = None
    is_scopus_public_enabled: bool = False
    orcid: Optional[str] = None
    wos_researcher_id: Optional[str] = None
    google_scholar_url: Optional[str] = None
    vidwan_id: Optional[str] = None
    vidwan_url: Optional[str] = None
    educational_qualifications: List[dict] = Field(default_factory=list)
    teaching_experience: List[dict] = Field(default_factory=list)
    administrative_roles: List[dict] = Field(default_factory=list)
    professional_recognitions: Optional[str] = None
    publications_counts: dict = Field(default_factory=dict)
    supervision_counts: dict = Field(default_factory=dict)
    projects_count: int = 0
    patents_count: int = 0
    copyrights_count: int = 0
    consultancies_count: int = 0
    awards_count: int = 0
    fellowships_count: int = 0
    memberships_count: int = 0
    historical_scholars_count: int = 0
    documents: ManagerGovernanceDocumentSummaryOut = Field(
        default_factory=ManagerGovernanceDocumentSummaryOut
    )
    public_preview: "PublicSupervisorProfileOut"


class PublicAssociatedScholarOut(BaseModel):
    id: str
    slug: str
    full_name: str
    research_area: Optional[str] = None
    research_status: str
    batch: Optional[str] = None
    registration_year: Optional[int] = None
    completion_status: Literal["ONGOING", "COMPLETE"] = "ONGOING"
    completion_year: Optional[int] = None
    is_current: bool = True
    supervision_role: Optional[str] = None


class PublicAssociatedPublicationOut(BaseModel):
    id: str
    source: Literal["SAMIKSHA_CMS", "SCOPUS", "MANUAL"]
    title: str
    source_title: Optional[str] = None
    year: Optional[int] = None
    doi: Optional[str] = None
    external_url: Optional[str] = None
    category: Optional[str] = None
    cited_by_count: Optional[int] = None
    authors_display: Optional[str] = None
    attribution: Optional[str] = None


class PublicResearchCentreOut(BaseModel):
    id: uuid.UUID
    name: str
    centre_code: Optional[str] = None
    centre_type: str
    city_or_campus: Optional[str] = None
    public_supervisors_count: int = 0
    public_scholars_count: int = 0


class PublicSupervisorCardOut(BaseModel):
    id: str
    slug: str
    faculty_category: Literal["SUPERVISOR", "FACULTY_RESEARCHER"] = "SUPERVISOR"
    full_name: str
    photo_url: Optional[str] = None
    designation: Optional[str] = None
    department_or_subject: Optional[str] = None
    subject_ids: List[str] = Field(default_factory=list)
    subject_names: List[str] = Field(default_factory=list)
    campus_or_college: Optional[str] = None
    research_centre_id: Optional[str] = None
    research_centre_name: Optional[str] = None
    academic_qualifications: Optional[str] = None
    research_interests: Optional[str] = None
    research_expertise: Optional[str] = None
    public_achievements: Optional[str] = None
    scopus_verified: bool = False
    verified_scopus_id: Optional[str] = None
    scopus_profile_url: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    public_scholars_count: int = 0
    attribution: Optional[str] = None


class PublicSupervisorProfileOut(PublicSupervisorCardOut):
    public_bio: Optional[str] = None
    primary_research_area: Optional[str] = None
    research_areas: List[str] = Field(default_factory=list)
    research_keywords: List[str] = Field(default_factory=list)
    orcid: Optional[str] = None
    wos_researcher_id: Optional[str] = None
    google_scholar_url: Optional[str] = None
    vidwan_id: Optional[str] = None
    vidwan_url: Optional[str] = None
    educational_qualifications: List[dict] = Field(default_factory=list)
    teaching_experience: List[dict] = Field(default_factory=list)
    administrative_roles: List[dict] = Field(default_factory=list)
    professional_recognitions: Optional[str] = None
    scopus_subject_areas: List[str] = Field(default_factory=list)
    scopus_indexed_publications: Optional[int] = None
    total_all_publications: Optional[int] = None
    last_scopus_sync_at: Optional[datetime] = None
    publications: List[PublicAssociatedPublicationOut] = Field(default_factory=list)
    associated_scholars: List[PublicAssociatedScholarOut] = Field(default_factory=list)
    projects: List[dict] = Field(default_factory=list)
    patents: List[dict] = Field(default_factory=list)
    copyrights: List[dict] = Field(default_factory=list)
    consultancies: List[dict] = Field(default_factory=list)
    awards: List[dict] = Field(default_factory=list)
    fellowships: List[dict] = Field(default_factory=list)
    memberships: List[dict] = Field(default_factory=list)
    talks: List[dict] = Field(default_factory=list)
    historical_scholars: List[dict] = Field(default_factory=list)
    has_public_cv: bool = False
    public_cv_updated_at: Optional[datetime] = None
    yearly_trends: List[ScopusYearCountOut] = Field(default_factory=list)
    citations_entitlement_status: Optional[str] = None
    annual_citations_available: bool = False
    metric_snapshots: List[PublicScopusMetricSnapshotOut] = Field(default_factory=list)
    google_scholar_metrics: Optional[PublicGoogleScholarMetricsOut] = None


class PublicScholarCardOut(BaseModel):
    id: str
    slug: str
    full_name: str
    photo_url: Optional[str] = None
    department: Optional[str] = None
    subject_name: Optional[str] = None
    research_centre_id: Optional[str] = None
    research_centre_name: Optional[str] = None
    campus_or_college: Optional[str] = None
    supervisor_name: Optional[str] = None
    supervisor_public_id: Optional[str] = None
    supervisor_public_slug: Optional[str] = None
    co_supervisor_name: Optional[str] = None
    research_area: Optional[str] = None
    batch: Optional[str] = None
    registration_year: Optional[int] = None
    research_status: str
    award_year: Optional[int] = None
    approved_achievements: Optional[str] = None
    scopus_verified: bool = False
    verified_scopus_id: Optional[str] = None
    scopus_profile_url: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    attribution: Optional[str] = None


class PublicScholarProfileOut(PublicScholarCardOut):
    public_bio: Optional[str] = None
    orcid: Optional[str] = None
    scopus_subject_areas: List[str] = Field(default_factory=list)
    scopus_indexed_publications: Optional[int] = None
    total_all_publications: Optional[int] = None
    last_scopus_sync_at: Optional[datetime] = None
    publications: List[PublicAssociatedPublicationOut] = Field(default_factory=list)
    yearly_trends: List[ScopusYearCountOut] = Field(default_factory=list)
    citations_entitlement_status: Optional[str] = None
    annual_citations_available: bool = False
    metric_snapshots: List[PublicScopusMetricSnapshotOut] = Field(default_factory=list)
    google_scholar_metrics: Optional[PublicGoogleScholarMetricsOut] = None


class PublicResearchHighlightOut(BaseModel):
    id: str
    kind: Literal["SPOTLIGHT", "SUPERVISOR_ACHIEVEMENT", "SCHOLAR_ACHIEVEMENT"]
    title: str
    summary: str
    researcher_name: Optional[str] = None
    researcher_url: Optional[str] = None
    media_url: Optional[str] = None
    source_label: str


class PublicAnveshanOverviewOut(BaseModel):
    title: str = f"{SHODHSETU_NAME_EN} — Research & Knowledge Creation"
    subtitle: str = "Rig Veda Pillar • Chhatrapati Shahu Ji Maharaj University, Kanpur"
    public_supervisors_count: int = 0
    public_faculty_researchers_count: int = 0
    public_scholars_count: int = 0
    active_centres_count: int = 0
    verified_scopus_profiles_count: int = 0
    published_samiksha_count: int = 0
    verified_scopus_publications_count: int = 0
    highlights_count: int = 0


class PublicAnveshanRepositoryOut(BaseModel):
    overview: PublicAnveshanOverviewOut
    supervisors: List[PublicSupervisorCardOut] = Field(default_factory=list)
    faculty_researchers: List[PublicSupervisorCardOut] = Field(default_factory=list)
    scholars: List[PublicScholarCardOut] = Field(default_factory=list)
    research_centres: List[PublicResearchCentreOut] = Field(default_factory=list)
    publications: List[PublicAssociatedPublicationOut] = Field(default_factory=list)
    yearly_trends: List[ScopusYearCountOut] = Field(default_factory=list)
    citations_entitlement_status: Optional[str] = None
    annual_citations_available: bool = False
    scopus_profiles: List[dict] = Field(default_factory=list)
    highlights: List[PublicResearchHighlightOut] = Field(default_factory=list)
    available_subjects: List[str] = Field(default_factory=list)
    available_campuses: List[str] = Field(default_factory=list)
    available_years: List[int] = Field(default_factory=list)
