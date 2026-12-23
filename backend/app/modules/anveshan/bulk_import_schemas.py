"""
Pydantic v2 schemas for SHODHSETU Bulk Entry & Import Pipeline.
"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

BulkEntityType = Literal["RESEARCH_CENTRE", "SUPERVISOR", "RESEARCH_SCHOLAR"]
RowValidationStatus = Literal[
    "VALID", "WARNING", "INVALID", "DUPLICATE", "REVIEW_REQUIRED"
]
RowResultStatus = Literal["PENDING", "CREATED", "REUSED", "SKIPPED", "FAILED"]


class BulkImportRowPreviewOut(BaseModel):
    row_number: int
    entity_name: Optional[str] = None
    primary_identifier: Optional[str] = None
    validation_status: RowValidationStatus
    result_status: RowResultStatus = "PENDING"
    proposed_action: str
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    duplicate_match: Optional[Dict[str, Any]] = None
    subject_names: List[str] = Field(default_factory=list)
    primary_subject_name: Optional[str] = None
    subject_count: int = 0
    subject_mode: Optional[str] = None
    created_entity_id: Optional[uuid.UUID] = None
    canonical_researcher_id: Optional[uuid.UUID] = None


class BulkImportPreviewOut(BaseModel):
    batch_id: uuid.UUID
    batch_number: str
    entity_type: BulkEntityType
    uploaded_filename: str
    file_format: Literal["XLSX", "JSON"]
    status: str
    total_rows: int
    valid_rows: int
    warning_rows: int
    invalid_rows: int
    duplicate_rows: int
    review_required_rows: int
    to_create_count: int
    to_reuse_count: int
    created_at: datetime
    rows: List[BulkImportRowPreviewOut] = Field(default_factory=list)


class BulkImportConfirmRequest(BaseModel):
    approve_warnings: bool = False


class BulkImportExecutionOut(BaseModel):
    batch_id: uuid.UUID
    batch_number: str
    entity_type: BulkEntityType
    uploaded_filename: str
    status: str
    total_rows: int
    successful_rows: int
    failed_rows: int
    skipped_rows: int
    created_count: int
    reused_count: int
    approve_warnings: bool
    executed_at: Optional[datetime] = None
    rows: List[BulkImportRowPreviewOut] = Field(default_factory=list)


class BulkImportBatchSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    batch_number: str
    entity_type: str
    uploaded_filename: str
    file_format: str
    uploaded_by_user_id: Optional[uuid.UUID] = None
    uploaded_by_name: str
    status: str
    total_rows: int
    valid_rows: int
    warning_rows: int
    invalid_rows: int
    duplicate_rows: int
    review_required_rows: int
    successful_rows: int
    failed_rows: int
    skipped_rows: int
    created_count: int
    reused_count: int
    approve_warnings: bool
    created_at: datetime
    executed_at: Optional[datetime] = None


class BulkImportBatchDetailOut(BulkImportBatchSummaryOut):
    rows: List[BulkImportRowPreviewOut] = Field(default_factory=list)


class BulkImportBatchListOut(BaseModel):
    items: List[BulkImportBatchSummaryOut]
    total: int
    page: int
    page_size: int
    total_pages: int
