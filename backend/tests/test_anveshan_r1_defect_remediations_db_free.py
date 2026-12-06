"""
Regression test suite for ANVESHAN R1 Defect Remediations (DEF-01 through DEF-07).
"""
from datetime import date, datetime, timezone
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.superannuation_policy import is_dob_review_flagged
from tests.test_anveshan_centralized_repository_db_free import _FakeCentralRepoDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"
PHD_BASE = "/api/modules/sama-veda/phd"


def _client_for(db: _FakeCentralRepoDb) -> TestClient:
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def _setup_base_env(db: _FakeCentralRepoDb):
    mgr = _user(email="r1.mgr@csjmu.ac.in", roles=["authority"], first_name="Research", last_name="Manager")
    mgr_a = _authority(mgr, NivaranRole.MANAGER)
    dean = _user(email="r1.dean@csjmu.ac.in", roles=["authority"], first_name="Academic", last_name="Dean")
    dean_a = _authority(dean, NivaranRole.DEAN)
    subj = Subject(
        id=uuid.uuid4(),
        subject_cluster_id=uuid.uuid4(),
        name="Computer Science",
        code="CS",
        is_active=True,
    )
    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        name="School of Computing",
        centre_code="RC-COMP",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Main Campus",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    db.users.extend([mgr, dean])
    db.authorities.extend([mgr_a, dean_a])
    db.subjects.append(subj)
    db.centres.append(rc)
    return mgr, dean, subj, rc


def test_def01_unassigned_centre_analytics_and_def06_record_source():
    db = _FakeCentralRepoDb()
    mgr, dean, subj, rc = _setup_base_env(db)
    now = datetime.now(timezone.utc)

    # Scholar with assigned centre
    sch_assigned = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=None,
        manual_full_name="Assigned Scholar",
        phd_registration_number="PHD-RC-01",
        subject_id=subj.id,
        subject_name=subj.name,
        research_centre_id=rc.id,
        is_active=True,
        research_status="REGISTERED",
        created_at=now,
        updated_at=now,
    )
    # Two scholars with research_centre_id = None, one linked to an unassigned candidate with snapshot
    cand_unassigned_snapshot = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-SNAP1",
        registration_number="PHD-SNAP-01",
        candidate_name="Zebra Snapshot",
        candidate_email="zebra@csjmu.ac.in",
        subject_id=subj.id,
        subject_name_snapshot=subj.name,
        research_centre_id=None,
        research_centre_name_snapshot="Wrong Snapshot College",
        supervisor_id=None,
        supervisor_name_snapshot="None",
        admission_batch="2025",
        research_mode="FULL_TIME",
        workflow_stage="DEAN_APPROVED",
        step1_status="DEAN_APPROVED",
        step2_status="NOT_STARTED",
        is_cancelled=False,
        anveshan_is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    sch_unassigned_manual = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=None,
        manual_full_name="Alpha No Centre",
        phd_registration_number="PHD-NOC-02",
        subject_id=subj.id,
        subject_name=subj.name,
        research_centre_id=None,
        is_active=True,
        research_status="REGISTERED",
        created_at=now,
        updated_at=now,
    )
    db.applicant_profiles.extend([sch_assigned, sch_unassigned_manual])
    db.candidates.append(cand_unassigned_snapshot)

    # Make public profile to verify record_source is NOT exposed publicly
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SCHOLAR",
            applicant_profile_id=sch_assigned.id,
            is_public_visible=True,
            public_slug="assigned-scholar",
            created_at=now,
            updated_at=now,
        )
    )

    c = _client_for(db)
    try:
        r_ana = c.get(f"{ANVESHAN_BASE}/researchers/analytics", headers=_auth_header(dean))
        assert r_ana.status_code == 200
        rc_rows = r_ana.json()["data"]["by_research_centre"]
        unassigned = [row for row in rc_rows if row["id"] is None]
        assert len(unassigned) == 1
        assert unassigned[0]["name"] == "Unassigned / Pending Centre"
        assert unassigned[0]["scholars"] == 2
        assert "Wrong Snapshot College" not in {row["name"] for row in rc_rows}

        r_repo = c.get(f"{ANVESHAN_BASE}/researchers?category=SCHOLAR", headers=_auth_header(dean))
        assert r_repo.status_code == 200
        src_by_name = {it["full_name"]: it["record_source"] for it in r_repo.json()["data"]["items"]}
        assert src_by_name["Assigned Scholar"] == "MANUAL"
        assert src_by_name["Zebra Snapshot"] == "PHD_TRACKING"

        r_pub = c.get(f"{ANVESHAN_BASE}/public/scholars")
        assert r_pub.status_code == 200
        assert "record_source" not in str(r_pub.json()["data"])
    finally:
        app.dependency_overrides.clear()


