"""
Institutional PDF Generator for VYASAⁿ Dean Executive Reports.
Produces publication-grade, print-friendly multi-page PDF documents with:
- Official VYASAⁿ / CSJMU branded cover page
- Vector charts embedded directly inside the PDF
- Repeating table headers across page breaks
- Consistent running headers, footers, and dynamic "Page X of Y" numbering
- Complete methodology, timestamp provenance, and data limitation disclosures
"""
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.atharva_veda.nivaran.models.enums import ExecutiveReportType
from app.modules.atharva_veda.nivaran.services.reports.chart_renderer import (
    build_ageing_distribution_chart,
    build_authority_workload_chart,
    build_monthly_trend_chart,
    build_section_comparison_chart,
    build_status_distribution_chart,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ResolvedReportConfig,
    format_ist_dt,
)

PAGE_SIZE = A4  # 595.27 x 841.89 pt
MARGIN_H = 42
MARGIN_TOP = 60
MARGIN_BOTTOM = 48
USABLE_WIDTH = PAGE_SIZE[0] - (2 * MARGIN_H)  # ~511.27 pt

COLOR_NAVY = colors.HexColor("#0F2B48")
COLOR_MAROON = colors.HexColor("#5B1021")
COLOR_GOLD = colors.HexColor("#B45309")
COLOR_TEAL = colors.HexColor("#0F766E")
COLOR_BG = colors.HexColor("#F8FAFC")
COLOR_ALT_ROW = colors.HexColor("#F1F5F9")
COLOR_TEXT = colors.HexColor("#0F172A")
COLOR_MUTED = colors.HexColor("#64748B")
COLOR_BORDER = colors.HexColor("#CBD5E1")
COLOR_AMBER_BG = colors.HexColor("#FFFBEB")
COLOR_AMBER_BORDER = colors.HexColor("#FDE68A")

CSJMU_LOGO_CANDIDATES = [
    Path(__file__).resolve().parents[4] / "assets" / "branding" / "csjmu-logo.png",
    Path(__file__).resolve().parents[4] / "assets" / "branding" / "csjmu" / "csjmu-logo.png",
]


def _safe(text: Any) -> str:
    if text is None:
        return "—"
    return escape(str(text))


