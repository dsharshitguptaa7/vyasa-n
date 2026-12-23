"""
Core services for internal Ph.D. Research Centres, Supervisors, and Candidate Dossiers.
Implements P1R3-FC1 13-stage metadata editability guards, NIVARAN routing validation,
optimistic locking (`version`), stage-history append-only logging, and CentralAuditService audit trails.
"""
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.timezone import now_ist
from app.models.applicant_profile import ApplicantProfile
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.sama_veda.phd.dependencies import (
    PhdActorContext,
    RequestAuditMeta,
    assert_candidate_scope,
)
from app.modules.sama_veda.phd.exceptions import (
    PhdConflictError,
    PhdDomainError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdStageGuardError,
    PhdValidationError,
)
from app.modules.sama_veda.phd.models.candidate import (
    PhdCandidate,
    PhdCandidateDocument,
    PhdCandidateStageHistory,
)
from app.modules.sama_veda.phd.models.enums import (
    PhdStageEventCategory,
    PhdStep1Status,
    PhdStep2Status,
    PhdStepDomain,
    PhdWorkflowStage,
)
from app.modules.sama_veda.phd.models.registry import (
    PhdResearchCentre,
    PhdSupervisor,
    PhdSupervisorSubject,
)
from app.modules.sama_veda.phd.schemas.candidate import (
    PhdCandidateCreate,
    PhdCandidateUpdate,
)
from app.modules.sama_veda.phd.schemas.registry import (
    PhdResearchCentreCreate,
    PhdResearchCentreDetailOut,
    PhdResearchCentreOut,
    PhdResearchCentreUpdate,
    PhdSupervisorCreate,
    PhdSupervisorOut,
    PhdSupervisorUpdate,
    SupervisorSubjectItemOut,
)
from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
    batch_load_supervisor_subjects,
    get_supervisor_active_subject_ids,
    sync_supervisor_subjects,
)
from app.modules.sama_veda.phd.services.superannuation_policy import (
    calculate_superannuation_date,
    is_dob_review_flagged,
    sync_faculty_category,
)
from app.modules.sama_veda.phd.services.routing_adapter import (
    PhdRoutingAdapter,
    PhdRoutingSnapshot,
)


def _log_phd_audit(db: Session, **kwargs) -> None:
    from app.services.audit_service import CentralAuditService

    CentralAuditService.log(db, commit=False, **kwargs)


# Field-group definitions for manual candidate register maintenance:
# G1 = Immutable system fields (id, case_code, created_at, created_by_user_id, etc.)
GROUP_G2_REGISTRATION: Set[str] = {"registration_number", "enrollment_number"}
GROUP_G3_ACADEMIC: Set[str] = {
    "candidate_name",
    "admission_batch",
    "admission_date",
    "research_mode",
    "research_centre_id",
    "research_centre_name_snapshot",
    "supervisor_id",
    "supervisor_name_snapshot",
    "supervisor_email_snapshot",
    "supervisor_designation_snapshot",
}
GROUP_G4_THESIS: Set[str] = {"thesis_title", "co_supervisor_name"}
GROUP_G5_CONTACT: Set[str] = {"candidate_email", "candidate_phone"}
GROUP_G6_SUBJECT: Set[str] = {"subject_id"}

ALL_MUTABLE_GROUPS: Set[str] = {"G2", "G3", "G4", "G5", "G6"}

STAGE_EDITABLE_GROUPS: Dict[str, Set[str]] = {
    PhdWorkflowStage.QC_DRAFT.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.SUBMITTED_TO_DEAN.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.RETURNED_BY_DEAN.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.REJECTED_BY_DEAN.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.DEAN_APPROVED.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.VC_EOFFICE_PENDING.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.VC_RETURNED.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.VC_REJECTED.value: {"G5"},
    PhdWorkflowStage.VC_APPROVED.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.REPORTS_PENDING.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.READY_FOR_VIVA.value: ALL_MUTABLE_GROUPS,
    PhdWorkflowStage.CLOSED.value: set(),
    PhdWorkflowStage.CANCELLED.value: set(),
}


def _norm_str(value: str) -> str:
    return value.strip().lower()