def test_def02_supervisor_directory_excludes_faculty_researchers_and_def07_optional_phone():
    db = _FakeCentralRepoDb()
    mgr, dean, subj, rc = _setup_base_env(db)
    c = _client_for(db)
    try:
        # DEF-07: FACULTY_RESEARCHER creation succeeds without phone, while invalid phone fails 422
        r_fr_bad_phone = c.post(
            f"{ANVESHAN_BASE}/researchers/faculty",
            headers=_auth_header(mgr),
            json={
                "faculty_category": "FACULTY_RESEARCHER",
                "full_name": "Dr. Bad Phone FR",
                "phone": "bad-phone",
            },
        )
        assert r_fr_bad_phone.status_code == 422

        r_fr = c.post(
            f"{ANVESHAN_BASE}/researchers/faculty",
            headers=_auth_header(mgr),
            json={
                "faculty_category": "FACULTY_RESEARCHER",
                "full_name": "Dr. NoPhone Researcher",
                "designation": "Assistant Professor",
                "subject_id": str(subj.id),
                "research_centre_id": str(rc.id),
            },
        )
        assert r_fr.status_code == 201
        fr_id = r_fr.json()["data"]["id"]
        assert r_fr.json()["data"]["phone"] is None

        # Also update Faculty Researcher clearing/omitting phone
        r_fr_upd = c.patch(
            f"{ANVESHAN_BASE}/supervisors/{fr_id}",
            headers=_auth_header(mgr),
            json={"designation": "Associate Professor", "phone": None},
        )
        assert r_fr_upd.status_code == 200
        assert r_fr_upd.json()["data"]["phone"] is None

        # Create Supervisor
        r_sup = c.post(
            f"{ANVESHAN_BASE}/supervisors",
            headers=_auth_header(mgr),
            json={
                "faculty_category": "SUPERVISOR",
                "full_name": "Prof. Real Supervisor",
                "phone": "9876501234",
                "subject_id": str(subj.id),
                "research_centre_id": str(rc.id),
            },
        )
        assert r_sup.status_code == 201

        # DEF-02: Legacy Supervisor Directory excludes FACULTY_RESEARCHER by default
        r_anv_sups = c.get(f"{ANVESHAN_BASE}/supervisors", headers=_auth_header(dean))
        assert r_anv_sups.status_code == 200
        assert [x["full_name"] for x in r_anv_sups.json()["data"]["items"]] == ["Prof. Real Supervisor"]

        r_phd_sups = c.get(f"{PHD_BASE}/supervisors", headers=_auth_header(dean))
        assert r_phd_sups.status_code == 200
        assert [x["full_name"] for x in r_phd_sups.json()["data"]["items"]] == ["Prof. Real Supervisor"]

        # Combined listing works only when explicitly requested
        r_combined = c.get(
            f"{ANVESHAN_BASE}/supervisors?include_faculty_researchers=true",
            headers=_auth_header(dean),
        )
        assert r_combined.status_code == 200
        assert {x["full_name"] for x in r_combined.json()["data"]["items"]} == {
            "Prof. Real Supervisor",
            "Dr. NoPhone Researcher",
        }
    finally:
        app.dependency_overrides.clear()


