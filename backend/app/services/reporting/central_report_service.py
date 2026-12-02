"""
Centralized VYASAⁿ Executive Intelligence & Reporting Orchestration Service.
Manages:
- Dynamic multi-pillar discovery (from registered operational providers)
- Unified scope, section, filter, and IST period validation
- Report generation lifecycle (`GENERATING` -> `COMPLETED` / `FAILED`)
- Secure temporary PDF synthesis + centralized `storage_service` persistence
- Multi-pillar persistent report history queries & immutable PDF streaming
"""
import hashlib
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.logging import logger
from app.core.storage import StoragePathTraversalError, storage_service
from app.core.timezone import UTC, end_of_day_ist, now_ist, start_of_day_ist
from app.models.executive_report import (
    ExecutiveReport,
    ExecutiveReportScopeType,
    ExecutiveReportStatus,
)
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.schemas.executive_report import (
    CentralExecutiveReportDetailResponse,
    CentralExecutiveReportHistoryItem,
    CentralExecutiveReportListResponse,
    CentralGenerateReportRequest,
    PillarDescriptorSchema,
    ReportPlatformDiscoveryResponse,
)
from app.services.reporting.contracts import (
    PillarReportPayload,
    ResolvedGenerationContext,
)
from app.services.reporting.ecosystem_aggregator import (
    ECOSYSTEM_COMPONENTS,
    ECOSYSTEM_REPORT_TYPES,
    build_ecosystem_report_payload,
)
from app.services.reporting.pdf_builder import build_unified_executive_pdf
from app.services.reporting.registry import register_default_providers
from app.services.reporting.time_utils import (
    PERIOD_PRESET_DEFINITIONS,
    format_ist_date,
    format_ist_dt,
    resolve_reporting_period,
)

ALLOWED_REPORT_STORAGE_PREFIXES = (
    "executive-reports/",
    "nivaran/executive-reports/",
)


def _format_period_display(report: ExecutiveReport) -> str:
    if report.period_preset == "ALL_TIME":
        return "All Time"
    if report.period_start and report.period_end:
        return f"{format_ist_date(report.period_start)} – {format_ist_date(report.period_end)} (IST)"
    return report.period_preset or "Custom / All Time"


def _to_history_item(report: ExecutiveReport) -> CentralExecutiveReportHistoryItem:
    return CentralExecutiveReportHistoryItem(
        id=report.id,
        report_code=report.report_code,
        title=report.title,
        scope_type=report.scope_type,
        pillar_key=report.pillar_key,
        pillar_name=report.pillar_name_snapshot,
        report_type=report.report_type,
        section_type=report.section_type,
        section_id=report.section_id,
        section_name=report.section_name_snapshot,
        period_preset=report.period_preset,
        period_start=report.period_start,
        period_end=report.period_end,
        period_display=_format_period_display(report),
        filters_snapshot=dict(report.filters_snapshot or {}),
        selected_components=list(report.selected_components or []),
        generated_by_name=report.generated_by_name_snapshot,
        status=report.status.value if hasattr(report.status, "value") else str(report.status),
        error_details=report.error_details,
        file_name=report.file_name,
        file_size_bytes=report.file_size_bytes,
        page_count=report.page_count,
        content_hash=report.content_hash,
        created_at=report.created_at,
        created_at_display=format_ist_dt(report.created_at),
        completed_at=report.completed_at,
    )


def _to_detail_response(report: ExecutiveReport) -> CentralExecutiveReportDetailResponse:
    base = _to_history_item(report)
    return CentralExecutiveReportDetailResponse(
        **base.model_dump(),
        summary_metrics_snapshot=report.summary_metrics_snapshot,
    )


