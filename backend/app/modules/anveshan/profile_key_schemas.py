"""
Pydantic v2 schemas for Supervisor Profile Secret Key Management,
Public Identity Verification, Limited Editing Session, and Direct 7-Field Profile Update.
"""
from datetime import datetime
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


class SupervisorProfileKeyStatusOut(BaseModel):
    supervisor_id: uuid.UUID
    full_name: str
    employee_or_faculty_code: Optional[str] = None
    is_configured: bool
    key_version: int = 0
    issued_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    last_verified_at: Optional[datetime] = None
    is_locked: bool = False
    locked_until: Optional[datetime] = None


class SupervisorProfileKeyIssuedOut(BaseModel):
    status: SupervisorProfileKeyStatusOut
    secret_key: str
    one_time_notice: str = (
        "This 8-character Secret Key is displayed only once and cannot be retrieved again. "
        "Share it securely with the Supervisor."
    )


class PublicProfileVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_id: str = Field(..., min_length=1, max_length=64)
    secret_key: str = Field(..., min_length=8, max_length=8)

    @field_validator("employee_id")
    @classmethod
    def _clean_emp(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Employee ID is required.")
        return cleaned

    @field_validator("secret_key")
    @classmethod
    def _validate_key(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) != 8 or not cleaned.isalnum() or not cleaned.isascii():
            raise ValueError("Secret Key must be an 8-character alphanumeric code.")
        return cleaned


class PublicProfileOptionItemOut(BaseModel):
    id: uuid.UUID
    name: str
    code: Optional[str] = None
    city_or_campus: Optional[str] = None


class PublicProfileEditStateOut(BaseModel):
    supervisor_id: uuid.UUID
    full_name: str
    designation: Optional[str] = None
    session_expires_at: Optional[datetime] = None
    academic_qualifications: Optional[str] = None
    research_expertise: Optional[str] = None
    research_interests: Optional[str] = None
    public_bio: Optional[str] = None
    research_achievements: Optional[str] = None
    subject_id: Optional[uuid.UUID] = None
    subject_name: Optional[str] = None
    subject_ids: List[uuid.UUID] = Field(default_factory=list)
    subject_names: List[str] = Field(default_factory=list)
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name: Optional[str] = None
    subjects: List[PublicProfileOptionItemOut] = Field(default_factory=list)
    research_centres: List[PublicProfileOptionItemOut] = Field(default_factory=list)


class PublicProfileVerifyOut(BaseModel):
    verified: bool = True
    csrf_token: str
    expires_at: Optional[datetime] = None
    edit_state: PublicProfileEditStateOut


class PublicProfileDirectUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    academic_qualifications: Optional[str] = Field(default=None, max_length=2000)
    research_expertise: Optional[str] = Field(default=None, max_length=2000)
    research_interests: Optional[str] = Field(default=None, max_length=2000)
    public_bio: Optional[str] = Field(default=None, max_length=4000)
    research_achievements: Optional[str] = Field(default=None, max_length=4000)
    subject_id: Optional[uuid.UUID] = None
    subject_ids: Optional[List[uuid.UUID]] = None
    research_centre_id: Optional[uuid.UUID] = None

    @field_validator(
        "academic_qualifications",
        "research_expertise",
        "research_interests",
        "public_bio",
        "research_achievements",
    )
    @classmethod
    def _clean_text_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)
