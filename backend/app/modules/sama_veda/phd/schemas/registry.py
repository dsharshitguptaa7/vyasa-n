"""Pydantic v2 schemas for internal Ph.D. Research Centres and Supervisors."""
from datetime import date, datetime
import re
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.timezone import now_ist
from app.modules.sama_veda.phd.models.enums import PhdResearchCentreType

_PHONE_ALLOWED_RE = re.compile(r"^[0-9+\-\s()]+$")


def _strip_optional(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_contact_number(value: Optional[str]) -> Optional[str]:
    cleaned = _strip_optional(value)
    if cleaned is None:
        return None
    if not _PHONE_ALLOWED_RE.match(cleaned):
        raise ValueError("Contact number may only contain digits, spaces, '+', '-', or parentheses.")
    digits = "".join(ch for ch in cleaned if ch.isdigit())
    if len(digits) < 10 or len(digits) > 15:
        raise ValueError("Contact number must contain 10 to 15 digits.")
    return cleaned


def _validate_dob(value: Optional[date]) -> Optional[date]:
    if value is None:
        return None
    today = now_ist().date()
    if value < date(1920, 1, 1) or value > today:
        raise ValueError("Date of birth must be between 1920-01-01 and today.")
    return value


def _validate_superannuation_date(value: Optional[date]) -> Optional[date]:
    if value is None:
        return None
    if value < date(1950, 1, 1) or value > date(2100, 1, 1):
        raise ValueError("Date of superannuation must be between 1950-01-01 and 2100-01-01.")
    return value


class PhdResearchCentreCreate(BaseModel):
    centre_code: Optional[str] = Field(default=None, max_length=40)
    name: str = Field(..., min_length=2, max_length=255)
    centre_type: PhdResearchCentreType = PhdResearchCentreType.UNIVERSITY_DEPARTMENT
    city_or_campus: Optional[str] = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Research centre name must be at least 2 characters.")
        return cleaned

    @field_validator("centre_code", "city_or_campus")
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)


class PhdResearchCentreUpdate(BaseModel):
    centre_code: Optional[str] = Field(default=None, max_length=40)
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    centre_type: Optional[PhdResearchCentreType] = None
    city_or_campus: Optional[str] = Field(default=None, max_length=120)
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Research centre name must be at least 2 characters.")
        return cleaned

    @field_validator("centre_code", "city_or_campus")
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)


class PhdResearchCentreStatusUpdate(BaseModel):
    is_active: bool


class PhdResearchCentreDeleteOut(BaseModel):
    id: uuid.UUID
    name: str
    deleted: bool = True
    message: str


class PhdResearchCentreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    centre_code: Optional[str] = None
    name: str
    centre_type: str
    city_or_campus: Optional[str] = None
    is_active: bool
    supervisor_count: int = 0
    active_supervisor_count: int = 0
    candidate_count: int = 0
    applicant_profile_count: int = 0
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class _SupervisorBaseFields(BaseModel):
    designation: Optional[str] = Field(default=None, max_length=120)
    employee_or_faculty_code: Optional[str] = Field(default=None, max_length=64)
    date_of_birth: Optional[date] = None
    date_of_superannuation: Optional[date] = None
    superannuation_override_reason: Optional[str] = Field(default=None, max_length=1000)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=30)
    subject_id: Optional[uuid.UUID] = None
    subject_ids: Optional[List[uuid.UUID]] = None
    campus_or_college: Optional[str] = Field(default=None, max_length=200)
    research_centre_id: Optional[uuid.UUID] = None
    affiliation_name: Optional[str] = Field(default=None, max_length=255)
    academic_qualifications: Optional[str] = Field(default=None, max_length=2000)
    research_expertise: Optional[str] = Field(default=None, max_length=2000)
    research_interests: Optional[str] = Field(default=None, max_length=2000)
    photo_url: Optional[str] = Field(default=None, max_length=500)

    @field_validator(
        "designation",
        "employee_or_faculty_code",
        "campus_or_college",
        "affiliation_name",
        "superannuation_override_reason",
        "academic_qualifications",
        "research_expertise",
        "research_interests",
    )
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_optional(v)

    @field_validator("photo_url")
    @classmethod
    def _clean_photo_url(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _strip_optional(v)
        if cleaned is None:
            return None
        if not re.match(r"^(https?://|/uploads/|/assets/)", cleaned, re.IGNORECASE):
            raise ValueError("Photo URL must start with http://, https://, /uploads/, or /assets/.")
        return cleaned

    @field_validator("phone")
    @classmethod
    def _clean_phone(cls, v: Optional[str]) -> Optional[str]:
        return _validate_contact_number(v)

    @field_validator("date_of_birth")
    @classmethod
    def _check_dob(cls, v: Optional[date]) -> Optional[date]:
        return _validate_dob(v)

    @field_validator("date_of_superannuation")
    @classmethod
    def _check_superannuation(cls, v: Optional[date]) -> Optional[date]:
        return _validate_superannuation_date(v)

    @model_validator(mode="after")
    def _check_date_order(self):
        if (
            self.date_of_birth is not None
            and self.date_of_superannuation is not None
            and self.date_of_superannuation <= self.date_of_birth
        ):
            raise ValueError("Date of superannuation must be after date of birth.")
        return self


class PhdSupervisorCreate(_SupervisorBaseFields):
    full_name: str = Field(..., min_length=2, max_length=200)
    faculty_category: Literal["SUPERVISOR", "FACULTY_RESEARCHER"] = "SUPERVISOR"

    @field_validator("full_name")
    @classmethod
    def _clean_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Supervisor full name must be at least 2 characters.")
        return cleaned


class PhdSupervisorUpdate(_SupervisorBaseFields):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    faculty_category: Optional[Literal["SUPERVISOR", "FACULTY_RESEARCHER"]] = None
    clear_superannuation_override: Optional[bool] = None
    is_active: Optional[bool] = None

    @field_validator("full_name")
    @classmethod
    def _clean_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Supervisor full name must be at least 2 characters.")
        return cleaned


class SupervisorSubjectItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: Optional[str] = None
    is_active: bool = True
    is_primary: bool = False


class PhdSupervisorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    faculty_category: str = "SUPERVISOR"
    full_name: str
    designation: Optional[str] = None
    employee_or_faculty_code: Optional[str] = None
    date_of_birth: Optional[date] = None
    date_of_superannuation: Optional[date] = None
    calculated_superannuation_date: Optional[date] = None
    effective_superannuation_date: Optional[date] = None
    is_superannuation_overridden: bool = False
    superannuation_override_reason: Optional[str] = None
    superannuation_override_at: Optional[datetime] = None
    superannuation_review_required: bool = False
    email: Optional[str] = None
    phone: Optional[str] = None
    subject_id: Optional[uuid.UUID] = None
    subject_name: Optional[str] = None
    subject_ids: List[uuid.UUID] = Field(default_factory=list)
    subject_names: List[str] = Field(default_factory=list)
    subjects: List[SupervisorSubjectItemOut] = Field(default_factory=list)
    campus_or_college: Optional[str] = None
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name: Optional[str] = None
    research_centre_campus: Optional[str] = None
    affiliation_name: Optional[str] = None
    academic_qualifications: Optional[str] = None
    research_expertise: Optional[str] = None
    research_interests: Optional[str] = None
    photo_url: Optional[str] = None
    candidate_count: int = 0
    is_active: bool
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    @field_validator("faculty_category", mode="before")
    @classmethod
    def _default_faculty_category(cls, v):
        return v or "SUPERVISOR"

    @field_validator("is_superannuation_overridden", "superannuation_review_required", mode="before")
    @classmethod
    def _default_false_flags(cls, v):
        return False if v is None else bool(v)


class PhdResearchCentreDetailOut(PhdResearchCentreOut):
    supervisors: List[PhdSupervisorOut] = Field(default_factory=list)
