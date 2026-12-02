"""
Pydantic Schemas for Dean Dashboard Executive Report Generator.
Covers scope discovery, generation requests, report metadata, frozen analytics snapshots,
and persistent report history pagination.
"""
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


ALLOWED_REPORT_COMPONENTS = [
    "executive_summary",
    "grievance_analytics",
    "section_performance",
    "authority_performance",
    "pending_analysis",
    "analytical_findings",
    "methodology",
]

ALLOWED_PERIOD_PRESETS = [
    "LAST_7_DAYS",
    "LAST_30_DAYS",
    "LAST_90_DAYS",
    "CURRENT_MONTH",
    "CURRENT_QUARTER",
    "CURRENT_YEAR",
    "ALL_TIME",
    "CUSTOM",
]


class ReportScopeSectionItem(BaseModel):
    id: uuid.UUID
    section_type: str  # SUBJECT_CLUSTER, GRIEVANCE_CLUSTER, CATEGORY
    name: str
    code_or_number: Optional[str] = None
    authority_name: Optional[str] = None
    total_grievances: int = 0
    active_grievances: int = 0
    is_active: bool = True


class ReportPresetOption(BaseModel):
    key: str
    label: str
    description: str


class ReportComponentOption(BaseModel):
    key: str
    label: str
    description: str
    default_selected: bool = True


class ReportScopesResponse(BaseModel):
    subject_clusters: List[ReportScopeSectionItem] = Field(default_factory=list)
    grievance_clusters: List[ReportScopeSectionItem] = Field(default_factory=list)
    categories: List[ReportScopeSectionItem] = Field(default_factory=list)
    period_presets: List[ReportPresetOption] = Field(default_factory=list)
    components: List[ReportComponentOption] = Field(default_factory=list)
    timezone: str = "Asia/Kolkata"


class GenerateExecutiveReportRequest(BaseModel):
    report_type: str = Field(..., description="OVERALL or SECTION")
    section_type: Optional[str] = Field(
        None,
        description="Required when report_type == SECTION: SUBJECT_CLUSTER, GRIEVANCE_CLUSTER, or CATEGORY",
    )
    section_id: Optional[uuid.UUID] = Field(
        None,
        description="Required when report_type == SECTION",
    )
    period_preset: str = Field(
        default="LAST_30_DAYS",
        description="Predefined reporting period or CUSTOM",
    )
    start_date: Optional[date] = Field(
        None,
        description="Start calendar date (IST) when period_preset == CUSTOM",
    )
    end_date: Optional[date] = Field(
        None,
        description="End calendar date (IST) when period_preset == CUSTOM",
    )
    selected_components: List[str] = Field(
        default_factory=lambda: list(ALLOWED_REPORT_COMPONENTS),
        description="List of report sections to include in the PDF",
    )
    title: Optional[str] = Field(
        None,
        max_length=255,
        description="Optional custom title override for the report",
    )

    @field_validator("report_type")
    @classmethod
    def validate_report_type(cls, v: str) -> str:
        val = (v or "").strip().upper()
        if val not in ("OVERALL", "SECTION"):
            raise ValueError("report_type must be either 'OVERALL' or 'SECTION'.")
        return val

    @field_validator("section_type")
    @classmethod
    def validate_section_type(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not str(v).strip():
            return None
        val = str(v).strip().upper()
        if val not in ("SUBJECT_CLUSTER", "GRIEVANCE_CLUSTER", "CATEGORY"):
            raise ValueError(
                "section_type must be 'SUBJECT_CLUSTER', 'GRIEVANCE_CLUSTER', or 'CATEGORY'."
            )
        return val

    @field_validator("period_preset")
    @classmethod
    def validate_period_preset(cls, v: str) -> str:
        val = (v or "").strip().upper()
        if val not in ALLOWED_PERIOD_PRESETS:
            raise ValueError(f"period_preset must be one of: {', '.join(ALLOWED_PERIOD_PRESETS)}.")
        return val

    @field_validator("selected_components")
    @classmethod
    def validate_components(cls, v: List[str]) -> List[str]:
        if not v:
            return list(ALLOWED_REPORT_COMPONENTS)
        cleaned: List[str] = []
        for item in v:
            key = (item or "").strip().lower()
            if key not in ALLOWED_REPORT_COMPONENTS:
                raise ValueError(f"Unsupported report component: '{item}'.")
            if key not in cleaned:
                cleaned.append(key)
        if "methodology" not in cleaned:
            cleaned.append("methodology")
        return cleaned


class ExecutiveReportHistoryItem(BaseModel):
    id: uuid.UUID
    report_code: str
    title: str
    report_type: str
    section_type: Optional[str] = None
    section_id: Optional[uuid.UUID] = None
    section_name: Optional[str] = None
    period_preset: Optional[str] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    period_display: str
    generated_by_name: str
    status: str
    error_details: Optional[str] = None
    selected_components: List[str] = Field(default_factory=list)
    file_name: Optional[str] = None
    file_size_bytes: Optional[int] = None
    page_count: Optional[int] = None
    content_hash: Optional[str] = None
    created_at: datetime
    created_at_display: str
    completed_at: Optional[datetime] = None


class ExecutiveReportDetailResponse(ExecutiveReportHistoryItem):
    summary_metrics_snapshot: Optional[Dict[str, Any]] = None


class ExecutiveReportListResponse(BaseModel):
    items: List[ExecutiveReportHistoryItem] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 15
    total_pages: int = 1
