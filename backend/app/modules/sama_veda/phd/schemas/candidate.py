"""Pydantic v2 schemas for Ph.D. candidate dossiers and append-only stage history."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.modules.sama_veda.phd.models.enums import PhdResearchMode
from app.modules.sama_veda.phd.schemas.common import PhdRoutingSubjectOut
from app.modules.sama_veda.phd.schemas.document import PhdDocumentOut
from app.modules.sama_veda.phd.schemas.tracking import (
    PhdCommitteeReviewOut,
    PhdDeanRecordOut,
    PhdExpertSlotOut,
    PhdInstructionOut,
    PhdVcEofficeRecordOut,
    PhdVivaScheduleOut,
)


def _clean_opt(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    trimmed = value.strip()
    return trimmed or None


class PhdCandidateCreate(BaseModel):
    """Manager-only internal Ph.D. candidate onboarding payload."""

    registration_number: str = Field(..., min_length=2, max_length=80)
    enrollment_number: Optional[str] = Field(default=None, max_length=80)
    candidate_name: str = Field(..., min_length=2, max_length=200)
    candidate_email: EmailStr
    candidate_phone: Optional[str] = Field(default=None, max_length=30)

    subject_id: uuid.UUID
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name_snapshot: Optional[str] = Field(default=None, max_length=255)
    supervisor_id: Optional[uuid.UUID] = None
    supervisor_name_snapshot: Optional[str] = Field(default=None, max_length=200)
    supervisor_email_snapshot: Optional[EmailStr] = None
    supervisor_designation_snapshot: Optional[str] = Field(default=None, max_length=120)
    co_supervisor_name: Optional[str] = Field(default=None, max_length=200)

    admission_batch: str = Field(..., min_length=2, max_length=60)
    admission_date: Optional[date] = None
    research_mode: PhdResearchMode = PhdResearchMode.FULL_TIME
    thesis_title: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("registration_number", "candidate_name", "admission_batch")
    @classmethod
    def _clean_required(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Value must contain at least 2 non-whitespace characters.")
        return trimmed

    @field_validator(
        "enrollment_number",
        "candidate_phone",
        "research_centre_name_snapshot",
        "supervisor_name_snapshot",
        "supervisor_designation_snapshot",
        "co_supervisor_name",
        "thesis_title",
    )
    @classmethod
    def _clean_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)

    @model_validator(mode="after")
    def _validate_centre_and_supervisor_inputs(self) -> "PhdCandidateCreate":
        if self.research_centre_id is None and not self.research_centre_name_snapshot:
            raise ValueError(
                "Either research_centre_id or research_centre_name_snapshot is required."
            )
        if self.supervisor_id is None and not self.supervisor_name_snapshot:
            raise ValueError(
                "Either supervisor_id or supervisor_name_snapshot is required."
            )
        return self


class PhdCandidateUpdate(BaseModel):
    """
    Stage-gated Manager metadata update payload following P1R3-FC1 Groups G1-G6.
    """

    expected_version: int = Field(..., ge=1)
    edit_reason: Optional[str] = Field(default=None, max_length=1000)

    # Group G1 (Contact)
    candidate_email: Optional[EmailStr] = None
    candidate_phone: Optional[str] = Field(default=None, max_length=30)

    # Group G2 (Core Identity & Admission)
    candidate_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    registration_number: Optional[str] = Field(default=None, min_length=2, max_length=80)
    enrollment_number: Optional[str] = Field(default=None, max_length=80)
    admission_batch: Optional[str] = Field(default=None, min_length=2, max_length=60)
    admission_date: Optional[date] = None
    research_mode: Optional[PhdResearchMode] = None

    # Group G3 (Academic Placement)
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name_snapshot: Optional[str] = Field(default=None, max_length=255)
    supervisor_id: Optional[uuid.UUID] = None
    supervisor_name_snapshot: Optional[str] = Field(default=None, max_length=200)
    supervisor_email_snapshot: Optional[EmailStr] = None
    supervisor_designation_snapshot: Optional[str] = Field(default=None, max_length=120)
    co_supervisor_name: Optional[str] = Field(default=None, max_length=200)

    # Group G4 (Thesis Title Metadata)
    thesis_title: Optional[str] = Field(default=None, max_length=2000)

    # Group G5 (Subject)
    subject_id: Optional[uuid.UUID] = None

    @field_validator("candidate_name", "registration_number", "admission_batch")
    @classmethod
    def _clean_optional_min2(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Value must contain at least 2 non-whitespace characters.")
        return trimmed

    @field_validator(
        "edit_reason",
        "enrollment_number",
        "candidate_phone",
        "research_centre_name_snapshot",
        "supervisor_name_snapshot",
        "supervisor_designation_snapshot",
        "co_supervisor_name",
        "thesis_title",
    )
    @classmethod
    def _clean_optional_fields(cls, v: Optional[str]) -> Optional[str]:
        return _clean_opt(v)


class PhdStageHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    event_category: str
    step_domain: str
    from_stage: Optional[str] = None
    to_stage: str
    action_name: str
    actor_user_id: uuid.UUID
    actor_authority_id: Optional[uuid.UUID] = None
    actor_role_snapshot: str
    actor_name_snapshot: str
    remarks: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime


class PhdCandidateSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_code: str
    registration_number: str
    enrollment_number: Optional[str] = None
    candidate_name: str
    candidate_email: str
    candidate_phone: Optional[str] = None
    subject_id: uuid.UUID
    subject_name_snapshot: str
    subject_cluster_id_snapshot: Optional[uuid.UUID] = None
    research_centre_id: Optional[uuid.UUID] = None
    research_centre_name_snapshot: str
    supervisor_id: Optional[uuid.UUID] = None
    supervisor_name_snapshot: str
    supervisor_email_snapshot: Optional[str] = None
    supervisor_designation_snapshot: Optional[str] = None
    co_supervisor_name: Optional[str] = None
    admission_batch: str
    admission_date: Optional[date] = None
    research_mode: str
    thesis_title: Optional[str] = None
    workflow_stage: str
    step1_status: str
    step2_status: str
    thesis_sent_date: Optional[date] = None
    is_cancelled: bool
    version: int
    created_at: datetime
    updated_at: datetime
    live_routing: Optional[PhdRoutingSubjectOut] = None


class PhdCandidateDetailOut(PhdCandidateSummaryOut):
    thesis_dispatch_reference: Optional[str] = None
    thesis_dispatch_remarks: Optional[str] = None
    thesis_dispatch_document_id: Optional[uuid.UUID] = None
    cancelled_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None
    closed_at: Optional[datetime] = None
    created_by_user_id: uuid.UUID
    updated_by_user_id: Optional[uuid.UUID] = None
    stage_history: List[PhdStageHistoryOut] = Field(default_factory=list)
    documents: List[PhdDocumentOut] = Field(default_factory=list)
    committee_reviews: List[PhdCommitteeReviewOut] = Field(default_factory=list)
    dean_records: List[PhdDeanRecordOut] = Field(default_factory=list)
    vc_eoffice_records: List[PhdVcEofficeRecordOut] = Field(default_factory=list)
    expert_slots: List[PhdExpertSlotOut] = Field(default_factory=list)
    viva_schedules: List[PhdVivaScheduleOut] = Field(default_factory=list)
    instructions: List[PhdInstructionOut] = Field(default_factory=list)
