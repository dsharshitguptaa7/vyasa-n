"""
Database-free tests for SHODHSETU Supervisor Multi-Subject Support:
- Alembic migration 8b29c54e1061 DDL & backfill
- Multi-subject CRUD, primary subject rules, duplicate & inactive subject guards
- Legacy scalar subject_id compatibility
- Multi-subject directory filtering & public profile rendering
- Bulk Excel (;/|) and JSON (subject_names[] / subject_ids[]) imports
- Self-service supervisor profile updates
- SAMIKSHA scholar-subject compatibility & historical preservation
- Authorization & rollback
"""
from datetime import date, datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from openpyxl import Workbook
import pytest

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.modules.anveshan.bulk_import_models import (
    AnveshanImportBatch,
    AnveshanImportBatchRow,
)
from app.modules.anveshan.models import (
    AnveshanPublicProfile,
    AnveshanScholarSupervision,
    AnveshanSuperannuationOverrideHistory,
)
from app.modules.anveshan.profile_extended_models import AnveshanSupervisorProfileDetail
from app.modules.anveshan.profile_key_models import AnveshanSupervisorProfileKey
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import (
    PhdResearchCentre,
    PhdSupervisor,
    PhdSupervisorSubject,
)
from tests.test_anveshan_bulk_import_db_free import _FakeBulkImportDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"
PHD_BASE = "/api/modules/sama-veda/phd"
MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "8b29c54e1061_add_sama_phd_supervisor_subjects.py"
)


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return list(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None

    def scalar(self):
        return self._rows[0] if self._rows else None

    def scalars(self):
        return self


class _FakeMultiSubjectDb(_FakeBulkImportDb):
    def __init__(self):
        super().__init__()
        self.supervisor_subjects: list[PhdSupervisorSubject] = []
        self.public_profiles: list[AnveshanPublicProfile] = []
        self.profile_keys: list[AnveshanSupervisorProfileKey] = []

    def _rows_for_table(self, table_name: str) -> list:
        extra = {
            "sama_phd_supervisor_subjects": self.supervisor_subjects,
            "anveshan_public_profiles": self.public_profiles,
            "anveshan_supervisor_profile_keys": self.profile_keys,
        }
        if table_name in extra:
            return extra[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update(
            {
                "sama_phd_supervisor_subjects": self.supervisor_subjects,
                "anveshan_public_profiles": self.public_profiles,
                "anveshan_supervisor_profile_keys": self.profile_keys,
            }
        )
        return m

    def _list_for_obj(self, obj) -> list:
        for cls, store in [
            (PhdSupervisorSubject, self.supervisor_subjects),
            (AnveshanPublicProfile, self.public_profiles),
            (AnveshanSupervisorProfileKey, self.profile_keys),
        ]:
            if isinstance(obj, cls):
                return store
        return super()._list_for_obj(obj)

    def execute(self, stmt, *args, **kwargs):
        sql_str = str(stmt)
        if "DELETE FROM sama_phd_supervisor_subjects" in sql_str:
            # Handle delete(PhdSupervisorSubject).where(...)
            sup_ids = set()
            subj_ids = set()
            try:
                params = stmt.compile().params
                for k, v in params.items():
                    if "supervisor_id" in k:
                        sup_ids.add(v)
                    elif "subject_id" in k:
                        if isinstance(v, (list, tuple, set)):
                            subj_ids.update(v)
                        else:
                            subj_ids.add(v)
            except Exception:
                pass
            self.supervisor_subjects[:] = [
                lnk
                for lnk in self.supervisor_subjects
                if not (
                    (not sup_ids or lnk.supervisor_id in sup_ids)
                    and (not subj_ids or lnk.subject_id in subj_ids)
                )
            ]
            return _FakeResult([])

        if "sama_phd_supervisor_subjects" in sql_str and "JOIN nivaran_subjects" in sql_str:
            sup_ids = set()
            try:
                params = stmt.compile().params
                for k, v in params.items():
                    if "supervisor_id" in k:
                        if isinstance(v, (list, tuple, set)):
                            sup_ids.update(v)
                        else:
                            sup_ids.add(v)
            except Exception:
                pass
            subj_map = {s.id: s for s in self.subjects}
            pairs = []
            for lnk in self.supervisor_subjects:
                if not sup_ids or lnk.supervisor_id in sup_ids:
                    subj = subj_map.get(lnk.subject_id)
                    if subj is not None:
                        pairs.append((lnk.supervisor_id, subj))
            pairs.sort(key=lambda pair: pair[1].name.lower())
            return _FakeResult(pairs)

        return super().execute(stmt, *args, **kwargs)


def _setup_client():
    db = _FakeMultiSubjectDb()
    mgr = _user(email="mgr@csjmu.ac.in", first_name="Manager", last_name="One")
    dean = _user(email="dean@csjmu.ac.in", first_name="Dean", last_name="One")
    other_user = _user(email="user@csjmu.ac.in", first_name="Other", last_name="User")
    db.users.extend([mgr, dean, other_user])

    cluster = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=1,
        name="Engineering & Sciences",
        is_active=True,
    )
    ad_user = _user(email="ad@csjmu.ac.in", first_name="Asst", last_name="Dean")
    db.users.append(ad_user)
    ad_auth = _authority(ad_user, NivaranRole.ASSISTANT_DEAN)
    cluster.assistant_dean_id = ad_auth.id
    db.authorities.extend(
        [
            _authority(mgr, NivaranRole.MANAGER),
            _authority(dean, NivaranRole.DEAN),
            ad_auth,
        ]
    )
    db.clusters.append(cluster)

    s_cs = Subject(
        id=uuid.uuid4(),
        subject_cluster_id=cluster.id,
        name="Computer Science",
        code="CS",
        is_active=True,
    )
    s_math = Subject(
        id=uuid.uuid4(),
        subject_cluster_id=cluster.id,
        name="Mathematics",
        code="MATH",
        is_active=True,
    )
    s_phy = Subject(
        id=uuid.uuid4(),
        subject_cluster_id=cluster.id,
        name="Physics",
        code="PHY",
        is_active=True,
    )
    s_inactive = Subject(
        id=uuid.uuid4(),
        subject_cluster_id=cluster.id,
        name="Archived Subject",
        code="ARCH",
        is_active=False,
    )
    db.subjects.extend([s_cs, s_math, s_phy, s_inactive])

    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        name="UIET",
        centre_code="RC-UIET",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Kanpur",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    db.centres.append(rc)

    def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    app.dependency_overrides[core_get_db] = _override
    client = TestClient(app)
    return client, db, mgr, other_user, rc, s_cs, s_math, s_phy, s_inactive


def test_migration_8b29c54e1061_exists_and_reversible():
    assert MIGRATION_PATH.exists()
    src = MIGRATION_PATH.read_text(encoding="utf-8")
    assert "sama_phd_supervisor_subjects" in src
    assert "ON CONFLICT (supervisor_id, subject_id) DO NOTHING" in src
    assert "drop_table(\"sama_phd_supervisor_subjects\")" in src

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "alembic")
    )
    script = ScriptDirectory.from_config(alembic_cfg)
    heads = script.get_heads()
    assert "8b29c54e1061" in heads


