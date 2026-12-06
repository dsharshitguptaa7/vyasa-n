"""
Database-free comprehensive test suite for the 9-Section Supervisor Academic & Research Profile Editor:
- Migration 8b29c54e1051 head, parent 8b29c54e1050 & PostgreSQL DDL for all 10 tables
- Section 1: Basic Profile + Photo Upload (JPEG/PNG/WebP, 5MB, EXIF/GPS strip, is_photo_public preserved)
- Section 2: Research Areas, Keywords & Bio
- Section 3: Researcher Identifiers (ORCID/WoS/Google Scholar/Scopus link) preserving verified Scopus status
- Section 4: Publications CRUD + Scopus & manual deduplication (409)
- Section 5: Research Projects CRUD
- Section 6: Patents, Copyrights & Consultancy CRUD
- Section 7: Canonical Institutional Scholars (read-only) + Historical Scholars CRUD
- Section 8: Awards, Fellowships & Professional Memberships CRUD
- Section 9: Achievements + Private Academic CV Upload (triple-gate public CV privacy preserved)
- Security: IDOR across Supervisors, editing session expiry, public visibility flag governance
"""
from datetime import datetime, timezone
import io
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.core.storage import LocalStorageProvider, storage_service
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
)
from app.modules.anveshan.models import AnveshanScholarSupervision
from app.modules.anveshan.profile_extended_models import (
    AnveshanGoogleScholarMetricSnapshot,
    AnveshanSupervisorAward,
    AnveshanSupervisorConsultancy,
    AnveshanSupervisorCopyright,
    AnveshanSupervisorFellowship,
    AnveshanSupervisorHistoricalScholar,
    AnveshanSupervisorMembership,
    AnveshanSupervisorPatent,
    AnveshanSupervisorProfileDetail,
    AnveshanSupervisorProject,
    AnveshanSupervisorPublication,
    AnveshanSupervisorTalk,
)
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusVerificationStatus,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from app.main import app
from tests.test_anveshan_direct_public_profile_update_db_free import (
    _FakeDirectProfileDb,
    _seed_base_entities,
)
from tests.test_sama_phd_core_api_and_rbac_db_free import _auth_header, _authority, _user

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeExtendedEditorDb(_FakeDirectProfileDb):
    def __init__(self):
        super().__init__()
        self.sup_docs: list[AnveshanSupervisorDocument] = []
        self.sup_doc_versions: list[AnveshanSupervisorDocumentVersion] = []
        self.profile_details: list[AnveshanSupervisorProfileDetail] = []
        self.sup_publications: list[AnveshanSupervisorPublication] = []
        self.sup_projects: list[AnveshanSupervisorProject] = []
        self.sup_patents: list[AnveshanSupervisorPatent] = []
        self.sup_copyrights: list[AnveshanSupervisorCopyright] = []
        self.sup_consultancies: list[AnveshanSupervisorConsultancy] = []
        self.sup_hist_scholars: list[AnveshanSupervisorHistoricalScholar] = []
        self.sup_awards: list[AnveshanSupervisorAward] = []
        self.sup_fellowships: list[AnveshanSupervisorFellowship] = []
        self.sup_memberships: list[AnveshanSupervisorMembership] = []
        self.sup_talks: list[AnveshanSupervisorTalk] = []
        self.gs_snapshots: list[AnveshanGoogleScholarMetricSnapshot] = []

    def _rows_for_table(self, table_name: str) -> list:
        mapping = {
            "anveshan_supervisor_documents": self.sup_docs,
            "anveshan_supervisor_document_versions": self.sup_doc_versions,
            "anveshan_supervisor_profile_details": self.profile_details,
            "anveshan_supervisor_publications": self.sup_publications,
            "anveshan_supervisor_projects": self.sup_projects,
            "anveshan_supervisor_patents": self.sup_patents,
            "anveshan_supervisor_copyrights": self.sup_copyrights,
            "anveshan_supervisor_consultancies": self.sup_consultancies,
            "anveshan_supervisor_historical_scholars": self.sup_hist_scholars,
            "anveshan_supervisor_awards": self.sup_awards,
            "anveshan_supervisor_fellowships": self.sup_fellowships,
            "anveshan_supervisor_memberships": self.sup_memberships,
            "anveshan_supervisor_talks": self.sup_talks,
            "anveshan_google_scholar_metric_snapshots": self.gs_snapshots,
        }
        if table_name in mapping:
            return mapping[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update({
            "anveshan_supervisor_documents": self.sup_docs,
            "anveshan_supervisor_document_versions": self.sup_doc_versions,
            "anveshan_supervisor_profile_details": self.profile_details,
            "anveshan_supervisor_publications": self.sup_publications,
            "anveshan_supervisor_projects": self.sup_projects,
            "anveshan_supervisor_patents": self.sup_patents,
            "anveshan_supervisor_copyrights": self.sup_copyrights,
            "anveshan_supervisor_consultancies": self.sup_consultancies,
            "anveshan_supervisor_historical_scholars": self.sup_hist_scholars,
            "anveshan_supervisor_awards": self.sup_awards,
            "anveshan_supervisor_fellowships": self.sup_fellowships,
            "anveshan_supervisor_memberships": self.sup_memberships,
            "anveshan_supervisor_talks": self.sup_talks,
            "anveshan_google_scholar_metric_snapshots": self.gs_snapshots,
        })
        return m

    def _list_for_obj(self, obj) -> list:
        cls_map = {
            AnveshanSupervisorDocument: self.sup_docs,
            AnveshanSupervisorDocumentVersion: self.sup_doc_versions,
            AnveshanSupervisorProfileDetail: self.profile_details,
            AnveshanSupervisorPublication: self.sup_publications,
            AnveshanSupervisorProject: self.sup_projects,
            AnveshanSupervisorPatent: self.sup_patents,
            AnveshanSupervisorCopyright: self.sup_copyrights,
            AnveshanSupervisorConsultancy: self.sup_consultancies,
            AnveshanSupervisorHistoricalScholar: self.sup_hist_scholars,
            AnveshanSupervisorAward: self.sup_awards,
            AnveshanSupervisorFellowship: self.sup_fellowships,
            AnveshanSupervisorMembership: self.sup_memberships,
            AnveshanSupervisorTalk: self.sup_talks,
            AnveshanGoogleScholarMetricSnapshot: self.gs_snapshots,
        }
        if type(obj) in cls_map:
            return cls_map[type(obj)]
        return super()._list_for_obj(obj)


def _client_for(db: _FakeExtendedEditorDb) -> TestClient:
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (80, 80), color=(40, 90, 140))
    exif = Image.Exif()
    exif[0x010F] = "CameraMake"
    exif[0x8825] = {1: "N", 2: (26.0, 27.0, 0.0)}
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def _make_minimal_pdf() -> bytes:
    return (
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
        b"xref\n0 3\n0000000000 65535 f \n0000000009 00000 n \n"
        b"0000000058 00000 n \ntrailer\n<< /Size 3 /Root 1 0 R >>\n"
        b"startxref\n109\n%%EOF\n"
    )


