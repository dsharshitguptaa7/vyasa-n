"""
Database-free tests for ANVESHAN Research Scholars Directory (`/api/modules/anveshan/scholars/*`),
historical supervision preservation, Supervisor & Research Centre scholar integrations,
Ph.D. Process Tracking compatibility, RBAC, audit logging, and Alembic migration `8b29c54e1042`.
"""
from datetime import date, datetime, timezone
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.base import Base
from app.models.audit import AuditLog
from app.modules.anveshan.models import AnveshanScholarSupervision
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.grievance import Grievance, StudentMasterRecord
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from tests.test_sama_phd_core_api_and_rbac_db_free import (  # noqa: F401
    _FakePhdDb,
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
    / "8b29c54e1042_anveshan_research_scholars_directory.py"
)


class _FakeAnveshanDb(_FakePhdDb):
    def __init__(self):
        super().__init__()
        self.applicant_profiles: list[ApplicantProfile] = []
        self.scholar_supervisions: list[AnveshanScholarSupervision] = []
        self.student_records: list[StudentMasterRecord] = []
        self.grievances: list[Grievance] = []

    def _rows_for_table(self, table_name: str) -> list:
        extra = {
            "applicant_profiles": self.applicant_profiles,
            "anveshan_scholar_supervisions": self.scholar_supervisions,
            "nivaran_student_master_records": self.student_records,
            "nivaran_grievances": self.grievances,
        }
        if table_name in extra:
            return extra[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update(
            {
                "applicant_profiles": self.applicant_profiles,
                "anveshan_scholar_supervisions": self.scholar_supervisions,
                "nivaran_student_master_records": self.student_records,
                "nivaran_grievances": self.grievances,
                "audit_logs": self.audit_logs,
            }
        )
        return m

    def _list_for_obj(self, obj) -> list:
        for cls, store in [
            (ApplicantProfile, self.applicant_profiles),
            (AnveshanScholarSupervision, self.scholar_supervisions),
            (StudentMasterRecord, self.student_records),
            (Grievance, self.grievances),
        ]:
            if isinstance(obj, cls):
                return store
        return super()._list_for_obj(obj)


@pytest.fixture()
def scholars_env():
    db = _FakeAnveshanDb()

    mgr_u = _user(email="mgr@csjmu.ac.in", roles=["authority"], first_name="Research", last_name="Manager")
    mgr_a = _authority(mgr_u, NivaranRole.MANAGER)

    ad_u = _user(email="ad@csjmu.ac.in", roles=["authority"], first_name="Cluster", last_name="AD")
    ad_a = _authority(ad_u, NivaranRole.ASSISTANT_DEAN)

    assoc_u = _user(email="assoc@csjmu.ac.in", roles=["authority"], first_name="Assoc", last_name="Dean")
    assoc_a = _authority(assoc_u, NivaranRole.ASSOCIATE_DEAN)

    dean_u = _user(email="dean@csjmu.ac.in", roles=["authority"], first_name="University", last_name="Dean")
    dean_a = _authority(dean_u, NivaranRole.DEAN)

    vc_u = _user(email="vc@csjmu.ac.in", roles=["vice_chancellor"], first_name="Hon", last_name="VC")
    sa_u = _user(email="sa@csjmu.ac.in", roles=["super_admin"], first_name="Super", last_name="Admin")

    scholar1_u = _user(
        email="aarav@csjmu.ac.in",
        roles=["applicant"],
        first_name="Aarav",
        last_name="Mishra",
    )
    scholar1_u.phone = "9876500001"

    scholar2_u = _user(
        email="priya@csjmu.ac.in",
        roles=["applicant"],
        first_name="Priya",
        last_name="Tiwari",
    )
    scholar2_u.phone = "9876500002"

    scholar_deleted_u = _user(
        email="deleted@csjmu.ac.in",
        roles=["applicant"],
        first_name="Archived",
        last_name="Scholar",
        is_deleted=True,
    )

    db.users.extend([mgr_u, ad_u, assoc_u, dean_u, vc_u, sa_u, scholar1_u, scholar2_u, scholar_deleted_u])
    db.authorities.extend([mgr_a, ad_a, assoc_a, dean_a])

    cl1 = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=1,
        name="Science & Engineering",
        assistant_dean_id=ad_a.id,
        is_active=True,
    )
    cl1.assistant_dean = ad_a
    subj_cs = Subject(
        id=uuid.uuid4(),
        name="Computer Science",
        code="CS",
        subject_cluster_id=cl1.id,
        is_active=True,
    )
    subj_cs.cluster = cl1
    subj_phy = Subject(
        id=uuid.uuid4(),
        name="Physics",
        code="PHY",
        subject_cluster_id=cl1.id,
        is_active=True,
    )
    subj_phy.cluster = cl1
    db.clusters.append(cl1)
    db.subjects.extend([subj_cs, subj_phy])

    ap1 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=scholar1_u.id,
        phd_registration_number="PHD/2025/001",
        university_roll_number="2401001",
        department="Department of Computer Science",
        subject_id=subj_cs.id,
        subject_name=subj_cs.name,
        registration_date=date(2025, 7, 15),
        research_area="Federated Privacy in Healthcare AI",
        research_status="IN_PROGRESS",
        created_at=datetime(2025, 7, 15, tzinfo=timezone.utc),
        updated_at=datetime(2025, 7, 15, tzinfo=timezone.utc),
    )
    ap2 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=scholar2_u.id,
        phd_registration_number="PHD/2022/019",
        university_roll_number="2201019",
        department="Department of Physics",
        subject_id=subj_phy.id,
        subject_name=subj_phy.name,
        registration_date=date(2022, 8, 1),
        research_area="Quantum Dot Solar Cells",
        research_status="AWARDED",
        award_or_completion_date=date(2026, 3, 18),
        created_at=datetime(2022, 8, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 3, 18, tzinfo=timezone.utc),
    )
    db.applicant_profiles.extend([ap1, ap2])

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    client = TestClient(app)

    try:
        yield {
            "client": client,
            "db": db,
            "users": {
                "mgr": mgr_u,
                "ad": ad_u,
                "assoc": assoc_u,
                "dean": dean_u,
                "vc": vc_u,
                "sa": sa_u,
                "scholar1": scholar1_u,
                "scholar2": scholar2_u,
            },
            "profiles": {"ap1": ap1, "ap2": ap2},
            "subjects": {"cs": subj_cs, "phy": subj_phy},
        }
    finally:
        app.dependency_overrides.clear()


