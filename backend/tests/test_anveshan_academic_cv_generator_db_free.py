"""
Comprehensive database-free test suite for SHODHSETU Academic CV Generator:
- Completeness & missing-field guidance
- Multi-page ReportLab PDF generation with Unicode/Hindi, photo embedding,
  6 publication categories, Scopus metrics, Ph.D. supervision separation & dedup
- DigitalOcean Spaces upload, preview-before-publish, replace-only policy,
  failure rollback preserving previous CV, and authorization checks.
"""
from datetime import date, datetime, timezone
import io
import uuid

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.core.security import create_access_token
from app.core.storage import SpacesStorageProvider, storage_service
from app.main import app
from app.modules.anveshan.document_models import SupervisorDocumentReviewStatus
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
)
from app.modules.anveshan.profile_extended_models import (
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
)
from app.modules.anveshan.services.supervisor_cv_generator import (
    SupervisorCvGeneratorService,
)
from app.modules.anveshan.services.supervisor_document_service import (
    validate_pdf_structure,
)
from tests.test_anveshan_direct_public_profile_update_db_free import _seed_base_entities
from tests.test_anveshan_extended_profile_editor_db_free import (
    _FakeExtendedEditorDb,
    _client_for,
)
from tests.test_anveshan_self_service_publishing_and_spaces_db_free import (
    _FakeSpacesS3Client,
    _make_jpeg_bytes,
    _make_pdf_bytes,
)

ANVESHAN_BASE = "/api/modules/anveshan"