class ExecutiveReportCanvas(canvas.Canvas):
    """
    Two-pass canvas rendering dynamic Page X of Y numbering and running headers/footers.
    Cover page (page 1) omits the running top header.
    """

    def __init__(self, *args, report_code: str = "", scope_label: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[Dict[str, Any]] = []
        self._report_code = report_code
        self._scope_label = scope_label

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_decorations(num_pages)
            super().showPage()
        super().save()

    def _draw_decorations(self, total_pages: int):
        page_w, page_h = PAGE_SIZE
        self.saveState()

        if self._pageNumber > 1:
            # Top running header
            self.setStrokeColor(COLOR_MAROON)
            self.setLineWidth(1.0)
            self.line(MARGIN_H, page_h - 38, page_w - MARGIN_H, page_h - 38)

            self.setFont("Helvetica-Bold", 7.5)
            self.setFillColor(COLOR_NAVY)
            self.drawString(MARGIN_H, page_h - 32, "VYASAⁿ • ATHARVA VEDA (NIVARAN) — DEAN EXECUTIVE REPORT")

            self.setFont("Helvetica", 7.5)
            self.setFillColor(COLOR_MUTED)
            right_hdr = f"{self._report_code} | {self._scope_label}"[:58]
            self.drawRightString(page_w - MARGIN_H, page_h - 32, right_hdr)

        # Bottom running footer on all pages
        self.setStrokeColor(COLOR_BORDER)
        self.setLineWidth(0.6)
        self.line(MARGIN_H, 36, page_w - MARGIN_H, 36)

        self.setFont("Helvetica", 7.5)
        self.setFillColor(COLOR_MUTED)
        self.drawString(
            MARGIN_H,
            24,
            "Chhatrapati Shahu Ji Maharaj University, Kanpur • Institutional Grievance Governance",
        )
        self.drawRightString(page_w - MARGIN_H, 24, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def build_executive_report_pdf(
    output_path: str,
    report_code: str,
    config: ResolvedReportConfig,
    generated_by_name: str,
    generated_by_designation: str,
    analytics: Dict[str, Any],
    section_perf: Dict[str, Any],
    authority_perf: Dict[str, Any],
    findings_data: Dict[str, Any],
) -> int:
    """
    Compiles the complete Executive Report PDF at `output_path`.
    Returns total rendered page count.
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    scope_label = (
        "Overall Grievance Ecosystem"
        if config.report_type == ExecutiveReportType.OVERALL
        else (config.section_name or "Individual Section")
    )

    class BoundCanvas(ExecutiveReportCanvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, report_code=report_code, scope_label=scope_label, **kwargs)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=PAGE_SIZE,
        leftMargin=MARGIN_H,
        rightMargin=MARGIN_H,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=config.title,
        author=generated_by_name,
        subject="VYASA Dean Executive Grievance Report",
    )

    base_styles = getSampleStyleSheet()
    s_cover_uni = ParagraphStyle(
        "CoverUni",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=20,
        textColor=COLOR_MAROON,
        alignment=1,
    )
    s_cover_sub = ParagraphStyle(
        "CoverSub",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=14,
        textColor=COLOR_NAVY,
        alignment=1,
    )
    s_cover_title = ParagraphStyle(
        "CoverTitle",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=26,
        textColor=COLOR_NAVY,
        alignment=1,
    )
    s_cover_scope = ParagraphStyle(
        "CoverScope",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=COLOR_GOLD,
        alignment=1,
    )
    s_h1 = ParagraphStyle(
        "SectionH1",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=COLOR_NAVY,
        spaceBefore=12,
        spaceAfter=6,
    )
    s_h2 = ParagraphStyle(
        "SectionH2",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=COLOR_MAROON,
        spaceBefore=8,
        spaceAfter=4,
    )
    s_body = ParagraphStyle(
        "Body",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12.5,
        textColor=COLOR_TEXT,
    )
    s_muted = ParagraphStyle(
        "Muted",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=COLOR_MUTED,
    )
    s_th = ParagraphStyle(
        "TableHead",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.6,
        leading=10,
        textColor=colors.white,
    )
    s_td = ParagraphStyle(
        "TableCell",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=7.6,
        leading=10,
        textColor=COLOR_TEXT,
    )
    s_td_bold = ParagraphStyle(
        "TableCellBold",
        parent=s_td,
        fontName="Helvetica-Bold",
        textColor=COLOR_NAVY,
    )

    def make_styled_table(
        rows: List[List[Any]],
        col_widths: List[float],
        center_cols: Optional[List[int]] = None,
    ) -> Table:
        tbl = Table(rows, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_ALT_ROW]),
            ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, COLOR_BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]
        if center_cols:
            for c_idx in center_cols:
                style_cmds.append(("ALIGN", (c_idx, 0), (c_idx, -1), "CENTER"))
        tbl.setStyle(TableStyle(style_cmds))
        return tbl

    selected = set(config.selected_components)
    summary = analytics["executive_summary"]
    story: List[Any] = []

    # =========================================================================
    # 1. OFFICIAL VYASAⁿ BRANDED COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 18))
    logo_path = next((p for p in CSJMU_LOGO_CANDIDATES if p.exists()), None)
    if logo_path:
        try:
            img = Image(str(logo_path), width=26 * mm, height=26 * mm)
            img.hAlign = "CENTER"
            story.append(img)
            story.append(Spacer(1, 10))
        except Exception:
            pass

    story.append(Paragraph("CHHATRAPATI SHAHU JI MAHARAJ UNIVERSITY, KANPUR", s_cover_uni))
    story.append(Spacer(1, 3))
    story.append(Paragraph("VYASAⁿ RESEARCH & GOVERNANCE ECOSYSTEM • ATHARVA VEDA (NIVARAN)", s_cover_sub))
    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="85%", thickness=2, color=COLOR_MAROON, spaceBefore=2, spaceAfter=22))

    story.append(Paragraph("OFFICE OF THE DEAN — EXECUTIVE GOVERNANCE REPORT", s_cover_scope))
    story.append(Spacer(1, 10))
    story.append(Paragraph(_safe(config.title), s_cover_title))
    story.append(Spacer(1, 14))

    scope_badge_text = (
        "SCOPE: OVERALL GRIEVANCE ECOSYSTEM (ALL SECTIONS)"
        if config.report_type == ExecutiveReportType.OVERALL
        else f"SCOPE: {_safe(config.section_name).upper()}"
    )
    badge_tbl = Table(
        [[Paragraph(f"<b>{scope_badge_text}</b>", ParagraphStyle("Bdg", parent=s_body, alignment=1, textColor=COLOR_NAVY, fontSize=9.5))]],
        colWidths=[USABLE_WIDTH - 60],
    )
    badge_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG),
            ("BOX", (0, 0), (-1, -1), 1.0, COLOR_NAVY),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )
    badge_tbl.hAlign = "CENTER"
    story.append(badge_tbl)
    story.append(Spacer(1, 24))

    cover_meta = [
        [Paragraph("<b>Report Reference Code</b>", s_td_bold), Paragraph(_safe(report_code), s_td)],
        [Paragraph("<b>Report Classification</b>", s_td_bold), Paragraph("Overall Ecosystem Report" if config.report_type == ExecutiveReportType.OVERALL else "Individual Section Report", s_td)],
        [Paragraph("<b>Selected Scope</b>", s_td_bold), Paragraph(_safe(scope_label), s_td)],
        [Paragraph("<b>Reporting Period</b>", s_td_bold), Paragraph(_safe(config.period_display), s_td)],
        [Paragraph("<b>Generated By</b>", s_td_bold), Paragraph(f"{_safe(generated_by_name)} ({_safe(generated_by_designation)})", s_td)],
        [Paragraph("<b>Generation Timestamp</b>", s_td_bold), Paragraph(_safe(format_ist_dt(config.as_of_utc)), s_td)],
        [Paragraph("<b>Included Components</b>", s_td_bold), Paragraph(_safe(", ".join(c.replace("_", " ").title() for c in config.selected_components)), s_td)],
        [Paragraph("<b>Data Confidentiality</b>", s_td_bold), Paragraph("Executive Aggregate Report — Zero Applicant PII Exposed", s_td)],
    ]
    cover_tbl = Table(cover_meta, colWidths=[165, USABLE_WIDTH - 165])
    cover_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), COLOR_ALT_ROW),
            ("BACKGROUND", (1, 0), (1, -1), colors.white),
            ("BOX", (0, 0), (-1, -1), 1, COLOR_BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(cover_tbl)
    story.append(Spacer(1, 26))

    # Executive Snapshot Box on Cover
    cover_kpi = [
        [
            Paragraph(f"<b>{summary['period_received_count']}</b><br/><font size=7 color='#64748B'>Period Intake</font>", ParagraphStyle("CK", parent=s_body, alignment=1, fontSize=13)),
            Paragraph(f"<b>{summary['period_resolved_count']}</b><br/><font size=7 color='#64748B'>Resolved in Period</font>", ParagraphStyle("CK", parent=s_body, alignment=1, fontSize=13)),
            Paragraph(f"<b>{summary['current_outstanding_active']}</b><br/><font size=7 color='#64748B'>Current Active Backlog</font>", ParagraphStyle("CK", parent=s_body, alignment=1, fontSize=13)),
            Paragraph(
                f"<b>{summary['cohort_resolution_rate_pct'] if summary['cohort_resolution_rate_pct'] is not None else 'N/A'}%</b><br/><font size=7 color='#64748B'>Cohort Resolution Rate</font>",
                ParagraphStyle("CK", parent=s_body, alignment=1, fontSize=13),
            ),
        ]
    ]
    ck_tbl = Table(cover_kpi, colWidths=[USABLE_WIDTH / 4.0] * 4)
    ck_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG),
            ("BOX", (0, 0), (-1, -1), 1, COLOR_NAVY),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ])
    )
    story.append(ck_tbl)
    story.append(PageBreak())

    sec_num = 1

    # =========================================================================
    # 2. EXECUTIVE SUMMARY & KPI SUMMARY
    # =========================================================================
    if "executive_summary" in selected:
        story.append(Paragraph(f"{sec_num}. EXECUTIVE SUMMARY & KPI OVERVIEW", s_h1))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))
        story.append(
            Paragraph(
                f"This section separates <b>period activity</b> ({_safe(config.period_display)}) from the "
                f"<b>current outstanding backlog</b> as of {_safe(format_ist_dt(config.as_of_utc))}. "
                f"Scope coverage includes {summary['section_coverage_counts']['subject_clusters']} Subject Cluster(s), "
                f"{summary['section_coverage_counts']['grievance_clusters']} Grievance Cluster(s), "
                f"{summary['section_coverage_counts']['categories']} Category(ies), and "
                f"{summary['section_coverage_counts']['active_authorities']} active institutional authorities.",
                s_body,
            )
        )
        story.append(Spacer(1, 8))

        kpi_rows = [
            [
                Paragraph("Metric Category", s_th),
                Paragraph("Key Performance Indicator", s_th),
                Paragraph("Value", s_th),
                Paragraph("Timestamp / Calculation Basis", s_th),
            ],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Total Grievances Received", s_td), Paragraph(str(summary["period_received_count"]), s_td_bold), Paragraph("Grievance.created_at within period", s_td)],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Total Cases Resolved", s_td), Paragraph(str(summary["period_resolved_count"]), s_td_bold), Paragraph("Grievance.resolved_at within period", s_td)],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Total Cases Formally Closed", s_td), Paragraph(str(summary["period_closed_count"]), s_td_bold), Paragraph("Grievance.closed_at within period", s_td)],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Period Cohort Resolution Rate", s_td), Paragraph(f"{summary['cohort_resolution_rate_pct']}%" if summary["cohort_resolution_rate_pct"] is not None else "N/A", s_td_bold), Paragraph("Period intakes now RESOLVED or CLOSED", s_td)],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Period Throughput Ratio", s_td), Paragraph(f"{summary['period_throughput_ratio_pct']}%" if summary["period_throughput_ratio_pct"] is not None else "N/A", s_td_bold), Paragraph("Resolved in period / Received in period", s_td)],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Average Lifecycle Resolution Time", s_td), Paragraph(f"{summary['avg_resolution_time_display']} (n={summary['resolution_time_sample_count']})", s_td_bold), Paragraph("Mean(resolved_at - created_at) where valid", s_td)],
            [Paragraph("Period Activity", s_td_bold), Paragraph("Median Lifecycle Resolution Time", s_td), Paragraph(summary["median_resolution_time_display"], s_td_bold), Paragraph("Median(resolved_at - created_at)", s_td)],
            [Paragraph("Current Backlog", s_td_bold), Paragraph("Total Outstanding Active Cases", s_td), Paragraph(str(summary["current_outstanding_active"]), s_td_bold), Paragraph("All non-RESOLVED/non-CLOSED cases in scope", s_td)],
            [Paragraph("Current Backlog", s_td_bold), Paragraph("Pending Intake / Triage / Assigned", s_td), Paragraph(str(summary["current_pending_intake_triage"]), s_td_bold), Paragraph("SUBMITTED, AI_PROCESSING, PENDING_REVIEW, ASSIGNED", s_td)],
            [Paragraph("Current Backlog", s_td_bold), Paragraph("In Progress / Awaiting Info", s_td), Paragraph(f"{summary['current_in_progress']} / {summary['current_awaiting_information']}", s_td_bold), Paragraph("IN_PROGRESS / AWAITING_INFORMATION", s_td)],
            [Paragraph("Current Backlog", s_td_bold), Paragraph("Escalated / Reopened (Active)", s_td), Paragraph(f"{summary['current_escalated']} / {summary['current_reopened']}", s_td_bold), Paragraph("ESCALATED / REOPENED", s_td)],
            [Paragraph("Current Backlog", s_td_bold), Paragraph("Long-Pending (>30 Days)", s_td), Paragraph(str(summary["long_pending_over_30d_count"]), s_td_bold), Paragraph("Active cases with (as_of - created_at) > 30d", s_td)],
        ]
        story.append(make_styled_table(kpi_rows, [85, 165, 95, USABLE_WIDTH - 345], center_cols=[2]))
        story.append(Spacer(1, 12))
        sec_num += 1

    # =========================================================================
    # 3. GRIEVANCE ANALYTICS, CHARTS & HISTORICAL COMPARISON
    # =========================================================================
    if "grievance_analytics" in selected:
        story.append(Paragraph(f"{sec_num}. GRIEVANCE ANALYTICS, STATUS WORKFLOW & TRENDS", s_h1))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))

        # Chart 1: Status Distribution (All 10 statuses)
        scoped_status = analytics["status_distribution"]["all_scoped"]
        period_status = analytics["status_distribution"]["period_intake"]
        story.append(KeepTogether([
            build_status_distribution_chart(scoped_status, title="Grievance Status Distribution Across Scope (All 10 States)", width=USABLE_WIDTH),
            Spacer(1, 8),
        ]))

        status_rows = [
            [Paragraph("Lifecycle Status", s_th), Paragraph("Period Intake Cohort", s_th), Paragraph("Current Ecosystem Total", s_th), Paragraph("Workflow Classification", s_th)]
        ]
        status_notes = {
            "SUBMITTED": "Initial scholar submission",
            "AI_PROCESSING": "Automated classification stage",
            "PENDING_REVIEW": "Awaiting Manager triage",
            "ASSIGNED": "Assigned to handling authority",
            "IN_PROGRESS": "Under active inquiry / redressal",
            "AWAITING_INFORMATION": "Pending scholar/dept documents",
            "ESCALATED": "Escalated to higher / Dean review",
            "RESOLVED": "Resolution issued; awaiting closure",
            "CLOSED": "Formally closed & E-File sealed",
            "REOPENED": "Reopened after applicant petition",
        }
        for st_key, st_cnt in scoped_status.items():
            status_rows.append([
                Paragraph(_safe(st_key.replace("_", " ")), s_td_bold),
                Paragraph(str(period_status.get(st_key, 0)), s_td),
                Paragraph(str(st_cnt), s_td),
                Paragraph(status_notes.get(st_key, "-"), s_td),
            ])
        story.append(make_styled_table(status_rows, [120, 95, 105, USABLE_WIDTH - 320], center_cols=[1, 2]))
        story.append(Spacer(1, 12))

        # Chart 2: Monthly Trends
        monthly = analytics["monthly_trends"]
        story.append(KeepTogether([
            build_monthly_trend_chart(monthly, title="Monthly Grievances Received vs. Resolved (IST Calendar Months)", width=USABLE_WIDTH),
            Spacer(1, 8),
        ]))

        if monthly:
            m_rows = [[Paragraph("Month (IST)", s_th), Paragraph("Received", s_th), Paragraph("Resolved", s_th), Paragraph("Closed", s_th), Paragraph("Net Backlog Change", s_th)]]
            for m in monthly:
                m_rows.append([
                    Paragraph(_safe(m["month_label"]), s_td_bold),
                    Paragraph(str(m["received_count"]), s_td),
                    Paragraph(str(m["resolved_count"]), s_td),
                    Paragraph(str(m["closed_count"]), s_td),
                    Paragraph(f"{m['net_change']:+d}", s_td),
                ])
            story.append(make_styled_table(m_rows, [120, 90, 90, 90, USABLE_WIDTH - 390], center_cols=[1, 2, 3, 4]))
            story.append(Spacer(1, 10))

        # Historical Period Comparison
        comp = analytics.get("period_comparison")
        if comp and comp.get("supported"):
            story.append(Paragraph("Historical Period-over-Period Comparison", s_h2))
            comp_rows = [
                [Paragraph("Metric", s_th), Paragraph("Current Period", s_th), Paragraph(f"Prior Window ({_safe(comp['previous_period_label'])})", s_th), Paragraph("Change", s_th)],
                [
                    Paragraph("Grievances Received", s_td_bold),
                    Paragraph(str(comp["current_received"]), s_td),
                    Paragraph(str(comp["previous_received"]), s_td),
                    Paragraph(f"{comp['received_delta']:+d} ({comp['received_pct_change']:+.1f}%)" if comp["received_pct_change"] is not None else f"{comp['received_delta']:+d}", s_td),
                ],
                [
                    Paragraph("Grievances Resolved", s_td_bold),
                    Paragraph(str(comp["current_resolved"]), s_td),
                    Paragraph(str(comp["previous_resolved"]), s_td),
                    Paragraph(f"{comp['resolved_delta']:+d} ({comp['resolved_pct_change']:+.1f}%)" if comp["resolved_pct_change"] is not None else f"{comp['resolved_delta']:+d}", s_td),
                ],
                [
                    Paragraph("Avg. Resolution Time", s_td_bold),
                    Paragraph(_safe(comp["current_avg_resolution_display"]), s_td),
                    Paragraph(_safe(comp["previous_avg_resolution_display"]), s_td),
                    Paragraph("—", s_td),
                ],
            ]
            story.append(make_styled_table(comp_rows, [130, 95, 180, USABLE_WIDTH - 405], center_cols=[1, 2, 3]))
            story.append(Spacer(1, 12))

        sec_num += 1

    # =========================================================================
    # 4. SECTION-WISE PERFORMANCE
    # =========================================================================
    if "section_performance" in selected:
        story.append(Paragraph(f"{sec_num}. SECTION-WISE PERFORMANCE ANALYSIS", s_h1))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))

        sc_rows = section_perf.get("subject_clusters", [])
        gc_rows = section_perf.get("grievance_clusters", [])
        cat_rows = section_perf.get("categories", [])

        chart_rows = sc_rows if len(sc_rows) > 1 else (gc_rows if len(gc_rows) > 1 else cat_rows)
        chart_title = (
            "Subject Cluster Performance Comparison"
            if len(sc_rows) > 1
            else ("Grievance Cluster Comparison" if len(gc_rows) > 1 else "Category Distribution Comparison")
        )
        story.append(KeepTogether([
            build_section_comparison_chart(chart_rows, title=chart_title, width=USABLE_WIDTH),
            Spacer(1, 8),
        ]))

        def build_sec_table(rows: List[Dict[str, Any]], label_hdr: str, owner_hdr: str) -> Table:
            t_rows = [[
                Paragraph(label_hdr, s_th),
                Paragraph(owner_hdr, s_th),
                Paragraph("Recv", s_th),
                Paragraph("Asgn", s_th),
                Paragraph("Resv", s_th),
                Paragraph("Active", s_th),
                Paragraph(">30d", s_th),
                Paragraph("Cohort Rate", s_th),
                Paragraph("Avg Time", s_th),
            ]]
            for r in rows:
                rate_str = f"{r['cohort_resolution_rate_pct']}%" if r["cohort_resolution_rate_pct"] is not None else "N/A"
                t_rows.append([
                    Paragraph(f"<b>{_safe(r['code_or_number'])}</b> {_safe(r['name'])}", s_td),
                    Paragraph(_safe(r["authority_name"]), s_td),
                    Paragraph(str(r["received_in_period"]), s_td),
                    Paragraph(str(r["assigned_in_period"]), s_td),
                    Paragraph(str(r["resolved_in_period"]), s_td),
                    Paragraph(str(r["current_active"]), s_td_bold),
                    Paragraph(str(r["long_pending_over_30d"]), s_td),
                    Paragraph(rate_str, s_td),
                    Paragraph(_safe(r["avg_resolution_display"]), s_td),
                ])
            return make_styled_table(
                t_rows,
                [122, 108, 32, 32, 32, 38, 32, 55, USABLE_WIDTH - 451],
                center_cols=[2, 3, 4, 5, 6, 7, 8],
            )

        if sc_rows:
            story.append(Paragraph("Academic Subject Clusters (Assistant Dean Jurisdictions)", s_h2))
            story.append(build_sec_table(sc_rows, "Subject Cluster", "Assistant Dean"))
            story.append(Spacer(1, 10))

        if gc_rows:
            story.append(Paragraph("Grievance Domain Clusters (Associate Dean Jurisdictions)", s_h2))
            story.append(build_sec_table(gc_rows, "Grievance Cluster", "Associate Dean"))
            story.append(Spacer(1, 10))

        if cat_rows:
            story.append(Paragraph("Grievance Categories Breakdown", s_h2))
            story.append(build_sec_table(cat_rows, "Category", "Routing / Owner"))
            story.append(Spacer(1, 10))

        sub_bd = section_perf.get("subject_breakdown", [])
        if sub_bd:
            story.append(Paragraph("Academic Subjects Within Selected Section", s_h2))
            story.append(build_sec_table(sub_bd, "Subject", "Cluster Assistant Dean"))
            story.append(Spacer(1, 10))

        sec_num += 1

    # =========================================================================
    # 5. FULL AUTHORITY PERFORMANCE ANALYSIS
    # =========================================================================
    if "authority_performance" in selected:
        story.append(Paragraph(f"{sec_num}. FULL AUTHORITY PERFORMANCE & WORKLOAD ANALYSIS", s_h1))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))
        story.append(
            Paragraph(
                f"{_safe(authority_perf['history_mode_note'])} Metrics strictly distinguish "
                "<b>unique cases assigned during the period</b> from <b>currently assigned active workload</b>. "
                "Reassigned cases are tracked separately without double-counting unique grievances. "
                "No speculative performance rankings are applied.",
                s_body,
            )
        )
        story.append(Spacer(1, 8))

        auth_rows = authority_perf.get("authorities", [])
        story.append(KeepTogether([
            build_authority_workload_chart(auth_rows, width=USABLE_WIDTH),
            Spacer(1, 8),
        ]))

        if auth_rows:
            a_tbl_rows = [[
                Paragraph("Authority & Designation", s_th),
                Paragraph("Section", s_th),
                Paragraph("Asgn (Per.)", s_th),
                Paragraph("Reasgn Out", s_th),
                Paragraph("Resv (Per.)", s_th),
                Paragraph("Active Now", s_th),
                Paragraph("Share", s_th),
                Paragraph("Eff. %", s_th),
                Paragraph("Avg Handle", s_th),
                Paragraph(">30d", s_th),
            ]]
            for a in auth_rows:
                eff_str = f"{a['resolution_efficiency_pct']}%" if a["resolution_efficiency_pct"] is not None else "N/A"
                a_tbl_rows.append([
                    Paragraph(f"<b>{_safe(a['name'])}</b><br/><font size=6.8 color='#64748B'>{_safe(a['designation'])}</font>", s_td),
                    Paragraph(_safe(a["section"]), s_td),
                    Paragraph(str(a["period_assigned_unique"]), s_td),
                    Paragraph(str(a["period_reassigned_out_unique"]), s_td),
                    Paragraph(str(a["period_resolved_unique"]), s_td),
                    Paragraph(str(a["current_active_workload"]), s_td_bold),
                    Paragraph(f"{a['workload_share_pct']}%", s_td),
                    Paragraph(eff_str, s_td),
                    Paragraph(_safe(a["avg_handling_display"]), s_td),
                    Paragraph(str(a["long_pending_over_30d"]), s_td),
                ])
            story.append(
                make_styled_table(
                    a_tbl_rows,
                    [112, 92, 36, 36, 36, 38, 36, 36, 56, USABLE_WIDTH - 478],
                    center_cols=[2, 3, 4, 5, 6, 7, 8, 9],
                )
            )
            story.append(Spacer(1, 6))
            story.append(
                Paragraph(
                    "<i>Note: 'Asgn (Per.)' = unique grievances assigned during reporting period; "
                    "'Active Now' = unique unresolved cases currently assigned; 'Eff. %' = resolved in period / "
                    "unique cases engaged in period; 'Avg Handle' = mean(resolved_at - assignment.assigned_at) where timestamps exist.</i>",
                    s_muted,
                )
            )
        else:
            story.append(Paragraph("No authority records matched the selected scope.", s_body))
        story.append(Spacer(1, 12))
        sec_num += 1

    # =========================================================================
    # 6. PENDING CASE & AGEING ANALYSIS
    # =========================================================================
    if "pending_analysis" in selected:
        pending = analytics["pending_analysis"]
        story.append(Paragraph(f"{sec_num}. PENDING CASE & AGEING ANALYSIS", s_h1))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))

        story.append(KeepTogether([
            build_ageing_distribution_chart(pending["ageing_distribution"], width=USABLE_WIDTH),
            Spacer(1, 8),
        ]))

        age_rows = [[
            Paragraph("Ageing Bracket (Elapsed Days Since Submission)", s_th),
            Paragraph("Active Cases", s_th),
            Paragraph("% of Active Backlog", s_th),
            Paragraph("High / Critical Priority", s_th),
        ]]
        for b in pending["ageing_distribution"]:
            age_rows.append([
                Paragraph(_safe(b["label"]), s_td_bold),
                Paragraph(str(b["count"]), s_td),
                Paragraph(f"{b['percentage']}%", s_td),
                Paragraph(str(b["high_critical_count"]), s_td),
            ])
        story.append(make_styled_table(age_rows, [210, 95, 105, USABLE_WIDTH - 410], center_cols=[1, 2, 3]))
        story.append(Spacer(1, 10))

        # Pending by Authority summary
        if pending["by_authority"]:
            story.append(Paragraph("Current Pending Cases by Assigned Authority", s_h2))
            pa_rows = [[Paragraph("Current Assigned Authority", s_th), Paragraph("Active Pending Cases", s_th)]]
            for item in pending["by_authority"]:
                pa_rows.append([Paragraph(_safe(item["name"]), s_td_bold), Paragraph(str(item["count"]), s_td)])
            story.append(make_styled_table(pa_rows, [360, USABLE_WIDTH - 360], center_cols=[1]))
            story.append(Spacer(1, 10))

        # Long-Pending Cases (>30 days)
        lp_cases = pending.get("long_pending_cases", [])
        story.append(Paragraph(f"Long-Pending Active Cases (> {pending['long_pending_threshold_days']} Days) — Total: {pending['long_pending_count']}", s_h2))
        if lp_cases:
            lp_rows = [[
                Paragraph("Tracking ID", s_th),
                Paragraph("Section", s_th),
                Paragraph("Category", s_th),
                Paragraph("Current Authority", s_th),
                Paragraph("Status", s_th),
                Paragraph("Priority", s_th),
                Paragraph("Age", s_th),
            ]]
            for c in lp_cases:
                lp_rows.append([
                    Paragraph(_safe(c["tracking_id"]), s_td_bold),
                    Paragraph(_safe(c["subject_cluster"]), s_td),
                    Paragraph(_safe(c["category"]), s_td),
                    Paragraph(_safe(c["authority_name"]), s_td),
                    Paragraph(_safe(c["status"].replace("_", " ")), s_td),
                    Paragraph(_safe(c["priority"]), s_td),
                    Paragraph(_safe(c["age_display"]), s_td_bold),
                ])
            story.append(make_styled_table(lp_rows, [76, 95, 82, 92, 68, 48, USABLE_WIDTH - 461], center_cols=[4, 5, 6]))
        else:
            story.append(Paragraph("No active grievances currently exceed the 30-day long-pending threshold in this scope.", s_body))
        story.append(Spacer(1, 12))
        sec_num += 1

    # =========================================================================
    # 7. FACTUAL ANALYTICAL FINDINGS
    # =========================================================================
    if "analytical_findings" in selected:
        story.append(Paragraph(f"{sec_num}. KEY ANALYTICAL FINDINGS & OBSERVATIONS", s_h1))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))

        f_rows = [[Paragraph("Dimension", s_th), Paragraph("Factual Finding", s_th), Paragraph("Supporting Computed Evidence", s_th)]]
        for f in findings_data.get("findings", []):
            f_rows.append([
                Paragraph(_safe(f["category"]), s_td_bold),
                Paragraph(_safe(f["headline"]), s_td_bold),
                Paragraph(_safe(f["evidence"]), s_td),
            ])
        story.append(make_styled_table(f_rows, [95, 165, USABLE_WIDTH - 260]))
        story.append(Spacer(1, 12))
        sec_num += 1

    # =========================================================================
    # 8. METHODOLOGY, METRIC DEFINITIONS & DATA LIMITATIONS
    # =========================================================================
    story.append(Paragraph(f"{sec_num}. METHODOLOGY, DEFINITIONS & DATA LIMITATIONS", s_h1))
    story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER, spaceAfter=8))

    method_items = [
        ("Reporting Timezone", "All calendar boundaries and display timestamps are normalized to Asia/Kolkata (IST, UTC+05:30)."),
        ("Period Inclusion Rules", "Intake counts filter by Grievance.created_at; resolution counts filter by Grievance.resolved_at; closure counts filter by Grievance.closed_at. Current active backlog reflects live unresolved cases at generation time."),
        ("Resolution Rate Definitions", "Cohort Resolution Rate = % of period intakes currently RESOLVED or CLOSED. Period Throughput Ratio = resolved in period / received in period."),
        ("Authority Attribution", "Computed using nivaran_assignments history with unique grievance.id deduplication. Where an active case lacks an Assignment row, Grievance.assigned_authority_id is used and explicitly flagged."),
        ("Pending Case Ageing", "Elapsed days from Grievance.created_at to report generation timestamp, grouped into 0–7d, 8–15d, 16–30d, 31–60d, and >60d buckets."),
        ("Privacy & Data Protection", "Executive reports exclude all scholar personal identifiers (names, emails, mobile numbers, registration numbers, and raw grievance descriptions)."),
    ]
    m_def_rows = [[Paragraph("Methodology Area", s_th), Paragraph("Verified Definition", s_th)]]
    for k, v in method_items:
        m_def_rows.append([Paragraph(_safe(k), s_td_bold), Paragraph(_safe(v), s_td)])
    story.append(make_styled_table(m_def_rows, [135, USABLE_WIDTH - 135]))
    story.append(Spacer(1, 10))

    lims = findings_data.get("data_limitations", [])
    if lims:
        lim_text = "<br/>".join(f"• {_safe(l)}" for l in lims)
        lim_tbl = Table(
            [[Paragraph(f"<b>DATA LIMITATIONS & SCHEMA DISCLOSURES</b><br/>{lim_text}", ParagraphStyle("Lim", parent=s_body, fontSize=8, leading=11.5))]],
            colWidths=[USABLE_WIDTH],
        )
        lim_tbl.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_AMBER_BG),
                ("BOX", (0, 0), (-1, -1), 0.9, COLOR_AMBER_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ])
        )
        story.append(lim_tbl)

    # Capture page count using a mutable holder inside BoundCanvas
    page_counter = {"count": 1}

    class CountingCanvas(BoundCanvas):
        def save(self):
            page_counter["count"] = len(self._saved_page_states) or 1
            super().save()

    doc.build(story, canvasmaker=CountingCanvas)
    return page_counter["count"]