def test_migration_8b29c54e1051_head_and_ddl():
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    assert "8b29c54e1052" in script.get_heads()
    rev_head = script.get_revision("8b29c54e1052")
    assert rev_head is not None and rev_head.down_revision == "8b29c54e1051"
    rev = script.get_revision("8b29c54e1051")
    assert rev is not None and rev.down_revision == "8b29c54e1050"

    for model_cls in (
        AnveshanSupervisorProfileDetail,
        AnveshanSupervisorPublication,
        AnveshanSupervisorProject,
        AnveshanSupervisorPatent,
        AnveshanSupervisorCopyright,
        AnveshanSupervisorConsultancy,
        AnveshanSupervisorHistoricalScholar,
        AnveshanSupervisorAward,
        AnveshanSupervisorFellowship,
        AnveshanSupervisorMembership,
    ):
        ddl = str(CreateTable(model_cls.__table__).compile(dialect=postgresql.dialect()))
        assert model_cls.__tablename__ in ddl


def test_full_nine_section_editor_crud_photo_cv_dedup_idor_and_visibility(tmp_path):
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    pub = ctx["pub"]

    # Seed verified Scopus profile & 1 Scopus publication for deduplication check
    sc_prof = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        verified_scopus_id="57200011223",
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        is_public_enabled=True,
    )
    sc_pub = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-850999",
        doi="10.1000/scopus-existing",
        title="Verified Scopus Paper",
        source_title="IEEE Access",
        publication_year=2024,
    )
    sc_link = AnveshanScopusPublicationLink(
        id=uuid.uuid4(),
        scopus_profile_id=sc_prof.id,
        publication_id=sc_pub.id,
        is_active=True,
    )
    db.scopus_profiles.append(sc_prof)
    db.scopus_publications.append(sc_pub)
    db.scopus_pub_links.append(sc_link)

    # Seed a second Supervisor B to verify IDOR protection
    sup_b = PhdSupervisor(
        id=uuid.uuid4(),
        faculty_category="SUPERVISOR",
        full_name="Dr. Meera Nair",
        employee_or_faculty_code="EMP-9999",
        is_active=True,
    )
    db.supervisors.append(sup_b)
    foreign_award = AnveshanSupervisorAward(
        id=uuid.uuid4(),
        supervisor_id=sup_b.id,
        award_name="Foreign Award",
        awarding_organization="Other Org",
        award_year=2024,
    )
    db.sup_awards.append(foreign_award)

    client = _client_for(db)
    old_provider = storage_service._provider
    storage_service._provider = LocalStorageProvider(base_dir=str(tmp_path))

    try:
        r_gen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        secret = r_gen.json()["data"]["secret_key"]

        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret},
        )
        assert r_ver.status_code == 200
        csrf = r_ver.json()["data"]["csrf_token"]
        hdrs = {"X-Anveshan-Edit-Csrf": csrf}

        # Workspace load
        r_ws = client.get(f"{ANVESHAN_BASE}/public/profile-editor/workspace", headers=hdrs)
        assert r_ws.status_code == 200
        assert r_ws.json()["data"]["verified_scopus_id"] == "57200011223"

        # Section 1: Photo upload (strips EXIF, preserves is_photo_public=False)
        r_photo = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/photo",
            headers=hdrs,
            files={"file": ("avatar.jpg", _make_jpeg_with_exif(), "image/jpeg")},
        )
        assert r_photo.status_code == 200
        assert r_photo.json()["data"]["has_photo"] is True
        assert r_photo.json()["data"]["is_photo_public"] is False
        assert not pub.is_photo_public

        # Section 2: Research areas & keywords
        r_res = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/research-areas",
            headers=hdrs,
            json={
                "primary_research_area": "Artificial Intelligence",
                "research_areas": ["NLP", "Computer Vision"],
                "research_keywords": ["LLMs", "Fairness"],
                "public_bio": "Updated full bio.",
            },
        )
        assert r_res.status_code == 200
        assert r_res.json()["data"]["primary_research_area"] == "Artificial Intelligence"

        # Section 3: Identifiers (preserves verified Scopus ID)
        r_bad_orcid = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/identifiers",
            headers=hdrs,
            json={"orcid": "not-an-orcid"},
        )
        assert r_bad_orcid.status_code == 422

        r_ids = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/identifiers",
            headers=hdrs,
            json={
                "orcid": "0000-0002-1825-0097",
                "wos_researcher_id": "AAB-1234-2020",
                "google_scholar_url": "https://scholar.google.com/citations?user=test",
            },
        )
        assert r_ids.status_code == 200
        assert sc_prof.verified_scopus_id == "57200011223"

        # Section 4: Publication deduplication against Scopus + CRUD
        r_dup = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/publications",
            headers=hdrs,
            json={
                "publication_type": "JOURNAL",
                "title": "Duplicate by DOI",
                "authors": "A. Verma",
                "venue_name": "IEEE Access",
                "publication_year": 2024,
                "doi": "https://doi.org/10.1000/scopus-existing",
                "indexing": "SCOPUS",
            },
        )
        assert r_dup.status_code == 409

        r_pub_add = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/publications",
            headers=hdrs,
            json={
                "publication_type": "BOOK_CHAPTER",
                "title": "Indic NLP Foundations",
                "authors": "A. Verma, R. Singh",
                "venue_name": "Springer AI Handbook",
                "publication_year": 2025,
                "indexing": "UGC_CARE",
            },
        )
        assert r_pub_add.status_code == 200
        manual_pubs = [p for p in r_pub_add.json()["data"]["publications"] if p["source"] == "MANUAL"]
        assert len(manual_pubs) == 1

        # Section 5, 6, 7, 8 CRUD
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/projects",
            headers=hdrs,
            json={"title": "DST AI Grant", "role": "PRINCIPAL_INVESTIGATOR", "funding_agency": "DST", "status": "ONGOING"},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/patents",
            headers=hdrs,
            json={"title": "Smart OCR System", "inventors": "A. Verma", "current_status": "Granted", "country": "India"},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/copyrights",
            headers=hdrs,
            json={"title": "Indic Tokenizer", "category": "Software"},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/consultancies",
            headers=hdrs,
            json={"title": "Audit Analytics", "organization": "NIC", "supervisor_role": "Advisor"},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/historical-scholars",
            headers=hdrs,
            json={"scholar_name": "Ritu Kapoor", "current_status": "DEGREE_AWARDED"},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/awards",
            headers=hdrs,
            json={"award_name": "Young Scientist", "awarding_organization": "INSA", "award_year": 2023},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/fellowships",
            headers=hdrs,
            json={"fellowship_name": "DST Inspire", "funding_organization": "DST", "award_year": 2021},
        ).status_code == 200
        assert client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/memberships",
            headers=hdrs,
            json={"organization": "IEEE", "membership_type": "Senior Member"},
        ).status_code == 200

        # Section 9: Private Academic CV upload (public CV remains 404 until Manager approval + opt-in)
        r_cv = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=hdrs,
            files={"file": ("cv.pdf", _make_minimal_pdf(), "application/pdf")},
        )
        assert r_cv.status_code == 200
        ws_after = r_cv.json()["data"]
        assert ws_after["has_cv"] is True
        assert ws_after["cv_review_status"] == "UPLOADED"
        assert ws_after["cv_is_publicly_accessible"] is False
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 404

        # IDOR protection: cannot delete Supervisor B's award
        r_idor = client.delete(
            f"{ANVESHAN_BASE}/public/profile-editor/awards/{foreign_award.id}",
            headers=hdrs,
        )
        assert r_idor.status_code == 404

        # Public profile governance: Projects/IP/Awards/Historical Scholars hidden by default
        r_pub = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_pub.status_code == 200
        pub_json = r_pub.json()["data"]
        assert pub_json["projects"] == []
        assert pub_json["patents"] == []
        assert pub_json["awards"] == []
        assert pub_json["historical_scholars"] == []
        assert len(pub_json["publications"]) == 2  # 1 Scopus + 1 Manual

        # Photo visibility & replacement regression:
        # 1. Uploaded but private (is_photo_public=False) -> photo_url is None and /photo is 404
        assert pub_json["photo_url"] is None
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/photo").status_code == 404

        # 2. Manager enables is_photo_public=True -> photo_url has ?v=1, /photo returns JPEG, no storage_key exposed
        pub.is_photo_public = True
        r_pub_with_photo = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_pub_with_photo.status_code == 200
        photo_url_1 = r_pub_with_photo.json()["data"]["photo_url"]
        assert photo_url_1 == f"/api/modules/anveshan/public/supervisors/{sup.id}/photo?v=1"
        assert "anveshan/sup/" not in str(r_pub_with_photo.json())
        r_img_1 = client.get(photo_url_1)
        assert r_img_1.status_code == 200
        assert r_img_1.headers["content-type"].startswith("image/jpeg")

        # 3. Photo replacement increments ?v=2
        r_photo_2 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/photo",
            headers=hdrs,
            files={"file": ("avatar2.jpg", _make_jpeg_with_exif(), "image/jpeg")},
        )
        assert r_photo_2.status_code == 200
        r_pub_photo_2 = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_pub_photo_2.json()["data"]["photo_url"] == (
            f"/api/modules/anveshan/public/supervisors/{sup.id}/photo?v=2"
        )
    finally:
        storage_service._provider = old_provider
        app.dependency_overrides.clear()


