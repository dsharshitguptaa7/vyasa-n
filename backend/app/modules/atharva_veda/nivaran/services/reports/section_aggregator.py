"""
Section-wise Aggregation Service for Dean Executive Reports.
Computes comparative metrics across Subject Clusters, Grievance Clusters, and Categories,
plus deep-dive sub-breakdowns for Individual Section Reports.
"""
from typing import Any, Dict, List, Optional
import uuid

from app.modules.atharva_veda.nivaran.models.enums import (
    ExecutiveReportSectionType,
    ExecutiveReportType,
    GrievanceStatus,
)
from app.modules.atharva_veda.nivaran.models.grievance import Grievance
from app.modules.atharva_veda.nivaran.services.reports.report_analytics import (
    in_period,
    resolve_effective_owner_id,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ACTIVE_STATUSES,
    LONG_PENDING_THRESHOLD_DAYS,
    RESOLVED_OR_CLOSED_STATUSES,
    ResolvedReportConfig,
    format_duration_hours,
)
from app.modules.atharva_veda.nivaran.services.reports.report_data_loader import (
    LoadedEcosystemDataset,
    ensure_utc,
)


def _aggregate_group_metrics(
    group_id: str,
    name: str,
    code_or_number: Optional[str],
    authority_name: Optional[str],
    grievances: List[Grievance],
    dataset: LoadedEcosystemDataset,
    config: ResolvedReportConfig,
) -> Dict[str, Any]:
    p_start = config.period_start_utc
    p_end = config.period_end_utc
    as_of_utc = config.as_of_utc

    received_period = [g for g in grievances if in_period(g.created_at, p_start, p_end)]
    resolved_period = [
        g for g in grievances if g.resolved_at is not None and in_period(g.resolved_at, p_start, p_end)
    ]
    assigned_period_cnt = 0
    for g in grievances:
        assigns = dataset.assignments_by_grievance.get(g.id, [])
        if any(in_period(a.assigned_at, p_start, p_end) for a in assigns):
            assigned_period_cnt += 1

    active_all = [g for g in grievances if g.status in ACTIVE_STATUSES]
    escalated_active = sum(1 for g in active_all if g.status == GrievanceStatus.ESCALATED)
    long_pending = 0
    for g in active_all:
        c_at = ensure_utc(g.created_at) or as_of_utc
        if ((as_of_utc - c_at).total_seconds() / 86400.0) > LONG_PENDING_THRESHOLD_DAYS:
            long_pending += 1

    cohort_resolved = sum(1 for g in received_period if g.status in RESOLVED_OR_CLOSED_STATUSES)
    cohort_res_rate = (
        round((cohort_resolved / len(received_period)) * 100.0, 1)
        if received_period
        else None
    )

    res_hours: List[float] = []
    for g in resolved_period:
        c_at = ensure_utc(g.created_at)
        r_at = ensure_utc(g.resolved_at)
        if c_at and r_at and r_at >= c_at:
            res_hours.append((r_at - c_at).total_seconds() / 3600.0)
    avg_res_h = round(sum(res_hours) / len(res_hours), 2) if res_hours else None

    return {
        "id": group_id,
        "name": name,
        "code_or_number": code_or_number,
        "authority_name": authority_name or "Unassigned",
        "total_all_time": len(grievances),
        "received_in_period": len(received_period),
        "assigned_in_period": assigned_period_cnt,
        "resolved_in_period": len(resolved_period),
        "cohort_resolved_count": cohort_resolved,
        "cohort_resolution_rate_pct": cohort_res_rate,
        "current_active": len(active_all),
        "current_escalated": escalated_active,
        "long_pending_over_30d": long_pending,
        "avg_resolution_hours": avg_res_h,
        "avg_resolution_display": format_duration_hours(avg_res_h),
    }


