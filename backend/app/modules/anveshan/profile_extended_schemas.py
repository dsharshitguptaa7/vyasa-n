"""
Pydantic v2 schemas for the 9-Section Supervisor Academic & Research Profile Editor
and Public Profile Extended Projection.
"""
from datetime import date, datetime
from decimal import Decimal
import re
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


def _clean_req(v: str, label: str) -> str:
    cleaned = (v or "").strip()
    if not cleaned:
        raise ValueError(f"{label} is required.")
    return cleaned


def _validate_http_url(v: Optional[str], label: str) -> Optional[str]:
    cleaned = _clean_opt(v)
    if cleaned is None:
        return None
    if not re.match(r"^https?://[^\s]+$", cleaned, re.IGNORECASE):
        raise ValueError(f"{label} must be a valid http:// or https:// URL.")
    return cleaned


def _clean_str_list(items: Optional[List[str]], max_item_len: int = 120) -> List[str]:
    if not items:
        return []
    out: List[str] = []
    seen = set()
    for raw in items:
        val = (raw or "").strip()
        if not val:
            continue
        if len(val) > max_item_len:
            raise ValueError(f"Item '{val[:30]}...' exceeds {max_item_len} characters.")
        low = val.lower()
        if low not in seen:
            seen.add(low)
            out.append(val)
    return out


# ---------------------------------------------------------------------------
# Section 1–3 & 9 Scalar Updates
# ---------------------------------------------------------------------------

class EditorBasicProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_id: Optional[uuid.UUID] = None
    research_centre_id: Optional[uuid.UUID] = None


class EditorResearchAreasUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_research_area: Optional[str] = Field(default=None, max_length=255)
    research_areas: List[str] = Field(default_factory=list, max_length=30)
    research_expertise: Optional[str] = Field(default=None, max_length=2000)
    research_interests: Optional[str] = Field(default=None, max_length=2000)
    research_keywords: List[str] = Field(default_factory=list, max_length=50)
    public_bio: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("primary_research_area", "research_expertise", "research_interests", "public_bio")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("research_areas", "research_keywords")
    @classmethod
    def _clean_lists(cls, v: List[str]) -> List[str]:
        return _clean_str_list(v)


class EditorIdentifiersUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orcid: Optional[str] = Field(default=None, max_length=64)
    scopus_author_id: Optional[str] = Field(default=None, max_length=64)
    wos_researcher_id: Optional[str] = Field(default=None, max_length=64)
    google_scholar_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("orcid")
    @classmethod
    def _val_orcid(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _clean_opt(v)
        if cleaned is None:
            return None
        if not re.match(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$", cleaned, re.IGNORECASE):
            raise ValueError("ORCID must follow format 0000-0000-0000-0000.")
        return cleaned.upper()

    @field_validator("scopus_author_id")
    @classmethod
    def _val_scopus(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _clean_opt(v)
        if cleaned is None:
            return None
        if not re.match(r"^\d{5,20}$", cleaned):
            raise ValueError("Scopus Author ID must be a 5–20 digit numeric identifier.")
        return cleaned

    @field_validator("wos_researcher_id")
    @classmethod
    def _val_wos(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _clean_opt(v)
        if cleaned is None:
            return None
        if not re.match(r"^[A-Z0-9-]{4,32}$", cleaned, re.IGNORECASE):
            raise ValueError("Web of Science ResearcherID must be alphanumeric (e.g. AAB-1234-2020).")
        return cleaned.upper()

    @field_validator("google_scholar_url")
    @classmethod
    def _val_gscholar(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _validate_http_url(v, "Google Scholar Profile URL")
        if cleaned and "scholar.google." not in cleaned.lower():
            raise ValueError("Google Scholar Profile URL must be a scholar.google.* URL.")
        return cleaned


class EditorAchievementsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    research_achievements: Optional[str] = Field(default=None, max_length=4000)
    professional_recognitions: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("research_achievements", "professional_recognitions")
    @classmethod
    def _clean_text(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


# ---------------------------------------------------------------------------
# Section 4: Publications
# ---------------------------------------------------------------------------

PublicationTypeLit = Literal["JOURNAL", "BOOK", "BOOK_CHAPTER", "CONFERENCE_PAPER"]
PublicationIndexingLit = Literal["SCOPUS", "WEB_OF_SCIENCE", "UGC_CARE", "OTHER"]


class SupervisorPublicationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_type: PublicationTypeLit
    title: str = Field(..., min_length=2, max_length=1000)
    authors: str = Field(..., min_length=2, max_length=2000)
    venue_name: str = Field(..., min_length=2, max_length=500)
    publisher: Optional[str] = Field(default=None, max_length=255)
    publication_year: int = Field(..., ge=1950, le=2100)
    volume: Optional[str] = Field(default=None, max_length=64)
    issue: Optional[str] = Field(default=None, max_length=64)
    page_numbers: Optional[str] = Field(default=None, max_length=64)
    doi: Optional[str] = Field(default=None, max_length=255)
    indexing: PublicationIndexingLit = "OTHER"
    issn_isbn: Optional[str] = Field(default=None, max_length=64)
    publication_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator("title", "authors", "venue_name")
    @classmethod
    def _req_fields(cls, v: str) -> str:
        return _clean_req(v, "Publication field")

    @field_validator("publisher", "volume", "issue", "page_numbers", "doi", "issn_isbn")
    @classmethod
    def _opt_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("publication_url")
    @classmethod
    def _val_url(cls, v: Optional[str]) -> Optional[str]:
        return _validate_http_url(v, "Publication URL")


class SupervisorPublicationOut(BaseModel):
    id: str
    source: Literal["MANUAL", "SCOPUS", "SAMIKSHA_CMS"]
    is_verified: bool
    is_editable: bool
    publication_type: str
    title: str
    authors: Optional[str] = None
    venue_name: Optional[str] = None
    publisher: Optional[str] = None
    publication_year: Optional[int] = None
    volume: Optional[str] = None
    issue: Optional[str] = None
    page_numbers: Optional[str] = None
    doi: Optional[str] = None
    indexing: Optional[str] = None
    issn_isbn: Optional[str] = None
    publication_url: Optional[str] = None
    cited_by_count: Optional[int] = None


# ---------------------------------------------------------------------------
# Section 5: Research Projects & Grants
# ---------------------------------------------------------------------------

ProjectRoleLit = Literal["PRINCIPAL_INVESTIGATOR", "CO_PI", "COLLABORATOR"]
ProjectStatusLit = Literal["ONGOING", "COMPLETED"]


class SupervisorProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=500)
    role: ProjectRoleLit
    funding_agency: str = Field(..., min_length=2, max_length=255)
    sanctioned_amount: Optional[Decimal] = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=2, max_length=10)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    duration: Optional[str] = Field(default=None, max_length=120)
    status: ProjectStatusLit = "ONGOING"
    description: Optional[str] = Field(default=None, max_length=3000)

    @field_validator("title", "funding_agency", "currency")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Project field")

    @field_validator("duration", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorProjectOut(BaseModel):
    id: uuid.UUID
    title: str
    role: str
    funding_agency: str
    sanctioned_amount: Optional[Decimal] = None
    currency: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    duration: Optional[str] = None
    status: str
    description: Optional[str] = None


# ---------------------------------------------------------------------------
# Section 6: Patents, Copyrights & Consultancy
# ---------------------------------------------------------------------------

class SupervisorPatentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=500)
    patent_number: Optional[str] = Field(default=None, max_length=120)
    inventors: str = Field(..., min_length=2, max_length=2000)
    filing_date: Optional[date] = None
    grant_date: Optional[date] = None
    current_status: str = Field(..., min_length=2, max_length=64)
    country: str = Field(default="India", min_length=2, max_length=120)

    @field_validator("title", "inventors", "current_status", "country")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Patent field")

    @field_validator("patent_number")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorPatentOut(BaseModel):
    id: uuid.UUID
    title: str
    patent_number: Optional[str] = None
    inventors: str
    filing_date: Optional[date] = None
    grant_date: Optional[date] = None
    current_status: str
    country: str


class SupervisorCopyrightIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=500)
    registration_number: Optional[str] = Field(default=None, max_length=120)
    registration_date: Optional[date] = None
    category: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=3000)

    @field_validator("title", "category")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Copyright field")

    @field_validator("registration_number", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorCopyrightOut(BaseModel):
    id: uuid.UUID
    title: str
    registration_number: Optional[str] = None
    registration_date: Optional[date] = None
    category: str
    description: Optional[str] = None


class SupervisorConsultancyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=500)
    organization: str = Field(..., min_length=2, max_length=255)
    supervisor_role: str = Field(..., min_length=2, max_length=120)
    amount: Optional[Decimal] = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=2, max_length=10)
    duration: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=3000)

    @field_validator("title", "organization", "supervisor_role", "currency")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Consultancy field")

    @field_validator("duration", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorConsultancyOut(BaseModel):
    id: uuid.UUID
    title: str
    organization: str
    supervisor_role: str
    amount: Optional[Decimal] = None
    currency: str
    duration: Optional[str] = None
    description: Optional[str] = None


# ---------------------------------------------------------------------------
# Section 7: Ph.D. Scholars & Historical Supervision
# ---------------------------------------------------------------------------

ScholarStatusGroupLit = Literal["CURRENTLY_ENROLLED", "THESIS_SUBMITTED", "DEGREE_AWARDED"]


SupervisionRoleLit = Literal["SUPERVISOR", "CO_SUPERVISOR"]


class SupervisorHistoricalScholarIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scholar_name: str = Field(..., min_length=2, max_length=200)
    registration_number: Optional[str] = Field(default=None, max_length=100)
    department: Optional[str] = Field(default=None, max_length=200)
    research_topic: Optional[str] = Field(default=None, max_length=2000)
    supervision_role: SupervisionRoleLit = Field(default="SUPERVISOR")
    registration_date: Optional[date] = None
    thesis_submission_date: Optional[date] = None
    degree_award_date: Optional[date] = None
    current_status: ScholarStatusGroupLit

    @field_validator("scholar_name")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Scholar field")

    @field_validator("registration_number", "department", "research_topic")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorScholarLinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scholar_key: str = Field(..., min_length=4, max_length=80)
    supervision_role: SupervisionRoleLit = Field(default="SUPERVISOR")
    assigned_from: Optional[date] = None
    change_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("scholar_key")
    @classmethod
    def _clean_key(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not (cleaned.startswith("ap:") or cleaned.startswith("cand:")):
            raise ValueError("Invalid canonical scholar identifier.")
        return cleaned

    @field_validator("change_reason")
    @classmethod
    def _clean_reason(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class EditorCanonicalScholarSearchItemOut(BaseModel):
    scholar_key: str
    applicant_profile_id: Optional[str] = None
    phd_candidate_id: Optional[str] = None
    scholar_name: str
    registration_number: Optional[str] = None
    department: Optional[str] = None
    research_centre_name: Optional[str] = None
    current_status: str
    research_topic: Optional[str] = None
    existing_primary_supervisor_name: Optional[str] = None
    already_linked_roles: List[SupervisionRoleLit] = []


class SupervisorScholarItemOut(BaseModel):
    id: str
    supervision_id: Optional[str] = None
    source: Literal["INSTITUTIONAL_CANONICAL", "HISTORICAL_SELF_REPORTED"]
    is_editable: bool
    is_current: bool = True
    scholar_name: str
    registration_number: Optional[str] = None
    department: Optional[str] = None
    research_topic: Optional[str] = None
    supervision_role: str
    registration_date: Optional[date] = None
    thesis_submission_date: Optional[date] = None
    degree_award_date: Optional[date] = None
    current_status: str
    status_group: ScholarStatusGroupLit


# ---------------------------------------------------------------------------
# Section 8: Awards, Fellowships & Professional Memberships
# ---------------------------------------------------------------------------

class SupervisorAwardIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    award_name: str = Field(..., min_length=2, max_length=300)
    awarding_organization: str = Field(..., min_length=2, max_length=255)
    award_year: int = Field(..., ge=1950, le=2100)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("award_name", "awarding_organization")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Award field")

    @field_validator("description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorAwardOut(BaseModel):
    id: uuid.UUID
    award_name: str
    awarding_organization: str
    award_year: int
    description: Optional[str] = None


class SupervisorFellowshipIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fellowship_name: str = Field(..., min_length=2, max_length=300)
    funding_organization: str = Field(..., min_length=2, max_length=255)
    award_year: int = Field(..., ge=1950, le=2100)
    duration: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("fellowship_name", "funding_organization")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Fellowship field")

    @field_validator("duration", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorFellowshipOut(BaseModel):
    id: uuid.UUID
    fellowship_name: str
    funding_organization: str
    award_year: int
    duration: Optional[str] = None
    description: Optional[str] = None


class SupervisorMembershipIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization: str = Field(..., min_length=2, max_length=255)
    membership_type: str = Field(..., min_length=2, max_length=120)
    membership_id: Optional[str] = Field(default=None, max_length=120)
    start_date: Optional[date] = None
    expiry_date: Optional[date] = None
    current_status: str = Field(default="ACTIVE", min_length=2, max_length=32)

    @field_validator("organization", "membership_type", "current_status")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Membership field")

    @field_validator("membership_id")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorMembershipOut(BaseModel):
    id: uuid.UUID
    organization: str
    membership_type: str
    membership_id: Optional[str] = None
    start_date: Optional[date] = None
    expiry_date: Optional[date] = None
    current_status: str


# ---------------------------------------------------------------------------
# Full 9-Section Workspace Aggregate Response
# ---------------------------------------------------------------------------

class EditorOptionItemOut(BaseModel):
    id: uuid.UUID
    name: str
    code: Optional[str] = None
    city_or_campus: Optional[str] = None


class SupervisorFullEditorWorkspaceOut(BaseModel):
    supervisor_id: uuid.UUID
    session_expires_at: Optional[datetime] = None

    # Section 1: Basic Profile & Personal Details
    full_name: str
    employee_or_faculty_code: Optional[str] = None
    designation: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    subject_id: Optional[uuid.UUID] = None
    subject_name: Optional[str] = None
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name: Optional[str] = None
    has_photo: bool = False
    is_photo_public: bool = False
    photo_preview_url: Optional[str] = None
    subjects: List[EditorOptionItemOut] = Field(default_factory=list)
    research_centres: List[EditorOptionItemOut] = Field(default_factory=list)

    # Section 2: Research Areas & Specialization
    primary_research_area: Optional[str] = None
    research_areas: List[str] = Field(default_factory=list)
    academic_qualifications: Optional[str] = None
    research_expertise: Optional[str] = None
    research_interests: Optional[str] = None
    research_keywords: List[str] = Field(default_factory=list)
    public_bio: Optional[str] = None

    # Section 3: Researcher Identifiers & Academic Links
    orcid: Optional[str] = None
    scopus_author_id: Optional[str] = None
    verified_scopus_id: Optional[str] = None
    scopus_verification_status: str = "UNLINKED"
    wos_researcher_id: Optional[str] = None
    google_scholar_url: Optional[str] = None

    # Section 4: Publications
    publications: List[SupervisorPublicationOut] = Field(default_factory=list)

    # Section 5: Research Projects & Grants
    projects: List[SupervisorProjectOut] = Field(default_factory=list)

    # Section 6: Patents, Copyrights & Consultancy
    patents: List[SupervisorPatentOut] = Field(default_factory=list)
    copyrights: List[SupervisorCopyrightOut] = Field(default_factory=list)
    consultancies: List[SupervisorConsultancyOut] = Field(default_factory=list)

    # Section 7: Ph.D. Scholars & Supervision
    scholars: List[SupervisorScholarItemOut] = Field(default_factory=list)

    # Section 8: Awards, Fellowships & Professional Memberships
    awards: List[SupervisorAwardOut] = Field(default_factory=list)
    fellowships: List[SupervisorFellowshipOut] = Field(default_factory=list)
    memberships: List[SupervisorMembershipOut] = Field(default_factory=list)

    # Section 9: Academic Achievements & CV
    research_achievements: Optional[str] = None
    professional_recognitions: Optional[str] = None
    has_cv: bool = False
    cv_filename: Optional[str] = None
    cv_version_number: Optional[int] = None
    cv_review_status: Optional[str] = None
    cv_review_comment: Optional[str] = None
    cv_is_public_opted_in: bool = False
    cv_has_approved_version: bool = False
    cv_is_publicly_accessible: bool = False
    cv_last_updated_at: Optional[datetime] = None

    # Visibility Governance Flags (Read-only summary for Supervisor awareness)
    is_public_visible: bool = False
    is_qualifications_public: bool = False
    is_interests_public: bool = False
    is_achievements_public: bool = False
    is_identifiers_public: bool = True
    is_projects_public: bool = False
    is_ip_public: bool = False
    is_awards_public: bool = False
    is_historical_scholars_public: bool = False
