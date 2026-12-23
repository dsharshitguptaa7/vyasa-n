"""
Safe Excel (.xlsx) and JSON (.json) parser for SHODHSETU bulk import.
Normalizes whitespace/empty strings, preserves 1-based row numbers,
strips client-supplied system fields, and protects against malformed/oversized payloads.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO
import json
from typing import Any, Dict, List, Optional, Tuple

from app.modules.anveshan.services.bulk_import.constants import (
    ALLOWED_JSON_MIME_TYPES,
    ALLOWED_XLSX_MIME_TYPES,
    CENTRE_FIELD_ALIASES,
    ENTITY_RESEARCH_CENTRE,
    ENTITY_RESEARCH_SCHOLAR,
    ENTITY_SUPERVISOR,
    MAX_IMPORT_ROWS,
    MAX_UPLOAD_BYTES,
    SCHOLAR_FIELD_ALIASES,
    STRIPPED_SYSTEM_FIELDS,
    SUPERVISOR_FIELD_ALIASES,
    has_formula_prefix,
)
from app.modules.sama_veda.phd.exceptions import PhdValidationError


@dataclass
class ParsedImportRow:
    row_number: int
    raw_data: Dict[str, Any]
    data: Dict[str, Any]
    unknown_columns: List[str] = field(default_factory=list)
    formula_warnings: List[str] = field(default_factory=list)


def _aliases_for_entity(entity_type: str) -> Dict[str, str]:
    if entity_type == ENTITY_RESEARCH_CENTRE:
        return CENTRE_FIELD_ALIASES
    if entity_type == ENTITY_SUPERVISOR:
        return SUPERVISOR_FIELD_ALIASES
    if entity_type == ENTITY_RESEARCH_SCHOLAR:
        return SCHOLAR_FIELD_ALIASES
    raise PhdValidationError(f"Unsupported bulk import entity type '{entity_type}'.")


def _normalize_cell_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        # Preserve integer-like floats (e.g. Scopus IDs or codes read as float by Excel)
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return str(val)
    if isinstance(val, list):
        items = []
        for item in val:
            norm_item = _normalize_cell_value(item)
            if norm_item is not None:
                items.append(str(norm_item))
        return items if items else None
    cleaned = str(val).strip()
    return cleaned if cleaned else None


def _normalize_row(
    row_number: int,
    raw_dict: Dict[str, Any],
    aliases: Dict[str, str],
) -> ParsedImportRow:
    normalized: Dict[str, Any] = {}
    unknown_cols: List[str] = []
    formula_warnings: List[str] = []

    for raw_key, raw_val in raw_dict.items():
        key_str = str(raw_key or "").strip()
        if not key_str:
            continue
        key_norm = key_str.lower().replace(" ", "_").replace("-", "_")
        if key_norm in STRIPPED_SYSTEM_FIELDS:
            continue

        val = _normalize_cell_value(raw_val)
        if isinstance(val, str) and has_formula_prefix(val):
            formula_warnings.append(
                f"Column '{key_str}' starts with an unsafe spreadsheet formula character and was rejected."
            )
            val = None

        canonical_key = aliases.get(key_norm)
        if canonical_key is None:
            if val is not None:
                unknown_cols.append(key_str)
            continue

        # Prefer non-empty value if aliases overlap
        if canonical_key not in normalized or normalized[canonical_key] is None:
            normalized[canonical_key] = val

    return ParsedImportRow(
        row_number=row_number,
        raw_data={str(k): _normalize_cell_value(v) for k, v in raw_dict.items() if k is not None},
        data=normalized,
        unknown_columns=unknown_cols,
        formula_warnings=formula_warnings,
    )


def parse_import_file(
    *,
    entity_type: str,
    filename: str,
    content_bytes: bytes,
    content_type: Optional[str] = None,
    max_bytes: int = MAX_UPLOAD_BYTES,
    max_rows: int = MAX_IMPORT_ROWS,
) -> Tuple[str, List[ParsedImportRow]]:
    """
    Validate upload size/type and parse `.xlsx` or `.json` into normalized rows.
    Returns `(file_format, parsed_rows)`.
    """
    if not filename or not filename.strip():
        raise PhdValidationError("Uploaded filename is missing.")
    if not content_bytes:
        raise PhdValidationError("Uploaded file is empty.")
    if len(content_bytes) > max_bytes:
        raise PhdValidationError(
            f"Uploaded file exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )

    lower_name = filename.strip().lower()
    mime = (content_type or "").split(";")[0].strip().lower()
    aliases = _aliases_for_entity(entity_type)

    if lower_name.endswith(".xlsx"):
        if mime and mime not in ALLOWED_XLSX_MIME_TYPES:
            raise PhdValidationError(f"Invalid MIME type '{mime}' for Excel (.xlsx) upload.")
        return "XLSX", _parse_xlsx(content_bytes, aliases, max_rows=max_rows)

    if lower_name.endswith(".json"):
        if mime and mime not in ALLOWED_JSON_MIME_TYPES:
            raise PhdValidationError(f"Invalid MIME type '{mime}' for JSON (.json) upload.")
        return "JSON", _parse_json(content_bytes, aliases, max_rows=max_rows)

    raise PhdValidationError(
        "Unsupported file format. Only Excel (.xlsx) and JSON (.json) files are accepted."
    )


def _parse_xlsx(
    content_bytes: bytes, aliases: Dict[str, str], *, max_rows: int
) -> List[ParsedImportRow]:
    from openpyxl import load_workbook

    try:
        wb = load_workbook(filename=BytesIO(content_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise PhdValidationError("Malformed or unreadable Excel (.xlsx) file.") from exc

    try:
        # Prefer a sheet named 'Data' if present, else the first sheet
        sheet = wb["Data"] if "Data" in wb.sheetnames else wb.active
        if sheet is None:
            raise PhdValidationError("Excel workbook contains no worksheets.")

        rows_iter = sheet.iter_rows(values_only=True)
        try:
            header_row = next(rows_iter)
        except StopIteration:
            raise PhdValidationError("Excel worksheet is empty.")

        headers = [str(h).strip() if h is not None else "" for h in header_row]
        if not any(headers):
            raise PhdValidationError("Excel header row is empty.")

        parsed: List[ParsedImportRow] = []
        for excel_row_idx, values in enumerate(rows_iter, start=2):
            if all(v is None or str(v).strip() == "" for v in values):
                continue
            if len(parsed) >= max_rows:
                raise PhdValidationError(
                    f"Upload exceeds maximum allowed row limit of {max_rows} rows."
                )
            row_dict = {
                headers[i]: values[i] if i < len(values) else None
                for i in range(len(headers))
                if headers[i]
            }
            parsed.append(_normalize_row(excel_row_idx, row_dict, aliases))

        if not parsed:
            raise PhdValidationError("Excel file contains no data rows.")
        return parsed
    finally:
        wb.close()


def _parse_json(
    content_bytes: bytes, aliases: Dict[str, str], *, max_rows: int
) -> List[ParsedImportRow]:
    try:
        decoded = content_bytes.decode("utf-8-sig")
        payload = json.loads(decoded)
    except Exception as exc:
        raise PhdValidationError("Malformed or invalid UTF-8 JSON file.") from exc

    if isinstance(payload, dict):
        if isinstance(payload.get("records"), list):
            items = payload["records"]
        elif isinstance(payload.get("items"), list):
            items = payload["items"]
        else:
            raise PhdValidationError(
                "JSON object must contain a 'records' or 'items' array, or be a top-level JSON array."
            )
    elif isinstance(payload, list):
        items = payload
    else:
        raise PhdValidationError("JSON root must be an array of record objects.")

    if not items:
        raise PhdValidationError("JSON file contains no records.")
    if len(items) > max_rows:
        raise PhdValidationError(
            f"Upload exceeds maximum allowed row limit of {max_rows} rows."
        )

    parsed: List[ParsedImportRow] = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise PhdValidationError(f"JSON record at index {idx} must be an object.")
        parsed.append(_normalize_row(idx, item, aliases))
    return parsed
