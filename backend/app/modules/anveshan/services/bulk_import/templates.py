"""
Excel (.xlsx) template, JSON sample, and validation error report generators
for SHODHSETU Bulk Entry. All exported cells are sanitized against formula injection.
"""
from __future__ import annotations

from io import BytesIO
import json
from typing import Any, Dict, List, Tuple

from app.modules.anveshan.bulk_import_models import AnveshanImportBatch
from app.modules.anveshan.services.bulk_import.constants import (
    ENTITY_RESEARCH_CENTRE,
    ENTITY_RESEARCH_SCHOLAR,
    ENTITY_SUPERVISOR,
    sanitize_spreadsheet_cell,
)
from app.modules.sama_veda.phd.exceptions import PhdValidationError

_TEMPLATE_SPECS: Dict[str, Dict[str, Any]] = {
    ENTITY_RESEARCH_CENTRE: {
        "filename_base": "shodhsetu_research_centres_template",
        "headers": ["name", "centre_code", "centre_type", "city_or_campus"],
        "example": [
            "School of Engineering and Technology",
            "RC-UIET",
            "UNIVERSITY_DEPARTMENT",
            "Main Campus, Kanpur",
        ],
        "instructions": [
            ["Field", "Required", "Allowed Values / Format", "Notes"],
            ["name", "Mandatory", "Text (min 2, max 255 chars)", "Unique per centre_type (case-insensitive)"],
            ["centre_code", "Optional", "Text (max 40 chars)", "Globally unique if provided"],
            [
                "centre_type",
                "Optional (default UNIVERSITY_DEPARTMENT)",
                "UNIVERSITY_DEPARTMENT | AFFILIATED_COLLEGE_CENTRE | OTHER",
                "Exact enum value",
            ],
            [
                "city_or_campus",
                "Optional (recommended for AFFILIATED_COLLEGE_CENTRE)",
                "Text (max 120 chars)",
                "Campus or affiliated college city/name",
            ],
        ],
        "json_sample": [
            {
                "name": "School of Engineering and Technology",
                "centre_code": "RC-UIET",
                "centre_type": "UNIVERSITY_DEPARTMENT",
                "city_or_campus": "Main Campus, Kanpur",
            }
        ],
    },
    ENTITY_SUPERVISOR: {
        "filename_base": "shodhsetu_supervisors_template",
        "headers": [
            "faculty_category",
            "full_name",
            "designation",
            "employee_or_faculty_code",
            "email",
            "phone",
            "date_of_birth",
            "date_of_superannuation",
            "subject_names",
            "primary_subject",
            "subject_mode",
            "centre_code",
            "research_centre_name",
            "campus_or_college",
            "affiliation_name",
            "academic_qualifications",
            "research_expertise",
            "research_interests",
            "photo_url",
            "scopus_author_id",
            "orcid",
            "google_scholar_url",
            "wos_researcher_id",
            "vidwan_id",
        ],
        "example": [
            "SUPERVISOR",
            "Dr. Arvind Kumar Sharma",
            "Professor",
            "FAC-1042",
            "arvind.sharma@csjmu.ac.in",
            "9876543210",
            "1975-05-14",
            "",
            "Mathematics; Physics; Computer Science",
            "Mathematics",
            "ADD",
            "RC-UIET",
            "",
            "Main Campus, Kanpur",
            "CSJM University, Kanpur",
            "Ph.D. (CSE), M.Tech",
            "Machine Learning, Distributed Systems",
            "AI in Healthcare, Cloud Security",
            "",
            "57201234567",
            "0000-0002-1825-0097",
            "https://scholar.google.com/citations?user=ExampleUser1",
            "",
            "",
        ],
        "instructions": [
            ["Field", "Required", "Allowed Values / Format", "Notes"],
            ["full_name", "Mandatory", "Text (min 2, max 200 chars)", "Supervisor / Faculty full name"],
            ["faculty_category", "Optional (default SUPERVISOR)", "SUPERVISOR | FACULTY_RESEARCHER", ""],
            ["employee_or_faculty_code", "Optional", "Text (max 64 chars)", "Globally unique if provided"],
            ["email", "Optional", "Valid email", "Unique if provided; no login account auto-created"],
            ["phone", "Optional (warning if omitted for SUPERVISOR)", "10-15 digits", "Never exposed publicly"],
            ["date_of_birth", "Optional", "YYYY-MM-DD (1920..today)", "Auto-calculates superannuation at age 62"],
            ["date_of_superannuation", "Optional", "YYYY-MM-DD (> DOB)", "Leave blank to auto-calculate"],
            ["subject_names / subject_name / subject_id", "Optional", "Semicolon (;) or pipe (|) separated Subject names, codes, or UUIDs (JSON: subject_names[] / subject_ids[])", "Legacy scalar subject_name/subject_id still supported"],
            ["primary_subject", "Optional", "Exact Subject name, code, or UUID (must be in assigned subjects)", "Defaults to first subject for new records; preserved on updates if omitted"],
            ["subject_mode", "Optional (default ADD on existing)", "ADD | REPLACE | PRESERVE | REMOVE", "Controls how existing supervisor subjects are updated"],
            ["centre_code / research_centre_name / research_centre_id", "Optional", "Existing centre code, name, or UUID", "Must exist in Research Centres"],
            ["scopus_author_id", "Optional", "8-12 digits", "Linked as PENDING_VERIFICATION"],
            ["orcid", "Optional", "0000-0000-0000-0000", "Stored in extended profile"],
            ["google_scholar_url", "Optional", "https://scholar.google.*/citations?user=...", "SSRF-validated URL"],
        ],
        "json_sample": [
            {
                "faculty_category": "SUPERVISOR",
                "full_name": "Dr. Arvind Kumar Sharma",
                "designation": "Professor",
                "employee_or_faculty_code": "FAC-1042",
                "email": "arvind.sharma@csjmu.ac.in",
                "phone": "9876543210",
                "date_of_birth": "1975-05-14",
                "subject_names": ["Mathematics", "Physics", "Computer Science"],
                "primary_subject": "Mathematics",
                "centre_code": "RC-UIET",
                "campus_or_college": "Main Campus, Kanpur",
                "affiliation_name": "CSJM University, Kanpur",
                "academic_qualifications": "Ph.D. (CSE), M.Tech",
                "research_expertise": "Machine Learning, Distributed Systems",
                "research_interests": "AI in Healthcare, Cloud Security",
                "scopus_author_id": "57201234567",
                "orcid": "0000-0002-1825-0097",
                "google_scholar_url": "https://scholar.google.com/citations?user=ExampleUser1",
            }
        ],
    },
    ENTITY_RESEARCH_SCHOLAR: {
        "filename_base": "shodhsetu_research_scholars_template",
        "headers": [
            "full_name",
            "email",
            "phone",
            "phd_registration_number",
            "university_roll_number",
            "subject_name",
            "department",
            "centre_code",
            "research_centre_name",
            "supervisor_code",
            "supervisor_name",
            "co_supervisor_name",
            "admission_batch",
            "registration_date",
            "research_title",
            "research_area",
            "research_status",
            "award_or_completion_date",
            "photo_url",
            "scopus_author_id",
        ],
        "example": [
            "Ananya Verma",
            "ananya.verma@example.edu",
            "9812345678",
            "PHD-2024-CS-019",
            "CSJMU240019",
            "Computer Science & Engineering",
            "Computer Science & Engineering",
            "RC-UIET",
            "",
            "FAC-1042",
            "",
            "",
            "2024",
            "2024-08-15",
            "Federated Learning for Privacy-Preserving Medical Diagnostics",
            "Federated Learning",
            "IN_PROGRESS",
            "",
            "",
            "57209998887",
        ],
        "instructions": [
            ["Field", "Required", "Allowed Values / Format", "Notes"],
            ["full_name", "Mandatory", "Text (min 2, max 200 chars)", "Scholar full name"],
            ["phd_registration_number", "Optional (recommended)", "Text (max 100 chars)", "Checked for uniqueness across ApplicantProfile & PhdCandidate"],
            ["university_roll_number", "Optional", "Text (max 100 chars)", ""],
            ["email", "Optional", "Valid email", "No login account is created automatically"],
            ["phone", "Optional", "10-15 digits", "Never exposed publicly"],
            ["subject_name / subject_id", "Optional", "Existing active Subject name, code, or UUID", ""],
            ["centre_code / research_centre_name / research_centre_id", "Optional", "Existing centre", "Inherits from supervisor if omitted"],
            ["supervisor_code / supervisor_email / supervisor_name / supervisor_id", "Optional", "Existing active Supervisor", "Ambiguous names marked REVIEW_REQUIRED"],
            ["research_status", "Optional (default REGISTERED)", "REGISTERED | COURSEWORK | IN_PROGRESS | THESIS_SUBMITTED | AWARDED | COMPLETED | DISCONTINUED", ""],
            ["registration_date / award_or_completion_date", "Optional", "YYYY-MM-DD", "award_or_completion_date >= registration_date"],
            ["scopus_author_id", "Optional", "8-12 digits", "Linked as PENDING_VERIFICATION"],
        ],
        "json_sample": [
            {
                "full_name": "Ananya Verma",
                "email": "ananya.verma@example.edu",
                "phone": "9812345678",
                "phd_registration_number": "PHD-2024-CS-019",
                "university_roll_number": "CSJMU240019",
                "subject_name": "Computer Science & Engineering",
                "department": "Computer Science & Engineering",
                "centre_code": "RC-UIET",
                "supervisor_code": "FAC-1042",
                "admission_batch": "2024",
                "registration_date": "2024-08-15",
                "research_title": "Federated Learning for Privacy-Preserving Medical Diagnostics",
                "research_area": "Federated Learning",
                "research_status": "IN_PROGRESS",
                "scopus_author_id": "57209998887",
            }
        ],
    },
}


