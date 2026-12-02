"""
Ecosystem-Wide Cross-Pillar Executive Aggregator.
Combines verified analytics from every registered operational pillar provider
into a cohesive VYASAⁿ Institutional Dossier without mixing incompatible units
(e.g., never summing grievances + publications + INR sanctions into false indices).
"""
from typing import Any, Dict, List, Tuple
from sqlalchemy.orm import Session

from app.schemas.executive_report import PillarComponentOption, PillarReportTypeOption
from app.services.reporting.contracts import (
    MetricDefinitionItem,
    PillarFindingItem,
    PillarKpiItem,
    PillarReportPayload,
    PillarTableSpec,
    ResolvedGenerationContext,
)
from app.services.reporting.registry import PillarReportRegistry
from app.services.reporting.time_utils import format_inr


ECOSYSTEM_REPORT_TYPES: List[PillarReportTypeOption] = [
    PillarReportTypeOption(
        key="ECOSYSTEM_CONSOLIDATED",
        label="Complete VYASAⁿ Multi-Pillar Executive Dossier",
        description="Consolidated institutional intelligence across all active VYASAⁿ pillars without blending incompatible units.",
        requires_section=False,
    ),
]

ECOSYSTEM_COMPONENTS: List[PillarComponentOption] = [
    PillarComponentOption(
        key="executive_summary",
        label="Ecosystem Executive Overview & Cross-Pillar Matrix",
        description="Unified leadership KPI summary and structured cross-pillar activity matrix",
        default_selected=True,
    ),
    PillarComponentOption(
        key="pillar_chapters",
        label="Pillar-by-Pillar Charts & Operational Breakdowns",
        description="Primary visualizations and summary tables from every operational pillar",
        default_selected=True,
    ),
    PillarComponentOption(
        key="analytical_findings",
        label="Cross-Pillar Institutional Findings",
        description="Key verified findings collected across NIVARAN, SAMIKSHA, ANUDAAN, and Knowledge Centre",
        default_selected=True,
    ),
    PillarComponentOption(
        key="methodology",
        label="Methodology, Unit Boundaries & Data Limitations",
        description="Explicit separation of incompatible domain units and unimplemented pillar notices",
        default_selected=True,
    ),
]


def _summarize_pillar_row(payload: PillarReportPayload) -> Tuple[str, str, str]:
    snap = payload.snapshot_metrics or {}
    pk = payload.pillar_key

    if pk == "atharva_veda_nivaran":
        ex = snap.get("executive_summary", {})
        vol = f"{ex.get('period_received_count', 0)} received / {ex.get('period_resolved_count', 0)} resolved"
        bench = f"Open backlog: {ex.get('current_outstanding_active', 0)} ({ex.get('long_pending_over_30d_count', 0)} >30d)"
        lim = "No `sla_deadline` column on grievances"
        return vol, bench, lim

    if pk == "sama_veda_samiksha":
        vol = f"{snap.get('period_publications', 0)} period pubs ({snap.get('cumulative_publications', 0)} total)"
        bench = f"{snap.get('unique_researcher_profiles', 0)} researchers ({snap.get('verified_profiles', 0)} verified)"
        lim = "No citations / Scopus-WoS flags / native pub_year"
        return vol, bench, lim

    if pk == "yajur_veda_anudaan":
        vol = f"{snap.get('period_applications', 0)} period claims / {snap.get('period_sanctions_count', 0)} sanctions"
        bench = f"Sanctioned: {format_inr(snap.get('period_sanctioned_inr'))} | Verified: {format_inr(snap.get('period_verified_disbursements_count', 0) and snap.get('period_verified_disbursed_inr', 0))}"
        lim = "Sanctions & Disbursements tracked separately"
        return vol, bench, lim

    if pk == "knowledge_centre":
        vol = f"{snap.get('total_documents', 0)} policy docs ({snap.get('active_documents', 0)} active)"
        suff = snap.get("evidence_sufficiency_rate_pct")
        bench = f"Indexed chunks: {snap.get('indexed_chunks', 0)} | Sufficiency: {f'{suff}%' if suff is not None else 'N/A'}"
        lim = "Latency benchmarks are in-memory ephemeral"
        return vol, bench, lim

    return (
        f"{len(payload.kpis)} KPIs",
        payload.executive_overview[:55],
        f"{len(payload.data_limitations)} noted limitations",
    )


