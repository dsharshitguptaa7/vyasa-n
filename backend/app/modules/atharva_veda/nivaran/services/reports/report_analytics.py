"""
Core Grievance Analytics, Monthly Trends, Period Comparisons, and Pending Case Ageing
Calculations for Dean Executive Reports.

Timestamp Rules (strictly separated):
1. Period Intake: Grievance.created_at in [period_start_utc, period_end_utc].
2. Period Resolutions: Grievance.resolved_at in [period_start_utc, period_end_utc].
3. Period Closures: Grievance.closed_at in [period_start_utc, period_end_utc].
4. Current Outstanding Backlog: Grievances in ACTIVE_STATUSES as of config.as_of_utc,
   evaluated independently of intake window (also reported separately as period cohort backlog).
5. Resolution Time: Computed strictly where both created_at and resolved_at exist
   and resolved_at >= created_at.
"""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import uuid

from app.core.timezone import IST, UTC, to_ist
from app.modules.atharva_veda.nivaran.models.enums import (
    GrievancePriority,
    GrievanceStatus,
)
from app.modules.atharva_veda.nivaran.models.grievance import Grievance
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ACTIVE_STATUSES,
    AGEING_BUCKETS,
    EXECUTIVE_ATTENTION_DAYS,
    HIGH_PRIORITY_ATTENTION_DAYS,
    LONG_PENDING_THRESHOLD_DAYS,
    RESOLVED_OR_CLOSED_STATUSES,
    ResolvedReportConfig,
    format_duration_hours,
    format_ist_date,
)
from app.modules.atharva_veda.nivaran.services.reports.report_data_loader import (
    LoadedEcosystemDataset,
    ensure_utc,
)


def in_period(
    ts: Optional[datetime],
    start_utc: Optional[datetime],
    end_utc: Optional[datetime],
) -> bool:
    dt = ensure_utc(ts)
    if dt is None:
        return False
    if start_utc is not None and dt < start_utc:
        return False
    if end_utc is not None and dt > end_utc:
        return False
    return True


def classify_ageing_bucket(age_days: int) -> Tuple[str, str]:
    for min_d, max_d, key, label in AGEING_BUCKETS:
        if max_d is None:
            if age_days >= min_d:
                return key, label
        elif min_d <= age_days <= max_d:
            return key, label
    return AGEING_BUCKETS[0][2], AGEING_BUCKETS[0][3]


def resolve_effective_owner_id(
    grievance: Grievance,
    dataset: LoadedEcosystemDataset,
) -> Tuple[Optional[uuid.UUID], bool]:
    """
    Returns (authority_id, used_fallback) for current ownership.
    Prefers active Assignment record; falls back to Grievance.assigned_authority_id
    when no active Assignment exists.
    """
    active_assign = dataset.active_assignment_by_grievance.get(grievance.id)
    if active_assign:
        return active_assign.authority_id, False
    if grievance.assigned_authority_id:
        return grievance.assigned_authority_id, True
    return None, False


def _compute_duration_stats(hours_list: List[float]) -> Dict[str, Any]:
    if not hours_list:
        return {
            "sample_count": 0,
            "avg_hours": None,
            "avg_display": "N/A",
            "median_hours": None,
            "median_display": "N/A",
            "min_hours": None,
            "min_display": "N/A",
            "max_hours": None,
            "max_display": "N/A",
        }
    sorted_h = sorted(hours_list)
    n = len(sorted_h)
    avg_h = sum(sorted_h) / n
    mid = n // 2
    median_h = (sorted_h[mid] + sorted_h[mid - 1]) / 2.0 if n % 2 == 0 else sorted_h[mid]
    return {
        "sample_count": n,
        "avg_hours": round(avg_h, 2),
        "avg_display": format_duration_hours(avg_h),
        "median_hours": round(median_h, 2),
        "median_display": format_duration_hours(median_h),
        "min_hours": round(sorted_h[0], 2),
        "min_display": format_duration_hours(sorted_h[0]),
        "max_hours": round(sorted_h[-1], 2),
        "max_display": format_duration_hours(sorted_h[-1]),
    }


