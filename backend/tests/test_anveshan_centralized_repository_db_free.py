"""
Database-free comprehensive test suite for ANVESHAN Centralized Researcher Repository:
- Alembic migration 8b29c54e1046 DDL & table constraints
- All 3 categories (Research Scholars, Supervisors, Faculty Researchers)
- 62-year DOB superannuation auto-calculation (including Feb 29 leap year), Manager override with mandatory reason, DOB change review flag
- Auto promotion (FACULTY_RESEARCHER -> SUPERVISOR) on active supervision & auto demotion when last active supervision ends, preserving full history
- Manual Research Scholar registration without VYASA user login & strict identity separation
- Full 9-section Researcher Profile, Search & Multi-filters, Deduplicated Publication/Citation Analytics
- Public Faculty Researchers visibility gating + strict PII exclusion
- RBAC (Manager mutations, Viewer read, Super Admin 403)
"""
from datetime import date
import importlib.util
from pathlib import Path
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.modules.anveshan.models import AnveshanSuperannuationOverrideHistory
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusSyncStatus,
    ScopusVerificationStatus,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre
from app.modules.sama_veda.phd.services.superannuation_policy import (
    calculate_superannuation_date,
)
from tests.test_anveshan_public_repository_db_free import _FakePublicRepoDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeCentralRepoDb(_FakePublicRepoDb):
    def __init__(self):
        super().__init__()
        self.superannuation_history: list[AnveshanSuperannuationOverrideHistory] = []

    def _rows_for_table(self, table_name: str) -> list:
        if table_name == "anveshan_superannuation_override_history":
            return self.superannuation_history
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m["anveshan_superannuation_override_history"] = self.superannuation_history
        return m


