"""
Orchestration, Persistent History Management, Storage Integration, and Secure Download
for VYASAᴺ Dean Executive Reports.
"""
import logging
import tempfile
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.storage import (
    StorageError,
    StorageFileNotFoundError,
    StoragePathTraversalError,
    sanitize_filename,
    storage_service,
)
from app.core.timezone import UTC, end_of_day_ist, start_of_day_ist
from app.models.audit import AuditLog
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    ExecutiveReportSectionType,
    ExecutiveReportStatus,
    ExecutiveReportType,
)
from app.modules.atharva_veda.nivaran.models.executive_report import ExecutiveReport
from app.modules.atharva_veda.nivaran.schemas.executive_report import (
    ExecutiveReportDetailResponse,
    ExecutiveReportHistoryItem,
    ExecutiveReportListResponse,
    GenerateExecutiveReportRequest,
)
from app.modules.atharva_veda.nivaran.services.reports.authority_performance import (
    compute_authority_performance,
)
from app.modules.atharva_veda.nivaran.services.reports.findings_engine import (
    generate_factual_findings,
)
from app.modules.atharva_veda.nivaran.services.reports.pdf_builder import (
    build_executive_report_pdf,
)
from app.modules.atharva_veda.nivaran.services.reports.report_analytics import (
    compute_grievance_analytics,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    format_ist_date,
    format_ist_dt,
    validate_and_resolve_report_config,
)
from app.modules.atharva_veda.nivaran.services.reports.report_data_loader import (
    load_ecosystem_dataset,
)
from app.modules.atharva_veda.nivaran.services.reports.section_aggregator import (
    compute_section_performance,
)

logger = logging.getLogger("vyasa.atharva.nivaran.executive_reports")


def _format_period_display(report: ExecutiveReport) -> str:
    if report.period_start is None:
        ref = report.created_at or datetime.now(UTC)
        return f"All Time (through {format_ist_date(ref)} IST)"
    return f"{format_ist_date(report.period_start)} – {format_ist_date(report.period_end)} (IST)"


def _enum_or_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    return val.value if hasattr(val, "value") else str(val)


def _to_history_item(report: ExecutiveReport) -> ExecutiveReportHistoryItem:
    sec_uuid: Optional[uuid.UUID] = None
    if getattr(report, "section_id", None):
        try:
            sec_uuid = uuid.UUID(str(report.section_id))
        except ValueError:
            sec_uuid = None

    return ExecutiveReportHistoryItem(
        id=report.id,
        report_code=report.report_code,
        title=report.title,
        report_type=_enum_or_str(report.report_type) or "OVERALL",
        section_type=_enum_or_str(report.section_type),
        section_id=sec_uuid,
        section_name=report.section_name_snapshot,
        period_preset=report.period_preset,
        period_start=report.period_start,
        period_end=report.period_end,
        period_display=_format_period_display(report),
        generated_by_name=report.generated_by_name_snapshot,
        status=_enum_or_str(report.status) or "COMPLETED",
        error_details=report.error_details,
        selected_components=list(report.selected_components or []),
        file_name=report.file_name,
        file_size_bytes=report.file_size_bytes,
        page_count=report.page_count,
        content_hash=report.content_hash,
        created_at=report.created_at,
        created_at_display=format_ist_dt(report.created_at),
        completed_at=report.completed_at,
    )