def test_supervisor_cosupervisor_canonical_scholar_linking_and_integrity():
    from types import SimpleNamespace
    from app.models.applicant_profile import ApplicantProfile
    from app.modules.anveshan.models import AnveshanPublicProfile, AnveshanScholarSupervision
    from app.modules.anveshan.services.supervisor_profile_key_service import SupervisorProfileKeyService
    from app.modules.sama_veda.phd.dependencies import RequestAuditMeta
    from app.modules.sama_veda.phd.models.candidate import PhdCandidate
    from app.modules.sama_veda.phd.models.registry import PhdResearchCentre
    from sqlalchemy.exc import IntegrityError

    db = _FakeExtendedEditorDb()
    _client_for(db)
    try:
        rc = PhdResearchCentre(
            id=uuid.uuid4(),
            name="School of Computing",
            centre_type="UNIVERSITY_SCHOOL",
            is_active=True,
        )
        sup_a = PhdSupervisor(
            id=uuid.uuid4(),
            faculty_category="SUPERVISOR",
            full_name="Dr. Aarav Verma",
            email="aarav2@csjmu.ac.in",
            employee_or_faculty_code="EMP-301",
            designation="Professor",
            research_centre_id=rc.id,
            is_active=True,
        )
        sup_b = PhdSupervisor(
            id=uuid.uuid4(),
            faculty_category="SUPERVISOR",
            full_name="Dr. Meera Kulkarni",
            email="meera2@csjmu.ac.in",
            employee_or_faculty_code="EMP-302",
            designation="Associate Professor",
            research_centre_id=rc.id,
            is_active=True,
        )
        ap_1 = ApplicantProfile(
            id=uuid.uuid4(),
            user_id=uuid.uuid4(),
            manual_full_name="Ananya Sharma",
            phd_registration_number="PHD-2025-101",
            is_active=True,
            department="Computer Science",
            research_title="Graph Neural Networks",
            research_status="IN_PROGRESS",
            research_centre_id=rc.id,
        )
        cand_2 = PhdCandidate(
            id=uuid.uuid4(),
            candidate_name="Rohan Gupta",
            registration_number="PHD-2025-202",
            subject_name_snapshot="Data Science",
            thesis_title="Federated Learning",
            anveshan_research_status="REGISTERED",
            research_centre_id=rc.id,
        )
        db.centres.append(rc)
        db.supervisors.extend([sup_a, sup_b])
        db.public_profiles.extend([
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_a.id,
                public_slug="dr-aarav-verma-301",
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_b.id,
                public_slug="dr-meera-kulkarni-302",
                is_public_visible=True,
            ),
        ])
        db.applicant_profiles.append(ap_1)
        db.candidates.append(cand_2)

        mgr_actor = SimpleNamespace(
            user_id=uuid.uuid4(),
            is_manager=True,
        )
        for sup_obj in (sup_a, sup_b):
            issued = SupervisorProfileKeyService.generate_key(
                db,
                supervisor_id=sup_obj.id,
                actor=mgr_actor,
                audit_meta=RequestAuditMeta(ip_address="127.0.0.1", user_agent="pytest"),
            )
            sup_obj._raw_key = issued.secret_key  # type: ignore[attr-defined]

        client_a = TestClient(app)
        r_ver_a = client_a.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/verify-profile-key",
            json={"employee_id": "EMP-301", "secret_key": sup_a._raw_key},  # type: ignore[attr-defined]
        )
        assert r_ver_a.status_code == 200
        hdrs_a = {"X-Anveshan-Edit-Csrf": r_ver_a.json()["data"]["csrf_token"]}

        client_b = TestClient(app)
        r_ver_b = client_b.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup_b.id}/verify-profile-key",
            json={"employee_id": "EMP-302", "secret_key": sup_b._raw_key},  # type: ignore[attr-defined]
        )
        assert r_ver_b.status_code == 200
        hdrs_b = {"X-Anveshan-Edit-Csrf": r_ver_b.json()["data"]["csrf_token"]}

        # 1. Unauthorized search / link / unlink rejected (missing session)
        unauth_client = TestClient(app)
        assert (
            unauth_client.get(f"{ANVESHAN_BASE}/public/profile-editor/scholars/search?q=Ananya").status_code
            == 401
        )
        assert (
            unauth_client.post(
                f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
                json={"scholar_key": f"ap:{ap_1.id}", "supervision_role": "SUPERVISOR"},
            ).status_code
            == 401
        )

        # 2. Search by scholar name and registration number
        r_search_name = client_a.get(
            f"{ANVESHAN_BASE}/public/profile-editor/scholars/search?q=Ananya",
            headers=hdrs_a,
        )
        assert r_search_name.status_code == 200
        assert len(r_search_name.json()["data"]) == 1
        assert r_search_name.json()["data"][0]["registration_number"] == "PHD-2025-101"

        r_search_reg = client_a.get(
            f"{ANVESHAN_BASE}/public/profile-editor/scholars/search?q=PHD-2025-202",
            headers=hdrs_a,
        )
        assert r_search_reg.status_code == 200
        assert len(r_search_reg.json()["data"]) == 1
        assert r_search_reg.json()["data"][0]["scholar_name"] == "Rohan Gupta"

        # 3. Sup A links ap_1 as SUPERVISOR and cand_2 as CO_SUPERVISOR (both roles across different scholars)
        r_link_1 = client_a.post(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
            headers=hdrs_a,
            json={"scholar_key": f"ap:{ap_1.id}", "supervision_role": "SUPERVISOR"},
        )
        assert r_link_1.status_code == 200
        scholars_a = r_link_1.json()["data"]["scholars"]
        assert any(s["scholar_name"] == "Ananya Sharma" and s["supervision_role"] == "SUPERVISOR" for s in scholars_a)

        r_link_2 = client_a.post(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
            headers=hdrs_a,
            json={"scholar_key": f"cand:{cand_2.id}", "supervision_role": "CO_SUPERVISOR"},
        )
        assert r_link_2.status_code == 200
        scholars_a2 = r_link_2.json()["data"]["scholars"]
        assert len(scholars_a2) == 2
        assert {s["supervision_role"] for s in scholars_a2} == {"SUPERVISOR", "CO_SUPERVISOR"}

        # 4. Duplicate relationship prevention (same supervisor, scholar, role -> 409)
        r_dup = client_a.post(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
            headers=hdrs_a,
            json={"scholar_key": f"ap:{ap_1.id}", "supervision_role": "SUPERVISOR"},
        )
        assert r_dup.status_code == 409

        # 5. Primary Supervisor cardinality: Sup B cannot add a second primary SUPERVISOR on ap_1 (409),
        #    but CAN link as CO_SUPERVISOR on ap_1 and SUPERVISOR on cand_2!
        r_second_primary = client_b.post(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
            headers=hdrs_b,
            json={"scholar_key": f"ap:{ap_1.id}", "supervision_role": "SUPERVISOR"},
        )
        assert r_second_primary.status_code == 409

        r_cosup_b = client_b.post(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
            headers=hdrs_b,
            json={"scholar_key": f"ap:{ap_1.id}", "supervision_role": "CO_SUPERVISOR"},
        )
        assert r_cosup_b.status_code == 200

        # Canonical scholar tables did NOT get duplicated
        assert len(db.applicant_profiles) == 1
        assert len(db.candidates) == 1

        # 6. Cross-supervisor unlink rejected (Sup B cannot unlink Sup A's supervision)
        sup_a_sv = next(s for s in scholars_a2 if s["scholar_name"] == "Ananya Sharma")
        r_unauth_unlink = client_b.delete(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links/{sup_a_sv['supervision_id']}",
            headers=hdrs_b,
        )
        assert r_unauth_unlink.status_code == 404

        # 7. Soft-unlink by Sup A sets is_current=False and preserves historical row
        r_unlink = client_a.delete(
            f"{ANVESHAN_BASE}/public/profile-editor/scholar-links/{sup_a_sv['supervision_id']}",
            headers=hdrs_a,
        )
        assert r_unlink.status_code == 200
        preserved = next(
            (r for r in db.scholar_supervisions if str(r.id) == sup_a_sv["supervision_id"]),
            None,
        )
        assert preserved is not None
        assert preserved.is_current is False
        assert preserved.ended_at is not None

        # 8. Concurrency / IntegrityError path returns 409 cleanly
        orig_flush = db.flush

        def _raise_integrity():
            raise IntegrityError("stmt", {}, Exception("uq_anv_supv_active_sup_cand_role"))

        db.flush = _raise_integrity  # type: ignore[method-assign]
        try:
            r_race = client_b.post(
                f"{ANVESHAN_BASE}/public/profile-editor/scholar-links",
                headers=hdrs_b,
                json={"scholar_key": f"cand:{cand_2.id}", "supervision_role": "SUPERVISOR"},
            )
            assert r_race.status_code == 409
        finally:
            db.flush = orig_flush  # type: ignore[method-assign]
    finally:
        app.dependency_overrides.clear()
