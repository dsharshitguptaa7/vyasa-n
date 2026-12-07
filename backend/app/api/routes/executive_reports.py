"""
Centralized VYASAᴺ Multi-Pillar Executive Intelligence & Reporting API Routes.
Mounted at `/api/dean/reports` via `app.api.router`.
"""
from datetime import date
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_executive_dean
from app.models.user import User
from app.schemas.executive_report import CentralGenerateReportRequest
from app.schemas.response import ApiResponse
from app.services.reporting.central_report_service import CentralExecutiveReportService

router = APIRouter(prefix="/dean/reports", tags=["Dean Executive Intelligence"])


@router.get("/pillars", response_model=ApiResponse)
def get_central_report_pillars(
    user: User = Depends(require_executive_dean),
    db: Session = Depends(get_db),
):
    """
    Dynamically discovers all registered active VYASAᴺ pillar reporting providers,
    their report types, supported sections, pillar-specific filters, components,
    limitations, and planned module notices.
    """
    discovery = CentralExecutiveReportService.get_discovery(db)
    return ApiResponse(
        success=True,
        message="VYASAᴺ executive reporting pillars discovered successfully.",
        data=discovery.model_dump(),
    )


@router.post("/generate", response_model=ApiResponse, status_code=status.HTTP_201_CREATED)
def generate_central_executive_report(
    payload: CentralGenerateReportRequest,
    user: User = Depends(require_executive_dean),
    db: Session = Depends(get_db),
):
    """
    Generates an institutional PDF executive report for the Complete VYASAᴺ Ecosystem,
    an individual Pillar, or an individual Pillar Section, persists it via `storage_service`,
    and records immutable metadata + snapshot in centralized `vyasa_executive_reports`.
    """
    authority = getattr(user, "active_authority", None)
    detail = CentralExecutiveReportService.generate_report(
        db=db,
        payload=payload,
        dean_user=user,
        dean_authority=authority,
    )
    return ApiResponse(
        success=True,
        message="Executive report generated and archived successfully.",
        data=detail.model_dump(),
    )


@router.get("", response_model=ApiResponse)
def list_central_executive_reports(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(15, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search by report code, title, pillar, section, or generator"),
    scope_type: Optional[str] = Query(None, description="Filter by ECOSYSTEM, PILLAR, or SECTION"),
    pillar_key: Optional[str] = Query(None, description="Filter by pillar key or 'ecosystem'"),
    report_type: Optional[str] = Query(None, description="Filter by report_type"),
    section_type: Optional[str] = Query(None, description="Filter by section_type"),
    section_id: Optional[str] = Query(None, description="Filter by section_id"),
    report_status: Optional[str] = Query(None, alias="status", description="Filter by COMPLETED, FAILED, GENERATING"),
    start_date: Optional[date] = Query(None, description="Generated on/after IST date"),
    end_date: Optional[date] = Query(None, description="Generated on/before IST date"),
    user: User = Depends(require_executive_dean),
    db: Session = Depends(get_db),
):
    """
    Lists centralized historical VYASAᴺ Executive Reports across all pillars with
    pagination and multi-dimensional filtering.
    """
    result = CentralExecutiveReportService.list_reports(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        scope_type=scope_type,
        pillar_key=pillar_key,
        report_type=report_type,
        section_type=section_type,
        section_id=section_id,
        report_status=report_status,
        start_date=start_date,
        end_date=end_date,
    )
    return ApiResponse(
        success=True,
        message="Central executive report history retrieved successfully.",
        data=result.model_dump(),
    )


@router.get("/{report_id}", response_model=ApiResponse)
def get_central_executive_report_detail(
    report_id: uuid.UUID,
    user: User = Depends(require_executive_dean),
    db: Session = Depends(get_db),
):
    """
    Retrieves historical executive report metadata, filters, and frozen metrics snapshot
    without recomputing from live database tables.
    """
    detail = CentralExecutiveReportService.get_report_detail(db=db, report_id=report_id)
    return ApiResponse(
        success=True,
        message="Executive report details retrieved successfully.",
        data=detail.model_dump(),
    )


@router.get("/{report_id}/download")
def download_central_executive_report_pdf(
    report_id: uuid.UUID,
    inline: bool = Query(False, description="Set true for inline PDF preview"),
    user: User = Depends(require_executive_dean),
    db: Session = Depends(get_db),
):
    """
    Downloads or streams the stored historical PDF without regenerating from live data.
    """
    pdf_path, filename = CentralExecutiveReportService.get_report_pdf_for_download(
        db=db,
        report_id=report_id,
    )
    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=filename,
        headers={
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
