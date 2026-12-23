"""
Pydantic request and response schemas for ANVESHAN Research Scholars Directory
and enriched Supervisor / Research Centre Directory integrations.
"""
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.anveshan.models import ScholarResearchStatus
from app.modules.sama_veda.phd.schemas.registry import (
    PhdResearchCentreDetailOut,
    PhdResearchCentreOut,
    PhdSupervisorOut,
)


def _strip_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class SupervisionHistoryItemOut(BaseModel):
    id: uuid.UUID
    supervisor_id: uuid.UUID
    supervisor_name: str
    supervisor_designation: Optional[str] = None
    supervisor_code: Optional[str] = None
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name: Optional[str] = None
    supervision_role: Optional[str] = None
    is_current: bool
    assigned_from: date
    ended_at: Optional[date] = None
    change_reason: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ResearchScholarItemOut(BaseModel):
    scholar_id: str
    user_id: Optional[uuid.UUID] = None
    applicant_profile_id: Optional[uuid.UUID] = None
    phd_candidate_id: Optional[uuid.UUID] = None
    student_record_id: Optional[uuid.UUID] = None
    record_source: Literal["APPLICANT_PROFILE", "LINKED", "PHD_TRACKING", "MANUAL"]
    scholar_name: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    registration_number: Optional[str] = None
    university_roll_number: Optional[str] = None
    email: Optional[str] = None
    contact_number: Optional[str] = None
    subject_id: Optional[uuid.UUID] = None
    subject_name: Optional[str] = None
    department: Optional[str] = None
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name: Optional[str] = None
    research_centre_code: Optional[str] = None
    campus_or_college: Optional[str] = None
    supervisor_id: Optional[uuid.UUID] = None
    supervisor_name: Optional[str] = None
    supervisor_designation: Optional[str] = None
    co_supervisor_name: Optional[str] = None
    batch: Optional[str] = None
    registration_date: Optional[date] = None
    registration_year: Optional[int] = None
    research_title: Optional[str] = None
    research_area: Optional[str] = None
    profile_photo_url: Optional[str] = None
    research_status: str
    award_or_completion_date: Optional[date] = None
    is_active: bool = True
    account_status: str
    phd_case_code: Optional[str] = None
    phd_workflow_stage: Optional[str] = None
    research_mode: Optional[str] = None
    scopus_verification_status: str = "UNLINKED"
    verified_scopus_id: Optional[str] = None
    pending_review_scopus_id: Optional[str] = None
    is_public_visible: bool = False
    public_slug: Optional[str] = None


class ResearchScholarDetailOut(ResearchScholarItemOut):
    supervisor_email: Optional[str] = None
    supervisor_code: Optional[str] = None
    supervisor_assigned_from: Optional[date] = None
    supervision_history: List[SupervisionHistoryItemOut] = Field(default_factory=list)
    student_record_number: Optional[str] = None
    total_grievances: int = 0
    open_grievances: int = 0


class ResearchScholarSummaryOut(BaseModel):
    total_scholars: int = 0
    active_research_scholars: int = 0
    inactive_research_scholars: int = 0
    pending_incomplete_records: int = 0
    excluded_closed_phd_candidates: int = 0
    currently_registered: int = 0
    completed_awarded: int = 0
    with_supervisor: int = 0
    without_supervisor: int = 0
    discontinued: int = 0


