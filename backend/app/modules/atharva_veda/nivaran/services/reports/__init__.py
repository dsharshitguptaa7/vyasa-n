"""
Atharva Veda (NIVARAN) Dean Executive Report Generator Subsystem.
"""
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    get_available_report_scopes,
)
from app.modules.atharva_veda.nivaran.services.reports.report_service import (
    ExecutiveReportService,
)

__all__ = [
    "ExecutiveReportService",
    "get_available_report_scopes",
]
