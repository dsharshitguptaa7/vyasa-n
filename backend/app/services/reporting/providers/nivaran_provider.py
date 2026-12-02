"""
Atharva Veda — NIVARAN Reporting Provider.
Adapts the verified NIVARAN grievance ecosystem analytics, section-wise aggregations,
and authority performance services into the centralized VYASAⁿ reporting contract.
"""
from collections import defaultdict
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    ExecutiveReportSectionType,
    ExecutiveReportType,
    GrievancePriority,
    GrievanceStatus,
)
from app.modules.atharva_veda.nivaran.models.grievance import Grievance
from app.modules.atharva_veda.nivaran.models.taxonomy import (
    Category,
    GrievanceCluster,
    Subject,
    SubjectCluster,
)
from app.modules.atharva_veda.nivaran.services.reports.authority_performance import (
    compute_authority_performance,
)
from app.modules.atharva_veda.nivaran.services.reports.findings_engine import (
    generate_factual_findings,
)
from app.modules.atharva_veda.nivaran.services.reports.report_analytics import (
    compute_grievance_analytics,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ACTIVE_STATUSES,
    ResolvedReportConfig,
    format_duration_hours,
)
from app.modules.atharva_veda.nivaran.services.reports.report_data_loader import (
    LoadedEcosystemDataset,
    load_ecosystem_dataset,
)
from app.modules.atharva_veda.nivaran.services.reports.section_aggregator import (
    compute_section_performance,
)
from app.schemas.executive_report import (
    PillarComponentOption,
    PillarFilterDefinition,
    PillarFilterOptionItem,
    PillarReportTypeOption,
    PillarSectionOption,
)
from app.services.reporting.contracts import (
    BasePillarReportProvider,
    MetricDefinitionItem,
    PillarChartSeries,
    PillarChartSpec,
    PillarFindingItem,
    PillarKpiItem,
    PillarReportPayload,
    PillarTableSpec,
    ResolvedGenerationContext,
)


STATUS_LABELS: Dict[str, str] = {
    "SUBMITTED": "Submitted",
    "AI_PROCESSING": "AI Processing",
    "PENDING_REVIEW": "Pending Review",
    "ASSIGNED": "Assigned",
    "IN_PROGRESS": "In Progress",
    "AWAITING_INFORMATION": "Awaiting Information",
    "ESCALATED": "Escalated",
    "RESOLVED": "Resolved",
    "CLOSED": "Closed",
    "REOPENED": "Reopened",
}