def _sup_auth_headers(sup_user) -> dict:
    token = create_access_token(
        subject=str(sup_user.id),
        role=sup_user.role,
        email=sup_user.email,
    )
    return {"Authorization": f"Bearer {token}"}


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _seed_full_supervisor_portfolio(db: _FakeExtendedEditorDb, sup, pub, *, pub_count: int = 6):
    sup.full_name = "Prof. Rajesh Sharma (डॉ. राजेश शर्मा)"
    sup.designation = "Professor & Head"
    sup.email = "rajesh.sharma@csjmu.ac.in"
    sup.phone = "+91-9876543210"
    sup.affiliation_name = "School of Engineering & Technology, CSJMU"

    pub.research_expertise = "Deep Learning, Computational Linguistics"
    pub.research_interests = "Bilingual Academic Knowledge Graphs and Citation Analytics"
    pub.public_bio = (
        "Professor Rajesh Sharma leads interdisciplinary research in AI and computational "
        "linguistics across multiple national and international grants. " * 6
    ).strip()
    pub.research_achievements = "Best Researcher Award 2024; 10+ funded research initiatives."

    detail = AnveshanSupervisorProfileDetail(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        primary_research_area="Artificial Intelligence & Sanskrit NLP",
        research_areas_list=["Machine Learning", "Natural Language Processing", "शोधसेतु"],
        research_keywords_list=["NLP", "AI", "Devanagari", "Knowledge Graphs"],
        educational_qualifications_json=[
            {
                "degree": "Ph.D.",
                "specialization": "Computer Science",
                "institution": "IIT Kanpur",
                "passing_year": 2012,
                "details": "Thesis on Neural Morphological Analyzers",
            },
            {
                "degree": "M.Tech.",
                "specialization": "Information Technology",
                "institution": "University of Delhi",
                "passing_year": 2007,
            },
        ],
        teaching_experience_json=[
            {
                "institution": "CSJM University, Kanpur",
                "designation": "Professor",
                "department": "Computer Science",
                "start_year": 2018,
                "is_current": True,
                "description": "Teaching graduate AI and guiding doctoral scholars.",
            },
            {
                "institution": "CSJM University, Kanpur",
                "designation": "Associate Professor",
                "department": "Computer Science",
                "start_year": 2013,
                "end_year": 2018,
                "is_current": False,
            },
        ],
        administrative_roles_json=[
            {
                "role": "Dean, Research & Development",
                "institution": "CSJM University, Kanpur",
                "start_year": 2022,
                "is_current": True,
            }
        ],
        orcid="0000-0002-1825-0097",
        scopus_author_id_link="57200123456",
        wos_researcher_id="AAB-1234-2020",
        google_scholar_url="https://scholar.google.com/citations?user=TESTUSER1",
        vidwan_id="123456",
        professional_recognitions="Editorial Board Member, Journal of AI Research.",
    )
    db.profile_details.append(detail)

    sc_prof = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        verified_scopus_id="57200123456",
        verification_status="VERIFIED",
        total_publications=28,
        total_citations=640,
        h_index=14,
        citation_count_by_year={"2024": 120, "2025": 155, "2026": 90},
    )
    db.scopus_profiles.append(sc_prof)

    # Publications across all 6 categories + duplicate DOI test
    sample_specs = [
        ("JOURNAL", "SCOPUS", "International Journal Paper Alpha"),
        ("JOURNAL", "UGC_CARE", "National Journal Paper Beta"),
        ("BOOK", "OTHER", "Foundations of Computational Sanskrit"),
        ("BOOK_CHAPTER", "SCOPUS", "Chapter on Neural Indexing"),
        ("CONFERENCE_PAPER", "SCOPUS", "IEEE Conference Paper Gamma"),
        ("OTHER", "OTHER", "Technical Monograph Delta"),
    ]
    for i in range(pub_count):
        ptype, idx_type, base_title = sample_specs[i % len(sample_specs)]
        db.sup_publications.append(
            AnveshanSupervisorPublication(
                id=uuid.uuid4(),
                supervisor_id=sup.id,
                publication_type=ptype,
                title=f"{base_title} #{i + 1}",
                authors="R. Sharma, A. Verma",
                venue_name="International Journal of AI Systems" if ptype == "JOURNAL" else "Academic Press",
                publisher="Springer",
                publication_year=2020 + (i % 7),
                volume=str(10 + i),
                issue="2",
                page_numbers="101-118",
                doi=f"10.1000/vyasa.{i + 1}",
                indexing=idx_type,
                issn_isbn="1234-5678",
                publication_url=f"https://doi.org/10.1000/vyasa.{i + 1}",
            )
        )
    # Intentional duplicate DOI to verify deduplication
    db.sup_publications.append(
        AnveshanSupervisorPublication(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            publication_type="JOURNAL",
            title="Duplicate DOI Entry Should Not Appear",
            authors="R. Sharma",
            venue_name="Duplicate Venue",
            publication_year=2025,
            doi="10.1000/vyasa.1",
            indexing="SCOPUS",
        )
    )

    db.sup_projects.append(
        AnveshanSupervisorProject(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            title="AI for Indic Manuscripts",
            role="PRINCIPAL_INVESTIGATOR",
            funding_agency="DST SERB",
            sanctioned_amount=2500000,
            currency="INR",
            start_date=date(2023, 1, 1),
            duration="3 Years",
            status="ONGOING",
        )
    )
    db.sup_patents.append(
        AnveshanSupervisorPatent(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            title="Automated Devanagari OCR Engine",
            patent_number="IN20241100999",
            inventors="R. Sharma, S. Gupta",
            filing_date=date(2024, 3, 15),
            current_status="Published",
            country="India",
        )
    )
    db.sup_copyrights.append(
        AnveshanSupervisorCopyright(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            title="VYASA Analytics Software Suite",
            registration_number="SW-18900/2025",
            registration_date=date(2025, 2, 10),
            category="Computer Software",
        )
    )
    db.sup_consultancies.append(
        AnveshanSupervisorConsultancy(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            title="Smart Campus Knowledge Graph",
            organization="UP State Higher Education Council",
            supervisor_role="Lead Consultant",
            amount=450000,
            currency="INR",
            duration="12 Months",
        )
    )

    # Scholars across statuses + co-supervision + duplicate check
    for name, st_grp, comp_st, role, yr in [
        ("Dr. Ananya Mishra", "DEGREE_AWARDED", "COMPLETE", "SUPERVISOR", 2024),
        ("Amitabh Tiwari", "THESIS_SUBMITTED", "ONGOING", "SUPERVISOR", None),
        ("Priya Singh", "CURRENTLY_ENROLLED", "ONGOING", "SUPERVISOR", None),
        ("Dr. Vivek Patel", "DEGREE_AWARDED", "COMPLETE", "CO_SUPERVISOR", 2023),
        ("Dr. Ananya Mishra", "DEGREE_AWARDED", "COMPLETE", "SUPERVISOR", 2024),  # duplicate
    ]:
        db.sup_hist_scholars.append(
            AnveshanSupervisorHistoricalScholar(
                id=uuid.uuid4(),
                supervisor_id=sup.id,
                scholar_name=name,
                research_topic=f"Research topic for {name}",
                supervision_role=role,
                registration_date=date(2019, 7, 1),
                current_status=st_grp,
                completion_year=yr,
            )
        )

    db.sup_awards.append(
        AnveshanSupervisorAward(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            award_name="Chancellor Excellence Award",
            awarding_organization="CSJM University",
            award_year=2025,
        )
    )
    db.sup_fellowships.append(
        AnveshanSupervisorFellowship(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            fellowship_name="Visvesvaraya Young Faculty Fellowship",
            funding_organization="MeitY, Govt. of India",
            award_year=2021,
            duration="5 Years",
        )
    )
    db.sup_memberships.append(
        AnveshanSupervisorMembership(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            organization="IEEE Computer Society",
            membership_type="Senior Member",
            membership_id="IEEE-908877",
            current_status="ACTIVE",
        )
    )


