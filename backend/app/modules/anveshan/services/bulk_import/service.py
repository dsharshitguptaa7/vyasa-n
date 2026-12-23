"""
SHODHSETU Bulk Entry & Import Orchestration Service.

Handles preview persistence, execution-time revalidation, savepoint-safe
row execution, existing-service reuse, idempotency, and import history queries.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import math
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.modules.anveshan.bulk_import_models import (
    AnveshanImportBatch,
    AnveshanImportBatchRow,
)
from app.modules.anveshan.bulk_import_schemas import (
    BulkImportBatchDetailOut,
    BulkImportBatchSummaryOut,
    BulkImportExecutionOut,
    BulkImportPreviewOut,
    BulkImportRowPreviewOut,
)
from app.modules.anveshan.models import (
    AnveshanScholarSupervision,
    AnveshanSuperannuationOverrideHistory,
    ScholarResearchStatus,
)
from app.modules.anveshan.profile_extended_models import AnveshanSupervisorProfileDetail
from app.modules.anveshan.scopus_schemas import ManagerScopusLinkRequest
from app.modules.anveshan.services.bulk_import.constants import (
    ENTITY_RESEARCH_CENTRE,
    ENTITY_RESEARCH_SCHOLAR,
    ENTITY_SUPERVISOR,
    VALID_ENTITY_TYPES,
)
from app.modules.anveshan.services.bulk_import.parser import parse_import_file
from app.modules.anveshan.services.bulk_import.reference_resolver import (
    ReferenceIndex,
    norm_str,
)
from app.modules.anveshan.services.bulk_import.validators import (
    ValidatedImportRow,
    validate_research_centres,
    validate_research_scholars,
    validate_supervisors,
)
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.exceptions import (
    PhdNotFoundError,
    PhdPermissionError,
    PhdValidationError,
)
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.superannuation_policy import (
    TERMINAL_SCHOLAR_STATUSES,
    calculate_superannuation_date,
    is_dob_review_flagged,
    sync_faculty_category,
)


def _row_to_out(row: AnveshanImportBatchRow) -> BulkImportRowPreviewOut:
    payload = row.normalized_payload_json or {}
    raw_names = payload.get("subject_names") or []
    subj_names = [str(x) for x in raw_names if x]
    return BulkImportRowPreviewOut(
        row_number=row.row_number,
        entity_name=row.entity_name,
        primary_identifier=row.primary_identifier,
        validation_status=row.validation_status,  # type: ignore[arg-type]
        result_status=row.result_status,  # type: ignore[arg-type]
        proposed_action=row.proposed_action,
        errors=list(row.errors_json or []),
        warnings=list(row.warnings_json or []),
        duplicate_match=row.duplicate_match_json,
        subject_names=subj_names,
        primary_subject_name=payload.get("primary_subject_name"),
        subject_count=len(subj_names),
        subject_mode=payload.get("subject_mode"),
        created_entity_id=row.created_entity_id,
        canonical_researcher_id=row.canonical_researcher_id,
    )


def _log_bulk_audit(
    db: Session,
    *,
    action: str,
    batch_id: uuid.UUID,
    actor: PhdActorContext,
    audit_meta: RequestAuditMeta,
    details: Dict[str, Any],
) -> None:
    db.add(
        AuditLog(
            id=uuid.uuid4(),
            user_id=actor.user_id,
            action=action,
            module="ANVESHAN",
            entity_name="anveshan_import_batches",
            entity_id=str(batch_id),
            details=details,
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
    )


class AnveshanBulkImportService:
    """Orchestrates preview, confirmation, execution, and audit history for SHODHSETU bulk imports."""

    @classmethod
    def preview_import(
        cls,
        db: Session,
        *,
        entity_type: str,
        filename: str,
        content_bytes: bytes,
        content_type: Optional[str],
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> BulkImportPreviewOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may upload bulk imports.")

        et = (entity_type or "").strip().upper()
        if et not in VALID_ENTITY_TYPES:
            raise PhdValidationError(
                f"Unsupported entity_type '{entity_type}'. Allowed: {', '.join(sorted(VALID_ENTITY_TYPES))}."
            )

        file_format, parsed_rows = parse_import_file(
            entity_type=et,
            filename=filename,
            content_bytes=content_bytes,
            content_type=content_type,
        )

        idx = ReferenceIndex.build(db)
        if et == ENTITY_RESEARCH_CENTRE:
            validated: List[ValidatedImportRow] = validate_research_centres(parsed_rows, idx)
        elif et == ENTITY_SUPERVISOR:
            validated = validate_supervisors(parsed_rows, idx)
        else:
            validated = validate_research_scholars(parsed_rows, idx)

        valid_cnt = sum(1 for r in validated if r.validation_status == "VALID")
        warn_cnt = sum(1 for r in validated if r.validation_status == "WARNING")
        inv_cnt = sum(1 for r in validated if r.validation_status == "INVALID")
        dup_cnt = sum(1 for r in validated if r.validation_status == "DUPLICATE")
        rev_cnt = sum(1 for r in validated if r.validation_status == "REVIEW_REQUIRED")
        to_create = sum(1 for r in validated if r.proposed_action == "CREATE")
        to_reuse = sum(1 for r in validated if r.proposed_action == "REUSE_EXISTING")

        now_ts = datetime.now(timezone.utc)
        batch_num = f"SHODH-IMP-{now_ts.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        batch = AnveshanImportBatch(
            id=uuid.uuid4(),
            batch_number=batch_num,
            entity_type=et,
            uploaded_filename=filename[:255],
            file_format=file_format,
            uploaded_by_user_id=actor.user_id,
            uploaded_by_name=actor.display_name[:200],
            status="PREVIEWED",
            total_rows=len(validated),
            valid_rows=valid_cnt,
            warning_rows=warn_cnt,
            invalid_rows=inv_cnt,
            duplicate_rows=dup_cnt,
            review_required_rows=rev_cnt,
            created_count=0,
            reused_count=0,
            summary_json={"to_create_count": to_create, "to_reuse_count": to_reuse},
        )
        db.add(batch)
        db.flush()

        for vr in validated:
            db.add(
                AnveshanImportBatchRow(
                    id=uuid.uuid4(),
                    batch_id=batch.id,
                    row_number=vr.row_number,
                    entity_name=vr.entity_name[:255] if vr.entity_name else None,
                    primary_identifier=vr.primary_identifier[:150] if vr.primary_identifier else None,
                    validation_status=vr.validation_status,
                    result_status="PENDING",
                    proposed_action=vr.proposed_action,
                    errors_json=vr.errors,
                    warnings_json=vr.warnings,
                    duplicate_match_json=vr.duplicate_match,
                    normalized_payload_json=vr.normalized_payload,
                    created_entity_id=vr.matched_entity_id,
                    canonical_researcher_id=vr.canonical_researcher_id,
                )
            )

        _log_bulk_audit(
            db,
            action="BULK_IMPORT_PREVIEWED",
            batch_id=batch.id,
            actor=actor,
            audit_meta=audit_meta,
            details={
                "batch_number": batch.batch_number,
                "entity_type": et,
                "file_format": file_format,
                "total_rows": len(validated),
                "valid_rows": valid_cnt,
                "warning_rows": warn_cnt,
                "invalid_rows": inv_cnt,
                "duplicate_rows": dup_cnt,
                "review_required_rows": rev_cnt,
            },
        )
        db.commit()
        db.refresh(batch)

        return BulkImportPreviewOut(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            entity_type=et,  # type: ignore[arg-type]
            uploaded_filename=batch.uploaded_filename,
            file_format=file_format,  # type: ignore[arg-type]
            status=batch.status,
            total_rows=batch.total_rows,
            valid_rows=batch.valid_rows,
            warning_rows=batch.warning_rows,
            invalid_rows=batch.invalid_rows,
            duplicate_rows=batch.duplicate_rows,
            review_required_rows=batch.review_required_rows,
            to_create_count=to_create,
            to_reuse_count=to_reuse,
            created_at=batch.created_at,
            rows=[_row_to_out(r) for r in batch.rows],
        )

    @classmethod
    def confirm_import(
        cls,
        db: Session,
        *,
        batch_id: uuid.UUID,
        approve_warnings: bool,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> BulkImportExecutionOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may confirm bulk imports.")

        batch = db.scalar(
            select(AnveshanImportBatch)
            .options(selectinload(AnveshanImportBatch.rows))
            .where(AnveshanImportBatch.id == batch_id)
        )
        if batch is None:
            raise PhdNotFoundError(f"Import batch '{batch_id}' not found.")

        # Idempotent return if already executed
        if batch.status in {"COMPLETED", "COMPLETED_WITH_ERRORS"}:
            return BulkImportExecutionOut(
                batch_id=batch.id,
                batch_number=batch.batch_number,
                entity_type=batch.entity_type,  # type: ignore[arg-type]
                uploaded_filename=batch.uploaded_filename,
                status=batch.status,
                total_rows=batch.total_rows,
                successful_rows=batch.successful_rows,
                failed_rows=batch.failed_rows,
                skipped_rows=batch.skipped_rows,
                created_count=batch.created_count,
                reused_count=batch.reused_count,
                approve_warnings=batch.approve_warnings,
                executed_at=batch.executed_at,
                rows=[_row_to_out(r) for r in batch.rows],
            )

        batch.approve_warnings = bool(approve_warnings)
        created_cnt = 0
        reused_cnt = 0
        failed_cnt = 0
        skipped_cnt = 0

        for row in batch.rows:
            if row.validation_status in {"INVALID", "REVIEW_REQUIRED"}:
                row.result_status = "SKIPPED"
                skipped_cnt += 1
                continue

            if row.validation_status == "DUPLICATE":
                if row.proposed_action == "REUSE_EXISTING" and row.created_entity_id is not None:
                    row.result_status = "REUSED"
                    reused_cnt += 1
                else:
                    row.result_status = "SKIPPED"
                    skipped_cnt += 1
                continue

            if row.validation_status == "WARNING" and not approve_warnings:
                row.result_status = "SKIPPED"
                skipped_cnt += 1
                continue

            # VALID or approved WARNING -> execute inside per-row savepoint
            try:
                with db.begin_nested():
                    entity_id, canon_id, reused = cls._execute_single_row(
                        db,
                        entity_type=batch.entity_type,
                        payload=row.normalized_payload_json or {},
                        actor=actor,
                        audit_meta=audit_meta,
                    )
                row.created_entity_id = entity_id
                row.canonical_researcher_id = canon_id
                if reused:
                    row.result_status = "REUSED"
                    reused_cnt += 1
                else:
                    row.result_status = "CREATED"
                    created_cnt += 1
            except IntegrityError as exc:
                row.result_status = "FAILED"
                row.errors_json = list(row.errors_json or []) + [
                    "Concurrent or database uniqueness conflict prevented import of this row."
                ]
                failed_cnt += 1
                _ = exc
            except Exception as exc:
                row.result_status = "FAILED"
                row.errors_json = list(row.errors_json or []) + [str(exc)]
                failed_cnt += 1

        batch.created_count = created_cnt
        batch.reused_count = reused_cnt
        batch.successful_rows = created_cnt + reused_cnt
        batch.failed_rows = failed_cnt
        batch.skipped_rows = skipped_cnt
        batch.executed_at = datetime.now(timezone.utc)
        batch.status = "COMPLETED_WITH_ERRORS" if failed_cnt > 0 else "COMPLETED"

        _log_bulk_audit(
            db,
            action="BULK_IMPORT_EXECUTED",
            batch_id=batch.id,
            actor=actor,
            audit_meta=audit_meta,
            details={
                "batch_number": batch.batch_number,
                "entity_type": batch.entity_type,
                "status": batch.status,
                "created_count": created_cnt,
                "reused_count": reused_cnt,
                "failed_rows": failed_cnt,
                "skipped_rows": skipped_cnt,
            },
        )
        db.commit()
        db.refresh(batch)

        return BulkImportExecutionOut(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            entity_type=batch.entity_type,  # type: ignore[arg-type]
            uploaded_filename=batch.uploaded_filename,
            status=batch.status,
            total_rows=batch.total_rows,
            successful_rows=batch.successful_rows,
            failed_rows=batch.failed_rows,
            skipped_rows=batch.skipped_rows,
            created_count=batch.created_count,
            reused_count=batch.reused_count,
            approve_warnings=batch.approve_warnings,
            executed_at=batch.executed_at,
            rows=[_row_to_out(r) for r in batch.rows],
        )

    @staticmethod
    def _execute_single_row(
        db: Session,
        *,
        entity_type: str,
        payload: Dict[str, Any],
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> Tuple[uuid.UUID, Optional[uuid.UUID], bool]:
        """
        Revalidate uniqueness at execution time and persist a single entity.
        Returns `(entity_id, canonical_researcher_id, was_reused)`.
        """
        if entity_type == ENTITY_RESEARCH_CENTRE:
            name = (payload.get("name") or "").strip()
            ctype = (payload.get("centre_type") or "UNIVERSITY_DEPARTMENT").strip().upper()
            code = payload.get("centre_code")

            # Revalidate at execution time
            for rc_ex in db.scalars(select(PhdResearchCentre)).all():
                if code and rc_ex.centre_code and norm_str(rc_ex.centre_code) == norm_str(code):
                    if norm_str(rc_ex.name) == norm_str(name) and rc_ex.centre_type == ctype:
                        return rc_ex.id, None, True
                    raise PhdValidationError(f"Centre code '{code}' already exists.")
                if norm_str(rc_ex.name) == norm_str(name) and rc_ex.centre_type == ctype:
                    return rc_ex.id, None, True

            rc = PhdResearchCentre(
                id=uuid.uuid4(),
                centre_code=code,
                name=name,
                centre_type=ctype,
                city_or_campus=payload.get("city_or_campus"),
                is_active=True,
                created_by_user_id=actor.user_id,
            )
            db.add(rc)
            db.flush()
            return rc.id, None, False

        if entity_type == ENTITY_SUPERVISOR:
            existing_sup_id = payload.get("existing_supervisor_id")
            if existing_sup_id:
                sup_ex = db.scalar(
                    select(PhdSupervisor).where(PhdSupervisor.id == uuid.UUID(existing_sup_id))
                )
                if sup_ex is None:
                    raise PhdNotFoundError(f"Supervisor '{existing_sup_id}' not found.")
                from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                    sync_supervisor_subjects,
                )

                raw_subj_ids = [uuid.UUID(x) for x in (payload.get("subject_ids") or []) if x]
                primary_subj_id = (
                    uuid.UUID(payload["subject_id"]) if payload.get("subject_id") else None
                )
                sync_supervisor_subjects(
                    db,
                    sup_ex,
                    subject_id_provided=True,
                    subject_id_val=primary_subj_id,
                    subject_ids_provided=True,
                    subject_ids_val=raw_subj_ids,
                    actor_user_id=actor.user_id,
                )
                return sup_ex.id, sup_ex.id, True

            full_name = (payload.get("full_name") or "").strip()
            emp_code = payload.get("employee_or_faculty_code")
            email = payload.get("email")

            for sup_ex in db.scalars(select(PhdSupervisor)).all():
                if emp_code and sup_ex.employee_or_faculty_code and norm_str(sup_ex.employee_or_faculty_code) == norm_str(emp_code):
                    return sup_ex.id, sup_ex.id, True
                if email and sup_ex.email and norm_str(sup_ex.email) == norm_str(email):
                    return sup_ex.id, sup_ex.id, True

            dob = date.fromisoformat(payload["date_of_birth"]) if payload.get("date_of_birth") else None
            provided_sup = (
                date.fromisoformat(payload["date_of_superannuation"])
                if payload.get("date_of_superannuation")
                else None
            )
            calc_sup = calculate_superannuation_date(dob)
            is_overridden = bool(provided_sup is not None and (calc_sup is None or provided_sup != calc_sup))
            effective_sup = provided_sup if provided_sup is not None else calc_sup
            override_reason = (
                (payload.get("superannuation_override_reason") or "Institutional superannuation date provided at bulk import")
                if is_overridden
                else None
            )

            sup = PhdSupervisor(
                id=uuid.uuid4(),
                user_id=None,  # Never auto-create login accounts
                faculty_category=payload.get("faculty_category") or "SUPERVISOR",
                full_name=full_name,
                designation=payload.get("designation"),
                employee_or_faculty_code=emp_code,
                date_of_birth=dob,
                date_of_superannuation=effective_sup,
                calculated_superannuation_date=calc_sup,
                effective_superannuation_date=effective_sup,
                is_superannuation_overridden=is_overridden,
                superannuation_override_reason=override_reason,
                superannuation_override_by_user_id=actor.user_id if is_overridden else None,
                superannuation_override_at=datetime.now(timezone.utc) if is_overridden else None,
                superannuation_review_required=is_dob_review_flagged(dob),
                email=email,
                phone=payload.get("phone"),
                subject_id=uuid.UUID(payload["subject_id"]) if payload.get("subject_id") else None,
                campus_or_college=payload.get("campus_or_college"),
                research_centre_id=uuid.UUID(payload["research_centre_id"]) if payload.get("research_centre_id") else None,
                affiliation_name=payload.get("affiliation_name"),
                academic_qualifications=payload.get("academic_qualifications"),
                research_expertise=payload.get("research_expertise"),
                research_interests=payload.get("research_interests"),
                photo_url=payload.get("photo_url"),
                is_active=True,
                created_by_user_id=actor.user_id,
            )
            db.add(sup)
            db.flush()

            raw_subj_ids = [uuid.UUID(x) for x in (payload.get("subject_ids") or []) if x]
            primary_subj_id = uuid.UUID(payload["subject_id"]) if payload.get("subject_id") else None
            if raw_subj_ids or primary_subj_id is not None:
                from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                    sync_supervisor_subjects,
                )

                sync_supervisor_subjects(
                    db,
                    sup,
                    subject_id_provided=(primary_subj_id is not None),
                    subject_id_val=primary_subj_id,
                    subject_ids_provided=bool(raw_subj_ids),
                    subject_ids_val=raw_subj_ids if raw_subj_ids else None,
                    actor_user_id=actor.user_id,
                )

            if effective_sup is not None:
                db.add(
                    AnveshanSuperannuationOverrideHistory(
                        supervisor_id=sup.id,
                        event_type="MANUAL_OVERRIDE" if is_overridden else "CALCULATED",
                        previous_dob=None,
                        new_dob=dob,
                        previous_calculated_date=None,
                        new_calculated_date=calc_sup,
                        previous_effective_date=None,
                        new_effective_date=effective_sup,
                        reason=override_reason or "Auto-calculated at age 62 from Date of Birth",
                        changed_by_user_id=actor.user_id,
                    )
                )

            if any(
                payload.get(k)
                for k in ("orcid", "google_scholar_url", "wos_researcher_id", "vidwan_id")
            ):
                db.add(
                    AnveshanSupervisorProfileDetail(
                        id=uuid.uuid4(),
                        supervisor_id=sup.id,
                        orcid=payload.get("orcid"),
                        google_scholar_url=payload.get("google_scholar_url"),
                        wos_researcher_id=payload.get("wos_researcher_id"),
                        vidwan_id=payload.get("vidwan_id"),
                    )
                )

            if payload.get("scopus_author_id"):
                AnveshanScopusService.manager_link_supervisor_scopus_id(
                    db,
                    sup.id,
                    ManagerScopusLinkRequest(
                        scopus_author_id=payload["scopus_author_id"],
                        verify_immediately=False,
                        is_public_enabled=True,
                    ),
                    actor,
                    audit_meta,
                    commit=False,
                )

            from app.modules.anveshan.services.public_repository_service import (
                AnveshanPublicRepositoryService,
            )

            AnveshanPublicRepositoryService.ensure_supervisor_public_profile(db, sup)

            db.flush()
            return sup.id, sup.id, False

        # ENTITY_RESEARCH_SCHOLAR
        reg_no = payload.get("registration_number")
        if reg_no:
            n_reg = norm_str(reg_no)
            for ap_ex in db.scalars(select(ApplicantProfile)).all():
                if norm_str(ap_ex.phd_registration_number) == n_reg:
                    return ap_ex.id, ap_ex.id, True
            for cand_ex in db.scalars(select(PhdCandidate)).all():
                if norm_str(cand_ex.registration_number) == n_reg:
                    raise PhdValidationError(
                        f"Registration number '{reg_no}' already exists in SAMIKSHA Ph.D. Process Tracking."
                    )

        reg_dt = date.fromisoformat(payload["registration_date"]) if payload.get("registration_date") else None
        award_dt = (
            date.fromisoformat(payload["award_or_completion_date"])
            if payload.get("award_or_completion_date")
            else None
        )
        r_status = payload.get("research_status") or ScholarResearchStatus.REGISTERED.value

        ap = ApplicantProfile(
            id=uuid.uuid4(),
            user_id=None,  # Never auto-create login accounts
            manual_full_name=(payload.get("full_name") or "").strip(),
            manual_email=payload.get("email"),
            manual_contact_number=payload.get("contact_number"),
            phd_registration_number=reg_no,
            university_roll_number=payload.get("university_roll_number"),
            department=payload.get("department"),
            subject_id=uuid.UUID(payload["subject_id"]) if payload.get("subject_id") else None,
            subject_name=payload.get("department"),
            research_centre_id=uuid.UUID(payload["research_centre_id"]) if payload.get("research_centre_id") else None,
            campus_or_college=payload.get("campus_or_college"),
            co_supervisor_name=payload.get("co_supervisor_name"),
            batch=payload.get("batch"),
            registration_date=reg_dt,
            research_title=payload.get("research_title"),
            research_area=payload.get("research_area") or payload.get("research_title"),
            profile_photo_url=payload.get("profile_photo_url"),
            research_status=r_status,
            award_or_completion_date=award_dt,
            is_active=True,
            created_by_user_id=actor.user_id,
        )
        db.add(ap)
        db.flush()

        if payload.get("supervisor_id"):
            sup_id = uuid.UUID(payload["supervisor_id"])
            assigned_dt = reg_dt or datetime.now(timezone.utc).date()
            is_terminal = r_status in TERMINAL_SCHOLAR_STATUSES
            db.add(
                AnveshanScholarSupervision(
                    id=uuid.uuid4(),
                    applicant_profile_id=ap.id,
                    phd_candidate_id=None,
                    supervisor_id=sup_id,
                    is_current=not is_terminal,
                    assigned_from=assigned_dt,
                    ended_at=(award_dt or assigned_dt) if is_terminal else None,
                    change_reason="Initial supervisor assignment via bulk import",
                    assigned_by_user_id=actor.user_id,
                    ended_by_user_id=actor.user_id if is_terminal else None,
                )
            )
            db.flush()
            if not is_terminal:
                sync_faculty_category(
                    db,
                    sup_id,
                    promote_if_active=True,
                    demote_if_zero=False,
                    actor_user_id=actor.user_id,
                    reason="Assigned as supervisor to bulk-imported scholar",
                )

        if payload.get("scopus_author_id"):
            AnveshanScopusService.manager_link_or_reassign_scopus_id(
                db,
                ap.id,
                ManagerScopusLinkRequest(
                    scopus_author_id=payload["scopus_author_id"],
                    verify_immediately=False,
                    is_public_enabled=False,
                ),
                actor,
                audit_meta,
                commit=False,
            )

        db.flush()
        return ap.id, ap.id, False

    @staticmethod
    def list_batches(
        db: Session,
        *,
        entity_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        stmt = select(AnveshanImportBatch).order_by(desc(AnveshanImportBatch.created_at))
        if entity_type and entity_type.strip():
            stmt = stmt.where(AnveshanImportBatch.entity_type == entity_type.strip().upper())

        all_items = list(db.scalars(stmt).all())
        total = len(all_items)
        offset = (page - 1) * page_size
        sliced = all_items[offset : offset + page_size]
        return {
            "items": [BulkImportBatchSummaryOut.model_validate(b) for b in sliced],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, math.ceil(total / page_size)) if total else 1,
        }

    @staticmethod
    def get_batch_detail(db: Session, batch_id: uuid.UUID) -> BulkImportBatchDetailOut:
        batch = db.scalar(
            select(AnveshanImportBatch)
            .options(selectinload(AnveshanImportBatch.rows))
            .where(AnveshanImportBatch.id == batch_id)
        )
        if batch is None:
            raise PhdNotFoundError(f"Import batch '{batch_id}' not found.")
        summary = BulkImportBatchSummaryOut.model_validate(batch)
        return BulkImportBatchDetailOut(
            **summary.model_dump(),
            rows=[_row_to_out(r) for r in batch.rows],
        )

    @staticmethod
    def get_batch_model(db: Session, batch_id: uuid.UUID) -> AnveshanImportBatch:
        batch = db.scalar(
            select(AnveshanImportBatch)
            .options(selectinload(AnveshanImportBatch.rows))
            .where(AnveshanImportBatch.id == batch_id)
        )
        if batch is None:
            raise PhdNotFoundError(f"Import batch '{batch_id}' not found.")
        return batch
