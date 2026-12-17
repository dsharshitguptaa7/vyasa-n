"""
Database-free tests for SHODHSETU Bulk Entry & Import Pipeline (`/api/modules/anveshan/bulk-import/*`).
"""
from datetime import date, datetime, timezone
from io import BytesIO
import json
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
import pytest
from sqlalchemy.exc import IntegrityError

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.modules.anveshan.bulk_import_models import (
    AnveshanImportBatch,
    AnveshanImportBatchRow,
)
from app.modules.anveshan.models import (
    AnveshanScholarSupervision,
    AnveshanSuperannuationOverrideHistory,
)
from app.modules.anveshan.profile_extended_models import AnveshanSupervisorProfileDetail
from app.modules.anveshan.scopus_models import (
    AnveshanScopusLinkHistory,
    AnveshanScopusMetricSnapshot,
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    AnveshanScopusSyncLog,
)
from app.modules.anveshan.services.bulk_import.constants import sanitize_spreadsheet_cell
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from tests.test_anveshan_scholars_directory_db_free import _FakeAnveshanDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeBulkImportDb(_FakeAnveshanDb):
    def __init__(self):
        super().__init__()
        self.import_batches: list[AnveshanImportBatch] = []
        self.import_batch_rows: list[AnveshanImportBatchRow] = []
        self.sup_details: list[AnveshanSupervisorProfileDetail] = []
        self.sup_hist: list[AnveshanSuperannuationOverrideHistory] = []
        self.scopus_profiles: list[AnveshanScopusProfile] = []
        self.scopus_link_history: list[AnveshanScopusLinkHistory] = []
        self.scopus_publications: list[AnveshanScopusPublication] = []
        self.scopus_pub_links: list[AnveshanScopusPublicationLink] = []
        self.scopus_metric_snapshots: list[AnveshanScopusMetricSnapshot] = []
        self.scopus_sync_logs: list[AnveshanScopusSyncLog] = []

    def _rows_for_table(self, table_name: str) -> list:
        extra = {
            "anveshan_import_batches": self.import_batches,
            "anveshan_import_batch_rows": self.import_batch_rows,
            "anveshan_supervisor_profile_details": self.sup_details,
            "anveshan_superannuation_override_history": self.sup_hist,
            "anveshan_scopus_profiles": self.scopus_profiles,
            "anveshan_scopus_link_history": self.scopus_link_history,
            "anveshan_scopus_publications": self.scopus_publications,
            "anveshan_scopus_publication_links": self.scopus_pub_links,
            "anveshan_scopus_metric_snapshots": self.scopus_metric_snapshots,
            "anveshan_scopus_sync_logs": self.scopus_sync_logs,
        }
        if table_name in extra:
            return extra[table_name]
        return super()._rows_for_table(table_name)

    def begin_nested(self):
        class _Savepoint:
            def __enter__(self_sp):
                return self_sp

            def __exit__(self_sp, exc_type, exc_val, exc_tb):
                return False

        return _Savepoint()

    def add(self, obj):
        if isinstance(obj, AnveshanImportBatch):
            if obj.id is None:
                obj.id = uuid.uuid4()
            if obj.created_at is None:
                obj.created_at = datetime.now(timezone.utc)
            self.import_batches.append(obj)
            return
        if isinstance(obj, AnveshanImportBatchRow):
            if obj.id is None:
                obj.id = uuid.uuid4()
            self.import_batch_rows.append(obj)
            for b in self.import_batches:
                if b.id == obj.batch_id:
                    b.rows.append(obj)
            return
        if isinstance(obj, AnveshanSupervisorProfileDetail):
            self.sup_details.append(obj)
            return
        if isinstance(obj, AnveshanSuperannuationOverrideHistory):
            self.sup_hist.append(obj)
            return
        if isinstance(obj, AnveshanScopusProfile):
            if obj.id is None:
                obj.id = uuid.uuid4()
            if obj.metrics_entitlement_status is None:
                obj.metrics_entitlement_status = "UNKNOWN"
            if obj.citations_entitlement_status is None:
                obj.citations_entitlement_status = "UNKNOWN"
            if obj.sync_status is None:
                obj.sync_status = "NEVER_SYNCED"
            if obj.consecutive_failures is None:
                obj.consecutive_failures = 0
            if obj.is_public_enabled is None:
                obj.is_public_enabled = True
            self.scopus_profiles.append(obj)
            return
        if isinstance(obj, AnveshanScopusLinkHistory):
            if obj.id is None:
                obj.id = uuid.uuid4()
            if obj.created_at is None:
                obj.created_at = datetime.now(timezone.utc)
            self.scopus_link_history.append(obj)
            return
        super().add(obj)

    def refresh(self, obj):
        if isinstance(obj, AnveshanImportBatch):
            obj.rows = [r for r in self.import_batch_rows if r.batch_id == obj.id]
            return
        super().refresh(obj)


