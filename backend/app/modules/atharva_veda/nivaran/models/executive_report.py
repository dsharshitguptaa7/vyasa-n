"""
Backwards-compatible re-export of centralized VYASA ExecutiveReport model.
The canonical database table is `vyasa_executive_reports` defined in
`app.models.executive_report`.
"""
from app.models.executive_report import (
    ExecutiveReport,
    ExecutiveReportScopeType,
    ExecutiveReportStatus,
)

__all__ = [
    "ExecutiveReport",
    "ExecutiveReportScopeType",
    "ExecutiveReportStatus",
]