def test_cv_generator_full_portfolio_multipage_unicode_photo_and_dedup(tmp_path):
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    fake_s3 = _FakeSpacesS3Client()
    storage_service.set_provider(
        SpacesStorageProvider(
            bucket="vyasa-test-bucket",
            region="sgp1",
            s3_client=fake_s3,
            cache_dir=tmp_path / "cache",
        )
    )
    client = _client_for(db)
    headers = ctx["sup_headers"]

    # Upload profile photo to Spaces first
    photo_up = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/photo",
        files={"file": ("portrait.jpg", _make_jpeg_bytes(), "image/jpeg")},
        headers=headers,
    )
    assert photo_up.status_code == 201

    # Seed rich portfolio with 50 publications (forces multi-page layout)
    _seed_full_supervisor_portfolio(db, sup, ctx["pub"], pub_count=50)

    # 1. Completeness summary
    comp_res = client.get(f"{ANVESHAN_BASE}/supervisor/me/cv/completeness", headers=headers)
    assert comp_res.status_code == 200
    comp = comp_res.json()["data"]
    assert comp["completeness_percentage"] == 100
    assert comp["has_existing_cv"] is False
    pub_sec = next(s for s in comp["sections"] if s["key"] == "publications")
    assert pub_sec["count"] == 50  # Duplicate DOI entry excluded!

    # 2. Preview generated CV (draft — must NOT create public CV record)
    prev_res = client.get(f"{ANVESHAN_BASE}/supervisor/me/cv/generated-preview", headers=headers)
    assert prev_res.status_code == 200
    assert prev_res.headers["content-type"] == "application/pdf"
    pdf_bytes = prev_res.content
    validate_pdf_structure(pdf_bytes, "preview.pdf")

    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 3
    full_text = _extract_pdf_text(pdf_bytes)

    # Verify key sections, generation date, deduplication, and Page X of N
    today_year = str(datetime.now(timezone.utc).year)
    assert today_year in full_text
    assert f"Page 1 of {len(reader.pages)}" in full_text
    assert "Prof. Rajesh Sharma" in full_text
    assert "ACADEMIC QUALIFICATIONS" in full_text
    assert "INTERNATIONAL JOURNAL PUBLICATIONS" in full_text.upper()
    assert "NATIONAL JOURNAL PUBLICATIONS" in full_text.upper()
    assert "BOOKS" in full_text.upper()
    assert "CONFERENCE PUBLICATIONS" in full_text.upper()
    assert "RESEARCH PROJECTS & GRANTS" in full_text
    assert "PATENTS AND COPYRIGHTS" in full_text
    assert "CONSULTANCY" in full_text
    assert "PH.D. SUPERVISION" in full_text
    assert "Total Unique Scholars: 4" in full_text  # Duplicate scholar not counted twice!
    assert full_text.count("10.1000/vyasa.1]") == 1  # Duplicate DOI appears only once!
    assert "Chancellor Excellence Award" in full_text
    assert "IEEE Computer Society" in full_text
    # Private phone must not leak on public-ready CV
    assert "+91-9876543210" not in full_text

    # Confirm draft preview did NOT publish CV yet
    own_cv = client.get(f"{ANVESHAN_BASE}/supervisor/me/cv", headers=headers)
    assert own_cv.status_code == 200
    assert own_cv.json()["data"] is None


