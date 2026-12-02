"""
Vector Chart Rendering Engine for Dean Executive PDF Reports.
Renders crisp, print-ready ReportLab Drawing charts directly into PDF flowables
without external image links, headless browsers, or temporary screenshots.
"""
from typing import Any, Dict, List, Optional
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors

NAVY = colors.HexColor("#0F2B48")
MAROON = colors.HexColor("#5B1021")
TEAL = colors.HexColor("#0F766E")
BLUE = colors.HexColor("#2563EB")
EMERALD = colors.HexColor("#059669")
AMBER = colors.HexColor("#D97706")
ROSE = colors.HexColor("#E11D48")
SLATE = colors.HexColor("#475569")
MUTED = colors.HexColor("#64748B")
GRID_COLOR = colors.HexColor("#E2E8F0")
BG_LIGHT = colors.HexColor("#F8FAFC")


def _truncate_label(text: str, max_len: int = 16) -> str:
    clean = (text or "").replace("_", " ").strip()
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"


def _nice_step(max_val: int) -> int:
    if max_val <= 5:
        return 1
    if max_val <= 20:
        return 5
    if max_val <= 50:
        return 10
    if max_val <= 100:
        return 20
    if max_val <= 250:
        return 50
    if max_val <= 500:
        return 100
    return max(100, (max_val // 5 // 50 + 1) * 50)


def _empty_chart_drawing(title: str, message: str, width: float = 500, height: float = 130) -> Drawing:
    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=BG_LIGHT, strokeColor=GRID_COLOR, strokeWidth=0.8, rx=4, ry=4))
    d.add(String(14, height - 22, title, fontName="Helvetica-Bold", fontSize=10, fillColor=NAVY))
    d.add(
        String(
            width / 2.0,
            height / 2.0 - 6,
            message,
            fontName="Helvetica-Oblique",
            fontSize=9,
            fillColor=MUTED,
            textAnchor="middle",
        )
    )
    return d


