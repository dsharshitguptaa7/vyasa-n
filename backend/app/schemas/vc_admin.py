from datetime import datetime
import re
from typing import List, Optional
import uuid
from pydantic import BaseModel, Field, field_validator


LOGIN_ID_REGEX = re.compile(r"^[A-Za-z0-9._@-]{3,100}$")
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_password_strength(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    clean = v.strip()
    if not clean:
        return None
    if len(clean) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(clean) > 128:
        raise ValueError("Password cannot exceed 128 characters")
    if not re.search(r"[A-Z]", clean):
        raise ValueError("Password must contain at least one uppercase letter")
    if not re.search(r"[a-z]", clean):
        raise ValueError("Password must contain at least one lowercase letter")
    if not re.search(r"\d", clean):
        raise ValueError("Password must contain at least one number")
    return clean


class VcAccountCreateRequest(BaseModel):
    """Payload for Super Admin provisioning of a Vice Chancellor account."""

    full_name: str = Field(..., min_length=2, max_length=200, description="Full legal name of the Vice Chancellor")
    email: str = Field(..., min_length=5, max_length=255, description="Official institutional email address")
    login_id: str = Field(..., min_length=3, max_length=100, description="Unique executive Login ID")
    phone: Optional[str] = Field(None, max_length=20, description="Optional contact number")
    initial_password: Optional[str] = Field(
        None,
        description="Optional initial password; if omitted, a secure temporary password is generated",
    )
    require_password_change: bool = Field(
        default=False,
        description="If true, forces VC to set a permanent password on first login",
    )

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        clean = v.strip()
        if len(clean) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return clean

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        clean = v.strip().lower()
        if not EMAIL_REGEX.match(clean):
            raise ValueError("Invalid official email address format")
        return clean

    @field_validator("login_id")
    @classmethod
    def validate_login_id(cls, v: str) -> str:
        clean = v.strip()
        if not LOGIN_ID_REGEX.match(clean):
            raise ValueError(
                "Login ID must be 3-100 characters and contain only letters, numbers, '.', '_', '@', or '-'"
            )
        return clean

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        return clean or None

    @field_validator("initial_password")
    @classmethod
    def validate_initial_password(cls, v: Optional[str]) -> Optional[str]:
        return _validate_password_strength(v)


class VcAccountStatusActionRequest(BaseModel):
    """Optional justification payload for disabling or reactivating a VC account."""

    reason: Optional[str] = Field(None, max_length=500, description="Administrative justification")

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        return clean or None


class VcAccountResetCredentialsRequest(BaseModel):
    """Payload for Super Admin credential reset of a VC account."""

    new_password: Optional[str] = Field(
        None,
        description="Optional explicit new password; if omitted, a secure temporary password is generated",
    )
    new_login_id: Optional[str] = Field(
        None,
        min_length=3,
        max_length=100,
        description="Optional new Login ID to rotate alongside password reset",
    )
    require_password_change: bool = Field(
        default=False,
        description="If true, requires VC to change password on next login",
    )
    reason: Optional[str] = Field(None, max_length=500, description="Administrative reason for credential reset")

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: Optional[str]) -> Optional[str]:
        return _validate_password_strength(v)

    @field_validator("new_login_id")
    @classmethod
    def validate_new_login_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            return None
        if not LOGIN_ID_REGEX.match(clean):
            raise ValueError(
                "Login ID must be 3-100 characters and contain only letters, numbers, '.', '_', '@', or '-'"
            )
        return clean


class VcAccountOut(BaseModel):
    """Safe VC account representation; never exposes password hashes or credentials."""

    id: uuid.UUID
    login_id: Optional[str] = None
    email: str
    first_name: str
    last_name: str
    full_name: str
    phone: Optional[str] = None
    roles: List[str]
    is_active: bool
    is_verified: bool
    must_change_password: bool
    token_version: int
    suspended_at: Optional[datetime] = None
    suspension_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class VcAccountSummary(BaseModel):
    total: int
    active: int
    disabled: int


class VcAccountListResponse(BaseModel):
    accounts: List[VcAccountOut]
    summary: VcAccountSummary


class VcAccountProvisionResponse(BaseModel):
    """Response returned upon VC account creation or credential reset."""

    account: VcAccountOut
    generated_temporary_password: Optional[str] = None
    sessions_invalidated: bool = False