class ResearchScholarPaginatedOut(BaseModel):
    items: List[ResearchScholarItemOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    summary: ResearchScholarSummaryOut
    available_years: List[int] = Field(default_factory=list)
    available_campuses: List[str] = Field(default_factory=list)


class ResearchScholarUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    contact_number: Optional[str] = Field(default=None, max_length=30)
    registration_number: Optional[str] = Field(default=None, max_length=100)
    university_roll_number: Optional[str] = Field(default=None, max_length=100)
    department: Optional[str] = Field(default=None, max_length=255)
    subject_id: Optional[uuid.UUID] = None
    research_centre_id: Optional[uuid.UUID] = None
    campus_or_college: Optional[str] = Field(default=None, max_length=200)
    co_supervisor_name: Optional[str] = Field(default=None, max_length=200)
    batch: Optional[str] = Field(default=None, max_length=60)
    registration_date: Optional[date] = None
    research_title: Optional[str] = Field(default=None, max_length=2000)
    research_area: Optional[str] = Field(default=None, max_length=2000)
    profile_photo_url: Optional[str] = Field(default=None, max_length=500)
    research_status: Optional[ScholarResearchStatus] = None
    award_or_completion_date: Optional[date] = None
    is_active: Optional[bool] = None
    edit_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator(
        "full_name",
        "email",
        "contact_number",
        "registration_number",
        "university_roll_number",
        "department",
        "campus_or_college",
        "co_supervisor_name",
        "batch",
        "research_title",
        "research_area",
        "profile_photo_url",
        "edit_reason",
    )
    @classmethod
    def _clean_strings(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)

    @model_validator(mode="after")
    def _validate_dates(self):
        if (
            self.registration_date is not None
            and self.award_or_completion_date is not None
            and self.award_or_completion_date < self.registration_date
        ):
            raise ValueError("Award or completion date cannot be earlier than registration date.")
        return self


class ResearchScholarCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    registration_number: Optional[str] = Field(default=None, max_length=100)
    university_roll_number: Optional[str] = Field(default=None, max_length=100)
    email: Optional[str] = Field(default=None, max_length=255)
    contact_number: Optional[str] = Field(default=None, max_length=30)
    department: Optional[str] = Field(default=None, max_length=255)
    subject_id: Optional[uuid.UUID] = None
    research_centre_id: Optional[uuid.UUID] = None
    campus_or_college: Optional[str] = Field(default=None, max_length=200)
    supervisor_id: Optional[uuid.UUID] = None
    co_supervisor_name: Optional[str] = Field(default=None, max_length=200)
    batch: Optional[str] = Field(default=None, max_length=60)
    registration_date: Optional[date] = None
    research_title: Optional[str] = Field(default=None, max_length=2000)
    research_area: Optional[str] = Field(default=None, max_length=2000)
    profile_photo_url: Optional[str] = Field(default=None, max_length=500)
    research_status: ScholarResearchStatus = ScholarResearchStatus.REGISTERED
    award_or_completion_date: Optional[date] = None
    scopus_author_id: Optional[str] = Field(default=None, max_length=20)
    verify_scopus_immediately: bool = False
    is_public_enabled: bool = False

    @field_validator(
        "full_name",
        "registration_number",
        "university_roll_number",
        "email",
        "contact_number",
        "department",
        "campus_or_college",
        "co_supervisor_name",
        "batch",
        "research_title",
        "research_area",
        "profile_photo_url",
        "scopus_author_id",
    )
    @classmethod
    def _clean_fields(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)

    @model_validator(mode="after")
    def _validate_dates(self):
        if (
            self.registration_date is not None
            and self.award_or_completion_date is not None
            and self.award_or_completion_date < self.registration_date
        ):
            raise ValueError("Award or completion date cannot be earlier than registration date.")
        return self


class EndScholarSupervisionRequest(BaseModel):
    ended_at: Optional[date] = None
    change_reason: str = Field(..., min_length=3, max_length=500)
    research_status: Optional[ScholarResearchStatus] = None

    @field_validator("change_reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("A clear reason (at least 3 characters) is required when ending supervision.")
        return cleaned


class AssignScholarSupervisorRequest(BaseModel):
    supervisor_id: uuid.UUID
    assigned_from: Optional[date] = None
    change_reason: Optional[str] = Field(default=None, max_length=500)
    co_supervisor_name: Optional[str] = Field(default=None, max_length=200)

    @field_validator("change_reason", "co_supervisor_name")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)


class SupervisorScholarMetricsOut(BaseModel):
    currently_guided: int = 0
    previously_guided: int = 0
    completed_awarded: int = 0
    total_scholars: int = 0


class SupervisorScholarItemOut(BaseModel):
    scholar_id: str
    scholar_name: str
    registration_number: Optional[str] = None
    subject_name: Optional[str] = None
    research_centre_name: Optional[str] = None
    research_status: str
    assigned_from: Optional[date] = None
    ended_at: Optional[date] = None
    change_reason: Optional[str] = None
    award_or_completion_date: Optional[date] = None
    co_supervisor_name: Optional[str] = None


class AnveshanSupervisorOut(PhdSupervisorOut):
    scholar_metrics: SupervisorScholarMetricsOut = Field(default_factory=SupervisorScholarMetricsOut)
    scopus_verification_status: Optional[str] = None
    verified_scopus_id: Optional[str] = None
    pending_scopus_id: Optional[str] = None
    scopus_h_index: Optional[int] = None
    scopus_total_publications: Optional[int] = None
    scopus_total_citations: Optional[int] = None
    scopus_shared_with_scholar: bool = False
    is_public_visible: bool = False
    public_slug: Optional[str] = None


class AnveshanSupervisorDetailOut(AnveshanSupervisorOut):
    currently_guided_scholars: List[SupervisorScholarItemOut] = Field(default_factory=list)
    previously_guided_scholars: List[SupervisorScholarItemOut] = Field(default_factory=list)
    completed_scholars: List[SupervisorScholarItemOut] = Field(default_factory=list)


class ResearchCentreScholarMetricsOut(BaseModel):
    total_scholars: int = 0
    currently_registered: int = 0
    completed_scholars: int = 0
    associated_supervisors: int = 0


class ResearchCentreScholarItemOut(BaseModel):
    scholar_id: str
    scholar_name: str
    registration_number: Optional[str] = None
    subject_name: Optional[str] = None
    supervisor_name: Optional[str] = None
    research_status: str
    registration_year: Optional[int] = None
    award_or_completion_date: Optional[date] = None


class AnveshanResearchCentreOut(PhdResearchCentreOut):
    scholar_metrics: ResearchCentreScholarMetricsOut = Field(default_factory=ResearchCentreScholarMetricsOut)


class AnveshanResearchCentreDetailOut(PhdResearchCentreDetailOut):
    scholar_metrics: ResearchCentreScholarMetricsOut = Field(default_factory=ResearchCentreScholarMetricsOut)
    scholars: List[ResearchCentreScholarItemOut] = Field(default_factory=list)


class SuperannuationOverrideRequest(BaseModel):
    override_date: date
    reason: str = Field(..., min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Override reason must be at least 3 characters.")
        return cleaned


class SuperannuationHistoryItemOut(BaseModel):
    id: uuid.UUID
    event_type: str
    previous_dob: Optional[date] = None
    new_dob: Optional[date] = None
    previous_calculated_date: Optional[date] = None
    new_calculated_date: Optional[date] = None
    previous_effective_date: Optional[date] = None
    new_effective_date: date
    reason: str
    changed_by_user_id: Optional[uuid.UUID] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UnifiedResearcherItemOut(BaseModel):
    category: Literal["SCHOLAR", "SUPERVISOR", "FACULTY_RESEARCHER"]
    entity_id: str
    full_name: str
    institutional_id: Optional[str] = None
    record_source: Optional[Literal["APPLICANT_PROFILE", "LINKED", "PHD_TRACKING", "MANUAL"]] = None
    designation_or_status: Optional[str] = None
    department_or_subject: Optional[str] = None
    subject_ids: List[str] = Field(default_factory=list)
    subject_names: List[str] = Field(default_factory=list)
    research_centre_id: Optional[str] = None
    research_centre_name: Optional[str] = None
    campus_or_college: Optional[str] = None
    research_area_or_topic: Optional[str] = None
    supervisor_name: Optional[str] = None
    active_scholars_count: int = 0
    scopus_verification_status: str = "UNLINKED"
    verified_scopus_id: Optional[str] = None
    pending_scopus_id: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    is_active: bool = True
    is_public_visible: bool = False
    has_public_profile: Optional[bool] = None
    public_visibility_status: Optional[Literal["PUBLIC", "PRIVATE", "NOT_CONFIGURED"]] = None
    missing_public_fields: List[str] = Field(default_factory=list)
    public_slug: Optional[str] = None
    superannuation_review_required: bool = False
    effective_superannuation_date: Optional[date] = None
    photo_url: Optional[str] = None
    updated_at: Optional[datetime] = None


class UnifiedRepositoryCountsOut(BaseModel):
    total_researchers: int = 0
    total_research_scholars: int = 0
    active_research_scholars: int = 0
    inactive_research_scholars: int = 0
    pending_incomplete_records: int = 0
    excluded_closed_phd_candidates: int = 0
    total_supervisors: int = 0
    total_faculty_researchers: int = 0
    active_researchers: int = 0
    verified_scopus_profiles: int = 0


class UnifiedResearcherPaginatedOut(BaseModel):
    items: List[UnifiedResearcherItemOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    summary: UnifiedRepositoryCountsOut
    available_departments: List[str] = Field(default_factory=list)
    available_designations: List[str] = Field(default_factory=list)
    available_research_areas: List[str] = Field(default_factory=list)


class ResearcherRepositoryAnalyticsOut(BaseModel):
    total_researchers: int = 0
    total_research_scholars: int = 0
    active_research_scholars: int = 0
    inactive_research_scholars: int = 0
    pending_incomplete_records: int = 0
    excluded_closed_phd_candidates: int = 0
    total_supervisors: int = 0
    total_faculty_researchers: int = 0
    active_researchers: int = 0
    inactive_researchers: int = 0
    verified_scopus_profiles: int = 0
    pending_scopus_verifications: int = 0
    public_profiles_enabled: int = 0
    deduplicated_publications_count: int = 0
    deduplicated_citations_count: int = 0
    by_department: List[Dict[str, Any]] = Field(default_factory=list)
    by_research_centre: List[Dict[str, Any]] = Field(default_factory=list)
    superannuation_review_alerts: int = 0


class ResearcherProfileFullOut(BaseModel):
    category: Literal["SCHOLAR", "SUPERVISOR", "FACULTY_RESEARCHER"]
    entity_id: str
    full_name: str
    is_active: bool = True
    overview: Dict[str, Any]
    institutional_info: Dict[str, Any]
    research_interests_expertise: Dict[str, Any]
    scopus_profile: Optional[Dict[str, Any]] = None
    publications: List[Dict[str, Any]] = Field(default_factory=list)
    research_metrics: Dict[str, Any] = Field(default_factory=dict)
    supervision: Dict[str, Any] = Field(default_factory=dict)
    verification_visibility: Dict[str, Any] = Field(default_factory=dict)
    activity_sync_history: List[Dict[str, Any]] = Field(default_factory=list)