@pytest.fixture
def bulk_client():
    fake_db = _FakeBulkImportDb()
    mgr_user = _user(email="manager@vyasa.edu", roles=["nivaran_manager"])
    mgr_auth = _authority(user=mgr_user, role=NivaranRole.MANAGER)
    dean_user = _user(email="dean@vyasa.edu", roles=["nivaran_dean"])
    dean_auth = _authority(user=dean_user, role=NivaranRole.DEAN)
    super_admin = _user(email="sa@vyasa.edu", roles=["super_admin"])

    subj = Subject(
        id=uuid.uuid4(),
        subject_cluster_id=uuid.uuid4(),
        name="Computer Science",
        code="CS",
        is_active=True,
    )
    fake_db.users.extend([mgr_user, dean_user, super_admin])
    fake_db.authorities.extend([mgr_auth, dean_auth])
    fake_db.subjects.append(subj)

    def _override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[core_get_db] = _override_get_db
    try:
        yield TestClient(app), fake_db, mgr_user, dean_user, super_admin, subj
    finally:
        app.dependency_overrides.clear()


def _make_xlsx(headers: list[str], rows: list[list]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"
    ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_bulk_import_rbac_and_template_downloads(bulk_client):
    client, _db, mgr, dean, super_admin, _subj = bulk_client

    # Unauthorized / non-manager
    assert client.get(f"{ANVESHAN_BASE}/bulk-import/templates/RESEARCH_CENTRE").status_code == 401
    assert (
        client.get(
            f"{ANVESHAN_BASE}/bulk-import/templates/RESEARCH_CENTRE",
            headers=_auth_header(dean),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"{ANVESHAN_BASE}/bulk-import/templates/RESEARCH_CENTRE",
            headers=_auth_header(super_admin),
        ).status_code
        == 403
    )

    # Manager downloads xlsx & json templates
    for et in ("RESEARCH_CENTRE", "SUPERVISOR", "RESEARCH_SCHOLAR"):
        r_xlsx = client.get(
            f"{ANVESHAN_BASE}/bulk-import/templates/{et}?format=xlsx",
            headers=_auth_header(mgr),
        )
        assert r_xlsx.status_code == 200
        wb = load_workbook(BytesIO(r_xlsx.content))
        assert "Data" in wb.sheetnames
        assert "Instructions" in wb.sheetnames
        wb.close()

        r_json = client.get(
            f"{ANVESHAN_BASE}/bulk-import/templates/{et}?format=json",
            headers=_auth_header(mgr),
        )
        assert r_json.status_code == 200
        parsed = json.loads(r_json.content)
        assert isinstance(parsed["records"], list) and len(parsed["records"]) == 1

    # Formula injection sanitizer
    assert sanitize_spreadsheet_cell("=CMD()") == "'=CMD()"
    assert sanitize_spreadsheet_cell("+1+2") == "'+1+2"


def test_research_centre_xlsx_preview_confirm_and_idempotency(bulk_client):
    client, db, mgr, _dean, _sa, _subj = bulk_client

    existing = PhdResearchCentre(
        id=uuid.uuid4(),
        name="Existing Centre",
        centre_code="RC-EX",
        centre_type="UNIVERSITY_DEPARTMENT",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    db.centres.append(existing)

    xlsx_bytes = _make_xlsx(
        ["name", "centre_code", "centre_type", "city_or_campus"],
        [
            ["School of Sciences", "RC-SCI", "UNIVERSITY_DEPARTMENT", "Main Campus"],
            ["Affiliated Science College", "RC-AFF1", "AFFILIATED_COLLEGE_CENTRE", ""],  # WARNING
            ["Existing Centre", "RC-EX", "UNIVERSITY_DEPARTMENT", "Main Campus"],  # DUPLICATE REUSE
            ["School of Sciences", "RC-SCI", "UNIVERSITY_DEPARTMENT", "Main Campus"],  # FILE DUP
            ["A", "RC-BAD", "INVALID_TYPE", ""],  # INVALID
        ],
    )

    r_prev = client.post(
        f"{ANVESHAN_BASE}/bulk-import/preview",
        headers=_auth_header(mgr),
        data={"entity_type": "RESEARCH_CENTRE"},
        files={"file": ("centres.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()["data"]
    assert prev["total_rows"] == 5
    assert prev["valid_rows"] == 1
    assert prev["warning_rows"] == 1
    assert prev["duplicate_rows"] == 2
    assert prev["invalid_rows"] == 1

    # Error report download
    r_rep = client.get(
        f"{ANVESHAN_BASE}/bulk-import/batches/{prev['batch_id']}/error-report",
        headers=_auth_header(mgr),
    )
    assert r_rep.status_code == 200

    # Confirm with approve_warnings=True
    r_exec = client.post(
        f"{ANVESHAN_BASE}/bulk-import/batches/{prev['batch_id']}/confirm",
        headers=_auth_header(mgr),
        json={"approve_warnings": True},
    )
    assert r_exec.status_code == 200
    exec_data = r_exec.json()["data"]
    assert exec_data["created_count"] == 2
    assert exec_data["reused_count"] == 1
    assert exec_data["skipped_rows"] == 2
    assert exec_data["failed_rows"] == 0

    # Idempotent re-confirm returns same counts without creating duplicates
    r_exec2 = client.post(
        f"{ANVESHAN_BASE}/bulk-import/batches/{prev['batch_id']}/confirm",
        headers=_auth_header(mgr),
        json={"approve_warnings": True},
    )
    assert r_exec2.status_code == 200
    assert r_exec2.json()["data"]["created_count"] == 2


def test_supervisor_json_import_ambiguity_and_no_auto_user(bulk_client):
    client, db, mgr, _dean, _sa, subj = bulk_client
    initial_users_count = len(db.users)

    # Two existing supervisors with the same name -> ambiguous if matched only by name
    db.supervisors.extend(
        [
            PhdSupervisor(
                id=uuid.uuid4(),
                full_name="Dr. Rajesh Verma",
                faculty_category="SUPERVISOR",
                employee_or_faculty_code="FAC-001",
                is_active=True,
                created_by_user_id=mgr.id,
            ),
            PhdSupervisor(
                id=uuid.uuid4(),
                full_name="Dr. Rajesh Verma",
                faculty_category="SUPERVISOR",
                employee_or_faculty_code="FAC-002",
                is_active=True,
                created_by_user_id=mgr.id,
            ),
        ]
    )

    payload = {
        "records": [
            {
                "full_name": "Dr. Meera Nair",
                "faculty_category": "FACULTY_RESEARCHER",
                "employee_or_faculty_code": "FAC-100",
                "email": "meera@csjmu.ac.in",
                "date_of_birth": "1980-03-10",
                "subject_name": "Computer Science",
                "orcid": "0000-0002-1825-0097",
                "scopus_author_id": "57201112223",
            },
            {
                "full_name": "Dr. Rajesh Verma",  # Ambiguous -> REVIEW_REQUIRED
                "faculty_category": "SUPERVISOR",
            },
            {
                "full_name": "Dr. Bad Formats",
                "email": "not-an-email",
                "orcid": "bad-orcid",
            },
        ]
    }

    r_prev = client.post(
        f"{ANVESHAN_BASE}/bulk-import/preview",
        headers=_auth_header(mgr),
        data={"entity_type": "SUPERVISOR"},
        files={"file": ("supervisors.json", json.dumps(payload).encode("utf-8"), "application/json")},
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()["data"]
    assert prev["valid_rows"] == 1
    assert prev["review_required_rows"] == 1
    assert prev["invalid_rows"] == 1

    r_exec = client.post(
        f"{ANVESHAN_BASE}/bulk-import/batches/{prev['batch_id']}/confirm",
        headers=_auth_header(mgr),
        json={"approve_warnings": False},
    )
    assert r_exec.status_code == 200
    exec_data = r_exec.json()["data"]
    assert exec_data["rows"][0]["errors"] == []
    assert exec_data["created_count"] == 1
    assert exec_data["skipped_rows"] == 2
    # Never create User login accounts automatically
    assert len(db.users) == initial_users_count


def test_scholar_import_canonical_reuse_and_no_auto_user(bulk_client):
    client, db, mgr, _dean, _sa, subj = bulk_client
    initial_users_count = len(db.users)

    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        name="Dept of CS",
        centre_code="RC-CS",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Kanpur",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Prof. Sunita Rao",
        faculty_category="FACULTY_RESEARCHER",
        employee_or_faculty_code="FAC-500",
        research_centre_id=rc.id,
        subject_id=subj.id,
        is_active=True,
        created_by_user_id=mgr.id,
    )
    existing_ap = ApplicantProfile(
        id=uuid.uuid4(),
        manual_full_name="Existing Scholar",
        phd_registration_number="PHD-EXIST-01",
        is_active=True,
    )
    db.centres.append(rc)
    db.supervisors.append(sup)
    db.applicant_profiles.append(existing_ap)

    payload = {
        "records": [
            {
                "full_name": "Aarav Singh",
                "phd_registration_number": "PHD-2026-001",
                "email": "aarav@example.edu",
                "subject_name": "Computer Science",
                "supervisor_code": "FAC-500",
                "registration_date": "2026-01-10",
                "research_status": "IN_PROGRESS",
            },
            {
                "full_name": "Existing Scholar",
                "phd_registration_number": "PHD-EXIST-01",  # Reuse existing
            },
            {
                "full_name": "Bad Dates Scholar",
                "registration_date": "2026-05-01",
                "award_or_completion_date": "2025-01-01",  # Invalid date order
            },
        ]
    }

    r_prev = client.post(
        f"{ANVESHAN_BASE}/bulk-import/preview",
        headers=_auth_header(mgr),
        data={"entity_type": "RESEARCH_SCHOLAR"},
        files={"file": ("scholars.json", json.dumps(payload).encode("utf-8"), "application/json")},
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()["data"]
    assert prev["valid_rows"] == 1
    assert prev["duplicate_rows"] == 1
    assert prev["invalid_rows"] == 1

    r_exec = client.post(
        f"{ANVESHAN_BASE}/bulk-import/batches/{prev['batch_id']}/confirm",
        headers=_auth_header(mgr),
        json={"approve_warnings": False},
    )
    assert r_exec.status_code == 200
    exec_data = r_exec.json()["data"]
    assert exec_data["rows"][0]["errors"] == []
    assert exec_data["created_count"] == 1
    assert exec_data["reused_count"] == 1
    assert exec_data["skipped_rows"] == 1
    assert len(db.users) == initial_users_count
    # Supervisor promoted from FACULTY_RESEARCHER -> SUPERVISOR
    assert sup.faculty_category == "SUPERVISOR"

    # History endpoints
    r_hist = client.get(f"{ANVESHAN_BASE}/bulk-import/batches", headers=_auth_header(mgr))
    assert r_hist.status_code == 200
    assert r_hist.json()["data"]["total"] == 1


def test_malformed_and_oversized_upload_rejected(bulk_client):
    client, _db, mgr, _dean, _sa, _subj = bulk_client

    r_ext = client.post(
        f"{ANVESHAN_BASE}/bulk-import/preview",
        headers=_auth_header(mgr),
        data={"entity_type": "RESEARCH_CENTRE"},
        files={"file": ("bad.txt", b"hello", "text/plain")},
    )
    assert r_ext.status_code == 422

    r_bad_json = client.post(
        f"{ANVESHAN_BASE}/bulk-import/preview",
        headers=_auth_header(mgr),
        data={"entity_type": "RESEARCH_CENTRE"},
        files={"file": ("bad.json", b"{not valid json", "application/json")},
    )
    assert r_bad_json.status_code == 422

    oversized = b"x" * (5 * 1024 * 1024 + 10)
    r_big = client.post(
        f"{ANVESHAN_BASE}/bulk-import/preview",
        headers=_auth_header(mgr),
        data={"entity_type": "RESEARCH_CENTRE"},
        files={"file": ("big.json", oversized, "application/json")},
    )
    assert r_big.status_code == 422
