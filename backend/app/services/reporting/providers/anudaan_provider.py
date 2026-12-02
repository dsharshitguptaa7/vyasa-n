"""
Yajur Veda — ANUDAAN Reporting Provider.
Computes verified research publication incentive analytics from actual `yajur_veda` models:
`AnudaanApplication`, `AnudaanPublication`, `AnudaanVerification`, `AnudaanDisbursement`,
`AnudaanSanctionEntry`, and `AnudaanFelicitationCycle`.

SECURITY & PRIVACY INVARIANT:
Strictly NEVER queries, reads, or exposes `AnudaanBankAccount`, encrypted account numbers,
encrypted PAN strings, IFSC codes, mobile numbers, or tracking secret hashes.
"""
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.yajur_veda.models import (
    AnudaanApplicantCategory,
    AnudaanApplication,
    AnudaanApplicationStatus,
    AnudaanDisbursement,
    AnudaanFelicitationCycle,
    AnudaanIndexingType,
    AnudaanPublication,
    AnudaanQuartile,
    AnudaanSanctionEntry,
    AnudaanVerification,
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
from app.services.reporting.time_utils import format_inr, in_period_utc


def _clean_dept(name: Optional[str]) -> str:
    val = (name or "").strip()
    return val if val else "Unspecified Department"


class AnudaanReportProvider(BasePillarReportProvider):
    pillar_key = "yajur_veda_anudaan"
    pillar_name = "Yajur Veda — ANUDAAN"
    sanskrit_name = "अनुदान"
    short_code = "AND"
    tagline = "Research Publication Incentive Claims, Indexing Verification, Sanctions & Disbursements"
    domain_focus = "Incentive claim pipeline, Scopus/WoS quartile verification, sanction register (INR), and verified payouts"
    supports_sections = True
    supports_date_filtering = True
    date_filter_basis = "Applications use `AnudaanApplication.created_at`; Sanctions use `sanction_date`/`created_at`; Disbursements use `disbursement_date`/`created_at` (IST)."
    display_order = 30

    def get_report_types(self) -> List[PillarReportTypeOption]:
        return [
            PillarReportTypeOption(
                key="GRANTS_INCENTIVES",
                label="Complete ANUDAAN Incentive & Disbursement Ecosystem",
                description="Full pipeline metrics across submitted applications, quartile verifications, sanction register, and disbursement ledger.",
                requires_section=False,
            ),
            PillarReportTypeOption(
                key="SECTION",
                label="Individual Department, Applicant Category, or Academic Year",
                description="Scoped ANUDAAN incentive report for one department, applicant category, or academic year.",
                requires_section=True,
            ),
        ]

    def get_section_types(self) -> List[PillarFilterOptionItem]:
        return [
            PillarFilterOptionItem(value="DEPARTMENT", label="Academic Department"),
            PillarFilterOptionItem(value="APPLICANT_CATEGORY", label="Applicant Category"),
            PillarFilterOptionItem(value="ACADEMIC_YEAR", label="Academic Year (Sanctions & Disbursements)"),
        ]

    def list_sections(self, db: Session) -> List[PillarSectionOption]:
        apps = list(db.scalars(select(AnudaanApplication)).all())
        sanctions = list(db.scalars(select(AnudaanSanctionEntry)).all())
        disbursements = list(db.scalars(select(AnudaanDisbursement)).all())

        dept_tot: Counter = Counter()
        dept_act: Counter = Counter()
        cat_tot: Counter = Counter()
        cat_act: Counter = Counter()

        terminal_app_statuses = {
            AnudaanApplicationStatus.REJECTED,
            AnudaanApplicationStatus.CREDITED,
        }
        for app_row in apps:
            dept = _clean_dept(app_row.department_name)
            dept_tot[dept] += 1
            if app_row.status not in terminal_app_statuses:
                dept_act[dept] += 1

            cat_key = getattr(app_row.applicant_category, "value", str(app_row.applicant_category))
            cat_tot[cat_key] += 1
            if app_row.status not in terminal_app_statuses:
                cat_act[cat_key] += 1

        for s in sanctions:
            dept = _clean_dept(s.department_name)
            if dept not in dept_tot:
                dept_tot[dept] = 0

        items: List[PillarSectionOption] = []
        for dept in sorted(dept_tot.keys()):
            items.append(
                PillarSectionOption(
                    id=dept,
                    section_type="DEPARTMENT",
                    section_type_label="Department",
                    name=dept,
                    code_or_number="Dept",
                    total_records=dept_tot[dept],
                    active_records=dept_act[dept],
                    is_active=True,
                )
            )
        for c in AnudaanApplicantCategory:
            items.append(
                PillarSectionOption(
                    id=c.value,
                    section_type="APPLICANT_CATEGORY",
                    section_type_label="Applicant Category",
                    name=c.value.replace("_", " ").title(),
                    code_or_number=c.value,
                    total_records=cat_tot[c.value],
                    active_records=cat_act[c.value],
                    is_active=True,
                )
            )

        ay_sanctions: Counter = Counter(s.academic_year for s in sanctions if s.academic_year)
        ay_disb: Counter = Counter(d.academic_year for d in disbursements if d.academic_year)
        for ay in sorted(set(ay_sanctions.keys()) | set(ay_disb.keys()), reverse=True):
            items.append(
                PillarSectionOption(
                    id=ay,
                    section_type="ACADEMIC_YEAR",
                    section_type_label="Academic Year",
                    name=f"Academic Year {ay}",
                    code_or_number=ay,
                    total_records=ay_sanctions[ay] + ay_disb[ay],
                    active_records=ay_sanctions[ay],
                    is_active=True,
                )
            )
        return items

    def get_filters(self, db: Session) -> List[PillarFilterDefinition]:
        return [
            PillarFilterDefinition(
                key="application_status",
                label="Application Pipeline Status",
                field_type="select",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All Application Statuses")]
                + [
                    PillarFilterOptionItem(value=s.value, label=s.value.replace("_", " ").title())
                    for s in AnudaanApplicationStatus
                ],
            ),
            PillarFilterDefinition(
                key="applicant_category",
                label="Applicant Category",
                field_type="select",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All Categories")]
                + [
                    PillarFilterOptionItem(value=c.value, label=c.value.replace("_", " ").title())
                    for c in AnudaanApplicantCategory
                ],
            ),
            PillarFilterDefinition(
                key="indexing_type",
                label="Publication Indexing Basis",
                field_type="select",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All Indexing Types")]
                + [
                    PillarFilterOptionItem(value=i.value, label=i.value.replace("_", " "))
                    for i in AnudaanIndexingType
                ],
            ),
            PillarFilterDefinition(
                key="quartile",
                label="Journal Quartile",
                field_type="select",
                default_value="ALL",
                options=[PillarFilterOptionItem(value="ALL", label="All Quartiles")]
                + [
                    PillarFilterOptionItem(value=q.value, label=q.value)
                    for q in AnudaanQuartile
                ],
            ),
        ]

    def get_components(self) -> List[PillarComponentOption]:
        return [
            PillarComponentOption(
                key="executive_summary",
                label="Executive Summary & Incentive KPIs",
                description="Claims received, sanctioned INR totals, verified disbursements, and unique departments",
                default_selected=True,
            ),
            PillarComponentOption(
                key="claims_pipeline",
                label="Application Pipeline & Department Distribution",
                description="10-stage claim status breakdown, applicant category share, and department volumes",
                default_selected=True,
            ),
            PillarComponentOption(
                key="quartile_verification",
                label="Indexing, Quartile & Verification Integrity",
                description="Scopus/WoS indexing mix, declared vs verified quartiles, JCI metrics, and verification queue",
                default_selected=True,
            ),
            PillarComponentOption(
                key="financial_ledger",
                label="Sanction Register vs. Verified Disbursement Ledger",
                description="Clearly separates sanctioned awards (`yajur_anudaan_sanction_entries`) from audited payouts (`yajur_anudaan_disbursements`)",
                default_selected=True,
            ),
            PillarComponentOption(
                key="analytical_findings",
                label="Factual Analytical Findings",
                description="Observations strictly derived from real ANUDAAN claims, sanctions, and disbursements",
                default_selected=True,
            ),
            PillarComponentOption(
                key="methodology",
                label="Methodology & Data Limitations",
                description="Disclosures separating sanctions from payouts, PII exclusion, and inactive policy caps",
                default_selected=True,
            ),
        ]

    def get_known_limitations(self) -> List[str]:
        return [
            "Encrypted banking details (`account_number_encrypted`, `pan_number_encrypted`, `ifsc_code`), mobile numbers, and tracking secret hashes are strictly excluded from analytics and PDF outputs.",
            "`AnudaanSanctionEntry` records and `AnudaanDisbursement` ledger entries are tracked separately; legacy sanction register entries may have `application_id = NULL`, so section filters on APPLICANT_CATEGORY apply primarily to linked application records.",
            "Public showcase endpoint `/public/impact` historically aliases sanction counts as claims; this executive report queries `yajur_anudaan_applications`, `yajur_anudaan_sanction_entries`, and `yajur_anudaan_disbursements` independently for financial precision.",
            "`AnudaanAnnualLimitPolicy` enforcement is inactive by default (`is_active = False`); limit-cap compliance cannot be inferred unless policies are activated.",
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
                detail="section_type and section_id are required for an Individual ANUDAAN Section Report.",
            )
        st = section_type.strip().upper()
        sid = section_id.strip()

        if st == "APPLICANT_CATEGORY":
            try:
                AnudaanApplicantCategory(sid)
            except ValueError:
                raise HTTPException(status_code=404, detail=f"Applicant category '{sid}' is invalid.")
            return st, sid, f"Applicant Category: {sid.replace('_', ' ').title()}"

        if st == "DEPARTMENT":
            known_depts = {
                _clean_dept(d) for d in db.scalars(select(AnudaanApplication.department_name)).all()
            } | {
                _clean_dept(d) for d in db.scalars(select(AnudaanSanctionEntry.department_name)).all()
            }
            if sid not in known_depts:
                raise HTTPException(status_code=404, detail=f"Department '{sid}' not found in ANUDAAN.")
            return st, sid, f"Department: {sid}"

        if st == "ACADEMIC_YEAR":
            ays = {
                y for y in db.scalars(select(AnudaanSanctionEntry.academic_year)).all() if y
            } | {
                y for y in db.scalars(select(AnudaanDisbursement.academic_year)).all() if y
            }
            if sid not in ays:
                raise HTTPException(status_code=404, detail=f"Academic Year '{sid}' not found in ANUDAAN sanctions/disbursements.")
            return st, sid, f"Academic Year: {sid}"

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ANUDAAN section_type must be 'DEPARTMENT', 'APPLICANT_CATEGORY', or 'ACADEMIC_YEAR'.",
        )

    def validate_filters(
        self,
        db: Session,
        raw_filters: Dict[str, Any],
    ) -> Dict[str, Any]:
        app_status = str(raw_filters.get("application_status") or "ALL").strip().upper()
        if app_status != "ALL":
            try:
                AnudaanApplicationStatus(app_status)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid application_status: '{app_status}'.")

        app_cat = str(raw_filters.get("applicant_category") or "ALL").strip().upper()
        if app_cat != "ALL":
            try:
                AnudaanApplicantCategory(app_cat)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid applicant_category: '{app_cat}'.")

        idx_type = str(raw_filters.get("indexing_type") or "ALL").strip().upper()
        if idx_type != "ALL":
            try:
                AnudaanIndexingType(idx_type)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid indexing_type: '{idx_type}'.")

        quartile = str(raw_filters.get("quartile") or "ALL").strip().upper()
        if quartile != "ALL":
            try:
                AnudaanQuartile(quartile)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid quartile: '{quartile}'.")

        return {
            "application_status": app_status,
            "applicant_category": app_cat,
            "indexing_type": idx_type,
            "quartile": quartile,
        }

    def build_report_payload(
        self,
        db: Session,
        context: ResolvedGenerationContext,
    ) -> PillarReportPayload:
        # Query ONLY non-banking operational tables
        all_apps = list(db.scalars(select(AnudaanApplication)).all())
        all_pubs = list(db.scalars(select(AnudaanPublication)).all())
        all_verifs = list(db.scalars(select(AnudaanVerification)).all())
        all_disbs = list(db.scalars(select(AnudaanDisbursement)).all())
        all_sanctions = list(db.scalars(select(AnudaanSanctionEntry)).all())
        all_cycles = list(db.scalars(select(AnudaanFelicitationCycle)).all())

        status_f = context.applied_filters.get("application_status", "ALL")
        cat_f = context.applied_filters.get("applicant_category", "ALL")
        idx_f = context.applied_filters.get("indexing_type", "ALL")
        quart_f = context.applied_filters.get("quartile", "ALL")

        pubs_by_app: Dict[uuid.UUID, List[AnudaanPublication]] = defaultdict(list)
        for p in all_pubs:
            pubs_by_app[p.application_id].append(p)

        def pub_matches(p: AnudaanPublication) -> bool:
            idx_val = getattr(p.indexing_type, "value", str(p.indexing_type))
            eff_q = p.verified_quartile or p.applicant_declared_quartile
            q_val = getattr(eff_q, "value", str(eff_q))
            if idx_f != "ALL" and idx_val != idx_f:
                return False
            if quart_f != "ALL" and q_val != quart_f:
                return False
            return True

        disb_ay_by_app: Dict[uuid.UUID, Set[str]] = defaultdict(set)
        for d in all_disbs:
            disb_ay_by_app[d.application_id].add(d.academic_year)
        sanc_ay_by_app: Dict[uuid.UUID, Set[str]] = defaultdict(set)
        for s in all_sanctions:
            if s.application_id:
                sanc_ay_by_app[s.application_id].add(s.academic_year)

        def app_matches_scope(a: AnudaanApplication) -> bool:
            st_val = getattr(a.status, "value", str(a.status))
            c_val = getattr(a.applicant_category, "value", str(a.applicant_category))
            if status_f != "ALL" and st_val != status_f:
                return False
            if cat_f != "ALL" and c_val != cat_f:
                return False
            if context.scope_type == "SECTION":
                if context.section_type == "DEPARTMENT" and _clean_dept(a.department_name) != context.section_id:
                    return False
                if context.section_type == "APPLICANT_CATEGORY" and c_val != context.section_id:
                    return False
                if context.section_type == "ACADEMIC_YEAR":
                    ays = disb_ay_by_app.get(a.id, set()) | sanc_ay_by_app.get(a.id, set())
                    if context.section_id not in ays:
                        return False
            if idx_f != "ALL" or quart_f != "ALL":
                if not any(pub_matches(p) for p in pubs_by_app.get(a.id, [])):
                    return False
            return True

        scoped_apps = [a for a in all_apps if app_matches_scope(a)]
        scoped_app_ids = {a.id for a in scoped_apps}
        app_map = {a.id: a for a in scoped_apps}

        def in_period_dt(dt) -> bool:
            return in_period_utc(dt, context.period_start_utc, context.period_end_utc)

        def in_period_date(d_val, fallback_dt) -> bool:
            if d_val is not None:
                from app.core.timezone import end_of_day_ist, start_of_day_ist, UTC

                start_d = context.period_start_utc.astimezone(start_of_day_ist(d_val).tzinfo).date() if context.period_start_utc else None
                end_d = context.period_end_utc.astimezone(end_of_day_ist(d_val).tzinfo).date() if context.period_end_utc else None
                if start_d and d_val < start_d:
                    return False
                if end_d and d_val > end_d:
                    return False
                return True
            return in_period_dt(fallback_dt)

        period_apps = [a for a in scoped_apps if in_period_dt(a.submitted_at or a.created_at)]
        scoped_pubs = [p for p in all_pubs if p.application_id in scoped_app_ids and pub_matches(p)]
        scoped_verifs = [v for v in all_verifs if v.application_id in scoped_app_ids]

        # Disbursements matching scope & period
        def disb_matches(d: AnudaanDisbursement) -> bool:
            if context.scope_type == "SECTION":
                if context.section_type == "ACADEMIC_YEAR" and d.academic_year != context.section_id:
                    return False
                if context.section_type in ("DEPARTMENT", "APPLICANT_CATEGORY") and d.application_id not in scoped_app_ids:
                    return False
            elif (status_f != "ALL" or cat_f != "ALL" or idx_f != "ALL" or quart_f != "ALL") and d.application_id not in scoped_app_ids:
                return False
            return True

        scoped_disbs = [d for d in all_disbs if disb_matches(d)]
        period_disbs = [d for d in scoped_disbs if in_period_date(d.disbursement_date, d.created_at)]

        # Sanctions matching scope & period
        def sanction_matches(s: AnudaanSanctionEntry) -> bool:
            if quart_f != "ALL" and (s.quartile or "").upper() != quart_f:
                return False
            if context.scope_type == "SECTION":
                if context.section_type == "DEPARTMENT" and _clean_dept(s.department_name) != context.section_id:
                    return False
                if context.section_type == "ACADEMIC_YEAR" and s.academic_year != context.section_id:
                    return False
                if context.section_type == "APPLICANT_CATEGORY" and (not s.application_id or s.application_id not in scoped_app_ids):
                    return False
            return True

        scoped_sanctions = [s for s in all_sanctions if sanction_matches(s)]
        period_sanctions = [s for s in scoped_sanctions if in_period_date(s.sanction_date, s.created_at)]

        # Financial metrics
        sanctioned_inr_period = sum(float(s.sanctioned_amount or 0) for s in period_sanctions)
        sanctioned_inr_total = sum(float(s.sanctioned_amount or 0) for s in scoped_sanctions)

        disb_verified_period = [d for d in period_disbs if d.verification_status == "VERIFIED"]
        disb_recorded_period = [d for d in period_disbs if d.verification_status == "RECORDED"]
        disb_reversed_period = [d for d in period_disbs if d.verification_status == "REVERSED"]

        verified_disb_inr_period = sum(float(d.amount or 0) for d in disb_verified_period)
        non_reversed_disb_inr_period = sum(
            float(d.amount or 0) for d in period_disbs if d.verification_status != "REVERSED"
        )
        reversed_disb_inr_period = sum(float(d.amount or 0) for d in disb_reversed_period)

        # Pipeline counts
        app_status_counts: Counter = Counter(
            getattr(a.status, "value", str(a.status)) for a in scoped_apps
        )
        app_cat_counts: Counter = Counter(
            getattr(a.applicant_category, "value", str(a.applicant_category)) for a in scoped_apps
        )
        dept_app_counts: Counter = Counter(_clean_dept(a.department_name) for a in scoped_apps)
        dept_sanction_inr: Counter = Counter()
        for s in period_sanctions:
            dept_sanction_inr[_clean_dept(s.department_name)] += float(s.sanctioned_amount or 0)

        # Indexing & Quartile counts
        idx_counts: Counter = Counter(
            getattr(p.indexing_type, "value", str(p.indexing_type)) for p in scoped_pubs
        )
        declared_q_counts: Counter = Counter(
            getattr(p.applicant_declared_quartile, "value", str(p.applicant_declared_quartile))
            for p in scoped_pubs
        )
        verified_q_counts: Counter = Counter(
            getattr(p.verified_quartile, "value", str(p.verified_quartile))
            if p.verified_quartile
            else "PENDING_VERIFICATION"
            for p in scoped_pubs
        )
        sanction_q_counts: Counter = Counter(
            (s.quartile or "UNSPECIFIED").upper() for s in period_sanctions
        )
        sanction_q_inr: Counter = Counter()
        for s in period_sanctions:
            sanction_q_inr[(s.quartile or "UNSPECIFIED").upper()] += float(s.sanctioned_amount or 0)

        # Verification queue breakdown
        verif_matrix: Dict[str, Counter] = defaultdict(Counter)
        for v in scoped_verifs:
            vt = getattr(v.verification_type, "value", str(v.verification_type))
            vs = getattr(v.verification_status, "value", str(v.verification_status))
            verif_matrix[vt][vs] += 1

        jci_vals = [float(p.jci_value) for p in scoped_pubs if p.jci_value is not None]
        avg_jci = round(sum(jci_vals) / len(jci_vals), 3) if jci_vals else None
        csjmu_affil_count = sum(1 for p in scoped_pubs if p.has_csjmu_affiliation)

        kpis = [
            PillarKpiItem(
                key="claims_period_and_total",
                label="Incentive Claims (Period / Total)",
                value=f"{len(period_apps)} / {len(scoped_apps)}",
                subtext=f"Credited: {app_status_counts.get('CREDITED', 0)} | In Review: {app_status_counts.get('UNDER_REVIEW', 0)}",
                tone="navy",
            ),
            PillarKpiItem(
                key="sanctioned_inr_period",
                label="Sanctioned Grants (Period)",
                value=format_inr(sanctioned_inr_period),
                subtext=f"{len(period_sanctions)} entries (Cumulative: {format_inr(sanctioned_inr_total)})",
                tone="teal",
            ),
            PillarKpiItem(
                key="verified_disbursed_inr",
                label="Verified Disbursements (Period)",
                value=format_inr(verified_disb_inr_period),
                subtext=f"Recorded unverified: {len(disb_recorded_period)} | Reversed: {format_inr(reversed_disb_inr_period)}",
                tone="navy",
            ),
            PillarKpiItem(
                key="publications_claimed",
                label="Submitted Publications",
                value=str(len(scoped_pubs)),
                subtext=f"CSJMU affiliated: {csjmu_affil_count}/{len(scoped_pubs)}",
                tone="neutral",
            ),
            PillarKpiItem(
                key="quartile_verified_count",
                label="Quartile-Verified Papers",
                value=str(sum(1 for p in scoped_pubs if p.verified_quartile is not None)),
                subtext=f"Mean JCI (verified): {avg_jci if avg_jci is not None else 'N/A'}",
                tone="teal",
            ),
            PillarKpiItem(
                key="felicitation_cycles",
                label="Felicitation Cycles",
                value=str(len(all_cycles)),
                subtext=f"Published cycles: {sum(1 for c in all_cycles if c.is_published)}",
                tone="amber",
            ),
        ]

        active_status_labels = [
            s.value for s in AnudaanApplicationStatus if app_status_counts.get(s.value, 0) > 0
        ]
        charts: List[PillarChartSpec] = [
            PillarChartSpec(
                chart_id="anudaan_status_funnel",
                component_key="claims_pipeline",
                title="ANUDAAN Application Pipeline by Workflow Status",
                subtitle="Cumulative applications matching selected scope and filters.",
                chart_type="horizontal_bar",
                categories=[s.replace("_", " ").title() for s in active_status_labels],
                series=[
                    PillarChartSeries(
                        name="Applications",
                        values=[float(app_status_counts[s]) for s in active_status_labels],
                        color_hex="#0F2B48",
                    )
                ],
                empty_message="No ANUDAAN applications matched the selected criteria.",
            ),
            PillarChartSpec(
                chart_id="anudaan_quartile_mix",
                component_key="quartile_verification",
                title="Sanction Register vs. Application Publications by Quartile",
                subtitle="Compares period sanctioned register entries against declared application quartiles.",
                chart_type="grouped_bar",
                categories=["Q1", "Q2", "Q3", "Q4"],
                series=[
                    PillarChartSeries(
                        name="Sanctioned Entries",
                        values=[float(sanction_q_counts.get(q, 0)) for q in ("Q1", "Q2", "Q3", "Q4")],
                        color_hex="#0F766E",
                    ),
                    PillarChartSeries(
                        name="Declared Applications",
                        values=[float(declared_q_counts.get(q, 0)) for q in ("Q1", "Q2", "Q3", "Q4")],
                        color_hex="#B45309",
                    ),
                ],
                empty_message="No Q1–Q4 publication or sanction records available.",
            ),
        ]

        top_depts = sorted(
            set(dept_app_counts.keys()) | set(dept_sanction_inr.keys()),
            key=lambda d: (dept_sanction_inr.get(d, 0), dept_app_counts.get(d, 0)),
            reverse=True,
        )[:12]
        charts.append(
            PillarChartSpec(
                chart_id="anudaan_dept_sanctions",
                component_key="financial_ledger",
                title="Top Departments by Sanctioned Incentive Amount (Period INR)",
                subtitle="Sanction totals aggregated from `yajur_anudaan_sanction_entries`.",
                chart_type="horizontal_bar",
                categories=[d[:30] for d in top_depts],
                series=[
                    PillarChartSeries(
                        name="Sanctioned (INR)",
                        values=[float(round(dept_sanction_inr.get(d, 0), 2)) for d in top_depts],
                        color_hex="#5B1021",
                    )
                ],
                empty_message="No sanctioned INR grants recorded in this period.",
            )
        )

        tables: List[PillarTableSpec] = [
            PillarTableSpec(
                table_id="anudaan_pipeline_table",
                component_key="claims_pipeline",
                title="Table 1: Application Status & Applicant Category Summary",
                subtitle="Covers all `yajur_anudaan_applications` records matching scope/filters.",
                headers=["Application Status", "Count", "Share (%)"],
                rows=[
                    [
                        s.value.replace("_", " ").title(),
                        str(app_status_counts.get(s.value, 0)),
                        f"{round((app_status_counts.get(s.value, 0) / len(scoped_apps)) * 100, 1)}%"
                        if scoped_apps
                        else "0.0%",
                    ]
                    for s in AnudaanApplicationStatus
                    if app_status_counts.get(s.value, 0) > 0
                ],
                col_width_fractions=[0.56, 0.22, 0.22],
                right_align_cols=(1, 2),
                empty_message="No ANUDAAN application records found.",
            ),
            PillarTableSpec(
                table_id="anudaan_financial_table",
                component_key="financial_ledger",
                title="Table 2: Sanction Register vs. Audited Disbursement Reconciliation",
                subtitle="Separates sanction approvals (`AnudaanSanctionEntry`) from bank payouts (`AnudaanDisbursement`).",
                headers=["Ledger Category", "Period Count", "Period Amount (INR)", "Cumulative Count"],
                rows=[
                    [
                        "Sanction Register Entries",
                        str(len(period_sanctions)),
                        format_inr(sanctioned_inr_period),
                        str(len(scoped_sanctions)),
                    ],
                    [
                        "Disbursements — VERIFIED",
                        str(len(disb_verified_period)),
                        format_inr(verified_disb_inr_period),
                        str(sum(1 for d in scoped_disbs if d.verification_status == "VERIFIED")),
                    ],
                    [
                        "Disbursements — RECORDED (Pending 4-Eyes Verify)",
                        str(len(disb_recorded_period)),
                        format_inr(non_reversed_disb_inr_period - verified_disb_inr_period),
                        str(sum(1 for d in scoped_disbs if d.verification_status == "RECORDED")),
                    ],
                    [
                        "Disbursements — REVERSED",
                        str(len(disb_reversed_period)),
                        format_inr(reversed_disb_inr_period),
                        str(sum(1 for d in scoped_disbs if d.verification_status == "REVERSED")),
                    ],
                ],
                col_width_fractions=[0.38, 0.16, 0.28, 0.18],
                right_align_cols=(1, 2, 3),
            ),
            PillarTableSpec(
                table_id="anudaan_quartile_table",
                component_key="quartile_verification",
                title="Table 3: Indexing & Quartile Breakdown (Sanctions + Claims)",
                subtitle="Distinguishes applicant-declared quartiles from verified quartiles and sanction entries.",
                headers=["Quartile", "Declared (Apps)", "Verified (Apps)", "Sanctioned (Period)", "Sanctioned INR"],
                rows=[
                    [
                        q,
                        str(declared_q_counts.get(q, 0)),
                        str(verified_q_counts.get(q, 0)),
                        str(sanction_q_counts.get(q, 0)),
                        format_inr(sanction_q_inr.get(q, 0.0)),
                    ]
                    for q in ("Q1", "Q2", "Q3", "Q4", "UNASSIGNED")
                ],
                col_width_fractions=[0.16, 0.18, 0.18, 0.20, 0.28],
                right_align_cols=(1, 2, 3, 4),
            ),
            PillarTableSpec(
                table_id="anudaan_dept_table",
                component_key="claims_pipeline",
                title="Table 4: Department-wise Claims & Period Sanction Volume",
                subtitle="Aggregated by normalized department names without exposing personal contact/bank data.",
                headers=["Department", "Applications (Scope)", "Period Sanctions", "Sanctioned Amount (INR)"],
                rows=[
                    [
                        d,
                        str(dept_app_counts.get(d, 0)),
                        str(sum(1 for s in period_sanctions if _clean_dept(s.department_name) == d)),
                        format_inr(dept_sanction_inr.get(d, 0.0)),
                    ]
                    for d in sorted(
                        set(dept_app_counts.keys()) | set(dept_sanction_inr.keys()),
                        key=lambda k: (dept_sanction_inr.get(k, 0.0), dept_app_counts.get(k, 0)),
                        reverse=True,
                    )[:25]
                ],
                col_width_fractions=[0.42, 0.18, 0.16, 0.24],
                right_align_cols=(1, 2, 3),
                empty_message="No department records matched.",
            ),
            PillarTableSpec(
                table_id="anudaan_verif_table",
                component_key="quartile_verification",
                title="Table 5: Verification Checklist Queue Breakdown",
                subtitle="Operational audit states across `yajur_anudaan_verifications`.",
                headers=["Verification Step", "Pending", "Verified", "Flagged", "Rejected"],
                rows=[
                    [
                        vt.replace("_", " ").title(),
                        str(counts.get("PENDING", 0)),
                        str(counts.get("VERIFIED", 0)),
                        str(counts.get("FLAGGED", 0)),
                        str(counts.get("REJECTED", 0)),
                    ]
                    for vt, counts in sorted(verif_matrix.items())
                ],
                col_width_fractions=[0.40, 0.15, 0.15, 0.15, 0.15],
                right_align_cols=(1, 2, 3, 4),
                empty_message="No verification checklist rows linked to scoped applications.",
            ),
        ]

        findings: List[PillarFindingItem] = []
        if period_sanctions:
            top_q = max(("Q1", "Q2", "Q3", "Q4"), key=lambda q: sanction_q_inr.get(q, 0.0))
            findings.append(
                PillarFindingItem(
                    category="Financial Allocation",
                    statement=f"During {context.period_display}, {format_inr(sanctioned_inr_period)} was sanctioned across {len(period_sanctions)} register entries; `{top_q}` accounts for the highest share ({format_inr(sanction_q_inr.get(top_q, 0.0))}).",
                    evidence="Computed from `yajur_anudaan_sanction_entries`.",
                )
            )
        if period_disbs:
            findings.append(
                PillarFindingItem(
                    category="Disbursement Four-Eyes Audit",
                    statement=f"{len(disb_verified_period)} of {len(period_disbs)} period disbursement records have completed four-eyes verification totaling {format_inr(verified_disb_inr_period)} ({len(disb_recorded_period)} awaiting verification; {len(disb_reversed_period)} reversed).",
                    evidence="Computed from `yajur_anudaan_disbursements.verification_status`.",
                )
            )
        if scoped_apps:
            top_cat = app_cat_counts.most_common(1)[0]
            findings.append(
                PillarFindingItem(
                    category="Applicant Mix",
                    statement=f"`{top_cat[0].replace('_', ' ').title()}` accounts for {top_cat[1]} of {len(scoped_apps)} scoped incentive applications.",
                    evidence="Grouped on `yajur_anudaan_applications.applicant_category`.",
                )
            )
        if not findings:
            findings.append(
                PillarFindingItem(
                    category="Activity Summary",
                    statement="No ANUDAAN applications, sanctions, or disbursements matched the selected window and filters.",
                    evidence="Verified zero matching rows across ANUDAAN tables.",
                )
            )

        metric_defs = [
            MetricDefinitionItem(
                metric="Sanctions vs. Verified Disbursements",
                definition="Sanctions sum `AnudaanSanctionEntry.sanctioned_amount`; Verified Disbursements sum `AnudaanDisbursement.amount` where `verification_status == 'VERIFIED'` (distinct from `RECORDED` or `REVERSED`).",
            ),
            MetricDefinitionItem(
                metric="Indexing & Quartile Verification",
                definition="Indexing uses `AnudaanPublication.indexing_type` (`SCOPUS`, `WEB_OF_SCIENCE`, `SCOPUS_AND_WOS`); verified quartiles use `verified_quartile` independently of `applicant_declared_quartile`.",
            ),
        ]

        overview = (
            f"ANUDAAN tracks {len(scoped_apps)} incentive claim applications ({len(period_apps)} in {context.period_display}), "
            f"{len(period_sanctions)} period sanction entries totaling {format_inr(sanctioned_inr_period)}, and "
            f"{len(disb_verified_period)} verified payouts totaling {format_inr(verified_disb_inr_period)}. "
            f"All encrypted banking and PAN records remain strictly excluded."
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
                "period_applications": len(period_apps),
                "total_applications": len(scoped_apps),
                "period_sanctions_count": len(period_sanctions),
                "period_sanctioned_inr": round(sanctioned_inr_period, 2),
                "cumulative_sanctioned_inr": round(sanctioned_inr_total, 2),
                "period_verified_disbursements_count": len(disb_verified_period),
                "period_verified_disbursed_inr": round(verified_disb_inr_period, 2),
                "period_reversed_disbursed_inr": round(reversed_disb_inr_period, 2),
                "submitted_publications_count": len(scoped_pubs),
                "csjmu_affiliated_publications": csjmu_affil_count,
                "avg_verified_jci": avg_jci,
                "indexing_breakdown": dict(idx_counts),
                "applicant_category_breakdown": dict(app_cat_counts),
            },
        )
