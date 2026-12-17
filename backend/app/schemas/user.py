import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.role import RoleRead


class UserBase(BaseModel):
    email: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(min_length=8, description="Plaintext password to be hashed")
    role_names: Optional[List[str]] = Field(default_factory=lambda: ["applicant"])


class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime
    roles: List[RoleRead] = Field(default_factory=list)


class UserListResponse(BaseModel):
    count: int
    users: List[UserRead]


class SAdminPasswordResetRequest(BaseModel):
    """Controlled password reset request for the authenticated Super Admin account."""
    target_email: str = Field(..., min_length=3, max_length=255, description="Target SAdmin email identifier")
    confirm_target_email: str = Field(..., min_length=3, max_length=255, description="Confirmation of target SAdmin email")
    current_password: str = Field(..., min_length=1, max_length=128, description="Current SAdmin password")
    new_password: str = Field(..., min_length=8, max_length=128, description="New SAdmin password")
    confirm_new_password: str = Field(..., min_length=8, max_length=128, description="Confirmation of new SAdmin password")
    confirm_reset: bool = Field(..., description="Explicit confirmation flag required to execute reset")