def compute_section_performance(
    dataset: LoadedEcosystemDataset,
    config: ResolvedReportConfig,
) -> Dict[str, Any]:
    """
    Computes comparative performance tables across Subject Clusters, Grievance Clusters,
    and Categories, and builds detailed sub-breakdowns when scoped to a single section.
    """
    scoped = dataset.scoped_grievances
    total_active_scope = sum(1 for g in scoped if g.status in ACTIVE_STATUSES)

    # 1. Subject Cluster Performance
    by_sc: Dict[uuid.UUID, List[Grievance]] = {sc.id: [] for sc in dataset.subject_clusters}
    for g in scoped:
        sub = dataset.subject_map.get(g.subject_id)
        if sub and sub.subject_cluster_id in by_sc:
            by_sc[sub.subject_cluster_id].append(g)

    subject_cluster_rows: List[Dict[str, Any]] = []
    for sc in dataset.subject_clusters:
        if (
            config.report_type == ExecutiveReportType.SECTION
            and config.section_type == ExecutiveReportSectionType.SUBJECT_CLUSTER
            and sc.id != config.section_id
        ):
            continue
        auth = dataset.authority_map.get(sc.assistant_dean_id) if sc.assistant_dean_id else None
        row = _aggregate_group_metrics(
            group_id=str(sc.id),
            name=sc.name,
            code_or_number=f"SC-{sc.cluster_number}",
            authority_name=auth.name_snapshot if auth else "Unassigned",
            grievances=by_sc.get(sc.id, []),
            dataset=dataset,
            config=config,
        )
        row["workload_share_pct"] = (
            round((row["current_active"] / total_active_scope) * 100.0, 1)
            if total_active_scope > 0
            else 0.0
        )
        subject_cluster_rows.append(row)

    # 2. Grievance Cluster Performance (plus explicit Unclustered/Direct row if needed)
    by_gc: Dict[Optional[uuid.UUID], List[Grievance]] = {gc.id: [] for gc in dataset.grievance_clusters}
    unclustered: List[Grievance] = []
    for g in scoped:
        eff_cat_id = g.final_category_id or g.category_id
        cat = dataset.category_map.get(eff_cat_id) if eff_cat_id else None
        if cat and cat.grievance_cluster_id and cat.grievance_cluster_id in by_gc:
            by_gc[cat.grievance_cluster_id].append(g)
        else:
            unclustered.append(g)

    grievance_cluster_rows: List[Dict[str, Any]] = []
    for gc in dataset.grievance_clusters:
        if (
            config.report_type == ExecutiveReportType.SECTION
            and config.section_type == ExecutiveReportSectionType.GRIEVANCE_CLUSTER
            and gc.id != config.section_id
        ):
            continue
        auth = dataset.authority_map.get(gc.associate_dean_id) if gc.associate_dean_id else None
        row = _aggregate_group_metrics(
            group_id=str(gc.id),
            name=gc.name,
            code_or_number=f"GC-{gc.cluster_number}",
            authority_name=auth.name_snapshot if auth else "Unassigned",
            grievances=by_gc.get(gc.id, []),
            dataset=dataset,
            config=config,
        )
        row["workload_share_pct"] = (
            round((row["current_active"] / total_active_scope) * 100.0, 1)
            if total_active_scope > 0
            else 0.0
        )
        grievance_cluster_rows.append(row)

    if unclustered and config.report_type == ExecutiveReportType.OVERALL:
        row = _aggregate_group_metrics(
            group_id="unclustered",
            name="Direct / Subject-Routed Categories",
            code_or_number="DIRECT",
            authority_name="Subject Asst. Deans / Fixed Authorities",
            grievances=unclustered,
            dataset=dataset,
            config=config,
        )
        row["workload_share_pct"] = (
            round((row["current_active"] / total_active_scope) * 100.0, 1)
            if total_active_scope > 0
            else 0.0
        )
        grievance_cluster_rows.append(row)

    # 3. Category Performance
    by_cat: Dict[uuid.UUID, List[Grievance]] = {c.id: [] for c in dataset.categories}
    for g in scoped:
        eff_cat_id = g.final_category_id or g.category_id
        if eff_cat_id and eff_cat_id in by_cat:
            by_cat[eff_cat_id].append(g)

    category_rows: List[Dict[str, Any]] = []
    for cat in dataset.categories:
        grvs = by_cat.get(cat.id, [])
        if config.report_type == ExecutiveReportType.SECTION and not grvs and (
            config.section_type != ExecutiveReportSectionType.CATEGORY or cat.id != config.section_id
        ):
            continue
        auth = dataset.authority_map.get(cat.fixed_authority_id) if cat.fixed_authority_id else None
        gc = dataset.grievance_cluster_map.get(cat.grievance_cluster_id) if cat.grievance_cluster_id else None
        owner_label = (
            auth.name_snapshot
            if auth
            else (f"GC-{gc.cluster_number}: {gc.name}" if gc else cat.routing_type.value)
        )
        row = _aggregate_group_metrics(
            group_id=str(cat.id),
            name=cat.name.replace("_", " "),
            code_or_number=cat.routing_type.value,
            authority_name=owner_label,
            grievances=grvs,
            dataset=dataset,
            config=config,
        )
        row["workload_share_pct"] = (
            round((row["current_active"] / total_active_scope) * 100.0, 1)
            if total_active_scope > 0
            else 0.0
        )
        category_rows.append(row)

    category_rows.sort(key=lambda x: (x["received_in_period"], x["current_active"], x["total_all_time"]), reverse=True)

    # 4. Individual Section Sub-Breakdown (e.g. Subjects within a Subject Cluster or Category)
    subject_breakdown: List[Dict[str, Any]] = []
    if config.report_type == ExecutiveReportType.SECTION:
        by_sub: Dict[uuid.UUID, List[Grievance]] = {}
        for g in scoped:
            by_sub.setdefault(g.subject_id, []).append(g)

        for sub in dataset.subjects:
            if (
                config.section_type == ExecutiveReportSectionType.SUBJECT_CLUSTER
                and sub.subject_cluster_id != config.section_id
            ):
                continue
            sub_grvs = by_sub.get(sub.id, [])
            if (
                config.section_type != ExecutiveReportSectionType.SUBJECT_CLUSTER
                and not sub_grvs
            ):
                continue
            sc = dataset.subject_cluster_map.get(sub.subject_cluster_id)
            asst_auth = (
                dataset.authority_map.get(sc.assistant_dean_id)
                if sc and sc.assistant_dean_id
                else None
            )
            subject_breakdown.append(
                _aggregate_group_metrics(
                    group_id=str(sub.id),
                    name=sub.name,
                    code_or_number=sub.code or "-",
                    authority_name=asst_auth.name_snapshot if asst_auth else "Unassigned",
                    grievances=sub_grvs,
                    dataset=dataset,
                    config=config,
                )
            )
        subject_breakdown.sort(key=lambda x: (x["received_in_period"], x["current_active"]), reverse=True)

    return {
        "subject_clusters": subject_cluster_rows,
        "grievance_clusters": grievance_cluster_rows,
        "categories": category_rows,
        "subject_breakdown": subject_breakdown,
    }