def test_supervisor_multi_subject_crud_primary_rules_and_auth():
    client, db, mgr, other_user, rc, s_cs, s_math, s_phy, s_inactive = _setup_client()
    try:
        # 1. Non-manager rejected
        r_unauth = client.post(
            f"{ANVESHAN_BASE}/supervisors",
            headers=_auth_header(other_user),
            json={"full_name": "Unauthorized Prof", "subject_ids": [str(s_cs.id)]},
        )
        assert r_unauth.status_code == 403

        # 2. Create supervisor with multiple subjects + duplicate deduplication + primary
        r_create = client.post(
            f"{ANVESHAN_BASE}/supervisors",
            headers=_auth_header(mgr),
            json={
                "full_name": "Dr. Multi Subject",
                "employee_or_faculty_code": "FAC-MS-1",
                "email": "multi@csjmu.ac.in",
                "subject_id": str(s_cs.id),
                "subject_ids": [str(s_cs.id), str(s_math.id), str(s_cs.id)],
                "research_centre_id": str(rc.id),
            },
        )
        assert r_create.status_code == 201, r_create.text
        data = r_create.json()["data"]
        sup_id = data["id"]
        assert data["subject_id"] == str(s_cs.id)
        assert data["subject_name"] == "Computer Science"
        assert set(data["subject_ids"]) == {str(s_cs.id), str(s_math.id)}
        assert set(data["subject_names"]) == {"Computer Science", "Mathematics"}
        assert len(db.supervisor_subjects) == 2

        # 3. Inactive subject rejected for new assignment
        r_inact = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup_id}",
            headers=_auth_header(mgr),
            json={"subject_ids": [str(s_cs.id), str(s_inactive.id)]},
        )
        assert r_inact.status_code == 422

        # 4. Removing primary without picking another or clearing fails
        r_rm_prim = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup_id}",
            headers=_auth_header(mgr),
            json={"subject_ids": [str(s_math.id)]},
        )
        assert r_rm_prim.status_code == 422

        # 5. Changing primary via legacy scalar subject_id preserves other assigned subjects!
        r_chg_prim = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup_id}",
            headers=_auth_header(mgr),
            json={"subject_id": str(s_phy.id)},
        )
        assert r_chg_prim.status_code == 200
        d_chg = r_chg_prim.json()["data"]
        assert d_chg["subject_id"] == str(s_phy.id)
        assert set(d_chg["subject_ids"]) == {str(s_cs.id), str(s_math.id), str(s_phy.id)}

        # 6. Explicitly clearing primary while keeping assigned subjects works
        r_clr_prim = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup_id}",
            headers=_auth_header(mgr),
            json={"subject_id": None, "subject_ids": [str(s_cs.id), str(s_math.id)]},
        )
        assert r_clr_prim.status_code == 200
        d_clr = r_clr_prim.json()["data"]
        assert d_clr["subject_id"] is None
        assert d_clr["subject_name"] is None
        assert set(d_clr["subject_ids"]) == {str(s_cs.id), str(s_math.id)}

        # 7. Public profile & directory expose all assigned subjects
        r_pub = client.get(f"{ANVESHAN_BASE}/public/supervisors")
        assert r_pub.status_code == 200
        cards = r_pub.json()["data"]
        assert len(cards) == 1
        assert set(cards[0]["subject_names"]) == {"Computer Science", "Mathematics"}
        assert "Computer Science" in cards[0]["department_or_subject"]
        assert "Mathematics" in cards[0]["department_or_subject"]
    finally:
        app.dependency_overrides.clear()


