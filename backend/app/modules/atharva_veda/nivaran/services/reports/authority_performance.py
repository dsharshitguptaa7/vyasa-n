"""
Full Authority Performance Analysis Engine for Dean Executive Reports.

Strict Calculation Rules (Phase 3D):
1. Distinguish cases assigned during the reporting period (Assignment.assigned_at in period)
   from cases currently assigned (active Assignment / fallback Grievance.assigned_authority_id).
2. Never double-count the same grievance in unique case totals (deduplicate by grievance.id).
3. Use full Assignment history (nivaran_assignments) when available.
4. When active assignment history rows are absent and Grievance.assigned_authority_id fallback
   is used, explicitly label metrics via `ownership_basis` and `fallback_ownership_count`.
5. Compute resolution times strictly where reliable timestamps exist (resolved_at >= created_at,
   and authority Assignment.assigned_at <= resolved_at for authority handling duration).
6. Never fabricate historical authority performance or rankings.
7. Handle reassigned cases accurately (separate `reassigned_out_unique_count` and
   `period_assignment_handoff_count`).
"""
from typing import Any, Dict, List, Optional, Set
import uuid

from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    ExecutiveReportSectionType,
    ExecutiveReportType,
    GrievanceStatus,
    NivaranRole,
)
from app.modules.atharva_veda.nivaran.models.grievance import Grievance
from app.modules.atharva_veda.nivaran.services.reports.report_analytics import (
    classify_ageing_bucket,
    in_period,
    resolve_effective_owner_id,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ACTIVE_STATUSES,
    AGEING_BUCKETS,
    LONG_PENDING_THRESHOLD_DAYS,
    RESOLVED_OR_CLOSED_STATUSES,
    ResolvedReportConfig,
    format_duration_hours,
)
from app.modules.atharva_veda.nivaran.services.reports.report_data_loader import (
    LoadedEcosystemDataset,
    ensure_utc,
)


def _authority_section_label(
    auth: NivaranAuthority,
    dataset: LoadedEcosystemDataset,
) -> str:
    for sc in dataset.subject_clusters:
        if sc.assistant_dean_id == auth.id:
            return f"Subject Cluster {sc.cluster_number}: {sc.name}"
    for gc in dataset.grievance_clusters:
        if gc.associate_dean_id == auth.id:
            return f"Grievance Cluster {gc.cluster_number}: {gc.name}"
    fixed_cats = [c.name.replace("_", " ") for c in dataset.categories if c.fixed_authority_id == auth.id]
    if fixed_cats:
        return f"Fixed: {', '.join(fixed_cats[:2])}"
    return auth.department or "Office of R&D"


def _is_authority_relevant_to_section(
    auth: NivaranAuthority,
    dataset: LoadedEcosystemDataset,
    config: ResolvedReportConfig,
    touched_auth_ids: Set[uuid.UUID],
) -> bool:
    if config.report_type == ExecutiveReportType.OVERALL:
        return auth.is_active or (auth.id in touched_auth_ids)

    if auth.id in touched_auth_ids:
        return True

    if config.section_type == ExecutiveReportSectionType.SUBJECT_CLUSTER:
        sc = dataset.subject_cluster_map.get(config.section_id)
        if sc and sc.assistant_dean_id == auth.id:
            return True
    elif config.section_type == ExecutiveReportSectionType.GRIEVANCE_CLUSTER:
        gc = dataset.grievance_cluster_map.get(config.section_id)
        if gc and gc.associate_dean_id == auth.id:
            return True
    elif config.section_type == ExecutiveReportSectionType.CATEGORY:
        cat = dataset.category_map.get(config.section_id)
        if cat and cat.fixed_authority_id == auth.id:
            return True

    # Dean & Manager retain institutional oversight on section reports if active
    return False


