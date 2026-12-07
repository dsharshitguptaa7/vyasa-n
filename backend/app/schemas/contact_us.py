from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from app.models.contact_us import EnquiryStatus


def _strip_required_text(value: str, field_name: str, min_len: int, max_len: int) -> str:
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < min_len:
        raise ValueError(f"{field_name} must be at least {min_len} characters.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} must not exceed {max_len} characters.")
    return cleaned


class PublicWebsiteContactOut(BaseModel):
    """Publicly visible official VYASAᴺ contact person."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    designation: str
    email: EmailStr
    display_order: int


class WebsiteContactCreate(BaseModel):
    """Payload for creating an official Contact Us entry (Sadmin only)."""

    name: str = Field(..., min_length=2, max_length=150)
    designation: str = Field(..., min_length=2, max_length=200)
    email: EmailStr = Field(..., max_length=255)
    is_active: bool = Field(default=True)
    display_order: int = Field(default=0, ge=0, le=10000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_required_text(v, "Name", 2, 150)

    @field_validator("designation")
    @classmethod
    def validate_designation(cls, v: str) -> str:
        return _strip_required_text(v, "Designation", 2, 200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class WebsiteContactUpdate(BaseModel):
    """Partial update payload for an official Contact Us entry (Sadmin only)."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    designation: Optional[str] = Field(default=None, min_length=2, max_length=200)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None
    display_order: Optional[int] = Field(default=None, ge=0, le=10000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _strip_required_text(v, "Name", 2, 150)

    @field_validator("designation")
    @classmethod
    def validate_designation(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _strip_required_text(v, "Designation", 2, 200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: Optional[EmailStr]) -> Optional[str]:
        if v is None:
            return None
        return str(v).strip().lower()


class WebsiteContactOut(BaseModel):
    """Full administrative representation of an official Contact Us entry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    designation: str
    email: str
    is_active: bool
    display_order: int
    created_at: datetime
    updated_at: datetime


class WebsiteEnquiryCreate(BaseModel):
    """Public visitor enquiry submission payload."""

    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr = Field(..., max_length=255)
    subject: str = Field(..., min_length=3, max_length=250)
    message: str = Field(..., min_length=10, max_length=5000)
    website: Optional[str] = Field(
        default=None,
        max_length=200,
        description="Honeypot field for automated spam detection; must remain empty.",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_required_text(v, "Name", 2, 150)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: str) -> str:
        return _strip_required_text(v, "Subject", 3, 250)

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 10:
            raise ValueError("Message must be at least 10 characters.")
        if len(cleaned) > 5000:
            raise ValueError("Message must not exceed 5000 characters.")
        return cleaned


class PublicWebsiteEnquiryReceipt(BaseModel):
    """Safe public confirmation returned after submitting an enquiry."""

    id: UUID
    subject: str
    submitted_at: datetime


class WebsiteEnquiryStatusUpdate(BaseModel):
    """Payload for updating an enquiry's triage status (Sadmin only)."""

    status: EnquiryStatus


class WebsiteEnquiryOut(BaseModel):
    """Full administrative representation of a visitor enquiry."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str
    subject: str
    message: str
    status: EnquiryStatus
    created_at: datetime
    updated_at: datetime


class WebsiteEnquiryListResponse(BaseModel):
    """Paginated enquiry list with aggregate counts for Sadmin."""

    items: List[WebsiteEnquiryOut]
    total: int
    new_count: int
    skip: int
    limit: int
