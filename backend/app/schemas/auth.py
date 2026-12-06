from datetime import datetime
import re
import uuid
from typing import Any, List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class LoginRequest(BaseModel):
    """Payload for user authentication via institutional email or Login ID."""
    email: Optional[str] = Field(None, description="User email address or login identifier")
    login_id: Optional[str] = Field(None, description="Institutional Login ID (e.g. Vice Chancellor Login ID)")
    identifier: Optional[str] = Field(None, description="Institutional email address or Login ID")
    password: str = Field(..., description="Plaintext password")

    @model_validator(mode="after")
    def validate_login_identifier(self) -> "LoginRequest":
        candidate = (self.login_id or self.identifier or self.email or "").strip()
        if not candidate:
            raise ValueError("Institutional email or Login ID is required")
        return self


class AuthenticatedUserResponse(BaseModel):
    """Standardized user identity payload exposed to clients and pillars."""
    id: uuid.UUID
    email: str
    login_id: Optional[str] = None
    first_name: str
    last_name: str
    roles: List[str]
    phone: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False
    authority_role: Optional[str] = None
    authority_id: Optional[uuid.UUID] = None
    authority_designation: Optional[str] = None
    authority_department: Optional[str] = None
    assigned_cluster_name: Optional[str] = None
    assigned_cluster_number: Optional[int] = None
    phd_registration_number: Optional[str] = None
    department: Optional[str] = None
    subject_name: Optional[str] = None
    enrollment_number: Optional[str] = None
    university_roll_number: Optional[str] = None
    scholar_record_number: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}



class TokenResponse(BaseModel):
    """OAuth2/JWT bearer token, 2FA challenge response, or first-login onboarding challenge."""
    access_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: Optional[int] = None
    user: Optional[AuthenticatedUserResponse] = None
    requires_two_factor: bool = False
    two_factor_setup_required: bool = False
    requires_password_change: bool = False
    challenge_id: Optional[uuid.UUID] = None
    message: Optional[str] = None
    recovery_codes: Optional[List[str]] = None


class FirstLoginSetPasswordRequest(BaseModel):
    """Payload submitted by newly created authority to establish permanent password."""
    challenge_id: uuid.UUID = Field(..., description="Active first-login challenge UUID")
    new_password: str = Field(..., min_length=8, max_length=128, description="New permanent password")
    confirm_password: str = Field(..., min_length=8, max_length=128, description="Confirmation of new permanent password")

    @field_validator("new_password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one number")
        return v


class TokenVerifyRequest(BaseModel):
    """Payload submitted by independent pillars to verify a VYASA Bearer token."""
    token: str = Field(..., description="JWT access token string or Bearer token header value")


class TokenVerifyResponse(BaseModel):
    """Pillar verification response establishing identity authenticity."""
    valid: bool
    user: Optional[AuthenticatedUserResponse] = None


class SubjectResponse(BaseModel):
    """Institutional subject representation for registration catalog."""
    id: uuid.UUID
    name: str

    model_config = {"from_attributes": True}


class ApplicantRegisterRequest(BaseModel):
    """Payload for applicant registration in VYASA Core."""
    full_name: str = Field(..., min_length=2, max_length=200, description="Applicant full legal name")
    email: str = Field(..., min_length=5, max_length=255, description="Applicant email address")
    password: str = Field(..., min_length=8, max_length=128, description="Account password")
    phone: str = Field(..., max_length=25, description="Contact 10-digit mobile number")
    phd_registration_number: str = Field(..., min_length=1, max_length=100, description="Doctoral PhD registration/roll number")
    university_roll_number: str = Field(..., min_length=1, max_length=100, description="University roll number")
    department: Optional[str] = Field(None, max_length=150, description="Academic department")
    subject_id: uuid.UUID = Field(..., description="Canonical subject UUID from institutional catalog")
    scopus_author_id: Optional[str] = Field(None, max_length=20, description="Optional Scopus Author ID (8-12 digits)")

    @field_validator("scopus_author_id")
    @classmethod
    def validate_optional_scopus_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        if not re.match(r"^\d{8,12}$", cleaned):
            raise ValueError("Invalid Scopus Author ID. Must be an 8 to 12-digit numeric identifier.")
        return cleaned

    @model_validator(mode="before")
    @classmethod
    def pre_normalize_aliases(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if not values.get("phone"):
                if values.get("mobile_number"):
                    values["phone"] = values["mobile_number"]
                elif values.get("mobile"):
                    values["phone"] = values["mobile"]
            if not values.get("university_roll_number"):
                if values.get("roll_number"):
                    values["university_roll_number"] = values["roll_number"]
                elif values.get("enrollment_number"):
                    values["university_roll_number"] = values["enrollment_number"]
        return values

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        clean = v.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean):
            raise ValueError("Invalid email address format")
        return clean

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one number")
        return v

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Full name cannot be blank")
        return clean

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Any) -> str:
        if v is None:
            raise ValueError("Mobile number is required")
        clean = str(v).strip()
        if not clean:
            raise ValueError("Mobile number is required")
        digits = re.sub(r"[\s\-\(\)]", "", clean)
        if digits.startswith("+91"):
            digits = digits[3:]
        elif digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        elif digits.startswith("0") and len(digits) == 11:
            digits = digits[1:]
        if not re.match(r"^[6-9]\d{9}$", digits):
            raise ValueError("Mobile number must be a valid 10-digit Indian mobile number")
        return digits

    @field_validator("phd_registration_number")
    @classmethod
    def validate_phd_reg(cls, v: Any) -> str:
        if v is None:
            raise ValueError("PhD registration number is required")
        clean = str(v).strip()
        if not clean:
            raise ValueError("PhD registration number is required")
        return clean

    @field_validator("university_roll_number")
    @classmethod
    def validate_university_roll(cls, v: Any) -> str:
        if v is None:
            raise ValueError("University roll number is required")
        clean = str(v).strip()
        if not clean:
            raise ValueError("University roll number is required")
        return clean


class ApplicantRegistrationResponse(BaseModel):
    """Response returned upon successful applicant registration."""
    message: str = "Registration successful"
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str = "applicant"
    subject_id: uuid.UUID
    subject_name: str
    phd_registration_number: Optional[str] = None
    university_roll_number: Optional[str] = None
    phone: Optional[str] = None
