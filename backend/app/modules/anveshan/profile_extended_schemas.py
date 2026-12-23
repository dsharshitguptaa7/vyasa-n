"""
Pydantic v2 schemas for the 9-Section Supervisor Academic & Research Profile Editor
and Public Profile Extended Projection.
"""
from datetime import date, datetime
from decimal import Decimal
import re
from typing import List, Literal, Optional
import uuid

from urllib.parse import parse_qs, urlparse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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

def build_vidwan_url(vidwan_id: Optional[str]) -> Optional[str]:
    cleaned = _clean_opt(vidwan_id)
    if not cleaned or not re.match(r"^\d{4,15}$", cleaned):
        return None
    return f"https://vidwan.inflibnet.ac.in/profile/{cleaned}"


class EducationalQualificationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = Field(default=None, max_length=64)
    degree: str = Field(..., min_length=1, max_length=200)
    specialization: Optional[str] = Field(default=None, max_length=255)
    institution: str = Field(..., min_length=1, max_length=255)
    passing_year: int = Field(..., ge=1950, le=2100)
    details: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("degree", "institution")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Qualification field")

    @field_validator("id", "specialization", "details")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class TeachingExperienceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = Field(default=None, max_length=64)
    institution: str = Field(..., min_length=1, max_length=255)
    designation: str = Field(..., min_length=1, max_length=200)
    department: Optional[str] = Field(default=None, max_length=200)
    start_year: int = Field(..., ge=1950, le=2100)
    end_year: Optional[int] = Field(default=None, ge=1950, le=2100)
    is_current: bool = False
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("institution", "designation")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Teaching experience field")

    @field_validator("id", "department", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @model_validator(mode="after")
    def _check_years(self) -> "TeachingExperienceItem":
        if self.is_current:
            self.end_year = None
        elif self.end_year is not None and self.end_year < self.start_year:
            raise ValueError("End Year cannot be earlier than Start Year.")
        return self


class AdministrativeRoleItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Optional[str] = Field(default=None, max_length=64)
    role: str = Field(..., min_length=1, max_length=200)
    institution: str = Field(..., min_length=1, max_length=255)
    start_year: int = Field(..., ge=1950, le=2100)
    end_year: Optional[int] = Field(default=None, ge=1950, le=2100)
    is_current: bool = False
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("role", "institution")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Administrative role field")

    @field_validator("id", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @model_validator(mode="after")
    def _check_years(self) -> "AdministrativeRoleItem":
        if self.is_current:
            self.end_year = None
        elif self.end_year is not None and self.end_year < self.start_year:
            raise ValueError("End Year cannot be earlier than Start Year.")
        return self


class EditorBasicProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_id: Optional[uuid.UUID] = None
    subject_ids: Optional[List[uuid.UUID]] = None
    research_centre_id: Optional[uuid.UUID] = None
    educational_qualifications: Optional[List[EducationalQualificationItem]] = Field(
        default=None, max_length=40
    )
    teaching_experience: Optional[List[TeachingExperienceItem]] = Field(
        default=None, max_length=40
    )
    administrative_roles: Optional[List[AdministrativeRoleItem]] = Field(
        default=None, max_length=40
    )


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
    vidwan_id: Optional[str] = Field(default=None, max_length=64)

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

    @field_validator("vidwan_id")
    @classmethod
    def _val_vidwan(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _clean_opt(v)
        if cleaned is None:
            return None
        m = re.match(
            r"^https?://vidwan\.inflibnet\.ac\.in/profile/(\d{4,15})/?$",
            cleaned,
            re.IGNORECASE,
        )
        if m:
            return m.group(1)
        if not re.match(r"^\d{4,15}$", cleaned):
            raise ValueError(
                "VIDWAN ID must be a 4–15 digit numeric identifier (or official vidwan.inflibnet.ac.in/profile/{id} URL)."
            )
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


CompletionStatusLit = Literal["ONGOING", "COMPLETE"]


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
    current_status: Optional[ScholarStatusGroupLit] = None
    completion_status: Optional[CompletionStatusLit] = None
    completion_year: Optional[int] = Field(default=None, ge=1950, le=2100)

    @field_validator("scholar_name")
    @classmethod
    def _req(cls, v: str) -> str:
        return _clean_req(v, "Scholar field")

    @field_validator("registration_number", "department", "research_topic")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @model_validator(mode="after")
    def _sync_completion_status(self) -> "SupervisorHistoricalScholarIn":
        if self.completion_status is None:
            if self.current_status == "DEGREE_AWARDED":
                self.completion_status = "COMPLETE"
            else:
                self.completion_status = "ONGOING"
        if self.current_status is None:
            self.current_status = (
                "DEGREE_AWARDED" if self.completion_status == "COMPLETE" else "CURRENTLY_ENROLLED"
            )
        if self.completion_status == "ONGOING":
            self.completion_year = None
        return self


class SupervisorScholarCompletionUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    completion_status: CompletionStatusLit
    completion_year: Optional[int] = Field(default=None, ge=1950, le=2100)

    @model_validator(mode="after")
    def _clear_year_if_ongoing(self) -> "SupervisorScholarCompletionUpdateIn":
        if self.completion_status == "ONGOING":
            self.completion_year = None
        return self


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
    batch: Optional[str] = None
    registration_date: Optional[date] = None
    thesis_submission_date: Optional[date] = None
    degree_award_date: Optional[date] = None
    completion_year: Optional[int] = None
    current_status: str
    status_group: ScholarStatusGroupLit
    completion_status: CompletionStatusLit = "ONGOING"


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
# Section 10: Invited Talks & Lectures + YouTube URL Normalization
# ---------------------------------------------------------------------------

TalkEntryTypeLit = Literal["INVITED_TALK", "LECTURE"]
_YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


def extract_youtube_video_id(url: Optional[str]) -> Optional[str]:
    """
    Extract a validated 11-character YouTube video ID from supported URL formats:
    - youtube.com/watch?v=VIDEO_ID
    - youtu.be/VIDEO_ID
    - youtube.com/embed/VIDEO_ID
    - youtube.com/shorts/VIDEO_ID
    Returns None if url is empty or not a supported YouTube URL.
    """
    cleaned = _clean_opt(url)
    if cleaned is None:
        return None
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None

    if parsed.scheme.lower() not in {"http", "https"}:
        return None
    host = (parsed.hostname or "").lower()
    if host not in _YOUTUBE_ALLOWED_HOSTS:
        return None

    path_parts = [p for p in (parsed.path or "").split("/") if p]
    video_id: Optional[str] = None

    if host == "youtu.be":
        if len(path_parts) == 1:
            video_id = path_parts[0]
    else:
        if len(path_parts) == 1 and path_parts[0] == "watch":
            qs = parse_qs(parsed.query)
            v_vals = qs.get("v") or []
            if len(v_vals) == 1:
                video_id = v_vals[0]
        elif len(path_parts) == 2 and path_parts[0] in {"embed", "shorts"}:
            video_id = path_parts[1]

    if video_id and _YOUTUBE_VIDEO_ID_RE.match(video_id):
        return video_id
    return None


def normalize_youtube_url(url: Optional[str]) -> Optional[str]:
    """Validate and normalize supported YouTube URLs to canonical watch format."""
    cleaned = _clean_opt(url)
    if cleaned is None:
        return None
    video_id = extract_youtube_video_id(cleaned)
    if not video_id:
        raise ValueError(
            "YouTube URL must be a valid youtube.com/watch?v=..., youtu.be/..., "
            "youtube.com/embed/..., or youtube.com/shorts/... URL."
        )
    return f"https://www.youtube.com/watch?v={video_id}"


class SupervisorTalkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry_type: TalkEntryTypeLit
    title: str = Field(..., min_length=2, max_length=500)
    event_date: date
    youtube_url: Optional[str] = Field(default=None, max_length=500)
    organizer: Optional[str] = Field(default=None, max_length=255)
    venue: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def _req_title(cls, v: str) -> str:
        return _clean_req(v, "Title / Topic")

    @field_validator("youtube_url")
    @classmethod
    def _val_youtube(cls, v: Optional[str]) -> Optional[str]:
        return normalize_youtube_url(v)

    @field_validator("organizer", "venue", "description")
    @classmethod
    def _opt(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorTalkOut(BaseModel):
    id: uuid.UUID
    entry_type: TalkEntryTypeLit
    title: str
    event_date: date
    youtube_url: Optional[str] = None
    youtube_video_id: Optional[str] = None
    organizer: Optional[str] = None
    venue: Optional[str] = None
    description: Optional[str] = None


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
    subject_ids: List[uuid.UUID] = Field(default_factory=list)
    subject_names: List[str] = Field(default_factory=list)
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name: Optional[str] = None
    has_photo: bool = False
    is_photo_public: bool = False
    photo_preview_url: Optional[str] = None
    subjects: List[EditorOptionItemOut] = Field(default_factory=list)
    research_centres: List[EditorOptionItemOut] = Field(default_factory=list)
    educational_qualifications: List[EducationalQualificationItem] = Field(default_factory=list)
    teaching_experience: List[TeachingExperienceItem] = Field(default_factory=list)
    administrative_roles: List[AdministrativeRoleItem] = Field(default_factory=list)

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
    vidwan_id: Optional[str] = None
    vidwan_url: Optional[str] = None
    google_scholar_metrics: Optional["GoogleScholarMetricsOut"] = None
    google_scholar_latest_attempt: Optional["GoogleScholarMetricsOut"] = None
    google_scholar_history: List["GoogleScholarMetricsOut"] = Field(default_factory=list)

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

    # Section 10: Invited Talks & Lectures
    talks: List[SupervisorTalkOut] = Field(default_factory=list)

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


class GoogleScholarFetchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_scholar_url: str = Field(..., min_length=10, max_length=500)

    @field_validator("google_scholar_url")
    @classmethod
    def _clean_url(cls, v: str) -> str:
        return _clean_req(v, "Google Scholar Profile URL")


class GoogleScholarSaveMetricsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    google_scholar_url: str = Field(..., min_length=10, max_length=500)
    h_index_all: Optional[int] = Field(default=None, ge=0, le=500)
    h_index_since_2021: Optional[int] = Field(default=None, ge=0, le=500)
    citations_all: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    citations_since_2021: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    i10_index_all: Optional[int] = Field(default=None, ge=0, le=50000)
    i10_index_since_2021: Optional[int] = Field(default=None, ge=0, le=50000)
    retrieval_method: Literal["AUTOMATICALLY_FETCHED", "SELF_REPORTED"] = "SELF_REPORTED"
    confirmed_by_supervisor: bool = False

    @field_validator("google_scholar_url")
    @classmethod
    def _clean_url(cls, v: str) -> str:
        return _clean_req(v, "Google Scholar Profile URL")

    @model_validator(mode="after")
    def _check_confirmation_and_values(self) -> "GoogleScholarSaveMetricsRequest":
        if not self.confirmed_by_supervisor:
            raise ValueError(
                "Please confirm that the Google Scholar metrics have been verified against your profile."
            )
        if all(
            v is None
            for v in (
                self.h_index_all,
                self.h_index_since_2021,
                self.citations_all,
                self.citations_since_2021,
                self.i10_index_all,
                self.i10_index_since_2021,
            )
        ):
            raise ValueError("Provide at least one Google Scholar metric value to save.")
        return self


class GoogleScholarMetricsOut(BaseModel):
    id: uuid.UUID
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
    status: str
    error_message: Optional[str] = None
    confirmed_by_supervisor: bool = True
    fetched_at: datetime


class GoogleScholarFetchPreviewOut(BaseModel):
    status: Literal["SUCCESS", "PROVIDER_UNAVAILABLE", "ACCESS_RESTRICTED", "FAILED"]
    retrieval_method: Literal["AUTOMATICALLY_FETCHED", "SELF_REPORTED"]
    manual_fallback_required: bool = False
    message: str
    google_scholar_user_id: str
    canonical_profile_url: str
    h_index_all: Optional[int] = None
    h_index_since_2021: Optional[int] = None
    citations_all: Optional[int] = None
    citations_since_2021: Optional[int] = None
    i10_index_all: Optional[int] = None
    i10_index_since_2021: Optional[int] = None
    source: str = "GOOGLE_SCHOLAR"
    fetched_at: datetime
