"""
ANVESHAN Research Scholars Directory Service (Rig Veda — Research & Knowledge Creation).

Unifies existing applicant/scholar records (`users`, `applicant_profiles`,
`nivaran_student_master_records`) with Ph.D. Process Tracking dossiers
(`sama_phd_candidates`), institutional Supervisors (`sama_phd_supervisors`),
and Research Centres (`sama_phd_research_centres`) without duplicating records
or breaking existing NIVARAN/Admin/SAMIKSHA workflows.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
import math
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.models.role import Role
from app.models.user import User
from app.modules.anveshan.models import (
    ACTIVE_SCHOLAR_STATUSES,
    COMPLETED_SCHOLAR_STATUSES,
    AnveshanPublicProfile,
    AnveshanScholarSupervision,
    ScholarResearchStatus,
)
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
from app.modules.anveshan.schemas import (
    AnveshanResearchCentreDetailOut,
    AnveshanResearchCentreOut,
    AnveshanSupervisorDetailOut,
    AnveshanSupervisorOut,
    AssignScholarSupervisorRequest,
    EndScholarSupervisionRequest,
    ResearchCentreScholarItemOut,
    ResearchCentreScholarMetricsOut,
    ResearchScholarCreateRequest,
    ResearchScholarDetailOut,
    ResearchScholarItemOut,
    ResearchScholarSummaryOut,
    ResearchScholarUpdateRequest,
    SupervisionHistoryItemOut,
    SupervisorScholarItemOut,
    SupervisorScholarMetricsOut,
)
from app.modules.atharva_veda.nivaran.models.enums import GrievanceStatus
from app.modules.atharva_veda.nivaran.models.grievance import Grievance, StudentMasterRecord
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.candidate import PhdCandidate, PhdCandidateStageHistory
from app.modules.sama_veda.phd.models.enums import PhdStageEventCategory, PhdStepDomain
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdConflictError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdRegistryService,
    PhdValidationError,
)
from app.modules.sama_veda.phd.services.superannuation_policy import (
    TERMINAL_SCHOLAR_STATUSES,
    sync_faculty_category,
)


def _norm_reg(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def _to_date(value: Any) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _parse_year(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    cleaned = value.strip()
    if len(cleaned) >= 4 and cleaned[:4].isdigit():
        return int(cleaned[:4])
    return None


def _derive_status_from_candidate(cand: Optional[PhdCandidate]) -> str:
    if cand is None:
        return ScholarResearchStatus.REGISTERED.value
    stage = (cand.workflow_stage or "").upper()
    if cand.is_cancelled or stage == "CANCELLED":
        return ScholarResearchStatus.DISCONTINUED.value
    if stage == "CLOSED":
        return ScholarResearchStatus.COMPLETED.value
    if stage in {
        "THESIS_SUBMITTED_TO_EVALUATION",
        "PANEL_INVITED",
        "EVALUATION_UNDERWAY",
        "VIVA_SCHEDULED",
        "VIVA_COMPLETED",
    }:
        return ScholarResearchStatus.THESIS_SUBMITTED.value
    return ScholarResearchStatus.IN_PROGRESS.value


def _log_anveshan_audit(
    db: Session,
    *,
    action: str,
    entity_name: str,
    entity_id: uuid.UUID,
    actor_user_id: Optional[uuid.UUID],
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    db.add(
        AuditLog(
            id=uuid.uuid4(),
            user_id=actor_user_id,
            action=action,
            module="ANVESHAN",
            entity_name=entity_name,
            entity_id=str(entity_id),
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )


def sync_candidate_supervision_history(
    db: Session,
    candidate: PhdCandidate,
    *,
    previous_supervisor_id: Optional[uuid.UUID],
    new_supervisor_id: Optional[uuid.UUID],
    actor_user_id: Optional[uuid.UUID],
    reason: Optional[str] = None,
    assigned_date: Optional[date] = None,
) -> None:
    """
    Records/transitions supervisor assignment history in `anveshan_scholar_supervisions`
    without ever overwriting prior supervision records.
    """
    if candidate.id is None:
        return

    effective_date = assigned_date or datetime.now(timezone.utc).date()
    ap_id = candidate.applicant_profile_id
    if ap_id is None and candidate.vyasa_user_id is not None:
        ap = db.scalar(
            select(ApplicantProfile).where(ApplicantProfile.user_id == candidate.vyasa_user_id)
        )
        if ap is not None:
            ap_id = ap.id

    existing_rows = list(
        db.scalars(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.phd_candidate_id == candidate.id
            )
        ).all()
    )
    if ap_id is not None:
        ap_rows = list(
            db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.applicant_profile_id == ap_id
                )
            ).all()
        )
        seen_ids = {r.id for r in existing_rows}
        for row in ap_rows:
            if row.id not in seen_ids:
                existing_rows.append(row)

    # Backfill prior candidate supervision if it existed directly on PhdCandidate
    if previous_supervisor_id is not None and not any(
        r.supervisor_id == previous_supervisor_id for r in existing_rows
    ):
        prior_start = (
            candidate.admission_date
            or _to_date(candidate.created_at)
            or effective_date
        )
        if effective_date < prior_start:
            effective_date = prior_start
        is_still_same = new_supervisor_id == previous_supervisor_id
        backfill = AnveshanScholarSupervision(
            id=uuid.uuid4(),
            applicant_profile_id=ap_id,
            phd_candidate_id=candidate.id,
            supervisor_id=previous_supervisor_id,
            is_current=is_still_same,
            assigned_from=prior_start,
            ended_at=None if is_still_same else effective_date,
            change_reason=None if is_still_same else (reason or "Supervisor changed in Ph.D. Process Tracking"),
            assigned_by_user_id=candidate.created_by_user_id or actor_user_id,
            ended_by_user_id=None if is_still_same else actor_user_id,
        )
        db.add(backfill)
        existing_rows.append(backfill)

    if new_supervisor_id == previous_supervisor_id and existing_rows:
        return

    # Close out active supervision rows pointing to a different supervisor
    for row in existing_rows:
        if row.phd_candidate_id is None:
            row.phd_candidate_id = candidate.id
        if ap_id is not None and row.applicant_profile_id is None:
            row.applicant_profile_id = ap_id
        if (
            row.is_current
            and row.supervision_role == "SUPERVISOR"
            and row.supervisor_id != new_supervisor_id
        ):
            row.is_current = False
            row.ended_at = max(effective_date, row.assigned_from)
            row.ended_by_user_id = actor_user_id
            if reason:
                row.change_reason = reason
            elif not row.change_reason:
                row.change_reason = "Supervisor reassigned"

    if new_supervisor_id is not None:
        already_current = any(
            r.is_current
            and r.supervision_role == "SUPERVISOR"
            and r.supervisor_id == new_supervisor_id
            for r in existing_rows
        )
        if not already_current:
            db.add(
                AnveshanScholarSupervision(
                    id=uuid.uuid4(),
                    applicant_profile_id=ap_id,
                    phd_candidate_id=candidate.id,
                    supervisor_id=new_supervisor_id,
                    supervision_role="SUPERVISOR",
                    is_current=True,
                    assigned_from=effective_date,
                    change_reason=reason or "Supervisor assigned",
                    assigned_by_user_id=actor_user_id,
                )
            )
    db.flush()
    if previous_supervisor_id and previous_supervisor_id != new_supervisor_id:
        sync_faculty_category(
            db,
            previous_supervisor_id,
            promote_if_active=False,
            demote_if_zero=True,
            actor_user_id=actor_user_id,
            reason=reason or "Ph.D. candidate supervisor changed",
        )
    if new_supervisor_id is not None:
        sync_faculty_category(
            db,
            new_supervisor_id,
            promote_if_active=True,
            demote_if_zero=False,
            actor_user_id=actor_user_id,
            reason=reason or "Ph.D. candidate supervisor assigned",
        )


def _classify_scholar_eligibility(
    user: Optional[User],
    ap: Optional[ApplicantProfile],
    cand: Optional[PhdCandidate],
) -> str:
    """
    Implements the institutional Research Scholar counting policy (DEF-05):
    - INCLUDED: valid ApplicantProfile (user-linked or manual) or formally recognized active PhdCandidate.
    - CLOSED: unlinked PhdCandidate in CLOSED workflow stage.
    - PENDING_INCOMPLETE: bare applicant Users without ApplicantProfile/PhdCandidate,
      or unlinked PhdCandidates in QC_DRAFT/CANCELLED stage or missing registration number.
    """
    if ap is not None:
        return "INCLUDED"
    if cand is not None:
        stage = (cand.workflow_stage or "").upper()
        if stage == "CLOSED":
            return "CLOSED"
        if (
            cand.is_cancelled
            or stage in {"QC_DRAFT", "CANCELLED"}
            or not (cand.registration_number or "").strip()
        ):
            return "PENDING_INCOMPLETE"
        return "INCLUDED"
    return "PENDING_INCOMPLETE"


@dataclass
class _ScholarRecordBundle:
    item: ResearchScholarItemOut
    user: Optional[User]
    profile: Optional[ApplicantProfile]
    candidate: Optional[PhdCandidate]
    student_record: Optional[StudentMasterRecord]
    history: List[SupervisionHistoryItemOut]
    current_supervision_from: Optional[date]
    current_supervisor_email: Optional[str]
    current_supervisor_code: Optional[str]


class AnveshanScholarService:
    """Unified service powering Research Scholars Directory and Supervisor/Centre integrations."""

    @classmethod
    def _build_universe(
        cls,
        db: Session,
        *,
        include_incomplete: bool = False,
    ) -> List[_ScholarRecordBundle]:
        bundles, _ = cls._build_universe_and_stats(db, include_incomplete=include_incomplete)
        return bundles

    @classmethod
    def _build_universe_and_stats(
        cls,
        db: Session,
        *,
        include_incomplete: bool = False,
    ) -> Tuple[List[_ScholarRecordBundle], Dict[str, int]]:
        applicant_users_stmt = (
            select(User)
            .where(
                User.is_deleted.is_(False),
                User.roles.any(func.lower(Role.name) == "applicant"),
            )
        )
        users = [
            u
            for u in db.scalars(applicant_users_stmt).all()
            if (
                not u.is_deleted
                and (
                    "roles" not in u.__dict__
                    or any((getattr(r, "name", "") or "").lower() == "applicant" for r in (u.__dict__.get("roles") or []))
                )
            )
        ]
        profiles = list(db.scalars(select(ApplicantProfile)).all())
        student_records = list(db.scalars(select(StudentMasterRecord)).all())
        candidates = list(db.scalars(select(PhdCandidate)).all())
        supervisors = list(db.scalars(select(PhdSupervisor)).all())
        centres = list(db.scalars(select(PhdResearchCentre)).all())
        subjects = list(db.scalars(select(Subject)).all())
        supervisions = list(db.scalars(select(AnveshanScholarSupervision)).all())
        from app.modules.anveshan.scopus_models import AnveshanScopusProfile

        scopus_profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        scopus_by_ap: Dict[uuid.UUID, AnveshanScopusProfile] = {}
        scopus_by_cand: Dict[uuid.UUID, AnveshanScopusProfile] = {}
        scopus_by_user: Dict[uuid.UUID, AnveshanScopusProfile] = {}
        for sp in scopus_profiles:
            if sp.applicant_profile_id is not None:
                scopus_by_ap[sp.applicant_profile_id] = sp
            if sp.phd_candidate_id is not None:
                scopus_by_cand[sp.phd_candidate_id] = sp
            if sp.user_id is not None:
                scopus_by_user[sp.user_id] = sp

        public_profiles = list(
            db.scalars(
                select(AnveshanPublicProfile).where(AnveshanPublicProfile.target_type == "SCHOLAR")
            ).all()
        )
        pub_by_ap: Dict[uuid.UUID, AnveshanPublicProfile] = {}
        pub_by_cand: Dict[uuid.UUID, AnveshanPublicProfile] = {}
        for pp in public_profiles:
            if pp.target_type != "SCHOLAR":
                continue
            if pp.applicant_profile_id is not None:
                pub_by_ap[pp.applicant_profile_id] = pp
            if pp.phd_candidate_id is not None:
                pub_by_cand[pp.phd_candidate_id] = pp

        profile_by_user: Dict[uuid.UUID, ApplicantProfile] = {
            p.user_id: p for p in profiles if p.user_id is not None
        }
        sup_by_id: Dict[uuid.UUID, PhdSupervisor] = {s.id: s for s in supervisors}
        rc_by_id: Dict[uuid.UUID, PhdResearchCentre] = {c.id: c for c in centres}
        subj_by_id: Dict[uuid.UUID, Subject] = {s.id: s for s in subjects}

        smr_by_user: Dict[uuid.UUID, StudentMasterRecord] = {}
        for rec in sorted(
            student_records,
            key=lambda r: getattr(r, "created_at", None) or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        ):
            if rec.student_vyasa_user_id not in smr_by_user:
                smr_by_user[rec.student_vyasa_user_id] = rec

        cand_by_ap: Dict[uuid.UUID, PhdCandidate] = {}
        cand_by_user: Dict[uuid.UUID, PhdCandidate] = {}
        cand_by_reg: Dict[str, PhdCandidate] = {}
        for c in candidates:
            if c.applicant_profile_id is not None and c.applicant_profile_id not in cand_by_ap:
                cand_by_ap[c.applicant_profile_id] = c
            if c.vyasa_user_id is not None and c.vyasa_user_id not in cand_by_user:
                cand_by_user[c.vyasa_user_id] = c
            reg_k = _norm_reg(c.registration_number)
            if reg_k and reg_k not in cand_by_reg:
                cand_by_reg[reg_k] = c

        supv_by_ap: Dict[uuid.UUID, List[AnveshanScholarSupervision]] = {}
        supv_by_cand: Dict[uuid.UUID, List[AnveshanScholarSupervision]] = {}
        for sv in supervisions:
            if sv.applicant_profile_id is not None:
                supv_by_ap.setdefault(sv.applicant_profile_id, []).append(sv)
            if sv.phd_candidate_id is not None:
                supv_by_cand.setdefault(sv.phd_candidate_id, []).append(sv)

        consumed_cand_ids: Set[uuid.UUID] = set()
        bundles: List[_ScholarRecordBundle] = []

        def _assemble_history(
            ap: Optional[ApplicantProfile],
            cand: Optional[PhdCandidate],
        ) -> Tuple[List[SupervisionHistoryItemOut], Optional[AnveshanScholarSupervision]]:
            rows_map: Dict[uuid.UUID, AnveshanScholarSupervision] = {}
            if ap is not None:
                for row in supv_by_ap.get(ap.id, []):
                    rows_map[row.id] = row
            if cand is not None:
                for row in supv_by_cand.get(cand.id, []):
                    rows_map[row.id] = row

            raw_rows = sorted(
                rows_map.values(),
                key=lambda r: (
                    1 if r.is_current else 0,
                    r.assigned_from or date.min,
                    r.created_at or datetime.min.replace(tzinfo=timezone.utc),
                ),
                reverse=True,
            )

            history_items: List[SupervisionHistoryItemOut] = []
            current_row: Optional[AnveshanScholarSupervision] = None
            for row in raw_rows:
                if row.is_current and row.supervision_role != "CO_SUPERVISOR" and current_row is None:
                    current_row = row
                sup = sup_by_id.get(row.supervisor_id)
                sup_rc = rc_by_id.get(sup.research_centre_id) if sup and sup.research_centre_id else None
                history_items.append(
                    SupervisionHistoryItemOut(
                        id=row.id,
                        supervisor_id=row.supervisor_id,
                        supervisor_name=sup.full_name if sup else "Assigned Supervisor",
                        supervisor_designation=sup.designation if sup else None,
                        supervisor_code=sup.employee_or_faculty_code if sup else None,
                        research_centre_id=sup.research_centre_id if sup else None,
                        research_centre_name=sup_rc.name if sup_rc else None,
                        supervision_role=row.supervision_role,
                        is_current=row.is_current,
                        assigned_from=row.assigned_from,
                        ended_at=row.ended_at,
                        change_reason=row.change_reason,
                        created_at=row.created_at,
                    )
                )

            # Synthesize legacy active supervision from PhdCandidate when backfill row not yet created
            if (
                current_row is None
                and cand is not None
                and cand.supervisor_id is not None
                and not any(h.supervisor_id == cand.supervisor_id for h in history_items)
            ):
                sup = sup_by_id.get(cand.supervisor_id)
                sup_rc = rc_by_id.get(sup.research_centre_id) if sup and sup.research_centre_id else None
                start_dt = cand.admission_date or _to_date(cand.created_at) or date.today()
                history_items.insert(
                    0,
                    SupervisionHistoryItemOut(
                        id=cand.id,
                        supervisor_id=cand.supervisor_id,
                        supervisor_name=sup.full_name if sup else (cand.supervisor_name_snapshot or "Supervisor"),
                        supervisor_designation=sup.designation if sup else cand.supervisor_designation_snapshot,
                        supervisor_code=sup.employee_or_faculty_code if sup else None,
                        research_centre_id=sup.research_centre_id if sup else cand.research_centre_id,
                        research_centre_name=sup_rc.name if sup_rc else cand.research_centre_name_snapshot,
                        supervision_role=None,
                        is_current=True,
                        assigned_from=start_dt,
                        ended_at=None,
                        change_reason="Linked from Ph.D. Process Tracking",
                        created_at=cand.created_at,
                    ),
                )

            return history_items, current_row

        def _build_bundle(
            *,
            user: Optional[User],
            ap: Optional[ApplicantProfile],
            smr: Optional[StudentMasterRecord],
            cand: Optional[PhdCandidate],
        ) -> _ScholarRecordBundle:
            history_items, current_sv = _assemble_history(ap, cand)

            reg_no = (
                (ap.phd_registration_number if ap else None)
                or (cand.registration_number if cand else None)
                or (smr.registration_number_snapshot if smr else None)
            )
            roll_no = (
                (ap.university_roll_number if ap else None)
                or (cand.enrollment_number if cand else None)
                or (smr.enrollment_number_snapshot if smr else None)
            )
            user_full_name = (
                f"{(user.first_name or '').strip()} {(user.last_name or '').strip()}".strip()
                if user is not None
                else ""
            )
            full_name = (
                (ap.manual_full_name if ap and ap.manual_full_name else "")
                or user_full_name
                or (cand.candidate_name if cand else "")
                or (smr.full_name_snapshot if smr else "")
                or "Research Scholar"
            )

            subj_id = (
                (ap.subject_id if ap else None)
                or (cand.subject_id if cand else None)
                or (smr.subject_id if smr else None)
            )
            subj = subj_by_id.get(subj_id) if subj_id else None
            subj_name = (
                (subj.name if subj else None)
                or (ap.subject_name if ap else None)
                or (cand.subject_name_snapshot if cand else None)
            )
            dept = (
                (ap.department if ap else None)
                or (getattr(cand, "anveshan_department", None) if cand else None)
                or subj_name
            )

            rc_id = (ap.research_centre_id if ap else None) or (cand.research_centre_id if cand else None)
            rc = rc_by_id.get(rc_id) if rc_id else None
            rc_name = (rc.name if rc else None) or (cand.research_centre_name_snapshot if cand else None)
            rc_code = rc.centre_code if rc else None

            active_sup_id: Optional[uuid.UUID] = None
            assigned_from: Optional[date] = None
            if current_sv is not None:
                active_sup_id = current_sv.supervisor_id
                assigned_from = current_sv.assigned_from
            elif not history_items and cand is not None and cand.supervisor_id is not None:
                active_sup_id = cand.supervisor_id
                assigned_from = cand.admission_date or _to_date(cand.created_at)
            elif (
                history_items
                and history_items[0].is_current
                and history_items[0].supervision_role != "CO_SUPERVISOR"
            ):
                active_sup_id = history_items[0].supervisor_id
                assigned_from = history_items[0].assigned_from

            sup = sup_by_id.get(active_sup_id) if active_sup_id else None
            sup_name = (sup.full_name if sup else None) or (cand.supervisor_name_snapshot if cand else None)
            sup_desig = (sup.designation if sup else None) or (cand.supervisor_designation_snapshot if cand else None)
            sup_email = (sup.email if sup else None) or (cand.supervisor_email_snapshot if cand else None)
            sup_code = sup.employee_or_faculty_code if sup else None

            campus = (
                (ap.campus_or_college if ap else None)
                or (getattr(cand, "anveshan_campus_or_college", None) if cand else None)
                or (rc.city_or_campus if rc else None)
                or (sup.campus_or_college if sup else None)
            )
            current_co_sv = next(
                (h for h in history_items if h.is_current and h.supervision_role == "CO_SUPERVISOR"),
                None,
            )
            co_sup = (
                (ap.co_supervisor_name if ap else None)
                or (cand.co_supervisor_name if cand else None)
                or (current_co_sv.supervisor_name if current_co_sv else None)
            )

            reg_date = (
                (ap.registration_date if ap else None)
                or (cand.admission_date if cand else None)
                or _to_date(ap.created_at if ap else None)
                or _to_date(user.created_at if user else None)
                or _to_date(cand.created_at if cand else None)
            )
            reg_year = reg_date.year if reg_date else (_parse_year(cand.admission_batch) if cand else None)
            batch_val = (
                ((getattr(ap, "batch", None) or "").strip() or None)
                or (((cand.admission_batch or "").strip() or None) if cand else None)
            )

            research_area = (
                (ap.research_area if ap else None)
                or (getattr(cand, "anveshan_research_area", None) if cand else None)
                or (cand.thesis_title if cand else None)
            )
            research_title = (
                (ap.research_title if ap else None)
                or (cand.thesis_title if cand else None)
                or (getattr(cand, "anveshan_research_area", None) if cand else None)
                or (ap.research_area if ap else None)
            )
            profile_photo_url = ap.profile_photo_url if ap else None
            if ap is not None:
                is_scholar_active = (
                    True if getattr(ap, "is_active", None) is None else bool(ap.is_active)
                )
            elif cand is not None:
                cand_active = getattr(cand, "anveshan_is_active", None)
                is_scholar_active = (
                    False
                    if cand.is_cancelled
                    else (True if cand_active is None else bool(cand_active))
                )
            else:
                is_scholar_active = True

            research_status = (
                (ap.research_status if ap else None)
                or (getattr(cand, "anveshan_research_status", None) if cand else None)
                or _derive_status_from_candidate(cand)
            )
            award_date = (ap.award_or_completion_date if ap else None) or (
                _to_date(cand.closed_at)
                if cand is not None and research_status in COMPLETED_SCHOLAR_STATUSES
                else None
            )

            if user is not None:
                account_status = (
                    "DELETED"
                    if user.is_deleted
                    else ("ACTIVE" if user.is_active and is_scholar_active else "SUSPENDED")
                )
            elif ap is not None and cand is None:
                account_status = "MANUAL" if is_scholar_active else "INACTIVE"
            else:
                account_status = "PHD_TRACKING" if is_scholar_active else "INACTIVE"

            record_source: str = (
                "LINKED"
                if (user is not None and cand is not None)
                else (
                    "PHD_TRACKING"
                    if (user is None and cand is not None)
                    else ("MANUAL" if user is None else "APPLICANT_PROFILE")
                )
            )
            scholar_id = (
                str(user.id)
                if user is not None
                else (str(ap.id) if ap is not None else str(cand.id))  # type: ignore[union-attr]
            )

            matched_scopus = (
                (scopus_by_ap.get(ap.id) if ap is not None else None)
                or (scopus_by_cand.get(cand.id) if cand is not None else None)
                or (scopus_by_user.get(user.id) if user is not None else None)
            )
            matched_public = (
                (pub_by_ap.get(ap.id) if ap is not None else None)
                or (pub_by_cand.get(cand.id) if cand is not None else None)
            )

            item = ResearchScholarItemOut(
                scholar_id=scholar_id,
                user_id=user.id if user else None,
                applicant_profile_id=ap.id if ap else None,
                phd_candidate_id=cand.id if cand else None,
                student_record_id=smr.id if smr else None,
                record_source=record_source,  # type: ignore[arg-type]
                scholar_name=full_name,
                first_name=user.first_name if user else None,
                last_name=user.last_name if user else None,
                registration_number=reg_no,
                university_roll_number=roll_no,
                email=(
                    (ap.manual_email if ap and ap.manual_email else None)
                    or (user.email if user else None)
                    or (cand.candidate_email if cand else None)
                ),
                contact_number=(
                    (ap.manual_contact_number if ap and ap.manual_contact_number else None)
                    or (user.phone if user else None)
                    or (cand.candidate_phone if cand else None)
                    or (smr.mobile_snapshot if smr else None)
                ),
                subject_id=subj_id,
                subject_name=subj_name,
                department=dept,
                research_centre_id=rc_id,
                research_centre_name=rc_name,
                research_centre_code=rc_code,
                campus_or_college=campus,
                supervisor_id=active_sup_id,
                supervisor_name=sup_name,
                supervisor_designation=sup_desig,
                co_supervisor_name=co_sup,
                batch=batch_val,
                registration_date=reg_date,
                registration_year=reg_year,
                research_title=research_title,
                research_area=research_area,
                profile_photo_url=profile_photo_url,
                research_status=research_status,
                award_or_completion_date=award_date,
                is_active=is_scholar_active,
                account_status=account_status,
                phd_case_code=cand.case_code if cand else None,
                phd_workflow_stage=cand.workflow_stage if cand else None,
                research_mode=cand.research_mode if cand else None,
                scopus_verification_status=(
                    matched_scopus.verification_status if matched_scopus is not None else "UNLINKED"
                ),
                verified_scopus_id=matched_scopus.verified_scopus_id if matched_scopus else None,
                pending_review_scopus_id=(
                    matched_scopus.pending_review_scopus_id if matched_scopus else None
                ),
                is_public_visible=bool(matched_public.is_public_visible) if matched_public else False,
                public_slug=matched_public.public_slug if matched_public else None,
            )
            return _ScholarRecordBundle(
                item=item,
                user=user,
                profile=ap,
                candidate=cand,
                student_record=smr,
                history=history_items,
                current_supervision_from=assigned_from,
                current_supervisor_email=sup_email,
                current_supervisor_code=sup_code,
            )

        pending_incomplete_records = 0
        excluded_closed_phd_candidates = 0

        def _maybe_append_bundle(
            *,
            user: Optional[User],
            ap: Optional[ApplicantProfile],
            smr: Optional[StudentMasterRecord],
            cand: Optional[PhdCandidate],
        ) -> None:
            nonlocal pending_incomplete_records, excluded_closed_phd_candidates
            eligibility = _classify_scholar_eligibility(user, ap, cand)
            if eligibility == "CLOSED":
                excluded_closed_phd_candidates += 1
            elif eligibility == "PENDING_INCOMPLETE":
                pending_incomplete_records += 1
            if include_incomplete or eligibility == "INCLUDED":
                bundles.append(_build_bundle(user=user, ap=ap, smr=smr, cand=cand))

        consumed_ap_ids: Set[uuid.UUID] = set()
        for user in users:
            ap = profile_by_user.get(user.id)
            if ap is not None:
                consumed_ap_ids.add(ap.id)
            smr = smr_by_user.get(user.id)
            matched_cand: Optional[PhdCandidate] = None
            if ap is not None and ap.id in cand_by_ap:
                matched_cand = cand_by_ap[ap.id]
            elif user.id in cand_by_user:
                matched_cand = cand_by_user[user.id]
            else:
                reg_key = _norm_reg(
                    (ap.phd_registration_number if ap else None)
                    or (smr.registration_number_snapshot if smr else None)
                )
                if reg_key and reg_key in cand_by_reg:
                    matched_cand = cand_by_reg[reg_key]

            if matched_cand is not None:
                consumed_cand_ids.add(matched_cand.id)

            _maybe_append_bundle(user=user, ap=ap, smr=smr, cand=matched_cand)

        # Manual or decoupled Research Scholars without a mandatory User login
        for ap in profiles:
            if ap.id in consumed_ap_ids:
                continue
            matched_cand = cand_by_ap.get(ap.id)
            if matched_cand is None and ap.phd_registration_number:
                matched_cand = cand_by_reg.get(_norm_reg(ap.phd_registration_number))
            if matched_cand is not None:
                consumed_cand_ids.add(matched_cand.id)
            _maybe_append_bundle(user=None, ap=ap, smr=None, cand=matched_cand)

        for cand in candidates:
            if cand.id in consumed_cand_ids:
                continue
            _maybe_append_bundle(user=None, ap=None, smr=None, cand=cand)

        bundles.sort(
            key=lambda b: (
                b.item.registration_date or date.min,
                b.item.scholar_name.lower(),
            ),
            reverse=True,
        )
        active_scholars = sum(
            1
            for b in bundles
            if b.item.is_active and b.item.account_status not in {"DELETED", "SUSPENDED", "INACTIVE"}
        )
        stats = {
            "total_research_scholars": len(bundles),
            "active_research_scholars": active_scholars,
            "inactive_research_scholars": max(0, len(bundles) - active_scholars),
            "pending_incomplete_records": pending_incomplete_records,
            "excluded_closed_phd_candidates": excluded_closed_phd_candidates,
        }
        return bundles, stats

    @classmethod
    def list_scholars(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        subject_id: Optional[uuid.UUID] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        campus: Optional[str] = None,
        supervisor_id: Optional[uuid.UUID] = None,
        research_status: Optional[str] = None,
        registration_year: Optional[int] = None,
        include_incomplete: bool = False,
        page: int = 1,
        page_size: int = 15,
    ) -> Dict[str, Any]:
        bundles, stats = cls._build_universe_and_stats(db, include_incomplete=include_incomplete)
        all_items = [b.item for b in bundles]

        summary = ResearchScholarSummaryOut(
            total_scholars=len(all_items),
            active_research_scholars=stats["active_research_scholars"],
            inactive_research_scholars=stats["inactive_research_scholars"],
            pending_incomplete_records=stats["pending_incomplete_records"],
            excluded_closed_phd_candidates=stats["excluded_closed_phd_candidates"],
            currently_registered=sum(1 for it in all_items if it.research_status in ACTIVE_SCHOLAR_STATUSES),
            completed_awarded=sum(1 for it in all_items if it.research_status in COMPLETED_SCHOLAR_STATUSES),
            with_supervisor=sum(1 for it in all_items if it.supervisor_id is not None),
            without_supervisor=sum(1 for it in all_items if it.supervisor_id is None),
            discontinued=sum(
                1 for it in all_items if it.research_status == ScholarResearchStatus.DISCONTINUED.value
            ),
        )
        available_years = sorted(
            {it.registration_year for it in all_items if it.registration_year is not None},
            reverse=True,
        )
        available_campuses = sorted(
            {it.campus_or_college.strip() for it in all_items if it.campus_or_college and it.campus_or_college.strip()}
        )

        filtered = all_items
        if search and search.strip():
            q = search.strip().lower()
            filtered = [
                it
                for it in filtered
                if q in (it.scholar_name or "").lower()
                or q in (it.registration_number or "").lower()
                or q in (it.university_roll_number or "").lower()
                or q in (it.email or "").lower()
                or q in (it.contact_number or "").lower()
                or q in (it.subject_name or "").lower()
                or q in (it.research_centre_name or "").lower()
                or q in (it.supervisor_name or "").lower()
                or q in (it.research_area or "").lower()
            ]
        if subject_id is not None:
            filtered = [it for it in filtered if it.subject_id == subject_id]
        if research_centre_id is not None:
            filtered = [it for it in filtered if it.research_centre_id == research_centre_id]
        if campus and campus.strip():
            needle = campus.strip().lower()
            filtered = [it for it in filtered if needle in (it.campus_or_college or "").lower()]
        if supervisor_id is not None:
            filtered = [it for it in filtered if it.supervisor_id == supervisor_id]
        if research_status and research_status.strip() and research_status.strip().upper() != "ALL":
            rs = research_status.strip().upper()
            if rs == "ACTIVE":
                filtered = [it for it in filtered if it.research_status in ACTIVE_SCHOLAR_STATUSES]
            elif rs == "COMPLETED_OR_AWARDED":
                filtered = [it for it in filtered if it.research_status in COMPLETED_SCHOLAR_STATUSES]
            else:
                filtered = [it for it in filtered if it.research_status == rs]
        if registration_year is not None:
            filtered = [it for it in filtered if it.registration_year == registration_year]

        total = len(filtered)
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
        offset = (page - 1) * page_size
        page_items = filtered[offset : offset + page_size]

        return {
            "items": page_items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "summary": summary,
            "available_years": available_years,
            "available_campuses": available_campuses,
        }

    @classmethod
    def _find_bundle(cls, db: Session, scholar_id: uuid.UUID) -> _ScholarRecordBundle:
        sid = str(scholar_id)
        for bundle in cls._build_universe(db, include_incomplete=True):
            if (
                bundle.item.scholar_id == sid
                or (bundle.item.user_id is not None and str(bundle.item.user_id) == sid)
                or (bundle.item.applicant_profile_id is not None and str(bundle.item.applicant_profile_id) == sid)
                or (bundle.item.phd_candidate_id is not None and str(bundle.item.phd_candidate_id) == sid)
            ):
                return bundle
        raise PhdNotFoundError(f"Research scholar '{scholar_id}' not found.")

    @classmethod
    def get_scholar_detail(cls, db: Session, scholar_id: uuid.UUID) -> ResearchScholarDetailOut:
        bundle = cls._find_bundle(db, scholar_id)
        item = bundle.item

        total_grievances = 0
        open_grievances = 0
        if bundle.user is not None:
            user_grievances = list(
                db.scalars(
                    select(Grievance).where(Grievance.applicant_vyasa_user_id == bundle.user.id)
                ).all()
            )
            total_grievances = len(user_grievances)
            closed_vals = {
                GrievanceStatus.RESOLVED.value,
                GrievanceStatus.CLOSED.value,
            }
            open_grievances = sum(
                1
                for g in user_grievances
                if (g.status.value if hasattr(g.status, "value") else str(g.status)) not in closed_vals
            )

        return ResearchScholarDetailOut(
            **item.model_dump(),
            supervisor_email=bundle.current_supervisor_email,
            supervisor_code=bundle.current_supervisor_code,
            supervisor_assigned_from=bundle.current_supervision_from,
            supervision_history=bundle.history,
            student_record_number=bundle.student_record.record_number if bundle.student_record else None,
            total_grievances=total_grievances,
            open_grievances=open_grievances,
        )

    @classmethod
    def _ensure_applicant_profile(
        cls,
        db: Session,
        bundle: _ScholarRecordBundle,
        *,
        preferred_subject_id: Optional[uuid.UUID] = None,
    ) -> Optional[ApplicantProfile]:
        if bundle.profile is not None:
            return bundle.profile
        if bundle.user is None:
            return None

        subj_id = (
            preferred_subject_id
            or bundle.item.subject_id
            or (bundle.student_record.subject_id if bundle.student_record else None)
        )
        subj: Optional[Subject] = None
        if subj_id is not None:
            subj = db.scalar(select(Subject).where(Subject.id == subj_id))
        if subj is None:
            subj = db.scalar(select(Subject))
        if subj is None:
            raise PhdValidationError("A valid Subject is required before updating this scholar profile.")

        ap = ApplicantProfile(
            id=uuid.uuid4(),
            user_id=bundle.user.id,
            phd_registration_number=bundle.item.registration_number,
            university_roll_number=bundle.item.university_roll_number,
            department=bundle.item.department or subj.name,
            subject_id=subj.id,
            subject_name=subj.name,
        )
        db.add(ap)
        db.flush()
        return ap

    @classmethod
    def update_scholar(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        payload: ResearchScholarUpdateRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ResearchScholarDetailOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may update Research Scholar records.")

        fields = payload.model_fields_set - {"edit_reason"}
        if not fields:
            raise PhdValidationError("No scholar fields provided for update.")

        bundle = cls._find_bundle(db, scholar_id)

        subj: Optional[Subject] = None
        if "subject_id" in fields and payload.subject_id is not None:
            subj = db.scalar(select(Subject).where(Subject.id == payload.subject_id))
            if subj is None:
                raise PhdNotFoundError(f"Subject '{payload.subject_id}' not found.")

        rc: Optional[PhdResearchCentre] = None
        if "research_centre_id" in fields and payload.research_centre_id is not None:
            rc = db.scalar(
                select(PhdResearchCentre).where(PhdResearchCentre.id == payload.research_centre_id)
            )
            if rc is None:
                raise PhdNotFoundError(f"Research Centre '{payload.research_centre_id}' not found.")

        ap = cls._ensure_applicant_profile(
            db,
            bundle,
            preferred_subject_id=payload.subject_id,
        )

        if ap is None and bundle.candidate is not None:
            # Candidate tracked exclusively in Ph.D. Process Tracking (DEF-04):
            # Update safe ANVESHAN/candidate metadata directly without creating duplicate
            # ApplicantProfile/User records and without altering workflow stages or history.
            cand = bundle.candidate
            if cand.workflow_stage in {"CLOSED", "CANCELLED"}:
                raise PhdValidationError(
                    "Completed or cancelled Ph.D. Process Tracking records cannot be edited directly here."
                )
            if "full_name" in fields:
                if not payload.full_name:
                    raise PhdValidationError("Scholar full name cannot be empty.")
                cand.candidate_name = payload.full_name
            if "email" in fields:
                if not payload.email:
                    raise PhdValidationError("Candidate email cannot be cleared on Ph.D. tracking records.")
                cand.candidate_email = payload.email
            if "contact_number" in fields:
                cand.candidate_phone = payload.contact_number
            if "registration_number" in fields:
                if not payload.registration_number:
                    raise PhdValidationError(
                        "Registration number cannot be cleared on Ph.D. tracking records."
                    )
                norm_new = _norm_reg(payload.registration_number)
                for existing_cand in db.scalars(select(PhdCandidate)).all():
                    if existing_cand.id != cand.id and _norm_reg(existing_cand.registration_number) == norm_new:
                        raise PhdConflictError(
                            f"Registration number '{payload.registration_number}' is already assigned to another candidate.",
                            code="ANVESHAN_DUPLICATE_REGISTRATION_NUMBER",
                        )
                for existing_ap in db.scalars(select(ApplicantProfile)).all():
                    if _norm_reg(existing_ap.phd_registration_number) == norm_new:
                        raise PhdConflictError(
                            f"Registration number '{payload.registration_number}' is already assigned to another scholar.",
                            code="ANVESHAN_DUPLICATE_REGISTRATION_NUMBER",
                        )
                cand.registration_number = payload.registration_number
            if "university_roll_number" in fields:
                cand.enrollment_number = payload.university_roll_number
            if "subject_id" in fields and subj is not None:
                cand.subject_id = subj.id
                cand.subject_name_snapshot = subj.name
            if "department" in fields:
                cand.anveshan_department = payload.department
            if "research_centre_id" in fields:
                cand.research_centre_id = payload.research_centre_id
                if rc is not None:
                    cand.research_centre_name_snapshot = rc.name
            if "campus_or_college" in fields:
                cand.anveshan_campus_or_college = payload.campus_or_college
            if "co_supervisor_name" in fields:
                cand.co_supervisor_name = payload.co_supervisor_name
            if "batch" in fields and payload.batch:
                cand.admission_batch = payload.batch
            if "registration_date" in fields:
                cand.admission_date = payload.registration_date
            if "research_title" in fields:
                cand.thesis_title = payload.research_title
            if "research_area" in fields:
                cand.anveshan_research_area = payload.research_area
                if "research_title" not in fields and not cand.thesis_title:
                    cand.thesis_title = payload.research_area
            if "is_active" in fields and payload.is_active is not None:
                cand.anveshan_is_active = payload.is_active
            if "research_status" in fields:
                cand.anveshan_research_status = (
                    payload.research_status.value if payload.research_status else None
                )

            affected_sup_ids: Set[uuid.UUID] = set()
            if (
                "research_status" in fields
                and (getattr(cand, "anveshan_research_status", None) or "").upper() in TERMINAL_SCHOLAR_STATUSES
            ):
                end_dt = datetime.now(timezone.utc).date()
                for row in db.scalars(
                    select(AnveshanScholarSupervision).where(
                        AnveshanScholarSupervision.phd_candidate_id == cand.id,
                        AnveshanScholarSupervision.is_current.is_(True),
                    )
                ).all():
                    row.is_current = False
                    row.ended_at = max(end_dt, row.assigned_from)
                    row.ended_by_user_id = actor.user_id
                    row.change_reason = (
                        row.change_reason or f"Scholar marked {cand.anveshan_research_status}"
                    )
                    affected_sup_ids.add(row.supervisor_id)
            db.flush()
            for affected_sid in affected_sup_ids:
                sync_faculty_category(
                    db,
                    affected_sid,
                    promote_if_active=False,
                    demote_if_zero=True,
                    actor_user_id=actor.user_id,
                    reason=f"Scholar reached terminal status {cand.anveshan_research_status}",
                )

            _log_anveshan_audit(
                db,
                action="SCHOLAR_PROFILE_UPDATED",
                entity_name="sama_phd_candidates",
                entity_id=cand.id,
                actor_user_id=actor.user_id,
                details={"changed_fields": sorted(fields), "reason": payload.edit_reason},
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
            )
            db.commit()
            db.refresh(cand)
            return cls.get_scholar_detail(db, cand.id)

        assert ap is not None

        if "registration_number" in fields and payload.registration_number is not None:
            norm_new = _norm_reg(payload.registration_number)
            for existing_ap in db.scalars(select(ApplicantProfile)).all():
                if existing_ap.id != ap.id and _norm_reg(existing_ap.phd_registration_number) == norm_new:
                    raise PhdConflictError(
                        f"Registration number '{payload.registration_number}' is already assigned to another scholar.",
                        code="ANVESHAN_DUPLICATE_REGISTRATION_NUMBER",
                    )
            ap.phd_registration_number = payload.registration_number
        elif "registration_number" in fields:
            ap.phd_registration_number = None

        if "full_name" in fields:
            ap.manual_full_name = payload.full_name
        if "email" in fields:
            ap.manual_email = payload.email
        if "contact_number" in fields:
            ap.manual_contact_number = payload.contact_number
        if "university_roll_number" in fields:
            ap.university_roll_number = payload.university_roll_number
        if "subject_id" in fields and subj is not None:
            ap.subject_id = subj.id
            ap.subject_name = subj.name
            if "department" not in fields and not ap.department:
                ap.department = subj.name
        if "department" in fields:
            ap.department = payload.department
        if "research_centre_id" in fields:
            ap.research_centre_id = payload.research_centre_id
            if (
                "campus_or_college" not in fields
                and rc is not None
                and not ap.campus_or_college
                and rc.city_or_campus
            ):
                ap.campus_or_college = rc.city_or_campus
        if "campus_or_college" in fields:
            ap.campus_or_college = payload.campus_or_college
        if "co_supervisor_name" in fields:
            ap.co_supervisor_name = payload.co_supervisor_name
        if "batch" in fields:
            ap.batch = payload.batch
        if "registration_date" in fields:
            ap.registration_date = payload.registration_date
        if "research_title" in fields:
            ap.research_title = payload.research_title
        if "research_area" in fields:
            ap.research_area = payload.research_area
        if "profile_photo_url" in fields:
            ap.profile_photo_url = payload.profile_photo_url
        if "is_active" in fields and payload.is_active is not None:
            ap.is_active = payload.is_active
        if "research_status" in fields:
            ap.research_status = payload.research_status.value if payload.research_status else None
        if "award_or_completion_date" in fields:
            ap.award_or_completion_date = payload.award_or_completion_date

        effective_reg = ap.registration_date or _to_date(ap.created_at)
        if (
            ap.award_or_completion_date is not None
            and effective_reg is not None
            and ap.award_or_completion_date < effective_reg
        ):
            raise PhdValidationError("Award or completion date cannot be earlier than registration date.")

        # If scholar transitioned to terminal status (COMPLETED / AWARDED / DISCONTINUED),
        # end open supervision rows cleanly and recalculate Supervisor/Faculty Researcher category.
        affected_sup_ids: Set[uuid.UUID] = set()
        if "research_status" in fields and (ap.research_status or "").upper() in TERMINAL_SCHOLAR_STATUSES:
            end_dt = ap.award_or_completion_date or datetime.now(timezone.utc).date()
            for row in db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.applicant_profile_id == ap.id,
                    AnveshanScholarSupervision.is_current.is_(True),
                )
            ).all():
                row.is_current = False
                row.ended_at = max(end_dt, row.assigned_from)
                row.ended_by_user_id = actor.user_id
                row.change_reason = (
                    row.change_reason or f"Scholar marked {ap.research_status}"
                )
                affected_sup_ids.add(row.supervisor_id)
        db.flush()
        for affected_sid in affected_sup_ids:
            sync_faculty_category(
                db,
                affected_sid,
                promote_if_active=False,
                demote_if_zero=True,
                actor_user_id=actor.user_id,
                reason=f"Scholar reached terminal status {ap.research_status}",
            )

        _log_anveshan_audit(
            db,
            action="SCHOLAR_PROFILE_UPDATED",
            entity_name="applicant_profiles",
            entity_id=ap.id,
            actor_user_id=actor.user_id,
            details={
                "scholar_id": bundle.item.scholar_id,
                "changed_fields": sorted(fields),
                "edit_reason": payload.edit_reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        db.refresh(ap)
        return cls.get_scholar_detail(db, uuid.UUID(bundle.item.scholar_id))

    @classmethod
    def assign_supervisor(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        payload: AssignScholarSupervisorRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ResearchScholarDetailOut:
        """
        Assigns or reassigns a Research Supervisor while preserving full historical
        supervision assignments in `anveshan_scholar_supervisions`.
        """
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may assign supervisors.")

        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == payload.supervisor_id))
        if sup is None:
            raise PhdNotFoundError(f"Supervisor '{payload.supervisor_id}' not found.")
        if not sup.is_active:
            raise PhdValidationError(
                f"Supervisor '{sup.full_name}' is inactive and cannot be assigned."
            )

        bundle = cls._find_bundle(db, scholar_id)
        scholar_subject_id = bundle.item.subject_id
        if scholar_subject_id is not None:
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                get_supervisor_active_subject_ids,
            )

            eligible_subject_ids = get_supervisor_active_subject_ids(db, sup)
            if scholar_subject_id not in eligible_subject_ids:
                raise PhdValidationError(
                    f"Supervisor '{sup.full_name}' is not assigned to the scholar's subject. "
                    "Add the subject to the supervisor's eligible subjects before assigning."
                )

        ap = cls._ensure_applicant_profile(
            db, bundle, preferred_subject_id=scholar_subject_id or sup.subject_id
        )
        cand = bundle.candidate
        effective_date = payload.assigned_from or datetime.now(timezone.utc).date()

        # Gather all existing supervision rows for this scholar (by ap.id and/or cand.id)
        existing_rows: List[AnveshanScholarSupervision] = []
        seen_ids: Set[uuid.UUID] = set()
        if ap is not None:
            for r in db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.applicant_profile_id == ap.id
                )
            ).all():
                if r.id not in seen_ids:
                    existing_rows.append(r)
                    seen_ids.add(r.id)
        if cand is not None:
            for r in db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.phd_candidate_id == cand.id
                )
            ).all():
                if r.id not in seen_ids:
                    existing_rows.append(r)
                    seen_ids.add(r.id)

        # Preserve prior PhdCandidate supervisor if no supervision row existed yet
        if (
            cand is not None
            and cand.supervisor_id is not None
            and cand.supervisor_id != sup.id
            and not any(r.supervisor_id == cand.supervisor_id for r in existing_rows)
        ):
            prior_start = cand.admission_date or _to_date(cand.created_at) or effective_date
            prior_end = max(effective_date, prior_start)
            backfill = AnveshanScholarSupervision(
                id=uuid.uuid4(),
                applicant_profile_id=ap.id if ap else None,
                phd_candidate_id=cand.id,
                supervisor_id=cand.supervisor_id,
                is_current=False,
                assigned_from=prior_start,
                ended_at=prior_end,
                change_reason=payload.change_reason or "Supervisor changed",
                assigned_by_user_id=cand.created_by_user_id,
                ended_by_user_id=actor.user_id,
            )
            db.add(backfill)
            existing_rows.append(backfill)

        previous_sup_id: Optional[uuid.UUID] = None
        for r in existing_rows:
            if r.is_current:
                previous_sup_id = r.supervisor_id

        if previous_sup_id == sup.id:
            # Update co-supervisor or note if provided without creating redundant row
            if ap is not None and "co_supervisor_name" in payload.model_fields_set:
                ap.co_supervisor_name = payload.co_supervisor_name
            if cand is not None and "co_supervisor_name" in payload.model_fields_set:
                cand.co_supervisor_name = payload.co_supervisor_name
            if ap is not None and ap.research_centre_id is None and sup.research_centre_id is not None:
                ap.research_centre_id = sup.research_centre_id
            db.commit()
            return cls.get_scholar_detail(db, uuid.UUID(bundle.item.scholar_id))

        # Retire previous current supervision row(s) cleanly without overwriting history
        for r in existing_rows:
            if r.is_current:
                r.is_current = False
                r.ended_at = max(effective_date, r.assigned_from)
                r.ended_by_user_id = actor.user_id
                if payload.change_reason:
                    r.change_reason = payload.change_reason
                elif not r.change_reason:
                    r.change_reason = "Supervisor reassigned"

        new_sv = AnveshanScholarSupervision(
            id=uuid.uuid4(),
            applicant_profile_id=ap.id if ap else None,
            phd_candidate_id=cand.id if cand else None,
            supervisor_id=sup.id,
            is_current=True,
            assigned_from=effective_date,
            ended_at=None,
            change_reason=payload.change_reason or (
                "Supervisor reassigned" if previous_sup_id else "Supervisor assigned"
            ),
            assigned_by_user_id=actor.user_id,
        )
        db.add(new_sv)

        if ap is not None:
            if "co_supervisor_name" in payload.model_fields_set:
                ap.co_supervisor_name = payload.co_supervisor_name
            if ap.research_centre_id is None and sup.research_centre_id is not None:
                ap.research_centre_id = sup.research_centre_id

        # Keep linked non-terminal PhdCandidate synchronized cleanly
        if cand is not None and not cand.is_cancelled and cand.workflow_stage != "CLOSED":
            prev_cand_sup_name = cand.supervisor_name_snapshot
            cand.supervisor_id = sup.id
            cand.supervisor_name_snapshot = sup.full_name
            cand.supervisor_email_snapshot = sup.email
            cand.supervisor_designation_snapshot = sup.designation
            if cand.research_centre_id is None and sup.research_centre_id is not None:
                rc = db.scalar(
                    select(PhdResearchCentre).where(PhdResearchCentre.id == sup.research_centre_id)
                )
                cand.research_centre_id = sup.research_centre_id
                if rc is not None:
                    cand.research_centre_name_snapshot = rc.name
            if "co_supervisor_name" in payload.model_fields_set:
                cand.co_supervisor_name = payload.co_supervisor_name
            cand.version += 1
            cand.updated_by_user_id = actor.user_id
            db.add(
                PhdCandidateStageHistory(
                    id=uuid.uuid4(),
                    candidate_id=cand.id,
                    event_category=PhdStageEventCategory.ADMINISTRATIVE_LOG.value,
                    step_domain=PhdStepDomain.ONBOARDING.value,
                    from_stage=cand.workflow_stage,
                    to_stage=cand.workflow_stage,
                    action_name="CANDIDATE_SUPERVISOR_SYNCED_FROM_ANVESHAN",
                    actor_user_id=actor.user_id,
                    actor_authority_id=actor.authority_id,
                    actor_role_snapshot=actor.actor_role,
                    actor_name_snapshot=actor.display_name,
                    remarks=payload.change_reason or "Supervisor updated via SHODHSETU Research Scholars Directory",
                    metadata_json={
                        "previous_supervisor_id": str(previous_sup_id) if previous_sup_id else None,
                        "previous_supervisor_name": prev_cand_sup_name,
                        "new_supervisor_id": str(sup.id),
                        "new_supervisor_name": sup.full_name,
                    },
                )
            )

        action_name = "SCHOLAR_SUPERVISOR_REASSIGNED" if previous_sup_id else "SCHOLAR_SUPERVISOR_ASSIGNED"
        db.flush()
        if previous_sup_id is not None and previous_sup_id != sup.id:
            sync_faculty_category(
                db,
                previous_sup_id,
                promote_if_active=False,
                demote_if_zero=True,
                actor_user_id=actor.user_id,
                reason=payload.change_reason or "Scholar supervision reassigned",
            )
        sync_faculty_category(
            db,
            sup.id,
            promote_if_active=True,
            demote_if_zero=False,
            actor_user_id=actor.user_id,
            reason=payload.change_reason or "Scholar supervision assigned",
        )
        _log_anveshan_audit(
            db,
            action=action_name,
            entity_name="anveshan_scholar_supervisions",
            entity_id=new_sv.id,
            actor_user_id=actor.user_id,
            details={
                "scholar_id": bundle.item.scholar_id,
                "previous_supervisor_id": str(previous_sup_id) if previous_sup_id else None,
                "new_supervisor_id": str(sup.id),
                "new_supervisor_name": sup.full_name,
                "assigned_from": effective_date.isoformat(),
                "change_reason": payload.change_reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        return cls.get_scholar_detail(db, uuid.UUID(bundle.item.scholar_id))

    @classmethod
    def create_scholar(
        cls,
        db: Session,
        payload: ResearchScholarCreateRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ResearchScholarDetailOut:
        """Manually registers a Research Scholar without merging into any Faculty identity."""
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may register Research Scholars.")

        subj: Optional[Subject] = None
        if payload.subject_id is not None:
            subj = db.scalar(select(Subject).where(Subject.id == payload.subject_id))
            if subj is None:
                raise PhdNotFoundError(f"Subject '{payload.subject_id}' not found.")

        rc: Optional[PhdResearchCentre] = None
        if payload.research_centre_id is not None:
            rc = db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == payload.research_centre_id))
            if rc is None:
                raise PhdNotFoundError(f"Research Centre '{payload.research_centre_id}' not found.")

        sup: Optional[PhdSupervisor] = None
        if payload.supervisor_id is not None:
            sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == payload.supervisor_id))
            if sup is None:
                raise PhdNotFoundError(f"Supervisor '{payload.supervisor_id}' not found.")
            if not sup.is_active:
                raise PhdValidationError(f"Supervisor '{sup.full_name}' is inactive.")

        if payload.registration_number:
            norm_new = _norm_reg(payload.registration_number)
            for existing_ap in db.scalars(select(ApplicantProfile)).all():
                if _norm_reg(existing_ap.phd_registration_number) == norm_new:
                    raise PhdConflictError(
                        f"Registration number '{payload.registration_number}' already belongs to a Research Scholar.",
                        code="ANVESHAN_DUPLICATE_REGISTRATION_NUMBER",
                    )

        ap = ApplicantProfile(
            id=uuid.uuid4(),
            user_id=None,
            manual_full_name=payload.full_name,
            manual_email=payload.email,
            manual_contact_number=payload.contact_number,
            phd_registration_number=payload.registration_number,
            university_roll_number=payload.university_roll_number,
            department=payload.department or (subj.name if subj else None),
            subject_id=subj.id if subj else None,
            subject_name=subj.name if subj else None,
            research_centre_id=rc.id if rc else (sup.research_centre_id if sup else None),
            campus_or_college=payload.campus_or_college or (rc.city_or_campus if rc else None),
            co_supervisor_name=payload.co_supervisor_name,
            batch=payload.batch,
            registration_date=payload.registration_date,
            research_title=payload.research_title,
            research_area=payload.research_area or payload.research_title,
            profile_photo_url=payload.profile_photo_url,
            research_status=payload.research_status.value,
            award_or_completion_date=payload.award_or_completion_date,
            is_active=True,
            created_by_user_id=actor.user_id,
        )
        db.add(ap)
        db.flush()

        if sup is not None:
            assigned_dt = payload.registration_date or datetime.now(timezone.utc).date()
            is_terminal = payload.research_status.value in TERMINAL_SCHOLAR_STATUSES
            sv = AnveshanScholarSupervision(
                id=uuid.uuid4(),
                applicant_profile_id=ap.id,
                phd_candidate_id=None,
                supervisor_id=sup.id,
                is_current=not is_terminal,
                assigned_from=assigned_dt,
                ended_at=(payload.award_or_completion_date or assigned_dt) if is_terminal else None,
                change_reason="Initial supervisor assignment at Scholar registration",
                assigned_by_user_id=actor.user_id,
                ended_by_user_id=actor.user_id if is_terminal else None,
            )
            db.add(sv)
            db.flush()
            if not is_terminal:
                sync_faculty_category(
                    db,
                    sup.id,
                    promote_if_active=True,
                    demote_if_zero=False,
                    actor_user_id=actor.user_id,
                    reason="Assigned as supervisor to newly registered scholar",
                )

        scopus_detail = None
        if payload.scopus_author_id:
            from app.modules.anveshan.scopus_schemas import ManagerScopusLinkRequest
            from app.modules.anveshan.services.scopus_service import AnveshanScopusService

            scopus_detail = AnveshanScopusService.manager_link_or_reassign_scopus_id(
                db,
                ap.id,
                ManagerScopusLinkRequest(
                    scopus_author_id=payload.scopus_author_id,
                    verify_immediately=payload.verify_scopus_immediately,
                    is_public_enabled=payload.is_public_enabled,
                ),
                actor,
                audit_meta,
                commit=False,
            )

        _log_anveshan_audit(
            db,
            action="SCHOLAR_MANUAL_CREATED",
            entity_name="applicant_profiles",
            entity_id=ap.id,
            actor_user_id=actor.user_id,
            details={
                "full_name": payload.full_name,
                "registration_number": payload.registration_number,
                "supervisor_id": str(sup.id) if sup else None,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()

        if (
            scopus_detail is not None
            and scopus_detail.verification_status == "VERIFIED"
            and scopus_detail.last_successful_sync_at is None
        ):
            from app.modules.anveshan.services.scopus_client import ElsevierScopusClient
            from app.modules.anveshan.services.scopus_service import AnveshanScopusService

            sc_client = ElsevierScopusClient()
            if sc_client.is_configured:
                AnveshanScopusService.sync_profile_by_id(
                    db,
                    scopus_detail.profile_id,
                    trigger_type="INITIAL_VERIFICATION",
                    actor_user_id=actor.user_id,
                    client=sc_client,
                    force=True,
                )

        return cls.get_scholar_detail(db, ap.id)

    @classmethod
    def end_supervision(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        payload: EndScholarSupervisionRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ResearchScholarDetailOut:
        """Ends active supervision while preserving full history & auto-updating faculty category."""
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may end scholar supervision.")

        bundle = cls._find_bundle(db, scholar_id)
        ap = bundle.profile
        cand = bundle.candidate
        end_dt = payload.ended_at or datetime.now(timezone.utc).date()

        stmt_rows: List[AnveshanScholarSupervision] = []
        seen: Set[uuid.UUID] = set()
        if ap is not None:
            for r in db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.applicant_profile_id == ap.id
                )
            ).all():
                if r.id not in seen:
                    stmt_rows.append(r)
                    seen.add(r.id)
        if cand is not None:
            for r in db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.phd_candidate_id == cand.id
                )
            ).all():
                if r.id not in seen:
                    stmt_rows.append(r)
                    seen.add(r.id)

        affected_sup_ids: Set[uuid.UUID] = set()
        for r in stmt_rows:
            if r.is_current:
                r.is_current = False
                r.ended_at = max(end_dt, r.assigned_from)
                r.ended_by_user_id = actor.user_id
                r.change_reason = payload.change_reason
                affected_sup_ids.add(r.supervisor_id)

        if not affected_sup_ids and cand is not None and cand.supervisor_id is not None:
            prior_start = cand.admission_date or _to_date(cand.created_at) or end_dt
            ended_row = AnveshanScholarSupervision(
                id=uuid.uuid4(),
                applicant_profile_id=ap.id if ap else None,
                phd_candidate_id=cand.id,
                supervisor_id=cand.supervisor_id,
                is_current=False,
                assigned_from=prior_start,
                ended_at=max(end_dt, prior_start),
                change_reason=payload.change_reason,
                assigned_by_user_id=cand.created_by_user_id or actor.user_id,
                ended_by_user_id=actor.user_id,
            )
            db.add(ended_row)
            affected_sup_ids.add(cand.supervisor_id)

        if not affected_sup_ids:
            raise PhdValidationError("Scholar does not currently have an active supervision assignment.")

        if ap is not None and payload.research_status is not None:
            ap.research_status = payload.research_status.value
            if payload.research_status.value in COMPLETED_SCHOLAR_STATUSES and ap.award_or_completion_date is None:
                ap.award_or_completion_date = end_dt

        db.flush()
        for sid in affected_sup_ids:
            sync_faculty_category(
                db,
                sid,
                promote_if_active=False,
                demote_if_zero=True,
                actor_user_id=actor.user_id,
                reason=payload.change_reason,
            )

        _log_anveshan_audit(
            db,
            action="SCHOLAR_SUPERVISION_ENDED",
            entity_name="anveshan_scholar_supervisions",
            entity_id=ap.id if ap else (cand.id if cand else scholar_id),
            actor_user_id=actor.user_id,
            details={
                "scholar_id": bundle.item.scholar_id,
                "supervisor_ids": [str(s) for s in affected_sup_ids],
                "ended_at": end_dt.isoformat(),
                "reason": payload.change_reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        return cls.get_scholar_detail(db, uuid.UUID(bundle.item.scholar_id))

    @classmethod
    def _compute_supervisor_buckets(
        cls,
        bundles: List[_ScholarRecordBundle],
    ) -> Dict[uuid.UUID, Dict[str, List[SupervisorScholarItemOut]]]:
        """
        Groups scholars per supervisor into:
        - `current`: currently active supervision & active research status
        - `completed`: currently active supervision & COMPLETED/AWARDED research status
        - `previous`: past supervision rows (is_current=False)
        """
        buckets: Dict[uuid.UUID, Dict[str, List[SupervisorScholarItemOut]]] = {}

        def _ensure(sup_id: uuid.UUID) -> Dict[str, List[SupervisorScholarItemOut]]:
            if sup_id not in buckets:
                buckets[sup_id] = {"current": [], "previous": [], "completed": []}
            return buckets[sup_id]

        for b in bundles:
            it = b.item
            if b.history:
                seen_past_keys: Set[Tuple[uuid.UUID, uuid.UUID]] = set()
                seen_current_sups: Set[uuid.UUID] = set()
                for h in b.history:
                    bkt = _ensure(h.supervisor_id)
                    entry = SupervisorScholarItemOut(
                        scholar_id=it.scholar_id,
                        scholar_name=it.scholar_name,
                        registration_number=it.registration_number,
                        subject_name=it.subject_name,
                        research_centre_name=it.research_centre_name,
                        research_status=it.research_status,
                        assigned_from=h.assigned_from,
                        ended_at=h.ended_at,
                        change_reason=h.change_reason,
                        award_or_completion_date=it.award_or_completion_date,
                        co_supervisor_name=it.co_supervisor_name,
                    )
                    if h.is_current and h.supervisor_id not in seen_current_sups:
                        seen_current_sups.add(h.supervisor_id)
                        if it.research_status in COMPLETED_SCHOLAR_STATUSES:
                            bkt["completed"].append(entry)
                        elif it.research_status in ACTIVE_SCHOLAR_STATUSES:
                            bkt["current"].append(entry)
                        else:
                            bkt["previous"].append(entry)
                    elif not h.is_current:
                        dedup_key = (h.supervisor_id, h.id)
                        if dedup_key not in seen_past_keys:
                            seen_past_keys.add(dedup_key)
                            bkt["previous"].append(entry)
            elif it.supervisor_id is not None:
                bkt = _ensure(it.supervisor_id)
                entry = SupervisorScholarItemOut(
                    scholar_id=it.scholar_id,
                    scholar_name=it.scholar_name,
                    registration_number=it.registration_number,
                    subject_name=it.subject_name,
                    research_centre_name=it.research_centre_name,
                    research_status=it.research_status,
                    assigned_from=it.registration_date,
                    ended_at=None,
                    change_reason=None,
                    award_or_completion_date=it.award_or_completion_date,
                    co_supervisor_name=it.co_supervisor_name,
                )
                if it.research_status in COMPLETED_SCHOLAR_STATUSES:
                    bkt["completed"].append(entry)
                elif it.research_status in ACTIVE_SCHOLAR_STATUSES:
                    bkt["current"].append(entry)
                else:
                    bkt["previous"].append(entry)

        return buckets

    @staticmethod
    def _metrics_for_supervisor_bucket(
        bkt: Optional[Dict[str, List[SupervisorScholarItemOut]]],
    ) -> SupervisorScholarMetricsOut:
        if not bkt:
            return SupervisorScholarMetricsOut()
        unique_scholars = {
            item.scholar_id
            for key in ("current", "previous", "completed")
            for item in bkt[key]
        }
        return SupervisorScholarMetricsOut(
            currently_guided=len(bkt["current"]),
            previously_guided=len(bkt["previous"]),
            completed_awarded=len(bkt["completed"]),
            total_scholars=len(unique_scholars),
        )

    @staticmethod
    def _scopus_fields_for_supervisor(
        scopus_by_sup: Dict[uuid.UUID, AnveshanScopusProfile],
        public_by_sup: Dict[uuid.UUID, AnveshanPublicProfile],
        sup_id: uuid.UUID,
    ) -> Dict[str, Any]:
        prof = scopus_by_sup.get(sup_id)
        pub = public_by_sup.get(sup_id)
        fields: Dict[str, Any] = {
            "is_public_visible": bool(pub.is_public_visible) if pub else False,
            "public_slug": pub.public_slug if pub else None,
        }
        if prof is not None:
            fields.update(
                {
                    "scopus_verification_status": prof.verification_status,
                    "verified_scopus_id": prof.verified_scopus_id,
                    "pending_scopus_id": prof.pending_review_scopus_id or prof.candidate_submitted_scopus_id,
                    "scopus_h_index": prof.h_index,
                    "scopus_total_publications": prof.total_publications,
                    "scopus_total_citations": prof.total_citations,
                    "scopus_shared_with_scholar": bool(prof.applicant_profile_id or prof.phd_candidate_id),
                }
            )
        return fields

    @classmethod
    def enrich_supervisors(
        cls, db: Session, base_items: List[Any]
    ) -> List[AnveshanSupervisorOut]:
        if not base_items:
            return []
        bundles = cls._build_universe(db)
        buckets = cls._compute_supervisor_buckets(bundles)
        scopus_by_sup = {
            p.supervisor_id: p
            for p in db.scalars(select(AnveshanScopusProfile)).all()
            if p.supervisor_id is not None
        }
        public_by_sup = {
            pp.supervisor_id: pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type == "SUPERVISOR" and pp.supervisor_id is not None
        }
        result: List[AnveshanSupervisorOut] = []
        for item in base_items:
            base = PhdRegistryService.serialize_supervisors(db, [item])[0] if isinstance(item, PhdSupervisor) else item
            sup_id = base.id
            metrics = cls._metrics_for_supervisor_bucket(buckets.get(sup_id))
            result.append(
                AnveshanSupervisorOut(
                    **base.model_dump(),
                    scholar_metrics=metrics,
                    **cls._scopus_fields_for_supervisor(scopus_by_sup, public_by_sup, sup_id),
                )
            )
        return result

    @classmethod
    def get_enriched_supervisor_detail(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> AnveshanSupervisorDetailOut:
        base = PhdRegistryService.get_supervisor_detail(db, supervisor_id)
        bundles = cls._build_universe(db)
        buckets = cls._compute_supervisor_buckets(bundles)
        bkt = buckets.get(supervisor_id, {"current": [], "previous": [], "completed": []})
        metrics = cls._metrics_for_supervisor_bucket(bkt)
        scopus_by_sup = {
            p.supervisor_id: p
            for p in db.scalars(select(AnveshanScopusProfile)).all()
            if p.supervisor_id is not None
        }
        public_by_sup = {
            pp.supervisor_id: pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type == "SUPERVISOR" and pp.supervisor_id is not None
        }
        return AnveshanSupervisorDetailOut(
            **base.model_dump(),
            scholar_metrics=metrics,
            **cls._scopus_fields_for_supervisor(scopus_by_sup, public_by_sup, supervisor_id),
            currently_guided_scholars=bkt["current"],
            previously_guided_scholars=bkt["previous"],
            completed_scholars=bkt["completed"],
        )

    @classmethod
    def _compute_centre_scholars(
        cls, bundles: List[_ScholarRecordBundle]
    ) -> Dict[uuid.UUID, List[ResearchCentreScholarItemOut]]:
        by_centre: Dict[uuid.UUID, List[ResearchCentreScholarItemOut]] = {}
        for b in bundles:
            it = b.item
            if it.research_centre_id is None:
                continue
            by_centre.setdefault(it.research_centre_id, []).append(
                ResearchCentreScholarItemOut(
                    scholar_id=it.scholar_id,
                    scholar_name=it.scholar_name,
                    registration_number=it.registration_number,
                    subject_name=it.subject_name,
                    supervisor_name=it.supervisor_name,
                    research_status=it.research_status,
                    registration_year=it.registration_year,
                    award_or_completion_date=it.award_or_completion_date,
                )
            )
        return by_centre

    @classmethod
    def enrich_research_centres(
        cls, db: Session, base_items: List[Any]
    ) -> List[AnveshanResearchCentreOut]:
        if not base_items:
            return []
        bundles = cls._build_universe(db)
        by_centre = cls._compute_centre_scholars(bundles)
        serialized = (
            PhdRegistryService.serialize_research_centres(db, base_items)
            if isinstance(base_items[0], PhdResearchCentre)
            else base_items
        )
        out: List[AnveshanResearchCentreOut] = []
        for rc in serialized:
            scholars = by_centre.get(rc.id, [])
            metrics = ResearchCentreScholarMetricsOut(
                total_scholars=len(scholars),
                currently_registered=sum(
                    1 for s in scholars if s.research_status in ACTIVE_SCHOLAR_STATUSES
                ),
                completed_scholars=sum(
                    1 for s in scholars if s.research_status in COMPLETED_SCHOLAR_STATUSES
                ),
                associated_supervisors=rc.supervisor_count,
            )
            out.append(
                AnveshanResearchCentreOut(
                    **rc.model_dump(),
                    scholar_metrics=metrics,
                )
            )
        return out

    @classmethod
    def get_enriched_research_centre_detail(
        cls, db: Session, centre_id: uuid.UUID
    ) -> AnveshanResearchCentreDetailOut:
        base = PhdRegistryService.get_research_centre_detail(db, centre_id)
        bundles = cls._build_universe(db)
        by_centre = cls._compute_centre_scholars(bundles)
        scholars = by_centre.get(centre_id, [])
        metrics = ResearchCentreScholarMetricsOut(
            total_scholars=len(scholars),
            currently_registered=sum(
                1 for s in scholars if s.research_status in ACTIVE_SCHOLAR_STATUSES
            ),
            completed_scholars=sum(
                1 for s in scholars if s.research_status in COMPLETED_SCHOLAR_STATUSES
            ),
            associated_supervisors=len(base.supervisors),
        )
        return AnveshanResearchCentreDetailOut(
            **base.model_dump(),
            scholar_metrics=metrics,
            scholars=scholars,
        )
