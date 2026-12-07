"""
Unified Institutional PDF Engine for VYASAᴺ Multi-Pillar Executive Reports.
Renders any `PillarReportPayload` (Ecosystem, SAMIKSHA, NIVARAN, ANUDAAN,
Knowledge Centre, or future pillars) with:
- Official VYASAᴺ / CSJMU branded cover page
- Dynamic pillar running headers, footers, and two-pass "Page X of Y" numbering
- Responsive KPI grids, embedded vector ReportLab charts, and multi-page repeating-header tables
- Verified Analytical Findings, Metric Definitions, and Data Limitations
"""
from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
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

from app.services.reporting.chart_renderer import render_chart_drawing
from app.services.reporting.contracts import PillarKpiItem, PillarReportPayload, PillarTableSpec
from app.services.reporting.time_utils import format_ist_dt

PAGE_SIZE = A4
MARGIN_H = 42
MARGIN_TOP = 60
MARGIN_BOTTOM = 48
USABLE_WIDTH = PAGE_SIZE[0] - (2 * MARGIN_H)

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
    Path(__file__).resolve().parents[2] / "assets" / "branding" / "csjmu-logo.png",
    Path(__file__).resolve().parents[2] / "assets" / "branding" / "csjmu" / "csjmu-logo.png",
]


def _safe(text: Any) -> str:
    if text is None:
        return "—"
    return escape(str(text))


class CentralExecutiveCanvas(canvas.Canvas):
    """Two-pass canvas rendering dynamic Page X of Y numbering and pillar headers/footers."""

    def __init__(
        self,
        *args,
        report_code: str = "",
        pillar_banner: str = "VYASAᴺ EXECUTIVE INTELLIGENCE",
        scope_label: str = "",
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[Dict[str, Any]] = []
        self._report_code = report_code
        self._pillar_banner = pillar_banner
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
            self.setStrokeColor(COLOR_MAROON)
            self.setLineWidth(1.0)
            self.line(MARGIN_H, page_h - 38, page_w - MARGIN_H, page_h - 38)

            self.setFont("Helvetica-Bold", 7.5)
            self.setFillColor(COLOR_NAVY)
            self.drawString(MARGIN_H, page_h - 32, f"VYASAᴺ • {self._pillar_banner.upper()}"[:62])

            self.setFont("Helvetica", 7.5)
            self.setFillColor(COLOR_MUTED)
            right_hdr = f"{self._report_code} | {self._scope_label}"[:58]
            self.drawRightString(page_w - MARGIN_H, page_h - 32, right_hdr)

        self.setStrokeColor(COLOR_BORDER)
        self.setLineWidth(0.6)
        self.line(MARGIN_H, 36, page_w - MARGIN_H, 36)

        self.setFont("Helvetica", 7.5)
        self.setFillColor(COLOR_MUTED)
        self.drawString(
            MARGIN_H,
            24,
            "CSJMU Research & Development Cell (VYASAᴺ) • Institutional Executive Dossier",
        )
        self.drawRightString(page_w - MARGIN_H, 24, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _build_styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_uni": ParagraphStyle(
            "CoverUni",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=COLOR_MAROON,
            alignment=1,
        ),
        "cover_sub": ParagraphStyle(
            "CoverSub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=COLOR_MUTED,
            alignment=1,
        ),
        "cover_title": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=26,
            textColor=COLOR_NAVY,
            alignment=1,
            spaceAfter=8,
        ),
        "cover_badge": ParagraphStyle(
            "CoverBadge",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=COLOR_TEAL,
            alignment=1,
        ),
        "h1": ParagraphStyle(
            "SectionH1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=COLOR_NAVY,
            spaceBefore=12,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "SectionH2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            textColor=COLOR_MAROON,
            spaceBefore=8,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "BodyTextClean",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.0,
            leading=13,
            textColor=COLOR_TEXT,
            spaceAfter=4,
        ),
        "muted": ParagraphStyle(
            "MutedNote",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.0,
            leading=11,
            textColor=COLOR_MUTED,
            spaceAfter=4,
        ),
        "kpi_label": ParagraphStyle(
            "KpiLabel",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=10,
            textColor=COLOR_MUTED,
        ),
        "kpi_val": ParagraphStyle(
            "KpiVal",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            textColor=COLOR_NAVY,
        ),
        "kpi_sub": ParagraphStyle(
            "KpiSub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.2,
            leading=9.5,
            textColor=COLOR_MUTED,
        ),
        "th": ParagraphStyle(
            "TableHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.8,
            leading=10,
            textColor=colors.white,
        ),
        "td": ParagraphStyle(
            "TableCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.8,
            leading=10.5,
            textColor=COLOR_TEXT,
        ),
        "td_r": ParagraphStyle(
            "TableCellRight",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.8,
            leading=10.5,
            textColor=COLOR_TEXT,
            alignment=2,
        ),
        "td_c": ParagraphStyle(
            "TableCellCenter",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.8,
            leading=10.5,
            textColor=COLOR_TEXT,
            alignment=1,
        ),
    }