def test_samiksha_subject_compatibility_and_historical_preservation():
    client, db, mgr, _other, rc, s_cs, s_math, s_phy, _s_inact = _setup_client()
    try:
        # Create supervisor eligible in CS and Math (not Physics)
        r_sup = client.post(
            f"{ANVESHAN_BASE}/supervisors",
            headers=_auth_header(mgr),
            json={
                "full_name": "Dr. Eligible",
                "employee_or_faculty_code": "FAC-ELIG-1",
                "subject_id": str(s_cs.id),
                "subject_ids": [str(s_cs.id), str(s_math.id)],
                "research_centre_id": str(rc.id),
            },
        )
        sup_id = r_sup.json()["data"]["id"]

        # 1. Candidate in Physics (not in supervisor's subjects) is rejected
        r_bad = client.post(
            f"{PHD_BASE}/candidates",
            headers=_auth_header(mgr),
            json={
                "registration_number": "REG-PHY-1",
                "candidate_name": "Scholar Phy",
                "candidate_email": "sphy@example.edu",
                "subject_id": str(s_phy.id),
                "research_centre_id": str(rc.id),
                "supervisor_id": sup_id,
                "admission_batch": "2026",
            },
        )
        assert r_bad.status_code == 422

        # 2. Candidate in Math (secondary subject of supervisor) succeeds!
        r_ok = client.post(
            f"{PHD_BASE}/candidates",
            headers=_auth_header(mgr),
            json={
                "registration_number": "REG-MATH-1",
                "candidate_name": "Scholar Math",
                "candidate_email": "smath@example.edu",
                "subject_id": str(s_math.id),
                "research_centre_id": str(rc.id),
                "supervisor_id": sup_id,
                "admission_batch": "2026",
            },
        )
        assert r_ok.status_code == 201, r_ok.text
        cand_id = r_ok.json()["data"]["id"]

        # 3. Legacy historical candidate with mismatched subject is preserved on unrelated edit
        legacy_cand = PhdCandidate(
            id=uuid.uuid4(),
            case_code="PHD-2020-HIST01",
            registration_number="REG-HIST-1",
            candidate_name="Legacy Scholar",
            candidate_email="legacy@example.edu",
            subject_id=s_phy.id,
            subject_name_snapshot="Physics",
            research_centre_id=rc.id,
            research_centre_name_snapshot="UIET",
            supervisor_id=uuid.UUID(sup_id),
            supervisor_name_snapshot="Dr. Eligible",
            admission_batch="2020",
            research_mode="FULL_TIME",
            workflow_stage="QC_DRAFT",
            step1_status="NOT_SUBMITTED",
            step2_status="NOT_STARTED",
            is_cancelled=False,
            version=1,
            created_by_user_id=mgr.id,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db.candidates.append(legacy_cand)
        r_edit_legacy = client.patch(
            f"{PHD_BASE}/candidates/{legacy_cand.id}",
            headers=_auth_header(mgr),
            json={
                "thesis_title": "Updated Historical Thesis Title",
                "edit_reason": "Archival title correction",
                "expected_version": 1,
            },
        )
        assert r_edit_legacy.status_code == 200
        assert r_edit_legacy.json()["data"]["supervisor_id"] == sup_id
        assert cand_id  # keep lint clean
    finally:
        app.dependency_overrides.clear()


def test_bulk_import_excel_and_json_multi_subject_and_self_service():
    client, db, mgr, _other, rc, s_cs, s_math, s_phy, s_inactive = _setup_client()
    try:
        # 1. JSON bulk import with subject_names[] & duplicate subject warning
        json_payload = {
            "records": [
                {
                    "full_name": "Dr. JSON Multi",
                    "employee_or_faculty_code": "FAC-JSON-1",
                    "email": "json.multi@csjmu.ac.in",
                    "subject_names": ["Computer Science", "Mathematics", "Computer Science"],
                    "centre_code": "RC-UIET",
                },
                {
                    "full_name": "Dr. JSON Bad Subject",
                    "employee_or_faculty_code": "FAC-JSON-2",
                    "subject_names": ["Computer Science", "NonExistentSubject"],
                },
            ]
        }
        r_prev = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={"file": ("sups.json", json.dumps(json_payload).encode("utf-8"), "application/json")},
        )
        assert r_prev.status_code == 200, r_prev.text
        prev_data = r_prev.json()["data"]
        assert prev_data["warning_rows"] == 1
        assert prev_data["invalid_rows"] == 1
        assert "Duplicate subject" in " ".join(db.import_batch_rows[0].warnings_json or [])

        # 2. Excel bulk import with semicolon-delimited subject_names
        wb = Workbook()
        ws = wb.active
        ws.append(["full_name", "employee_or_faculty_code", "email", "phone", "subject_names", "centre_code"])
        ws.append(["Dr. Excel Multi", "FAC-XLSX-1", "xlsx@csjmu.ac.in", "9876543210", "Mathematics; Physics", "RC-UIET"])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)

        r_xprev = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={
                "file": (
                    "sups.xlsx",
                    buf.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert r_xprev.status_code == 200, r_xprev.text
        x_data = r_xprev.json()["data"]
        assert x_data["valid_rows"] == 1
        batch_id = x_data["batch_id"]

        r_exec = client.post(
            f"{ANVESHAN_BASE}/bulk-import/batches/{batch_id}/confirm",
            headers=_auth_header(mgr),
            json={"approve_warnings": False},
        )
        assert r_exec.status_code == 200, r_exec.text
        created_sup = next(
            (s for s in db.supervisors if s.employee_or_faculty_code == "FAC-XLSX-1"),
            None,
        )
        assert created_sup is not None, f"exec_data={r_exec.json()}"
        linked_subjs = {
            lnk.subject_id for lnk in db.supervisor_subjects if lnk.supervisor_id == created_sup.id
        }
        assert linked_subjs == {s_math.id, s_phy.id}
        assert created_sup.subject_id == s_math.id

        # 3. Self-service profile key update with multi-subject
        r_key = client.post(
            f"{ANVESHAN_BASE}/supervisors/{created_sup.id}/profile-key/generate",
            headers=_auth_header(mgr),
        )
        assert r_key.status_code in (200, 201)
        secret = r_key.json()["data"]["secret_key"]

        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{created_sup.id}/verify-profile-key",
            json={"employee_id": "FAC-XLSX-1", "secret_key": secret},
        )
        assert r_ver.status_code == 200
        csrf = r_ver.json()["data"]["csrf_token"]

        r_upd = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/basic",
            headers={"X-Anveshan-Edit-Csrf": csrf},
            json={
                "subject_id": str(s_cs.id),
                "subject_ids": [str(s_cs.id), str(s_math.id), str(s_phy.id)],
            },
        )
        assert r_upd.status_code == 200, r_upd.text
        ws_out = r_upd.json()["data"]
        assert ws_out["subject_id"] == str(s_cs.id)
        assert set(ws_out["subject_ids"]) == {str(s_cs.id), str(s_math.id), str(s_phy.id)}
        assert s_inactive.id  # keep lint clean
    finally:
        app.dependency_overrides.clear()


