"""
Factual Analytical Findings & Data Limitations Engine for Dean Executive Reports.
Every observation is strictly supported by computed numerical metrics.
Zero speculative conclusions or unsupported AI-generated claims.
"""
from typing import Any, Dict, List

from app.modules.atharva_veda.nivaran.models.enums import ExecutiveReportType
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    LONG_PENDING_THRESHOLD_DAYS,
    ResolvedReportConfig,
)


def generate_factual_findings(
    analytics: Dict[str, Any],
    section_perf: Dict[str, Any],
    authority_perf: Dict[str, Any],
    config: ResolvedReportConfig,
) -> Dict[str, Any]:
    findings: List[Dict[str, str]] = []
    limitations: List[str] = []

    summary = analytics["executive_summary"]
    pending = analytics["pending_analysis"]
    trends = analytics["monthly_trends"]
    comparison = analytics.get("period_comparison")

    received = summary["period_received_count"]
    resolved = summary["period_resolved_count"]
    active_total = summary["current_outstanding_active"]

    # 1. Volume & Intake vs Resolution Observation
    if received == 0 and active_total == 0:
        findings.append(
            {
                "category": "Caseload Volume",
                "headline": "No grievances recorded in selected scope and period",
                "evidence": (
                    f"0 grievances were received during {config.period_display}, "
                    f"and 0 active cases currently exist in the selected scope."
                ),
            }
        )
    else:
        net_delta = received - resolved
        direction = "net backlog expansion" if net_delta > 0 else ("net backlog reduction" if net_delta < 0 else "exact intake-resolution parity")
        findings.append(
            {
                "category": "Intake vs. Resolution Balance",
                "headline": f"Period activity shows {direction} ({net_delta:+d} cases)",
                "evidence": (
                    f"{received} grievance(s) were received in the reporting period while "
                    f"{resolved} grievance(s) were resolved (period throughput ratio: "
                    f"{summary['period_throughput_ratio_pct'] if summary['period_throughput_ratio_pct'] is not None else 'N/A'}%). "
                    f"Current outstanding active backlog across scope stands at {active_total} case(s)."
                ),
            }
        )

    # 2. Period-over-Period Trend
    if comparison and comparison.get("supported"):
        pct = comparison.get("received_pct_change")
        if pct is not None:
            trend_word = "increased" if pct > 0 else ("decreased" if pct < 0 else "remained unchanged")
            findings.append(
                {
                    "category": "Volume Trajectory",
                    "headline": f"Grievance intake {trend_word} by {abs(pct):.1f}% vs. prior period",
                    "evidence": (
                        f"Current period received {comparison['current_received']} case(s) compared to "
                        f"{comparison['previous_received']} case(s) in the immediately preceding window "
                        f"({comparison['previous_period_label']})."
                    ),
                }
            )
        elif comparison["current_received"] > 0 and comparison["previous_received"] == 0:
            findings.append(
                {
                    "category": "Volume Trajectory",
                    "headline": f"All {comparison['current_received']} period intake(s) occurred with zero prior-window baseline",
                    "evidence": (
                        f"The preceding comparison window ({comparison['previous_period_label']}) recorded 0 intakes."
                    ),
                }
            )

    # 3. Section-wise Workload & Resolution Observations (Overall reports)
    sc_rows = section_perf.get("subject_clusters", [])
    if config.report_type == ExecutiveReportType.OVERALL and sc_rows:
        active_sc = [r for r in sc_rows if r["current_active"] > 0]
        if active_sc:
            top_backlog_sc = max(active_sc, key=lambda r: r["current_active"])
            findings.append(
                {
                    "category": "Section Workload Concentration",
                    "headline": f"{top_backlog_sc['code_or_number']} ({top_backlog_sc['name']}) holds the highest active backlog",
                    "evidence": (
                        f"Currently holds {top_backlog_sc['current_active']} active case(s) "
                        f"({top_backlog_sc['workload_share_pct']}% of all active ecosystem cases), "
                        f"overseen by {top_backlog_sc['authority_name']}."
                    ),
                }
            )

        res_eligible_sc = [
            r for r in sc_rows
            if r["received_in_period"] > 0 and r["cohort_resolution_rate_pct"] is not None
        ]
        if res_eligible_sc:
            best_sc = max(res_eligible_sc, key=lambda r: (r["cohort_resolution_rate_pct"], r["received_in_period"]))
            findings.append(
                {
                    "category": "Section Resolution Performance",
                    "headline": f"{best_sc['code_or_number']} ({best_sc['name']}) achieved the highest period cohort resolution rate",
                    "evidence": (
                        f"Resolved {best_sc['cohort_resolved_count']} of {best_sc['received_in_period']} "
                        f"grievance(s) received in the period ({best_sc['cohort_resolution_rate_pct']}%)."
                    ),
                }
            )

    # 4. Pending Case Ageing & Long-Pending Observation
    if active_total > 0:
        over_30_cnt = pending["long_pending_count"]
        over_30_pct = round((over_30_cnt / active_total) * 100.0, 1)
        over_60_cnt = next(
            (b["count"] for b in pending["ageing_distribution"] if b["bucket_key"] == "60+d"),
            0,
        )
        findings.append(
            {
                "category": "Pending Case Ageing",
                "headline": f"{over_30_cnt} of {active_total} active case(s) ({over_30_pct}%) have exceeded {LONG_PENDING_THRESHOLD_DAYS} days",
                "evidence": (
                    f"Includes {over_60_cnt} case(s) pending for more than 60 days. "
                    f"Current active escalated cases: {summary['current_escalated']}; "
                    f"awaiting applicant/department information: {summary['current_awaiting_information']}."
                ),
            }
        )

    # 5. Authority Workload Concentration Observation
    auth_rows = authority_perf.get("authorities", [])
    active_auths = [a for a in auth_rows if a["current_active_workload"] > 0]
    if active_auths:
        top_auth = max(active_auths, key=lambda a: a["current_active_workload"])
        findings.append(
            {
                "category": "Authority Caseload Distribution",
                "headline": f"{top_auth['name']} ({top_auth['role_display']}) carries the largest active caseload",
                "evidence": (
                    f"Currently holds {top_auth['current_active_workload']} active case(s) "
                    f"({top_auth['workload_share_pct']}% of active scope workload), with "
                    f"{top_auth['long_pending_over_30d']} case(s) pending over {LONG_PENDING_THRESHOLD_DAYS} days."
                ),
            }
        )

    # 6. Resolution Turnaround Observation (only if sample exists)
    if summary["resolution_time_sample_count"] > 0:
        findings.append(
            {
                "category": "Resolution Turnaround",
                "headline": (
                    f"Average lifecycle resolution time is {summary['avg_resolution_time_display']} "
                    f"(median: {summary['median_resolution_time_display']})"
                ),
                "evidence": (
                    f"Computed across {summary['resolution_time_sample_count']} grievance(s) resolved "
                    f"in the reporting period with verified creation and resolution timestamps."
                ),
            }
        )
    else:
        findings.append(
            {
                "category": "Resolution Turnaround",
                "headline": "Insufficient timestamped resolutions to compute turnaround time",
                "evidence": "0 grievances with valid resolution timestamps occurred during the selected period.",
            }
        )

    # Explicit Data Limitations (verified from schema & dataset)
    limitations.append(
        "Statutory SLA / Overdue Deadlines: The `nivaran_grievances` schema does not store a per-grievance "
        "`sla_deadline` or `due_date` column (due dates exist only on evidentiary document requests). "
        "Accordingly, statutory overdue counts are not fabricated; instead, objective elapsed-ageing buckets "
        "(0–7d, 8–15d, 16–30d, 31–60d, >60d) and >30-day long-pending counts are reported."
    )

    dq = analytics.get("data_quality", {})
    if dq.get("resolved_missing_timestamp_count", 0) > 0:
        limitations.append(
            f"Missing Resolution Timestamps: {dq['resolved_missing_timestamp_count']} grievance(s) in RESOLVED/CLOSED "
            f"status lack a `resolved_at` timestamp and are excluded from period resolution-time averages."
        )
    if dq.get("invalid_timestamp_order_count", 0) > 0:
        limitations.append(
            f"Anomalous Timestamp Ordering: {dq['invalid_timestamp_order_count']} resolved record(s) had "
            "`resolved_at < created_at` and were excluded from turnaround duration averages."
        )
    if authority_perf.get("fallback_ownership_active_cases", 0) > 0:
        limitations.append(
            f"Ownership Fallback Attribution: {authority_perf['fallback_ownership_active_cases']} active case(s) "
            "lacked an active row in `nivaran_assignments` and were attributed using `Grievance.assigned_authority_id` "
            "(current-ownership basis)."
        )
    if not trends or all(t["received_count"] == 0 and t["resolved_count"] == 0 for t in trends):
        limitations.append(
            "Sparse Time-Series Data: No monthly intake or resolution events fell within the selected reporting window."
        )

    return {
        "findings": findings,
        "data_limitations": limitations,
    }