def generate_template_bytes(entity_type: str, fmt: str) -> Tuple[bytes, str, str]:
    """Return `(bytes, filename, media_type)` for an entity's Excel template or JSON sample."""
    spec = _TEMPLATE_SPECS.get(entity_type)
    if spec is None:
        raise PhdValidationError(f"Unsupported template entity type '{entity_type}'.")

    fmt_norm = (fmt or "").strip().lower()
    if fmt_norm == "json":
        raw = json.dumps({"records": spec["json_sample"]}, indent=2).encode("utf-8")
        return raw, f"{spec['filename_base']}.json", "application/json"

    if fmt_norm in {"xlsx", "excel"}:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        wb = Workbook()
        ws_data = wb.active
        ws_data.title = "Data"

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="0F2B48", end_color="0F2B48", fill_type="solid")

        headers = spec["headers"]
        ws_data.append([sanitize_spreadsheet_cell(h) for h in headers])
        for cell in ws_data[1]:
            cell.font = header_font
            cell.fill = header_fill
        ws_data.append([sanitize_spreadsheet_cell(v) for v in spec["example"]])

        ws_inst = wb.create_sheet("Instructions")
        for row_idx, r in enumerate(spec["instructions"], start=1):
            ws_inst.append([sanitize_spreadsheet_cell(c) for c in r])
            if row_idx == 1:
                for cell in ws_inst[1]:
                    cell.font = header_font
                    cell.fill = header_fill

        buf = BytesIO()
        wb.save(buf)
        wb.close()
        return (
            buf.getvalue(),
            f"{spec['filename_base']}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    raise PhdValidationError(f"Unsupported template format '{fmt}'. Use 'xlsx' or 'json'.")


def generate_error_report_xlsx(batch: AnveshanImportBatch) -> Tuple[bytes, str]:
    """Generate an Excel validation/execution report for a batch with formula-safe cells."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Validation_Report"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="0F2B48", end_color="0F2B48", fill_type="solid")

    headers = [
        "Row Number",
        "Entity Name",
        "Primary Identifier",
        "Validation Status",
        "Result Status",
        "Proposed Action",
        "Errors",
        "Warnings",
        "Duplicate / Match Info",
        "Created Entity ID",
        "Canonical Researcher ID",
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill

    for r in batch.rows:
        dup_text = ""
        if r.duplicate_match_json:
            dup_text = str(r.duplicate_match_json.get("reason") or "")
        ws.append(
            [
                r.row_number,
                sanitize_spreadsheet_cell(r.entity_name or ""),
                sanitize_spreadsheet_cell(r.primary_identifier or ""),
                sanitize_spreadsheet_cell(r.validation_status),
                sanitize_spreadsheet_cell(r.result_status),
                sanitize_spreadsheet_cell(r.proposed_action),
                sanitize_spreadsheet_cell("; ".join(r.errors_json or [])),
                sanitize_spreadsheet_cell("; ".join(r.warnings_json or [])),
                sanitize_spreadsheet_cell(dup_text),
                sanitize_spreadsheet_cell(str(r.created_entity_id) if r.created_entity_id else ""),
                sanitize_spreadsheet_cell(
                    str(r.canonical_researcher_id) if r.canonical_researcher_id else ""
                ),
            ]
        )

    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue(), f"{batch.batch_number}_report.xlsx"