def test_bulk_import_primary_subject_modes_templates_and_idempotency():
    client, db, mgr, _other, rc, s_cs, s_math, s_phy, s_inactive = _setup_client()
    try:
        # 1. Templates include subject_names, primary_subject, subject_mode
        r_tpl_json = client.get(
            f"{ANVESHAN_BASE}/bulk-import/templates/SUPERVISOR?format=json",
            headers=_auth_header(mgr),
        )
        assert r_tpl_json.status_code == 200
        tpl_json = r_tpl_json.json()
        assert "subject_names" in tpl_json["records"][0]
        assert "primary_subject" in tpl_json["records"][0]

        r_tpl_xlsx = client.get(
            f"{ANVESHAN_BASE}/bulk-import/templates/SUPERVISOR?format=xlsx",
            headers=_auth_header(mgr),
        )
        assert r_tpl_xlsx.status_code == 200
        from openpyxl import load_workbook

        wb_tpl = load_workbook(BytesIO(r_tpl_xlsx.content))
        hdrs = [c.value for c in wb_tpl.active[1]]
        assert "subject_names" in hdrs
        assert "primary_subject" in hdrs
        assert "subject_mode" in hdrs

        # 2. Preview validation: invalid primary_subject (not in list), inactive subject, pipe delimiter, legacy scalar
        json_bad = {
            "records": [
                {
                    "full_name": "Dr. Bad Primary",
                    "employee_code": "FAC-BP-1",
                    "subject_names": ["Computer Science", "Mathematics"],
                    "primary_subject": "Physics",
                },
                {
                    "full_name": "Dr. Inactive Subj",
                    "employee_code": "FAC-INACT-1",
                    "subject_names": ["Computer Science", "Archived Subject"],
                },
                {
                    "full_name": "Dr. Legacy Scalar",
                    "employee_code": "FAC-LEG-1",
                    "phone": "9876543210",
                    "subject_name": "Computer Science",
                },
            ]
        }
        r_prev1 = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={"file": ("test1.json", json.dumps(json_bad).encode("utf-8"), "application/json")},
        )
        assert r_prev1.status_code == 200, r_prev1.text
        rows1 = r_prev1.json()["data"]["rows"]
        assert rows1[0]["validation_status"] == "INVALID"
        assert "must be included" in " ".join(rows1[0]["errors"])
        assert rows1[1]["validation_status"] == "INVALID"
        assert "inactive" in " ".join(rows1[1]["errors"]).lower()
        assert rows1[2]["validation_status"] == "VALID"
        assert rows1[2]["subject_names"] == ["Computer Science"]
        assert rows1[2]["primary_subject_name"] == "Computer Science"
        assert rows1[2]["subject_count"] == 1

        # Confirm legacy scalar supervisor creation
        r_exec1 = client.post(
            f"{ANVESHAN_BASE}/bulk-import/batches/{r_prev1.json()['data']['batch_id']}/confirm",
            headers=_auth_header(mgr),
            json={"approve_warnings": False},
        )
        assert r_exec1.status_code == 200
        sup_leg = next(s for s in db.supervisors if s.employee_or_faculty_code == "FAC-LEG-1")
        assert sup_leg.subject_id == s_cs.id

        # 3. Existing supervisor ADD mode (pipe-delimited Excel): adds Math & Physics, preserves primary CS
        wb_add = Workbook()
        ws_add = wb_add.active
        ws_add.append(["full_name", "employee_or_faculty_code", "phone", "subject_names"])
        ws_add.append(["Dr. Legacy Scalar", "FAC-LEG-1", "9876543210", "Mathematics | Physics"])
        buf_add = BytesIO()
        wb_add.save(buf_add)
        r_prev_add = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={
                "file": (
                    "add.xlsx",
                    buf_add.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert r_prev_add.status_code == 200
        row_add = r_prev_add.json()["data"]["rows"][0]
        assert row_add["proposed_action"] == "UPDATE_SUBJECTS"
        assert row_add["subject_mode"] == "ADD"
        assert set(row_add["subject_names"]) == {"Computer Science", "Mathematics", "Physics"}
        assert row_add["primary_subject_name"] == "Computer Science"
        assert row_add["subject_count"] == 3

        r_exec_add = client.post(
            f"{ANVESHAN_BASE}/bulk-import/batches/{r_prev_add.json()['data']['batch_id']}/confirm",
            headers=_auth_header(mgr),
            json={"approve_warnings": False},
        )
        assert r_exec_add.status_code == 200
        assert {
            lnk.subject_id for lnk in db.supervisor_subjects if lnk.supervisor_id == sup_leg.id
        } == {s_cs.id, s_math.id, s_phy.id}
        assert sup_leg.subject_id == s_cs.id

        # 4. Idempotent repeat import of exact same subjects -> REUSE_EXISTING (no changes)
        r_prev_idem = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={
                "file": (
                    "add.xlsx",
                    buf_add.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert r_prev_idem.status_code == 200
        assert r_prev_idem.json()["data"]["rows"][0]["proposed_action"] == "REUSE_EXISTING"

        # 5. REPLACE mode with explicit primary_subject
        r_prev_rep = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={
                "file": (
                    "rep.json",
                    json.dumps(
                        {
                            "records": [
                                {
                                    "full_name": "Dr. Legacy Scalar",
                                    "employee_code": "FAC-LEG-1",
                                    "phone": "9876543210",
                                    "subject_ids": [str(s_math.id), str(s_phy.id)],
                                    "primary_subject": str(s_math.id),
                                    "subject_mode": "REPLACE",
                                }
                            ]
                        }
                    ).encode("utf-8"),
                    "application/json",
                )
            },
        )
        assert r_prev_rep.status_code == 200
        r_exec_rep = client.post(
            f"{ANVESHAN_BASE}/bulk-import/batches/{r_prev_rep.json()['data']['batch_id']}/confirm",
            headers=_auth_header(mgr),
            json={"approve_warnings": False},
        )
        assert r_exec_rep.status_code == 200
        assert {
            lnk.subject_id for lnk in db.supervisor_subjects if lnk.supervisor_id == sup_leg.id
        } == {s_math.id, s_phy.id}
        assert sup_leg.subject_id == s_math.id

        # 6. REMOVE mode: removing primary without new primary fails; removing secondary succeeds
        r_prev_rem_bad = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={
                "file": (
                    "rem_bad.json",
                    json.dumps(
                        {
                            "records": [
                                {
                                    "full_name": "Dr. Legacy Scalar",
                                    "employee_code": "FAC-LEG-1",
                                    "phone": "9876543210",
                                    "subject_names": ["Mathematics"],
                                    "subject_mode": "REMOVE",
                                }
                            ]
                        }
                    ).encode("utf-8"),
                    "application/json",
                )
            },
        )
        assert r_prev_rem_bad.status_code == 200
        assert r_prev_rem_bad.json()["data"]["rows"][0]["validation_status"] == "INVALID"

        r_prev_rem_ok = client.post(
            f"{ANVESHAN_BASE}/bulk-import/preview",
            headers=_auth_header(mgr),
            data={"entity_type": "SUPERVISOR"},
            files={
                "file": (
                    "rem_ok.json",
                    json.dumps(
                        {
                            "records": [
                                {
                                    "full_name": "Dr. Legacy Scalar",
                                    "employee_code": "FAC-LEG-1",
                                    "phone": "9876543210",
                                    "subject_names": ["Physics"],
                                    "subject_mode": "REMOVE",
                                }
                            ]
                        }
                    ).encode("utf-8"),
                    "application/json",
                )
            },
        )
        assert r_prev_rem_ok.status_code == 200
        r_exec_rem = client.post(
            f"{ANVESHAN_BASE}/bulk-import/batches/{r_prev_rem_ok.json()['data']['batch_id']}/confirm",
            headers=_auth_header(mgr),
            json={"approve_warnings": False},
        )
        assert r_exec_rem.status_code == 200
        assert {
            lnk.subject_id for lnk in db.supervisor_subjects if lnk.supervisor_id == sup_leg.id
        } == {s_math.id}
        assert sup_leg.subject_id == s_math.id
        assert s_inactive.id
    finally:
        app.dependency_overrides.clear()