def test_cv_generator_partial_data_and_no_photo_succeeds():
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    sup.full_name = "Dr. Minimal Profile"

    comp = SupervisorCvGeneratorService.get_completeness_summary(db, supervisor=sup)
    assert comp.completeness_percentage < 50
    assert len(comp.missing_guidance) > 0

    pdf_bytes = SupervisorCvGeneratorService.generate_cv_pdf_bytes(
        db, supervisor=sup, include_private_contact=False, include_photo=True
    )
    validate_pdf_structure(pdf_bytes, "minimal.pdf")
    txt = _extract_pdf_text(pdf_bytes)
    assert "Dr. Minimal Profile" in txt
    # Empty sections must not appear
    assert "PATENTS AND COPYRIGHTS" not in txt
    assert "CONSULTANCY" not in txt


def test_cv_publish_replace_existing_and_failure_retains_previous_cv(tmp_path):
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]

    fake_s3 = _FakeSpacesS3Client()
    storage_service.set_provider(
        SpacesStorageProvider(
            bucket="vyasa-test-bucket",
            region="sgp1",
            s3_client=fake_s3,
            cache_dir=tmp_path / "cache",
        )
    )
    client = _client_for(db)
    headers = ctx["sup_headers"]
    mgr_headers = ctx["mgr_headers"]

    # Unauthorized checks
    assert client.get(f"{ANVESHAN_BASE}/supervisor/me/cv/completeness").status_code == 401
    assert client.post(f"{ANVESHAN_BASE}/supervisor/me/cv/publish-generated").status_code == 401
    assert (
        client.get(
            f"{ANVESHAN_BASE}/supervisor/me/cv/completeness",
            headers=mgr_headers,
        ).status_code
        == 403
    )

    # Upload initial manual CV (v1)
    v1_res = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/cv",
        files={"file": ("manual_v1.pdf", _make_pdf_bytes("MANUAL_V1"), "application/pdf")},
        headers=headers,
    )
    assert v1_res.status_code == 201
    v1_id = v1_res.json()["data"]["current_approved_version_id"]

    # Seed new data and publish generated CV (v2 -> replaces v1)
    _seed_full_supervisor_portfolio(db, sup, ctx["pub"], pub_count=4)
    pub_res = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/cv/publish-generated",
        json={"notes": "Generated from portal"},
        headers=headers,
    )
    assert pub_res.status_code == 201
    pub_data = pub_res.json()["data"]
    assert pub_data["is_publicly_accessible"] is True
    assert pub_data["current_approved_version"]["version_number"] == 2
    assert pub_data["current_approved_version"]["review_status"] == SupervisorDocumentReviewStatus.APPROVED.value
    v2_id = pub_data["current_approved_version_id"]
    assert v2_id != v1_id

    # Public CV endpoint now serves the newly published generated PDF
    public_cv = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv")
    assert public_cv.status_code == 200
    assert "Prof. Rajesh Sharma" in _extract_pdf_text(public_cv.content)

    # Simulate Spaces outage on next publish -> previous CV (v2) MUST remain active!
    fake_s3.fail_on_put = True
    fail_res = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/cv/publish-generated",
        headers=headers,
    )
    assert fail_res.status_code >= 400
    fake_s3.fail_on_put = False

    after_fail = client.get(f"{ANVESHAN_BASE}/supervisor/me/cv", headers=headers)
    assert after_fail.status_code == 200
    assert after_fail.json()["data"]["current_approved_version_id"] == v2_id


