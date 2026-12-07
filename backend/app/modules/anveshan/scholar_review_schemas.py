"""
Pydantic Schemas for SHODHSETU Scholar Reviews, Consent Audit, and Connection Requests.

Reuses YouTube URL validation & normalization from `profile_extended_schemas.py`.
"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.anveshan.profile_extended_schemas import (
    _clean_opt,
    _clean_req,
    normalize_youtube_url,
)

ReviewTypeLit = Literal["WRITTEN", "VIDEO"]
ConsentStatusLit = Literal["NOT_REQUESTED", "PENDING", "APPROVED", "DECLINED", "WITHDRAWN"]
VisibilityStatusLit = Literal["DRAFT", "PUBLISHED", "UNPUBLISHED"]
ConsentAuditActionLit = Literal[
    "CONSENT_REQUESTED", "CONSENT_APPROVED", "CONSENT_DECLINED", "CONSENT_WITHDRAWN"
]
ConnectionStatusLit = Literal["PENDING", "ACCEPTED", "DECLINED"]


class SupervisorScholarReviewCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_type: ReviewTypeLit
    title: str = Field(..., min_length=2, max_length=300)
    content: Optional[str] = Field(default=None, max_length=5000)
    youtube_url: Optional[str] = Field(default=None, max_length=500)
    scholar_applicant_profile_id: Optional[uuid.UUID] = None
    scholar_phd_candidate_id: Optional[uuid.UUID] = None

    @field_validator("title")
    @classmethod
    def _val_title(cls, v: str) -> str:
        return _clean_req(v, "Review Title")

    @field_validator("content")
    @classmethod
    def _val_content(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("youtube_url")
    @classmethod
    def _val_youtube(cls, v: Optional[str]) -> Optional[str]:
        return normalize_youtube_url(v)

    @model_validator(mode="after")
    def _validate_by_type(self):
        if self.review_type == "WRITTEN":
            if not self.content or len(self.content.strip()) < 10:
                raise ValueError("Written reviews require at least 10 characters of review content.")
            if self.youtube_url is not None:
                raise ValueError("Written reviews cannot include a YouTube URL.")
        elif self.review_type == "VIDEO":
            if not self.youtube_url:
                raise ValueError("Video testimonials require a valid YouTube URL.")
        return self


class SupervisorScholarReviewUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=2, max_length=300)
    content: Optional[str] = Field(default=None, max_length=5000)
    youtube_url: Optional[str] = Field(default=None, max_length=500)
    scholar_applicant_profile_id: Optional[uuid.UUID] = None
    scholar_phd_candidate_id: Optional[uuid.UUID] = None

    @field_validator("title")
    @classmethod
    def _val_title(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _clean_req(v, "Review Title")

    @field_validator("content")
    @classmethod
    def _val_content(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @field_validator("youtube_url")
    @classmethod
    def _val_youtube(cls, v: Optional[str]) -> Optional[str]:
        return normalize_youtube_url(v)


class ReviewConsentActionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def _val_notes(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class ScholarReviewConsentAuditOut(BaseModel):
    id: uuid.UUID
    review_id: uuid.UUID
    action: ConsentAuditActionLit
    previous_consent_status: Optional[ConsentStatusLit] = None
    new_consent_status: ConsentStatusLit
    actor_user_id: Optional[uuid.UUID] = None
    actor_role: Literal["SUPERVISOR", "SCHOLAR"]
    notes: Optional[str] = None
    created_at: datetime


class SupervisorScholarReviewOut(BaseModel):
    id: uuid.UUID
    supervisor_id: uuid.UUID
    review_type: ReviewTypeLit
    title: str
    content: Optional[str] = None
    youtube_url: Optional[str] = None
    youtube_video_id: Optional[str] = None
    scholar_applicant_profile_id: Optional[uuid.UUID] = None
    scholar_phd_candidate_id: Optional[uuid.UUID] = None
    scholar_display_name: Optional[str] = None
    scholar_verified_association: bool = False
    consent_status: ConsentStatusLit
    visibility_status: VisibilityStatusLit
    consent_requested_at: Optional[datetime] = None
    consent_responded_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class ScholarConsentRequestOut(BaseModel):
    review_id: uuid.UUID
    supervisor_id: uuid.UUID
    supervisor_name: str
    supervisor_designation: Optional[str] = None
    review_type: ReviewTypeLit
    title: str
    content: Optional[str] = None
    youtube_url: Optional[str] = None
    youtube_video_id: Optional[str] = None
    consent_status: ConsentStatusLit
    visibility_status: VisibilityStatusLit
    consent_requested_at: Optional[datetime] = None
    consent_responded_at: Optional[datetime] = None
    audit_history: List[ScholarReviewConsentAuditOut] = Field(default_factory=list)


class EligibleReviewScholarOut(BaseModel):
    applicant_profile_id: Optional[uuid.UUID] = None
    phd_candidate_id: Optional[uuid.UUID] = None
    full_name: str
    registration_number: Optional[str] = None
    department: Optional[str] = None
    is_current: bool = True
    has_user_account: bool = False


class PublicScholarReviewOut(BaseModel):
    """Sanitized public representation of a published & consented Scholar Review."""

    id: uuid.UUID
    review_type: ReviewTypeLit
    title: str
    content: Optional[str] = None
    youtube_url: Optional[str] = None
    youtube_video_id: Optional[str] = None
    scholar_display_name: Optional[str] = None
    scholar_verified_attribution: bool = False
    published_at: Optional[datetime] = None
    created_at: datetime


class ConnectionRequestCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Optional[str] = Field(default=None, max_length=1500)

    @field_validator("message")
    @classmethod
    def _val_message(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class ConnectionRequestDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    response_note: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("response_note")
    @classmethod
    def _val_note(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorConnectionRequestOut(BaseModel):
    id: uuid.UUID
    supervisor_id: uuid.UUID
    supervisor_name: Optional[str] = None
    applicant_user_id: uuid.UUID
    applicant_profile_id: Optional[uuid.UUID] = None
    applicant_name: str
    applicant_department: Optional[str] = None
    message: Optional[str] = None
    status: ConnectionStatusLit
    supervisor_response_note: Optional[str] = None
    responded_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class PublicSupervisorConnectionStatusOut(BaseModel):
    state: Literal["CONNECT", "PENDING", "CONNECTED", "DECLINED"]
    request_id: Optional[uuid.UUID] = None
    is_existing_supervision: bool = False
    status_message: Optional[str] = None
