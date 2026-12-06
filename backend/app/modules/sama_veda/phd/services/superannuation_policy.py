"""
Shared superannuation policy and Faculty Researcher <-> Supervisor category
synchronization helpers used by both Ph.D. Process Tracking and ANVESHAN.
"""
import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdSupervisor

SUPERANNUATION_AGE_YEARS = 62
TERMINAL_CANDIDATE_STAGES = {"CLOSED", "CANCELLED"}
TERMINAL_SCHOLAR_STATUSES = {"COMPLETED", "AWARDED", "DISCONTINUED"}


def calculate_superannuation_date(dob: Optional[date]) -> Optional[date]:
    """Calculates institutional superannuation date (DOB + 62 years), handling Feb 29 safely."""
    if dob is None:
        return None
    target_year = dob.year + SUPERANNUATION_AGE_YEARS
    max_day = calendar.monthrange(target_year, dob.month)[1]
    return date(target_year, dob.month, min(dob.day, max_day))


def is_dob_review_flagged(dob: Optional[date]) -> bool:
    """Flags implausible DOBs (under 18 years old, future date, or before 1920) for Manager review."""
    if dob is None:
        return False
    today = datetime.now(timezone.utc).date()
    return dob > (today - timedelta(days=365 * 18)) or dob < date(1920, 1, 1)


def count_active_supervisions_for_faculty(db: Session, supervisor_id: uuid.UUID) -> int:
    """Counts active supervision assignments across ANVESHAN supervision records and active Ph.D. candidates."""
    from app.models.applicant_profile import ApplicantProfile
    from app.modules.anveshan.models import AnveshanScholarSupervision

    supervisions = list(
        db.scalars(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.supervisor_id == supervisor_id
            )
        ).all()
    )
    ap_ids = {s.applicant_profile_id for s in supervisions if s.applicant_profile_id is not None}
    ap_status_map = {}
    if ap_ids:
        for ap in db.scalars(
            select(ApplicantProfile).where(ApplicantProfile.id.in_(list(ap_ids)))
        ).all():
            ap_status_map[ap.id] = (ap.research_status or "").upper()

    active_count = 0
    tracked_cand_ids = set()
    for sv in supervisions:
        if sv.phd_candidate_id is not None:
            tracked_cand_ids.add(sv.phd_candidate_id)
        if not sv.is_current:
            continue
        if sv.applicant_profile_id is not None:
            st = ap_status_map.get(sv.applicant_profile_id, "")
            if st in TERMINAL_SCHOLAR_STATUSES:
                continue
        active_count += 1

    # Also account for active Ph.D. Process Tracking dossiers lacking an explicit supervision row yet
    for cand in db.scalars(
        select(PhdCandidate).where(PhdCandidate.supervisor_id == supervisor_id)
    ).all():
        if cand.id in tracked_cand_ids:
            continue
        if cand.is_cancelled or (cand.workflow_stage or "").upper() in TERMINAL_CANDIDATE_STAGES:
            continue
        active_count += 1

    return active_count


def sync_faculty_category(
    db: Session,
    supervisor_id: Optional[uuid.UUID],
    *,
    promote_if_active: bool = True,
    demote_if_zero: bool = True,
    actor_user_id: Optional[uuid.UUID] = None,
    reason: Optional[str] = None,
) -> Optional[str]:
    """
    Synchronizes a faculty member's canonical `faculty_category` (`SUPERVISOR` vs `FACULTY_RESEARCHER`)
    based on active supervision assignments, recording an audit trail entry on change.
    """
    if supervisor_id is None:
        return None
    sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
    if sup is None:
        return None

    active_count = count_active_supervisions_for_faculty(db, sup.id)
    prev_cat = sup.faculty_category or "SUPERVISOR"
    next_cat = prev_cat

    if active_count > 0 and promote_if_active:
        next_cat = "SUPERVISOR"
    elif active_count == 0 and demote_if_zero:
        next_cat = "FACULTY_RESEARCHER"

    if next_cat != prev_cat:
        sup.faculty_category = next_cat
        db.add(
            AuditLog(
                id=uuid.uuid4(),
                user_id=actor_user_id,
                action="FACULTY_CATEGORY_AUTO_TRANSITION",
                module="ANVESHAN",
                entity_name="sama_phd_supervisors",
                entity_id=str(sup.id),
                details={
                    "previous_category": prev_cat,
                    "new_category": next_cat,
                    "active_supervisions_count": active_count,
                    "reason": reason or "Automatic category recalculation after supervision update",
                },
            )
        )
    return sup.faculty_category