def build_status_distribution_chart(
    status_counts: Dict[str, int],
    title: str = "Grievance Status Distribution (All 10 Lifecycle States)",
    width: float = 500,
    height: float = 210,
) -> Drawing:
    entries = [(k, int(v)) for k, v in status_counts.items()]
    total = sum(v for _, v in entries)
    if total == 0:
        return _empty_chart_drawing(title, "No grievances recorded for the selected scope/period.", width, 120)

    # Order from top to bottom cleanly (HorizontalBarChart plots index 0 at bottom)
    display_entries = list(reversed(entries))
    labels = [_truncate_label(k.replace("_", " ").title(), 22) for k, _ in display_entries]
    values = [v for _, v in display_entries]
    max_v = max(values) if values else 1

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=GRID_COLOR, strokeWidth=0.7, rx=4, ry=4))
    d.add(String(12, height - 18, title, fontName="Helvetica-Bold", fontSize=9.5, fillColor=NAVY))

    chart = HorizontalBarChart()
    chart.x = 132
    chart.y = 24
    chart.width = width - 165
    chart.height = height - 50
    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7.5
    chart.categoryAxis.labels.fillColor = SLATE
    chart.categoryAxis.strokeColor = GRID_COLOR

    step = _nice_step(max_v)
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(step, ((max_v + step - 1) // step) * step)
    chart.valueAxis.valueStep = step
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.visibleGrid = True
    chart.valueAxis.gridStrokeColor = GRID_COLOR
    chart.valueAxis.gridStrokeWidth = 0.4

    chart.bars[0].fillColor = BLUE
    chart.bars[0].strokeColor = None
    chart.barLabelFormat = "%d"
    chart.barLabels.nudge = 6
    chart.barLabels.fontName = "Helvetica-Bold"
    chart.barLabels.fontSize = 7.5
    chart.barLabels.fillColor = NAVY

    d.add(chart)
    return d


def build_monthly_trend_chart(
    monthly_trends: List[Dict[str, Any]],
    title: str = "Monthly Grievance Intake vs. Resolutions (IST)",
    width: float = 500,
    height: float = 205,
) -> Drawing:
    if not monthly_trends or all(
        m.get("received_count", 0) == 0 and m.get("resolved_count", 0) == 0 for m in monthly_trends
    ):
        return _empty_chart_drawing(title, "No intake or resolution activity recorded across monthly buckets.", width, 120)

    pts = monthly_trends[-12:]
    labels = [_truncate_label(m.get("month_label", m.get("month_key", "")), 10) for m in pts]
    received = [int(m.get("received_count", 0)) for m in pts]
    resolved = [int(m.get("resolved_count", 0)) for m in pts]
    max_v = max(max(received, default=0), max(resolved, default=0), 1)

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=GRID_COLOR, strokeWidth=0.7, rx=4, ry=4))
    d.add(String(12, height - 18, title, fontName="Helvetica-Bold", fontSize=9.5, fillColor=NAVY))

    chart = VerticalBarChart()
    chart.x = 42
    chart.y = 40
    chart.width = width - 60
    chart.height = height - 76
    chart.data = [received, resolved]
    chart.groupSpacing = 8
    chart.barSpacing = 1.5
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7.5
    chart.categoryAxis.labels.fillColor = SLATE
    if len(labels) > 6:
        chart.categoryAxis.labels.angle = 30
        chart.categoryAxis.labels.boxAnchor = "ne"
        chart.categoryAxis.labels.dy = -2

    step = _nice_step(max_v)
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(step, ((max_v + step - 1) // step) * step)
    chart.valueAxis.valueStep = step
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.visibleGrid = True
    chart.valueAxis.gridStrokeColor = GRID_COLOR
    chart.valueAxis.gridStrokeWidth = 0.4

    chart.bars[0].fillColor = BLUE
    chart.bars[0].strokeColor = None
    chart.bars[1].fillColor = EMERALD
    chart.bars[1].strokeColor = None

    legend = Legend()
    legend.x = width - 165
    legend.y = height - 14
    legend.fontName = "Helvetica"
    legend.fontSize = 8
    legend.alignment = "right"
    legend.columnMaximum = 1
    legend.dx = 8
    legend.dy = 8
    legend.deltax = 65
    legend.colorNamePairs = [(BLUE, "Received"), (EMERALD, "Resolved")]

    d.add(chart)
    d.add(legend)
    return d


def build_section_comparison_chart(
    section_rows: List[Dict[str, Any]],
    title: str = "Section-wise Caseload Comparison (Received, Resolved & Active)",
    width: float = 500,
    height: float = 215,
) -> Drawing:
    non_empty = [
        r for r in section_rows
        if r.get("received_in_period", 0) > 0 or r.get("resolved_in_period", 0) > 0 or r.get("current_active", 0) > 0
    ]
    rows = non_empty[:10] if non_empty else section_rows[:10]
    if not rows or all(
        r.get("received_in_period", 0) == 0 and r.get("current_active", 0) == 0 and r.get("resolved_in_period", 0) == 0
        for r in rows
    ):
        return _empty_chart_drawing(title, "No section caseload metrics available for comparison.", width, 120)

    labels = [_truncate_label(r.get("code_or_number") or r.get("name", ""), 14) for r in rows]
    received = [int(r.get("received_in_period", 0)) for r in rows]
    resolved = [int(r.get("resolved_in_period", 0)) for r in rows]
    active = [int(r.get("current_active", 0)) for r in rows]
    max_v = max(max(received, default=0), max(resolved, default=0), max(active, default=0), 1)

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=GRID_COLOR, strokeWidth=0.7, rx=4, ry=4))
    d.add(String(12, height - 18, title, fontName="Helvetica-Bold", fontSize=9.5, fillColor=NAVY))

    chart = VerticalBarChart()
    chart.x = 42
    chart.y = 42
    chart.width = width - 60
    chart.height = height - 80
    chart.data = [received, resolved, active]
    chart.groupSpacing = 8
    chart.barSpacing = 1
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7.5
    chart.categoryAxis.labels.fillColor = SLATE
    if len(labels) > 5:
        chart.categoryAxis.labels.angle = 25
        chart.categoryAxis.labels.boxAnchor = "ne"

    step = _nice_step(max_v)
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(step, ((max_v + step - 1) // step) * step)
    chart.valueAxis.valueStep = step
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.visibleGrid = True
    chart.valueAxis.gridStrokeColor = GRID_COLOR
    chart.valueAxis.gridStrokeWidth = 0.4

    chart.bars[0].fillColor = BLUE
    chart.bars[1].fillColor = EMERALD
    chart.bars[2].fillColor = AMBER
    for idx in range(3):
        chart.bars[idx].strokeColor = None

    legend = Legend()
    legend.x = width - 230
    legend.y = height - 14
    legend.fontName = "Helvetica"
    legend.fontSize = 7.5
    legend.columnMaximum = 1
    legend.dx = 8
    legend.dy = 8
    legend.deltax = 65
    legend.colorNamePairs = [(BLUE, "Received"), (EMERALD, "Resolved"), (AMBER, "Active Backlog")]

    d.add(chart)
    d.add(legend)
    return d


def build_authority_workload_chart(
    authority_rows: List[Dict[str, Any]],
    title: str = "Authority Workload & Resolution Volume (Top Active Authorities)",
    width: float = 500,
    height: float = 215,
) -> Drawing:
    engaged = [
        a for a in authority_rows
        if a.get("current_active_workload", 0) > 0
        or a.get("period_resolved_unique", 0) > 0
        or a.get("period_assigned_unique", 0) > 0
    ]
    if not engaged:
        return _empty_chart_drawing(title, "No authority case assignments or resolutions recorded in scope.", width, 120)

    top = engaged[:10]
    labels = [_truncate_label(a.get("name", ""), 16) for a in top]
    active_wl = [int(a.get("current_active_workload", 0)) for a in top]
    period_res = [int(a.get("period_resolved_unique", 0)) for a in top]
    max_v = max(max(active_wl, default=0), max(period_res, default=0), 1)

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=GRID_COLOR, strokeWidth=0.7, rx=4, ry=4))
    d.add(String(12, height - 18, title, fontName="Helvetica-Bold", fontSize=9.5, fillColor=NAVY))

    chart = VerticalBarChart()
    chart.x = 42
    chart.y = 46
    chart.width = width - 60
    chart.height = height - 84
    chart.data = [active_wl, period_res]
    chart.groupSpacing = 8
    chart.barSpacing = 1.5
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 7.2
    chart.categoryAxis.labels.fillColor = SLATE
    chart.categoryAxis.labels.angle = 25
    chart.categoryAxis.labels.boxAnchor = "ne"

    step = _nice_step(max_v)
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(step, ((max_v + step - 1) // step) * step)
    chart.valueAxis.valueStep = step
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.visibleGrid = True
    chart.valueAxis.gridStrokeColor = GRID_COLOR
    chart.valueAxis.gridStrokeWidth = 0.4

    chart.bars[0].fillColor = AMBER
    chart.bars[0].strokeColor = None
    chart.bars[1].fillColor = TEAL
    chart.bars[1].strokeColor = None

    legend = Legend()
    legend.x = width - 220
    legend.y = height - 14
    legend.fontName = "Helvetica"
    legend.fontSize = 7.5
    legend.columnMaximum = 1
    legend.dx = 8
    legend.dy = 8
    legend.deltax = 85
    legend.colorNamePairs = [(AMBER, "Current Active"), (TEAL, "Resolved (Period)")]

    d.add(chart)
    d.add(legend)
    return d


def build_ageing_distribution_chart(
    ageing_distribution: List[Dict[str, Any]],
    title: str = "Current Pending Case Ageing Distribution",
    width: float = 500,
    height: float = 190,
) -> Drawing:
    if not ageing_distribution or all(int(b.get("count", 0)) == 0 for b in ageing_distribution):
        return _empty_chart_drawing(title, "No active pending cases currently outstanding in scope.", width, 115)

    labels = [b.get("label", b.get("bucket_key", "")) for b in ageing_distribution]
    counts = [int(b.get("count", 0)) for b in ageing_distribution]
    max_v = max(counts, default=1)

    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=colors.white, strokeColor=GRID_COLOR, strokeWidth=0.7, rx=4, ry=4))
    d.add(String(12, height - 18, title, fontName="Helvetica-Bold", fontSize=9.5, fillColor=NAVY))

    chart = VerticalBarChart()
    chart.x = 46
    chart.y = 32
    chart.width = width - 70
    chart.height = height - 66
    chart.data = [counts]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontName = "Helvetica-Bold"
    chart.categoryAxis.labels.fontSize = 8
    chart.categoryAxis.labels.fillColor = SLATE

    step = _nice_step(max_v)
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(step, ((max_v + step - 1) // step) * step)
    chart.valueAxis.valueStep = step
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 7.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.visibleGrid = True
    chart.valueAxis.gridStrokeColor = GRID_COLOR
    chart.valueAxis.gridStrokeWidth = 0.4

    bar_palette = [EMERALD, BLUE, AMBER, colors.HexColor("#EA580C"), ROSE]
    for i, col in enumerate(bar_palette[: len(counts)]):
        chart.bars[(0, i)].fillColor = col
        chart.bars[(0, i)].strokeColor = None

    chart.barLabelFormat = "%d"
    chart.barLabels.nudge = 6
    chart.barLabels.fontName = "Helvetica-Bold"
    chart.barLabels.fontSize = 8
    chart.barLabels.fillColor = NAVY

    d.add(chart)
    return d
