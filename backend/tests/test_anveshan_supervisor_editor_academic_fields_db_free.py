"""
Database-free end-to-end tests for Supervisor Academic & Research Profile Editor enhancements:
- 1.B Educational Qualifications (multiple, reverse chronological, separate from highest-qual field)
- 1.C Teaching Experience (optional, Currently Working disables end_year, year validation)
- 1.D Administrative Roles (optional, multiple, edit/remove)
- 2. VIDWAN ID (validation, URL normalization, public profile display)
- 7. Ph.D. Scholars & Supervision (Ongoing vs Complete + optional Completion Year, legacy mapping, Supervisor/Co-Supervisor)
- 4. Generated Academic CV PDF (ReportLab + pypdf text verification)
"""
from datetime import date, datetime, timezone
import io
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
import pypdf
import pytest

from app.main import app
from app.modules.anveshan.models import AnveshanScholarSupervision
from app.modules.anveshan.profile_extended_models import (
    AnveshanSupervisorHistoricalScholar,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from tests.test_anveshan_direct_public_profile_update_db_free import (
    _seed_base_entities,
)
from tests.test_anveshan_extended_profile_editor_db_free import (
    _FakeExtendedEditorDb,
    _client_for,
)
from tests.test_sama_phd_core_api_and_rbac_db_free import _auth_header, _authority, _user

ANVESHAN_BASE = "/api/modules/anveshan"


def _open_editor_session(client, sup, mgr_headers):
    r_key = client.post(
        f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
        headers=mgr_headers,
    )
    assert r_key.status_code in (200, 201)
    secret_key = r_key.json()["data"]["secret_key"]

    r_ver = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
        json={"employee_id": sup.employee_or_faculty_code, "secret_key": secret_key},
    )
    assert r_ver.status_code == 200
    return {"X-Anveshan-Edit-Csrf": r_ver.json()["data"]["csrf_token"]}


def test_alembic_migration_8b29c54e1053_head():
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    assert "8b29c54e1053" in script.get_heads()
    rev = script.get_revision("8b29c54e1053")
    assert rev is not None and rev.down_revision == "8b29c54e1052"


