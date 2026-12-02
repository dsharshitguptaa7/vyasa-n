import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ApplicantGrievanceHistoryItem(BaseModel):
    id: uuid.UUID
    grievance_id: str
    title: str
    status: str
    priority: str
    category_name: str
    subject_name: Optional[str] = None
    assigned_authority_name: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    e_file_id: Optional[uuid.UUID] = None
    e_file_number: Optional[str] = None


class ApplicantEFileItem(BaseModel):
    id: uuid.UUID
    e_file_number: str
    grievance_id: uuid.UUID
    grievance_ref: str
    status: str
    page_count: int
    content_hash: Optional[str] = None
    is_sealed: bool
    sealed_at: Optional[datetime] = None
    created_at: datetime


class ApplicantAuditHistoryItem(BaseModel):
    id: uuid.UUID
    action: str
    actor_user_id: Optional[uuid.UUID] = None
    actor_email: Optional[str] = None
    reason: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime


class ApplicantStatusSummary(BaseModel):
    registered_applicants: int = 0
    active_applicants: int = 0
    suspended_applicants: int = 0
    deleted_applicants: int = 0
    total_applicants: int = 0


class ApplicantDirectoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    full_name: str
    first_name: str
    last_name: str
    registration_id: Optional[str] = None
    university_roll_number: Optional[str] = None
    email: str
    mobile_number: Optional[str] = None
    department: Optional[str] = None
    subject_id: Optional[uuid.UUID] = None
    subject_name: Optional[str] = None
    registration_date: datetime
    account_status: str  # ACTIVE | SUSPENDED | DELETED
    is_active: bool
    is_verified: bool
    is_deleted: bool = False
    total_grievances: int = 0
    open_grievances: int = 0
    resolved_grievances: int = 0
    closed_grievances: int = 0
    student_record_id: Optional[uuid.UUID] = None
    student_record_number: Optional[str] = None
    suspended_at: Optional[datetime] = None
    suspension_reason: Optional[str] = None
    deleted_at: Optional[datetime] = None
    deletion_reason: Optional[str] = None


class PaginatedApplicantDirectoryResponse(BaseModel):
    items: List[ApplicantDirectoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    summary: ApplicantStatusSummary


class ApplicantDirectoryDetailResponse(ApplicantDirectoryItem):
    updated_at: Optional[datetime] = None
    grievances: List[ApplicantGrievanceHistoryItem] = Field(default_factory=list)
    efiles: List[ApplicantEFileItem] = Field(default_factory=list)
    audit_history: List[ApplicantAuditHistoryItem] = Field(default_factory=list)


class ApplicantSuspendRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000, description="Mandatory reason for suspending applicant")


class ApplicantDeleteRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000, description="Mandatory reason for deleting applicant")


class ApplicantReactivateRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=1000, description="Optional reason for reactivating or restoring")
