"""
Report Configuration, Scope Validation, and IST Timezone Boundary Resolution
for Dean Executive Reports.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timezone import (
    IST,
    UTC,
    end_of_day_ist,
    now_ist,
    start_of_day_ist,
    to_ist,
    today_ist,
)
from app.modules.atharva_veda.nivaran.models.enums import (
    ExecutiveReportSectionType,
    ExecutiveReportType,
    GrievanceStatus,
)
from app.modules.atharva_veda.nivaran.models.grievance import Grievance
from app.modules.atharva_veda.nivaran.models.taxonomy import (
    Category,
    GrievanceCluster,
    Subject,
    SubjectCluster,
)
from app.modules.atharva_veda.nivaran.schemas.executive_report import (
    GenerateExecutiveReportRequest,
    ReportComponentOption,
    ReportPresetOption,
    ReportScopeSectionItem,
    ReportScopesResponse,
)

# Configurable pending case ageing buckets (Phase 3E)
AGEING_BUCKETS: List[Tuple[int, Optional[int], str, str]] = [
    (0, 7, "0-7d", "0–7 Days"),
    (8, 15, "8-15d", "8–15 Days"),
    (16, 30, "16-30d", "16–30 Days"),
    (31, 60, "31-60d", "31–60 Days"),
    (61, None, "60+d", "More than 60 Days"),
]

LONG_PENDING_THRESHOLD_DAYS = 30
EXECUTIVE_ATTENTION_DAYS = 7
HIGH_PRIORITY_ATTENTION_DAYS = 3

ACTIVE_STATUSES = {
    GrievanceStatus.SUBMITTED,
    GrievanceStatus.AI_PROCESSING,
    GrievanceStatus.PENDING_REVIEW,
    GrievanceStatus.ASSIGNED,
    GrievanceStatus.IN_PROGRESS,
    GrievanceStatus.AWAITING_INFORMATION,
    GrievanceStatus.ESCALATED,
    GrievanceStatus.REOPENED,
}

RESOLVED_OR_CLOSED_STATUSES = {
    GrievanceStatus.RESOLVED,
    GrievanceStatus.CLOSED,
}

PERIOD_PRESET_DEFINITIONS: List[ReportPresetOption] = [
    ReportPresetOption(
        key="LAST_7_DAYS",
        label="Last 7 Days",
        description="Trailing 7 IST calendar days through today",
    ),
    ReportPresetOption(
        key="LAST_30_DAYS",
        label="Last 30 Days",
        description="Trailing 30 IST calendar days through today",
    ),
    ReportPresetOption(
        key="LAST_90_DAYS",
        label="Last 90 Days",
        description="Trailing 90 IST calendar days through today",
    ),
    ReportPresetOption(
        key="CURRENT_MONTH",
        label="Current Month",
        description="1st of the current IST month through today",
    ),
    ReportPresetOption(
        key="CURRENT_QUARTER",
        label="Current Quarter",
        description="Start of current calendar quarter (IST) through today",
    ),
    ReportPresetOption(
        key="CURRENT_YEAR",
        label="Current Year",
        description="January 1st of current IST year through today",
    ),
    ReportPresetOption(
        key="ALL_TIME",
        label="All Time",
        description="Complete historical record since ecosystem inception",
    ),
    ReportPresetOption(
        key="CUSTOM",
        label="Custom Date Range",
        description="Explicit IST start and end calendar dates",
    ),
]

COMPONENT_DEFINITIONS: List[ReportComponentOption] = [
    ReportComponentOption(
        key="executive_summary",
        label="Executive Summary & KPI Overview",
        description="Core intake, resolution, backlog, and lifecycle indicators",
        default_selected=True,
    ),
    ReportComponentOption(
        key="grievance_analytics",
        label="Grievance Analytics & Trends",
        description="Status breakdown, priority mix, monthly velocity charts, and period comparison",
        default_selected=True,
    ),
    ReportComponentOption(
        key="section_performance",
        label="Section-wise Performance",
        description="Comparative metrics across Subject Clusters, Grievance Clusters, and Categories",
        default_selected=True,
    ),
    ReportComponentOption(
        key="authority_performance",
        label="Full Authority Performance Analysis",
        description="Assignment history, active workload, resolutions, turnaround time, and pending ageing per authority",
        default_selected=True,
    ),
    ReportComponentOption(
        key="pending_analysis",
        label="Pending Case & Ageing Analysis",
        description="Current backlog distribution across 0-7d, 8-15d, 16-30d, 31-60d, and >60d buckets",
        default_selected=True,
    ),
    ReportComponentOption(
        key="analytical_findings",
        label="Factual Analytical Findings",
        description="Evidence-backed observations derived strictly from computed database metrics",
        default_selected=True,
    ),
    ReportComponentOption(
        key="methodology",
        label="Methodology & Data Limitations",
        description="Explicit timestamp rules, metric definitions, and schema limitation disclosures",
        default_selected=True,
    ),
]


@dataclass(frozen=True)
class ResolvedReportConfig:
    report_type: ExecutiveReportType
    section_type: Optional[ExecutiveReportSectionType]
    section_id: Optional[uuid.UUID]
    section_name: Optional[str]
    period_preset: str
    period_start_utc: Optional[datetime]
    period_end_utc: Optional[datetime]
    period_display: str
    selected_components: List[str]
    title: str
    as_of_utc: datetime


def format_duration_hours(hours: Optional[float]) -> str:
    if hours is None:
        return "N/A"
    if hours <= 0:
        return "0h"
    total_minutes = int(round(hours * 60))
    if total_minutes < 60:
        return f"{total_minutes}m"
    days = total_minutes // 1440
    rem_hours = (total_minutes % 1440) // 60
    rem_mins = total_minutes % 60
    if days > 0:
        return f"{days}d {rem_hours}h"
    if rem_mins > 0:
        return f"{rem_hours}h {rem_mins}m"
    return f"{rem_hours}h"


def format_ist_dt(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    return to_ist(dt).strftime("%d %b %Y, %H:%M IST")


def format_ist_date(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    return to_ist(dt).strftime("%d %b %Y")


def resolve_reporting_period(
    period_preset: str,
    start_date: Optional[date],
    end_date: Optional[date],
    as_of_utc: Optional[datetime] = None,
) -> Tuple[Optional[datetime], Optional[datetime], str]:
    """
    Resolves reporting period into UTC instant bounds [period_start_utc, period_end_utc]
    based on Asia/Kolkata (IST) calendar dates.
    """
    now_utc_val = as_of_utc or datetime.now(UTC)
    now_ist_val = now_utc_val.astimezone(IST)
    today = now_ist_val.date()

    preset = (period_preset or "LAST_30_DAYS").strip().upper()

    if preset == "ALL_TIME":
        return None, now_utc_val, f"All Time (through {today.strftime('%d %b %Y')} IST)"

    if preset == "CUSTOM":
        if not start_date or not end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Both start_date and end_date are required when period_preset is 'CUSTOM'.",
            )
        if start_date > end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start_date cannot be later than end_date.",
            )
        if (end_date - start_date).days > 3650:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reporting period cannot exceed 10 years (3,650 days).",
            )
        s_ist = start_of_day_ist(start_date)
        e_ist = end_of_day_ist(end_date)
        return (
            s_ist.astimezone(UTC),
            e_ist.astimezone(UTC),
            f"{start_date.strftime('%d %b %Y')} – {end_date.strftime('%d %b %Y')} (IST)",
        )

    if preset == "LAST_7_DAYS":
        s_date = today - timedelta(days=6)
    elif preset == "LAST_30_DAYS":
        s_date = today - timedelta(days=29)
    elif preset == "LAST_90_DAYS":
        s_date = today - timedelta(days=89)
    elif preset == "CURRENT_MONTH":
        s_date = today.replace(day=1)
    elif preset == "CURRENT_QUARTER":
        q_start_month = ((today.month - 1) // 3) * 3 + 1
        s_date = today.replace(month=q_start_month, day=1)
    elif preset == "CURRENT_YEAR":
        s_date = today.replace(month=1, day=1)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported period_preset: '{period_preset}'.",
        )

    s_ist = start_of_day_ist(s_date)
    e_ist = end_of_day_ist(today)
    return (
        s_ist.astimezone(UTC),
        e_ist.astimezone(UTC),
        f"{s_date.strftime('%d %b %Y')} – {today.strftime('%d %b %Y')} (IST)",
    )


def validate_and_resolve_report_config(
    db: Session,
    payload: GenerateExecutiveReportRequest,
) -> ResolvedReportConfig:
    """
    Validates report scope, server-side section identifiers, date bounds, and title.
    Never trusts frontend-supplied section names.
    """
    as_of_utc = datetime.now(UTC)
    report_type = ExecutiveReportType(payload.report_type)
    section_type: Optional[ExecutiveReportSectionType] = None
    section_id: Optional[uuid.UUID] = None
    section_name: Optional[str] = None

    if report_type == ExecutiveReportType.SECTION:
        if not payload.section_type or not payload.section_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="section_type and section_id are required for an Individual Section Report.",
            )
        section_type = ExecutiveReportSectionType(payload.section_type)
        section_id = payload.section_id

        if section_type == ExecutiveReportSectionType.SUBJECT_CLUSTER:
            sc = db.get(SubjectCluster, section_id)
            if not sc:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Requested Subject Cluster section does not exist.",
                )
            section_name = f"Subject Cluster {sc.cluster_number}: {sc.name}"
        elif section_type == ExecutiveReportSectionType.GRIEVANCE_CLUSTER:
            gc = db.get(GrievanceCluster, section_id)
            if not gc:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Requested Grievance Cluster section does not exist.",
                )
            section_name = f"Grievance Cluster {gc.cluster_number}: {gc.name}"
        elif section_type == ExecutiveReportSectionType.CATEGORY:
            cat = db.get(Category, section_id)
            if not cat:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Requested Category section does not exist.",
                )
            section_name = f"Category: {cat.name.replace('_', ' ')}"
    else:
        if payload.section_type or payload.section_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="section_type and section_id must not be set for an Overall Ecosystem Report.",
            )

    period_start_utc, period_end_utc, period_display = resolve_reporting_period(
        period_preset=payload.period_preset,
        start_date=payload.start_date,
        end_date=payload.end_date,
        as_of_utc=as_of_utc,
    )

    custom_title = (payload.title or "").strip()
    if custom_title:
        title = custom_title[:255]
    elif report_type == ExecutiveReportType.OVERALL:
        title = f"NIVARAN Overall Ecosystem Executive Report ({period_display})"[:255]
    else:
        title = f"{section_name} — Executive Section Report ({period_display})"[:255]

    return ResolvedReportConfig(
        report_type=report_type,
        section_type=section_type,
        section_id=section_id,
        section_name=section_name,
        period_preset=payload.period_preset,
        period_start_utc=period_start_utc,
        period_end_utc=period_end_utc,
        period_display=period_display,
        selected_components=list(payload.selected_components),
        title=title,
        as_of_utc=as_of_utc,
    )


def get_available_report_scopes(db: Session) -> ReportScopesResponse:
    """
    Returns verified institutional sections (Subject Clusters, Grievance Clusters, Categories)
    with current grievance counts for scope selection in the Dean Dashboard.
    """
    subject_clusters = db.scalars(
        select(SubjectCluster).order_by(SubjectCluster.cluster_number.asc())
    ).all()
    grievance_clusters = db.scalars(
        select(GrievanceCluster).order_by(GrievanceCluster.cluster_number.asc())
    ).all()
    categories = db.scalars(select(Category).order_by(Category.name.asc())).all()
    subjects = db.scalars(select(Subject)).all()

    from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority

    authorities = db.scalars(select(NivaranAuthority)).all()
    auth_map = {a.id: a for a in authorities}
    sub_map = {s.id: s for s in subjects}
    cat_map = {c.id: c for c in categories}

    grievance_rows = db.execute(
        select(
            Grievance.id,
            Grievance.subject_id,
            Grievance.category_id,
            Grievance.final_category_id,
            Grievance.status,
        )
    ).all()

    sc_counts: Dict[uuid.UUID, Tuple[int, int]] = {}
    gc_counts: Dict[uuid.UUID, Tuple[int, int]] = {}
    cat_counts: Dict[uuid.UUID, Tuple[int, int]] = {}

    for row in grievance_rows:
        is_act = 1 if row.status in ACTIVE_STATUSES else 0
        sub = sub_map.get(row.subject_id)
        if sub and sub.subject_cluster_id:
            t, a = sc_counts.get(sub.subject_cluster_id, (0, 0))
            sc_counts[sub.subject_cluster_id] = (t + 1, a + is_act)

        eff_cat_id = row.final_category_id or row.category_id
        if eff_cat_id:
            t, a = cat_counts.get(eff_cat_id, (0, 0))
            cat_counts[eff_cat_id] = (t + 1, a + is_act)
            cat = cat_map.get(eff_cat_id)
            if cat and cat.grievance_cluster_id:
                gt, ga = gc_counts.get(cat.grievance_cluster_id, (0, 0))
                gc_counts[cat.grievance_cluster_id] = (gt + 1, ga + is_act)

    sc_items = [
        ReportScopeSectionItem(
            id=sc.id,
            section_type=ExecutiveReportSectionType.SUBJECT_CLUSTER.value,
            name=sc.name,
            code_or_number=f"Cluster {sc.cluster_number}",
            authority_name=(
                auth_map[sc.assistant_dean_id].name_snapshot
                if sc.assistant_dean_id and sc.assistant_dean_id in auth_map
                else "Unassigned"
            ),
            total_grievances=sc_counts.get(sc.id, (0, 0))[0],
            active_grievances=sc_counts.get(sc.id, (0, 0))[1],
            is_active=sc.is_active,
        )
        for sc in subject_clusters
    ]

    gc_items = [
        ReportScopeSectionItem(
            id=gc.id,
            section_type=ExecutiveReportSectionType.GRIEVANCE_CLUSTER.value,
            name=gc.name,
            code_or_number=f"Cluster {gc.cluster_number}",
            authority_name=(
                auth_map[gc.associate_dean_id].name_snapshot
                if gc.associate_dean_id and gc.associate_dean_id in auth_map
                else "Unassigned"
            ),
            total_grievances=gc_counts.get(gc.id, (0, 0))[0],
            active_grievances=gc_counts.get(gc.id, (0, 0))[1],
            is_active=gc.is_active,
        )
        for gc in grievance_clusters
    ]

    cat_items = [
        ReportScopeSectionItem(
            id=cat.id,
            section_type=ExecutiveReportSectionType.CATEGORY.value,
            name=cat.name.replace("_", " "),
            code_or_number=cat.routing_type.value,
            authority_name=(
                auth_map[cat.fixed_authority_id].name_snapshot
                if cat.fixed_authority_id and cat.fixed_authority_id in auth_map
                else None
            ),
            total_grievances=cat_counts.get(cat.id, (0, 0))[0],
            active_grievances=cat_counts.get(cat.id, (0, 0))[1],
            is_active=cat.is_active,
        )
        for cat in categories
    ]

    return ReportScopesResponse(
        subject_clusters=sc_items,
        grievance_clusters=gc_items,
        categories=cat_items,
        period_presets=PERIOD_PRESET_DEFINITIONS,
        components=COMPONENT_DEFINITIONS,
        timezone="Asia/Kolkata",
    )
