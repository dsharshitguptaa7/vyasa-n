"""
AI Knowledge Centre & PhD RAG Reporting Provider.
Computes strictly verified document governance, passage extraction, verification,
persisted conversation evidence sufficiency, and PhD RAG document inventory metrics.
"""
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.knowledge_centre.conversation_models import (
    AiAssistantConversation,
    AiAssistantMessage,
)
from app.modules.knowledge_centre.models import (
    AiKnowledgeChunk,
    AiKnowledgeDocument,
    AiKnowledgeDocumentVersion,
    KnowledgeDocumentStatus,
    KnowledgeExtractionStatus,
    KnowledgeVerificationStatus,
)
from app.modules.phd_rag.models import PhdChunk, PhdDocument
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
from app.services.reporting.time_utils import in_period_utc


DOMAIN_LABELS: Dict[str, str] = {
    "doctoral-studies": "Doctoral Studies",
    "admissions": "Admissions & Entrance",
    "academic-regulations": "Academic Regulations",
    "research-development": "Research & Development",
    "university-administration": "University Administration",
}


class KnowledgeCentreReportProvider(BasePillarReportProvider):
    pillar_key = "knowledge_centre"
    pillar_name = "VYASA AI Knowledge Centre"
    sanskrit_name = "ज्ञान केंद्र"
    short_code = "KNC"
    tagline = "Institutional Policy Repository, Verified Passages & Evidence-Grounded Assistant Metrics"
    domain_focus = "Policy documents, extraction & verification pipeline, grounded RAG assistant queries, and PhD RAG index inventory"
    supports_sections = True
    supports_date_filtering = True
    date_filter_basis = "Period activity uses AiKnowledgeDocument.created_at and AiAssistantMessage.created_at (IST)."
    display_order = 40

    def get_report_types(self) -> List[PillarReportTypeOption]:
        return [
            PillarReportTypeOption(
                key="KNOWLEDGE_GOVERNANCE",
                label="Complete AI Knowledge Centre & RAG Governance",
                description="Consolidated knowledge base lifecycle, passage verification, persisted assistant evidence, and PhD RAG inventory.",
                requires_section=False,
            ),
            PillarReportTypeOption(
                key="SECTION",
                label="Individual Knowledge Domain Report",
                description="Scoped analytics for one Knowledge Centre policy domain.",
                requires_section=True,
            ),
        ]

    def get_section_types(self) -> List[PillarFilterOptionItem]:
        return [
            PillarFilterOptionItem(value="DOMAIN", label="Knowledge Policy Domain"),
        ]

    def list_sections(self, db: Session) -> List[PillarSectionOption]:
        docs = db.scalars(select(AiKnowledgeDocument)).all()
        domain_tot: Counter = Counter()
        domain_act: Counter = Counter()
        for d in docs:
            domain_tot[d.domain] += 1
            if d.status == KnowledgeDocumentStatus.ACTIVE:
                domain_act[d.domain] += 1

        known_domains = sorted(set(DOMAIN_LABELS.keys()) | set(domain_tot.keys()))
        return [
            PillarSectionOption(
                id=dom,
                section_type="DOMAIN",
                section_type_label="Knowledge Domain",
                name=DOMAIN_LABELS.get(dom, dom.replace("-", " ").title()),
                code_or_number=dom,
                authority_name="Super Admin Governance",
                total_records=domain_tot.get(dom, 0),
                active_records=domain_act.get(dom, 0),
                is_active=True,
            )
            for dom in known_domains
        ]

    def get_filters(self, db: Session) -> List[PillarFilterDefinition]:
        return [
            PillarFilterDefinition(
                key="document_status",
                label="Document Lifecycle Status",
                field_type="select",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All Document Statuses")]
                + [
                    PillarFilterOptionItem(value=s.value, label=s.value.replace("_", " ").title())
                    for s in KnowledgeDocumentStatus
                ],
            ),
        ]

    def get_components(self) -> List[PillarComponentOption]:
        return [
            PillarComponentOption(
                key="executive_summary",
                label="Executive Summary & KPI Overview",
                description="Document repository inventory, passage indexing, and grounded response metrics",
                default_selected=True,
            ),
            PillarComponentOption(
                key="document_pipeline",
                label="Document & Passage Verification Pipeline",
                description="Document lifecycle statuses, domain distribution, and chunk verification",
                default_selected=True,
            ),
            PillarComponentOption(
                key="assistant_evidence",
                label="Persisted Assistant Grounding & Evidence Quality",
                description="Evidence sufficiency outcomes and conflict rates across stored user queries",
                default_selected=True,
            ),
            PillarComponentOption(
                key="phd_rag_inventory",
                label="PhD Admission RAG Index Inventory",
                description="Indexed brochure/ordinance document inventory from `phd_admission_documents`",
                default_selected=True,
            ),
            PillarComponentOption(
                key="analytical_findings",
                label="Factual Analytical Findings",
                description="Quantitative observations derived strictly from stored Knowledge Centre records",
                default_selected=True,
            ),
            PillarComponentOption(
                key="methodology",
                label="Methodology & Data Limitations",
                description="Persistence boundaries and ephemeral telemetry exclusions",
                default_selected=True,
            ),
        ]

    def get_known_limitations(self) -> List[str]:
        return [
            "Runtime retrieval/synthesis latency benchmarks (`p50`/`p95`) in `OperationalMetricsTracker` are ephemeral in-memory per-worker stats and are excluded from durable executive reports.",
            "Public `phd_rag` chat queries are not persisted as conversation history tables in PostgreSQL; only document & chunk inventory (`phd_admission_documents`, `phd_admission_chunks`) is durable.",
            "Assistant conversation records do not store scholar ratings/feedback in database tables.",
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
                detail="section_type and section_id are required for a Knowledge Domain report.",
            )
        st = section_type.strip().upper()
        if st != "DOMAIN":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Knowledge Centre only supports section_type='DOMAIN'.",
            )
        dom = section_id.strip()
        existing_domains = set(DOMAIN_LABELS.keys()) | {
            d for d in db.scalars(select(AiKnowledgeDocument.domain).distinct()).all() if d
        }
        if dom not in existing_domains:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Knowledge domain '{dom}' does not exist.",
            )
        return "DOMAIN", dom, f"Knowledge Domain: {DOMAIN_LABELS.get(dom, dom)}"

    def validate_filters(
        self,
        db: Session,
        raw_filters: Dict[str, Any],
    ) -> Dict[str, Any]:
        doc_status = str(raw_filters.get("document_status") or "ALL").strip().lower()
        if doc_status != "all":
            try:
                KnowledgeDocumentStatus(doc_status)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid document_status filter: '{doc_status}'.",
                )
        return {"document_status": "ALL" if doc_status == "all" else doc_status}

    def build_report_payload(
        self,
        db: Session,
        context: ResolvedGenerationContext,
    ) -> PillarReportPayload:
        all_docs = list(db.scalars(select(AiKnowledgeDocument)).all())
        all_versions = list(db.scalars(select(AiKnowledgeDocumentVersion)).all())
        all_chunks = list(db.scalars(select(AiKnowledgeChunk)).all())
        all_convs = list(db.scalars(select(AiAssistantConversation)).all())
        all_msgs = list(db.scalars(select(AiAssistantMessage)).all())
        phd_docs = list(db.scalars(select(PhdDocument)).all())
        phd_chunks = list(db.scalars(select(PhdChunk)).all())

        status_filter = context.applied_filters.get("document_status", "ALL")

        def in_period(dt: Optional[Any]) -> bool:
            return in_period_utc(dt, context.period_start_utc, context.period_end_utc)

        scoped_docs = [
            d
            for d in all_docs
            if (
                context.scope_type != "SECTION"
                or d.domain == context.section_id
            )
            and (
                status_filter == "ALL"
                or getattr(d.status, "value", str(d.status)) == status_filter
            )
        ]
        scoped_doc_ids = {d.id for d in scoped_docs}
        period_docs = [d for d in scoped_docs if in_period(d.created_at)]

        scoped_versions = [v for v in all_versions if v.document_id in scoped_doc_ids]
        failed_versions = [
            v for v in scoped_versions if v.extraction_status == KnowledgeExtractionStatus.FAILED
        ]

        scoped_chunks = [c for c in all_chunks if c.document_id in scoped_doc_ids]
        verified_chunks = [
            c for c in scoped_chunks if c.verification_status == KnowledgeVerificationStatus.VERIFIED
        ]
        indexed_chunks = [
            c
            for c in scoped_chunks
            if c.verification_status
            in (KnowledgeVerificationStatus.INDEXED, KnowledgeVerificationStatus.VERIFIED)
            and c.embedding is not None
        ]

        active_docs = [d for d in scoped_docs if d.status == KnowledgeDocumentStatus.ACTIVE]
        pending_docs = [
            d for d in scoped_docs if d.status == KnowledgeDocumentStatus.PENDING_APPROVAL
        ]

        # Domain distribution
        domain_counts: Dict[str, Dict[str, int]] = {}
        for d in scoped_docs:
            entry = domain_counts.setdefault(d.domain, {"total": 0, "active": 0, "pending": 0})
            entry["total"] += 1
            if d.status == KnowledgeDocumentStatus.ACTIVE:
                entry["active"] += 1
            elif d.status == KnowledgeDocumentStatus.PENDING_APPROVAL:
                entry["pending"] += 1

        # Status distribution
        status_counts: Counter = Counter(
            getattr(d.status, "value", str(d.status)) for d in scoped_docs
        )

        # Assistant messages (scoped to domain if section report, or global otherwise)
        assistant_msgs = [
            m
            for m in all_msgs
            if m.role == "assistant"
            and (
                context.scope_type != "SECTION"
                or (isinstance(m.domains_searched, list) and context.section_id in m.domains_searched)
            )
        ]
        period_assistant_msgs = [m for m in assistant_msgs if in_period(m.created_at)]
        evidence_counts: Counter = Counter(
            m.evidence_status or "unknown" for m in period_assistant_msgs
        )
        grounded_count = sum(1 for m in period_assistant_msgs if m.is_grounded)
        conflict_count = sum(1 for m in period_assistant_msgs if m.has_conflict)
        period_total_msgs = len(period_assistant_msgs)
        sufficient_count = evidence_counts.get("sufficient", 0)
        sufficiency_rate = (
            round((sufficient_count / period_total_msgs) * 100, 1)
            if period_total_msgs > 0
            else None
        )

        # PhD RAG summary
        phd_chunk_counts: Counter = Counter(c.document_id for c in phd_chunks)
        active_phd_docs = [d for d in phd_docs if d.is_active]

        kpis = [
            PillarKpiItem(
                key="total_documents",
                label="Policy Documents",
                value=str(len(scoped_docs)),
                subtext=f"Added in period: {len(period_docs)} | Active: {len(active_docs)}",
                tone="navy",
            ),
            PillarKpiItem(
                key="pending_approvals",
                label="Pending Governance Approval",
                value=str(len(pending_docs)),
                subtext=f"Extraction failures: {len(failed_versions)}",
                tone="amber" if len(pending_docs) > 0 or len(failed_versions) > 0 else "neutral",
            ),
            PillarKpiItem(
                key="indexed_passages",
                label="Indexed / Verified Chunks",
                value=f"{len(indexed_chunks)} / {len(verified_chunks)}",
                subtext=f"Total chunks: {len(scoped_chunks)}",
                tone="teal",
            ),
            PillarKpiItem(
                key="assistant_responses",
                label="Assistant Responses (Period)",
                value=str(period_total_msgs),
                subtext=f"Grounded: {grounded_count} | Conversations (all time): {len(all_convs)}",
                tone="navy",
            ),
            PillarKpiItem(
                key="evidence_sufficiency_pct",
                label="Evidence Sufficiency Rate",
                value=f"{sufficiency_rate}%" if sufficiency_rate is not None else "N/A",
                subtext=f"Conflicting sources: {conflict_count}",
                tone="teal" if (sufficiency_rate or 0) >= 75 else "neutral",
            ),
            PillarKpiItem(
                key="phd_rag_docs",
                label="PhD RAG Active Docs",
                value=str(len(active_phd_docs)),
                subtext=f"PhD indexed chunks: {len(phd_chunks)}",
                tone="neutral",
            ),
        ]

        charts: List[PillarChartSpec] = [
            PillarChartSpec(
                chart_id="kc_domain_dist",
                component_key="document_pipeline",
                title="Knowledge Base Documents by Policy Domain",
                subtitle="Total policy documents vs. active published documents across governed domains.",
                chart_type="horizontal_bar",
                categories=[
                    DOMAIN_LABELS.get(dom, dom.title()) for dom in sorted(domain_counts.keys())
                ],
                series=[
                    PillarChartSeries(
                        name="Total Docs",
                        values=[float(domain_counts[d]["total"]) for d in sorted(domain_counts.keys())],
                        color_hex="#0F2B48",
                    ),
                    PillarChartSeries(
                        name="Active",
                        values=[float(domain_counts[d]["active"]) for d in sorted(domain_counts.keys())],
                        color_hex="#0F766E",
                    ),
                ],
                empty_message="No Knowledge Centre documents recorded in the selected scope.",
            ),
            PillarChartSpec(
                chart_id="kc_evidence_quality",
                component_key="assistant_evidence",
                title="Persisted Assistant Response Evidence Status (Period)",
                subtitle="Outcome classification from persisted `AiAssistantMessage.evidence_status` records.",
                chart_type="vertical_bar",
                categories=[k.replace("_", " ").title() for k in sorted(evidence_counts.keys())],
                series=[
                    PillarChartSeries(
                        name="Responses",
                        values=[float(evidence_counts[k]) for k in sorted(evidence_counts.keys())],
                        color_hex="#5B1021",
                    ),
                ],
                empty_message="No assistant query responses persisted during this period.",
            ),
        ]

        tables: List[PillarTableSpec] = [
            PillarTableSpec(
                table_id="kc_domain_table",
                component_key="document_pipeline",
                title="Table 1: Knowledge Base Domain Governance Breakdown",
                subtitle="Document distribution and approval readiness per institutional domain.",
                headers=["Domain", "Total Docs", "Active", "Pending Approval"],
                rows=[
                    [
                        DOMAIN_LABELS.get(d, d),
                        str(domain_counts[d]["total"]),
                        str(domain_counts[d]["active"]),
                        str(domain_counts[d]["pending"]),
                    ]
                    for d in sorted(domain_counts.keys())
                ],
                col_width_fractions=[0.46, 0.18, 0.18, 0.18],
                right_align_cols=(1, 2, 3),
                empty_message="No domain documents found.",
            ),
            PillarTableSpec(
                table_id="kc_status_table",
                component_key="document_pipeline",
                title="Table 2: Document Lifecycle Status Summary",
                subtitle="Current workflow state of Knowledge Centre policy documents.",
                headers=["Document Status", "Count"],
                rows=[
                    [k.replace("_", " ").title(), str(v)]
                    for k, v in sorted(status_counts.items())
                ],
                col_width_fractions=[0.70, 0.30],
                right_align_cols=(1,),
                empty_message="No documents in Knowledge Centre.",
            ),
            PillarTableSpec(
                table_id="kc_phd_rag_table",
                component_key="phd_rag_inventory",
                title="Table 3: PhD Admission RAG Document Inventory",
                subtitle="Active and archived reference materials in `phd_admission_documents`.",
                headers=["Title", "Type", "Session", "Status", "Chunks"],
                rows=[
                    [
                        d.title[:50],
                        d.doc_type,
                        d.academic_session or "—",
                        d.processing_status,
                        str(phd_chunk_counts.get(d.id, 0)),
                    ]
                    for d in phd_docs
                ],
                col_width_fractions=[0.40, 0.15, 0.15, 0.16, 0.14],
                right_align_cols=(4,),
                empty_message="No PhD admission RAG documents ingested.",
            ),
        ]

        findings: List[PillarFindingItem] = []
        if domain_counts:
            top_dom = max(domain_counts.items(), key=lambda x: x[1]["total"])
            findings.append(
                PillarFindingItem(
                    category="Repository Coverage",
                    statement=f"{DOMAIN_LABELS.get(top_dom[0], top_dom[0])} accounts for the largest policy corpus ({top_dom[1]['total']} documents; {top_dom[1]['active']} active).",
                    evidence="Computed from `ai_knowledge_documents` grouped by `domain`.",
                )
            )
        if period_total_msgs > 0:
            findings.append(
                PillarFindingItem(
                    category="Evidence Grounding",
                    statement=f"{sufficiency_rate}% of persisted assistant responses ({sufficient_count}/{period_total_msgs}) in the reporting period achieved `sufficient` evidence status ({conflict_count} flagged conflicts).",
                    evidence="Computed from `ai_assistant_messages.evidence_status` and `has_conflict`.",
                )
            )
        else:
            findings.append(
                PillarFindingItem(
                    category="Assistant Usage",
                    statement="Zero persisted assistant responses were recorded in `ai_assistant_messages` during the selected period.",
                    evidence="Verified zero matching rows in reporting window.",
                )
            )

        metric_defs = [
            MetricDefinitionItem(
                metric="Indexed vs. Verified Chunks",
                definition="Indexed chunks have status in (`indexed`, `verified`) and a non-null embedding vector; Verified chunks carry explicit `verification_status == 'verified'`.",
            ),
            MetricDefinitionItem(
                metric="Evidence Sufficiency Rate",
                definition="Percentage of persisted assistant responses (`role == 'assistant'`) within the IST period whose `evidence_status == 'sufficient'`.",
            ),
        ]

        overview = (
            f"The VYASA AI Knowledge Centre currently governs {len(scoped_docs)} institutional policy documents "
            f"({len(active_docs)} active, {len(pending_docs)} pending approval) backed by {len(indexed_chunks)} indexed "
            f"passages. During {context.period_display}, {period_total_msgs} persisted assistant responses were logged."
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
            data_limitations=self.get_known_limitations(),
            snapshot_metrics={
                "pillar_key": self.pillar_key,
                "total_documents": len(scoped_docs),
                "active_documents": len(active_docs),
                "pending_approvals": len(pending_docs),
                "failed_versions": len(failed_versions),
                "total_chunks": len(scoped_chunks),
                "indexed_chunks": len(indexed_chunks),
                "verified_chunks": len(verified_chunks),
                "period_assistant_responses": period_total_msgs,
                "evidence_sufficiency_rate_pct": sufficiency_rate,
                "phd_rag_active_docs": len(active_phd_docs),
                "phd_rag_chunks": len(phd_chunks),
            },
        )
