"""
Standardized Contracts & Intermediate Representation (IR) for Multi-Pillar Executive Reporting.

Every VYASAᴺ pillar provider translates its verified database records into a
standardized `PillarReportPayload`, allowing the shared PDF generator, chart
renderer, ecosystem aggregator, and report history repository to remain 100%
pillar-agnostic.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.schemas.executive_report import (
    PillarComponentOption,
    PillarDescriptorSchema,
    PillarFilterDefinition,
    PillarFilterOptionItem,
    PillarReportTypeOption,
    PillarSectionOption,
)


@dataclass(frozen=True)
class PillarKpiItem:
    key: str
    label: str
    value: str
    subtext: str = ""
    tone: str = "neutral"  # neutral | navy | teal | amber | maroon


@dataclass(frozen=True)
class PillarChartSeries:
    name: str
    values: List[float]
    color_hex: str = "#0F2B48"


@dataclass(frozen=True)
class PillarChartSpec:
    chart_id: str
    component_key: str
    title: str
    subtitle: str
    chart_type: str  # "horizontal_bar" | "grouped_bar" | "vertical_bar"
    categories: List[str]
    series: List[PillarChartSeries]
    empty_message: str = "No records matched the selected reporting scope and filters."
    value_suffix: str = ""


@dataclass(frozen=True)
class PillarTableSpec:
    table_id: str
    component_key: str
    title: str
    subtitle: str
    headers: List[str]
    rows: List[List[str]]
    col_width_fractions: Optional[List[float]] = None
    right_align_cols: Tuple[int, ...] = ()
    center_align_cols: Tuple[int, ...] = ()
    empty_message: str = "No table records available for this scope."


@dataclass(frozen=True)
class PillarFindingItem:
    category: str
    statement: str
    evidence: str = ""


@dataclass(frozen=True)
class MetricDefinitionItem:
    metric: str
    definition: str


@dataclass
class PillarReportPayload:
    pillar_key: str
    pillar_name: str
    short_code: str
    scope_type: str  # ECOSYSTEM | PILLAR | SECTION
    report_type: str
    section_type: Optional[str]
    section_id: Optional[str]
    section_name: Optional[str]
    period_preset: str
    period_start_utc: Optional[datetime]
    period_end_utc: Optional[datetime]
    period_display: str
    applied_filters: Dict[str, Any]
    selected_components: List[str]
    title: str
    as_of_utc: datetime
    executive_overview: str
    kpis: List[PillarKpiItem] = field(default_factory=list)
    charts: List[PillarChartSpec] = field(default_factory=list)
    tables: List[PillarTableSpec] = field(default_factory=list)
    findings: List[PillarFindingItem] = field(default_factory=list)
    metric_definitions: List[MetricDefinitionItem] = field(default_factory=list)
    data_limitations: List[str] = field(default_factory=list)
    snapshot_metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResolvedGenerationContext:
    scope_type: str
    pillar_key: Optional[str]
    pillar_name: Optional[str]
    report_type: str
    section_type: Optional[str]
    section_id: Optional[str]
    section_name: Optional[str]
    period_preset: str
    period_start_utc: Optional[datetime]
    period_end_utc: Optional[datetime]
    period_display: str
    applied_filters: Dict[str, Any]
    selected_components: List[str]
    title: str
    as_of_utc: datetime


class BasePillarReportProvider(ABC):
    """
    Standardized contract implemented by every operational VYASAᴺ pillar provider.
    Adding a new pillar requires ONLY implementing this interface and registering it
    in `PillarReportRegistry` — zero changes to the PDF builder or history service.
    """

    pillar_key: str
    pillar_name: str
    sanskrit_name: str
    short_code: str
    tagline: str
    domain_focus: str
    supports_sections: bool = True
    supports_date_filtering: bool = True
    date_filter_basis: str = ""
    display_order: int = 100

    @abstractmethod
    def get_report_types(self) -> List[PillarReportTypeOption]:
        raise NotImplementedError

    @abstractmethod
    def get_section_types(self) -> List[PillarFilterOptionItem]:
        raise NotImplementedError

    @abstractmethod
    def list_sections(self, db: Session) -> List[PillarSectionOption]:
        raise NotImplementedError

    @abstractmethod
    def get_filters(self, db: Session) -> List[PillarFilterDefinition]:
        raise NotImplementedError

    @abstractmethod
    def get_components(self) -> List[PillarComponentOption]:
        raise NotImplementedError

    @abstractmethod
    def get_known_limitations(self) -> List[str]:
        raise NotImplementedError

    @abstractmethod
    def resolve_and_validate_section(
        self,
        db: Session,
        section_type: Optional[str],
        section_id: Optional[str],
    ) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """
        Server-side validation of section_type and section_id.
        Returns (normalized_section_type, normalized_section_id, authoritative_section_name).
        Must raise HTTPException (400/404) if invalid.
        """
        raise NotImplementedError

    @abstractmethod
    def validate_filters(
        self,
        db: Session,
        raw_filters: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Normalizes and validates pillar-specific filter values."""
        raise NotImplementedError

    @abstractmethod
    def build_report_payload(
        self,
        db: Session,
        context: ResolvedGenerationContext,
    ) -> PillarReportPayload:
        """Executes verified pillar queries and returns a standardized PillarReportPayload."""
        raise NotImplementedError

    def describe(self, db: Session) -> PillarDescriptorSchema:
        return PillarDescriptorSchema(
            pillar_key=self.pillar_key,
            pillar_name=self.pillar_name,
            sanskrit_name=self.sanskrit_name,
            short_code=self.short_code,
            tagline=self.tagline,
            domain_focus=self.domain_focus,
            is_operational=True,
            supports_sections=self.supports_sections,
            supports_date_filtering=self.supports_date_filtering,
            date_filter_basis=self.date_filter_basis,
            report_types=self.get_report_types(),
            section_types=self.get_section_types(),
            sections=self.list_sections(db),
            filters=self.get_filters(db),
            components=self.get_components(),
            known_limitations=self.get_known_limitations(),
        )
