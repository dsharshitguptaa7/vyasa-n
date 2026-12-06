"""Pydantic v2 schemas for private SAMIKSHA Ph.D. vault documents."""
from datetime import datetime
from typing import Optional
import uuid

from pydantic import BaseModel, ConfigDict


class PhdDocumentOut(BaseModel):
    """
    Safe metadata representation for private Ph.D. vault documents.
    Excludes internal filesystem storage_key paths; serves files via authorized download endpoint only.
    """

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    candidate_id: uuid.UUID
    category: str
    document_group_key: str
    version_number: int
    is_current: bool
    replaces_document_id: Optional[uuid.UUID] = None
    title: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_checksum: str
    uploaded_by_user_id: uuid.UUID
    uploaded_by_role_snapshot: str
    is_archived: bool
    archived_reason: Optional[str] = None
    created_at: datetime
