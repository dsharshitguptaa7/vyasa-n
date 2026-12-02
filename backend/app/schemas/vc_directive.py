from datetime import datetime
from typing import List, Optional
import uuid
from pydantic import BaseModel, Field, field_validator


VALID_DIRECTIVE_CATEGORIES = (
    "GENERAL_DIRECTIVE",
    "REVIEW_REQUEST",
    "POLICY_COMPLIANCE",
    "URGENT_CLARIFICATION",
    "PERFORMANCE_REVIEW",
)

VALID_DIRECTIVE_PRIORITIES = ("NORMAL", "HIGH", "URGENT")

VALID_AUTHORITY_TRANSITION_STATUSES = ("ACKNOWLEDGED", "ACTION_IN_PROGRESS")


class EligibleAuthorityItem(BaseModel):
    user_id: uuid.UUID
    authority_id: Optional[uuid.UUID] = None
    name: str
    email: str
    role: str
    role_label: str
    designation: Optional[str] = None
    department: Optional[str] = None
    pillar: str
    is_active: bool = True


class EligibleAuthorityListResponse(BaseModel):
    count: int
    authorities: List[EligibleAuthorityItem]


class VcDirectiveAttachmentOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    uploaded_by_user_id: uuid.UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    content_hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class VcDirectiveMessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_user_id: uuid.UUID
    sender_role_label: str
    sender_name_snapshot: str
    message_text: str
    message_type: str
    delivery_status: str
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    created_at: datetime
    attachments: List[VcDirectiveAttachmentOut] = Field(default_factory=list)


class VcDirectiveConversationSummary(BaseModel):
    id: uuid.UUID
    directive_code: str
    vc_user_id: uuid.UUID
    vc_name: str
    participant_user_id: uuid.UUID
    participant_authority_id: Optional[uuid.UUID] = None
    participant_role_snapshot: str
    participant_name_snapshot: str
    participant_designation_snapshot: Optional[str] = None
    participant_pillar_snapshot: Optional[str] = None
    subject: str
    directive_category: str
    priority: str
    status: str
    is_terminated: bool
    terminated_at: Optional[datetime] = None
    termination_reason: Optional[str] = None
    last_message_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    unread_count: int = 0
    last_message_preview: Optional[str] = None


class VcDirectiveConversationListResponse(BaseModel):
    count: int
    conversations: List[VcDirectiveConversationSummary]


class VcDirectiveConversationDetail(VcDirectiveConversationSummary):
    messages: List[VcDirectiveMessageOut] = Field(default_factory=list)


class VcDirectiveCreatePayload(BaseModel):
    participant_user_id: uuid.UUID
    subject: str = Field(..., min_length=3, max_length=255)
    directive_category: str = Field(default="GENERAL_DIRECTIVE")
    priority: str = Field(default="NORMAL")
    initial_message: str = Field(..., min_length=1, max_length=5000)

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: str) -> str:
        clean = v.strip()
        if len(clean) < 3:
            raise ValueError("Directive subject must be at least 3 characters.")
        return clean

    @field_validator("initial_message")
    @classmethod
    def validate_initial_message(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Initial directive message cannot be empty.")
        return clean

    @field_validator("directive_category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        norm = v.strip().upper()
        if norm not in VALID_DIRECTIVE_CATEGORIES:
            raise ValueError(f"Invalid directive_category '{v}'.")
        return norm

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        norm = v.strip().upper()
        if norm not in VALID_DIRECTIVE_PRIORITIES:
            raise ValueError(f"Invalid priority '{v}'.")
        return norm


class VcDirectiveMessageCreatePayload(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=5000)

    @field_validator("message_text")
    @classmethod
    def validate_message_text(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Message text cannot be empty.")
        return clean


class VcDirectiveStatusUpdateRequest(BaseModel):
    status: str = Field(..., description="ACKNOWLEDGED or ACTION_IN_PROGRESS")
    note: Optional[str] = Field(None, max_length=1000)

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        norm = v.strip().upper()
        if norm not in VALID_AUTHORITY_TRANSITION_STATUSES:
            raise ValueError("Status must be 'ACKNOWLEDGED' or 'ACTION_IN_PROGRESS'.")
        return norm


class VcDirectiveUnreadCountResponse(BaseModel):
    unread_count: int
    role: str


class VcDirectiveTerminateRequest(BaseModel):
    reason: Optional[str] = Field(None, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        return clean or None
