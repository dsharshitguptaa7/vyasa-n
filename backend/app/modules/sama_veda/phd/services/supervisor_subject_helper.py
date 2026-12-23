"""
Shared helper for normalized supervisor multi-subject persistence and batch loading.
Enforces primary-subject rules, active-subject validation, and N+1-free reads.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.exceptions import PhdNotFoundError, PhdValidationError
from app.modules.sama_veda.phd.models.registry import PhdSupervisor, PhdSupervisorSubject


@dataclass(frozen=True)
class SupervisorSubjectInfo:
    id: uuid.UUID
    name: str
    code: Optional[str] = None
    is_active: bool = True
    is_primary: bool = False


def dedupe_uuid_list(values: Optional[Sequence[uuid.UUID]]) -> List[uuid.UUID]:
    if not values:
        return []
    seen: Set[uuid.UUID] = set()
    out: List[uuid.UUID] = []
    for v in values:
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def batch_load_supervisor_subjects(
    db: Session,
    supervisors: Sequence[PhdSupervisor],
) -> Dict[uuid.UUID, List[SupervisorSubjectInfo]]:
    """
    Batch-load all assigned subjects for a sequence of supervisors in at most 2 queries.
    Orders primary subject first (if present), then alphabetically by Subject.name.
    """
    if not supervisors:
        return {}

    sup_ids = [s.id for s in supervisors]
    primary_by_sup: Dict[uuid.UUID, Optional[uuid.UUID]] = {s.id: s.subject_id for s in supervisors}

    rows = db.execute(
        select(PhdSupervisorSubject.supervisor_id, Subject)
        .join(Subject, PhdSupervisorSubject.subject_id == Subject.id)
        .where(PhdSupervisorSubject.supervisor_id.in_(sup_ids))
        .order_by(Subject.name.asc())
    ).all()

    by_sup: Dict[uuid.UUID, List[SupervisorSubjectInfo]] = {sid: [] for sid in sup_ids}
    seen_pairs: Set[Tuple[uuid.UUID, uuid.UUID]] = set()

    for sup_id, subj in rows:
        if (sup_id, subj.id) in seen_pairs:
            continue
        seen_pairs.add((sup_id, subj.id))
        by_sup.setdefault(sup_id, []).append(
            SupervisorSubjectInfo(
                id=subj.id,
                name=subj.name,
                code=subj.code,
                is_active=bool(subj.is_active),
                is_primary=(primary_by_sup.get(sup_id) == subj.id),
            )
        )

    # Fallback for any supervisor whose primary subject_id is not yet in join table
    missing_primary_ids = {
        s.subject_id
        for s in supervisors
        if s.subject_id is not None and (s.id, s.subject_id) not in seen_pairs
    }
    if missing_primary_ids:
        fallback_subjs = {
            subj.id: subj
            for subj in db.scalars(select(Subject).where(Subject.id.in_(list(missing_primary_ids)))).all()
        }
        for s in supervisors:
            if s.subject_id is not None and (s.id, s.subject_id) not in seen_pairs:
                subj = fallback_subjs.get(s.subject_id)
                if subj is not None:
                    seen_pairs.add((s.id, subj.id))
                    by_sup.setdefault(s.id, []).append(
                        SupervisorSubjectInfo(
                            id=subj.id,
                            name=subj.name,
                            code=subj.code,
                            is_active=bool(subj.is_active),
                            is_primary=True,
                        )
                    )

    # Sort each supervisor's subjects: primary first, then alphabetical
    for sup_id, items in by_sup.items():
        items.sort(key=lambda it: (0 if it.is_primary else 1, it.name.lower()))

    return by_sup


def get_supervisor_active_subject_ids(db: Session, sup: PhdSupervisor) -> Set[uuid.UUID]:
    """Return active assigned subject IDs for a supervisor (for SAMIKSHA compatibility)."""
    infos = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
    return {it.id for it in infos if it.is_active}


def sync_supervisor_subjects(
    db: Session,
    sup: PhdSupervisor,
    *,
    subject_id_provided: bool,
    subject_id_val: Optional[uuid.UUID],
    subject_ids_provided: bool,
    subject_ids_val: Optional[Sequence[uuid.UUID]],
    actor_user_id: Optional[uuid.UUID],
) -> List[uuid.UUID]:
    """
    Validate and synchronize `sama_phd_supervisor_subjects` and `sup.subject_id`
    according to primary-subject and multi-subject rules.
    """
    existing_links = list(
        db.scalars(
            select(PhdSupervisorSubject).where(PhdSupervisorSubject.supervisor_id == sup.id)
        ).all()
    )
    existing_ids: List[uuid.UUID] = [lnk.subject_id for lnk in existing_links]
    if sup.subject_id is not None and sup.subject_id not in existing_ids:
        existing_ids.insert(0, sup.subject_id)
    existing_set: Set[uuid.UUID] = set(existing_ids)

    if subject_ids_provided and subject_ids_val is not None:
        target_ids = dedupe_uuid_list(subject_ids_val)
        if subject_id_provided:
            if subject_id_val is not None:
                if subject_id_val not in target_ids:
                    raise PhdValidationError(
                        "Primary subject must be included in the supervisor's assigned subjects."
                    )
                primary_id: Optional[uuid.UUID] = subject_id_val
            else:
                primary_id = None
        else:
            if sup.subject_id is not None:
                if sup.subject_id in target_ids:
                    primary_id = sup.subject_id
                elif len(target_ids) == 0:
                    primary_id = None
                else:
                    raise PhdValidationError(
                        "Cannot remove the current primary subject without selecting another "
                        "assigned subject as primary or explicitly clearing the primary subject."
                    )
            else:
                primary_id = None
    elif subject_id_provided:
        # Legacy scalar update or primary-only update:
        # Changing primary subject must NOT remove other assigned subjects.
        if subject_id_val is not None:
            target_ids = dedupe_uuid_list([*existing_ids, subject_id_val])
            primary_id = subject_id_val
        else:
            target_ids = list(existing_ids)
            primary_id = None
    else:
        return existing_ids

    # Validate all target subjects against NIVARAN Subject master
    if target_ids:
        found_subjs = {
            s.id: s
            for s in db.scalars(select(Subject).where(Subject.id.in_(target_ids))).all()
        }
        for sid in target_ids:
            subj = found_subjs.get(sid)
            if subj is None:
                raise PhdNotFoundError(f"Subject '{sid}' not found.")
            if sid not in existing_set and not subj.is_active:
                raise PhdValidationError(
                    f"Subject '{subj.name}' is inactive and cannot be newly assigned."
                )

    target_set = set(target_ids)
    to_remove = existing_set - target_set
    if to_remove:
        db.execute(
            delete(PhdSupervisorSubject).where(
                PhdSupervisorSubject.supervisor_id == sup.id,
                PhdSupervisorSubject.subject_id.in_(list(to_remove)),
            )
        )

    existing_link_ids = {lnk.subject_id for lnk in existing_links}
    for sid in target_ids:
        if sid not in existing_link_ids:
            db.add(
                PhdSupervisorSubject(
                    supervisor_id=sup.id,
                    subject_id=sid,
                    created_by_user_id=actor_user_id,
                )
            )

    sup.subject_id = primary_id
    db.flush()
    return target_ids