def test_alembic_migration_8b29c54e1042_and_postgres_ddl():
    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    script_dir = ScriptDirectory.from_config(cfg)
    heads = script_dir.get_heads()
    assert len(heads) == 1
    assert script_dir.get_revision("8b29c54e1042") is not None

    pg = postgresql.dialect()
    for tbl_name in ("applicant_profiles", "anveshan_scholar_supervisions"):
        tbl = Base.metadata.tables[tbl_name]
        ddl = str(CreateTable(tbl).compile(dialect=pg))
        assert f"CREATE TABLE {tbl_name}" in ddl
        for ix in tbl.indexes:
            ix_ddl = str(CreateIndex(ix).compile(dialect=pg))
            assert ix.name in ix_ddl

    spec = importlib.util.spec_from_file_location("anveshan_scholars_mig", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1042"
    assert mod.down_revision == "8b29c54e1041"

    added_cols: list[str] = []
    created_tables: list[str] = []
    dropped_cols: list[str] = []
    dropped_tables: list[str] = []

    class _InspectorUpgrade:
        def get_table_names(self):
            return ["applicant_profiles", "sama_phd_research_centres", "sama_phd_candidates", *created_tables]

        def get_columns(self, table_name):
            return [{"name": c} for c in added_cols]

        def get_indexes(self, table_name):
            return []

        def get_foreign_keys(self, table_name):
            return []

        def get_check_constraints(self, table_name):
            return []

    class _InspectorDowngrade:
        def get_table_names(self):
            tables = ["applicant_profiles"]
            if "anveshan_scholar_supervisions" not in dropped_tables:
                tables.append("anveshan_scholar_supervisions")
            return tables

        def get_columns(self, table_name):
            return [
                {"name": c}
                for c in (
                    "research_centre_id",
                    "campus_or_college",
                    "co_supervisor_name",
                    "registration_date",
                    "research_area",
                    "research_status",
                    "award_or_completion_date",
                )
                if c not in dropped_cols
            ]

        def get_indexes(self, table_name):
            if table_name == "anveshan_scholar_supervisions":
                return [
                    {"name": "uq_anv_supv_one_current_candidate"},
                    {"name": "uq_anv_supv_one_current_applicant"},
                    {"name": "ix_anveshan_scholar_supervisions_is_current"},
                    {"name": "ix_anveshan_scholar_supervisions_supervisor_id"},
                    {"name": "ix_anveshan_scholar_supervisions_phd_candidate_id"},
                    {"name": "ix_anveshan_scholar_supervisions_applicant_profile_id"},
                ]
            return [
                {"name": "ix_applicant_profiles_research_status"},
                {"name": "ix_applicant_profiles_research_centre_id"},
            ]

        def get_foreign_keys(self, table_name):
            return [{"name": "fk_app_prof_research_centre"}] if table_name == "applicant_profiles" else []

        def get_check_constraints(self, table_name):
            return (
                [{"name": "ck_app_prof_dates_order"}, {"name": "ck_app_prof_research_status"}]
                if table_name == "applicant_profiles"
                else []
            )

    mock_op = MagicMock()
    mock_op.get_bind.return_value = object()
    mock_op.add_column.side_effect = lambda tbl, col: added_cols.append(col.name)
    mock_op.create_table.side_effect = lambda name, *args, **kwargs: created_tables.append(name)
    mock_op.drop_column.side_effect = lambda tbl, name: dropped_cols.append(name)
    mock_op.drop_table.side_effect = lambda name: dropped_tables.append(name)

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _InspectorUpgrade()):
        mod.upgrade()

    assert set(added_cols) == {
        "research_centre_id",
        "campus_or_college",
        "co_supervisor_name",
        "registration_date",
        "research_area",
        "research_status",
        "award_or_completion_date",
    }
    assert created_tables == ["anveshan_scholar_supervisions"]

    mock_op.reset_mock()
    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _InspectorDowngrade()):
        mod.downgrade()

    assert dropped_tables == ["anveshan_scholar_supervisions"]
    assert set(dropped_cols) == set(added_cols)


