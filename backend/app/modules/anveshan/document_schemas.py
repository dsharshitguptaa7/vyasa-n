"""Pydantic v2 schemas for ANVESHAN Phase 2 Supervisor Photo, Academic CV & Document Vault."""
from datetime import datetime
from typing import List, Literal, Optional
import uuid

from pydantic import BaseModel, Field, field_validator

from app.modules.anveshan.document_models import (
    SupervisorDocumentKind,
    SupervisorVaultCategory,
)


def _clean_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


class SupervisorPhotoVisibilityRequest(BaseModel):
    is_photo_public: bool


class SupervisorCvVisibilityRequest(BaseModel):
    is_public_opted_in: bool


class SupervisorDocumentReviewReasonRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _clean_reason(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 3:
            raise ValueError("Reason must be at least 3 characters.")
        return cleaned


class SupervisorDocumentApproveRequest(BaseModel):
    comment: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def _clean_comment(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class SupervisorDocumentVersionOut(BaseModel):
    """Public/API-safe version metadata. Never exposes raw storage_key or bucket paths."""

    id: uuid.UUID
    document_id: uuid.UUID
    supervisor_id: uuid.UUID
    version_number: int
    original_filename: str
    detected_mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    review_status: str
    submitted_at: Optional[datetime] = None
    reviewed_by_user_id: Optional[uuid.UUID] = None
    reviewed_at: Optional[datetime] = None
    review_comment: Optional[str] = None
    is_archived: bool = False
    archived_at: Optional[datetime] = None
    archived_by_user_id: Optional[uuid.UUID] = None
    archive_reason: Optional[str] = None
    created_at: datetime


class SupervisorDocumentOut(BaseModel):
    id: uuid.UUID
    supervisor_id: uuid.UUID
    document_kind: str
    category: str
    title: str
    description: Optional[str] = None
    latest_version_id: Optional[uuid.UUID] = None
    current_approved_version_id: Optional[uuid.UUID] = None
    is_public_opted_in: bool = False
    public_opted_in_at: Optional[datetime] = None
    is_photo_public: Optional[bool] = None
    is_public_profile_visible: Optional[bool] = None
    is_publicly_accessible: bool = False
    latest_version: Optional[SupervisorDocumentVersionOut] = None
    current_approved_version: Optional[SupervisorDocumentVersionOut] = None
    versions: List[SupervisorDocumentVersionOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ManagerDocumentReviewQueueItemOut(BaseModel):
    version_id: uuid.UUID
    document_id: uuid.UUID
    supervisor_id: uuid.UUID
    supervisor_name: str
    employee_or_faculty_code: Optional[str] = None
    document_kind: str
    category: str
    title: str
    version_number: int
    original_filename: str
    detected_mime_type: str
    file_size_bytes: int
    review_status: str
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    review_comment: Optional[str] = None
    is_archived: bool = False
    archived_at: Optional[datetime] = None
    archive_reason: Optional[str] = None
    created_at: datetime


VaultCategoryLiteral = Literal[
    "HIGHEST_QUALIFICATION",
    "PHD_MPHIL_CERTIFICATE",
    "EXPERIENCE_CERTIFICATE",
    "APPOINTMENT_EMPLOYMENT",
    "RESEARCH_AWARD_FELLOWSHIP",
    "PROFESSIONAL_MEMBERSHIP",
    "OTHER_ACADEMIC_DOCUMENT",
]


class SupervisorCvCompletenessSectionOut(BaseModel):
    key: str
    label: str
    available: bool
    count: Optional[int] = None
    status_text: str
    guidance: Optional[str] = None


class SupervisorCvCompletenessOut(BaseModel):
    supervisor_id: uuid.UUID
    supervisor_name: str
    generated_at: datetime
    data_coverage_date: str
    has_existing_cv: bool = False
    current_cv_filename: Optional[str] = None
    current_cv_version_number: Optional[int] = None
    current_cv_updated_at: Optional[datetime] = None
    completeness_percentage: int
    available_sections_count: int
    total_sections_count: int
    sections: List[SupervisorCvCompletenessSectionOut] = Field(default_factory=list)
    missing_guidance: List[str] = Field(default_factory=list)


class SupervisorCvPublishGeneratedRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)