class ExecutiveReportService:
    @staticmethod
    def generate_sequential_report_code(db: Session, year: int) -> str:
        """
        Generates sequential institutional report code:
        Format: NVR/RPT/{YYYY}/{SEQUENCE:06d}
        """
        prefix = f"NVR/RPT/{year}/"
        latest = db.scalar(
            select(ExecutiveReport.report_code)
            .where(ExecutiveReport.report_code.like(f"{prefix}%"))
            .order_by(ExecutiveReport.report_code.desc())
        )
        if latest:
            try:
                next_seq = int(latest.split("/")[-1]) + 1
            except Exception:
                cnt = db.scalar(
                    select(func.count(ExecutiveReport.id)).where(
                        ExecutiveReport.report_code.like(f"{prefix}%")
                    )
                ) or 0
                next_seq = cnt + 1
        else:
            next_seq = 1
        return f"{prefix}{next_seq:06d}"

    @classmethod
    def generate_report(
        cls,
        db: Session,
        payload: GenerateExecutiveReportRequest,
        dean_user: User,
        dean_authority: Optional[NivaranAuthority] = None,
    ) -> ExecutiveReportDetailResponse:
        """
        Validates scope & dates, computes verified metrics, renders institutional PDF,
        persists PDF to secure storage, and stores immutable report metadata history.
        On generation error, records FAILED status with error_details and never leaves
        a misleading COMPLETED record.
        """
        config = validate_and_resolve_report_config(db, payload)
        year = config.as_of_utc.astimezone().year
        report_code = cls.generate_sequential_report_code(db, year)

        dean_name = (
            dean_authority.name_snapshot
            if dean_authority
            else (dean_user.full_name or dean_user.email)
        )
        caller_roles = {r.name.lower() for r in (getattr(dean_user, "roles", None) or [])}
        fallback_designation = "Vice Chancellor" if "vice_chancellor" in caller_roles else "Dean"
        dean_designation = (
            (dean_authority.designation if dean_authority else None) or fallback_designation
        )

        report = ExecutiveReport(
            id=uuid.uuid4(),
            report_code=report_code,
            title=config.title,
            scope_type="SECTION" if config.report_type == ExecutiveReportType.SECTION else "PILLAR",
            pillar_key="atharva_veda_nivaran",
            pillar_name_snapshot="Atharva Veda — NIVARAN",
            report_type=config.report_type.value,
            section_type=config.section_type.value if config.section_type else None,
            section_id=str(config.section_id) if config.section_id else None,
            section_name_snapshot=config.section_name,
            period_preset=config.period_preset,
            period_start=config.period_start_utc,
            period_end=config.period_end_utc,
            filters_snapshot={},
            selected_components=list(config.selected_components),
            generated_by_user_id=dean_user.id,
            generated_by_authority_id=dean_authority.id if dean_authority else None,
            generated_by_name_snapshot=dean_name,
            status=ExecutiveReportStatus.GENERATING,
            created_at=config.as_of_utc,
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        temp_pdf_path: Optional[Path] = None
        try:
            dataset = load_ecosystem_dataset(db, config)
            analytics = compute_grievance_analytics(dataset, config)
            section_perf = compute_section_performance(dataset, config)
            authority_perf = compute_authority_performance(dataset, config)
            findings_data = generate_factual_findings(
                analytics=analytics,
                section_perf=section_perf,
                authority_perf=authority_perf,
                config=config,
            )

            clean_code = report_code.replace("/", "_")
            pdf_filename = sanitize_filename(f"{clean_code}.pdf")
            temp_dir = Path(tempfile.gettempdir()) / "vyasa_exec_reports_tmp"
            temp_dir.mkdir(parents=True, exist_ok=True)
            temp_pdf_path = temp_dir / f"tmp_{uuid.uuid4().hex}_{pdf_filename}"

            page_count = build_executive_report_pdf(
                output_path=str(temp_pdf_path),
                report_code=report_code,
                config=config,
                generated_by_name=dean_name,
                generated_by_designation=dean_designation,
                analytics=analytics,
                section_perf=section_perf,
                authority_perf=authority_perf,
                findings_data=findings_data,
            )

            with open(temp_pdf_path, "rb") as fh:
                pdf_bytes = fh.read()

            storage_res = storage_service.save_file(
                content=pdf_bytes,
                filename=pdf_filename,
                subfolder=f"nivaran/executive-reports/{year}",
                allowed_mime_types=["application/pdf"],
                mime_type="application/pdf",
            )

            snapshot = {
                "report_code": report_code,
                "scope_label": (
                    "Overall Grievance Ecosystem"
                    if config.report_type == ExecutiveReportType.OVERALL
                    else config.section_name
                ),
                "period_display": config.period_display,
                "executive_summary": analytics["executive_summary"],
                "status_distribution": analytics["status_distribution"],
                "priority_distribution": analytics["priority_distribution"],
                "resolution_time_stats": analytics["resolution_time_stats"],
                "period_comparison": analytics["period_comparison"],
                "feedback_summary": analytics["feedback_summary"],
                "pending_ageing_distribution": analytics["pending_analysis"]["ageing_distribution"],
                "long_pending_count": analytics["pending_analysis"]["long_pending_count"],
                "authority_summary": {
                    "total_evaluated": authority_perf["total_authorities_evaluated"],
                    "with_active_workload": authority_perf["authorities_with_active_workload"],
                    "fallback_ownership_active_cases": authority_perf["fallback_ownership_active_cases"],
                    "history_mode_note": authority_perf["history_mode_note"],
                },
                "findings": findings_data["findings"],
                "data_limitations": findings_data["data_limitations"],
            }

            completed_at = datetime.now(UTC)
            report.status = ExecutiveReportStatus.COMPLETED
            report.storage_key = storage_res.storage_key
            report.file_name = pdf_filename
            report.file_size_bytes = storage_res.file_size_bytes
            report.content_hash = storage_res.sha256_checksum
            report.page_count = page_count
            report.summary_metrics_snapshot = snapshot
            report.completed_at = completed_at

            db.add(
                AuditLog(
                    user_id=dean_user.id,
                    module="atharva_veda",
                    action="EXECUTIVE_REPORT_GENERATED",
                    entity_name="ExecutiveReport",
                    entity_id=str(report.id),
                    details={
                        "report_code": report.report_code,
                        "report_type": _enum_or_str(report.report_type),
                        "section_type": _enum_or_str(report.section_type),
                        "section_id": str(report.section_id) if report.section_id else None,
                        "page_count": page_count,
                        "content_hash": storage_res.sha256_checksum,
                    },
                )
            )
            db.commit()
            db.refresh(report)

            base_item = _to_history_item(report)
            return ExecutiveReportDetailResponse(
                **base_item.model_dump(),
                summary_metrics_snapshot=report.summary_metrics_snapshot,
            )

        except Exception as exc:
            logger.exception(f"[ExecutiveReport] Failed generating {report_code}: {exc}")
            db.rollback()
            persisted = db.get(ExecutiveReport, report.id)
            if persisted:
                persisted.status = ExecutiveReportStatus.FAILED
                persisted.error_details = str(exc)[:2000]
                persisted.storage_key = None
                persisted.completed_at = datetime.now(UTC)
                db.add(
                    AuditLog(
                        user_id=dean_user.id,
                        module="atharva_veda",
                        action="EXECUTIVE_REPORT_FAILED",
                        entity_name="ExecutiveReport",
                        entity_id=str(persisted.id),
                        details={
                            "report_code": persisted.report_code,
                            "error": str(exc)[:500],
                        },
                    )
                )
                db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Executive report generation failed: {str(exc)}",
            ) from exc
        finally:
            if temp_pdf_path is not None:
                try:
                    temp_pdf_path.unlink(missing_ok=True)
                except OSError:
                    pass

    @classmethod
    def list_reports(
        cls,
        db: Session,
        page: int = 1,
        page_size: int = 15,
        search: Optional[str] = None,
        report_type: Optional[str] = None,
        section_type: Optional[str] = None,
        section_id: Optional[uuid.UUID] = None,
        report_status: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> ExecutiveReportListResponse:
        stmt = select(ExecutiveReport).where(
            (ExecutiveReport.pillar_key == "atharva_veda_nivaran")
            | (ExecutiveReport.pillar_key.is_(None))
        )

        if report_type and report_type.strip().upper() != "ALL":
            try:
                rt_enum = ExecutiveReportType(report_type.strip().upper())
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid report_type filter: '{report_type}'.",
                ) from exc
            stmt = stmt.where(ExecutiveReport.report_type == rt_enum.value)

        if section_type and section_type.strip().upper() != "ALL":
            try:
                st_enum = ExecutiveReportSectionType(section_type.strip().upper())
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid section_type filter: '{section_type}'.",
                ) from exc
            stmt = stmt.where(ExecutiveReport.section_type == st_enum.value)

        if section_id:
            stmt = stmt.where(ExecutiveReport.section_id == str(section_id))

        if report_status and report_status.strip().upper() != "ALL":
            try:
                status_enum = ExecutiveReportStatus(report_status.strip().upper())
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid status filter: '{report_status}'.",
                ) from exc
            stmt = stmt.where(ExecutiveReport.status == status_enum)

        if start_date:
            stmt = stmt.where(
                ExecutiveReport.created_at >= start_of_day_ist(start_date).astimezone(UTC)
            )
        if end_date:
            stmt = stmt.where(
                ExecutiveReport.created_at <= end_of_day_ist(end_date).astimezone(UTC)
            )

        if search and search.strip():
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    ExecutiveReport.title.ilike(q),
                    ExecutiveReport.report_code.ilike(q),
                    ExecutiveReport.section_name_snapshot.ilike(q),
                    ExecutiveReport.generated_by_name_snapshot.ilike(q),
                )
            )

        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        total_pages = max(1, (total + page_size - 1) // page_size)
        offset = (page - 1) * page_size

        rows = db.scalars(
            stmt.order_by(ExecutiveReport.created_at.desc()).offset(offset).limit(page_size)
        ).all()

        return ExecutiveReportListResponse(
            items=[_to_history_item(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    @classmethod
    def get_report_detail(
        cls,
        db: Session,
        report_id: uuid.UUID,
    ) -> ExecutiveReportDetailResponse:
        report = db.get(ExecutiveReport, report_id)
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Executive report not found.",
            )
        base_item = _to_history_item(report)
        return ExecutiveReportDetailResponse(
            **base_item.model_dump(),
            summary_metrics_snapshot=report.summary_metrics_snapshot,
        )

    @classmethod
    def get_report_pdf_for_download(
        cls,
        db: Session,
        report_id: uuid.UUID,
    ) -> Tuple[Path, str]:
        """
        Resolves the historically persisted PDF file from secure storage.
        Strictly prevents regenerating historical reports from live database state
        and guards against path traversal.
        """
        report = db.get(ExecutiveReport, report_id)
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Executive report not found.",
            )

        if report.status != ExecutiveReportStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Report PDF is unavailable because status is '{report.status.value}'.",
            )

        if not report.storage_key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored report PDF reference is missing.",
            )

        try:
            resolved_path = storage_service.get_file_path(report.storage_key)
        except StoragePathTraversalError as exc:
            logger.error(f"[Security] Path traversal blocked on report {report.id}: {exc}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid report storage key.",
            ) from exc
        except (StorageFileNotFoundError, StorageError) as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored executive report PDF could not be located in storage.",
            ) from exc

        download_filename = sanitize_filename(
            report.file_name or f"{report.report_code.replace('/', '_')}.pdf"
        )
        return resolved_path, download_filename