def test_def03_dob_review_policy_and_8b29c54e1047_migration():
    assert is_dob_review_flagged(date(2026, 4, 17)) is True
    assert is_dob_review_flagged(date(1910, 1, 1)) is True
    assert is_dob_review_flagged(date(1975, 6, 15)) is False
    assert is_dob_review_flagged(None) is False

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["8b29c54e1049"]

    mig_path = (
        backend_dir
        / "alembic"
        / "versions"
        / "8b29c54e1047_anveshan_r1_defect_remediation.py"
    )
    spec = importlib.util.spec_from_file_location("r1_def_mig", str(mig_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1047"
    assert mod.down_revision == "8b29c54e1046"

    executed_sql: list[str] = []
    added_cols: list[str] = []

    class _Inspector:
        def get_columns(self, table_name):
            if table_name == "sama_phd_supervisors":
                return [
                    {"name": "date_of_birth"},
                    {"name": "superannuation_review_required"},
                    {"name": "is_superannuation_overridden"},
                ]
            return [{"name": c} for c in added_cols] if table_name == "sama_phd_candidates" else []

    mock_op = MagicMock()
    mock_op.get_bind.return_value = object()
    mock_op.execute.side_effect = lambda stmt: executed_sql.append(str(stmt))
    mock_op.add_column.side_effect = lambda tbl, col: added_cols.append(col.name)

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _Inspector()):
        mod.upgrade()

    assert any("UPDATE sama_phd_supervisors" in s and "18 years" in s for s in executed_sql)
    assert set(added_cols) == {
        "anveshan_is_active",
        "anveshan_research_status",
        "anveshan_department",
        "anveshan_campus_or_college",
        "anveshan_research_area",
    }


def test_def04_user_linked_and_phd_tracking_scholar_updates():
    db = _FakeCentralRepoDb()
    mgr, dean, subj, rc = _setup_base_env(db)
    now = datetime.now(timezone.utc)

    # 1. User-linked scholar
    sch_user = _user(
        email="orig.user@csjmu.ac.in",
        roles=["applicant"],
        first_name="Original",
        last_name="Name",
        is_active=True,
    )
    sch_user.phone = "9000000001"
    ap_linked = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=sch_user.id,
        phd_registration_number="PHD-USR-01",
        subject_id=subj.id,
        subject_name=subj.name,
        is_active=True,
        research_status="REGISTERED",
        created_at=now,
        updated_at=now,
    )
    db.users.append(sch_user)
    db.applicant_profiles.append(ap_linked)

    # 2. PHD_TRACKING-only scholar (DEAN_APPROVED, not CLOSED/QC_DRAFT) + Supervisor
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        faculty_category="SUPERVISOR",
        full_name="Dr. Track Sup",
        email="tracksup@csjmu.ac.in",
        phone="9111111111",
        is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    cand = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-TRK1",
        registration_number="PHD-TRK-01",
        candidate_name="Tracking Scholar",
        candidate_email="trk@csjmu.ac.in",
        candidate_phone="9222222222",
        subject_id=subj.id,
        subject_name_snapshot=subj.name,
        research_centre_id=rc.id,
        research_centre_name_snapshot=rc.name,
        supervisor_id=sup.id,
        supervisor_name_snapshot=sup.full_name,
        admission_batch="2025",
        research_mode="FULL_TIME",
        workflow_stage="DEAN_APPROVED",
        step1_status="DEAN_APPROVED",
        step2_status="NOT_STARTED",
        is_cancelled=False,
        anveshan_is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    db.supervisors.append(sup)
    db.candidates.append(cand)

    c = _client_for(db)
    try:
        # Edit User-linked Scholar identity fields
        r_upd_user = c.patch(
            f"{ANVESHAN_BASE}/scholars/{sch_user.id}",
            headers=_auth_header(mgr),
            json={
                "full_name": "Updated Manager Name",
                "email": "updated.mgr@csjmu.ac.in",
                "contact_number": "9888877777",
                "edit_reason": "Correction by Research Manager",
            },
        )
        assert r_upd_user.status_code == 200
        assert len(db.applicant_profiles) == 1
        assert sch_user.email == "orig.user@csjmu.ac.in"  # Core User untouched
        assert r_upd_user.json()["data"]["scholar_name"] == "Updated Manager Name"
        assert r_upd_user.json()["data"]["email"] == "updated.mgr@csjmu.ac.in"
        assert r_upd_user.json()["data"]["contact_number"] == "9888877777"

        r_prof_user = c.get(
            f"{ANVESHAN_BASE}/researchers/SCHOLAR/{sch_user.id}",
            headers=_auth_header(dean),
        )
        assert r_prof_user.status_code == 200
        assert r_prof_user.json()["data"]["full_name"] == "Updated Manager Name"
        assert r_prof_user.json()["data"]["institutional_info"]["email"] == "updated.mgr@csjmu.ac.in"

        # Edit PHD_TRACKING-only Scholar (is_active + research_status + department) without duplicate profile
        r_upd_cand = c.patch(
            f"{ANVESHAN_BASE}/scholars/{cand.id}",
            headers=_auth_header(mgr),
            json={
                "is_active": False,
                "research_status": "COMPLETED",
                "department": "AI & Data Science",
                "research_area": "Explainable Models",
                "edit_reason": "Degree awarded sync",
            },
        )
        assert r_upd_cand.status_code == 200
        assert len(db.applicant_profiles) == 1  # No duplicate ApplicantProfile created!
        assert cand.workflow_stage == "DEAN_APPROVED"  # Historical workflow stage preserved!
        cand_data = r_upd_cand.json()["data"]
        assert cand_data["is_active"] is False
        assert cand_data["account_status"] == "INACTIVE"
        assert cand_data["research_status"] == "COMPLETED"
        assert cand_data["department"] == "AI & Data Science"
        assert cand_data["research_area"] == "Explainable Models"
    finally:
        app.dependency_overrides.clear()