def _client_for(db: _FakeCentralRepoDb) -> TestClient:
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def test_alembic_8b29c54e1046_head_and_leap_year_superannuation_rule():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["8b29c54e1051"]

    mig_path = (
        backend_dir
        / "alembic"
        / "versions"
        / "8b29c54e1046_anveshan_centralized_researcher_repository.py"
    )
    spec = importlib.util.spec_from_file_location("central_repo_mig", str(mig_path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1046"
    assert mod.down_revision == "8b29c54e1045"

    ddl = str(
        CreateTable(AnveshanSuperannuationOverrideHistory.__table__).compile(
            dialect=postgresql.dialect()
        )
    )
    assert "anveshan_superannuation_override_history" in ddl
    assert "new_effective_date" in ddl

    # Leap-year DOB: 1976-02-29 + 62 years = 2038 (non-leap) -> 2038-02-28
    assert calculate_superannuation_date(date(1976, 2, 29)) == date(2038, 2, 28)
    assert calculate_superannuation_date(date(1970, 5, 15)) == date(2032, 5, 15)


def test_centralized_repository_three_categories_transitions_superannuation_and_dedup_analytics():
    db = _FakeCentralRepoDb()
    mgr = _user(email="manager@csjmu.ac.in", roles=["authority"], first_name="Research", last_name="Manager")
    mgr_auth = _authority(mgr, NivaranRole.MANAGER)
    dean = _user(email="dean@csjmu.ac.in", roles=["authority"], first_name="Academic", last_name="Dean")
    dean_auth = _authority(dean, NivaranRole.DEAN)
    sa = _user(email="sa@csjmu.ac.in", roles=["super_admin"], first_name="Super", last_name="Admin")
    subj = Subject(id=uuid.uuid4(), subject_cluster_id=uuid.uuid4(), name="Computer Science", code="CS", is_active=True)
    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        name="School of Computing",
        centre_code="RC-CS",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Main Campus",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    db.users.extend([mgr, dean, sa])
    db.authorities.extend([mgr_auth, dean_auth])
    db.subjects.append(subj)
    db.centres.append(rc)

    client = _client_for(db)
    try:
        # 1. RBAC: Super Admin excluded; Dean cannot mutate
        assert (
            client.get(f"{ANVESHAN_BASE}/researchers", headers=_auth_header(sa)).status_code == 403
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/scholars",
                headers=_auth_header(dean),
                json={"full_name": "Unauthorized Scholar"},
            ).status_code
            == 403
        )

        # 2. Register Faculty Researcher with leap-year DOB -> age-62 auto-calc (1976-02-29 -> 2038-02-28)
        r_fac = client.post(
            f"{ANVESHAN_BASE}/researchers/faculty",
            headers=_auth_header(mgr),
            json={
                "faculty_category": "FACULTY_RESEARCHER",
                "full_name": "Dr. Kavita Sen",
                "designation": "Associate Professor",
                "employee_or_faculty_code": "FAC-201",
                "date_of_birth": "1976-02-29",
                "email": "kavita.sen.private@example.org",
                "phone": "9876543211",
                "subject_id": str(subj.id),
                "research_centre_id": str(rc.id),
                "academic_qualifications": "Ph.D. (IIT Delhi)",
                "research_expertise": "Distributed AI",
                "research_interests": "Federated Learning",
            },
        )
        assert r_fac.status_code == 201
        fac_data = r_fac.json()["data"]
        fac_id = fac_data["id"]
        assert fac_data["faculty_category"] == "FACULTY_RESEARCHER"
        assert fac_data["calculated_superannuation_date"] == "2038-02-28"
        assert fac_data["effective_superannuation_date"] == "2038-02-28"
        assert fac_data["is_superannuation_overridden"] is False

        # 3. Override superannuation with mandatory reason -> fail blank reason, succeed with valid reason
        r_ov_bad = client.post(
            f"{ANVESHAN_BASE}/researchers/faculty/{fac_id}/superannuation-override",
            headers=_auth_header(mgr),
            json={"override_date": "2040-03-31", "reason": "x"},
        )
        assert r_ov_bad.status_code == 422

        r_ov_ok = client.post(
            f"{ANVESHAN_BASE}/researchers/faculty/{fac_id}/superannuation-override",
            headers=_auth_header(mgr),
            json={
                "override_date": "2040-03-31",
                "reason": "Re-employment extension approved by Executive Council",
            },
        )
        assert r_ov_ok.status_code == 200
        assert r_ov_ok.json()["data"]["institutional_info"]["is_superannuation_overridden"] is True
        assert r_ov_ok.json()["data"]["institutional_info"]["effective_superannuation_date"] == "2040-03-31"

        # Updating DOB while overridden preserves effective date & triggers review flag!
        r_dob_upd = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{fac_id}",
            headers=_auth_header(mgr),
            json={"date_of_birth": "1977-03-10"},
        )
        assert r_dob_upd.status_code == 200
        upd_data = r_dob_upd.json()["data"]
        assert upd_data["calculated_superannuation_date"] == "2039-03-10"
        assert upd_data["effective_superannuation_date"] == "2040-03-31"
        assert upd_data["superannuation_review_required"] is True

        # 4. Manual Research Scholar creation without User login & same name does NOT merge with faculty
        r_sch = client.post(
            f"{ANVESHAN_BASE}/scholars",
            headers=_auth_header(mgr),
            json={
                "full_name": "Rohan Deshmukh",
                "registration_number": "PHD/CS/2026/01",
                "email": "rohan.private@example.org",
                "contact_number": "9988776655",
                "subject_id": str(subj.id),
                "research_centre_id": str(rc.id),
                "research_title": "Post-Quantum Lattice Signatures",
                "research_area": "Cryptography",
                "research_status": "IN_PROGRESS",
            },
        )
        assert r_sch.status_code == 201
        sch_id = r_sch.json()["data"]["scholar_id"]
        assert r_sch.json()["data"]["record_source"] == "MANUAL"

        # Duplicate registration number rejected
        r_dup = client.post(
            f"{ANVESHAN_BASE}/scholars",
            headers=_auth_header(mgr),
            json={
                "full_name": "Duplicate Scholar",
                "registration_number": "phd/cs/2026/01",
            },
        )
        assert r_dup.status_code == 409

        # 5. Assigning Faculty Researcher as Scholar's supervisor auto-promotes to SUPERVISOR
        r_assign = client.post(
            f"{ANVESHAN_BASE}/scholars/{sch_id}/assign-supervisor",
            headers=_auth_header(mgr),
            json={
                "supervisor_id": fac_id,
                "assigned_from": "2026-01-15",
                "change_reason": "Primary supervision assignment",
            },
        )
        assert r_assign.status_code == 200
        assert db.supervisors[0].faculty_category == "SUPERVISOR"

        # Verify shared Scopus profile across both Scholar & Supervisor deduplicates analytics publications/citations
        pub_obj = AnveshanScopusPublication(
            id=uuid.uuid4(),
            scopus_eid="2-s2.0-85012345678",
            title="Unified Lattice Protocols",
            cited_by_count=42,
            publication_year=2025,
            data_source="SCOPUS_SEARCH",
        )
        db.scopus_publications.append(pub_obj)
        sc_fac = AnveshanScopusProfile(
            id=uuid.uuid4(),
            supervisor_id=uuid.UUID(fac_id),
            verified_scopus_id="57194700845",
            verification_status=ScopusVerificationStatus.VERIFIED.value,
            total_publications=1,
            total_citations=42,
            is_public_enabled=True,
            sync_status=ScopusSyncStatus.SYNCED.value,
            metrics_entitlement_status="AVAILABLE",
            citations_entitlement_status="AVAILABLE",
        )
        sc_sch = AnveshanScopusProfile(
            id=uuid.uuid4(),
            applicant_profile_id=uuid.UUID(sch_id),
            verified_scopus_id="57194700845",
            verification_status=ScopusVerificationStatus.VERIFIED.value,
            total_publications=1,
            total_citations=42,
            is_public_enabled=False,
            sync_status=ScopusSyncStatus.SYNCED.value,
            metrics_entitlement_status="AVAILABLE",
            citations_entitlement_status="AVAILABLE",
        )
        db.scopus_profiles.extend([sc_fac, sc_sch])
        db.scopus_pub_links.extend(
            [
                AnveshanScopusPublicationLink(
                    id=uuid.uuid4(),
                    scopus_profile_id=sc_fac.id,
                    publication_id=pub_obj.id,
                    is_active=True,
                ),
                AnveshanScopusPublicationLink(
                    id=uuid.uuid4(),
                    scopus_profile_id=sc_sch.id,
                    publication_id=pub_obj.id,
                    is_active=True,
                ),
            ]
        )

        # 6. Ending last active supervision auto-transitions SUPERVISOR -> FACULTY_RESEARCHER and keeps history
        r_end = client.post(
            f"{ANVESHAN_BASE}/scholars/{sch_id}/end-supervision",
            headers=_auth_header(mgr),
            json={
                "ended_at": "2026-06-01",
                "change_reason": "Thesis completed and degree awarded",
                "research_status": "AWARDED",
            },
        )
        assert r_end.status_code == 200
        assert db.supervisors[0].faculty_category == "FACULTY_RESEARCHER"
        assert len(r_end.json()["data"]["supervision_history"]) == 1
        assert r_end.json()["data"]["supervision_history"][0]["is_current"] is False
        assert r_end.json()["data"]["supervision_history"][0]["ended_at"] == "2026-06-01"

        # 7. Full 9-section profile & Unified Search + Analytics deduplication
        r_prof = client.get(
            f"{ANVESHAN_BASE}/researchers/FACULTY_RESEARCHER/{fac_id}",
            headers=_auth_header(dean),
        )
        assert r_prof.status_code == 200
        prof_json = r_prof.json()["data"]
        for section_key in (
            "overview",
            "institutional_info",
            "research_interests_expertise",
            "scopus_profile",
            "publications",
            "research_metrics",
            "supervision",
            "verification_visibility",
            "activity_sync_history",
        ):
            assert section_key in prof_json

        r_ana = client.get(
            f"{ANVESHAN_BASE}/researchers/analytics",
            headers=_auth_header(dean),
        )
        assert r_ana.status_code == 200
        ana = r_ana.json()["data"]
        assert ana["total_research_scholars"] == 1
        assert ana["total_faculty_researchers"] == 1
        assert ana["total_supervisors"] == 0
        # Deduplicated across sc_fac & sc_sch -> counted once!
        assert ana["deduplicated_publications_count"] == 1
        assert ana["deduplicated_citations_count"] == 42

        # 8. Public Faculty Researchers visibility approval & PII exclusion
        r_pub_before = client.get(f"{ANVESHAN_BASE}/public/faculty-researchers")
        assert r_pub_before.status_code == 200
        assert r_pub_before.json()["data"] == []

        r_vis = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{fac_id}/public-settings",
            headers=_auth_header(mgr),
            json={
                "is_public_visible": True,
                "is_qualifications_public": True,
                "is_interests_public": True,
            },
        )
        assert r_vis.status_code == 200

        r_pub_after = client.get(f"{ANVESHAN_BASE}/public/faculty-researchers")
        assert r_pub_after.status_code == 200
        pub_cards = r_pub_after.json()["data"]
        assert len(pub_cards) == 1
        assert pub_cards[0]["faculty_category"] == "FACULTY_RESEARCHER"
        serialized_public = str(pub_cards)
        assert "kavita.sen.private@example.org" not in serialized_public
        assert "9876543211" not in serialized_public
    finally:
        app.dependency_overrides.clear()