def test_secret_key_editor_generated_cv_download_preview_csrf_and_revocation_regression(tmp_path):
    """
    Regression test for TypeError in SupervisorProfileKeyService.authenticate_edit_session(..., require_csrf=False)
    on GET /public/profile-editor/generated-cv?download=true, while preserving CSRF on writes and session/key revocation.
    """
    from tests.test_anveshan_self_service_publishing_and_spaces_db_free import _open_editor_session

    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    mgr_headers = ctx["mgr_headers"]

    fake_s3 = _FakeSpacesS3Client()
    storage_service.set_provider(
        SpacesStorageProvider(
            bucket="vyasa-test-bucket",
            region="sgp1",
            s3_client=fake_s3,
            cache_dir=tmp_path / "cache",
        )
    )
    client = _client_for(db)

    # Missing editor session -> 401
    assert client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv?download=true").status_code == 401

    # Invalid editor session cookie -> 401
    client.cookies.set("anveshan_edit_session", "invalid.jwt.token")
    assert client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv?download=true").status_code == 401
    client.cookies.clear()

    # Open valid Secret Key editor session
    csrf_headers = _open_editor_session(client, mgr_headers, sup)
    _seed_full_supervisor_portfolio(db, sup, ctx["pub"], pub_count=3)

    # 1. Generated CV preview (inline, cookie-only, no CSRF header)
    prev = client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv")
    assert prev.status_code == 200
    assert prev.headers["content-type"] == "application/pdf"
    assert prev.headers["content-disposition"].startswith("inline;")
    validate_pdf_structure(prev.content, "editor-preview.pdf")

    # 2. Generated CV download (download=true, attachment, cookie-only, no CSRF header)
    dl = client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv?download=true")
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/pdf"
    assert dl.headers["content-disposition"].startswith("attachment;")
    validate_pdf_structure(dl.content, "editor-download.pdf")
    assert "Prof. Rajesh Sharma" in _extract_pdf_text(dl.content)

    # 3. Completeness endpoint (cookie-only)
    comp = client.get(f"{ANVESHAN_BASE}/public/profile-editor/cv-completeness")
    assert comp.status_code == 200

    # 4. State-changing write requests MUST still enforce CSRF
    assert client.post(f"{ANVESHAN_BASE}/public/profile-editor/publish-generated-cv").status_code == 401
    assert (
        client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/research-areas",
            json={"primary_research_area": "Quantum NLP"},
        ).status_code
        == 401
    )

    # With CSRF header, write requests succeed
    upd = client.patch(
        f"{ANVESHAN_BASE}/public/profile-editor/research-areas",
        json={"primary_research_area": "Quantum NLP"},
        headers=csrf_headers,
    )
    assert upd.status_code == 200
    pub_cv = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/publish-generated-cv",
        headers=csrf_headers,
    )
    assert pub_cv.status_code == 200
    assert pub_cv.json()["data"]["has_cv"] is True

    # 5. Revoking the Secret Key invalidates the editor session for GET download too
    rev = client.post(
        f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/revoke",
        headers=mgr_headers,
    )
    assert rev.status_code == 200
    assert client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv?download=true").status_code == 401


def test_cv_generator_scopus_year_count_out_trends_regression(tmp_path, monkeypatch):
    """
    Regression test for AttributeError on ScopusYearCountOut (year, publications, citations)
    in SupervisorCvGeneratorService.generate_cv_pdf_bytes and editor preview/download/publish endpoints.
    """
    from app.modules.anveshan.scopus_schemas import ScopusYearCountOut
    from app.modules.anveshan.services.scopus_service import AnveshanScopusService
    from tests.test_anveshan_self_service_publishing_and_spaces_db_free import _open_editor_session

    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    mgr_headers = ctx["mgr_headers"]

    fake_s3 = _FakeSpacesS3Client()
    storage_service.set_provider(
        SpacesStorageProvider(
            bucket="vyasa-test-bucket",
            region="sgp1",
            s3_client=fake_s3,
            cache_dir=tmp_path / "cache",
        )
    )
    client = _client_for(db)
    csrf_headers = _open_editor_session(client, mgr_headers, sup)

    db.scopus_profiles.append(
        AnveshanScopusProfile(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            verified_scopus_id="57200999888",
            verification_status="VERIFIED",
            is_public_enabled=True,
            total_publications=5,
            total_citations=42,
            h_index=3,
        )
    )

    monkeypatch.setattr(
        AnveshanScopusService,
        "_get_annual_citation_trends",
        classmethod(
            lambda cls, db, sc_prof, expose_cites=False: (
                [
                    ScopusYearCountOut(year=2025, publications=3, citations=25),
                    ScopusYearCountOut(year=2024, publications=2, citations=None),
                ],
                True,
            )
        ),
    )

    # Preview & download endpoints succeed without AttributeError
    prev = client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv")
    assert prev.status_code == 200
    dl = client.get(f"{ANVESHAN_BASE}/public/profile-editor/generated-cv?download=true")
    assert dl.status_code == 200
    validate_pdf_structure(dl.content, "trends.pdf")
    txt = _extract_pdf_text(dl.content)
    assert "2025" in txt
    assert "2024" in txt
    assert "25" in txt

    # Publish generated CV succeeds
    pub_cv = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/publish-generated-cv",
        headers=csrf_headers,
    )
    assert pub_cv.status_code == 200
    assert pub_cv.json()["data"]["has_cv"] is True