def test_def05_approved_institutional_counting_policy():
    db = _FakeCentralRepoDb()
    mgr, dean, subj, rc = _setup_base_env(db)
    now = datetime.now(timezone.utc)

    # 1. Active user-linked registered scholar (INCLUDED, ACTIVE)
    u_act = _user(email="act.sch@csjmu.ac.in", roles=["applicant"], first_name="Active", last_name="Scholar", is_active=True)
    ap_act = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=u_act.id,
        phd_registration_number="PHD-INC-01",
        subject_id=subj.id,
        subject_name=subj.name,
        is_active=True,
        research_status="IN_PROGRESS",
        created_at=now,
        updated_at=now,
    )
    # 2. Inactive user with valid ApplicantProfile (INCLUDED, INACTIVE)
    u_inact = _user(email="inact.sch@csjmu.ac.in", roles=["applicant"], first_name="Inactive", last_name="Scholar", is_active=False)
    ap_inact = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=u_inact.id,
        phd_registration_number="PHD-INC-02",
        subject_id=subj.id,
        subject_name=subj.name,
        is_active=True,
        research_status="REGISTERED",
        created_at=now,
        updated_at=now,
    )
    # 3. Manual Scholar without User login (INCLUDED, ACTIVE)
    ap_man = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=None,
        manual_full_name="Manual Valid Scholar",
        phd_registration_number="PHD-MAN-03",
        subject_id=subj.id,
        subject_name=subj.name,
        is_active=True,
        research_status="REGISTERED",
        created_at=now,
        updated_at=now,
    )
    # 4 & 5. Bare applicant Users with NO ApplicantProfile or PhdCandidate (EXCLUDED -> Pending/Incomplete)
    u_bare_act = _user(email="bare1@csjmu.ac.in", roles=["applicant"], first_name="Bare", last_name="One", is_active=True)
    u_bare_inact = _user(email="bare2@csjmu.ac.in", roles=["applicant"], first_name="Bare", last_name="Two", is_active=False)

    # 6. Formally recognized PhD candidate DEAN_APPROVED (INCLUDED, ACTIVE)
    c_rec = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-REC1",
        registration_number="PHD-INC-04",
        candidate_name="Recognized Candidate",
        candidate_email="rec@csjmu.ac.in",
        subject_id=subj.id,
        subject_name_snapshot=subj.name,
        research_centre_id=rc.id,
        research_centre_name_snapshot=rc.name,
        supervisor_name_snapshot="Sup",
        admission_batch="2025",
        research_mode="FULL_TIME",
        workflow_stage="DEAN_APPROVED",
        step1_status="DEAN_APPROVED",
        step2_status="NOT_STARTED",
        is_cancelled=False,
        anveshan_is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    # 7. QC_DRAFT candidate (EXCLUDED -> Pending/Incomplete)
    c_draft = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-DRFT",
        registration_number="PHD-DRFT-01",
        candidate_name="Draft Candidate",
        candidate_email="draft@csjmu.ac.in",
        subject_id=subj.id,
        subject_name_snapshot=subj.name,
        research_centre_id=rc.id,
        research_centre_name_snapshot=rc.name,
        supervisor_name_snapshot="Sup",
        admission_batch="2025",
        research_mode="FULL_TIME",
        workflow_stage="QC_DRAFT",
        step1_status="NOT_SUBMITTED",
        step2_status="NOT_STARTED",
        is_cancelled=False,
        anveshan_is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    # 8. CLOSED candidate (EXCLUDED -> Closed)
    c_closed = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-CLSD",
        registration_number="PHD-CLSD-01",
        candidate_name="Closed Candidate",
        candidate_email="closed@csjmu.ac.in",
        subject_id=subj.id,
        subject_name_snapshot=subj.name,
        research_centre_id=rc.id,
        research_centre_name_snapshot=rc.name,
        supervisor_name_snapshot="Sup",
        admission_batch="2021",
        research_mode="FULL_TIME",
        workflow_stage="CLOSED",
        step1_status="DEAN_APPROVED",
        step2_status="VIVA_SCHEDULED",
        is_cancelled=False,
        anveshan_is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )

    db.users.extend([u_act, u_inact, u_bare_act, u_bare_inact])
    db.applicant_profiles.extend([ap_act, ap_inact, ap_man])
    db.candidates.extend([c_rec, c_draft, c_closed])

    c = _client_for(db)
    try:
        ana = c.get(f"{ANVESHAN_BASE}/researchers/analytics", headers=_auth_header(dean)).json()["data"]
        assert ana["total_research_scholars"] == 4
        assert ana["active_research_scholars"] == 3
        assert ana["inactive_research_scholars"] == 1
        assert ana["pending_incomplete_records"] == 3  # 2 bare users + 1 QC_DRAFT
        assert ana["excluded_closed_phd_candidates"] == 1

        r_def = c.get(f"{ANVESHAN_BASE}/researchers?category=SCHOLAR", headers=_auth_header(dean)).json()["data"]
        names_default = {it["full_name"] for it in r_def["items"]}
        assert names_default == {
            "Active Scholar",
            "Inactive Scholar",
            "Manual Valid Scholar",
            "Recognized Candidate",
        }
        assert r_def["summary"]["pending_incomplete_records"] == 3

        # Explicit opt-in returns all 8 scholar records
        r_all = c.get(
            f"{ANVESHAN_BASE}/researchers?category=SCHOLAR&include_incomplete=true",
            headers=_auth_header(dean),
        ).json()["data"]
        assert r_all["total"] == 8
    finally:
        app.dependency_overrides.clear()