def test_supervisor_visibility_governance_metadata_filters_and_rbac():
    from datetime import datetime, timezone
    from app.modules.anveshan.models import AnveshanPublicProfile
    from app.modules.sama_veda.phd.models.registry import PhdSupervisor

    now = datetime.now(timezone.utc)
    db = _FakeCentralRepoDb()
    mgr = _user(email="mgr.vis@csjmu.ac.in", roles=["authority"])
    dean = _user(email="dean.vis@csjmu.ac.in", roles=["authority"])
    sa = _user(email="sa.vis@csjmu.ac.in", roles=["super_admin"])
    db.users.extend([mgr, dean, sa])
    db.authorities.extend(
        [
            _authority(mgr, NivaranRole.MANAGER),
            _authority(dean, NivaranRole.DEAN),
        ]
    )

    rc = PhdResearchCentre(id=uuid.uuid4(), name="School of Sciences", is_active=True)
    subj = Subject(id=uuid.uuid4(), name="Physics", code="PHY", is_active=True)
    db.centres.append(rc)
    db.subjects.append(subj)

    sup_pub = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Public Complete",
        faculty_category="SUPERVISOR",
        subject_id=subj.id,
        research_centre_id=rc.id,
        academic_qualifications="Ph.D. Physics",
        research_interests="Quantum Optics",
        is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    sup_priv = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Private Incomplete",
        faculty_category="SUPERVISOR",
        subject_id=subj.id,
        research_centre_id=rc.id,
        academic_qualifications="Ph.D. Physics",
        research_interests=None,
        is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    sup_none = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Not Configured",
        faculty_category="SUPERVISOR",
        subject_id=subj.id,
        research_centre_id=rc.id,
        academic_qualifications=None,
        research_interests=None,
        is_active=True,
        created_by_user_id=mgr.id,
        created_at=now,
        updated_at=now,
    )
    db.supervisors.extend([sup_pub, sup_priv, sup_none])
    db.public_profiles.extend(
        [
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_pub.id,
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_priv.id,
                is_public_visible=False,
            ),
        ]
    )

    client = _client_for(db)
    try:
        # 1. Manager sees PUBLIC, PRIVATE, NOT_CONFIGURED + accurate missing_public_fields
        r_mgr = client.get(
            f"{ANVESHAN_BASE}/researchers",
            params={"category": "SUPERVISOR"},
            headers=_auth_header(mgr),
        )
        assert r_mgr.status_code == 200, r_mgr.text
        by_name = {item["full_name"]: item for item in r_mgr.json()["data"]["items"]}
        assert by_name["Dr. Public Complete"]["has_public_profile"] is True
        assert by_name["Dr. Public Complete"]["public_visibility_status"] == "PUBLIC"
        assert by_name["Dr. Public Complete"]["missing_public_fields"] == []

        assert by_name["Dr. Private Incomplete"]["has_public_profile"] is True
        assert by_name["Dr. Private Incomplete"]["public_visibility_status"] == "PRIVATE"
        assert by_name["Dr. Private Incomplete"]["missing_public_fields"] == [
            "research_interests"
        ]

        assert by_name["Dr. Not Configured"]["has_public_profile"] is False
        assert by_name["Dr. Not Configured"]["public_visibility_status"] == "NOT_CONFIGURED"
        assert set(by_name["Dr. Not Configured"]["missing_public_fields"]) == {
            "academic_qualifications",
            "research_interests",
            "public_profile",
        }

        # 2. Visibility filters & invalid filter validation (PENDING not fabricated -> 422)
        for vis, expected_name in [
            ("PUBLIC", "Dr. Public Complete"),
            ("PRIVATE", "Dr. Private Incomplete"),
            ("NOT_CONFIGURED", "Dr. Not Configured"),
        ]:
            rf = client.get(
                f"{ANVESHAN_BASE}/researchers",
                params={"category": "SUPERVISOR", "visibility": vis},
                headers=_auth_header(mgr),
            )
            assert rf.status_code == 200
            names = [i["full_name"] for i in rf.json()["data"]["items"]]
            assert names == [expected_name]

        r_bad_vis = client.get(
            f"{ANVESHAN_BASE}/researchers",
            params={"visibility": "PENDING"},
            headers=_auth_header(mgr),
        )
        assert r_bad_vis.status_code == 422

        # 3. Non-Manager (Dean) does NOT receive governance metadata and cannot use visibility governance filter
        r_dean = client.get(
            f"{ANVESHAN_BASE}/researchers",
            params={"category": "SUPERVISOR"},
            headers=_auth_header(dean),
        )
        assert r_dean.status_code == 200
        for item in r_dean.json()["data"]["items"]:
            assert item["has_public_profile"] is None
            assert item["public_visibility_status"] is None
            assert item["missing_public_fields"] == []

        assert (
            client.get(
                f"{ANVESHAN_BASE}/researchers",
                params={"visibility": "NOT_CONFIGURED"},
                headers=_auth_header(dean),
            ).status_code
            == 403
        )

        # 4. Public endpoint remains strictly restricted to is_public_visible=True; PATCH remains Manager-only
        pub_res = client.get(f"{ANVESHAN_BASE}/public/supervisors")
        assert pub_res.status_code == 200
        assert [s["full_name"] for s in pub_res.json()["data"]] == ["Dr. Public Complete"]

        assert (
            client.patch(
                f"{ANVESHAN_BASE}/supervisors/{sup_priv.id}/public-settings",
                json={"is_public_visible": True},
                headers=_auth_header(dean),
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"{ANVESHAN_BASE}/supervisors/{sup_priv.id}/public-settings",
                json={"is_public_visible": True},
                headers=_auth_header(sa),
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()
