"""
Batch Reference Resolution & Normalized Lookup Maps for SHODHSETU Bulk Import.
Loads reference entities once per batch to eliminate N+1 queries and detect
ambiguous name/identifier matches cleanly.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.applicant_profile import ApplicantProfile
from app.models.user import User
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor


def norm_str(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def digits_only(val: Optional[str]) -> str:
    return "".join(ch for ch in (val or "") if ch.isdigit())


@dataclass
class ReferenceIndex:
    """In-memory normalized lookup index built from batched DB queries."""

    subjects_by_id: Dict[uuid.UUID, Subject] = field(default_factory=dict)
    subjects_by_name: Dict[str, List[Subject]] = field(default_factory=dict)
    subjects_by_code: Dict[str, List[Subject]] = field(default_factory=dict)

    centres_by_id: Dict[uuid.UUID, PhdResearchCentre] = field(default_factory=dict)
    centres_by_code: Dict[str, PhdResearchCentre] = field(default_factory=dict)
    centres_by_name_type: Dict[Tuple[str, str], PhdResearchCentre] = field(default_factory=dict)
    centres_by_name: Dict[str, List[PhdResearchCentre]] = field(default_factory=dict)

    supervisors_by_id: Dict[uuid.UUID, PhdSupervisor] = field(default_factory=dict)
    supervisors_by_code: Dict[str, PhdSupervisor] = field(default_factory=dict)
    supervisors_by_email: Dict[str, List[PhdSupervisor]] = field(default_factory=dict)
    supervisors_by_name: Dict[str, List[PhdSupervisor]] = field(default_factory=dict)
    supervisor_subjects_by_sup: Dict[uuid.UUID, List[Subject]] = field(default_factory=dict)

    applicant_profiles_by_reg: Dict[str, ApplicantProfile] = field(default_factory=dict)
    applicant_profiles_by_email: Dict[str, List[ApplicantProfile]] = field(default_factory=dict)
    applicant_profiles_by_roll: Dict[str, List[ApplicantProfile]] = field(default_factory=dict)
    candidates_by_reg: Dict[str, PhdCandidate] = field(default_factory=dict)

    verified_scopus_ids: Set[str] = field(default_factory=set)

    @classmethod
    def build(cls, db: Session) -> "ReferenceIndex":
        idx = cls()

        for subj in db.scalars(select(Subject)).all():
            idx.subjects_by_id[subj.id] = subj
            if subj.name:
                idx.subjects_by_name.setdefault(norm_str(subj.name), []).append(subj)
            if getattr(subj, "code", None):
                idx.subjects_by_code.setdefault(norm_str(subj.code), []).append(subj)

        for rc in db.scalars(select(PhdResearchCentre)).all():
            idx.centres_by_id[rc.id] = rc
            if rc.centre_code:
                idx.centres_by_code[norm_str(rc.centre_code)] = rc
            if rc.name:
                n_name = norm_str(rc.name)
                idx.centres_by_name_type[(n_name, (rc.centre_type or "").upper())] = rc
                idx.centres_by_name.setdefault(n_name, []).append(rc)

        all_sups = list(db.scalars(select(PhdSupervisor)).all())
        for sup in all_sups:
            idx.supervisors_by_id[sup.id] = sup
            if sup.employee_or_faculty_code:
                idx.supervisors_by_code[norm_str(sup.employee_or_faculty_code)] = sup
            if sup.email:
                idx.supervisors_by_email.setdefault(norm_str(sup.email), []).append(sup)
            if sup.full_name:
                idx.supervisors_by_name.setdefault(norm_str(sup.full_name), []).append(sup)

        if all_sups:
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                batch_load_supervisor_subjects,
            )

            loaded_sup_subjs = batch_load_supervisor_subjects(db, all_sups)
            for sup in all_sups:
                infos = loaded_sup_subjs.get(sup.id, [])
                idx.supervisor_subjects_by_sup[sup.id] = [
                    idx.subjects_by_id[it.id]
                    for it in infos
                    if it.id in idx.subjects_by_id
                ]

        users_by_id: Dict[uuid.UUID, User] = {
            u.id: u for u in db.scalars(select(User)).all()
        }

        for ap in db.scalars(select(ApplicantProfile)).all():
            if ap.phd_registration_number:
                idx.applicant_profiles_by_reg[norm_str(ap.phd_registration_number)] = ap
            if ap.university_roll_number:
                idx.applicant_profiles_by_roll.setdefault(
                    norm_str(ap.university_roll_number), []
                ).append(ap)
            eff_email = ap.manual_email
            if not eff_email and ap.user_id and ap.user_id in users_by_id:
                eff_email = users_by_id[ap.user_id].email
            if eff_email:
                idx.applicant_profiles_by_email.setdefault(norm_str(eff_email), []).append(ap)

        for cand in db.scalars(select(PhdCandidate)).all():
            if cand.registration_number:
                idx.candidates_by_reg[norm_str(cand.registration_number)] = cand

        for sc in db.scalars(select(AnveshanScopusProfile)).all():
            if sc.verification_status == "VERIFIED" and sc.verified_scopus_id:
                idx.verified_scopus_ids.add(sc.verified_scopus_id.strip())

        return idx

    def resolve_subject(
        self, subject_id_raw: Optional[str], subject_ref: Optional[str]
    ) -> Tuple[Optional[Subject], Optional[str], bool]:
        """Returns `(Subject, error_msg, is_ambiguous)`."""
        if subject_id_raw:
            try:
                uid = uuid.UUID(str(subject_id_raw).strip())
            except ValueError:
                return None, f"Invalid subject_id UUID '{subject_id_raw}'.", False
            subj = self.subjects_by_id.get(uid)
            if subj is None:
                return None, f"Subject ID '{subject_id_raw}' not found.", False
            if not subj.is_active:
                return None, f"Subject '{subj.name}' is inactive.", False
            return subj, None, False

        if subject_ref:
            key = norm_str(subject_ref)
            matches = self.subjects_by_code.get(key) or self.subjects_by_name.get(key) or []
            active = [s for s in matches if s.is_active]
            if len(active) == 1:
                return active[0], None, False
            if len(active) > 1:
                return None, f"Subject reference '{subject_ref}' matches multiple active subjects.", True
            if matches:
                return None, f"Subject '{subject_ref}' exists but is inactive.", False
            return None, f"Subject '{subject_ref}' not found in institutional taxonomy.", False

        return None, None, False

    def resolve_subjects_multi(
        self,
        subject_id_raw: Optional[str],
        subject_ref: Optional[str],
        subject_ids_raw: Any = None,
        subject_names_raw: Any = None,
        primary_subject_raw: Optional[str] = None,
    ) -> Tuple[List[Subject], Optional[Subject], Optional[Subject], List[str], List[str], bool]:
        """
        Resolve scalar and/or multi-value subject inputs (semicolon/pipe-delimited or JSON arrays)
        plus optional explicit `primary_subject`.
        Returns `(resolved_subjects, primary_subject, explicit_primary_subject, errors, warnings, any_ambiguous)`.
        """
        import re

        def _split_tokens(val: Any) -> List[str]:
            if val is None:
                return []
            if isinstance(val, list):
                out: List[str] = []
                for item in val:
                    s = str(item or "").strip()
                    if s:
                        out.append(s)
                return out
            s = str(val).strip()
            if not s:
                return []
            return [p.strip() for p in re.split(r"[;|]", s) if p.strip()]

        resolved: List[Subject] = []
        seen_ids: Set[uuid.UUID] = set()
        errors: List[str] = []
        warnings: List[str] = []
        any_ambig = False
        primary_subject: Optional[Subject] = None
        explicit_primary: Optional[Subject] = None

        # 1. Scalar subject_id / subject_ref (also acts as fallback primary if present)
        if subject_id_raw or subject_ref:
            subj, err, ambig = self.resolve_subject(subject_id_raw, subject_ref)
            if err:
                errors.append(err)
                any_ambig = any_ambig or ambig
            elif subj is not None:
                seen_ids.add(subj.id)
                resolved.append(subj)
                primary_subject = subj

        # 2. Multi subject_ids
        for tok in _split_tokens(subject_ids_raw):
            subj, err, ambig = self.resolve_subject(tok, None)
            if err:
                errors.append(err)
                any_ambig = any_ambig or ambig
            elif subj is not None:
                if subj.id in seen_ids:
                    warnings.append(f"Duplicate subject '{subj.name}' ignored.")
                else:
                    seen_ids.add(subj.id)
                    resolved.append(subj)
                    if primary_subject is None:
                        primary_subject = subj

        # 3. Multi subject_names (semicolon/pipe-delimited or JSON array)
        for tok in _split_tokens(subject_names_raw):
            subj, err, ambig = self.resolve_subject(None, tok)
            if err:
                errors.append(err)
                any_ambig = any_ambig or ambig
            elif subj is not None:
                if subj.id in seen_ids:
                    warnings.append(f"Duplicate subject '{subj.name}' ignored.")
                else:
                    seen_ids.add(subj.id)
                    resolved.append(subj)
                    if primary_subject is None:
                        primary_subject = subj

        # 4. Explicit primary_subject (UUID, code, or name)
        if primary_subject_raw is not None and str(primary_subject_raw).strip():
            p_raw = str(primary_subject_raw).strip()
            try:
                uuid.UUID(p_raw)
                p_subj, p_err, p_ambig = self.resolve_subject(p_raw, None)
            except ValueError:
                p_subj, p_err, p_ambig = self.resolve_subject(None, p_raw)
            if p_err:
                errors.append(f"Primary subject: {p_err}")
                any_ambig = any_ambig or p_ambig
            elif p_subj is not None:
                if resolved and p_subj.id not in seen_ids:
                    errors.append(
                        f"Primary subject '{p_subj.name}' must be included in the supervisor's assigned subjects."
                    )
                else:
                    explicit_primary = p_subj
                    primary_subject = p_subj
                    if p_subj.id not in seen_ids:
                        seen_ids.add(p_subj.id)
                        resolved.append(p_subj)

        return resolved, primary_subject, explicit_primary, errors, warnings, any_ambig

    def resolve_centre(
        self,
        centre_id_raw: Optional[str],
        centre_code_ref: Optional[str],
        centre_ref: Optional[str],
    ) -> Tuple[Optional[PhdResearchCentre], Optional[str], bool]:
        """Returns `(PhdResearchCentre, error_msg, is_ambiguous)`."""
        if centre_id_raw:
            try:
                uid = uuid.UUID(str(centre_id_raw).strip())
            except ValueError:
                return None, f"Invalid research_centre_id UUID '{centre_id_raw}'.", False
            rc = self.centres_by_id.get(uid)
            if rc is None:
                return None, f"Research Centre ID '{centre_id_raw}' not found.", False
            return rc, None, False

        if centre_code_ref:
            rc = self.centres_by_code.get(norm_str(centre_code_ref))
            if rc is None:
                return None, f"Research Centre code '{centre_code_ref}' not found.", False
            return rc, None, False

        if centre_ref:
            key = norm_str(centre_ref)
            matches = self.centres_by_name.get(key, [])
            if len(matches) == 1:
                return matches[0], None, False
            if len(matches) > 1:
                return (
                    None,
                    f"Research Centre name '{centre_ref}' is ambiguous across multiple centre types; specify centre_code or research_centre_id.",
                    True,
                )
            return None, f"Research Centre '{centre_ref}' not found.", False

        return None, None, False

    def resolve_supervisor(
        self,
        supervisor_id_raw: Optional[str],
        supervisor_code_ref: Optional[str],
        supervisor_email_ref: Optional[str],
        supervisor_ref: Optional[str],
    ) -> Tuple[Optional[PhdSupervisor], Optional[str], bool]:
        """Returns `(PhdSupervisor, error_msg, is_ambiguous)`."""
        if supervisor_id_raw:
            try:
                uid = uuid.UUID(str(supervisor_id_raw).strip())
            except ValueError:
                return None, f"Invalid supervisor_id UUID '{supervisor_id_raw}'.", False
            sup = self.supervisors_by_id.get(uid)
            if sup is None:
                return None, f"Supervisor ID '{supervisor_id_raw}' not found.", False
            if not sup.is_active:
                return None, f"Supervisor '{sup.full_name}' is inactive and cannot be assigned.", False
            return sup, None, False

        if supervisor_code_ref:
            sup = self.supervisors_by_code.get(norm_str(supervisor_code_ref))
            if sup is None:
                return None, f"Supervisor code '{supervisor_code_ref}' not found.", False
            if not sup.is_active:
                return None, f"Supervisor '{sup.full_name}' is inactive and cannot be assigned.", False
            return sup, None, False

        if supervisor_email_ref:
            matches = self.supervisors_by_email.get(norm_str(supervisor_email_ref), [])
            if len(matches) == 1:
                if not matches[0].is_active:
                    return None, f"Supervisor '{matches[0].full_name}' is inactive.", False
                return matches[0], None, False
            if len(matches) > 1:
                return None, f"Supervisor email '{supervisor_email_ref}' is ambiguous.", True
            return None, f"Supervisor email '{supervisor_email_ref}' not found.", False

        if supervisor_ref:
            matches = self.supervisors_by_name.get(norm_str(supervisor_ref), [])
            if len(matches) == 1:
                if not matches[0].is_active:
                    return None, f"Supervisor '{matches[0].full_name}' is inactive.", False
                return matches[0], None, False
            if len(matches) > 1:
                return (
                    None,
                    f"Supervisor name '{supervisor_ref}' matches multiple supervisors; specify supervisor_code or supervisor_id.",
                    True,
                )
            return None, f"Supervisor '{supervisor_ref}' not found.", False

        return None, None, False
