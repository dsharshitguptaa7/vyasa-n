"""
Pydantic v2 schemas for manual Ph.D. Process Tracking:
- Manual timeline & external milestone recording (Committee, Dean Scrutiny, VC e-Office)
- Thesis dispatch & independent 3-expert tracking
- Authority information sharing (Dean instructions, AD updates, Manager notes)
- VIVA schedule recording
- Pendency dashboard metrics
"""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.sama_veda.phd.models.enums import (
    PhdCommitteeOutcome,
    PhdDirectivePriority,
    PhdDirectiveStatus,
    PhdEvaluationRecommendation,
    PhdEvaluationReportStatus,
    PhdStep1ApprovalDecision,
    PhdVcEofficeStatus,
    PhdWorkflowStage,
)


def _strip_opt(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    cleaned = v.strip()
    return cleaned or None


class PhdManualStageUpdateCreate(BaseModel):
    """Manager manual update of a candidate's process stage and timeline note."""

    expected_version: int = Field(..., ge=1)
    target_stage: PhdWorkflowStage
    activity_date: Optional[date] = None
    reference_number: Optional[str] = Field(default=None, max_length=150)
    supporting_document_id: Optional[uuid.UUID] = None
    remarks: str = Field(..., min_length=2, max_length=4000)

    @field_validator("remarks")
    @classmethod
    def _req_remarks(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Remarks must contain at least 2 characters.")
        return cleaned

    @field_validator("reference_number")
    @classmethod
    def _clean_ref(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdCommitteeReviewCreate(BaseModel):
    committee_name: str = Field(..., min_length=2, max_length=200)
    meeting_date: date
    committee_members_json: List[Dict[str, Any]] = Field(default_factory=list)
    review_outcome: PhdCommitteeOutcome
    remarks: str = Field(..., min_length=2, max_length=4000)
    supporting_document_id: Optional[uuid.UUID] = None
    update_workflow_stage: Optional[PhdWorkflowStage] = None

    @field_validator("committee_name", "remarks")
    @classmethod
    def _req_text(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Must contain at least 2 characters.")
        return cleaned


class PhdCommitteeReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    review_cycle_number: int
    committee_name: str
    meeting_date: date
    committee_members_json: List[Dict[str, Any]] = Field(default_factory=list)
    review_outcome: str
    remarks: str
    supporting_document_id: Optional[uuid.UUID] = None
    recorded_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class PhdDeanRecordCreate(BaseModel):
    decision: PhdStep1ApprovalDecision = PhdStep1ApprovalDecision.APPROVED
    activity_date: Optional[date] = None
    submission_remarks: Optional[str] = Field(default=None, max_length=2000)
    decision_remarks: Optional[str] = Field(default=None, max_length=2000)
    committee_review_id: Optional[uuid.UUID] = None

    @field_validator("submission_remarks", "decision_remarks")
    @classmethod
    def _clean_rem(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdDeanRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    round_number: int
    committee_review_id: uuid.UUID
    submitted_by_user_id: uuid.UUID
    submission_remarks: Optional[str] = None
    submitted_at: datetime
    decision: str
    decided_by_user_id: Optional[uuid.UUID] = None
    decided_by_name_snapshot: Optional[str] = None
    decision_remarks: Optional[str] = None
    decided_at: Optional[datetime] = None


class PhdVcEofficeRecordCreate(BaseModel):
    eoffice_file_number: str = Field(..., min_length=2, max_length=120)
    sent_to_vc_date: date
    initiation_remarks: Optional[str] = Field(default=None, max_length=2000)
    vc_status: PhdVcEofficeStatus = PhdVcEofficeStatus.VC_EOFFICE_PENDING
    vc_decision_date: Optional[date] = None
    decision_remarks: Optional[str] = Field(default=None, max_length=2000)
    proof_document_id: Optional[uuid.UUID] = None
    step1_approval_id: Optional[uuid.UUID] = None

    @field_validator("eoffice_file_number")
    @classmethod
    def _req_file_no(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("e-Office file number must contain at least 2 characters.")
        return cleaned

    @field_validator("initiation_remarks", "decision_remarks")
    @classmethod
    def _clean_rem(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdVcEofficeOutcomeUpdate(BaseModel):
    vc_status: PhdVcEofficeStatus
    vc_decision_date: date
    decision_remarks: Optional[str] = Field(default=None, max_length=2000)
    proof_document_id: Optional[uuid.UUID] = None

    @field_validator("decision_remarks")
    @classmethod
    def _clean_rem(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdVcEofficeRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    eoffice_round_number: int
    is_current: bool
    step1_approval_id: uuid.UUID
    eoffice_file_number: str
    sent_to_vc_date: date
    initiation_remarks: Optional[str] = None
    initiated_by_role_snapshot: str
    initiated_by_name_snapshot: str
    created_at: datetime
    vc_status: str
    vc_decision_date: Optional[date] = None
    decision_remarks: Optional[str] = None
    proof_document_id: Optional[uuid.UUID] = None
    decided_recorded_by_role_snapshot: Optional[str] = None
    decided_recorded_by_name_snapshot: Optional[str] = None
    decided_recorded_at: Optional[datetime] = None


class PhdExpertAssignmentCreate(BaseModel):
    slot_number: int = Field(..., ge=1, le=3)
    expert_name: str = Field(..., min_length=2, max_length=200)
    expert_designation: Optional[str] = Field(default=None, max_length=150)
    expert_institution: str = Field(..., min_length=2, max_length=255)
    expert_email: EmailStr
    expert_phone: Optional[str] = Field(default=None, max_length=30)
    expert_specialization: Optional[str] = Field(default=None, max_length=200)
    expert_category: Optional[str] = Field(default=None, max_length=30)
    dispatch_date: date
    dispatch_reference: Optional[str] = Field(default=None, max_length=150)
    dispatch_document_id: Optional[uuid.UUID] = None
    replacement_reason: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("expert_name", "expert_institution")
    @classmethod
    def _req_names(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Must contain at least 2 characters.")
        return cleaned

    @field_validator(
        "expert_designation",
        "expert_phone",
        "expert_specialization",
        "expert_category",
        "dispatch_reference",
        "replacement_reason",
    )
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdThesisDispatchCreate(BaseModel):
    thesis_sent_date: date
    thesis_dispatch_reference: Optional[str] = Field(default=None, max_length=150)
    thesis_dispatch_remarks: Optional[str] = Field(default=None, max_length=2000)
    thesis_dispatch_document_id: Optional[uuid.UUID] = None
    experts: List[PhdExpertAssignmentCreate] = Field(default_factory=list, max_length=3)

    @field_validator("thesis_dispatch_reference", "thesis_dispatch_remarks")
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdExpertReportUpdate(BaseModel):
    report_status: PhdEvaluationReportStatus = PhdEvaluationReportStatus.RECEIVED
    report_received_date: Optional[date] = None
    recommendation: Optional[PhdEvaluationRecommendation] = None
    remarks: Optional[str] = Field(default=None, max_length=2000)
    correction_reason: Optional[str] = Field(default=None, max_length=1000)
    report_document_id: Optional[uuid.UUID] = None
    late_report_received_date: Optional[date] = None
    late_report_document_id: Optional[uuid.UUID] = None
    late_report_remarks: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("remarks", "correction_reason", "late_report_remarks")
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdExpertEvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    expert_assignment_id: uuid.UUID
    report_status: str
    report_version: int
    first_report_received_date: Optional[date] = None
    report_received_date: Optional[date] = None
    recommendation: Optional[str] = None
    remarks: Optional[str] = None
    last_correction_reason: Optional[str] = None
    report_document_id: Optional[uuid.UUID] = None
    recorded_at: Optional[datetime] = None
    superseded_at: Optional[datetime] = None
    late_report_received_date: Optional[date] = None
    late_report_document_id: Optional[uuid.UUID] = None
    late_report_remarks: Optional[str] = None
    late_report_recorded_at: Optional[datetime] = None


class PhdExpertSlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    slot_number: int
    assignment_sequence: int
    is_current: bool
    expert_name: str
    expert_designation: Optional[str] = None
    expert_institution: str
    expert_email: str
    expert_phone: Optional[str] = None
    expert_specialization: Optional[str] = None
    expert_category: Optional[str] = None
    dispatch_date: date
    dispatch_reference: Optional[str] = None
    dispatch_document_id: Optional[uuid.UUID] = None
    assigned_at: datetime
    replaced_at: Optional[datetime] = None
    replacement_reason: Optional[str] = None
    replaced_by_assignment_id: Optional[uuid.UUID] = None
    evaluation: Optional[PhdExpertEvaluationOut] = None
    days_pending: Optional[int] = None
    is_overdue: bool = False


class PhdVivaRecordCreate(BaseModel):
    selected_expert_assignment_id: uuid.UUID
    viva_date: date
    viva_venue_or_mode: Optional[str] = Field(default=None, max_length=200)
    remarks: Optional[str] = Field(default=None, max_length=2000)
    change_reason: Optional[str] = Field(default=None, max_length=1000)
    supporting_document_id: Optional[uuid.UUID] = None

    @field_validator("viva_venue_or_mode", "remarks", "change_reason")
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdVivaScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    reschedule_sequence: int
    is_current: bool
    previous_schedule_id: Optional[uuid.UUID] = None
    selected_expert_assignment_id: uuid.UUID
    selected_expert_name_snapshot: str
    selected_expert_institution_snapshot: str
    viva_date: date
    viva_venue_or_mode: Optional[str] = None
    remarks: Optional[str] = None
    change_reason: Optional[str] = None
    supporting_document_id: Optional[uuid.UUID] = None
    all_three_reports_verified: bool
    scheduled_by_role_snapshot: str
    scheduled_at: datetime


class PhdInstructionCreate(BaseModel):
    subject_title: str = Field(..., min_length=2, max_length=255)
    priority: PhdDirectivePriority = PhdDirectivePriority.NORMAL
    body: str = Field(..., min_length=2, max_length=4000)
    attachment_document_id: Optional[uuid.UUID] = None

    @field_validator("subject_title", "body")
    @classmethod
    def _req_text(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Must contain at least 2 characters.")
        return cleaned


class PhdInstructionReplyCreate(BaseModel):
    body: str = Field(..., min_length=2, max_length=4000)
    attachment_document_id: Optional[uuid.UUID] = None
    status_update: Optional[PhdDirectiveStatus] = None

    @field_validator("body")
    @classmethod
    def _req_body(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Message body must contain at least 2 characters.")
        return cleaned


class PhdInstructionMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    directive_id: uuid.UUID
    sequence_no: int
    message_type: str
    sender_user_id: uuid.UUID
    sender_role_snapshot: str
    sender_name_snapshot: str
    body: str
    attachment_document_id: Optional[uuid.UUID] = None
    created_at: datetime


class PhdInstructionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    directive_code: str
    candidate_id: uuid.UUID
    subject_title: str
    priority: str
    status: str
    initiated_by_name_snapshot: str
    target_name_snapshot: Optional[str] = None
    last_activity_at: datetime
    closed_at: Optional[datetime] = None
    closure_remarks: Optional[str] = None
    created_at: datetime
    messages: List[PhdInstructionMessageOut] = Field(default_factory=list)


class PhdManagerNoteCreate(BaseModel):
    remarks: str = Field(..., min_length=2, max_length=4000)
    activity_date: Optional[date] = None
    reference_number: Optional[str] = Field(default=None, max_length=150)
    supporting_document_id: Optional[uuid.UUID] = None

    @field_validator("remarks")
    @classmethod
    def _req_remarks(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Note must contain at least 2 characters.")
        return cleaned

    @field_validator("reference_number")
    @classmethod
    def _clean_opt(cls, v: Optional[str]) -> Optional[str]:
        return _strip_opt(v)


class PhdPendingExpertItem(BaseModel):
    candidate_id: uuid.UUID
    case_code: str
    registration_number: str
    candidate_name: str
    subject_name: str
    expert_assignment_id: uuid.UUID
    slot_number: int
    expert_name: str
    expert_institution: str
    dispatch_date: date
    thesis_sent_date: Optional[date] = None
    days_pending: int
    is_overdue: bool


class PhdCandidatePendencyItem(BaseModel):
    candidate_id: uuid.UUID
    case_code: str
    registration_number: str
    candidate_name: str
    subject_name: str
    cluster_name: Optional[str] = None
    assistant_dean_name: Optional[str] = None
    workflow_stage: str
    days_since_last_update: int
    reports_received_count: int
    reports_pending_count: int
    updated_at: datetime


class PhdRecentlyUpdatedItem(BaseModel):
    candidate_id: uuid.UUID
    case_code: str
    registration_number: str
    candidate_name: str
    subject_name: str
    workflow_stage: str
    updated_at: datetime


class PhdExpertReportOverview(BaseModel):
    active_assigned_count: int = 0
    active_reports_received_count: int = 0
    active_reports_awaited_count: int = 0
    replaced_experts_count: int = 0


class PhdMonthlyActivityItem(BaseModel):
    month: str
    label: str
    new_registrations: int = 0
    progress_updates: int = 0


class PhdPendencyDashboardOut(BaseModel):
    total_registered: int
    in_progress_count: int
    closed_count: int
    cancelled_count: int
    awaiting_expert_reports_count: int
    overdue_expert_reports_count: int
    overdue_threshold_days: int
    stage_counts: Dict[str, int]
    pending_expert_evaluations: List[PhdPendingExpertItem]
    active_candidate_pendencies: List[PhdCandidatePendencyItem]
    recently_updated: List[PhdRecentlyUpdatedItem]
    expert_reports_overview: PhdExpertReportOverview = Field(
        default_factory=PhdExpertReportOverview
    )
    monthly_activity: List[PhdMonthlyActivityItem] = Field(default_factory=list)
