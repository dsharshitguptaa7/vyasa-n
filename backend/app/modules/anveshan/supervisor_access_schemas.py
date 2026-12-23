"""Pydantic v2 schemas for Supervisor Self-Service Account Activation & Profile Access (Phase 1)."""
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


class SupervisorAccessEnableRequest(BaseModel):
    alternate_email: Optional[EmailStr] = None
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorAccessActionReasonRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Reason must be at least 3 characters.")
        return cleaned


class SupervisorAccessAuditItemOut(BaseModel):
    id: uuid.UUID
    action: str
    actor_user_id: Optional[uuid.UUID] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SupervisorAccessStatusOut(BaseModel):
    supervisor_id: uuid.UUID
    full_name: str
    faculty_category: str
    employee_or_faculty_code: Optional[str] = None
    status: Literal["NOT_PROVISIONED", "PENDING_PASSWORD_CHANGE", "ACTIVE", "SUSPENDED"]
    is_provisioned: bool
    is_active: bool
    must_change_password: bool
    token_version: Optional[int] = None
    linked_user_id: Optional[uuid.UUID] = None
    linked_login_id: Optional[str] = None
    linked_email: Optional[str] = None
    suspended_at: Optional[datetime] = None
    suspension_reason: Optional[str] = None
    recent_activity: List[SupervisorAccessAuditItemOut] = Field(default_factory=list)


class SupervisorCredentialIssuanceOut(BaseModel):
    access_status: SupervisorAccessStatusOut
    login_identifier: str
    temporary_credential: str
    one_time_notice: str = (
        "This one-time activation credential is shown only once and is not stored in plaintext. "
        "Share it securely with the Supervisor; password change is enforced on first login."
    )


class SupervisorSelfAccessStatusOut(BaseModel):
    supervisor_id: uuid.UUID
    full_name: str
    faculty_category: str
    employee_or_faculty_code: Optional[str] = None
    login_id: Optional[str] = None
    linked_email: Optional[str] = None
    status: Literal["ACTIVE", "PENDING_PASSWORD_CHANGE", "SUSPENDED"]
    is_active: bool
    must_change_password: bool
    account_created_at: Optional[datetime] = None


class SupervisorSelfProfileOut(BaseModel):
    supervisor_id: uuid.UUID
    full_name: str
    faculty_category: str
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
    campus_or_college: Optional[str] = None
    affiliation_name: Optional[str] = None
    academic_qualifications: Optional[str] = None
    research_expertise: Optional[str] = None
    research_interests: Optional[str] = None
    effective_superannuation_date: Optional[date] = None
    is_superannuation_overridden: bool = False
    scopus_verification_status: str = "UNLINKED"
    verified_scopus_id: Optional[str] = None
    active_scholars_count: int = 0
    is_active: bool = True
    is_public_visible: bool = False
    upcoming_phases_notice: List[str] = Field(default_factory=list)
