"""
Entity-specific validation, duplicate detection, and canonical identity matching
for SHODHSETU Bulk Entry (Research Centres, Supervisors, Research Scholars).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from pydantic import ValidationError

from app.modules.anveshan.models import ScholarResearchStatus
from app.modules.anveshan.schemas import ResearchScholarCreateRequest
from app.modules.anveshan.services.bulk_import.parser import ParsedImportRow
from app.modules.anveshan.services.bulk_import.reference_resolver import (
    ReferenceIndex,
    digits_only,
    norm_str,
)
from app.modules.anveshan.services.google_scholar_service import (
    parse_and_validate_google_scholar_url,
)
from app.modules.sama_veda.phd.models.enums import PhdResearchCentreType
from app.modules.sama_veda.phd.schemas.registry import (
    PhdResearchCentreCreate,
    PhdSupervisorCreate,
)

_ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
_SCOPUS_RE = re.compile(r"^\d{8,12}$")


@dataclass
class ValidatedImportRow:
    row_number: int
    entity_name: Optional[str]
    primary_identifier: Optional[str]
    validation_status: str  # VALID | WARNING | INVALID | DUPLICATE | REVIEW_REQUIRED
    proposed_action: str  # CREATE | REUSE_EXISTING | SKIP | REVIEW_REQUIRED
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    duplicate_match: Optional[Dict[str, Any]] = None
    normalized_payload: Dict[str, Any] = field(default_factory=dict)
    matched_entity_id: Optional[uuid.UUID] = None
    canonical_researcher_id: Optional[uuid.UUID] = None


def _parse_iso_date(raw: Any, field_label: str, errors: List[str]) -> Optional[date]:
    if raw is None or raw == "":
        return None
    if isinstance(raw, date):
        return raw
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        errors.append(f"{field_label} '{raw}' must be a valid YYYY-MM-DD date.")
        return None


def _format_pydantic_errors(exc: ValidationError) -> List[str]:
    out: List[str] = []
    for err in exc.errors():
        loc = ".".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "Invalid value")
        out.append(f"{loc}: {msg}" if loc else msg)
    return out


# ---------------------------------------------------------------------------
# 1. Research Centre Validation
# ---------------------------------------------------------------------------


def validate_research_centres(
    rows: List[ParsedImportRow], idx: ReferenceIndex
) -> List[ValidatedImportRow]:
    results: List[ValidatedImportRow] = []
    seen_codes: Dict[str, int] = {}
    seen_name_types: Dict[Tuple[str, str], int] = {}

    for row in rows:
        d = dict(row.data)
        errors: List[str] = []
        warnings: List[str] = list(row.formula_warnings)

        if row.unknown_columns:
            warnings.append(f"Unrecognized columns ignored: {', '.join(row.unknown_columns)}")

        raw_type = (d.get("centre_type") or PhdResearchCentreType.UNIVERSITY_DEPARTMENT.value)
        raw_type_norm = str(raw_type).strip().upper()
        try:
            centre_type_enum = PhdResearchCentreType(raw_type_norm)
        except ValueError:
            errors.append(
                f"Invalid centre_type '{raw_type}'. Allowed: UNIVERSITY_DEPARTMENT, AFFILIATED_COLLEGE_CENTRE, OTHER."
            )
            centre_type_enum = PhdResearchCentreType.UNIVERSITY_DEPARTMENT

        payload_candidate = {
            "name": d.get("name") or "",
            "centre_code": d.get("centre_code"),
            "centre_type": centre_type_enum,
            "city_or_campus": d.get("city_or_campus"),
        }
        try:
            schema_obj = PhdResearchCentreCreate(**payload_candidate)
        except ValidationError as exc:
            errors.extend(_format_pydantic_errors(exc))
            schema_obj = None

        name_val = schema_obj.name if schema_obj else (d.get("name") or None)
        code_val = schema_obj.centre_code if schema_obj else d.get("centre_code")
        campus_val = schema_obj.city_or_campus if schema_obj else d.get("city_or_campus")

        if (
            centre_type_enum == PhdResearchCentreType.AFFILIATED_COLLEGE_CENTRE
            and not campus_val
            and not errors
        ):
            warnings.append(
                "Campus/city is recommended for AFFILIATED_COLLEGE_CENTRE."
            )

        duplicate_match: Optional[Dict[str, Any]] = None
        matched_id: Optional[uuid.UUID] = None
        status_val = "VALID"
        proposed_action = "CREATE"

        if not errors and schema_obj is not None:
            n_name = norm_str(schema_obj.name)
            n_type = schema_obj.centre_type.value
            n_code = norm_str(schema_obj.centre_code) if schema_obj.centre_code else ""

            if n_code and n_code in seen_codes:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_codes[n_code],
                    "reason": f"Duplicate centre_code '{schema_obj.centre_code}' in uploaded file.",
                }
            elif (n_name, n_type) in seen_name_types:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_name_types[(n_name, n_type)],
                    "reason": f"Duplicate centre name '{schema_obj.name}' ({n_type}) in uploaded file.",
                }
            elif n_code and n_code in idx.centres_by_code:
                existing_rc = idx.centres_by_code[n_code]
                if norm_str(existing_rc.name) == n_name and existing_rc.centre_type == n_type:
                    status_val = "DUPLICATE"
                    proposed_action = "REUSE_EXISTING"
                    matched_id = existing_rc.id
                    duplicate_match = {
                        "scope": "DATABASE",
                        "existing_id": str(existing_rc.id),
                        "existing_name": existing_rc.name,
                        "reason": "Exact Research Centre already exists; existing record will be reused.",
                    }
                else:
                    status_val = "DUPLICATE"
                    proposed_action = "SKIP"
                    matched_id = existing_rc.id
                    duplicate_match = {
                        "scope": "DATABASE",
                        "existing_id": str(existing_rc.id),
                        "existing_name": existing_rc.name,
                        "reason": f"Centre code '{schema_obj.centre_code}' already belongs to '{existing_rc.name}'.",
                    }
            elif (n_name, n_type) in idx.centres_by_name_type:
                existing_rc = idx.centres_by_name_type[(n_name, n_type)]
                status_val = "DUPLICATE"
                proposed_action = "REUSE_EXISTING"
                matched_id = existing_rc.id
                duplicate_match = {
                    "scope": "DATABASE",
                    "existing_id": str(existing_rc.id),
                    "existing_name": existing_rc.name,
                    "reason": "Exact Research Centre (name + type) already exists; existing record will be reused.",
                }

            if n_code and n_code not in seen_codes:
                seen_codes[n_code] = row.row_number
            if (n_name, n_type) not in seen_name_types:
                seen_name_types[(n_name, n_type)] = row.row_number

        if errors:
            status_val = "INVALID"
            proposed_action = "SKIP"
        elif status_val == "VALID" and warnings:
            status_val = "WARNING"

        results.append(
            ValidatedImportRow(
                row_number=row.row_number,
                entity_name=name_val,
                primary_identifier=code_val or centre_type_enum.value,
                validation_status=status_val,
                proposed_action=proposed_action,
                errors=errors,
                warnings=warnings,
                duplicate_match=duplicate_match,
                normalized_payload={
                    "name": name_val,
                    "centre_code": code_val,
                    "centre_type": centre_type_enum.value,
                    "city_or_campus": campus_val,
                },
                matched_entity_id=matched_id,
            )
        )
    return results


# ---------------------------------------------------------------------------
# 2. Supervisor / Faculty Researcher Validation
# ---------------------------------------------------------------------------


def validate_supervisors(
    rows: List[ParsedImportRow], idx: ReferenceIndex
) -> List[ValidatedImportRow]:
    results: List[ValidatedImportRow] = []
    seen_codes: Dict[str, int] = {}
    seen_emails: Dict[str, int] = {}
    seen_name_phones: Dict[Tuple[str, str], int] = {}
    seen_name_dobs: Dict[Tuple[str, str], int] = {}

    for row in rows:
        d = dict(row.data)
        errors: List[str] = []
        warnings: List[str] = list(row.formula_warnings)

        if row.unknown_columns:
            warnings.append(f"Unrecognized columns ignored: {', '.join(row.unknown_columns)}")

        raw_cat = (d.get("faculty_category") or "SUPERVISOR")
        cat_norm = str(raw_cat).strip().upper()
        if cat_norm not in {"SUPERVISOR", "FACULTY_RESEARCHER"}:
            errors.append(
                f"Invalid faculty_category '{raw_cat}'. Allowed: SUPERVISOR, FACULTY_RESEARCHER."
            )
            cat_norm = "SUPERVISOR"

        dob = _parse_iso_date(d.get("date_of_birth"), "date_of_birth", errors)
        sup_date = _parse_iso_date(
            d.get("date_of_superannuation"), "date_of_superannuation", errors
        )

        raw_mode = str(d.get("subject_mode") or "").strip().upper()
        if raw_mode and raw_mode not in {"ADD", "REPLACE", "PRESERVE", "REMOVE"}:
            errors.append(
                f"Invalid subject_mode '{d.get('subject_mode')}'. Allowed: ADD, REPLACE, PRESERVE, REMOVE."
            )
            raw_mode = ""

        resolved_subjs, primary_subj, explicit_primary_subj, subj_errs, subj_warns, subj_ambig = idx.resolve_subjects_multi(
            d.get("subject_id"),
            d.get("subject_ref"),
            d.get("subject_ids"),
            d.get("subject_names"),
            None if raw_mode == "REMOVE" else d.get("primary_subject"),
        )
        errors.extend(subj_errs)
        warnings.extend(subj_warns)

        remove_mode_primary: Optional[Subject] = None
        if raw_mode == "REMOVE" and d.get("primary_subject"):
            p_raw = str(d.get("primary_subject")).strip()
            try:
                uuid.UUID(p_raw)
                remove_mode_primary, p_err, p_ambig = idx.resolve_subject(p_raw, None)
            except ValueError:
                remove_mode_primary, p_err, p_ambig = idx.resolve_subject(None, p_raw)
            if p_err:
                errors.append(f"Primary subject: {p_err}")
                subj_ambig = subj_ambig or p_ambig

        rc, rc_err, rc_ambig = idx.resolve_centre(
            d.get("research_centre_id"), d.get("centre_code_ref"), d.get("centre_ref")
        )
        if rc_err:
            errors.append(rc_err)

        scopus_id = (d.get("scopus_author_id") or "").strip() or None
        if scopus_id and not _SCOPUS_RE.match(scopus_id):
            errors.append("scopus_author_id must be an 8 to 12-digit numeric identifier.")
        elif scopus_id and scopus_id in idx.verified_scopus_ids:
            warnings.append(
                f"Scopus Author ID '{scopus_id}' is already verified on another profile; manual verification required."
            )

        orcid = (d.get("orcid") or "").strip() or None
        if orcid and not _ORCID_RE.match(orcid):
            errors.append("orcid must follow the standard 0000-0000-0000-0000 format.")

        gs_url = (d.get("google_scholar_url") or "").strip() or None
        if gs_url:
            try:
                gs_url, _ = parse_and_validate_google_scholar_url(gs_url)
            except Exception as exc:
                errors.append(f"google_scholar_url: {exc}")

        schema_obj: Optional[PhdSupervisorCreate] = None
        if not errors:
            try:
                schema_obj = PhdSupervisorCreate(
                    full_name=d.get("full_name") or "",
                    faculty_category=cat_norm,  # type: ignore[arg-type]
                    designation=d.get("designation"),
                    employee_or_faculty_code=d.get("employee_or_faculty_code"),
                    date_of_birth=dob,
                    date_of_superannuation=sup_date,
                    superannuation_override_reason=d.get("superannuation_override_reason"),
                    email=d.get("email"),
                    phone=d.get("phone"),
                    subject_id=primary_subj.id if primary_subj else None,
                    subject_ids=[s.id for s in resolved_subjs],
                    research_centre_id=rc.id if rc else None,
                    campus_or_college=d.get("campus_or_college") or (rc.city_or_campus if rc else None),
                    affiliation_name=d.get("affiliation_name"),
                    academic_qualifications=d.get("academic_qualifications"),
                    research_expertise=d.get("research_expertise"),
                    research_interests=d.get("research_interests"),
                    photo_url=d.get("photo_url"),
                )
            except ValidationError as exc:
                errors.extend(_format_pydantic_errors(exc))

        if (
            not errors
            and cat_norm == "SUPERVISOR"
            and not (schema_obj.phone if schema_obj else d.get("phone"))
        ):
            warnings.append(
                "Phone number is omitted (optional in backend, but required by Supervisor UI form)."
            )

        status_val = "VALID"
        proposed_action = "CREATE"
        duplicate_match: Optional[Dict[str, Any]] = None
        matched_id: Optional[uuid.UUID] = None
        canon_id: Optional[uuid.UUID] = None

        if not errors and schema_obj is not None:
            n_name = norm_str(schema_obj.full_name)
            n_code = norm_str(schema_obj.employee_or_faculty_code)
            n_email = norm_str(str(schema_obj.email) if schema_obj.email else None)
            n_phone = digits_only(schema_obj.phone)
            dob_key = schema_obj.date_of_birth.isoformat() if schema_obj.date_of_birth else ""

            if n_code and n_code in seen_codes:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_codes[n_code],
                    "reason": f"Duplicate employee_or_faculty_code '{schema_obj.employee_or_faculty_code}' in file.",
                }
            elif n_email and n_email in seen_emails:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_emails[n_email],
                    "reason": f"Duplicate email '{schema_obj.email}' in file.",
                }
            elif n_phone and (n_name, n_phone) in seen_name_phones:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_name_phones[(n_name, n_phone)],
                    "reason": "Duplicate full_name + phone in file.",
                }
            elif dob_key and (n_name, dob_key) in seen_name_dobs:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_name_dobs[(n_name, dob_key)],
                    "reason": "Duplicate full_name + date_of_birth in file.",
                }
            elif n_code and n_code in idx.supervisors_by_code:
                ex = idx.supervisors_by_code[n_code]
                status_val = "DUPLICATE"
                proposed_action = "REUSE_EXISTING"
                matched_id = ex.id
                canon_id = ex.id
                duplicate_match = {
                    "scope": "DATABASE",
                    "existing_id": str(ex.id),
                    "existing_name": ex.full_name,
                    "reason": f"Matched existing supervisor by employee code '{ex.employee_or_faculty_code}'.",
                }
            elif n_email and n_email in idx.supervisors_by_email:
                ex_list = idx.supervisors_by_email[n_email]
                ex = ex_list[0]
                status_val = "DUPLICATE"
                proposed_action = "REUSE_EXISTING" if len(ex_list) == 1 else "REVIEW_REQUIRED"
                matched_id = ex.id
                canon_id = ex.id
                duplicate_match = {
                    "scope": "DATABASE",
                    "existing_id": str(ex.id),
                    "existing_name": ex.full_name,
                    "reason": f"Matched existing supervisor by email '{ex.email}'.",
                }
            else:
                same_name = idx.supervisors_by_name.get(n_name, [])
                matched_strong = None
                for ex in same_name:
                    if n_phone and digits_only(ex.phone) == n_phone:
                        matched_strong = ex
                        break
                    if schema_obj.date_of_birth and ex.date_of_birth == schema_obj.date_of_birth:
                        matched_strong = ex
                        break
                if matched_strong is not None:
                    status_val = "DUPLICATE"
                    proposed_action = "REUSE_EXISTING"
                    matched_id = matched_strong.id
                    canon_id = matched_strong.id
                    duplicate_match = {
                        "scope": "DATABASE",
                        "existing_id": str(matched_strong.id),
                        "existing_name": matched_strong.full_name,
                        "reason": "Matched existing supervisor by full_name + phone/DOB.",
                    }
                elif same_name and not n_code and not n_email:
                    status_val = "REVIEW_REQUIRED"
                    proposed_action = "REVIEW_REQUIRED"
                    duplicate_match = {
                        "scope": "DATABASE",
                        "existing_id": str(same_name[0].id),
                        "existing_name": same_name[0].full_name,
                        "reason": (
                            f"Ambiguous match: {len(same_name)} existing supervisor(s) named "
                            f"'{schema_obj.full_name}' found without employee code or email."
                        ),
                    }

            if n_code and n_code not in seen_codes:
                seen_codes[n_code] = row.row_number
            if n_email and n_email not in seen_emails:
                seen_emails[n_email] = row.row_number
            if n_phone and (n_name, n_phone) not in seen_name_phones:
                seen_name_phones[(n_name, n_phone)] = row.row_number
            if dob_key and (n_name, dob_key) not in seen_name_dobs:
                seen_name_dobs[(n_name, dob_key)] = row.row_number

        final_subjects = list(resolved_subjs)
        final_primary = primary_subj
        effective_mode = raw_mode or "CREATE"
        existing_sup_id_for_update: Optional[str] = None

        if (
            not errors
            and proposed_action == "REUSE_EXISTING"
            and matched_id is not None
            and matched_id in idx.supervisors_by_id
        ):
            ex_sup = idx.supervisors_by_id[matched_id]
            existing_subjs = list(idx.supervisor_subjects_by_sup.get(ex_sup.id, []))
            existing_ids_set = {s.id for s in existing_subjs}
            existing_primary_id = ex_sup.subject_id

            if raw_mode:
                effective_mode = raw_mode
            elif resolved_subjs or explicit_primary_subj:
                effective_mode = "ADD"
            else:
                effective_mode = "PRESERVE"

            if effective_mode == "PRESERVE":
                final_subjects = existing_subjs
                final_primary = idx.subjects_by_id.get(existing_primary_id) if existing_primary_id else None
            elif effective_mode == "ADD":
                final_subjects = list(existing_subjs)
                seen_ex = set(existing_ids_set)
                for s in resolved_subjs:
                    if s.id not in seen_ex:
                        seen_ex.add(s.id)
                        final_subjects.append(s)
                if explicit_primary_subj is not None:
                    final_primary = explicit_primary_subj
                elif existing_primary_id is not None and existing_primary_id in idx.subjects_by_id:
                    final_primary = idx.subjects_by_id[existing_primary_id]
                else:
                    final_primary = final_subjects[0] if final_subjects else None
            elif effective_mode == "REPLACE":
                final_subjects = list(resolved_subjs)
                final_ids_set = {s.id for s in final_subjects}
                if explicit_primary_subj is not None:
                    final_primary = explicit_primary_subj
                elif existing_primary_id is not None and existing_primary_id in final_ids_set:
                    final_primary = idx.subjects_by_id.get(existing_primary_id)
                elif existing_primary_id is not None and final_subjects:
                    errors.append(
                        "Replacing subjects would remove the existing primary subject; specify primary_subject from the new subject list."
                    )
                else:
                    final_primary = None
            elif effective_mode == "REMOVE":
                remove_ids_set = {s.id for s in resolved_subjs}
                final_subjects = [s for s in existing_subjs if s.id not in remove_ids_set]
                final_ids_set = {s.id for s in final_subjects}
                if remove_mode_primary is not None:
                    if remove_mode_primary.id not in final_ids_set:
                        errors.append(
                            f"Primary subject '{remove_mode_primary.name}' must remain in the supervisor's assigned subjects after removal."
                        )
                    else:
                        final_primary = remove_mode_primary
                elif existing_primary_id is not None:
                    if existing_primary_id in remove_ids_set:
                        if final_subjects:
                            errors.append(
                                "Cannot remove the current primary subject without specifying a new primary_subject from the remaining subjects."
                            )
                        else:
                            final_primary = None
                    else:
                        final_primary = idx.subjects_by_id.get(existing_primary_id)
                else:
                    final_primary = None

            if not errors:
                new_ids_set = {s.id for s in final_subjects}
                new_prim_id = final_primary.id if final_primary else None
                if new_ids_set != existing_ids_set or new_prim_id != existing_primary_id:
                    status_val = "WARNING" if warnings else "VALID"
                    proposed_action = "UPDATE_SUBJECTS"
                    existing_sup_id_for_update = str(ex_sup.id)
                    if duplicate_match:
                        duplicate_match["reason"] = (
                            f"{duplicate_match.get('reason', '')} Updating subjects (mode: {effective_mode})."
                        ).strip()
                else:
                    if duplicate_match:
                        duplicate_match["reason"] = (
                            f"{duplicate_match.get('reason', '')} Subjects already match existing record (no changes)."
                        ).strip()

        if errors:
            if (subj_ambig or rc_ambig) and len(errors) == 1:
                status_val = "REVIEW_REQUIRED"
                proposed_action = "REVIEW_REQUIRED"
            else:
                status_val = "INVALID"
                proposed_action = "SKIP"
        elif status_val == "VALID" and warnings:
            status_val = "WARNING"

        # Sanitized payload (omit private DOB/phone from preview summary; kept for execution in normalized_payload)
        norm_payload = {
            "faculty_category": cat_norm,
            "full_name": schema_obj.full_name if schema_obj else d.get("full_name"),
            "designation": schema_obj.designation if schema_obj else d.get("designation"),
            "employee_or_faculty_code": schema_obj.employee_or_faculty_code if schema_obj else d.get("employee_or_faculty_code"),
            "date_of_birth": schema_obj.date_of_birth.isoformat() if (schema_obj and schema_obj.date_of_birth) else None,
            "date_of_superannuation": schema_obj.date_of_superannuation.isoformat() if (schema_obj and schema_obj.date_of_superannuation) else None,
            "superannuation_override_reason": schema_obj.superannuation_override_reason if schema_obj else None,
            "email": str(schema_obj.email) if (schema_obj and schema_obj.email) else None,
            "phone": schema_obj.phone if schema_obj else None,
            "subject_id": str(final_primary.id) if final_primary else None,
            "primary_subject_name": final_primary.name if final_primary else None,
            "subject_ids": [str(s.id) for s in final_subjects],
            "subject_names": [s.name for s in final_subjects],
            "subject_mode": effective_mode,
            "existing_supervisor_id": existing_sup_id_for_update,
            "research_centre_id": str(rc.id) if rc else None,
            "campus_or_college": schema_obj.campus_or_college if schema_obj else d.get("campus_or_college"),
            "affiliation_name": schema_obj.affiliation_name if schema_obj else d.get("affiliation_name"),
            "academic_qualifications": schema_obj.academic_qualifications if schema_obj else d.get("academic_qualifications"),
            "research_expertise": schema_obj.research_expertise if schema_obj else d.get("research_expertise"),
            "research_interests": schema_obj.research_interests if schema_obj else d.get("research_interests"),
            "photo_url": schema_obj.photo_url if schema_obj else d.get("photo_url"),
            "scopus_author_id": scopus_id,
            "orcid": orcid,
            "google_scholar_url": gs_url,
            "wos_researcher_id": d.get("wos_researcher_id"),
            "vidwan_id": d.get("vidwan_id"),
        }

        results.append(
            ValidatedImportRow(
                row_number=row.row_number,
                entity_name=norm_payload["full_name"],
                primary_identifier=norm_payload["employee_or_faculty_code"] or norm_payload["email"],
                validation_status=status_val,
                proposed_action=proposed_action,
                errors=errors,
                warnings=warnings,
                duplicate_match=duplicate_match,
                normalized_payload=norm_payload,
                matched_entity_id=matched_id,
                canonical_researcher_id=canon_id,
            )
        )
    return results


# ---------------------------------------------------------------------------
# 3. Research Scholar Validation
# ---------------------------------------------------------------------------


def validate_research_scholars(
    rows: List[ParsedImportRow], idx: ReferenceIndex
) -> List[ValidatedImportRow]:
    results: List[ValidatedImportRow] = []
    seen_reg_nos: Dict[str, int] = {}
    seen_emails: Dict[str, int] = {}

    for row in rows:
        d = dict(row.data)
        errors: List[str] = []
        warnings: List[str] = list(row.formula_warnings)

        if row.unknown_columns:
            warnings.append(f"Unrecognized columns ignored: {', '.join(row.unknown_columns)}")

        reg_date = _parse_iso_date(d.get("registration_date"), "registration_date", errors)
        award_date = _parse_iso_date(
            d.get("award_or_completion_date"), "award_or_completion_date", errors
        )

        raw_status = (d.get("research_status") or ScholarResearchStatus.REGISTERED.value)
        status_norm = str(raw_status).strip().upper()
        try:
            research_status_enum = ScholarResearchStatus(status_norm)
        except ValueError:
            errors.append(
                f"Invalid research_status '{raw_status}'. Allowed: {', '.join(s.value for s in ScholarResearchStatus)}."
            )
            research_status_enum = ScholarResearchStatus.REGISTERED

        subj, subj_err, subj_ambig = idx.resolve_subject(
            d.get("subject_id"), d.get("subject_ref")
        )
        if subj_err:
            errors.append(subj_err)

        rc, rc_err, rc_ambig = idx.resolve_centre(
            d.get("research_centre_id"), d.get("centre_code_ref"), d.get("centre_ref")
        )
        if rc_err:
            errors.append(rc_err)

        sup, sup_err, sup_ambig = idx.resolve_supervisor(
            d.get("supervisor_id"),
            d.get("supervisor_code_ref"),
            d.get("supervisor_email_ref"),
            d.get("supervisor_ref"),
        )
        if sup_err:
            errors.append(sup_err)

        scopus_id = (d.get("scopus_author_id") or "").strip() or None
        if scopus_id and not _SCOPUS_RE.match(scopus_id):
            errors.append("scopus_author_id must be an 8 to 12-digit numeric identifier.")
        elif scopus_id and scopus_id in idx.verified_scopus_ids:
            warnings.append(
                f"Scopus Author ID '{scopus_id}' is already verified on another profile; manual verification required."
            )

        email_val = (d.get("email") or "").strip() or None
        if email_val and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email_val):
            errors.append("email must be a valid email address.")

        phone_val = (d.get("contact_number") or "").strip() or None
        if phone_val:
            if not re.match(r"^[0-9+\-\s()]+$", phone_val):
                errors.append("phone may only contain digits, spaces, '+', '-', or parentheses.")
            else:
                digs = digits_only(phone_val)
                if len(digs) < 10 or len(digs) > 15:
                    errors.append("phone must contain 10 to 15 digits.")

        schema_obj: Optional[ResearchScholarCreateRequest] = None
        if not errors:
            try:
                schema_obj = ResearchScholarCreateRequest(
                    full_name=d.get("full_name") or "",
                    registration_number=d.get("registration_number"),
                    university_roll_number=d.get("university_roll_number"),
                    email=email_val,
                    contact_number=phone_val,
                    department=d.get("department") or (subj.name if subj else None),
                    subject_id=subj.id if subj else None,
                    research_centre_id=rc.id if rc else (sup.research_centre_id if sup else None),
                    campus_or_college=d.get("campus_or_college") or (rc.city_or_campus if rc else None),
                    supervisor_id=sup.id if sup else None,
                    co_supervisor_name=d.get("co_supervisor_name"),
                    batch=d.get("batch"),
                    registration_date=reg_date,
                    research_title=d.get("research_title"),
                    research_area=d.get("research_area"),
                    profile_photo_url=d.get("profile_photo_url"),
                    research_status=research_status_enum,
                    award_or_completion_date=award_date,
                    scopus_author_id=scopus_id,
                    verify_scopus_immediately=False,
                    is_public_enabled=False,
                )
            except ValidationError as exc:
                errors.extend(_format_pydantic_errors(exc))

        status_val = "VALID"
        proposed_action = "CREATE"
        duplicate_match: Optional[Dict[str, Any]] = None
        matched_id: Optional[uuid.UUID] = None
        canon_id: Optional[uuid.UUID] = None

        if not errors and schema_obj is not None:
            n_reg = norm_str(schema_obj.registration_number)
            n_email = norm_str(schema_obj.email)
            n_roll = norm_str(schema_obj.university_roll_number)

            if n_reg and n_reg in seen_reg_nos:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_reg_nos[n_reg],
                    "reason": f"Duplicate registration_number '{schema_obj.registration_number}' in file.",
                }
            elif n_email and n_email in seen_emails and not n_reg:
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                duplicate_match = {
                    "scope": "FILE",
                    "matched_row": seen_emails[n_email],
                    "reason": f"Duplicate email '{schema_obj.email}' in file.",
                }
            elif n_reg and n_reg in idx.applicant_profiles_by_reg:
                ex_ap = idx.applicant_profiles_by_reg[n_reg]
                status_val = "DUPLICATE"
                proposed_action = "REUSE_EXISTING"
                matched_id = ex_ap.id
                canon_id = ex_ap.id
                duplicate_match = {
                    "scope": "DATABASE",
                    "existing_id": str(ex_ap.id),
                    "existing_reg_no": ex_ap.phd_registration_number,
                    "reason": f"Matched existing Scholar profile by registration_number '{ex_ap.phd_registration_number}'.",
                }
            elif n_reg and n_reg in idx.candidates_by_reg:
                ex_cand = idx.candidates_by_reg[n_reg]
                status_val = "DUPLICATE"
                proposed_action = "SKIP"
                matched_id = ex_cand.id
                duplicate_match = {
                    "scope": "DATABASE",
                    "existing_id": str(ex_cand.id),
                    "existing_reg_no": ex_cand.registration_number,
                    "reason": f"Registration number '{ex_cand.registration_number}' already exists in SAMIKSHA Ph.D. Process Tracking.",
                }
            elif not n_reg and (
                (n_email and n_email in idx.applicant_profiles_by_email)
                or (n_roll and n_roll in idx.applicant_profiles_by_roll)
            ):
                status_val = "REVIEW_REQUIRED"
                proposed_action = "REVIEW_REQUIRED"
                duplicate_match = {
                    "scope": "DATABASE",
                    "reason": "Potential existing scholar match by email or university_roll_number without phd_registration_number; manual review required.",
                }

            if n_reg and n_reg not in seen_reg_nos:
                seen_reg_nos[n_reg] = row.row_number
            if n_email and n_email not in seen_emails:
                seen_emails[n_email] = row.row_number

        if errors:
            if (subj_ambig or rc_ambig or sup_ambig) and len(errors) == 1:
                status_val = "REVIEW_REQUIRED"
                proposed_action = "REVIEW_REQUIRED"
            else:
                status_val = "INVALID"
                proposed_action = "SKIP"
        elif status_val == "VALID" and warnings:
            status_val = "WARNING"

        norm_payload = {
            "full_name": schema_obj.full_name if schema_obj else d.get("full_name"),
            "registration_number": schema_obj.registration_number if schema_obj else d.get("registration_number"),
            "university_roll_number": schema_obj.university_roll_number if schema_obj else d.get("university_roll_number"),
            "email": schema_obj.email if schema_obj else email_val,
            "contact_number": schema_obj.contact_number if schema_obj else phone_val,
            "department": schema_obj.department if schema_obj else d.get("department"),
            "subject_id": str(subj.id) if subj else None,
            "research_centre_id": str(schema_obj.research_centre_id) if (schema_obj and schema_obj.research_centre_id) else None,
            "campus_or_college": schema_obj.campus_or_college if schema_obj else d.get("campus_or_college"),
            "supervisor_id": str(sup.id) if sup else None,
            "co_supervisor_name": schema_obj.co_supervisor_name if schema_obj else d.get("co_supervisor_name"),
            "batch": schema_obj.batch if schema_obj else d.get("batch"),
            "registration_date": schema_obj.registration_date.isoformat() if (schema_obj and schema_obj.registration_date) else None,
            "research_title": schema_obj.research_title if schema_obj else d.get("research_title"),
            "research_area": schema_obj.research_area if schema_obj else d.get("research_area"),
            "profile_photo_url": schema_obj.profile_photo_url if schema_obj else d.get("profile_photo_url"),
            "research_status": research_status_enum.value,
            "award_or_completion_date": schema_obj.award_or_completion_date.isoformat() if (schema_obj and schema_obj.award_or_completion_date) else None,
            "scopus_author_id": scopus_id,
        }

        results.append(
            ValidatedImportRow(
                row_number=row.row_number,
                entity_name=norm_payload["full_name"],
                primary_identifier=norm_payload["registration_number"]
                or norm_payload["university_roll_number"]
                or norm_payload["email"],
                validation_status=status_val,
                proposed_action=proposed_action,
                errors=errors,
                warnings=warnings,
                duplicate_match=duplicate_match,
                normalized_payload=norm_payload,
                matched_entity_id=matched_id,
                canonical_researcher_id=canon_id,
            )
        )
    return results