def test_scholar_canonical_batch_propagation_and_legacy_omission(tmp_path):
    """
    Verifies canonical Research Scholar `batch` across:
    - Alembic head 8b29c54e1054
    - Scholar create/update (no automatic derivation from registration_year)
    - Public Supervisor Profile (Supervisor & Co-Supervisor)
    - Public Scholar Profile
    - Supervisor Profile Editor Section 7 & Generated Academic CV
    - Legacy scholar without batch (batch omitted, never fabricated)
    """
    from pathlib import Path
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from app.models.applicant_profile import ApplicantProfile
    from app.modules.anveshan.models import AnveshanPublicProfile, AnveshanScholarSupervision

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert any(rev.revision == "8b29c54e1054" for rev in script.walk_revisions())

    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    sup_headers = ctx["sup_headers"]
    mgr_headers = ctx["mgr_headers"]

    client = _client_for(db)

    # 1. Create scholar WITH batch (whitespace normalized)
    c1 = client.post(
        f"{ANVESHAN_BASE}/scholars",
        json={
            "full_name": "Kavita Rao",
            "batch": "  2025–2027  ",
            "registration_date": "2026-01-15",
            "research_area": "Neural Sanskrit",
            "supervisor_id": str(sup.id),
            "is_public_enabled": True,
        },
        headers=mgr_headers,
    )
    assert c1.status_code == 201
    s1 = c1.json()["data"]
    assert s1["batch"] == "2025–2027"
    assert s1["registration_year"] == 2026

    # 2. Update scholar batch via PATCH and enable public visibility
    u1 = client.patch(
        f"{ANVESHAN_BASE}/scholars/{s1['scholar_id']}",
        json={"batch": "2024–2026"},
        headers=mgr_headers,
    )
    assert u1.status_code == 200
    assert u1.json()["data"]["batch"] == "2024–2026"
    r_vis = client.patch(
        f"{ANVESHAN_BASE}/scholars/{s1['scholar_id']}/public-settings",
        json={"is_public_visible": True},
        headers=mgr_headers,
    )
    assert r_vis.status_code == 200

    # 3. Create legacy scholar WITHOUT batch and link as CO_SUPERVISOR
    ap_legacy = ApplicantProfile(
        id=uuid.uuid4(),
        manual_full_name="Legacy Scholar NoBatch",
        registration_date=date(2021, 5, 1),
        research_area="Classical Algebra",
        research_status="IN_PROGRESS",
        is_active=True,
    )
    db.applicant_profiles.append(ap_legacy)
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SCHOLAR",
            applicant_profile_id=ap_legacy.id,
            is_public_visible=True,
        )
    )
    db.scholar_supervisions.append(
        AnveshanScholarSupervision(
            id=uuid.uuid4(),
            applicant_profile_id=ap_legacy.id,
            supervisor_id=sup.id,
            supervision_role="CO_SUPERVISOR",
            is_current=True,
            assigned_from=date(2021, 5, 1),
        )
    )

    # 4. Public Supervisor Profile serializes batch for s1 and None for legacy
    pub_sup = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
    assert pub_sup.status_code == 200
    assoc = pub_sup.json()["data"]["associated_scholars"]
    s1_assoc = next(a for a in assoc if a["full_name"] == "Kavita Rao")
    leg_assoc = next(a for a in assoc if a["full_name"] == "Legacy Scholar NoBatch")
    assert s1_assoc["batch"] == "2024–2026"
    assert leg_assoc["batch"] is None

    # 5. Public Scholar Profile serializes batch
    pub_sch = client.get(f"{ANVESHAN_BASE}/public/scholars/{s1['scholar_id']}")
    assert pub_sch.status_code == 200
    assert pub_sch.json()["data"]["batch"] == "2024–2026"

    # 6. Generated Academic CV includes Batch: 2024–2026 and does not invent batch for legacy scholar
    cv_res = client.get(f"{ANVESHAN_BASE}/supervisor/me/cv/generated-preview", headers=sup_headers)
    assert cv_res.status_code == 200
    cv_txt = _extract_pdf_text(cv_res.content)
    assert "Batch: 2024–2026" in cv_txt
    assert "Legacy Scholar NoBatch" in cv_txt
    assert "Batch: 2021" not in cv_txt