def test_qualifications_teaching_admin_roles_vidwan_and_generated_cv():
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    sup.academic_qualifications = "Ph.D. (Computer Science)"
    client = _client_for(db)
    try:
        headers = _open_editor_session(client, sup, ctx["mgr_headers"])

        # 1. Invalid teaching experience (end_year < start_year) rejected
        r_bad_teach = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/basic",
            headers=headers,
            json={
                "subject_id": str(sup.subject_id) if sup.subject_id else None,
                "research_centre_id": str(sup.research_centre_id) if sup.research_centre_id else None,
                "teaching_experience": [
                    {
                        "institution": "CSJMU",
                        "designation": "Assistant Professor",
                        "start_year": 2020,
                        "end_year": 2018,
                        "is_current": False,
                    }
                ],
            },
        )
        assert r_bad_teach.status_code in (400, 422)

        # 2. Save multiple educational qualifications, teaching experience (with is_current), and admin roles
        r_basic = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/basic",
            headers=headers,
            json={
                "subject_id": str(sup.subject_id) if sup.subject_id else None,
                "research_centre_id": str(sup.research_centre_id) if sup.research_centre_id else None,
                "educational_qualifications": [
                    {
                        "degree": "M.Tech.",
                        "specialization": "Software Engineering",
                        "institution": "IIT Kanpur",
                        "passing_year": 2010,
                    },
                    {
                        "degree": "Ph.D.",
                        "specialization": "Machine Learning",
                        "institution": "CSJMU",
                        "passing_year": 2015,
                        "details": "Thesis on Neural Networks",
                    },
                ],
                "teaching_experience": [
                    {
                        "institution": "Previous College",
                        "designation": "Lecturer",
                        "start_year": 2012,
                        "end_year": 2016,
                        "is_current": False,
                    },
                    {
                        "institution": "CSJMU Kanpur",
                        "designation": "Associate Professor",
                        "department": "CSE",
                        "start_year": 2017,
                        "end_year": 2099,  # cleared when is_current=True
                        "is_current": True,
                        "description": "Teaching AI and ML",
                    },
                ],
                "administrative_roles": [
                    {
                        "role": "Head of Department",
                        "institution": "CSJMU Kanpur",
                        "start_year": 2022,
                        "is_current": True,
                        "description": "Departmental academic leadership",
                    }
                ],
            },
        )
        assert r_basic.status_code == 200
        ws = r_basic.json()["data"]
        # Highest-qualification scalar preserved separately
        assert ws["academic_qualifications"] == "Ph.D. (Computer Science)"
        # Qualifications sorted reverse chronologically (2015 before 2010)
        assert [q["passing_year"] for q in ws["educational_qualifications"]] == [2015, 2010]
        # Teaching experience sorted latest/current first, and is_current cleared end_year
        assert ws["teaching_experience"][0]["is_current"] is True
        assert ws["teaching_experience"][0]["end_year"] is None
        assert ws["teaching_experience"][1]["end_year"] == 2016
        assert len(ws["administrative_roles"]) == 1

        # 3. VIDWAN ID validation & URL normalization
        r_bad_vid = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/identifiers",
            headers=headers,
            json={"vidwan_id": "not-a-vidwan-id"},
        )
        assert r_bad_vid.status_code in (400, 422)

        r_vid = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/identifiers",
            headers=headers,
            json={
                "orcid": "0000-0002-1825-0097",
                "vidwan_id": "https://vidwan.inflibnet.ac.in/profile/543210",
            },
        )
        assert r_vid.status_code == 200
        ws_id = r_vid.json()["data"]
        assert ws_id["vidwan_id"] == "543210"
        assert ws_id["vidwan_url"] == "https://vidwan.inflibnet.ac.in/profile/543210"
        assert ws_id["orcid"] == "0000-0002-1825-0097"

        # 4. Ph.D. Scholars: Ongoing, Completed with year, Completed without year, Legacy, & Canonical Co-Supervisor
        # Legacy record with DEGREE_AWARDED and no completion_year
        legacy_hs = AnveshanSupervisorHistoricalScholar(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            scholar_name="Legacy Awarded Scholar",
            department="CSE",
            research_topic="Legacy Topic",
            supervision_role="SUPERVISOR",
            current_status="DEGREE_AWARDED",
        )
        # Legacy record with CURRENTLY_ENROLLED -> must stay ONGOING
        legacy_ongoing = AnveshanSupervisorHistoricalScholar(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            scholar_name="Legacy Ongoing Scholar",
            department="CSE",
            research_topic="Ongoing Topic",
            supervision_role="CO_SUPERVISOR",
            current_status="CURRENTLY_ENROLLED",
        )
        db.sup_hist_scholars.extend([legacy_hs, legacy_ongoing])

        # Ongoing historical scholar (even if completion_year passed, must be cleared)
        r_h1 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/historical-scholars",
            headers=headers,
            json={
                "scholar_name": "Riya Ongoing",
                "supervision_role": "SUPERVISOR",
                "completion_status": "ONGOING",
                "completion_year": 2025,
                "research_topic": "Graph Neural Networks",
            },
        )
        assert r_h1.status_code == 200
        riya = next(s for s in r_h1.json()["data"]["scholars"] if s["scholar_name"] == "Riya Ongoing")
        assert riya["completion_status"] == "ONGOING"
        assert riya["completion_year"] is None

        # Completed historical scholar WITH completion year
        r_h2 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/historical-scholars",
            headers=headers,
            json={
                "scholar_name": "Amit Completed",
                "supervision_role": "CO_SUPERVISOR",
                "completion_status": "COMPLETE",
                "completion_year": 2023,
                "research_topic": "Quantum Cryptography",
            },
        )
        assert r_h2.status_code == 200
        amit = next(s for s in r_h2.json()["data"]["scholars"] if s["scholar_name"] == "Amit Completed")
        assert amit["completion_status"] == "COMPLETE"
        assert amit["completion_year"] == 2023

        # Canonical scholar linked as CO_SUPERVISOR, then updated to COMPLETE without mutating PhdCandidate
        cand = PhdCandidate(
            id=uuid.uuid4(),
            case_code="PHD-2026-CAN1",
            registration_number="PHD-CAN-01",
            candidate_name="Canonical Co-Supervised",
            anveshan_research_status="REGISTERED",
            workflow_stage="REGISTERED",
            admission_date=date(2021, 7, 1),
            thesis_title="Federated Healthcare",
        )
        db.candidates.append(cand)
        sv = AnveshanScholarSupervision(
            id=uuid.uuid4(),
            phd_candidate_id=cand.id,
            supervisor_id=sup.id,
            supervision_role="CO_SUPERVISOR",
            is_current=True,
            assigned_from=date(2021, 7, 1),
        )
        db.add(sv)

        r_comp = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links/{sv.id}",
            headers=headers,
            json={"completion_status": "COMPLETE", "completion_year": 2025},
        )
        assert r_comp.status_code == 200
        canon_out = next(
            s for s in r_comp.json()["data"]["scholars"] if s["supervision_id"] == str(sv.id)
        )
        assert canon_out["completion_status"] == "COMPLETE"
        assert canon_out["completion_year"] == 2025
        # Official PhdCandidate record was NOT mutated
        assert cand.anveshan_research_status == "REGISTERED"

        # 5. Public Supervisor Profile projection includes all new fields
        pub_prof = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup.id))
        assert pub_prof.vidwan_id == "543210"
        assert pub_prof.vidwan_url == "https://vidwan.inflibnet.ac.in/profile/543210"
        assert len(pub_prof.educational_qualifications) == 2
        assert len(pub_prof.teaching_experience) == 2
        assert len(pub_prof.administrative_roles) == 1
        assert len(pub_prof.historical_scholars) == 4
        leg_out = next(h for h in pub_prof.historical_scholars if h["scholar_name"] == "Legacy Awarded Scholar")
        assert leg_out["completion_status"] == "COMPLETE"
        assert leg_out["completion_year"] is None

        # 6. Generated Academic CV PDF (editor + public) contains all new sections & data
        r_cv = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/generated-cv")
        assert r_cv.status_code == 200
        assert r_cv.headers["content-type"].startswith("application/pdf")
        reader = pypdf.PdfReader(io.BytesIO(r_cv.content))
        pdf_text = "\n".join((page.extract_text() or "") for page in reader.pages)
        assert "Educational Qualifications" in pdf_text
        assert "IIT Kanpur" in pdf_text
        assert "Teaching Experience" in pdf_text
        assert "Associate Professor" in pdf_text
        assert "Administrative Roles" in pdf_text
        assert "Head of Department" in pdf_text
        assert "543210" in pdf_text
        assert "Ongoing Ph.D. Scholars" in pdf_text
        assert "Riya Ongoing" in pdf_text
        assert "Completed Ph.D. Scholars" in pdf_text
        assert "Amit Completed" in pdf_text
        assert "Completed: 2023" in pdf_text
    finally:
        app.dependency_overrides.clear()