def _serialize_val(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return str(value)
    if hasattr(value, "value"):
        return value.value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _digits_only(value: Optional[str]) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


class PhdRegistryService:
    """Service for managing normalized internal Ph.D. Research Centres and Supervisors."""

    @staticmethod
    def _assert_no_duplicate_supervisor(
        db: Session,
        *,
        full_name: str,
        employee_code: Optional[str],
        email: Optional[str],
        phone: Optional[str],
        date_of_birth: Optional[Any],
        exclude_supervisor_id: Optional[uuid.UUID] = None,
    ) -> None:
        if employee_code:
            q = select(PhdSupervisor.id).where(
                func.lower(func.trim(PhdSupervisor.employee_or_faculty_code)) == _norm_str(employee_code)
            )
            if exclude_supervisor_id is not None:
                q = q.where(PhdSupervisor.id != exclude_supervisor_id)
            if db.scalar(q) is not None:
                raise PhdConflictError(
                    f"Supervisor employee/teacher code '{employee_code}' is already registered.",
                    code="PHD_DUPLICATE_SUPERVISOR_CODE",
                )

        if email:
            q_email = select(PhdSupervisor.id).where(
                PhdSupervisor.email.is_not(None),
                func.lower(func.trim(PhdSupervisor.email)) == _norm_str(email),
            )
            if exclude_supervisor_id is not None:
                q_email = q_email.where(PhdSupervisor.id != exclude_supervisor_id)
            if db.scalar(q_email) is not None:
                raise PhdConflictError(
                    f"A supervisor with email '{email}' is already registered.",
                    code="PHD_DUPLICATE_SUPERVISOR_EMAIL",
                )

        name_q = select(PhdSupervisor).where(func.lower(func.trim(PhdSupervisor.full_name)) == _norm_str(full_name))
        if exclude_supervisor_id is not None:
            name_q = name_q.where(PhdSupervisor.id != exclude_supervisor_id)
        same_name_rows = list(db.scalars(name_q).all())
        new_digits = _digits_only(phone)
        for existing in same_name_rows:
            if new_digits and _digits_only(existing.phone) == new_digits:
                raise PhdConflictError(
                    f"A supervisor named '{full_name}' with the same contact number already exists.",
                    code="PHD_DUPLICATE_SUPERVISOR",
                )
            if date_of_birth is not None and existing.date_of_birth == date_of_birth:
                raise PhdConflictError(
                    f"A supervisor named '{full_name}' with the same date of birth already exists.",
                    code="PHD_DUPLICATE_SUPERVISOR",
                )

    @staticmethod
    def _get_research_centre_reference_counts(
        db: Session, centre_ids: List[uuid.UUID]
    ) -> Dict[uuid.UUID, Dict[str, int]]:
        """Aggregate supervisor, candidate, and applicant profile counts per centre via SQL GROUP BY."""
        counts: Dict[uuid.UUID, Dict[str, int]] = {
            cid: {
                "supervisor_count": 0,
                "active_supervisor_count": 0,
                "candidate_count": 0,
                "applicant_profile_count": 0,
            }
            for cid in centre_ids
        }
        if not centre_ids:
            return counts

        sup_agg = db.execute(
            select(
                PhdSupervisor.research_centre_id,
                func.count(PhdSupervisor.id),
                func.coalesce(func.sum(case((PhdSupervisor.is_active.is_(True), 1), else_=0)), 0),
            )
            .where(PhdSupervisor.research_centre_id.in_(centre_ids))
            .group_by(PhdSupervisor.research_centre_id)
        ).all()
        for cid, total_sup, active_sup in sup_agg:
            if cid in counts:
                counts[cid]["supervisor_count"] = int(total_sup or 0)
                counts[cid]["active_supervisor_count"] = int(active_sup or 0)

        cand_agg = db.execute(
            select(PhdCandidate.research_centre_id, func.count(PhdCandidate.id))
            .where(PhdCandidate.research_centre_id.in_(centre_ids))
            .group_by(PhdCandidate.research_centre_id)
        ).all()
        for cid, total_cand in cand_agg:
            if cid in counts:
                counts[cid]["candidate_count"] = int(total_cand or 0)

        app_agg = db.execute(
            select(ApplicantProfile.research_centre_id, func.count(ApplicantProfile.id))
            .where(ApplicantProfile.research_centre_id.in_(centre_ids))
            .group_by(ApplicantProfile.research_centre_id)
        ).all()
        for cid, total_app in app_agg:
            if cid in counts:
                counts[cid]["applicant_profile_count"] = int(total_app or 0)

        return counts

    @classmethod
    def serialize_research_centres(cls, db: Session, items: List[PhdResearchCentre]) -> List[PhdResearchCentreOut]:
        if not items:
            return []
        centre_ids = [rc.id for rc in items]
        counts_map = cls._get_research_centre_reference_counts(db, centre_ids)

        out: List[PhdResearchCentreOut] = []
        for rc in items:
            c_counts = counts_map.get(rc.id, {})
            model = PhdResearchCentreOut.model_validate(rc)
            model.supervisor_count = c_counts.get("supervisor_count", 0)
            model.active_supervisor_count = c_counts.get("active_supervisor_count", 0)
            model.candidate_count = c_counts.get("candidate_count", 0)
            model.applicant_profile_count = c_counts.get("applicant_profile_count", 0)
            out.append(model)
        return out

    @staticmethod
    def serialize_supervisors(db: Session, items: List[PhdSupervisor]) -> List[PhdSupervisorOut]:
        if not items:
            return []
        centre_ids = list({s.research_centre_id for s in items if s.research_centre_id is not None})
        sup_ids = [s.id for s in items]

        subj_by_sup = batch_load_supervisor_subjects(db, items)

        centre_map: Dict[uuid.UUID, PhdResearchCentre] = {}
        if centre_ids:
            for rc in db.scalars(select(PhdResearchCentre).where(PhdResearchCentre.id.in_(centre_ids))).all():
                centre_map[rc.id] = rc

        cand_counts: Dict[uuid.UUID, int] = {}
        for c in db.scalars(select(PhdCandidate).where(PhdCandidate.supervisor_id.in_(sup_ids))).all():
            if c.supervisor_id is not None:
                cand_counts[c.supervisor_id] = cand_counts.get(c.supervisor_id, 0) + 1

        out: List[PhdSupervisorOut] = []
        for sup in items:
            model = PhdSupervisorOut.model_validate(sup)
            sup_subjs = subj_by_sup.get(sup.id, [])
            primary_subj = next((s for s in sup_subjs if s.id == sup.subject_id), None)
            rc = centre_map.get(sup.research_centre_id) if sup.research_centre_id else None
            model.subject_name = primary_subj.name if primary_subj else None
            model.subject_ids = [s.id for s in sup_subjs]
            model.subject_names = [s.name for s in sup_subjs]
            model.subjects = [
                SupervisorSubjectItemOut(
                    id=s.id,
                    name=s.name,
                    code=s.code,
                    is_active=s.is_active,
                    is_primary=s.is_primary,
                )
                for s in sup_subjs
            ]
            model.research_centre_name = rc.name if rc else None
            model.research_centre_campus = rc.city_or_campus if rc else None
            model.candidate_count = cand_counts.get(sup.id, 0)
            out.append(model)
        return out

    @staticmethod
    def list_research_centres(
        db: Session,
        *,
        active_only: bool = True,
        search: Optional[str] = None,
        centre_type: Optional[str] = None,
        campus: Optional[str] = None,
        without_supervisors_only: Optional[bool] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[PhdResearchCentre], int]:
        stmt = select(PhdResearchCentre)

        if active_only:
            stmt = stmt.where(PhdResearchCentre.is_active.is_(True))
        if centre_type and centre_type.strip():
            stmt = stmt.where(PhdResearchCentre.centre_type == centre_type.strip())
        if campus and campus.strip():
            stmt = stmt.where(PhdResearchCentre.city_or_campus.ilike(f"%{campus.strip()}%"))

        if search and search.strip():
            pat = f"%{search.strip()}%"
            cond = or_(
                PhdResearchCentre.name.ilike(pat),
                PhdResearchCentre.centre_code.ilike(pat),
                PhdResearchCentre.city_or_campus.ilike(pat),
            )
            stmt = stmt.where(cond)

        all_matched = list(db.scalars(stmt.order_by(PhdResearchCentre.name.asc())).all())
        if without_supervisors_only is not None and all_matched:
            assigned_ids = {
                s.research_centre_id
                for s in db.scalars(select(PhdSupervisor).where(PhdSupervisor.research_centre_id.is_not(None))).all()
                if s.research_centre_id is not None
            }
            if without_supervisors_only:
                all_matched = [rc for rc in all_matched if rc.id not in assigned_ids]
            else:
                all_matched = [rc for rc in all_matched if rc.id in assigned_ids]

        total = len(all_matched)
        offset = (page - 1) * page_size
        return all_matched[offset : offset + page_size], total

    @classmethod
    def get_research_centre_detail(
        cls, db: Session, centre_id: uuid.UUID
    ) -> PhdResearchCentreDetailOut:
        rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id))
        if rc is None:
            raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")
        rc_out = cls.serialize_research_centres(db, [rc])[0]
        linked_sups = list(
            db.scalars(
                select(PhdSupervisor)
                .where(PhdSupervisor.research_centre_id == rc.id)
                .order_by(PhdSupervisor.full_name.asc())
            ).all()
        )
        linked_out = cls.serialize_supervisors(db, linked_sups)
        return PhdResearchCentreDetailOut(**rc_out.model_dump(), supervisors=linked_out)

    @staticmethod
    def create_research_centre(
        db: Session,
        payload: PhdResearchCentreCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdResearchCentre:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can create Research Centres.")

        dup_name = db.scalar(
            select(PhdResearchCentre.id).where(
                func.lower(func.trim(PhdResearchCentre.name)) == _norm_str(payload.name),
                PhdResearchCentre.centre_type == payload.centre_type.value,
            )
        )
        if dup_name is not None:
            raise PhdConflictError(
                f"Research Centre '{payload.name}' ({payload.centre_type.value}) already exists.",
                code="PHD_DUPLICATE_RESEARCH_CENTRE",
            )

        if payload.centre_code:
            dup_code = db.scalar(
                select(PhdResearchCentre.id).where(
                    func.lower(func.trim(PhdResearchCentre.centre_code)) == _norm_str(payload.centre_code)
                )
            )
            if dup_code is not None:
                raise PhdConflictError(
                    f"Research Centre code '{payload.centre_code}' is already registered.",
                    code="PHD_DUPLICATE_CENTRE_CODE",
                )

        rc = PhdResearchCentre(
            centre_code=payload.centre_code,
            name=payload.name,
            centre_type=payload.centre_type.value,
            city_or_campus=payload.city_or_campus,
            is_active=True,
            created_by_user_id=actor.user_id,
        )
        db.add(rc)
        db.flush()

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="RESEARCH_CENTRE_CREATED",
            entity_name="sama_phd_research_centres",
            entity_id=rc.id,
            actor_user_id=actor.user_id,
            details={"name": rc.name, "centre_type": rc.centre_type, "centre_code": rc.centre_code},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Duplicate research centre name/type or centre code.",
                code="PHD_DUPLICATE_RESEARCH_CENTRE",
            ) from exc
        db.refresh(rc)
        return rc

    @classmethod
    def set_research_centre_status(
        cls,
        db: Session,
        centre_id: uuid.UUID,
        is_active: bool,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdResearchCentre:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can change Research Centre status.")

        rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id))
        if rc is None:
            raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")

        previous_status = bool(rc.is_active)
        rc.is_active = bool(is_active)

        ref_counts = cls._get_research_centre_reference_counts(db, [rc.id]).get(rc.id, {})
        action_name = "RESEARCH_CENTRE_ACTIVATED" if rc.is_active else "RESEARCH_CENTRE_DEACTIVATED"
        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action=action_name,
            entity_name="sama_phd_research_centres",
            entity_id=rc.id,
            actor_user_id=actor.user_id,
            details={
                "name": rc.name,
                "previous_is_active": previous_status,
                "is_active": rc.is_active,
                "supervisor_count": ref_counts.get("supervisor_count", 0),
                "active_supervisor_count": ref_counts.get("active_supervisor_count", 0),
                "candidate_count": ref_counts.get("candidate_count", 0),
                "applicant_profile_count": ref_counts.get("applicant_profile_count", 0),
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(rc)
        return rc

    @classmethod
    def delete_research_centre(
        cls,
        db: Session,
        centre_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> Dict[str, Any]:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can delete Research Centres.")

        stmt = select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id).with_for_update()
        rc = db.scalar(stmt)
        if rc is None:
            raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")

        ref_counts = cls._get_research_centre_reference_counts(db, [rc.id]).get(rc.id, {})
        sup_count = ref_counts.get("supervisor_count", 0)
        cand_count = ref_counts.get("candidate_count", 0)
        app_count = ref_counts.get("applicant_profile_count", 0)

        if sup_count > 0 or cand_count > 0 or app_count > 0:
            parts: List[str] = []
            if sup_count > 0:
                parts.append(f"{sup_count} supervisor(s)")
            if cand_count > 0:
                parts.append(f"{cand_count} PhD candidate(s)")
            if app_count > 0:
                parts.append(f"{app_count} applicant profile(s)")
            raise PhdConflictError(
                f"Cannot permanently delete Research Centre '{rc.name}' because it is referenced by "
                f"{', '.join(parts)}. Deactivate the research centre instead to preserve historical records.",
                code="PHD_RESEARCH_CENTRE_IN_USE",
            )

        centre_name = rc.name
        centre_code = rc.centre_code
        centre_type = rc.centre_type

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="RESEARCH_CENTRE_DELETED",
            entity_name="sama_phd_research_centres",
            entity_id=rc.id,
            actor_user_id=actor.user_id,
            details={
                "name": centre_name,
                "centre_code": centre_code,
                "centre_type": centre_type,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.delete(rc)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                f"Cannot permanently delete Research Centre '{centre_name}' because linked records exist. "
                "Deactivate the research centre instead.",
                code="PHD_RESEARCH_CENTRE_IN_USE",
            ) from exc

        return {
            "id": centre_id,
            "name": centre_name,
            "deleted": True,
            "message": f"Research centre '{centre_name}' permanently deleted.",
        }

    @staticmethod
    def update_research_centre(
        db: Session,
        centre_id: uuid.UUID,
        payload: PhdResearchCentreUpdate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdResearchCentre:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can update Research Centres.")

        rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id))
        if rc is None:
            raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")

        fields = payload.model_fields_set
        if not fields:
            raise PhdValidationError("No fields provided for Research Centre update.")

        new_name = payload.name if "name" in fields and payload.name is not None else rc.name
        new_type = (
            payload.centre_type.value
            if "centre_type" in fields and payload.centre_type is not None
            else rc.centre_type
        )
        if "name" in fields or "centre_type" in fields:
            dup_name = db.scalar(
                select(PhdResearchCentre.id).where(
                    PhdResearchCentre.id != rc.id,
                    func.lower(func.trim(PhdResearchCentre.name)) == _norm_str(new_name),
                    PhdResearchCentre.centre_type == new_type,
                )
            )
            if dup_name is not None:
                raise PhdConflictError(
                    f"Research Centre '{new_name}' ({new_type}) already exists.",
                    code="PHD_DUPLICATE_RESEARCH_CENTRE",
                )

        if "centre_code" in fields and payload.centre_code:
            dup_code = db.scalar(
                select(PhdResearchCentre.id).where(
                    PhdResearchCentre.id != rc.id,
                    func.lower(func.trim(PhdResearchCentre.centre_code)) == _norm_str(payload.centre_code),
                )
            )
            if dup_code is not None:
                raise PhdConflictError(
                    f"Research Centre code '{payload.centre_code}' is already in use.",
                    code="PHD_DUPLICATE_CENTRE_CODE",
                )

        if "name" in fields and payload.name is not None:
            rc.name = payload.name
        if "centre_type" in fields and payload.centre_type is not None:
            rc.centre_type = payload.centre_type.value
        if "centre_code" in fields:
            rc.centre_code = payload.centre_code
        if "city_or_campus" in fields:
            rc.city_or_campus = payload.city_or_campus
        if "is_active" in fields and payload.is_active is not None:
            rc.is_active = payload.is_active

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="RESEARCH_CENTRE_UPDATED",
            entity_name="sama_phd_research_centres",
            entity_id=rc.id,
            actor_user_id=actor.user_id,
            details={"updated_fields": sorted(fields)},
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Duplicate research centre name/type or centre code.",
                code="PHD_DUPLICATE_RESEARCH_CENTRE",
            ) from exc
        db.refresh(rc)
        return rc

    @classmethod
    def set_research_centre_status(
        cls,
        db: Session,
        centre_id: uuid.UUID,
        is_active: bool,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdResearchCentre:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can change Research Centre status.")

        rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id))
        if rc is None:
            raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")

        previous_status = bool(rc.is_active)
        rc.is_active = bool(is_active)

        ref_counts = cls._get_research_centre_reference_counts(db, [rc.id]).get(rc.id, {})
        action_name = "RESEARCH_CENTRE_ACTIVATED" if rc.is_active else "RESEARCH_CENTRE_DEACTIVATED"
        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action=action_name,
            entity_name="sama_phd_research_centres",
            entity_id=rc.id,
            actor_user_id=actor.user_id,
            details={
                "name": rc.name,
                "previous_is_active": previous_status,
                "is_active": rc.is_active,
                "supervisor_count": ref_counts.get("supervisor_count", 0),
                "active_supervisor_count": ref_counts.get("active_supervisor_count", 0),
                "candidate_count": ref_counts.get("candidate_count", 0),
                "applicant_profile_count": ref_counts.get("applicant_profile_count", 0),
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(rc)
        return rc

    @classmethod
    def delete_research_centre(
        cls,
        db: Session,
        centre_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> Dict[str, Any]:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can delete Research Centres.")

        stmt = select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id).with_for_update()
        rc = db.scalar(stmt)
        if rc is None:
            raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")

        ref_counts = cls._get_research_centre_reference_counts(db, [rc.id]).get(rc.id, {})
        sup_count = ref_counts.get("supervisor_count", 0)
        cand_count = ref_counts.get("candidate_count", 0)
        app_count = ref_counts.get("applicant_profile_count", 0)

        if sup_count > 0 or cand_count > 0 or app_count > 0:
            parts: List[str] = []
            if sup_count > 0:
                parts.append(f"{sup_count} supervisor(s)")
            if cand_count > 0:
                parts.append(f"{cand_count} PhD candidate(s)")
            if app_count > 0:
                parts.append(f"{app_count} applicant profile(s)")
            raise PhdConflictError(
                f"Cannot permanently delete Research Centre '{rc.name}' because it is referenced by "
                f"{', '.join(parts)}. Deactivate the research centre instead to preserve historical records.",
                code="PHD_RESEARCH_CENTRE_IN_USE",
            )

        centre_name = rc.name
        centre_code = rc.centre_code
        centre_type = rc.centre_type

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="RESEARCH_CENTRE_DELETED",
            entity_name="sama_phd_research_centres",
            entity_id=rc.id,
            actor_user_id=actor.user_id,
            details={
                "name": centre_name,
                "centre_code": centre_code,
                "centre_type": centre_type,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.delete(rc)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                f"Cannot permanently delete Research Centre '{centre_name}' because linked records exist. "
                "Deactivate the research centre instead.",
                code="PHD_RESEARCH_CENTRE_IN_USE",
            ) from exc

        return {
            "id": centre_id,
            "name": centre_name,
            "deleted": True,
            "message": f"Research centre '{centre_name}' permanently deleted.",
        }

    @staticmethod
    def list_supervisors(
        db: Session,
        *,
        active_only: bool = True,
        faculty_category: Optional[str] = "SUPERVISOR",
        subject_id: Optional[uuid.UUID] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        campus: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[PhdSupervisor], int]:
        stmt = select(PhdSupervisor)

        if faculty_category and faculty_category.upper() != "ALL":
            cat_u = faculty_category.strip().upper()
            if cat_u == "SUPERVISOR":
                stmt = stmt.where(
                    or_(
                        PhdSupervisor.faculty_category == "SUPERVISOR",
                        PhdSupervisor.faculty_category.is_(None),
                    )
                )
            else:
                stmt = stmt.where(PhdSupervisor.faculty_category == cat_u)

        if active_only:
            stmt = stmt.where(PhdSupervisor.is_active.is_(True))
        if subject_id is not None:
            sup_ids_for_subj = select(PhdSupervisorSubject.supervisor_id).where(
                PhdSupervisorSubject.subject_id == subject_id
            )
            stmt = stmt.where(
                or_(
                    PhdSupervisor.subject_id == subject_id,
                    PhdSupervisor.id.in_(sup_ids_for_subj),
                )
            )
        if research_centre_id is not None:
            stmt = stmt.where(PhdSupervisor.research_centre_id == research_centre_id)
        if search and search.strip():
            pat = f"%{search.strip()}%"
            matching_subj_ids = list(db.scalars(select(Subject.id).where(Subject.name.ilike(pat))).all())
            or_clauses = [
                PhdSupervisor.full_name.ilike(pat),
                PhdSupervisor.employee_or_faculty_code.ilike(pat),
                PhdSupervisor.email.ilike(pat),
                PhdSupervisor.campus_or_college.ilike(pat),
            ]
            if matching_subj_ids:
                sup_ids_matching_subj = select(PhdSupervisorSubject.supervisor_id).where(
                    PhdSupervisorSubject.subject_id.in_(matching_subj_ids)
                )
                or_clauses.append(PhdSupervisor.subject_id.in_(matching_subj_ids))
                or_clauses.append(PhdSupervisor.id.in_(sup_ids_matching_subj))
            stmt = stmt.where(or_(*or_clauses))

        items_all = list(db.scalars(stmt.order_by(PhdSupervisor.full_name.asc())).all())
        if campus and campus.strip():
            needle = campus.strip().lower()
            centre_campus_map = {
                rc.id: (rc.city_or_campus or "").lower()
                for rc in db.scalars(select(PhdResearchCentre)).all()
            }
            items_all = [
                sup
                for sup in items_all
                if needle in (sup.campus_or_college or "").lower()
                or (
                    not (sup.campus_or_college or "").strip()
                    and sup.research_centre_id is not None
                    and needle in centre_campus_map.get(sup.research_centre_id, "")
                )
            ]

        total = len(items_all)
        offset = (page - 1) * page_size
        return items_all[offset : offset + page_size], total

    @classmethod
    def get_supervisor_detail(cls, db: Session, supervisor_id: uuid.UUID) -> PhdSupervisorOut:
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
        if sup is None:
            raise PhdNotFoundError(f"Supervisor '{supervisor_id}' not found.")
        return cls.serialize_supervisors(db, [sup])[0]

    @classmethod
    def create_supervisor(
        cls,
        db: Session,
        payload: PhdSupervisorCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdSupervisor:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can register Supervisors.")

        if payload.research_centre_id is not None:
            rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == payload.research_centre_id))
            if rc is None:
                raise PhdNotFoundError(f"Research Centre '{payload.research_centre_id}' not found.")
            if not rc.is_active:
                raise PhdValidationError(
                    f"Research Centre '{rc.name}' is inactive and cannot be newly assigned."
                )

        cls._assert_no_duplicate_supervisor(
            db,
            full_name=payload.full_name,
            employee_code=payload.employee_or_faculty_code,
            email=str(payload.email) if payload.email else None,
            phone=payload.phone,
            date_of_birth=payload.date_of_birth,
        )

        calc_sup = calculate_superannuation_date(payload.date_of_birth)
        provided_sup = payload.date_of_superannuation
        is_overridden = bool(
            provided_sup is not None and (calc_sup is None or provided_sup != calc_sup)
        )
        effective_sup = provided_sup if provided_sup is not None else calc_sup
        override_reason = (
            (payload.superannuation_override_reason or "Institutional superannuation date provided at registration")
            if is_overridden
            else None
        )
        now_ts = now_ist()

        sup = PhdSupervisor(
            faculty_category=payload.faculty_category,
            full_name=payload.full_name,
            designation=payload.designation,
            employee_or_faculty_code=payload.employee_or_faculty_code,
            date_of_birth=payload.date_of_birth,
            date_of_superannuation=effective_sup,
            calculated_superannuation_date=calc_sup,
            effective_superannuation_date=effective_sup,
            is_superannuation_overridden=is_overridden,
            superannuation_override_reason=override_reason,
            superannuation_override_by_user_id=actor.user_id if is_overridden else None,
            superannuation_override_at=now_ts if is_overridden else None,
            superannuation_review_required=is_dob_review_flagged(payload.date_of_birth),
            email=str(payload.email) if payload.email else None,
            phone=payload.phone,
            subject_id=payload.subject_id,
            campus_or_college=payload.campus_or_college,
            research_centre_id=payload.research_centre_id,
            affiliation_name=payload.affiliation_name,
            academic_qualifications=payload.academic_qualifications,
            research_expertise=payload.research_expertise,
            research_interests=payload.research_interests,
            photo_url=payload.photo_url,
            is_active=True,
            created_by_user_id=actor.user_id,
        )
        db.add(sup)
        db.flush()

        synced_subject_ids = sync_supervisor_subjects(
            db,
            sup,
            subject_id_provided=("subject_id" in payload.model_fields_set),
            subject_id_val=payload.subject_id,
            subject_ids_provided=("subject_ids" in payload.model_fields_set),
            subject_ids_val=payload.subject_ids,
            actor_user_id=actor.user_id,
        )

        from app.modules.anveshan.services.public_repository_service import (
            AnveshanPublicRepositoryService,
        )

        AnveshanPublicRepositoryService.ensure_supervisor_public_profile(db, sup)

        if effective_sup is not None:
            from app.modules.anveshan.models import AnveshanSuperannuationOverrideHistory

            db.add(
                AnveshanSuperannuationOverrideHistory(
                    supervisor_id=sup.id,
                    event_type="MANUAL_OVERRIDE" if is_overridden else "CALCULATED",
                    previous_dob=None,
                    new_dob=sup.date_of_birth,
                    previous_calculated_date=None,
                    new_calculated_date=calc_sup,
                    previous_effective_date=None,
                    new_effective_date=effective_sup,
                    reason=override_reason or "Auto-calculated at age 62 from Date of Birth",
                    changed_by_user_id=actor.user_id,
                )
            )

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="SUPERVISOR_CREATED",
            entity_name="sama_phd_supervisors",
            entity_id=sup.id,
            actor_user_id=actor.user_id,
            details={
                "full_name": sup.full_name,
                "employee_or_faculty_code": sup.employee_or_faculty_code,
                "research_centre_id": str(sup.research_centre_id) if sup.research_centre_id else None,
                "subject_id": str(sup.subject_id) if sup.subject_id else None,
                "subject_ids": [str(sid) for sid in synced_subject_ids],
                "campus_or_college": sup.campus_or_college,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Supervisor record conflicts with an existing code or date constraint.",
                code="PHD_DUPLICATE_SUPERVISOR_CODE",
            ) from exc
        db.refresh(sup)
        return sup

    @classmethod
    def update_supervisor(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: PhdSupervisorUpdate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdSupervisor:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can update Supervisors.")

        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
        if sup is None:
            raise PhdNotFoundError(f"Supervisor '{supervisor_id}' not found.")

        fields = payload.model_fields_set
        if not fields:
            raise PhdValidationError("No fields provided for Supervisor update.")

        if "research_centre_id" in fields and payload.research_centre_id is not None:
            rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == payload.research_centre_id))
            if rc is None:
                raise PhdNotFoundError(f"Research Centre '{payload.research_centre_id}' not found.")
            if payload.research_centre_id != sup.research_centre_id and not rc.is_active:
                raise PhdValidationError(
                    f"Research Centre '{rc.name}' is inactive and cannot be newly assigned."
                )

        effective_name = payload.full_name if "full_name" in fields and payload.full_name is not None else sup.full_name
        effective_code = payload.employee_or_faculty_code if "employee_or_faculty_code" in fields else sup.employee_or_faculty_code
        effective_email = (str(payload.email) if payload.email else None) if "email" in fields else sup.email
        effective_phone = payload.phone if "phone" in fields else sup.phone
        effective_dob = payload.date_of_birth if "date_of_birth" in fields else sup.date_of_birth
        effective_sup = (
            payload.date_of_superannuation if "date_of_superannuation" in fields else sup.date_of_superannuation
        )
        if effective_dob is not None and effective_sup is not None and effective_sup <= effective_dob:
            raise PhdValidationError("Date of superannuation must be after date of birth.")

        cls._assert_no_duplicate_supervisor(
            db,
            full_name=effective_name,
            employee_code=effective_code,
            email=effective_email,
            phone=effective_phone,
            date_of_birth=effective_dob,
            exclude_supervisor_id=sup.id,
        )

        prev_centre_id = sup.research_centre_id
        prev_dob = sup.date_of_birth
        prev_calc = sup.calculated_superannuation_date
        prev_effective = sup.effective_superannuation_date or sup.date_of_superannuation

        if "full_name" in fields and payload.full_name is not None:
            sup.full_name = payload.full_name
        if "faculty_category" in fields and payload.faculty_category is not None:
            sup.faculty_category = payload.faculty_category
        if "designation" in fields:
            sup.designation = payload.designation
        if "employee_or_faculty_code" in fields:
            sup.employee_or_faculty_code = payload.employee_or_faculty_code
        if "date_of_birth" in fields:
            sup.date_of_birth = payload.date_of_birth
        if "email" in fields:
            sup.email = str(payload.email) if payload.email else None
        if "phone" in fields:
            sup.phone = payload.phone
        if "subject_id" in fields or "subject_ids" in fields:
            sync_supervisor_subjects(
                db,
                sup,
                subject_id_provided=("subject_id" in fields),
                subject_id_val=payload.subject_id,
                subject_ids_provided=("subject_ids" in fields),
                subject_ids_val=payload.subject_ids,
                actor_user_id=actor.user_id,
            )
        if "campus_or_college" in fields:
            sup.campus_or_college = payload.campus_or_college
        if "research_centre_id" in fields:
            sup.research_centre_id = payload.research_centre_id
        if "affiliation_name" in fields:
            sup.affiliation_name = payload.affiliation_name
        if "academic_qualifications" in fields:
            sup.academic_qualifications = payload.academic_qualifications
        if "research_expertise" in fields:
            sup.research_expertise = payload.research_expertise
        if "research_interests" in fields:
            sup.research_interests = payload.research_interests
        if "photo_url" in fields:
            sup.photo_url = payload.photo_url
        if "is_active" in fields and payload.is_active is not None:
            sup.is_active = payload.is_active

        # Superannuation 62-year policy & override governance
        new_calc = calculate_superannuation_date(sup.date_of_birth)
        sup.calculated_superannuation_date = new_calc
        now_ts = now_ist()
        from app.modules.anveshan.models import AnveshanSuperannuationOverrideHistory

        if "clear_superannuation_override" in fields and payload.clear_superannuation_override:
            sup.is_superannuation_overridden = False
            sup.superannuation_override_reason = None
            sup.superannuation_override_by_user_id = None
            sup.superannuation_override_at = None
            sup.superannuation_review_required = is_dob_review_flagged(sup.date_of_birth)
            sup.effective_superannuation_date = new_calc
            sup.date_of_superannuation = new_calc
            if new_calc is not None:
                db.add(
                    AnveshanSuperannuationOverrideHistory(
                        supervisor_id=sup.id,
                        event_type="OVERRIDE_CLEARED",
                        previous_dob=prev_dob,
                        new_dob=sup.date_of_birth,
                        previous_calculated_date=prev_calc,
                        new_calculated_date=new_calc,
                        previous_effective_date=prev_effective,
                        new_effective_date=new_calc,
                        reason=payload.superannuation_override_reason
                        or "Manual superannuation override cleared; restored 62-year calculated date",
                        changed_by_user_id=actor.user_id,
                    )
                )
        elif "date_of_superannuation" in fields:
            manual_sup = payload.date_of_superannuation
            if manual_sup is None:
                sup.is_superannuation_overridden = False
                sup.superannuation_override_reason = None
                sup.superannuation_override_by_user_id = None
                sup.superannuation_override_at = None
                sup.superannuation_review_required = is_dob_review_flagged(sup.date_of_birth)
                sup.effective_superannuation_date = new_calc
                sup.date_of_superannuation = new_calc
            elif new_calc is not None and manual_sup == new_calc:
                sup.is_superannuation_overridden = False
                sup.superannuation_override_reason = None
                sup.superannuation_override_by_user_id = None
                sup.superannuation_override_at = None
                sup.superannuation_review_required = is_dob_review_flagged(sup.date_of_birth)
                sup.effective_superannuation_date = new_calc
                sup.date_of_superannuation = new_calc
            else:
                reason = payload.superannuation_override_reason or "Institutional superannuation override updated"
                sup.is_superannuation_overridden = True
                sup.superannuation_override_reason = reason
                sup.superannuation_override_by_user_id = actor.user_id
                sup.superannuation_override_at = now_ts
                sup.superannuation_review_required = False
                sup.effective_superannuation_date = manual_sup
                sup.date_of_superannuation = manual_sup
                db.add(
                    AnveshanSuperannuationOverrideHistory(
                        supervisor_id=sup.id,
                        event_type="MANUAL_OVERRIDE",
                        previous_dob=prev_dob,
                        new_dob=sup.date_of_birth,
                        previous_calculated_date=prev_calc,
                        new_calculated_date=new_calc,
                        previous_effective_date=prev_effective,
                        new_effective_date=manual_sup,
                        reason=reason,
                        changed_by_user_id=actor.user_id,
                    )
                )
        elif "date_of_birth" in fields and prev_dob != sup.date_of_birth:
            if sup.is_superannuation_overridden:
                # Preserve existing override but flag for Manager review when DOB changed
                sup.superannuation_review_required = True
                if (sup.effective_superannuation_date or sup.date_of_superannuation) is not None:
                    eff_keep = sup.effective_superannuation_date or sup.date_of_superannuation
                    db.add(
                        AnveshanSuperannuationOverrideHistory(
                            supervisor_id=sup.id,
                            event_type="DOB_CHANGED_REVIEW",
                            previous_dob=prev_dob,
                            new_dob=sup.date_of_birth,
                            previous_calculated_date=prev_calc,
                            new_calculated_date=new_calc,
                            previous_effective_date=prev_effective,
                            new_effective_date=eff_keep,
                            reason=(
                                "Date of birth updated while manual superannuation override active; "
                                "flagged for Manager review."
                            ),
                            changed_by_user_id=actor.user_id,
                        )
                    )
            else:
                sup.effective_superannuation_date = new_calc
                sup.date_of_superannuation = new_calc
                sup.superannuation_review_required = is_dob_review_flagged(sup.date_of_birth)
                if new_calc is not None:
                    db.add(
                        AnveshanSuperannuationOverrideHistory(
                            supervisor_id=sup.id,
                            event_type="CALCULATED",
                            previous_dob=prev_dob,
                            new_dob=sup.date_of_birth,
                            previous_calculated_date=prev_calc,
                            new_calculated_date=new_calc,
                            previous_effective_date=prev_effective,
                            new_effective_date=new_calc,
                            reason="Recalculated at age 62 after Date of Birth update",
                            changed_by_user_id=actor.user_id,
                        )
                    )

        audit_details: Dict[str, Any] = {"updated_fields": sorted(fields)}
        if "research_centre_id" in fields and prev_centre_id != sup.research_centre_id:
            audit_details["previous_research_centre_id"] = str(prev_centre_id) if prev_centre_id else None
            audit_details["new_research_centre_id"] = (
                str(sup.research_centre_id) if sup.research_centre_id else None
            )

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="SUPERVISOR_UPDATED",
            entity_name="sama_phd_supervisors",
            entity_id=sup.id,
            actor_user_id=actor.user_id,
            details=audit_details,
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Supervisor update conflicts with an existing code or constraint.",
                code="PHD_DUPLICATE_SUPERVISOR_CODE",
            ) from exc
        db.refresh(sup)
        return sup