def test_research_scholars_supervision_history_and_centre_supervisor_integrations(scholars_env):
    c: TestClient = scholars_env["client"]
    u = scholars_env["users"]
    s = scholars_env["subjects"]
    db: _FakeAnveshanDb = scholars_env["db"]

    # Create Research Centre and 2 Supervisors through ANVESHAN
    rc_id = c.post(
        f"{ANVESHAN_BASE}/research-centres",
        json={
            "centre_code": "RC-SCI",
            "name": "School of Sciences & Engineering",
            "centre_type": "UNIVERSITY_DEPARTMENT",
            "city_or_campus": "Main Campus",
        },
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["id"]

    sup1_id = c.post(
        f"{ANVESHAN_BASE}/supervisors",
        json={
            "full_name": "Dr. Rajesh Khanna",
            "designation": "Associate Professor",
            "employee_or_faculty_code": "FAC-101",
            "phone": "9876540001",
            "email": "rajesh.khanna@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
            "campus_or_college": "Main Campus",
        },
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["id"]

    sup2_id = c.post(
        f"{ANVESHAN_BASE}/supervisors",
        json={
            "full_name": "Prof. Kavita Rao",
            "designation": "Professor",
            "employee_or_faculty_code": "FAC-102",
            "phone": "9876540002",
            "email": "kavita.rao@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
            "campus_or_college": "Main Campus",
        },
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["id"]

    # Update academic metadata for scholar1 & scholar2
    r_upd1 = c.patch(
        f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}",
        json={
            "research_centre_id": rc_id,
            "co_supervisor_name": "Dr. Nitin Joshi",
            "edit_reason": "Initial Research Centre linking",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_upd1.status_code == 200
    assert r_upd1.json()["data"]["research_centre_id"] == rc_id
    assert r_upd1.json()["data"]["campus_or_college"] == "Main Campus"

    r_upd2 = c.patch(
        f"{ANVESHAN_BASE}/scholars/{u['scholar2'].id}",
        json={"research_centre_id": rc_id},
        headers=_auth_header(u["mgr"]),
    )
    assert r_upd2.status_code == 200

    # Assign sup1 first, then reassign to sup2 (must preserve sup1 in history!)
    r_asg1 = c.post(
        f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}/assign-supervisor",
        json={
            "supervisor_id": sup1_id,
            "assigned_from": "2025-07-15",
            "change_reason": "Initial supervisor allocation",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_asg1.status_code == 200
    assert r_asg1.json()["data"]["supervisor_id"] == sup1_id

    r_asg2 = c.post(
        f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}/assign-supervisor",
        json={
            "supervisor_id": sup2_id,
            "assigned_from": "2026-01-10",
            "co_supervisor_name": "Dr. Nitin Joshi",
            "change_reason": "Specialized guidance realignment",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_asg2.status_code == 200
    detail_after_reassign = r_asg2.json()["data"]
    assert detail_after_reassign["supervisor_id"] == sup2_id
    history = detail_after_reassign["supervision_history"]
    assert len(history) == 2
    assert history[0]["supervisor_id"] == sup2_id and history[0]["is_current"] is True
    assert history[1]["supervisor_id"] == sup1_id and history[1]["is_current"] is False
    assert history[1]["ended_at"] == "2026-01-10"

    # Assign awarded scholar2 to sup2
    r_asg_s2 = c.post(
        f"{ANVESHAN_BASE}/scholars/{u['scholar2'].id}/assign-supervisor",
        json={"supervisor_id": sup2_id, "assigned_from": "2022-08-01"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_asg_s2.status_code == 200

    # Register a Ph.D. Process Tracking candidate matching scholar1's registration number -> NO duplicate row!
    r_cand_linked = c.post(
        f"{PHD_BASE}/candidates",
        json={
            "registration_number": "PHD/2025/001",
            "candidate_name": "Aarav Mishra",
            "candidate_email": "aarav@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
            "supervisor_id": sup2_id,
            "admission_batch": "2025",
            "research_mode": "FULL_TIME",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_cand_linked.status_code == 201

    # Also register an external-only Ph.D. Process Tracking candidate with sup1
    r_cand_ext = c.post(
        f"{PHD_BASE}/candidates",
        json={
            "registration_number": "PHD/2026/EXT-01",
            "candidate_name": "Meenal Verma",
            "candidate_email": "meenal.verma@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
            "supervisor_id": sup1_id,
            "admission_batch": "2026",
            "research_mode": "PART_TIME",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_cand_ext.status_code == 201
    # Transition formally recognized Ph.D. candidate out of QC_DRAFT stage (DEF-05 counting policy)
    ext_cand_id = uuid.UUID(r_cand_ext.json()["data"]["id"])
    next(x for x in db.candidates if x.id == ext_cand_id).workflow_stage = "DEAN_APPROVED"

    # Verify list has 3 distinct scholars (scholar1 merged without duplication, scholar2, external candidate)
    r_list = c.get(f"{ANVESHAN_BASE}/scholars", headers=_auth_header(u["dean"]))
    assert r_list.status_code == 200
    list_data = r_list.json()["data"]
    assert list_data["total"] == 3
    names = {it["scholar_name"] for it in list_data["items"]}
    assert names == {"Aarav Mishra", "Priya Tiwari", "Meenal Verma"}
    assert list_data["summary"]["total_scholars"] == 3
    assert list_data["summary"]["currently_registered"] == 2
    assert list_data["summary"]["completed_awarded"] == 1

    # Verify search & filters
    r_filt_year = c.get(
        f"{ANVESHAN_BASE}/scholars?registration_year=2022&research_status=AWARDED",
        headers=_auth_header(u["ad"]),
    )
    assert r_filt_year.status_code == 200
    assert [it["scholar_name"] for it in r_filt_year.json()["data"]["items"]] == ["Priya Tiwari"]

    r_filt_sup = c.get(
        f"{ANVESHAN_BASE}/scholars?supervisor_id={sup1_id}",
        headers=_auth_header(u["vc"]),
    )
    assert [it["scholar_name"] for it in r_filt_sup.json()["data"]["items"]] == ["Meenal Verma"]

    # Verify Supervisor 1 profile: Currently Guided (Meenal), Previously Guided (Aarav), Completed (0), Total = 2
    sup1_detail = c.get(f"{ANVESHAN_BASE}/supervisors/{sup1_id}", headers=_auth_header(u["dean"])).json()["data"]
    assert sup1_detail["scholar_metrics"] == {
        "currently_guided": 1,
        "previously_guided": 1,
        "completed_awarded": 0,
        "total_scholars": 2,
    }
    assert [it["scholar_name"] for it in sup1_detail["currently_guided_scholars"]] == ["Meenal Verma"]
    assert [it["scholar_name"] for it in sup1_detail["previously_guided_scholars"]] == ["Aarav Mishra"]

    # Verify Supervisor 2 profile: Currently Guided (Aarav), Previously Guided (0), Completed (Priya), Total = 2
    sup2_detail = c.get(f"{ANVESHAN_BASE}/supervisors/{sup2_id}", headers=_auth_header(u["vc"])).json()["data"]
    assert sup2_detail["scholar_metrics"] == {
        "currently_guided": 1,
        "previously_guided": 0,
        "completed_awarded": 1,
        "total_scholars": 2,
    }
    assert [it["scholar_name"] for it in sup2_detail["currently_guided_scholars"]] == ["Aarav Mishra"]
    assert [it["scholar_name"] for it in sup2_detail["completed_scholars"]] == ["Priya Tiwari"]

    # Verify Research Centre profile real counts
    rc_detail = c.get(f"{ANVESHAN_BASE}/research-centres/{rc_id}", headers=_auth_header(u["ad"])).json()["data"]
    assert rc_detail["scholar_metrics"] == {
        "total_scholars": 3,
        "currently_registered": 2,
        "completed_scholars": 1,
        "associated_supervisors": 2,
    }
    assert len(rc_detail["scholars"]) == 3

    # Verify ANVESHAN audit logs recorded
    anv_audits = [a for a in db.audit_logs if a.module == "ANVESHAN"]
    actions = {a.action for a in anv_audits}
    assert "SCHOLAR_PROFILE_UPDATED" in actions
    assert "SCHOLAR_SUPERVISOR_ASSIGNED" in actions
    assert "SCHOLAR_SUPERVISOR_REASSIGNED" in actions


def test_scholars_directory_rbac_privacy_and_validation(scholars_env):
    c: TestClient = scholars_env["client"]
    u = scholars_env["users"]

    # Unauthenticated & unauthorized roles blocked
    assert c.get(f"{ANVESHAN_BASE}/scholars").status_code == 401
    assert c.get(f"{ANVESHAN_BASE}/scholars", headers=_auth_header(u["sa"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/scholars", headers=_auth_header(u["scholar1"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/scholars", headers=_auth_header(u["assoc"])).status_code == 403

    # Assistant Dean / Dean / VC cannot mutate scholar profiles or supervisor assignments
    for ro_user in (u["ad"], u["dean"], u["vc"]):
        assert (
            c.patch(
                f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}",
                json={"campus_or_college": "Blocked Campus"},
                headers=_auth_header(ro_user),
            ).status_code
            == 403
        )
        assert (
            c.post(
                f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}/assign-supervisor",
                json={"supervisor_id": str(uuid.uuid4())},
                headers=_auth_header(ro_user),
            ).status_code
            == 403
        )

    # Validation: duplicate registration number rejected (409)
    r_dup = c.patch(
        f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}",
        json={"registration_number": "phd/2022/019"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_dup.status_code == 409

    # Validation: award date earlier than registration date rejected (422)
    r_bad_date = c.patch(
        f"{ANVESHAN_BASE}/scholars/{u['scholar1'].id}",
        json={
            "registration_date": "2025-07-15",
            "award_or_completion_date": "2024-01-01",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_bad_date.status_code == 422
