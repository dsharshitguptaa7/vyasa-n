"""Constants, security limits, and formula-injection helpers for SHODHSETU bulk import."""
from __future__ import annotations

from typing import Any, Dict, Set

ENTITY_RESEARCH_CENTRE = "RESEARCH_CENTRE"
ENTITY_SUPERVISOR = "SUPERVISOR"
ENTITY_RESEARCH_SCHOLAR = "RESEARCH_SCHOLAR"

VALID_ENTITY_TYPES: Set[str] = {
    ENTITY_RESEARCH_CENTRE,
    ENTITY_SUPERVISOR,
    ENTITY_RESEARCH_SCHOLAR,
}

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMPORT_ROWS = 1000

ALLOWED_XLSX_MIME_TYPES: Set[str] = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/octet-stream",
    "application/zip",
    "",
}
ALLOWED_JSON_MIME_TYPES: Set[str] = {
    "application/json",
    "text/json",
    "text/plain",
    "application/octet-stream",
    "",
}

# Client-supplied system/audit keys that must never be trusted from imports
STRIPPED_SYSTEM_FIELDS: Set[str] = {
    "id",
    "user_id",
    "created_by_user_id",
    "updated_by_user_id",
    "created_at",
    "updated_at",
    "approved_by_user_id",
    "approved_at",
    "verified_by_user_id",
    "verified_at",
    "vyasa_user_id",
    "applicant_profile_id",
    "phd_candidate_id",
    "password",
    "password_hash",
    "otp",
    "token",
}

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_spreadsheet_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula injection when exporting Excel files."""
    if value is None:
        return ""
    if isinstance(value, (int, float, bool)):
        return value
    text_val = str(value)
    if text_val and text_val[0] in _FORMULA_PREFIXES:
        return "'" + text_val
    return text_val


def has_formula_prefix(value: Any) -> bool:
    """Detect unsafe leading formula characters in uploaded text cells."""
    if not isinstance(value, str):
        return False
    stripped = value.lstrip()
    if not stripped:
        return False
    # Allow negative numbers only if strictly numeric, reject formula expressions
    if stripped[0] in ("=", "@", "\t", "\r"):
        return True
    if stripped[0] == "+" and not stripped[1:].replace(" ", "").replace("-", "").isdigit():
        return True
    if stripped[0] == "-" and not stripped[1:].isdigit():
        return True
    return False


# Header aliases per entity (lowercase normalized key -> canonical field name)
CENTRE_FIELD_ALIASES: Dict[str, str] = {
    "name": "name",
    "centre_name": "name",
    "research_centre_name": "name",
    "centre_code": "centre_code",
    "code": "centre_code",
    "centre_type": "centre_type",
    "type": "centre_type",
    "city_or_campus": "city_or_campus",
    "campus": "city_or_campus",
    "city": "city_or_campus",
    "campus_or_college": "city_or_campus",
}

SUPERVISOR_FIELD_ALIASES: Dict[str, str] = {
    "faculty_category": "faculty_category",
    "category": "faculty_category",
    "full_name": "full_name",
    "name": "full_name",
    "supervisor_name": "full_name",
    "designation": "designation",
    "employee_or_faculty_code": "employee_or_faculty_code",
    "employee_code": "employee_or_faculty_code",
    "faculty_code": "employee_or_faculty_code",
    "email": "email",
    "phone": "phone",
    "mobile": "phone",
    "contact_number": "phone",
    "date_of_birth": "date_of_birth",
    "dob": "date_of_birth",
    "date_of_superannuation": "date_of_superannuation",
    "superannuation_date": "date_of_superannuation",
    "superannuation_override_reason": "superannuation_override_reason",
    "subject_id": "subject_id",
    "subject_ids": "subject_ids",
    "subject": "subject_ref",
    "subject_name": "subject_ref",
    "subject_names": "subject_names",
    "subjects": "subject_names",
    "subject_ref": "subject_ref",
    "department": "subject_ref",
    "primary_subject": "primary_subject",
    "primary_subject_name": "primary_subject",
    "primary_subject_id": "primary_subject",
    "subject_mode": "subject_mode",
    "subjects_mode": "subject_mode",
    "research_centre_id": "research_centre_id",
    "research_centre": "centre_ref",
    "research_centre_name": "centre_ref",
    "centre_code": "centre_code_ref",
    "centre_ref": "centre_ref",
    "campus": "campus_or_college",
    "campus_or_college": "campus_or_college",
    "affiliation": "affiliation_name",
    "affiliation_name": "affiliation_name",
    "qualifications": "academic_qualifications",
    "academic_qualifications": "academic_qualifications",
    "expertise": "research_expertise",
    "research_expertise": "research_expertise",
    "research_interests": "research_interests",
    "interests": "research_interests",
    "photo_url": "photo_url",
    "scopus_author_id": "scopus_author_id",
    "scopus_id": "scopus_author_id",
    "orcid": "orcid",
    "google_scholar_url": "google_scholar_url",
    "wos_researcher_id": "wos_researcher_id",
    "vidwan_id": "vidwan_id",
}

SCHOLAR_FIELD_ALIASES: Dict[str, str] = {
    "full_name": "full_name",
    "scholar_name": "full_name",
    "name": "full_name",
    "email": "email",
    "phone": "contact_number",
    "contact_number": "contact_number",
    "mobile": "contact_number",
    "phd_registration_number": "registration_number",
    "registration_number": "registration_number",
    "university_roll_number": "university_roll_number",
    "roll_number": "university_roll_number",
    "subject_id": "subject_id",
    "subject": "subject_ref",
    "subject_name": "subject_ref",
    "subject_ref": "subject_ref",
    "department": "department",
    "research_centre_id": "research_centre_id",
    "research_centre": "centre_ref",
    "research_centre_name": "centre_ref",
    "centre_code": "centre_code_ref",
    "centre_ref": "centre_ref",
    "campus": "campus_or_college",
    "campus_or_college": "campus_or_college",
    "supervisor_id": "supervisor_id",
    "supervisor": "supervisor_ref",
    "supervisor_name": "supervisor_ref",
    "supervisor_code": "supervisor_code_ref",
    "supervisor_email": "supervisor_email_ref",
    "supervisor_ref": "supervisor_ref",
    "co_supervisor_name": "co_supervisor_name",
    "admission_batch": "batch",
    "batch": "batch",
    "registration_date": "registration_date",
    "research_title": "research_title",
    "research_area": "research_area",
    "research_status": "research_status",
    "award_date": "award_or_completion_date",
    "completion_date": "award_or_completion_date",
    "award_or_completion_date": "award_or_completion_date",
    "photo_url": "profile_photo_url",
    "profile_photo_url": "profile_photo_url",
    "scopus_author_id": "scopus_author_id",
    "scopus_id": "scopus_author_id",
}
