"""
Centralized Pydantic Schemas for VYASAᴺ Multi-Pillar Executive Intelligence & Reporting System.
Supports dynamic pillar discovery, pillar-specific filter & section selection,
ecosystem-wide rollups, and persistent centralized report history.
"""
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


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


class PeriodPresetOption(BaseModel):
    key: str
    label: str
    description: str


class PillarReportTypeOption(BaseModel):
    key: str
    label: str
    description: str
    requires_section: bool = False


class PillarSectionOption(BaseModel):
    id: str
    section_type: str
    section_type_label: str
    name: str
    code_or_number: Optional[str] = None
    authority_name: Optional[str] = None
    total_records: int = 0
    active_records: int = 0
    is_active: bool = True
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PillarFilterOptionItem(BaseModel):
    value: str
    label: str


class PillarFilterDefinition(BaseModel):
    key: str
    label: str
    field_type: str  # "select" | "boolean" | "text"
    description: Optional[str] = None
    default_value: Any = None
    options: List[PillarFilterOptionItem] = Field(default_factory=list)


class PillarComponentOption(BaseModel):
    key: str
    label: str
    description: str
    default_selected: bool = True


class PillarDescriptorSchema(BaseModel):
    pillar_key: str
    pillar_name: str
    sanskrit_name: Optional[str] = None
    short_code: str
    tagline: str
    domain_focus: str
    is_operational: bool = True
    supports_sections: bool = False
    supports_date_filtering: bool = True
    date_filter_basis: str = ""
    report_types: List[PillarReportTypeOption] = Field(default_factory=list)
    section_types: List[PillarFilterOptionItem] = Field(default_factory=list)
    sections: List[PillarSectionOption] = Field(default_factory=list)
    filters: List[PillarFilterDefinition] = Field(default_factory=list)
    components: List[PillarComponentOption] = Field(default_factory=list)
    known_limitations: List[str] = Field(default_factory=list)


class PlannedPillarNotice(BaseModel):
    pillar_key: str
    pillar_name: str
    status: str
    reason: str


class ReportPlatformDiscoveryResponse(BaseModel):
    ecosystem_report_types: List[PillarReportTypeOption] = Field(default_factory=list)
    ecosystem_components: List[PillarComponentOption] = Field(default_factory=list)
    pillars: List[PillarDescriptorSchema] = Field(default_factory=list)
    planned_pillars: List[PlannedPillarNotice] = Field(default_factory=list)
    period_presets: List[PeriodPresetOption] = Field(default_factory=list)
    timezone: str = "Asia/Kolkata"


class CentralGenerateReportRequest(BaseModel):
    scope_type: str = Field(
        ...,
        description="ECOSYSTEM, PILLAR, or SECTION",
    )
    pillar_key: Optional[str] = Field(
        None,
        description="Registered pillar identifier when scope_type is PILLAR or SECTION",
    )
    report_type: Optional[str] = Field(
        None,
        description="Provider-defined report type or ECOSYSTEM_CONSOLIDATED",
    )
    section_type: Optional[str] = Field(
        None,
        description="Section category identifier when scope_type == SECTION",
    )
    section_id: Optional[str] = Field(
        None,
        description="Server-validated section identifier when scope_type == SECTION",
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
    filters: Dict[str, Any] = Field(
        default_factory=dict,
        description="Pillar-specific filter key-value pairs",
    )
    selected_components: List[str] = Field(
        default_factory=list,
        description="Selected analytical blocks/components; defaults to provider defaults if empty",
    )
    title: Optional[str] = Field(
        None,
        max_length=255,
        description="Optional custom title override",
    )

    @field_validator("scope_type")
    @classmethod
    def validate_scope_type(cls, v: str) -> str:
        val = (v or "").strip().upper()
        if val not in ("ECOSYSTEM", "PILLAR", "SECTION"):
            raise ValueError("scope_type must be 'ECOSYSTEM', 'PILLAR', or 'SECTION'.")
        return val

    @field_validator("pillar_key")
    @classmethod
    def normalize_pillar_key(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not str(v).strip():
            return None
        return str(v).strip().lower()

    @field_validator("period_preset")
    @classmethod
    def validate_period_preset(cls, v: str) -> str:
        val = (v or "").strip().upper()
        if val not in ALLOWED_PERIOD_PRESETS:
            raise ValueError(f"period_preset must be one of: {', '.join(ALLOWED_PERIOD_PRESETS)}.")
        return val


class CentralExecutiveReportHistoryItem(BaseModel):
    id: uuid.UUID
    report_code: str
    title: str
    scope_type: str
    pillar_key: Optional[str] = None
    pillar_name: Optional[str] = None
    report_type: str
    section_type: Optional[str] = None
    section_id: Optional[str] = None
    section_name: Optional[str] = None
    period_preset: Optional[str] = None
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    period_display: str
    filters_snapshot: Dict[str, Any] = Field(default_factory=dict)
    selected_components: List[str] = Field(default_factory=list)
    generated_by_name: str
    status: str
    error_details: Optional[str] = None
    file_name: Optional[str] = None
    file_size_bytes: Optional[int] = None
    page_count: Optional[int] = None
    content_hash: Optional[str] = None
    created_at: datetime
    created_at_display: str
    completed_at: Optional[datetime] = None


class CentralExecutiveReportDetailResponse(CentralExecutiveReportHistoryItem):
    summary_metrics_snapshot: Optional[Dict[str, Any]] = None


class CentralExecutiveReportListResponse(BaseModel):
    items: List[CentralExecutiveReportHistoryItem] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 15
    total_pages: int = 1