class PhdCandidateService:
    """Service orchestrating internal Ph.D. candidate dossiers, snapshots, stage history, and edits."""

    @staticmethod
    def _generate_case_code() -> str:
        year = now_ist().year
        return f"PHD-{year}-{uuid.uuid4().hex[:8].upper()}"

    @staticmethod
    def _resolve_research_centre_snapshot(
        db: Session,
        centre_id: Optional[uuid.UUID],
        fallback_name: Optional[str],
    ) -> Tuple[Optional[uuid.UUID], str]:
        if centre_id is not None:
            rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == centre_id))
            if rc is None:
                raise PhdNotFoundError(f"Research Centre '{centre_id}' not found.")
            if not rc.is_active:
                raise PhdValidationError(
                    f"Research Centre '{rc.name}' is inactive and cannot be newly assigned."
                )
            return rc.id, rc.name
        if not fallback_name:
            raise PhdValidationError("Research Centre name is required when no registry centre ID is selected.")
        return None, fallback_name

    @staticmethod
    def _resolve_supervisor_snapshot(
        db: Session,
        supervisor_id: Optional[uuid.UUID],
        fallback_name: Optional[str],
        fallback_email: Optional[str],
        fallback_designation: Optional[str],
        *,
        required_subject_id: Optional[uuid.UUID] = None,
    ) -> Tuple[Optional[uuid.UUID], str, Optional[str], Optional[str]]:
        if supervisor_id is not None:
            sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
            if sup is None:
                raise PhdNotFoundError(f"Supervisor '{supervisor_id}' not found.")
            if not sup.is_active:
                raise PhdValidationError(
                    f"Supervisor '{sup.full_name}' is inactive and cannot be newly assigned."
                )
            if required_subject_id is not None:
                eligible_subject_ids = get_supervisor_active_subject_ids(db, sup)
                if required_subject_id not in eligible_subject_ids:
                    raise PhdValidationError(
                        f"Supervisor '{sup.full_name}' is not assigned to the scholar's subject. "
                        "Add the subject to the supervisor's eligible subjects before assigning."
                    )
            return sup.id, sup.full_name, sup.email or fallback_email, sup.designation or fallback_designation
        if not fallback_name:
            raise PhdValidationError("Supervisor name is required when no registry supervisor ID is selected.")
        return None, fallback_name, fallback_email, fallback_designation

    @classmethod
    def create_candidate(
        cls,
        db: Session,
        payload: PhdCandidateCreate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> Tuple[PhdCandidate, PhdRoutingSnapshot]:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can register Ph.D. candidates.")

        dup_reg = db.scalar(
            select(PhdCandidate.id).where(
                func.lower(func.trim(PhdCandidate.registration_number))
                == _norm_str(payload.registration_number)
            )
        )
        if dup_reg is not None:
            raise PhdConflictError(
                f"Ph.D. candidate with registration number '{payload.registration_number}' already exists.",
                code="PHD_DUPLICATE_REGISTRATION_NUMBER",
            )

        # Validate Subject via P1-E neutral routing gate (active subject + policy-neutral AD check)
        routing, _routing_warning = PhdRoutingAdapter.check_onboarding_routing(db, payload.subject_id)

        rc_id, rc_name = cls._resolve_research_centre_snapshot(
            db, payload.research_centre_id, payload.research_centre_name_snapshot
        )
        sup_id, sup_name, sup_email, sup_desig = cls._resolve_supervisor_snapshot(
            db,
            payload.supervisor_id,
            payload.supervisor_name_snapshot,
            str(payload.supervisor_email_snapshot) if payload.supervisor_email_snapshot else None,
            payload.supervisor_designation_snapshot,
            required_subject_id=routing.subject_id,
        )

        case_code = cls._generate_case_code()
        candidate = PhdCandidate(
            case_code=case_code,
            registration_number=payload.registration_number,
            enrollment_number=payload.enrollment_number,
            candidate_name=payload.candidate_name,
            candidate_email=str(payload.candidate_email),
            candidate_phone=payload.candidate_phone,
            subject_id=routing.subject_id,
            subject_name_snapshot=routing.subject_name,
            subject_cluster_id_snapshot=routing.cluster_id,
            research_centre_id=rc_id,
            research_centre_name_snapshot=rc_name,
            supervisor_id=sup_id,
            supervisor_name_snapshot=sup_name,
            supervisor_email_snapshot=sup_email,
            supervisor_designation_snapshot=sup_desig,
            co_supervisor_name=payload.co_supervisor_name,
            admission_batch=payload.admission_batch,
            admission_date=payload.admission_date,
            research_mode=payload.research_mode.value,
            thesis_title=payload.thesis_title,
            workflow_stage=PhdWorkflowStage.QC_DRAFT.value,
            step1_status=PhdStep1Status.NOT_SUBMITTED.value,
            step2_status=PhdStep2Status.NOT_STARTED.value,
            is_cancelled=False,
            version=1,
            created_by_user_id=actor.user_id,
        )
        db.add(candidate)
        db.flush()

        if candidate.supervisor_id is not None:
            from app.modules.anveshan.services.scholar_service import (
                sync_candidate_supervision_history,
            )

            sync_candidate_supervision_history(
                db,
                candidate,
                previous_supervisor_id=None,
                new_supervisor_id=candidate.supervisor_id,
                actor_user_id=actor.user_id,
                reason="Initial supervisor assignment at Ph.D. candidate registration",
                assigned_date=candidate.admission_date,
            )

        history = PhdCandidateStageHistory(
            candidate_id=candidate.id,
            event_category=PhdStageEventCategory.ADMINISTRATIVE_LOG.value,
            step_domain=PhdStepDomain.ONBOARDING.value,
            from_stage=None,
            to_stage=PhdWorkflowStage.QC_DRAFT.value,
            action_name="CANDIDATE_CREATED",
            actor_user_id=actor.user_id,
            actor_authority_id=actor.authority_id,
            actor_role_snapshot=actor.actor_role,
            actor_name_snapshot=actor.display_name,
            remarks="Internal Ph.D. candidate dossier registered in QC_DRAFT.",
            metadata_json={
                "case_code": candidate.case_code,
                "registration_number": candidate.registration_number,
                "subject_id": str(candidate.subject_id),
                "cluster_id": str(routing.cluster_id) if routing.cluster_id else None,
            },
        )
        db.add(history)

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="CANDIDATE_CREATED",
            entity_name="sama_phd_candidates",
            entity_id=candidate.id,
            actor_user_id=actor.user_id,
            details={
                "case_code": candidate.case_code,
                "registration_number": candidate.registration_number,
                "subject_id": str(candidate.subject_id),
                "workflow_stage": candidate.workflow_stage,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )

        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                f"Ph.D. candidate registration number '{payload.registration_number}' or case code conflicted.",
                code="PHD_DUPLICATE_REGISTRATION_NUMBER",
            ) from exc

        db.refresh(candidate)
        return candidate, routing

    @staticmethod
    def list_candidates(
        db: Session,
        actor: PhdActorContext,
        *,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        workflow_stage: Optional[PhdWorkflowStage] = None,
        step1_status: Optional[PhdStep1Status] = None,
        step2_status: Optional[PhdStep2Status] = None,
        subject_id: Optional[uuid.UUID] = None,
        cluster_id: Optional[uuid.UUID] = None,
        admission_batch: Optional[str] = None,
    ) -> Tuple[List[Tuple[PhdCandidate, Optional[PhdRoutingSnapshot]]], int]:
        if actor.is_assistant_dean and not actor.assigned_cluster_ids:
            return [], 0

        stmt = (
            select(PhdCandidate)
            .join(Subject, PhdCandidate.subject_id == Subject.id)
            .options(
                joinedload(PhdCandidate.subject)
                .joinedload(Subject.cluster)
                .joinedload(SubjectCluster.assistant_dean)
                .joinedload(NivaranAuthority.user)
            )
        )
        count_stmt = select(func.count(PhdCandidate.id)).join(Subject, PhdCandidate.subject_id == Subject.id)

        if actor.is_assistant_dean:
            stmt = stmt.join(SubjectCluster, Subject.subject_cluster_id == SubjectCluster.id).where(
                SubjectCluster.id.in_(actor.assigned_cluster_ids),
                SubjectCluster.is_active.is_(True),
            )
            count_stmt = count_stmt.join(
                SubjectCluster, Subject.subject_cluster_id == SubjectCluster.id
            ).where(
                SubjectCluster.id.in_(actor.assigned_cluster_ids),
                SubjectCluster.is_active.is_(True),
            )

        if search and search.strip():
            pat = f"%{search.strip()}%"
            cond = or_(
                PhdCandidate.case_code.ilike(pat),
                PhdCandidate.registration_number.ilike(pat),
                PhdCandidate.enrollment_number.ilike(pat),
                PhdCandidate.candidate_name.ilike(pat),
                PhdCandidate.candidate_email.ilike(pat),
                PhdCandidate.supervisor_name_snapshot.ilike(pat),
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        if workflow_stage is not None:
            stmt = stmt.where(PhdCandidate.workflow_stage == workflow_stage.value)
            count_stmt = count_stmt.where(PhdCandidate.workflow_stage == workflow_stage.value)
        if step1_status is not None:
            stmt = stmt.where(PhdCandidate.step1_status == step1_status.value)
            count_stmt = count_stmt.where(PhdCandidate.step1_status == step1_status.value)
        if step2_status is not None:
            stmt = stmt.where(PhdCandidate.step2_status == step2_status.value)
            count_stmt = count_stmt.where(PhdCandidate.step2_status == step2_status.value)
        if subject_id is not None:
            stmt = stmt.where(PhdCandidate.subject_id == subject_id)
            count_stmt = count_stmt.where(PhdCandidate.subject_id == subject_id)
        if cluster_id is not None:
            stmt = stmt.where(Subject.subject_cluster_id == cluster_id)
            count_stmt = count_stmt.where(Subject.subject_cluster_id == cluster_id)
        if admission_batch and admission_batch.strip():
            stmt = stmt.where(PhdCandidate.admission_batch == admission_batch.strip())
            count_stmt = count_stmt.where(PhdCandidate.admission_batch == admission_batch.strip())

        total = int(db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        rows = list(
            db.scalars(
                stmt.order_by(PhdCandidate.created_at.desc()).offset(offset).limit(page_size)
            )
            .unique()
            .all()
        )

        # Build live routing snapshot directly from eager-loaded Subject graph (zero N+1 queries)
        enriched: List[Tuple[PhdCandidate, Optional[PhdRoutingSnapshot]]] = []
        routing_cache: Dict[uuid.UUID, PhdRoutingSnapshot] = {}
        for cand in rows:
            snap = routing_cache.get(cand.subject_id)
            if snap is None:
                if getattr(cand, "subject", None) is not None:
                    snap = PhdRoutingAdapter.build_snapshot_from_subject(cand.subject)
                else:
                    snap = PhdRoutingAdapter.resolve_subject_routing(db, cand.subject_id)
                routing_cache[cand.subject_id] = snap
            enriched.append((cand, snap))

        return enriched, total

    @staticmethod
    def get_candidate_detail(
        db: Session,
        candidate_id: uuid.UUID,
        actor: PhdActorContext,
    ) -> Tuple[PhdCandidate, PhdRoutingSnapshot]:
        candidate = db.scalar(
            select(PhdCandidate)
            .options(
                selectinload(PhdCandidate.stage_history),
                selectinload(PhdCandidate.documents),
            )
            .where(PhdCandidate.id == candidate_id)
        )
        if candidate is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        assert_candidate_scope(actor, candidate, db)
        routing = PhdRoutingAdapter.resolve_subject_routing(db, candidate.subject_id)
        return candidate, routing

    @classmethod
    def update_candidate_metadata(
        cls,
        db: Session,
        candidate_id: uuid.UUID,
        payload: PhdCandidateUpdate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> Tuple[PhdCandidate, PhdRoutingSnapshot]:
        if not actor.is_manager:
            raise PhdPermissionError("Only SAMIKSHA Ph.D. Managers can edit candidate dossier metadata.")

        candidate = db.scalar(
            select(PhdCandidate)
            .where(PhdCandidate.id == candidate_id)
            .with_for_update()
        )
        if candidate is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        if candidate.version != payload.expected_version:
            raise PhdConflictError(
                (
                    f"Version mismatch: expected version {payload.expected_version}, "
                    f"but current candidate dossier version is {candidate.version}."
                ),
                code="PHD_VERSION_CONFLICT",
            )

        mutable_fields = payload.model_fields_set - {"expected_version", "edit_reason"}
        if not mutable_fields:
            raise PhdValidationError("No mutable metadata fields were provided in the update request.")

        stage = candidate.workflow_stage
        allowed_groups = STAGE_EDITABLE_GROUPS.get(stage, set())
        if not allowed_groups:
            raise PhdStageGuardError(
                f"Candidate register metadata cannot be modified directly in terminal stage '{stage}'."
            )

        # Classify submitted fields into groups G2-G6
        touched_groups: Set[str] = set()
        if mutable_fields & GROUP_G2_REGISTRATION:
            touched_groups.add("G2")
        if mutable_fields & GROUP_G3_ACADEMIC:
            touched_groups.add("G3")
        if mutable_fields & GROUP_G4_THESIS:
            touched_groups.add("G4")
        if mutable_fields & GROUP_G5_CONTACT:
            touched_groups.add("G5")
        if mutable_fields & GROUP_G6_SUBJECT:
            touched_groups.add("G6")

        disallowed = touched_groups - allowed_groups
        if disallowed:
            raise PhdStageGuardError(
                f"Field group(s) {sorted(disallowed)} cannot be edited directly in stage '{stage}'."
            )

        effective_reason = (payload.edit_reason or "").strip() or "Manual register update"

        previous_values: Dict[str, Any] = {}
        new_values: Dict[str, Any] = {}

        # Registration uniqueness check if G2 edits registration_number
        if "registration_number" in mutable_fields and payload.registration_number is not None:
            if _norm_str(payload.registration_number) != _norm_str(candidate.registration_number):
                dup_reg = db.scalar(
                    select(PhdCandidate.id).where(
                        PhdCandidate.id != candidate.id,
                        func.lower(func.trim(PhdCandidate.registration_number))
                        == _norm_str(payload.registration_number),
                    )
                )
                if dup_reg is not None:
                    raise PhdConflictError(
                        f"Registration number '{payload.registration_number}' is already assigned to another candidate.",
                        code="PHD_DUPLICATE_REGISTRATION_NUMBER",
                    )

        # Handle subject_id reassignment (pre-dispatch stages: QC_DRAFT..VC_APPROVED; P1-E routing check applies)
        if "subject_id" in mutable_fields and payload.subject_id is not None:
            if payload.subject_id != candidate.subject_id:
                new_routing, _ = PhdRoutingAdapter.check_onboarding_routing(db, payload.subject_id)
                previous_values["subject_id"] = str(candidate.subject_id)
                previous_values["subject_name_snapshot"] = candidate.subject_name_snapshot
                previous_values["subject_cluster_id_snapshot"] = (
                    str(candidate.subject_cluster_id_snapshot) if candidate.subject_cluster_id_snapshot else None
                )
                candidate.subject_id = new_routing.subject_id
                candidate.subject_name_snapshot = new_routing.subject_name
                candidate.subject_cluster_id_snapshot = new_routing.cluster_id
                new_values["subject_id"] = str(new_routing.subject_id)
                new_values["subject_name_snapshot"] = new_routing.subject_name
                new_values["subject_cluster_id_snapshot"] = (
                    str(new_routing.cluster_id) if new_routing.cluster_id else None
                )

        # Handle Research Centre placement changes (G3)
        if "research_centre_id" in mutable_fields or "research_centre_name_snapshot" in mutable_fields:
            target_rc_id = (
                payload.research_centre_id
                if "research_centre_id" in mutable_fields
                else candidate.research_centre_id
            )
            target_rc_name = (
                payload.research_centre_name_snapshot
                if "research_centre_name_snapshot" in mutable_fields
                else candidate.research_centre_name_snapshot
            )
            resolved_rc_id, resolved_rc_name = cls._resolve_research_centre_snapshot(
                db, target_rc_id, target_rc_name
            )
            previous_values["research_centre_id"] = _serialize_val(candidate.research_centre_id)
            previous_values["research_centre_name_snapshot"] = candidate.research_centre_name_snapshot
            candidate.research_centre_id = resolved_rc_id
            candidate.research_centre_name_snapshot = resolved_rc_name
            new_values["research_centre_id"] = _serialize_val(resolved_rc_id)
            new_values["research_centre_name_snapshot"] = resolved_rc_name

        # Handle Supervisor placement changes (G3)
        supervisor_keys = {
            "supervisor_id",
            "supervisor_name_snapshot",
            "supervisor_email_snapshot",
            "supervisor_designation_snapshot",
        }
        if mutable_fields & supervisor_keys:
            target_sup_id = (
                payload.supervisor_id if "supervisor_id" in mutable_fields else candidate.supervisor_id
            )
            target_sup_name = (
                payload.supervisor_name_snapshot
                if "supervisor_name_snapshot" in mutable_fields
                else candidate.supervisor_name_snapshot
            )
            target_sup_email = (
                str(payload.supervisor_email_snapshot)
                if "supervisor_email_snapshot" in mutable_fields and payload.supervisor_email_snapshot
                else (None if "supervisor_email_snapshot" in mutable_fields else candidate.supervisor_email_snapshot)
            )
            target_sup_desig = (
                payload.supervisor_designation_snapshot
                if "supervisor_designation_snapshot" in mutable_fields
                else candidate.supervisor_designation_snapshot
            )
            check_subject_compat = (
                target_sup_id is not None
                and (
                    target_sup_id != candidate.supervisor_id
                    or "subject_id" in previous_values
                )
            )
            s_id, s_name, s_email, s_desig = cls._resolve_supervisor_snapshot(
                db,
                target_sup_id,
                target_sup_name,
                target_sup_email,
                target_sup_desig,
                required_subject_id=candidate.subject_id if check_subject_compat else None,
            )
            previous_supervisor_uuid = candidate.supervisor_id
            previous_values["supervisor_id"] = _serialize_val(candidate.supervisor_id)
            previous_values["supervisor_name_snapshot"] = candidate.supervisor_name_snapshot
            candidate.supervisor_id = s_id
            candidate.supervisor_name_snapshot = s_name
            candidate.supervisor_email_snapshot = s_email
            candidate.supervisor_designation_snapshot = s_desig
            new_values["supervisor_id"] = _serialize_val(s_id)
            new_values["supervisor_name_snapshot"] = s_name

            if previous_supervisor_uuid != s_id:
                from app.modules.anveshan.services.scholar_service import (
                    sync_candidate_supervision_history,
                )

                sync_candidate_supervision_history(
                    db,
                    candidate,
                    previous_supervisor_id=previous_supervisor_uuid,
                    new_supervisor_id=s_id,
                    actor_user_id=actor.user_id,
                    reason=effective_reason,
                )

        # Direct scalar attributes in G1 / G2 / G3 (co_supervisor) / G4
        direct_scalar_fields = (
            mutable_fields
            - {"subject_id", "research_centre_id", "research_centre_name_snapshot"}
            - supervisor_keys
        )
        for field_name in sorted(direct_scalar_fields):
            raw_val = getattr(payload, field_name)
            if field_name == "candidate_email":
                if raw_val is None:
                    raise PhdValidationError("candidate_email cannot be set to null.")
                val = str(raw_val)
            elif field_name == "research_mode":
                if raw_val is None:
                    raise PhdValidationError("research_mode cannot be set to null.")
                val = raw_val.value if hasattr(raw_val, "value") else str(raw_val)
            else:
                val = raw_val
            old_val = getattr(candidate, field_name)
            if old_val != val:
                previous_values[field_name] = _serialize_val(old_val)
                setattr(candidate, field_name, val)
                new_values[field_name] = _serialize_val(val)

        if not previous_values and not new_values:
            raise PhdValidationError("No effective field value changes were detected.")

        candidate.version += 1
        candidate.updated_by_user_id = actor.user_id

        history = PhdCandidateStageHistory(
            candidate_id=candidate.id,
            event_category=PhdStageEventCategory.ADMINISTRATIVE_LOG.value,
            step_domain=PhdStepDomain.ONBOARDING.value,
            from_stage=candidate.workflow_stage,
            to_stage=candidate.workflow_stage,
            action_name="CANDIDATE_METADATA_UPDATED",
            actor_user_id=actor.user_id,
            actor_authority_id=actor.authority_id,
            actor_role_snapshot=actor.actor_role,
            actor_name_snapshot=actor.display_name,
            remarks=effective_reason,
            metadata_json={
                "groups": sorted(touched_groups),
                "previous": previous_values,
                "new": new_values,
                "new_version": candidate.version,
            },
        )
        db.add(history)

        _log_phd_audit(
            db,
            module="SAMA_PHD",
            action="CANDIDATE_METADATA_UPDATED",
            entity_name="sama_phd_candidates",
            entity_id=candidate.id,
            actor_user_id=actor.user_id,
            details={
                "case_code": candidate.case_code,
                "workflow_stage": candidate.workflow_stage,
                "changed_fields": sorted(new_values.keys()),
                "edit_reason": effective_reason,
                "new_version": candidate.version,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )

        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Candidate metadata update violated a uniqueness constraint.",
                code="PHD_CONFLICT",
            ) from exc

        db.refresh(candidate)
        routing = PhdRoutingAdapter.resolve_subject_routing(db, candidate.subject_id)
        return candidate, routing

    @staticmethod
    def reload_relations_for_response(db: Session, candidate: PhdCandidate) -> PhdCandidate:
        """Loads stage_history & documents without repeating scope/routing checks."""
        reloaded = db.scalar(
            select(PhdCandidate)
            .options(
                selectinload(PhdCandidate.stage_history),
                selectinload(PhdCandidate.documents),
            )
            .where(PhdCandidate.id == candidate.id)
        )
        return reloaded or candidate
