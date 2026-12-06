"""Shared pagination and routing response schemas for Ph.D. Process Management."""
from typing import Generic, List, Optional, TypeVar
import uuid

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class PhdPaginatedResponse(BaseModel, Generic[T]):
    """Normalized paginated collection container wrapped inside ApiResponse.data."""

    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class PhdRoutingSubjectOut(BaseModel):
    """Canonical NIVARAN subject with resolved SubjectCluster and Assistant Dean authority."""

    model_config = ConfigDict(from_attributes=True)

    subject_id: uuid.UUID
    subject_name: str
    subject_code: Optional[str] = None
    subject_is_active: bool
    cluster_id: Optional[uuid.UUID] = None
    cluster_number: Optional[int] = None
    cluster_name: Optional[str] = None
    cluster_is_active: bool = False
    assistant_dean_authority_id: Optional[uuid.UUID] = None
    assistant_dean_user_id: Optional[uuid.UUID] = None
    assistant_dean_name: Optional[str] = None
    assistant_dean_email: Optional[str] = None
    assistant_dean_is_active: bool = False
    is_routable: bool
    routing_issue_code: Optional[str] = None
    routing_issue_message: Optional[str] = None
