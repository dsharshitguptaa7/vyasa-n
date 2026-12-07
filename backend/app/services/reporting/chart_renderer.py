"""
Generic Vector Chart Renderer for VYASAᴺ Executive Intelligence Reports.
Converts pillar-agnostic `PillarChartSpec` contracts into crisp, print-friendly
ReportLab vector `Drawing` flowables embedded directly inside generated PDFs.
"""
from typing import List
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors

from app.services.reporting.contracts import PillarChartSpec

SLATE_BG = colors.HexColor("#F8FAFC")
BORDER_COL = colors.HexColor("#CBD5E1")
GRID_COL = colors.HexColor("#E2E8F0")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#64748B")


def _truncate(label: str, max_len: int = 30) -> str:
    s = str(label or "").strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def _nice_max_and_step(max_val: float) -> tuple[float, float]:
    if max_val <= 0:
        return 5.0, 1.0
    raw = max_val * 1.15
    if raw <= 5:
        return 5.0, 1.0
    if raw <= 10:
        return 10.0, 2.0
    magnitude = 10 ** (len(str(int(raw))) - 1)
    nice_max = ((int(raw / magnitude) + 1)) * magnitude
    step = nice_max / 5.0
    return float(nice_max), float(step)


def _render_empty_chart(message: str, width: float = 500, height: float = 110) -> Drawing:
    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, fillColor=SLATE_BG, strokeColor=BORDER_COL, strokeWidth=0.7, rx=4, ry=4))
    d.add(
        String(
            width / 2.0,
            height / 2.0 - 4,
            message[:90],
            fontName="Helvetica-Oblique",
            fontSize=9,
            fillColor=TEXT_MUTED,
            textAnchor="middle",
        )
    )
    return d


def render_chart_drawing(spec: PillarChartSpec, width: float = 500) -> Drawing:
    if not spec.categories or not spec.series:
        return _render_empty_chart(spec.empty_message, width=width)

    all_vals: List[float] = [v for s in spec.series for v in s.values]
    if not all_vals or max(all_vals) <= 0:
        return _render_empty_chart(spec.empty_message, width=width)

    max_v, step_v = _nice_max_and_step(max(all_vals))
    data = [list(s.values) for s in spec.series]
    cats = [_truncate(c, 32 if spec.chart_type == "horizontal_bar" else 16) for c in spec.categories]
    multi_series = len(spec.series) > 1

    if spec.chart_type == "horizontal_bar":
        row_h = 22 if multi_series else 18
        chart_h = max(125, min(320, len(cats) * row_h + 26))
        legend_h = 22 if multi_series else 8
        total_h = chart_h + legend_h + 18

        d = Drawing(width, total_h)
        d.add(Rect(0, 0, width, total_h, fillColor=SLATE_BG, strokeColor=BORDER_COL, strokeWidth=0.6, rx=4, ry=4))

        bc = HorizontalBarChart()
        bc.x = 148
        bc.y = 26
        bc.width = width - 172
        bc.height = chart_h - 14
        bc.data = data
        bc.valueAxis.valueMin = 0
        bc.valueAxis.valueMax = max_v
        bc.valueAxis.valueStep = step_v
        bc.valueAxis.labels.fontName = "Helvetica"
        bc.valueAxis.labels.fontSize = 7.5
        bc.valueAxis.labels.fillColor = TEXT_MUTED
        bc.valueAxis.visibleGrid = True
        bc.valueAxis.gridStrokeColor = GRID_COL
        bc.valueAxis.gridStrokeWidth = 0.5
        bc.categoryAxis.categoryNames = cats
        bc.categoryAxis.labels.fontName = "Helvetica"
        bc.categoryAxis.labels.fontSize = 7.5
        bc.categoryAxis.labels.fillColor = TEXT_DARK
        bc.categoryAxis.labels.dx = -4
        bc.barSpacing = 1.5
        bc.groupSpacing = 6

        for idx, s in enumerate(spec.series):
            bc.bars[idx].fillColor = colors.HexColor(s.color_hex)
            bc.bars[idx].strokeColor = None

        d.add(bc)
        if multi_series:
            leg = Legend()
            leg.x = 148
            leg.y = total_h - 12
            leg.fontName = "Helvetica"
            leg.fontSize = 7.5
            leg.dx = 8
            leg.dy = 8
            leg.columnMaximum = 1
            leg.deltax = 95
            leg.colorNamePairs = [
                (colors.HexColor(s.color_hex), _truncate(s.name, 26)) for s in spec.series
            ]
            d.add(leg)
        return d

    # Vertical / Grouped Bar chart
    chart_h = 185
    legend_h = 24 if multi_series else 10
    total_h = chart_h + legend_h + 36
    d = Drawing(width, total_h)
    d.add(Rect(0, 0, width, total_h, fillColor=SLATE_BG, strokeColor=BORDER_COL, strokeWidth=0.6, rx=4, ry=4))

    bc = VerticalBarChart()
    bc.x = 46
    bc.y = 38
    bc.width = width - 68
    bc.height = chart_h - 10
    bc.data = data
    bc.valueAxis.valueMin = 0
    bc.valueAxis.valueMax = max_v
    bc.valueAxis.valueStep = step_v
    bc.valueAxis.labels.fontName = "Helvetica"
    bc.valueAxis.labels.fontSize = 7.5
    bc.valueAxis.labels.fillColor = TEXT_MUTED
    bc.valueAxis.visibleGrid = True
    bc.valueAxis.gridStrokeColor = GRID_COL
    bc.valueAxis.gridStrokeWidth = 0.5
    bc.categoryAxis.categoryNames = cats
    bc.categoryAxis.labels.fontName = "Helvetica"
    bc.categoryAxis.labels.fontSize = 7.2
    bc.categoryAxis.labels.fillColor = TEXT_DARK
    if len(cats) > 6:
        bc.categoryAxis.labels.angle = 25
        bc.categoryAxis.labels.boxAnchor = "ne"
        bc.categoryAxis.labels.dy = -3
    bc.barSpacing = 1.5
    bc.groupSpacing = 8

    for idx, s in enumerate(spec.series):
        bc.bars[idx].fillColor = colors.HexColor(s.color_hex)
        bc.bars[idx].strokeColor = None

    d.add(bc)
    if multi_series:
        leg = Legend()
        leg.x = 48
        leg.y = total_h - 12
        leg.fontName = "Helvetica"
        leg.fontSize = 7.5
        leg.dx = 8
        leg.dy = 8
        leg.columnMaximum = 1
        leg.deltax = 105
        leg.colorNamePairs = [
            (colors.HexColor(s.color_hex), _truncate(s.name, 26)) for s in spec.series
        ]
        d.add(leg)
    return d