def compute_authority_performance(
    dataset: LoadedEcosystemDataset,
    config: ResolvedReportConfig,
) -> Dict[str, Any]:
    p_start = config.period_start_utc
    p_end = config.period_end_utc
    as_of_utc = config.as_of_utc

    scoped = dataset.scoped_grievances
    scoped_map: Dict[uuid.UUID, Grievance] = {g.id: g for g in scoped}

    # Pre-index per authority using deduplicated grievance sets
    period_assigned_unique: Dict[uuid.UUID, Set[uuid.UUID]] = {}
    period_assignment_events: Dict[uuid.UUID, int] = {}
    period_reassigned_out_unique: Dict[uuid.UUID, Set[uuid.UUID]] = {}
    current_active_unique: Dict[uuid.UUID, Set[uuid.UUID]] = {}
    fallback_ownership_unique: Dict[uuid.UUID, Set[uuid.UUID]] = {}
    period_resolved_unique: Dict[uuid.UUID, Set[uuid.UUID]] = {}
    period_handling_hours: Dict[uuid.UUID, List[float]] = {}
    period_lifecycle_hours: Dict[uuid.UUID, List[float]] = {}

    total_assignments_present = 0
    total_fallback_active = 0

    for g in scoped:
        assigns = dataset.assignments_by_grievance.get(g.id, [])
        total_assignments_present += len(assigns)

        for a in assigns:
            if in_period(a.assigned_at, p_start, p_end):
                period_assigned_unique.setdefault(a.authority_id, set()).add(g.id)
                period_assignment_events[a.authority_id] = (
                    period_assignment_events.get(a.authority_id, 0) + 1
                )
            if a.unassigned_at is not None and in_period(a.unassigned_at, p_start, p_end):
                period_reassigned_out_unique.setdefault(a.authority_id, set()).add(g.id)

        if g.status in ACTIVE_STATUSES:
            owner_id, used_fallback = resolve_effective_owner_id(g, dataset)
            if owner_id:
                current_active_unique.setdefault(owner_id, set()).add(g.id)
                if used_fallback:
                    total_fallback_active += 1
                    fallback_ownership_unique.setdefault(owner_id, set()).add(g.id)

        if g.resolved_by_authority_id and g.resolved_at is not None and in_period(g.resolved_at, p_start, p_end):
            auth_id = g.resolved_by_authority_id
            period_resolved_unique.setdefault(auth_id, set()).add(g.id)

            r_at = ensure_utc(g.resolved_at)
            c_at = ensure_utc(g.created_at)
            if r_at and c_at and r_at >= c_at:
                period_lifecycle_hours.setdefault(auth_id, []).append(
                    (r_at - c_at).total_seconds() / 3600.0
                )

            # Find matching assignment for this authority on this grievance
            matching_assigns = [
                a for a in assigns
                if a.authority_id == auth_id and a.assigned_at is not None
            ]
            if matching_assigns and r_at:
                # Use latest assignment prior to or at resolution
                prior_assigns = [
                    a for a in matching_assigns
                    if (a_dt := ensure_utc(a.assigned_at)) is not None and a_dt <= r_at
                ]
                chosen = prior_assigns[-1] if prior_assigns else None
                if chosen:
                    a_dt = ensure_utc(chosen.assigned_at)
                    if a_dt and r_at >= a_dt:
                        period_handling_hours.setdefault(auth_id, []).append(
                            (r_at - a_dt).total_seconds() / 3600.0
                        )

    touched_auth_ids: Set[uuid.UUID] = (
        set(period_assigned_unique.keys())
        | set(current_active_unique.keys())
        | set(period_resolved_unique.keys())
        | set(period_reassigned_out_unique.keys())
    )

    total_current_active_scope = sum(1 for g in scoped if g.status in ACTIVE_STATUSES)

    authority_rows: List[Dict[str, Any]] = []
    for auth in dataset.authorities:
        if not _is_authority_relevant_to_section(auth, dataset, config, touched_auth_ids):
            continue

        p_assigned_ids = period_assigned_unique.get(auth.id, set())
        p_reassigned_out_ids = period_reassigned_out_unique.get(auth.id, set())
        c_active_ids = current_active_unique.get(auth.id, set())
        p_resolved_ids = period_resolved_unique.get(auth.id, set())
        fallback_ids = fallback_ownership_unique.get(auth.id, set())

        # Unique cases handled/touched in period (assigned in period OR resolved in period OR currently active)
        unique_period_engaged = p_assigned_ids | p_resolved_ids | p_reassigned_out_ids
        # Active breakdown
        pending_cnt = 0
        in_progress_cnt = 0
        awaiting_info_cnt = 0
        escalated_cnt = 0
        reopened_cnt = 0
        long_pending_cnt = 0
        age_buckets: Dict[str, int] = {b[2]: 0 for b in AGEING_BUCKETS}
        active_ages_hours: List[float] = []

        for gid in c_active_ids:
            g = scoped_map[gid]
            if g.status in {
                GrievanceStatus.SUBMITTED,
                GrievanceStatus.AI_PROCESSING,
                GrievanceStatus.PENDING_REVIEW,
                GrievanceStatus.ASSIGNED,
            }:
                pending_cnt += 1
            elif g.status == GrievanceStatus.IN_PROGRESS:
                in_progress_cnt += 1
            elif g.status == GrievanceStatus.AWAITING_INFORMATION:
                awaiting_info_cnt += 1
            elif g.status == GrievanceStatus.ESCALATED:
                escalated_cnt += 1
            elif g.status == GrievanceStatus.REOPENED:
                reopened_cnt += 1

            c_at = ensure_utc(g.created_at) or as_of_utc
            age_h = max(0.0, (as_of_utc - c_at).total_seconds() / 3600.0)
            active_ages_hours.append(age_h)
            age_d = int(age_h // 24.0)
            b_key, _ = classify_ageing_bucket(age_d)
            age_buckets[b_key] += 1
            if age_d > LONG_PENDING_THRESHOLD_DAYS:
                long_pending_cnt += 1

        handling_hrs = period_handling_hours.get(auth.id, [])
        lifecycle_hrs = period_lifecycle_hours.get(auth.id, [])
        avg_handling_h = round(sum(handling_hrs) / len(handling_hrs), 2) if handling_hrs else None
        avg_lifecycle_h = round(sum(lifecycle_hrs) / len(lifecycle_hrs), 2) if lifecycle_hrs else None
        avg_active_age_h = round(sum(active_ages_hours) / len(active_ages_hours), 2) if active_ages_hours else None

        # Resolution efficiency: resolved in period / unique cases engaged in period (when > 0)
        denom = len(unique_period_engaged)
        efficiency_pct = (
            round((len(p_resolved_ids) / denom) * 100.0, 1)
            if denom > 0
            else None
        )
        workload_share_pct = (
            round((len(c_active_ids) / total_current_active_scope) * 100.0, 1)
            if total_current_active_scope > 0
            else 0.0
        )

        # Ownership attribution label
        if len(fallback_ids) > 0 and len(p_assigned_ids) == 0:
            attribution = "CURRENT_OWNERSHIP_FALLBACK"
        elif len(fallback_ids) > 0:
            attribution = "MIXED_HISTORY_AND_FALLBACK"
        elif len(unique_period_engaged) > 0 or len(c_active_ids) > 0:
            attribution = "ASSIGNMENT_HISTORY"
        else:
            attribution = "NO_ACTIVITY"

        authority_rows.append(
            {
                "authority_id": str(auth.id),
                "name": auth.name_snapshot,
                "role": auth.role.value,
                "role_display": auth.role.value.replace("_", " ").title(),
                "designation": auth.designation or auth.role.value.replace("_", " ").title(),
                "section": _authority_section_label(auth, dataset),
                "is_active": auth.is_active,
                # Period activity
                "period_assigned_unique": len(p_assigned_ids),
                "period_assignment_events": period_assignment_events.get(auth.id, 0),
                "period_reassigned_out_unique": len(p_reassigned_out_ids),
                "period_resolved_unique": len(p_resolved_ids),
                "period_engaged_unique": denom,
                "resolution_efficiency_pct": efficiency_pct,
                # Current active workload
                "current_active_workload": len(c_active_ids),
                "current_pending": pending_cnt,
                "current_in_progress": in_progress_cnt,
                "current_awaiting_info": awaiting_info_cnt,
                "current_escalated": escalated_cnt,
                "current_reopened": reopened_cnt,
                "long_pending_over_30d": long_pending_cnt,
                "workload_share_pct": workload_share_pct,
                "pending_ageing_buckets": age_buckets,
                "avg_active_age_hours": avg_active_age_h,
                "avg_active_age_display": format_duration_hours(avg_active_age_h),
                # Resolution times (only when timestamps exist)
                "avg_handling_hours": avg_handling_h,
                "avg_handling_display": format_duration_hours(avg_handling_h),
                "handling_time_samples": len(handling_hrs),
                "avg_lifecycle_hours": avg_lifecycle_h,
                "avg_lifecycle_display": format_duration_hours(avg_lifecycle_h),
                "lifecycle_time_samples": len(lifecycle_hrs),
                # Provenance
                "fallback_ownership_count": len(fallback_ids),
                "ownership_basis": attribution,
            }
        )

    # Sort deterministically by current workload desc, then period assigned desc, then name asc (not a performance rank!)
    authority_rows.sort(
        key=lambda x: (-x["current_active_workload"], -x["period_assigned_unique"], x["name"])
    )

    return {
        "authorities": authority_rows,
        "total_authorities_evaluated": len(authority_rows),
        "authorities_with_active_workload": sum(1 for a in authority_rows if a["current_active_workload"] > 0),
        "authorities_without_cases": sum(
            1
            for a in authority_rows
            if a["current_active_workload"] == 0 and a["period_engaged_unique"] == 0
        ),
        "assignment_history_records_in_scope": total_assignments_present,
        "fallback_ownership_active_cases": total_fallback_active,
        "history_mode_note": (
            "Authority assignments and reassignments are computed from nivaran_assignments history."
            if total_fallback_active == 0
            else f"Assignment history used primarily; {total_fallback_active} active case(s) lacked an active Assignment row and were attributed via Grievance.assigned_authority_id current-ownership fallback."
        ),
    }