def _find_logo_path() -> str | None:
    for p in CSJMU_LOGO_CANDIDATES:
        if p.exists():
            return str(p)
    return None


def _kpi_grid(kpis: List[PillarKpiItem], styles: Dict[str, ParagraphStyle]) -> Table:
    cols = 3
    rows_data: List[List[Any]] = []
    tone_accent = {
        "navy": COLOR_NAVY,
        "teal": COLOR_TEAL,
        "amber": COLOR_GOLD,
        "maroon": COLOR_MAROON,
        "neutral": COLOR_MUTED,
    }
    for i in range(0, len(kpis), cols):
        chunk = kpis[i : i + cols]
        row_cells = []
        for kpi in chunk:
            val_style = ParagraphStyle(
                f"KpiVal_{kpi.key}",
                parent=styles["kpi_val"],
                textColor=tone_accent.get(kpi.tone, COLOR_NAVY),
            )
            cell_content = [
                Paragraph(_safe(kpi.label.upper()), styles["kpi_label"]),
                Spacer(1, 2),
                Paragraph(_safe(kpi.value), val_style),
                Spacer(1, 2),
                Paragraph(_safe(kpi.subtext), styles["kpi_sub"]),
            ]
            row_cells.append(cell_content)
        while len(row_cells) < cols:
            row_cells.append("")
        rows_data.append(row_cells)

    t = Table(rows_data, colWidths=[USABLE_WIDTH / cols] * cols)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG),
                ("BOX", (0, 0), (-1, -1), 0.7, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def _render_table_flowable(spec: PillarTableSpec, styles: Dict[str, ParagraphStyle]):
    header_cells = [Paragraph(_safe(h), styles["th"]) for h in spec.headers]
    body_rows: List[List[Any]] = []

    for r in spec.rows:
        row_cells = []
        for idx, val in enumerate(r):
            if idx in spec.right_align_cols:
                st = styles["td_r"]
            elif idx in spec.center_align_cols:
                st = styles["td_c"]
            else:
                st = styles["td"]
            row_cells.append(Paragraph(_safe(val), st))
        body_rows.append(row_cells)

    if not body_rows:
        return Paragraph(_safe(spec.empty_message), styles["muted"])

    fractions = spec.col_width_fractions
    if fractions and len(fractions) == len(spec.headers):
        col_widths = [USABLE_WIDTH * f for f in fractions]
    else:
        col_widths = [USABLE_WIDTH / len(spec.headers)] * len(spec.headers)

    t = Table([header_cells] + body_rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COLOR_ALT_ROW]),
                ("BOX", (0, 0), (-1, -1), 0.6, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def build_unified_executive_pdf(
    output_path: str,
    report_code: str,
    payload: PillarReportPayload,
    generated_by_name: str,
    generated_by_designation: str = "Dean",
) -> int:
    """
    Renders a multi-page institutional PDF from `PillarReportPayload` into `output_path`
    and returns total rendered page count.
    """
    styles = _build_styles()
    selected = set(payload.selected_components or [])
    show_all = not selected

    doc = SimpleDocTemplate(
        output_path,
        pagesize=PAGE_SIZE,
        leftMargin=MARGIN_H,
        rightMargin=MARGIN_H,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=payload.title,
        author=f"{generated_by_name} (VYASAᴺ)",
    )

    story: List[Any] = []

    # =========================================================================
    # PAGE 1: OFFICIAL VYASAᴺ BRANDED COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 24))
    logo_path = _find_logo_path()
    if logo_path:
        img = Image(logo_path, width=68, height=68)
        img.hAlign = "CENTER"
        story.append(img)
        story.append(Spacer(1, 12))

    story.append(
        Paragraph("CHHATRAPATI SHAHU JI MAHARAJ UNIVERSITY, KANPUR", styles["cover_uni"])
    )
    story.append(
        Paragraph(
            "VYASAᴺ Research &amp; Development Governance Ecosystem • Dean Executive Intelligence",
            styles["cover_sub"],
        )
    )
    story.append(Spacer(1, 18))
    story.append(HRFlowable(width="75%", thickness=1.5, color=COLOR_MAROON, hAlign="CENTER"))
    story.append(Spacer(1, 18))

    scope_badge = (
        "COMPLETE VYASAᴺ ECOSYSTEM DOSSIER"
        if payload.scope_type == "ECOSYSTEM"
        else f"{payload.pillar_name.upper()} — {'SECTION REPORT' if payload.scope_type == 'SECTION' else 'PILLAR REPORT'}"
    )
    story.append(Paragraph(_safe(scope_badge), styles["cover_badge"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(_safe(payload.title), styles["cover_title"]))
    story.append(Spacer(1, 18))

    filter_parts = [f"{k}={v}" for k, v in (payload.applied_filters or {}).items()]
    filters_text = ", ".join(filter_parts) if filter_parts else "None (Default Pillar Scope)"

    meta_rows = [
        ["Document Reference", report_code],
        ["Scope Type", payload.scope_type],
        ["Institutional Pillar", payload.pillar_name],
        ["Selected Section", payload.section_name or "All Eligible Sections / Ecosystem-Wide"],
        ["Reporting Period", payload.period_display],
        ["Applied Filters", filters_text],
        ["Generated By", f"{generated_by_name} ({generated_by_designation})"],
        ["Generated At (IST)", format_ist_dt(payload.as_of_utc)],
        ["Included Modules", ", ".join(payload.selected_components)],
    ]
    meta_table = Table(
        [
            [
                Paragraph(f"<b>{_safe(k)}</b>", styles["td"]),
                Paragraph(_safe(v), styles["td"]),
            ]
            for k, v in meta_rows
        ],
        colWidths=[USABLE_WIDTH * 0.30, USABLE_WIDTH * 0.70],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), COLOR_ALT_ROW),
                ("BACKGROUND", (1, 0), (1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.8, COLOR_NAVY),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 22))
    story.append(
        Paragraph(
            "<i>Confidential Institutional Governance Document. Metrics reflect strictly verified database records with zero fabricated counts or estimated fields.</i>",
            styles["muted"],
        )
    )
    story.append(PageBreak())

    # =========================================================================
    # EXECUTIVE SUMMARY & KPI GRID
    # =========================================================================
    if show_all or "executive_summary" in selected:
        story.append(Paragraph("1. Executive Summary &amp; Key Performance Indicators", styles["h1"]))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER))
        story.append(Spacer(1, 6))
        story.append(Paragraph(_safe(payload.executive_overview), styles["body"]))
        story.append(Spacer(1, 6))
        if payload.kpis:
            story.append(_kpi_grid(payload.kpis, styles))
            story.append(Spacer(1, 10))

    # =========================================================================
    # VECTOR CHARTS (DYNAMIC BY SELECTED PILLAR & COMPONENTS)
    # =========================================================================
    visible_charts = [
        ch for ch in payload.charts if show_all or ch.component_key in selected
    ]
    if visible_charts:
        story.append(Paragraph("2. Visual Analytics &amp; Operational Distributions", styles["h1"]))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER))
        story.append(Spacer(1, 6))
        for ch in visible_charts:
            block = [
                Paragraph(_safe(ch.title), styles["h2"]),
                Paragraph(_safe(ch.subtitle), styles["muted"]),
                render_chart_drawing(ch, width=USABLE_WIDTH),
                Spacer(1, 10),
            ]
            story.append(KeepTogether(block))

    # =========================================================================
    # DETAILED ANALYTICAL TABLES (MULTI-PAGE WITH REPEATING HEADERS)
    # =========================================================================
    visible_tables = [
        tb for tb in payload.tables if show_all or tb.component_key in selected
    ]
    if visible_tables:
        story.append(Paragraph("3. Detailed Analytical Tables", styles["h1"]))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER))
        story.append(Spacer(1, 6))
        for tb in visible_tables:
            story.append(Paragraph(_safe(tb.title), styles["h2"]))
            story.append(Paragraph(_safe(tb.subtitle), styles["muted"]))
            story.append(_render_table_flowable(tb, styles))
            story.append(Spacer(1, 10))

    # =========================================================================
    # FACTUAL ANALYTICAL FINDINGS
    # =========================================================================
    if (show_all or "analytical_findings" in selected) and payload.findings:
        story.append(Paragraph("4. Factual Analytical Findings", styles["h1"]))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER))
        story.append(Spacer(1, 6))
        for idx, f in enumerate(payload.findings, start=1):
            text = f"<b>{idx}. [{_safe(f.category)}]</b> {_safe(f.statement)}"
            if f.evidence:
                text += f" <font color='#64748B'><i>(Basis: {_safe(f.evidence)})</i></font>"
            story.append(Paragraph(text, styles["body"]))
        story.append(Spacer(1, 8))

    # =========================================================================
    # METHODOLOGY, METRIC DEFINITIONS & DATA LIMITATIONS
    # =========================================================================
    if show_all or "methodology" in selected:
        story.append(Paragraph("5. Methodology, Metric Definitions &amp; Data Limitations", styles["h1"]))
        story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_BORDER))
        story.append(Spacer(1, 6))

        if payload.metric_definitions:
            def_table = _render_table_flowable(
                PillarTableSpec(
                    table_id="metric_defs",
                    component_key="methodology",
                    title="Metric Definitions",
                    subtitle="",
                    headers=["Metric / Rule", "Calculation Definition"],
                    rows=[[m.metric, m.definition] for m in payload.metric_definitions],
                    col_width_fractions=[0.30, 0.70],
                ),
                styles,
            )
            story.append(def_table)
            story.append(Spacer(1, 10))

        if payload.data_limitations:
            lim_rows = [
                [
                    Paragraph(
                        f"<b>Verified Schema &amp; Data Limitations ({_safe(payload.pillar_name)})</b>",
                        styles["h2"],
                    )
                ]
            ]
            for lim in payload.data_limitations:
                lim_rows.append([Paragraph(f"• {_safe(lim)}", styles["body"])])
            lim_box = Table(lim_rows, colWidths=[USABLE_WIDTH])
            lim_box.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), COLOR_AMBER_BG),
                        ("BOX", (0, 0), (-1, -1), 0.8, COLOR_AMBER_BORDER),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ]
                )
            )
            story.append(lim_box)

    canvas_pages = {"count": 0}

    def canvas_factory(*args, **kwargs):
        c = CentralExecutiveCanvas(
            *args,
            report_code=report_code,
            pillar_banner=payload.pillar_name,
            scope_label=payload.section_name or payload.scope_type,
            **kwargs,
        )
        canvas_pages["_instance"] = c
        return c

    doc.build(story, canvasmaker=canvas_factory)
    c_inst = canvas_pages.get("_instance")
    if c_inst is not None:
        return len(c_inst._saved_page_states)
    return 1