def _iter_ist_months(start_utc: datetime, end_utc: datetime) -> List[Tuple[str, str]]:
    start_ist = start_utc.astimezone(IST)
    end_ist = end_utc.astimezone(IST)
    cur_y, cur_m = start_ist.year, start_ist.month
    end_y, end_m = end_ist.year, end_ist.month
    months: List[Tuple[str, str]] = []
    while (cur_y, cur_m) <= (end_y, end_m):
        dt_ref = datetime(cur_y, cur_m, 1, tzinfo=IST)
        months.append((dt_ref.strftime("%Y-%m"), dt_ref.strftime("%b %Y")))
        if cur_m == 12:
            cur_y += 1
            cur_m = 1
        else:
            cur_m += 1
    return months


def compute_grievance_analytics(
    dataset: LoadedEcosystemDataset,
    config: ResolvedReportConfig,
) -> Dict[str, Any]:
    """
    Computes Executive Summary, Status/Priority distributions, Monthly Trends,
    Historical Period Comparison, Feedback Summary, and Pending Case Ageing.
    """
    as_of_utc = config.as_of_utc
    p_start = config.period_start_utc
    p_end = config.period_end_utc

    all_scoped = dataset.scoped_grievances

    # 1. Period Activity sets (strictly separated by event timestamp)
    received_in_period = [
        g for g in all_scoped if in_period(g.created_at, p_start, p_end)
    ]
    resolved_in_period = [
        g for g in all_scoped if g.resolved_at is not None and in_period(g.resolved_at, p_start, p_end)
    ]
    closed_in_period = [
        g for g in all_scoped if g.closed_at is not None and in_period(g.closed_at, p_start, p_end)
    ]

    # Data quality check: resolved/closed records missing resolved_at timestamp
    resolved_missing_ts_all = [
        g
        for g in all_scoped
        if g.status in RESOLVED_OR_CLOSED_STATUSES and g.resolved_at is None
    ]
    cohort_resolved_count = sum(
        1 for g in received_in_period if g.status in RESOLVED_OR_CLOSED_STATUSES
    )
    cohort_active_count = sum(
        1 for g in received_in_period if g.status in ACTIVE_STATUSES
    )

    # 2. Current Outstanding Backlog (as of generation instant, across entire selected scope)
    current_active_all = [g for g in all_scoped if g.status in ACTIVE_STATUSES]

    # Exact 10-status breakdown (period intake vs current scoped ecosystem)
    status_order = [s.value for s in GrievanceStatus]
    period_status_dist: Dict[str, int] = {s: 0 for s in status_order}
    for g in received_in_period:
        period_status_dist[g.status.value] = period_status_dist.get(g.status.value, 0) + 1

    scoped_status_dist: Dict[str, int] = {s: 0 for s in status_order}
    for g in all_scoped:
        scoped_status_dist[g.status.value] = scoped_status_dist.get(g.status.value, 0) + 1

    # Priority breakdown
    priority_order = [p.value for p in GrievancePriority]
    period_priority_dist: Dict[str, int] = {p: 0 for p in priority_order}
    for g in received_in_period:
        period_priority_dist[g.priority.value] = period_priority_dist.get(g.priority.value, 0) + 1

    active_priority_dist: Dict[str, int] = {p: 0 for p in priority_order}
    for g in current_active_all:
        active_priority_dist[g.priority.value] = active_priority_dist.get(g.priority.value, 0) + 1

    # Resolution rates (distinguish cohort rate vs period throughput)
    cohort_resolution_rate_pct = (
        round((cohort_resolved_count / len(received_in_period)) * 100.0, 1)
        if received_in_period
        else None
    )
    period_throughput_pct = (
        round((len(resolved_in_period) / len(received_in_period)) * 100.0, 1)
        if received_in_period
        else None
    )
    overall_scoped_resolved = sum(
        1 for g in all_scoped if g.status in RESOLVED_OR_CLOSED_STATUSES
    )
    overall_scoped_resolution_rate_pct = (
        round((overall_scoped_resolved / len(all_scoped)) * 100.0, 1)
        if all_scoped
        else None
    )

    # Resolution time (only where reliable created_at and resolved_at exist)
    period_res_hours: List[float] = []
    invalid_timestamp_order_count = 0
    for g in resolved_in_period:
        c_at = ensure_utc(g.created_at)
        r_at = ensure_utc(g.resolved_at)
        if c_at and r_at:
            if r_at >= c_at:
                period_res_hours.append((r_at - c_at).total_seconds() / 3600.0)
            else:
                invalid_timestamp_order_count += 1

    res_time_stats = _compute_duration_stats(period_res_hours)

    # Reopened & Escalated counts
    reopened_in_period_count = sum(
        1 for g in received_in_period if g.reopen_count > 0 or g.status == GrievanceStatus.REOPENED
    )
    current_escalated_count = sum(
        1 for g in current_active_all if g.status == GrievanceStatus.ESCALATED
    )
    current_awaiting_info_count = sum(
        1 for g in current_active_all if g.status == GrievanceStatus.AWAITING_INFORMATION
    )
    current_in_progress_count = sum(
        1 for g in current_active_all if g.status == GrievanceStatus.IN_PROGRESS
    )
    current_reopened_count = sum(
        1 for g in current_active_all if g.status == GrievanceStatus.REOPENED
    )
    current_pending_intake_triage = sum(
        1
        for g in current_active_all
        if g.status
        in {
            GrievanceStatus.SUBMITTED,
            GrievanceStatus.AI_PROCESSING,
            GrievanceStatus.PENDING_REVIEW,
            GrievanceStatus.ASSIGNED,
        }
    )

    # 3. Monthly Trends (IST calendar months)
    if p_start is not None and p_end is not None:
        trend_start = p_start
        trend_end = p_end
    else:
        timestamps = [ensure_utc(g.created_at) for g in all_scoped if g.created_at]
        timestamps.extend(ensure_utc(g.resolved_at) for g in all_scoped if g.resolved_at)
        trend_start = min(timestamps) if timestamps else (as_of_utc - timedelta(days=180))
        trend_end = as_of_utc

    month_slots = _iter_ist_months(trend_start, trend_end)
    # Keep at most last 24 months in chart/table for readability if span is huge, noting full span
    if len(month_slots) > 24:
        month_slots = month_slots[-24:]

    monthly_map: Dict[str, Dict[str, Any]] = {
        m_key: {
            "month_key": m_key,
            "month_label": m_label,
            "received_count": 0,
            "resolved_count": 0,
            "closed_count": 0,
            "net_change": 0,
        }
        for m_key, m_label in month_slots
    }

    for g in all_scoped:
        c_at = ensure_utc(g.created_at)
        if c_at and in_period(c_at, p_start, p_end):
            m_k = to_ist(c_at).strftime("%Y-%m")
            if m_k in monthly_map:
                monthly_map[m_k]["received_count"] += 1

        r_at = ensure_utc(g.resolved_at)
        if r_at and in_period(r_at, p_start, p_end):
            m_k = to_ist(r_at).strftime("%Y-%m")
            if m_k in monthly_map:
                monthly_map[m_k]["resolved_count"] += 1

        cl_at = ensure_utc(g.closed_at)
        if cl_at and in_period(cl_at, p_start, p_end):
            m_k = to_ist(cl_at).strftime("%Y-%m")
            if m_k in monthly_map:
                monthly_map[m_k]["closed_count"] += 1

    monthly_trends: List[Dict[str, Any]] = []
    for m_key, _ in month_slots:
        row = monthly_map[m_key]
        row["net_change"] = row["received_count"] - row["resolved_count"]
        monthly_trends.append(row)

    # 4. Prior Period Comparison (only when bounded period_start exists)
    period_comparison: Optional[Dict[str, Any]] = None
    if p_start is not None and p_end is not None:
        span = p_end - p_start
        prev_end = p_start - timedelta(microseconds=1)
        prev_start = prev_end - span

        prev_received = [g for g in all_scoped if in_period(g.created_at, prev_start, prev_end)]
        prev_resolved = [
            g for g in all_scoped if g.resolved_at is not None and in_period(g.resolved_at, prev_start, prev_end)
        ]
        prev_res_hours = []
        for g in prev_resolved:
            c_at = ensure_utc(g.created_at)
            r_at = ensure_utc(g.resolved_at)
            if c_at and r_at and r_at >= c_at:
                prev_res_hours.append((r_at - c_at).total_seconds() / 3600.0)
        prev_avg_h = round(sum(prev_res_hours) / len(prev_res_hours), 2) if prev_res_hours else None

        def pct_delta(curr: int, prev: int) -> Optional[float]:
            if prev == 0:
                return None
            return round(((curr - prev) / prev) * 100.0, 1)

        period_comparison = {
            "supported": True,
            "previous_period_label": f"{format_ist_date(prev_start)} – {format_ist_date(prev_end)}",
            "current_received": len(received_in_period),
            "previous_received": len(prev_received),
            "received_delta": len(received_in_period) - len(prev_received),
            "received_pct_change": pct_delta(len(received_in_period), len(prev_received)),
            "current_resolved": len(resolved_in_period),
            "previous_resolved": len(prev_resolved),
            "resolved_delta": len(resolved_in_period) - len(prev_resolved),
            "resolved_pct_change": pct_delta(len(resolved_in_period), len(prev_resolved)),
            "current_avg_resolution_hours": res_time_stats["avg_hours"],
            "previous_avg_resolution_hours": prev_avg_h,
            "current_avg_resolution_display": res_time_stats["avg_display"],
            "previous_avg_resolution_display": format_duration_hours(prev_avg_h),
        }

    # 5. Pending Case Ageing Analysis (on current_active_all as of config.as_of_utc)
    ageing_bucket_counts: Dict[str, Dict[str, Any]] = {
        b_key: {
            "bucket_key": b_key,
            "label": b_label,
            "count": 0,
            "percentage": 0.0,
            "high_critical_count": 0,
        }
        for _, _, b_key, b_label in AGEING_BUCKETS
    }
    pending_by_subject_cluster: Dict[str, int] = {}
    pending_by_grievance_cluster: Dict[str, int] = {}
    pending_by_authority: Dict[str, int] = {}
    long_pending_cases: List[Dict[str, Any]] = []
    attention_threshold_count = 0

    for g in current_active_all:
        c_at = ensure_utc(g.created_at) or as_of_utc
        age_hours = max(0.0, (as_of_utc - c_at).total_seconds() / 3600.0)
        age_days = int(age_hours // 24.0)

        b_key, _ = classify_ageing_bucket(age_days)
        ageing_bucket_counts[b_key]["count"] += 1
        if g.priority in {GrievancePriority.HIGH, GrievancePriority.CRITICAL}:
            ageing_bucket_counts[b_key]["high_critical_count"] += 1

        if (
            age_days >= EXECUTIVE_ATTENTION_DAYS
            or (
                g.priority in {GrievancePriority.HIGH, GrievancePriority.CRITICAL}
                and age_days >= HIGH_PRIORITY_ATTENTION_DAYS
            )
            or g.status in {GrievanceStatus.ESCALATED, GrievanceStatus.REOPENED}
        ):
            attention_threshold_count += 1

        # Section breakdown
        sub = dataset.subject_map.get(g.subject_id)
        sc = dataset.subject_cluster_map.get(sub.subject_cluster_id) if sub else None
        sc_label = f"Cluster {sc.cluster_number}: {sc.name}" if sc else "Unassigned Subject Cluster"
        pending_by_subject_cluster[sc_label] = pending_by_subject_cluster.get(sc_label, 0) + 1

        eff_cat_id = g.final_category_id or g.category_id
        cat = dataset.category_map.get(eff_cat_id) if eff_cat_id else None
        gc = (
            dataset.grievance_cluster_map.get(cat.grievance_cluster_id)
            if cat and cat.grievance_cluster_id
            else None
        )
        gc_label = (
            f"Cluster {gc.cluster_number}: {gc.name}"
            if gc
            else f"Direct / {cat.routing_type.value if cat else 'Unclustered'}"
        )
        pending_by_grievance_cluster[gc_label] = pending_by_grievance_cluster.get(gc_label, 0) + 1

        owner_id, _ = resolve_effective_owner_id(g, dataset)
        owner = dataset.authority_map.get(owner_id) if owner_id else None
        owner_label = (
            f"{owner.name_snapshot} ({owner.role.value.replace('_', ' ').title()})"
            if owner
            else "Unassigned / Central Intake"
        )
        pending_by_authority[owner_label] = pending_by_authority.get(owner_label, 0) + 1

        if age_days > LONG_PENDING_THRESHOLD_DAYS:
            long_pending_cases.append(
                {
                    "tracking_id": g.grievance_id,
                    "subject_cluster": sc_label,
                    "category": cat.name.replace("_", " ") if cat else "General",
                    "authority_name": owner.name_snapshot if owner else "Unassigned",
                    "authority_role": owner.role.value if owner else "-",
                    "status": g.status.value,
                    "priority": g.priority.value,
                    "age_days": age_days,
                    "age_display": format_duration_hours(age_hours),
                    "created_at_ist": format_ist_date(c_at),
                }
            )

    total_active = len(current_active_all)
    ageing_distribution: List[Dict[str, Any]] = []
    for _, _, b_key, _ in AGEING_BUCKETS:
        b = ageing_bucket_counts[b_key]
        b["percentage"] = round((b["count"] / total_active) * 100.0, 1) if total_active > 0 else 0.0
        ageing_distribution.append(b)

    long_pending_cases.sort(key=lambda x: x["age_days"], reverse=True)

    # 6. Applicant Feedback Summary (when available, zero PII)
    feedback_in_period = [
        fb
        for g in resolved_in_period
        if (fb := dataset.feedback_by_grievance.get(g.id)) is not None
    ]
    feedback_summary = {
        "response_count": len(feedback_in_period),
        "avg_rating": round(sum(f.rating for f in feedback_in_period) / len(feedback_in_period), 2)
        if feedback_in_period
        else None,
        "avg_timeliness": round(
            sum(f.timeliness_rating for f in feedback_in_period) / len(feedback_in_period), 2
        )
        if feedback_in_period
        else None,
        "avg_fairness": round(
            sum(f.fairness_rating for f in feedback_in_period) / len(feedback_in_period), 2
        )
        if feedback_in_period
        else None,
    }

    return {
        "executive_summary": {
            "period_received_count": len(received_in_period),
            "period_resolved_count": len(resolved_in_period),
            "period_closed_count": len(closed_in_period),
            "period_cohort_resolved_count": cohort_resolved_count,
            "period_cohort_still_active_count": cohort_active_count,
            "cohort_resolution_rate_pct": cohort_resolution_rate_pct,
            "period_throughput_ratio_pct": period_throughput_pct,
            "period_reopened_count": reopened_in_period_count,
            "avg_resolution_time_hours": res_time_stats["avg_hours"],
            "avg_resolution_time_display": res_time_stats["avg_display"],
            "median_resolution_time_hours": res_time_stats["median_hours"],
            "median_resolution_time_display": res_time_stats["median_display"],
            "resolution_time_sample_count": res_time_stats["sample_count"],
            # Current snapshot backlog across selected scope
            "all_time_scoped_total": len(all_scoped),
            "all_time_scoped_resolved_or_closed": overall_scoped_resolved,
            "all_time_scoped_resolution_rate_pct": overall_scoped_resolution_rate_pct,
            "current_outstanding_active": total_active,
            "current_pending_intake_triage": current_pending_intake_triage,
            "current_in_progress": current_in_progress_count,
            "current_awaiting_information": current_awaiting_info_count,
            "current_escalated": current_escalated_count,
            "current_reopened": current_reopened_count,
            "long_pending_over_30d_count": len(long_pending_cases),
            "attention_threshold_cases": attention_threshold_count,
            "overdue_supported": False,  # No sla_deadline/due_date column on nivaran_grievances
            "section_coverage_counts": {
                "subject_clusters": len(dataset.subject_clusters),
                "grievance_clusters": len(dataset.grievance_clusters),
                "categories": len(dataset.categories),
                "active_authorities": sum(1 for a in dataset.authorities if a.is_active),
            },
        },
        "status_distribution": {
            "period_intake": period_status_dist,
            "all_scoped": scoped_status_dist,
        },
        "priority_distribution": {
            "period_intake": period_priority_dist,
            "current_active": active_priority_dist,
        },
        "resolution_time_stats": res_time_stats,
        "monthly_trends": monthly_trends,
        "period_comparison": period_comparison,
        "feedback_summary": feedback_summary,
        "pending_analysis": {
            "total_current_active": total_active,
            "ageing_distribution": ageing_distribution,
            "by_subject_cluster": [
                {"name": k, "count": v}
                for k, v in sorted(pending_by_subject_cluster.items(), key=lambda x: x[1], reverse=True)
            ],
            "by_grievance_cluster": [
                {"name": k, "count": v}
                for k, v in sorted(pending_by_grievance_cluster.items(), key=lambda x: x[1], reverse=True)
            ],
            "by_authority": [
                {"name": k, "count": v}
                for k, v in sorted(pending_by_authority.items(), key=lambda x: x[1], reverse=True)
            ],
            "long_pending_threshold_days": LONG_PENDING_THRESHOLD_DAYS,
            "long_pending_count": len(long_pending_cases),
            "long_pending_cases": long_pending_cases[:25],
            "overdue_supported": False,
        },
        "data_quality": {
            "resolved_missing_timestamp_count": len(resolved_missing_ts_all),
            "invalid_timestamp_order_count": invalid_timestamp_order_count,
        },
    }