class NivaranReportProvider(BasePillarReportProvider):
    pillar_key = "atharva_veda_nivaran"
    pillar_name = "Atharva Veda — NIVARAN"
    sanskrit_name = "निवारण"
    short_code = "NVR"
    tagline = "Institutional Grievance Redressal, Escalation & Authority Performance"
    domain_focus = "Grievances, resolution turnaround, cluster workload, authority accountability, and pending case ageing"
    supports_sections = True
    supports_date_filtering = True
    date_filter_basis = "Period activity uses Grievance.created_at / resolved_at (IST); active backlog reflects current open status."
    display_order = 10

    def get_report_types(self) -> List[PillarReportTypeOption]:
        return [
            PillarReportTypeOption(
                key="OVERALL",
                label="Complete NIVARAN Grievance Ecosystem",
                description="Consolidated grievance analytics across all Subject Clusters, Grievance Clusters, Categories, and Authorities.",
                requires_section=False,
            ),
            PillarReportTypeOption(
                key="SECTION",
                label="Individual NIVARAN Section / Cluster / Category",
                description="Scoped report for a specific Subject Cluster, Grievance Cluster, or Grievance Category.",
                requires_section=True,
            ),
        ]

    def get_section_types(self) -> List[PillarFilterOptionItem]:
        return [
            PillarFilterOptionItem(value="SUBJECT_CLUSTER", label="Academic Subject Cluster"),
            PillarFilterOptionItem(value="GRIEVANCE_CLUSTER", label="Domain Grievance Cluster"),
            PillarFilterOptionItem(value="CATEGORY", label="Grievance Category"),
        ]

    def list_sections(self, db: Session) -> List[PillarSectionOption]:
        subject_clusters = db.scalars(
            select(SubjectCluster).order_by(SubjectCluster.cluster_number.asc())
        ).all()
        grievance_clusters = db.scalars(
            select(GrievanceCluster).order_by(GrievanceCluster.cluster_number.asc())
        ).all()
        categories = db.scalars(select(Category).order_by(Category.name.asc())).all()
        subjects = db.scalars(select(Subject)).all()
        authorities = db.scalars(select(NivaranAuthority)).all()

        auth_map = {a.id: a for a in authorities}
        sub_map = {s.id: s for s in subjects}
        cat_map = {c.id: c for c in categories}

        # Multi-column select MUST use db.execute() so Row attributes remain accessible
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

        items: List[PillarSectionOption] = []
        for sc in subject_clusters:
            tot, act = sc_counts.get(sc.id, (0, 0))
            items.append(
                PillarSectionOption(
                    id=str(sc.id),
                    section_type="SUBJECT_CLUSTER",
                    section_type_label="Subject Cluster",
                    name=sc.name,
                    code_or_number=f"Cluster {sc.cluster_number}",
                    authority_name=(
                        auth_map[sc.assistant_dean_id].name_snapshot
                        if sc.assistant_dean_id and sc.assistant_dean_id in auth_map
                        else "Unassigned"
                    ),
                    total_records=tot,
                    active_records=act,
                    is_active=sc.is_active,
                )
            )
        for gc in grievance_clusters:
            tot, act = gc_counts.get(gc.id, (0, 0))
            items.append(
                PillarSectionOption(
                    id=str(gc.id),
                    section_type="GRIEVANCE_CLUSTER",
                    section_type_label="Grievance Cluster",
                    name=gc.name,
                    code_or_number=f"Cluster {gc.cluster_number}",
                    authority_name=(
                        auth_map[gc.associate_dean_id].name_snapshot
                        if gc.associate_dean_id and gc.associate_dean_id in auth_map
                        else "Unassigned"
                    ),
                    total_records=tot,
                    active_records=act,
                    is_active=gc.is_active,
                )
            )
        for cat in categories:
            tot, act = cat_counts.get(cat.id, (0, 0))
            items.append(
                PillarSectionOption(
                    id=str(cat.id),
                    section_type="CATEGORY",
                    section_type_label="Category",
                    name=cat.name.replace("_", " "),
                    code_or_number=cat.routing_type.value,
                    authority_name=(
                        auth_map[cat.fixed_authority_id].name_snapshot
                        if cat.fixed_authority_id and cat.fixed_authority_id in auth_map
                        else None
                    ),
                    total_records=tot,
                    active_records=act,
                    is_active=cat.is_active,
                )
            )
        return items

    def get_filters(self, db: Session) -> List[PillarFilterDefinition]:
        return [
            PillarFilterDefinition(
                key="status",
                label="Case Lifecycle Status",
                field_type="select",
                description="Optionally restrict analytics to grievances currently in one specific lifecycle status.",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All 10 Lifecycle Statuses")]
                + [
                    PillarFilterOptionItem(value=s.value, label=STATUS_LABELS.get(s.value, s.value))
                    for s in GrievanceStatus
                ],
            ),
            PillarFilterDefinition(
                key="priority",
                label="Priority Tier",
                field_type="select",
                description="Optionally restrict analysis to a specific severity tier.",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All Priority Levels")]
                + [
                    PillarFilterOptionItem(value=p.value, label=p.value.title())
                    for p in GrievancePriority
                ],
            ),
            PillarFilterDefinition(
                key="include_zero_case_authorities",
                label="Include Zero-Case Active Authorities",
                field_type="boolean",
                description="Display appointed authorities who currently have 0 assigned grievances in the performance table.",
                default_value=True,
            ),
        ]

    def get_components(self) -> List[PillarComponentOption]:
        return [
            PillarComponentOption(
                key="executive_summary",
                label="Executive Summary & KPI Overview",
                description="Period intake, resolutions, active backlog, and turnaround indicators",
                default_selected=True,
            ),
            PillarComponentOption(
                key="grievance_analytics",
                label="Grievance Analytics & Monthly Trends",
                description="10-state workflow breakdown, priority distribution, and monthly intake vs resolved velocity",
                default_selected=True,
            ),
            PillarComponentOption(
                key="section_performance",
                label="Section-wise Comparative Performance",
                description="Subject Clusters, Grievance Clusters, Categories, and subject-level breakdowns",
                default_selected=True,
            ),
            PillarComponentOption(
                key="authority_performance",
                label="Full Authority Performance Analysis",
                description="Unique period assignments vs live active workload, reassignments, handling times, and efficiency",
                default_selected=True,
            ),
            PillarComponentOption(
                key="pending_analysis",
                label="Pending Case & Ageing Analysis",
                description="Live open backlog across 0–7d, 8–15d, 16–30d, 31–60d, and >60d ageing buckets",
                default_selected=True,
            ),
            PillarComponentOption(
                key="analytical_findings",
                label="Factual Analytical Findings",
                description="Evidence-backed observations derived strictly from computed database metrics",
                default_selected=True,
            ),
            PillarComponentOption(
                key="methodology",
                label="Methodology & Data Limitations",
                description="Explicit timestamp rules, metric definitions, and SLA schema disclosures",
                default_selected=True,
            ),
        ]

    def get_known_limitations(self) -> List[str]:
        return [
            "No statutory SLA/due-date field (`sla_deadline`) exists on `nivaran_grievances`; pending ageing buckets (`>30d`, `>60d`) are reported instead of fabricated overdue flags.",
            "Period resolution turnaround excludes closed/resolved records lacking a `resolved_at` timestamp (disclosed explicitly in Data Quality).",
            "Applicant names, registration numbers, emails, and raw grievance descriptions are stripped for privacy governance.",
        ]

    def resolve_and_validate_section(
        self,
        db: Session,
        section_type: Optional[str],
        section_id: Optional[str],
    ) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        if not section_type or not section_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="section_type and section_id are required for an Individual NIVARAN Section Report.",
            )
        st = (section_type or "").strip().upper()
        if st not in ("SUBJECT_CLUSTER", "GRIEVANCE_CLUSTER", "CATEGORY"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="NIVARAN section_type must be 'SUBJECT_CLUSTER', 'GRIEVANCE_CLUSTER', or 'CATEGORY'.",
            )
        try:
            uid = uuid.UUID(str(section_id).strip())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="NIVARAN section_id must be a valid UUID.",
            )

        if st == "SUBJECT_CLUSTER":
            sc = db.get(SubjectCluster, uid)
            if not sc:
                raise HTTPException(status_code=404, detail="Requested Subject Cluster section does not exist.")
            return st, str(sc.id), f"Subject Cluster {sc.cluster_number}: {sc.name}"
        if st == "GRIEVANCE_CLUSTER":
            gc = db.get(GrievanceCluster, uid)
            if not gc:
                raise HTTPException(status_code=404, detail="Requested Grievance Cluster section does not exist.")
            return st, str(gc.id), f"Grievance Cluster {gc.cluster_number}: {gc.name}"
        cat = db.get(Category, uid)
        if not cat:
            raise HTTPException(status_code=404, detail="Requested Category section does not exist.")
        return st, str(cat.id), f"Category: {cat.name.replace('_', ' ')}"

    def validate_filters(
        self,
        db: Session,
        raw_filters: Dict[str, Any],
    ) -> Dict[str, Any]:
        clean: Dict[str, Any] = {}
        st_val = str(raw_filters.get("status") or "ALL").strip().upper()
        if st_val != "ALL":
            try:
                GrievanceStatus(st_val)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid NIVARAN status filter: '{st_val}'.",
                )
        clean["status"] = st_val

        pr_val = str(raw_filters.get("priority") or "ALL").strip().upper()
        if pr_val != "ALL":
            try:
                GrievancePriority(pr_val)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid NIVARAN priority filter: '{pr_val}'.",
                )
        clean["priority"] = pr_val

        inc_zero = raw_filters.get("include_zero_case_authorities", True)
        clean["include_zero_case_authorities"] = bool(inc_zero)
        return clean

    def build_report_payload(
        self,
        db: Session,
        context: ResolvedGenerationContext,
        preloaded_dataset: Optional[LoadedEcosystemDataset] = None,
    ) -> PillarReportPayload:
        legacy_report_type = (
            ExecutiveReportType.SECTION
            if context.scope_type == "SECTION"
            else ExecutiveReportType.OVERALL
        )
        legacy_section_type = (
            ExecutiveReportSectionType(context.section_type)
            if context.scope_type == "SECTION" and context.section_type
            else None
        )
        legacy_section_id = (
            uuid.UUID(context.section_id)
            if context.scope_type == "SECTION" and context.section_id
            else None
        )
        legacy_config = ResolvedReportConfig(
            report_type=legacy_report_type,
            section_type=legacy_section_type,
            section_id=legacy_section_id,
            section_name=context.section_name,
            period_preset=context.period_preset,
            period_start_utc=context.period_start_utc,
            period_end_utc=context.period_end_utc,
            period_display=context.period_display,
            selected_components=list(context.selected_components),
            title=context.title,
            as_of_utc=context.as_of_utc,
        )

        dataset = preloaded_dataset or load_ecosystem_dataset(db, legacy_config)

        # Apply optional pillar-specific filters cleanly without altering base dataset objects
        status_filter = context.applied_filters.get("status", "ALL")
        priority_filter = context.applied_filters.get("priority", "ALL")
        if status_filter != "ALL" or priority_filter != "ALL":
            filtered_g = [
                g
                for g in dataset.scoped_grievances
                if (status_filter == "ALL" or getattr(g.status, "value", str(g.status)) == status_filter)
                and (priority_filter == "ALL" or getattr(g.priority, "value", str(g.priority)) == priority_filter)
            ]
            filtered_ids = {g.id for g in filtered_g}
            dataset = LoadedEcosystemDataset(
                subject_clusters=dataset.subject_clusters,
                subjects=dataset.subjects,
                grievance_clusters=dataset.grievance_clusters,
                categories=dataset.categories,
                authorities=dataset.authorities,
                subject_cluster_map=dataset.subject_cluster_map,
                subject_map=dataset.subject_map,
                grievance_cluster_map=dataset.grievance_cluster_map,
                category_map=dataset.category_map,
                authority_map=dataset.authority_map,
                scoped_grievances=filtered_g,
                assignments_by_grievance={
                    gid: v for gid, v in dataset.assignments_by_grievance.items() if gid in filtered_ids
                },
                active_assignment_by_grievance={
                    gid: v for gid, v in dataset.active_assignment_by_grievance.items() if gid in filtered_ids
                },
                history_by_grievance={
                    gid: v for gid, v in dataset.history_by_grievance.items() if gid in filtered_ids
                },
                confirmations_by_grievance={
                    gid: v for gid, v in dataset.confirmations_by_grievance.items() if gid in filtered_ids
                },
                feedback_by_grievance={
                    gid: v for gid, v in dataset.feedback_by_grievance.items() if gid in filtered_ids
                },
            )

        analytics = compute_grievance_analytics(dataset, legacy_config)
        sec_perf = compute_section_performance(dataset, legacy_config)
        auth_perf = compute_authority_performance(dataset, legacy_config)
        findings_data = generate_factual_findings(analytics, sec_perf, auth_perf, legacy_config)

        ex = analytics["executive_summary"]
        cohort_rate = (
            f"{ex['cohort_resolution_rate_pct']}%"
            if ex.get("cohort_resolution_rate_pct") is not None
            else "N/A"
        )
        cum_rate = (
            f"{ex['all_time_scoped_resolution_rate_pct']}%"
            if ex.get("all_time_scoped_resolution_rate_pct") is not None
            else "N/A"
        )

        kpis = [
            PillarKpiItem(
                key="period_received_count",
                label="Period Intake",
                value=str(ex["period_received_count"]),
                subtext=f"Total scoped cumulative: {ex['all_time_scoped_total']}",
                tone="navy",
            ),
            PillarKpiItem(
                key="period_resolved_count",
                label="Resolved (Period)",
                value=str(ex["period_resolved_count"]),
                subtext=f"Closed in period: {ex['period_closed_count']}",
                tone="teal",
            ),
            PillarKpiItem(
                key="current_outstanding_active",
                label="Current Open Backlog",
                value=str(ex["current_outstanding_active"]),
                subtext=f">30d long-pending: {ex['long_pending_over_30d_count']}",
                tone="amber" if ex["long_pending_over_30d_count"] > 0 else "neutral",
            ),
            PillarKpiItem(
                key="cohort_resolution_rate_pct",
                label="Cohort Resolution Rate",
                value=cohort_rate,
                subtext=f"Cumulative lifecycle: {cum_rate}",
                tone="navy",
            ),
            PillarKpiItem(
                key="avg_resolution_hours",
                label="Mean Resolution Time",
                value=ex.get("avg_resolution_time_display") or "N/A",
                subtext=f"Median: {ex.get('median_resolution_time_display') or 'N/A'}",
                tone="neutral",
            ),
            PillarKpiItem(
                key="period_escalated_or_reopened",
                label="Escalated / Reopened (Live)",
                value=f"{ex['current_escalated']} / {ex['current_reopened']}",
                subtext=f"Feedback responses: {analytics['feedback_summary']['response_count']}",
                tone="maroon" if ex["current_escalated"] > 0 else "neutral",
            ),
        ]

        # Build charts using generic PillarChartSpec IR
        charts: List[PillarChartSpec] = []

        status_dist_dict = analytics.get("status_distribution", {})
        period_intake_map = status_dist_dict.get("period_intake", {})
        all_scoped_map = status_dist_dict.get("all_scoped", {})
        total_all_scoped_sum = sum(all_scoped_map.values())
        status_rows = [
            {
                "code": s.value,
                "label": STATUS_LABELS.get(s.value, s.value),
                "is_active_status": s in ACTIVE_STATUSES,
                "period_created": period_intake_map.get(s.value, 0),
                "total_scope": all_scoped_map.get(s.value, 0),
                "scope_share_pct": (
                    round((all_scoped_map.get(s.value, 0) / total_all_scoped_sum) * 100.0, 1)
                    if total_all_scoped_sum > 0
                    else 0.0
                ),
            }
            for s in GrievanceStatus
        ]
        non_zero_statuses = [s for s in status_rows if s["total_scope"] > 0]
        charts.append(
            PillarChartSpec(
                chart_id="nivaran_status_dist",
                component_key="grievance_analytics",
                title="Grievance Workflow Distribution (10 Verified Lifecycle States)",
                subtitle="Period-created cohort vs. total in-scope records across active and terminal statuses.",
                chart_type="horizontal_bar",
                categories=[s["label"] for s in non_zero_statuses],
                series=[
                    PillarChartSeries(
                        name="Total in Scope",
                        values=[float(s["total_scope"]) for s in non_zero_statuses],
                        color_hex="#0F2B48",
                    ),
                    PillarChartSeries(
                        name="Period Created",
                        values=[float(s["period_created"]) for s in non_zero_statuses],
                        color_hex="#0F766E",
                    ),
                ],
                empty_message="No grievance workflow records found in the selected scope.",
            )
        )

        monthly = analytics.get("monthly_trends", [])
        charts.append(
            PillarChartSpec(
                chart_id="nivaran_monthly_trends",
                component_key="grievance_analytics",
                title="Monthly Grievances Received vs. Resolved (IST)",
                subtitle="Compares monthly intake (`created_at`) against timestamped resolutions (`resolved_at`).",
                chart_type="grouped_bar",
                categories=[m["month_label"] for m in monthly],
                series=[
                    PillarChartSeries(
                        name="Received",
                        values=[float(m["received_count"]) for m in monthly],
                        color_hex="#0F2B48",
                    ),
                    PillarChartSeries(
                        name="Resolved",
                        values=[float(m["resolved_count"]) for m in monthly],
                        color_hex="#0F766E",
                    ),
                ],
                empty_message="No monthly grievance activity in the selected window.",
            )
        )

        sc_rows = sec_perf.get("subject_clusters", [])
        if context.scope_type != "SECTION" and sc_rows:
            charts.append(
                PillarChartSpec(
                    chart_id="nivaran_section_comparison",
                    component_key="section_performance",
                    title="Subject Cluster Comparison — Resolved vs. Open Backlog",
                    subtitle="Compares cumulative resolved/closed volume against currently open cases across Academic Clusters.",
                    chart_type="horizontal_bar",
                    categories=[f"{r['code_or_number']}: {r['name'][:22]}" for r in sc_rows],
                    series=[
                        PillarChartSeries(
                            name="Resolved / Closed",
                            values=[
                                float(max(0, r["total_all_time"] - r["current_active"]))
                                for r in sc_rows
                            ],
                            color_hex="#0F766E",
                        ),
                        PillarChartSeries(
                            name="Open Backlog",
                            values=[float(r["current_active"]) for r in sc_rows],
                            color_hex="#B45309",
                        ),
                    ],
                )
            )

        include_zero = context.applied_filters.get("include_zero_case_authorities", True)
        all_auths = auth_perf.get("authorities", [])
        auth_rows = (
            all_auths
            if include_zero
            else [
                a
                for a in all_auths
                if a["current_active_workload"] > 0
                or a["period_assigned_unique"] > 0
                or a["period_resolved_unique"] > 0
            ]
        )
        top_auths = sorted(
            auth_rows,
            key=lambda a: (a["current_active_workload"], a["period_assigned_unique"]),
            reverse=True,
        )[:12]
        charts.append(
            PillarChartSpec(
                chart_id="nivaran_authority_workload",
                component_key="authority_performance",
                title="Authority Workload vs. Period Resolutions (Unique Cases)",
                subtitle="Compares live active caseload (`assigned_to`) against unique resolutions completed during the reporting period.",
                chart_type="horizontal_bar",
                categories=[
                    f"{a['name'][:24]} ({a['role_display'][:12]})" for a in top_auths
                ],
                series=[
                    PillarChartSeries(
                        name="Active Backlog",
                        values=[float(a["current_active_workload"]) for a in top_auths],
                        color_hex="#B45309",
                    ),
                    PillarChartSeries(
                        name="Resolved (Period)",
                        values=[float(a["period_resolved_unique"]) for a in top_auths],
                        color_hex="#0F766E",
                    ),
                ],
                empty_message="No authority assignment records matched the selected scope.",
            )
        )

        age_rows = analytics.get("pending_analysis", {}).get("ageing_distribution", [])
        charts.append(
            PillarChartSpec(
                chart_id="nivaran_ageing_dist",
                component_key="pending_analysis",
                title="Live Open Backlog Ageing Distribution",
                subtitle="Calendar days elapsed in IST from `created_at` to report generation timestamp for all currently open cases.",
                chart_type="vertical_bar",
                categories=[b["label"] for b in age_rows],
                series=[
                    PillarChartSeries(
                        name="Open Cases",
                        values=[float(b["count"]) for b in age_rows],
                        color_hex="#5B1021",
                    ),
                ],
                empty_message="Zero active backlog cases pending at report generation time.",
            )
        )

        # Build detailed data tables
        tables: List[PillarTableSpec] = [
            PillarTableSpec(
                table_id="nivaran_status_table",
                component_key="grievance_analytics",
                title="Table 1: Grievance Status Distribution",
                subtitle="Distinguishes period-created volume from total historical volume and active backlog classification.",
                headers=["Status", "Class", "Period Created", "Total in Scope", "Share (%)"],
                rows=[
                    [
                        s["label"],
                        "Active" if s["is_active_status"] else "Terminal",
                        str(s["period_created"]),
                        str(s["total_scope"]),
                        f"{s['scope_share_pct']}%",
                    ]
                    for s in status_rows
                ],
                col_width_fractions=[0.30, 0.16, 0.18, 0.18, 0.18],
                right_align_cols=(2, 3, 4),
                center_align_cols=(1,),
            ),
            PillarTableSpec(
                table_id="nivaran_monthly_table",
                component_key="grievance_analytics",
                title="Table 2: Monthly Intake vs. Resolution Trend (IST)",
                subtitle="Monthly grievance inflow versus timestamped resolutions and net backlog delta.",
                headers=["Month (IST)", "Received", "Resolved", "Net Delta"],
                rows=[
                    [
                        m["month_label"],
                        str(m["received_count"]),
                        str(m["resolved_count"]),
                        f"{'+' if m['net_change'] > 0 else ''}{m['net_change']}",
                    ]
                    for m in monthly
                ],
                col_width_fractions=[0.34, 0.22, 0.22, 0.22],
                right_align_cols=(1, 2, 3),
                empty_message="No monthly trend data recorded in this period.",
            ),
        ]

        if sec_perf.get("subject_clusters"):
            tables.append(
                PillarTableSpec(
                    table_id="nivaran_sc_table",
                    component_key="section_performance",
                    title="Table 3: Academic Subject Cluster Performance",
                    subtitle="Subject cluster metrics overseen by Assistant Deans.",
                    headers=[
                        "Cluster",
                        "Overseeing Authority",
                        "Period Intake",
                        "Resolved (Total)",
                        "Open Backlog",
                        ">30d",
                        "Cohort Rate",
                    ],
                    rows=[
                        [
                            f"{r['code_or_number']}: {r['name']}",
                            r.get("authority_name") or "Unassigned",
                            str(r["received_in_period"]),
                            str(max(0, r["total_all_time"] - r["current_active"])),
                            str(r["current_active"]),
                            str(r["long_pending_over_30d"]),
                            f"{r['cohort_resolution_rate_pct']}%"
                            if r.get("cohort_resolution_rate_pct") is not None
                            else "N/A",
                        ]
                        for r in sec_perf["subject_clusters"]
                    ],
                    col_width_fractions=[0.26, 0.22, 0.10, 0.12, 0.11, 0.08, 0.11],
                    right_align_cols=(2, 3, 4, 5, 6),
                )
            )

        if sec_perf.get("grievance_clusters"):
            tables.append(
                PillarTableSpec(
                    table_id="nivaran_gc_table",
                    component_key="section_performance",
                    title="Table 4: Grievance Domain Cluster Breakdown (Including Unclustered Direct Routes)",
                    subtitle="Domain cluster reconciliation including categories routed directly outside Grievance Clusters.",
                    headers=[
                        "Cluster",
                        "Associate Dean",
                        "Period Intake",
                        "Resolved (Total)",
                        "Open Backlog",
                        "Cohort Rate",
                    ],
                    rows=[
                        [
                            f"{r['code_or_number']}: {r['name']}",
                            r.get("authority_name") or "Unassigned",
                            str(r["received_in_period"]),
                            str(max(0, r["total_all_time"] - r["current_active"])),
                            str(r["current_active"]),
                            f"{r['cohort_resolution_rate_pct']}%"
                            if r.get("cohort_resolution_rate_pct") is not None
                            else "N/A",
                        ]
                        for r in sec_perf["grievance_clusters"]
                    ],
                    col_width_fractions=[0.28, 0.24, 0.12, 0.13, 0.12, 0.11],
                    right_align_cols=(2, 3, 4, 5),
                )
            )

        if sec_perf.get("subject_breakdown"):
            tables.append(
                PillarTableSpec(
                    table_id="nivaran_subject_breakdown",
                    component_key="section_performance",
                    title="Table 5: Subject-wise Breakdown Within Selected Scope",
                    subtitle="Distribution across individual academic subjects matching the selected section.",
                    headers=["Subject", "Code", "Period Intake", "Total Scope", "Resolved", "Open"],
                    rows=[
                        [
                            r["name"],
                            r.get("code") or "—",
                            str(r["received_in_period"]),
                            str(r["total_all_time"]),
                            str(max(0, r["total_all_time"] - r["current_active"])),
                            str(r["current_active"]),
                        ]
                        for r in sec_perf["subject_breakdown"][:30]
                    ],
                    col_width_fractions=[0.36, 0.14, 0.13, 0.13, 0.12, 0.12],
                    right_align_cols=(2, 3, 4, 5),
                )
            )

        tables.append(
            PillarTableSpec(
                table_id="nivaran_authority_table",
                component_key="authority_performance",
                title="Table 6: Authority Performance & Deduplicated Workload Matrix",
                subtitle="Counts unique cases from `nivaran_assignments` (plus fallback current ownership where history rows are absent).",
                headers=[
                    "Authority",
                    "Role",
                    "Period Assigned",
                    "Active Load",
                    "Resolved",
                    "Reassigned Out",
                    ">30d Open",
                    "Avg Handle",
                    "Eff. %",
                ],
                rows=[
                    [
                        a["name"],
                        a["role_display"],
                        str(a["period_assigned_unique"]),
                        str(a["current_active_workload"]),
                        str(a["period_resolved_unique"]),
                        str(a["period_reassigned_out_unique"]),
                        str(a["long_pending_over_30d"]),
                        a.get("avg_handling_display") or "N/A",
                        f"{a['resolution_efficiency_pct']}%"
                        if a.get("resolution_efficiency_pct") is not None
                        else "N/A",
                    ]
                    for a in auth_rows
                ],
                col_width_fractions=[0.20, 0.14, 0.10, 0.09, 0.09, 0.10, 0.09, 0.10, 0.09],
                right_align_cols=(2, 3, 4, 5, 6, 7, 8),
                empty_message="No authorities matched the active filter criteria.",
            )
        )

        tables.append(
            PillarTableSpec(
                table_id="nivaran_ageing_table",
                component_key="pending_analysis",
                title="Table 7: Pending Case Ageing Distribution",
                subtitle="Ageing measured in IST calendar days from `Grievance.created_at` to report generation time.",
                headers=["Ageing Bucket", "Open Cases", "Share of Backlog (%)", "Severity Band"],
                rows=[
                    [
                        b["label"],
                        str(b["count"]),
                        f"{b['percentage']}%",
                        "High Attention (>30d)" if b["bucket_key"] in ("31-60d", "60+d") else "Standard Queue",
                    ]
                    for b in age_rows
                ],
                col_width_fractions=[0.30, 0.20, 0.22, 0.28],
                right_align_cols=(1, 2),
            )
        )

        findings = [
            PillarFindingItem(
                category=f.get("category", "Finding"),
                statement=f.get("headline") or f.get("statement") or "",
                evidence=f.get("evidence", ""),
            )
            for f in findings_data.get("findings", [])
        ]

        metric_defs = [
            MetricDefinitionItem(metric=m["metric"], definition=m["definition"])
            for m in findings_data.get("methodology_definitions", [])
        ]

        overview = (
            f"During {context.period_display}, NIVARAN recorded {ex['period_received_count']} new grievances "
            f"and {ex['period_resolved_count']} timestamped resolutions across {ex['all_time_scoped_total']} total "
            f"scoped records. Currently, {ex['current_outstanding_active']} active cases remain open in the institutional queue "
            f"({ex['long_pending_over_30d_count']} pending >30 days)."
        )

        return PillarReportPayload(
            pillar_key=self.pillar_key,
            pillar_name=self.pillar_name,
            short_code=self.short_code,
            scope_type=context.scope_type,
            report_type=context.report_type,
            section_type=context.section_type,
            section_id=context.section_id,
            section_name=context.section_name,
            period_preset=context.period_preset,
            period_start_utc=context.period_start_utc,
            period_end_utc=context.period_end_utc,
            period_display=context.period_display,
            applied_filters=context.applied_filters,
            selected_components=context.selected_components,
            title=context.title,
            as_of_utc=context.as_of_utc,
            executive_overview=overview,
            kpis=kpis,
            charts=charts,
            tables=tables,
            findings=findings,
            metric_definitions=metric_defs,
            data_limitations=findings_data.get("data_limitations", []),
            snapshot_metrics={
                "pillar_key": self.pillar_key,
                "executive_summary": ex,
                "data_quality": analytics.get("data_quality", {}),
                "pending_analysis": analytics.get("pending_analysis", {}),
                "feedback_summary": analytics.get("feedback_summary", {}),
                "section_counts": {
                    "subject_clusters": len(sec_perf.get("subject_clusters", [])),
                    "grievance_clusters": len(sec_perf.get("grievance_clusters", [])),
                    "categories": len(sec_perf.get("categories", [])),
                },
                "authority_count": len(auth_rows),
                "findings": findings_data.get("findings", []),
                "data_limitations": findings_data.get("data_limitations", []),
            },
        )