def build_ecosystem_report_payload(
    db: Session,
    registry: PillarReportRegistry,
    context: ResolvedGenerationContext,
) -> PillarReportPayload:
    providers = registry.list_providers()
    planned = registry.get_planned_pillar_notices()

    child_payloads: List[PillarReportPayload] = []
    for provider in providers:
        default_filters = provider.validate_filters(db, {})
        child_ctx = ResolvedGenerationContext(
            scope_type="PILLAR",
            pillar_key=provider.pillar_key,
            pillar_name=provider.pillar_name,
            report_type=provider.get_report_types()[0].key,
            section_type=None,
            section_id=None,
            section_name=None,
            period_preset=context.period_preset,
            period_start_utc=context.period_start_utc,
            period_end_utc=context.period_end_utc,
            period_display=context.period_display,
            applied_filters=default_filters,
            selected_components=[c.key for c in provider.get_components()],
            title=f"{provider.pillar_name} Summary",
            as_of_utc=context.as_of_utc,
        )
        child_payloads.append(provider.build_report_payload(db, child_ctx))

    # Headline Ecosystem KPIs (one authoritative metric per operational pillar, never summed across units!)
    kpis: List[PillarKpiItem] = [
        PillarKpiItem(
            key="active_pillars",
            label="Active Reporting Pillars",
            value=str(len(child_payloads)),
            subtext=f"Planned / unimplemented: {len(planned)} ({', '.join(p.pillar_name for p in planned) or 'None'})",
            tone="navy",
        )
    ]

    matrix_rows: List[List[str]] = []
    combined_charts = []
    combined_tables: List[PillarTableSpec] = []
    combined_findings: List[PillarFindingItem] = []
    combined_defs: List[MetricDefinitionItem] = [
        MetricDefinitionItem(
            metric="Non-Commingling Ecosystem Policy",
            definition="Grievance case counts (NIVARAN), research publications/researchers (SAMIKSHA), financial INR incentives (ANUDAAN), and knowledge chunks (Knowledge Centre) measure distinct institutional units and are never summed into synthetic composite scores.",
        )
    ]
    combined_limitations: List[str] = []
    pillar_snapshots: Dict[str, Any] = {}

    for cp in child_payloads:
        vol, bench, lim = _summarize_pillar_row(cp)
        provider_obj = registry.get(cp.pillar_key)
        matrix_rows.append([cp.pillar_name, provider_obj.domain_focus[:42], vol, bench, lim])
        pillar_snapshots[cp.pillar_key] = cp.snapshot_metrics

        # Surface lead KPI per pillar cleanly
        if cp.kpis:
            lead = cp.kpis[0]
            kpis.append(
                PillarKpiItem(
                    key=f"{cp.pillar_key}_{lead.key}",
                    label=f"{cp.short_code}: {lead.label}",
                    value=lead.value,
                    subtext=lead.subtext,
                    tone=lead.tone,
                )
            )

        # Include up to 2 flagship charts per pillar under `pillar_chapters`
        for ch in cp.charts[:2]:
            # Re-tag component_key cleanly so pillar_chapters controls visibility
            from dataclasses import replace

            combined_charts.append(
                replace(
                    ch,
                    component_key="pillar_chapters",
                    title=f"[{cp.short_code}] {ch.title}",
                )
            )

        # Include lead table per pillar under `pillar_chapters`
        if cp.tables:
            from dataclasses import replace

            combined_tables.append(
                replace(
                    cp.tables[0],
                    component_key="pillar_chapters",
                    title=f"[{cp.short_code}] {cp.tables[0].title}",
                )
            )

        for f in cp.findings[:2]:
            combined_findings.append(
                PillarFindingItem(
                    category=f"{cp.short_code} — {f.category}",
                    statement=f.statement,
                    evidence=f.evidence,
                )
            )

        for m in cp.metric_definitions:
            combined_defs.append(
                MetricDefinitionItem(metric=f"[{cp.short_code}] {m.metric}", definition=m.definition)
            )
        for dl in cp.data_limitations:
            combined_limitations.append(f"[{cp.short_code}] {dl}")

    for pp in planned:
        matrix_rows.append(
            [
                pp.pillar_name,
                "Planned Module Boundary",
                "0 records (Planned)",
                f"Status: {pp.status.title()}",
                pp.reason,
            ]
        )
        combined_limitations.append(f"[{pp.pillar_key}] {pp.reason}")

    overview_table = PillarTableSpec(
        table_id="ecosystem_pillar_matrix",
        component_key="executive_summary",
        title="Table 0: VYASAⁿ Cross-Pillar Activity & Governance Matrix",
        subtitle="Presents each operational pillar in its native domain units without combining incompatible metrics.",
        headers=["Pillar", "Domain Scope", "Period Activity", "Current State / Value", "Primary Data Note"],
        rows=matrix_rows,
        col_width_fractions=[0.19, 0.22, 0.20, 0.21, 0.18],
    )
    combined_tables.insert(0, overview_table)

    overview = (
        f"This Consolidated VYASAⁿ Executive Dossier synthesizes live, database-verified metrics across "
        f"{len(child_payloads)} operational institutional pillars ({', '.join(p.short_code for p in child_payloads)}) "
        f"for {context.period_display}. Unimplemented architectural boundaries ({', '.join(p.pillar_name for p in planned) or 'none'}) "
        f"are disclosed transparently without fabricated metrics."
    )

    return PillarReportPayload(
        pillar_key="ecosystem",
        pillar_name="Complete VYASAⁿ Ecosystem",
        short_code="VYASA",
        scope_type="ECOSYSTEM",
        report_type="ECOSYSTEM_CONSOLIDATED",
        section_type=None,
        section_id=None,
        section_name="All Operational VYASAⁿ Pillars",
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
        charts=combined_charts,
        tables=combined_tables,
        findings=combined_findings,
        metric_definitions=combined_defs,
        data_limitations=combined_limitations,
        snapshot_metrics={
            "scope_type": "ECOSYSTEM",
            "active_pillar_count": len(child_payloads),
            "planned_pillars": [p.model_dump() for p in planned],
            "pillars": pillar_snapshots,
        },
    )