class CentralExecutiveReportService:
    @staticmethod
    def get_discovery(db: Session) -> ReportPlatformDiscoveryResponse:
        registry = register_default_providers()
        pillars: List[PillarDescriptorSchema] = [
            provider.describe(db) for provider in registry.list_providers()
        ]
        return ReportPlatformDiscoveryResponse(
            ecosystem_report_types=ECOSYSTEM_REPORT_TYPES,
            ecosystem_components=ECOSYSTEM_COMPONENTS,
            pillars=pillars,
            planned_pillars=registry.get_planned_pillar_notices(),
            period_presets=PERIOD_PRESET_DEFINITIONS,
            timezone="Asia/Kolkata",
        )

    @staticmethod
    def generate_sequential_report_code(db: Session, year: int, prefix_code: str = "VYASA") -> str:
        prefix = f"{prefix_code}/RPT/{year}/"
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

    @staticmethod
    def resolve_generation_context(
        db: Session,
        payload: CentralGenerateReportRequest,
    ) -> ResolvedGenerationContext:
        registry = register_default_providers()
        as_of_utc = now_ist().astimezone(UTC)
        period_start_utc, period_end_utc, period_display = resolve_reporting_period(
            period_preset=payload.period_preset,
            start_date=payload.start_date,
            end_date=payload.end_date,
            as_of_utc=as_of_utc,
        )

        scope_type = payload.scope_type
        custom_title = (payload.title or "").strip()

        if scope_type == "ECOSYSTEM":
            if payload.section_type or payload.section_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="section_type and section_id must not be specified for an ECOSYSTEM report.",
                )
            allowed_comp_keys = [c.key for c in ECOSYSTEM_COMPONENTS]
            selected_components = _validate_component_selection(
                payload.selected_components, allowed_comp_keys, default_all=True
            )
            report_type = (payload.report_type or "ECOSYSTEM_CONSOLIDATED").strip().upper()
            if report_type not in [rt.key for rt in ECOSYSTEM_REPORT_TYPES]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported ecosystem report_type: '{report_type}'.",
                )
            title = (
                custom_title[:255]
                if custom_title
                else f"VYASAⁿ Complete Multi-Pillar Executive Dossier ({period_display})"[:255]
            )
            return ResolvedGenerationContext(
                scope_type="ECOSYSTEM",
                pillar_key=None,
                pillar_name="Complete VYASAⁿ Ecosystem",
                report_type=report_type,
                section_type=None,
                section_id=None,
                section_name=None,
                period_preset=payload.period_preset,
                period_start_utc=period_start_utc,
                period_end_utc=period_end_utc,
                period_display=period_display,
                applied_filters={},
                selected_components=selected_components,
                title=title,
                as_of_utc=as_of_utc,
            )

        # PILLAR or SECTION scope requires a registered active provider
        if not payload.pillar_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="pillar_key is required when scope_type is 'PILLAR' or 'SECTION'.",
            )
        provider = registry.get(payload.pillar_key)
        valid_report_types = provider.get_report_types()
        valid_rt_keys = [rt.key for rt in valid_report_types]

        if scope_type == "SECTION":
            if payload.report_type and payload.report_type.strip().upper() not in valid_rt_keys:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported report_type '{payload.report_type}' for pillar '{provider.pillar_key}'.",
                )
            report_type = "SECTION"
            sec_type, sec_id, sec_name = provider.resolve_and_validate_section(
                db, payload.section_type, payload.section_id
            )
        else:
            if payload.section_type or payload.section_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="section_type and section_id must not be set when scope_type is 'PILLAR'.",
                )
            non_section_rts = [rt.key for rt in valid_report_types if not rt.requires_section]
            default_rt = non_section_rts[0] if non_section_rts else valid_rt_keys[0]
            report_type = (payload.report_type or default_rt).strip().upper()
            if report_type not in non_section_rts:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"report_type '{report_type}' is not valid for pillar-wide '{provider.pillar_key}' report.",
                )
            sec_type, sec_id, sec_name = None, None, None

        clean_filters = provider.validate_filters(db, payload.filters or {})
        allowed_comp_keys = [c.key for c in provider.get_components()]
        selected_components = _validate_component_selection(
            payload.selected_components, allowed_comp_keys, default_all=True
        )

        if custom_title:
            title = custom_title[:255]
        elif scope_type == "SECTION":
            title = f"{provider.pillar_name} — {sec_name} ({period_display})"[:255]
        else:
            title = f"{provider.pillar_name} Executive Report ({period_display})"[:255]

        return ResolvedGenerationContext(
            scope_type=scope_type,
            pillar_key=provider.pillar_key,
            pillar_name=provider.pillar_name,
            report_type=report_type,
            section_type=sec_type,
            section_id=sec_id,
            section_name=sec_name,
            period_preset=payload.period_preset,
            period_start_utc=period_start_utc,
            period_end_utc=period_end_utc,
            period_display=period_display,
            applied_filters=clean_filters,
            selected_components=selected_components,
            title=title,
            as_of_utc=as_of_utc,
        )

    @classmethod
    def generate_report(
        cls,
        db: Session,
        payload: CentralGenerateReportRequest,
        dean_user: User,
        dean_authority: Optional[NivaranAuthority] = None,
    ) -> CentralExecutiveReportDetailResponse:
        registry = register_default_providers()
        context = cls.resolve_generation_context(db, payload)
        year = now_ist().year

        prefix_code = "VYASA"
        if context.pillar_key:
            prefix_code = registry.get(context.pillar_key).short_code
        report_code = cls.generate_sequential_report_code(db, year, prefix_code=prefix_code)

        generated_by_name = (
            dean_authority.name_snapshot
            if dean_authority and dean_authority.name_snapshot
            else (getattr(dean_user, "full_name", None) or dean_user.email)
        )
        generated_by_designation = (
            dean_authority.designation
            if dean_authority and dean_authority.designation
            else "Dean"
        )

        report = ExecutiveReport(
            id=uuid.uuid4(),
            report_code=report_code,
            title=context.title,
            scope_type=context.scope_type,
            pillar_key=context.pillar_key,
            pillar_name_snapshot=context.pillar_name,
            report_type=context.report_type,
            section_type=context.section_type,
            section_id=context.section_id,
            section_name_snapshot=context.section_name,
            period_preset=context.period_preset,
            period_start=context.period_start_utc,
            period_end=context.period_end_utc,
            filters_snapshot=context.applied_filters,
            selected_components=context.selected_components,
            generated_by_user_id=dean_user.id,
            generated_by_authority_id=dean_authority.id if dean_authority else None,
            generated_by_name_snapshot=generated_by_name,
            status=ExecutiveReportStatus.GENERATING,
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        try:
            if context.scope_type == "ECOSYSTEM":
                report_payload: PillarReportPayload = build_ecosystem_report_payload(
                    db=db,
                    registry=registry,
                    context=context,
                )
            else:
                provider = registry.get(context.pillar_key or "")
                report_payload = provider.build_report_payload(db=db, context=context)

            safe_code = report_code.replace("/", "-")
            filename = f"VYASA_Executive_Report_{safe_code}.pdf"

            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp_pdf_path = str(Path(tmp_dir) / filename)
                page_count = build_unified_executive_pdf(
                    output_path=tmp_pdf_path,
                    report_code=report_code,
                    payload=report_payload,
                    generated_by_name=generated_by_name,
                    generated_by_designation=generated_by_designation,
                )
                pdf_bytes = Path(tmp_pdf_path).read_bytes()

            checksum = hashlib.sha256(pdf_bytes).hexdigest()
            storage_res = storage_service.save_file(
                content=pdf_bytes,
                filename=filename,
                subfolder=f"executive-reports/{year}",
                content_type="application/pdf",
            )

            report.status = ExecutiveReportStatus.COMPLETED
            report.storage_key = storage_res.storage_key
            report.file_name = filename
            report.file_size_bytes = len(pdf_bytes)
            report.content_hash = checksum
            report.page_count = page_count
            report.summary_metrics_snapshot = report_payload.snapshot_metrics
            report.completed_at = now_ist().astimezone(UTC)
            db.commit()
            db.refresh(report)
            return _to_detail_response(report)

        except Exception as exc:
            logger.error(
                "Central executive report generation failed for %s (%s): %s",
                report_code,
                context.pillar_key or "ECOSYSTEM",
                str(exc),
                exc_info=True,
            )
            report.status = ExecutiveReportStatus.FAILED
            report.error_details = str(exc)[:2000]
            report.completed_at = now_ist().astimezone(UTC)
            db.commit()
            db.refresh(report)
            if isinstance(exc, HTTPException):
                raise exc
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Executive report PDF generation failed and was logged cleanly in report history.",
            )

    @classmethod
    def list_reports(
        cls,
        db: Session,
        page: int = 1,
        page_size: int = 15,
        search: Optional[str] = None,
        scope_type: Optional[str] = None,
        pillar_key: Optional[str] = None,
        report_type: Optional[str] = None,
        section_type: Optional[str] = None,
        section_id: Optional[str] = None,
        report_status: Optional[str] = None,
        start_date=None,
        end_date=None,
    ) -> CentralExecutiveReportListResponse:
        stmt = select(ExecutiveReport)

        if scope_type and scope_type.strip().upper() in ("ECOSYSTEM", "PILLAR", "SECTION"):
            stmt = stmt.where(ExecutiveReport.scope_type == scope_type.strip().upper())

        if pillar_key and pillar_key.strip():
            pk = pillar_key.strip().lower()
            if pk == "ecosystem":
                stmt = stmt.where(ExecutiveReport.scope_type == "ECOSYSTEM")
            else:
                stmt = stmt.where(ExecutiveReport.pillar_key == pk)

        if report_type and report_type.strip():
            stmt = stmt.where(ExecutiveReport.report_type == report_type.strip().upper())

        if section_type and section_type.strip():
            stmt = stmt.where(ExecutiveReport.section_type == section_type.strip().upper())

        if section_id and section_id.strip():
            stmt = stmt.where(ExecutiveReport.section_id == section_id.strip())

        if report_status and report_status.strip().upper() in ("GENERATING", "COMPLETED", "FAILED"):
            stmt = stmt.where(
                ExecutiveReport.status == ExecutiveReportStatus(report_status.strip().upper())
            )

        if start_date:
            stmt = stmt.where(ExecutiveReport.created_at >= start_of_day_ist(start_date).astimezone(UTC))
        if end_date:
            stmt = stmt.where(ExecutiveReport.created_at <= end_of_day_ist(end_date).astimezone(UTC))

        if search and search.strip():
            q = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    ExecutiveReport.title.ilike(q),
                    ExecutiveReport.report_code.ilike(q),
                    ExecutiveReport.pillar_name_snapshot.ilike(q),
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

        return CentralExecutiveReportListResponse(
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
    ) -> CentralExecutiveReportDetailResponse:
        report = db.get(ExecutiveReport, report_id)
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Executive report record not found.",
            )
        return _to_detail_response(report)

    @classmethod
    def get_report_pdf_for_download(
        cls,
        db: Session,
        report_id: uuid.UUID,
    ) -> Tuple[Path, str]:
        report = db.get(ExecutiveReport, report_id)
        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Executive report record not found.",
            )
        if report.status != ExecutiveReportStatus.COMPLETED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Executive report cannot be downloaded in '{report.status.value}' state.",
            )
        if not report.storage_key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Stored PDF artifact reference is missing for this report.",
            )

        normalized_key = report.storage_key.replace("\\", "/").lstrip("/")
        if ".." in normalized_key or not any(
            normalized_key.startswith(pref) for pref in ALLOWED_REPORT_STORAGE_PREFIXES
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or unauthorized report artifact storage key.",
            )

        try:
            pdf_path = storage_service.get_file_path(report.storage_key)
        except StoragePathTraversalError:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: invalid storage path.",
            )
        except FileNotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Historical report PDF file could not be located in storage.",
            )
        except Exception as exc:
            logger.error("Failed to retrieve executive report PDF %s: %s", report_id, exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to retrieve stored executive report PDF.",
            )

        filename = report.file_name or f"{report.report_code.replace('/', '-')}.pdf"
        return pdf_path, filename


def _validate_component_selection(
    requested: List[str],
    allowed: List[str],
    default_all: bool = True,
) -> List[str]:
    if not requested:
        return list(allowed) if default_all else []
    cleaned: List[str] = []
    allowed_set = set(allowed)
    for item in requested:
        k = (item or "").strip().lower()
        if k not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported report component '{item}'. Allowed: {', '.join(allowed)}.",
            )
        if k not in cleaned:
            cleaned.append(k)
    if "methodology" in allowed_set and "methodology" not in cleaned:
        cleaned.append("methodology")
    return cleaned
