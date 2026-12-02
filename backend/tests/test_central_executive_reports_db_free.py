"""
Comprehensive Multi-Pillar Executive Intelligence & Reporting Test Suite (DB-free,
using isolated in-memory SQLAlchemy SQLite + FastAPI TestClient).

Verifies:
1. Dynamic pillar discovery (/api/dean/reports/pillars), including SAMIKSHA, NIVARAN,
   ANUDAAN, Knowledge Centre, and planned module notices (Rig Veda).
2. SAMIKSHA researcher profiles, unique publication deduplication (preventing co-author
   double-counting across departments), DOI duplicate disclosure, and PDF rendering.
3. ANUDAAN incentive claims, indexing/quartile verification, sanction vs disbursement
   separation, and ZERO banking/PAN PII leakage.
4. Complete VYASA ecosystem dossier generation without unit commingling.
5. Zero-data / missing-data edge cases and pillar-specific filters.
6. Centralized multi-pillar history, filtering, immutable PDF downloads, RBAC, and
   path-traversal security.
"""
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
import uuid

from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine, select
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user, get_db as api_get_db
from app.core.database import get_db as core_get_db
from app.core.storage import LocalStorageProvider, storage_service
from app.core.timezone import UTC
from app.main import app
from app.models.audit import AuditLog
from app.models.executive_report import ExecutiveReport, ExecutiveReportStatus
from app.models.role import Role
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    CategoryRoutingType,
    GrievancePriority,
    GrievanceStatus,
    NivaranRole,
    StudentRecordStatus,
)
from app.modules.atharva_veda.nivaran.models.grievance import (
    Grievance,
    GrievanceFeedback,
    GrievanceStatusHistory,
    StudentMasterRecord,
)
from app.modules.atharva_veda.nivaran.models.routing import Assignment, ForwardingConfirmation
from app.modules.atharva_veda.nivaran.models.taxonomy import (
    Category,
    GrievanceCluster,
    Subject,
    SubjectCluster,
)
from app.modules.knowledge_centre.conversation_models import (
    AiAssistantConversation,
    AiAssistantMessage,
)
from app.modules.knowledge_centre.models import (
    AiKnowledgeChunk,
    AiKnowledgeDocument,
    AiKnowledgeDocumentVersion,
    KnowledgeDocumentStatus,
    KnowledgeExtractionStatus,
    KnowledgeVerificationStatus,
)
from app.modules.phd_rag.models import PhdChunk, PhdDocument
from app.modules.sama_veda.models import (
    CamAiProject,
    FelicitationCertificate,
    FellowshipScheme,
    PublicationAuthor,
    ResearchAuthor,
    ResearchBulletin,
    ResearchPublication,
)
from app.modules.yajur_veda.models import (
    AnudaanApplicantCategory,
    AnudaanApplication,
    AnudaanApplicationStatus,
    AnudaanBankAccount,
    AnudaanBankAccountType,
    AnudaanDisbursement,
    AnudaanDocumentType,
    AnudaanFelicitationCycle,
    AnudaanIndexingType,
    AnudaanPublication,
    AnudaanPublicationStatus,
    AnudaanQuartile,
    AnudaanSanctionEntry,
    AnudaanVerification,
    AnudaanVerificationStatus,
    AnudaanVerificationType,
)

BASE_URL = "/api/dean/reports"


def _create_multi_pillar_sqlite_session():
    from sqlalchemy.sql.elements import TextClause

    @compiles(PG_UUID, "sqlite")
    def _compile_uuid_sqlite(type_, compiler, **kw):
        return "CHAR(36)"

    @compiles(JSONB, "sqlite")
    def _compile_jsonb_sqlite(type_, compiler, **kw):
        return "JSON"

    @compiles(TextClause, "sqlite")
    def _compile_text_clause_sqlite(element, compiler, **kw):
        return element.text.replace("::jsonb", "")

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    tables = [
        User.__table__,
        Role.__table__,
        AuditLog.__table__,
        NivaranAuthority.__table__,
        SubjectCluster.__table__,
        Subject.__table__,
        GrievanceCluster.__table__,
        Category.__table__,
        StudentMasterRecord.__table__,
        Grievance.__table__,
        Assignment.__table__,
        GrievanceStatusHistory.__table__,
        ForwardingConfirmation.__table__,
        GrievanceFeedback.__table__,
        ExecutiveReport.__table__,
        # SAMIKSHA
        ResearchBulletin.__table__,
        ResearchAuthor.__table__,
        ResearchPublication.__table__,
        PublicationAuthor.__table__,
        FelicitationCertificate.__table__,
        CamAiProject.__table__,
        FellowshipScheme.__table__,
        # ANUDAAN
        AnudaanApplication.__table__,
        AnudaanPublication.__table__,
        AnudaanBankAccount.__table__,
        AnudaanVerification.__table__,
        AnudaanDisbursement.__table__,
        AnudaanFelicitationCycle.__table__,
        AnudaanSanctionEntry.__table__,
        # Knowledge Centre & PhD RAG
        AiKnowledgeDocument.__table__,
        AiKnowledgeDocumentVersion.__table__,
        AiKnowledgeChunk.__table__,
        AiAssistantConversation.__table__,
        AiAssistantMessage.__table__,
        PhdDocument.__table__,
        PhdChunk.__table__,
    ]
    for tbl in tables:
        tbl.create(engine, checkfirst=True)
    return engine, Session(engine)


def _seed_dean_and_sample_ecosystem(db: Session, now_utc: datetime):
    u_dean = User(
        email="dean@csjmu.ac.in",
        password_hash="x",
        first_name="Namita",
        last_name="Tiwari",
        is_active=True,
        is_verified=True,
    )
    u_asst = User(
        email="asst@csjmu.ac.in",
        password_hash="x",
        first_name="Ankit",
        last_name="Trivedi",
        is_active=True,
        is_verified=True,
    )
    u_scholar = User(
        email="scholar@csjmu.ac.in",
        password_hash="x",
        first_name="Aarav",
        last_name="Verma",
        is_active=True,
        is_verified=True,
    )
    db.add_all([u_dean, u_asst, u_scholar])
    db.flush()

    auth_dean = NivaranAuthority(
        vyasa_user_id=u_dean.id,
        role=NivaranRole.DEAN,
        designation="Dean, R&D",
        name_snapshot="Prof. Namita Tiwari",
        email_snapshot="dean@csjmu.ac.in",
        is_active=True,
    )
    auth_asst = NivaranAuthority(
        vyasa_user_id=u_asst.id,
        role=NivaranRole.ASSISTANT_DEAN,
        designation="Assistant Dean",
        name_snapshot="Dr. Ankit Trivedi",
        email_snapshot="asst@csjmu.ac.in",
        is_active=True,
    )
    db.add_all([auth_dean, auth_asst])
    db.flush()

    # NIVARAN data
    sc = SubjectCluster(cluster_number=1, name="Physical Sciences", assistant_dean_id=auth_asst.id, is_active=True)
    db.add(sc); db.flush()
    subj = Subject(subject_cluster_id=sc.id, name="Physics", code="PHY", is_active=True)
    db.add(subj); db.flush()
    gc = GrievanceCluster(cluster_number=1, name="Academic & Evaluation", is_active=True)
    db.add(gc); db.flush()
    cat = Category(name="Thesis_Eval", routing_type=CategoryRoutingType.GRIEVANCE_CLUSTER, grievance_cluster_id=gc.id, is_active=True)
    db.add(cat); db.flush()
    smr = StudentMasterRecord(
        student_vyasa_user_id=u_scholar.id,
        record_number="SMR-CENTRAL-001",
        full_name_snapshot="Confidential Scholar PII",
        email_snapshot="hidden.scholar@csjmu.ac.in",
        subject_id=subj.id,
        status=StudentRecordStatus.ACTIVE,
    )
    db.add(smr); db.flush()
    g1 = Grievance(
        grievance_id="CSJMU-2026-90001",
        applicant_vyasa_user_id=u_scholar.id,
        student_record_id=smr.id,
        subject_id=subj.id,
        category_id=cat.id,
        status=GrievanceStatus.RESOLVED,
        priority=GrievancePriority.HIGH,
        title="Resolved Grievance",
        description="Private description",
        assigned_authority_id=auth_asst.id,
        resolved_by_authority_id=auth_asst.id,
        resolved_at=now_utc - timedelta(days=2),
        created_at=now_utc - timedelta(days=6),
    )
    db.add(g1); db.flush()
    db.add(Assignment(grievance_id=g1.id, authority_id=auth_asst.id, is_active=True, assigned_at=now_utc - timedelta(days=5)))

    # SAMIKSHA data (with same-department co-authorship & duplicate DOI check!)
    bul = ResearchBulletin(
        volume_number=4,
        issue_number=2,
        title="CSJMU Research Bulletin",
        publication_period="Oct–Dec 2026",
        file_path="sama/bulletin.pdf",
        publication_count=3,
        is_active=True,
        status="published",
        published_at=now_utc - timedelta(days=10),
    )
    db.add(bul); db.flush()

    ra1 = ResearchAuthor(
        scopus_id="57200011122",
        full_name="Dr. Meera Kulkarni",
        department="Computer Science",
        institutional_affiliation="Chhatrapati Shahu Ji Maharaj University, Kanpur",
        user_id=u_asst.id,
        is_verified=True,
    )
    ra2 = ResearchAuthor(
        scopus_id=None,
        full_name="Rohan Mishra",
        department="Computer Science",
        institutional_affiliation="Chhatrapati Shahu Ji Maharaj University, Kanpur",
        is_verified=False,
    )
    ra3 = ResearchAuthor(
        scopus_id="57199988877",
        full_name="Prof. External Collaborator",
        department="Biotechnology",
        institutional_affiliation="IIT Kanpur",
        is_verified=True,
    )
    db.add_all([ra1, ra2, ra3]); db.flush()

    pub1 = ResearchPublication(
        bulletin_id=bul.id,
        serial_no=1,
        slug="pub-coauthored-cs",
        title="Distributed AI Governance Frameworks",
        source_journal="IEEE Access",
        category="Article",
        doi="10.1109/ACCESS.2026.001",
        author_display="Kulkarni M., Mishra R.",
        authors_complete=True,
        status="published",
        published_at=now_utc - timedelta(days=4),
        created_at=now_utc - timedelta(days=4),
    )
    pub2 = ResearchPublication(
        bulletin_id=bul.id,
        serial_no=2,
        slug="pub-cross-dept",
        title="Bio-Inspired Neural Signal Analysis",
        source_journal="Springer Nature Biotech",
        category="Review",
        doi="10.1109/ACCESS.2026.001",  # Intentional duplicate normalized DOI!
        author_display="Kulkarni M., Collaborator P.",
        authors_complete=True,
        status="published",
        published_at=now_utc - timedelta(days=3),
        created_at=now_utc - timedelta(days=3),
    )
    pub3 = ResearchPublication(
        bulletin_id=bul.id,
        serial_no=3,
        slug="pub-draft-nodoi",
        title="Draft Paper Without DOI",
        source_journal="University Journal of Science",
        category="Conference Paper",
        doi=None,
        author_display="Mishra R.",
        authors_complete=False,
        status="draft",
        published_at=None,
        created_at=now_utc - timedelta(days=2),
    )
    db.add_all([pub1, pub2, pub3]); db.flush()

    db.add_all([
        # Two authors in SAME department "Computer Science" on pub1 -> pub1 MUST count ONCE for Computer Science!
        PublicationAuthor(publication_id=pub1.id, author_id=ra1.id, author_order=1, is_corresponding=True),
        PublicationAuthor(publication_id=pub1.id, author_id=ra2.id, author_order=2, is_corresponding=False),
        # Cross-department & external affiliation on pub2
        PublicationAuthor(publication_id=pub2.id, author_id=ra1.id, author_order=1, is_corresponding=True),
        PublicationAuthor(publication_id=pub2.id, author_id=ra3.id, author_order=2, is_corresponding=False),
        # Draft pub3
        PublicationAuthor(publication_id=pub3.id, author_id=ra2.id, author_order=1, is_corresponding=True),
    ])
    db.add(
        FelicitationCertificate(
            certificate_number="SAMA/CERT/2026/001",
            status="ISSUED",
            title="Certificate",
            presentation_statement="Presented",
            research_contribution_statement="For excellence",
            research_title=pub1.title,
            congratulatory_statement="Congrats",
            verification_token="tok-cert-1",
            bulletin_id=bul.id,
            bulletin_volume_snapshot=4,
            bulletin_issue_snapshot=2,
            bulletin_period_snapshot="Oct–Dec 2026",
            author_id=ra1.id,
            publication_id=pub1.id,
            issued_at=now_utc - timedelta(days=1),
        )
    )
    db.add(
        CamAiProject(
            category="Major",
            domain="Artificial Intelligence",
            title="Autonomous Campus Knowledge Engine",
            funding_amount_inr=1250000.00,
            status="Ongoing",
            principal_investigators=[{"name": "Dr. Meera Kulkarni"}],
            co_investigators=[],
        )
    )
    db.add(FellowshipScheme(scheme_code="CSJMU-JRF", scheme_name="University Research Fellowship", active_scholars_count=18))

    # ANUDAAN data (including sensitive Bank row that must NEVER leak!)
    an_app = AnudaanApplication(
        application_number="AND-2026-0001",
        applicant_user_id=u_asst.id,
        applicant_category=AnudaanApplicantCategory.FACULTY_CAMPUS,
        full_name="Dr. Ankit Trivedi",
        institutional_id="EMP-404",
        designation="Assistant Professor",
        department_name="Computer Science",
        mobile_number="9999988888",
        status=AnudaanApplicationStatus.CREDITED,
        form_metadata={"tracking_secret_hash": "SUPER_SECRET_HASH_DO_NOT_LEAK"},
        submitted_at=now_utc - timedelta(days=8),
        created_at=now_utc - timedelta(days=9),
    )
    db.add(an_app); db.flush()
    an_pub = AnudaanPublication(
        application_id=an_app.id,
        publication_date=date(2026, 11, 15),
        document_type=AnudaanDocumentType.ARTICLE,
        publication_status=AnudaanPublicationStatus.PUBLISHED,
        indexing_type=AnudaanIndexingType.SCOPUS_AND_WOS,
        has_csjmu_affiliation=True,
        doi="10.1000/anudaan.1",
        normalized_doi="10.1000/anudaan.1",
        paper_title="Verified Q1 Journal Article",
        journal_name="Information Sciences",
        publication_year=2026,
        applicant_declared_quartile=AnudaanQuartile.Q1,
        verified_quartile=AnudaanQuartile.Q1,
        jci_value=1.85,
    )
    db.add(an_pub); db.flush()
    db.add(
        AnudaanVerification(
            application_id=an_app.id,
            publication_id=an_pub.id,
            verification_type=AnudaanVerificationType.QUARTILE_VERIFICATION,
            verification_status=AnudaanVerificationStatus.VERIFIED,
            verified_at=now_utc - timedelta(days=6),
        )
    )
    db.add(
        AnudaanBankAccount(
            account_holder_name="Dr. Ankit Trivedi",
            bank_name="State Bank of India",
            account_number_encrypted="SECRET_ACCT_99887766",
            account_number_last4="7766",
            ifsc_code="SBIN0001234",
            branch_name="CSJMU",
            account_type=AnudaanBankAccountType.SAVINGS,
            pan_number_encrypted="SECRETPAN1234",
            bank_mobile_number="9999988888",
        )
    )
    cycle = AnudaanFelicitationCycle(
        volume_number=2,
        issue_number=1,
        display_title="2026 Annual Incentive Felicitation",
        status="COMPLETED",
        academic_year="2026-27",
        is_published=True,
    )
    db.add(cycle); db.flush()
    db.add(
        AnudaanSanctionEntry(
            researcher_name="Dr. Ankit Trivedi",
            department_name="Computer Science",
            publication_title="Verified Q1 Journal Article",
            quartile="Q1",
            sanctioned_amount=50000.00,
            academic_year="2026-27",
            sanction_date=date.today(),
            is_published=True,
            felicitation_cycle_id=cycle.id,
            application_id=an_app.id,
        )
    )
    db.add_all([
        AnudaanDisbursement(
            application_id=an_app.id,
            disbursement_reference="DISB-2026-001",
            amount=50000.00,
            disbursement_date=date.today(),
            academic_year="2026-27",
            payment_method="NEFT",
            verification_status="VERIFIED",
            recorded_by_id=u_dean.id,
            verified_by_id=u_asst.id,
        ),
        AnudaanDisbursement(
            application_id=an_app.id,
            disbursement_reference="DISB-2026-002",
            amount=10000.00,
            disbursement_date=date.today(),
            academic_year="2026-27",
            payment_method="NEFT",
            verification_status="REVERSED",
            recorded_by_id=u_dean.id,
        ),
    ])

    # Knowledge Centre & PhD RAG
    kc_doc = AiKnowledgeDocument(
        title="PhD Ordinance 2026",
        domain="doctoral-studies",
        document_type="ordinance",
        status=KnowledgeDocumentStatus.ACTIVE,
        uploaded_by_id=u_dean.id,
        created_at=now_utc - timedelta(days=7),
    )
    db.add(kc_doc); db.flush()
    kc_ver = AiKnowledgeDocumentVersion(
        document_id=kc_doc.id,
        version_number=1,
        storage_key="kc/ord.pdf",
        checksum_sha256="a" * 64,
        original_filename="ord.pdf",
        mime_type="application/pdf",
        size_bytes=1024,
        extraction_status=KnowledgeExtractionStatus.INDEXED,
    )
    db.add(kc_ver); db.flush()
    db.add(
        AiKnowledgeChunk(
            document_id=kc_doc.id,
            version_id=kc_ver.id,
            chunk_index=1,
            content="Verified ordinance clause.",
            embedding=[0.1, 0.2],
            verification_status=KnowledgeVerificationStatus.VERIFIED,
        )
    )
    conv = AiAssistantConversation(user_id=u_scholar.id, title="Ordinance Q")
    db.add(conv); db.flush()
    db.add(
        AiAssistantMessage(
            conversation_id=conv.id,
            role="assistant",
            content="Answer",
            evidence_status="sufficient",
            has_conflict=False,
            is_grounded=True,
            domains_searched=["doctoral-studies"],
            created_at=now_utc - timedelta(days=1),
        )
    )
    phd_doc = PhdDocument(
        filename="brochure.pdf",
        title="PhD Admission Brochure",
        doc_type="brochure",
        checksum_sha256="c" * 64,
        processing_status="indexed",
        is_active=True,
    )
    db.add(phd_doc); db.flush()
    db.add(
        PhdChunk(
            document_id=phd_doc.id,
            chunk_index=0,
            doc_type="brochure",
            document_title="PhD Admission Brochure",
            source_filename="brochure.pdf",
            chunk_text="Chunk 1",
            token_count=2,
            checksum_sha256="b" * 64,
        )
    )
    db.commit()

    return {
        "u_dean": u_dean,
        "u_asst": u_asst,
        "u_scholar": u_scholar,
        "sc": sc,
        "bul": bul,
    }


def test_dynamic_discovery_multi_pillar_generation_pdf_and_history(tmp_path: Path):
    now_utc = datetime.now(UTC)
    engine, db = _create_multi_pillar_sqlite_session()
    env = _seed_dean_and_sample_ecosystem(db, now_utc)
    client = TestClient(app)

    dean_principal = SimpleNamespace(
        id=env["u_dean"].id,
        email=env["u_dean"].email,
        full_name="Prof. Namita Tiwari",
        is_active=True,
        roles=[SimpleNamespace(name="authority")],
    )
    app.dependency_overrides[api_get_db] = lambda: db
    app.dependency_overrides[core_get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: dean_principal

    orig_provider = storage_service.get_provider()
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))

    try:
        # 1. Dynamic Pillar Discovery
        disc_resp = client.get(f"{BASE_URL}/pillars")
        assert disc_resp.status_code == 200
        disc = disc_resp.json()["data"]
        pillar_keys = [p["pillar_key"] for p in disc["pillars"]]
        assert set(pillar_keys) == {
            "atharva_veda_nivaran",
            "sama_veda_samiksha",
            "yajur_veda_anudaan",
            "knowledge_centre",
        }
        # Planned Rig Veda surfaced cleanly without fake data provider
        assert any(pp["pillar_key"] == "rig_veda" for pp in disc["planned_pillars"])

        # 2. SAMIKSHA Pillar Report (default published_status=published)
        sam_resp = client.post(
            f"{BASE_URL}/generate",
            json={
                "scope_type": "PILLAR",
                "pillar_key": "sama_veda_samiksha",
                "period_preset": "LAST_30_DAYS",
                "filters": {"publication_status": "published"},
            },
        )
        assert sam_resp.status_code == 201
        sam_data = sam_resp.json()["data"]
        sam_snap = sam_data["summary_metrics_snapshot"]
        assert sam_snap["period_publications"] == 2  # pub1 & pub2 only (pub3 is draft)
        assert sam_snap["unique_researcher_profiles"] == 3
        assert sam_snap["verified_profiles"] == 2
        assert sam_snap["duplicate_doi_extra"] == 1  # intentional duplicate DOI flagged
        assert sam_snap["coauthored_publications"] == 2
        assert sam_snap["cross_department_collaborations"] == 1
        assert sam_snap["cam_projects_count"] == 1
        assert sam_snap["active_fellows_count"] == 18

        # Download & inspect SAMIKSHA PDF -> must look like research report, NOT grievance report
        sam_dl = client.get(f"{BASE_URL}/{sam_data['id']}/download")
        assert sam_dl.status_code == 200
        sam_pdf_path = tmp_path / "samiksha.pdf"
        sam_pdf_path.write_bytes(sam_dl.content)
        sam_text = "\n".join(p.extract_text() or "" for p in PdfReader(str(sam_pdf_path)).pages)
        assert "SAMIKSHA" in sam_text
        assert "Dr. Meera Kulkarni" in sam_text
        assert "IEEE Access" in sam_text
        assert f"Page {sam_data['page_count']} of {sam_data['page_count']}" in sam_text

        # SAMIKSHA Section Report (DEPARTMENT = Computer Science) -> co-authored pub1 counted ONCE!
        sam_sec_resp = client.post(
            f"{BASE_URL}/generate",
            json={
                "scope_type": "SECTION",
                "pillar_key": "sama_veda_samiksha",
                "section_type": "DEPARTMENT",
                "section_id": "Computer Science",
                "period_preset": "LAST_30_DAYS",
                "filters": {"publication_status": "ALL"},
            },
        )
        assert sam_sec_resp.status_code == 201
        assert sam_sec_resp.json()["data"]["summary_metrics_snapshot"]["period_publications"] == 3

        # 3. ANUDAAN Pillar Report -> verifies sanctions vs payouts & ZERO bank/PAN leak
        and_resp = client.post(
            f"{BASE_URL}/generate",
            json={
                "scope_type": "PILLAR",
                "pillar_key": "yajur_veda_anudaan",
                "period_preset": "LAST_30_DAYS",
            },
        )
        assert and_resp.status_code == 201
        and_data = and_resp.json()["data"]
        and_snap = and_data["summary_metrics_snapshot"]
        assert and_snap["period_sanctioned_inr"] == 50000.0
        assert and_snap["period_verified_disbursed_inr"] == 50000.0
        assert and_snap["period_reversed_disbursed_inr"] == 10000.0
        and_dl = client.get(f"{BASE_URL}/{and_data['id']}/download")
        and_pdf_path = tmp_path / "anudaan.pdf"
        and_pdf_path.write_bytes(and_dl.content)
        and_text = "\n".join(p.extract_text() or "" for p in PdfReader(str(and_pdf_path)).pages)
        assert "ANUDAAN" in and_text
        assert "SECRET_ACCT_99887766" not in and_text
        assert "SECRETPAN1234" not in and_text
        assert "SUPER_SECRET_HASH_DO_NOT_LEAK" not in and_text

        # 4. Complete VYASA Ecosystem Consolidated Report
        eco_resp = client.post(
            f"{BASE_URL}/generate",
            json={
                "scope_type": "ECOSYSTEM",
                "period_preset": "LAST_30_DAYS",
            },
        )
        assert eco_resp.status_code == 201
        eco_data = eco_resp.json()["data"]
        assert eco_data["scope_type"] == "ECOSYSTEM"
        assert eco_data["summary_metrics_snapshot"]["active_pillar_count"] == 4
        assert set(eco_data["summary_metrics_snapshot"]["pillars"].keys()) == set(pillar_keys)

        # 5. Centralized Report History filtering & Immutable Historical Download
        hist_sam = client.get(f"{BASE_URL}?pillar_key=sama_veda_samiksha")
        assert hist_sam.status_code == 200
        assert hist_sam.json()["data"]["total"] == 2

        hist_all = client.get(BASE_URL)
        assert hist_all.status_code == 200
        assert hist_all.json()["data"]["total"] == 4

        # Mutate DB: delete SAMIKSHA publications after report was generated -> historical PDF bytes must stay IDENTICAL
        db.query(PublicationAuthor).delete()
        db.query(FelicitationCertificate).delete()
        db.query(ResearchPublication).delete()
        db.commit()

        sam_dl_after = client.get(f"{BASE_URL}/{sam_data['id']}/download")
        assert sam_dl_after.status_code == 200
        assert sam_dl_after.content == sam_dl.content
    finally:
        storage_service.set_provider(orig_provider)
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_cross_pillar_rbac_zero_data_and_traversal_guards(tmp_path: Path):
    engine, db = _create_multi_pillar_sqlite_session()
    client = TestClient(app)

    u_asst = User(
        email="asst_only@csjmu.ac.in",
        password_hash="x",
        first_name="Asst",
        last_name="Dean",
        is_active=True,
        is_verified=True,
    )
    u_dean = User(
        email="central_dean@csjmu.ac.in",
        password_hash="x",
        first_name="Central",
        last_name="Dean",
        is_active=True,
        is_verified=True,
    )
    db.add_all([u_asst, u_dean]); db.flush()
    db.add(
        NivaranAuthority(
            vyasa_user_id=u_asst.id,
            role=NivaranRole.ASSISTANT_DEAN,
            name_snapshot="Asst Dean",
            email_snapshot="asst_only@csjmu.ac.in",
            is_active=True,
        )
    )
    db.add(
        NivaranAuthority(
            vyasa_user_id=u_dean.id,
            role=NivaranRole.DEAN,
            name_snapshot="Prof. Central Dean",
            email_snapshot="central_dean@csjmu.ac.in",
            is_active=True,
        )
    )
    db.commit()

    app.dependency_overrides[api_get_db] = lambda: db
    app.dependency_overrides[core_get_db] = lambda: db
    orig_provider = storage_service.get_provider()
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))

    try:
        # 1. Unauthenticated blocked
        assert client.get(f"{BASE_URL}/pillars").status_code in (401, 403)

        # 2. Assistant Dean or Finance Officer blocked with 403
        asst_principal = SimpleNamespace(
            id=u_asst.id,
            email=u_asst.email,
            is_active=True,
            roles=[SimpleNamespace(name="authority"), SimpleNamespace(name="anudaan_finance_officer")],
        )
        app.dependency_overrides[get_current_user] = lambda: asst_principal
        assert client.get(f"{BASE_URL}/pillars").status_code == 403
        assert client.post(f"{BASE_URL}/generate", json={"scope_type": "ECOSYSTEM"}).status_code == 403

        # 3. Appointed Dean succeeds on EMPTY database (Zero-data edge case across ALL pillars + ECOSYSTEM)
        dean_principal = SimpleNamespace(
            id=u_dean.id,
            email=u_dean.email,
            full_name="Prof. Central Dean",
            is_active=True,
            roles=[SimpleNamespace(name="authority")],
        )
        app.dependency_overrides[get_current_user] = lambda: dean_principal

        for req in [
            {"scope_type": "ECOSYSTEM", "period_preset": "ALL_TIME"},
            {"scope_type": "PILLAR", "pillar_key": "sama_veda_samiksha", "period_preset": "LAST_30_DAYS"},
            {"scope_type": "PILLAR", "pillar_key": "yajur_veda_anudaan", "period_preset": "LAST_30_DAYS"},
            {"scope_type": "PILLAR", "pillar_key": "atharva_veda_nivaran", "period_preset": "LAST_30_DAYS"},
            {"scope_type": "PILLAR", "pillar_key": "knowledge_centre", "period_preset": "LAST_30_DAYS"},
        ]:
            resp = client.post(f"{BASE_URL}/generate", json=req)
            assert resp.status_code == 201
            assert resp.json()["data"]["status"] == "COMPLETED"
            assert resp.json()["data"]["page_count"] >= 2

        # 4. Path traversal guard on central download
        evil = ExecutiveReport(
            id=uuid.uuid4(),
            report_code="VYASA/RPT/2026/009999",
            title="Traversal Test",
            scope_type="PILLAR",
            pillar_key="sama_veda_samiksha",
            report_type="RESEARCH_ECOSYSTEM",
            selected_components=["methodology"],
            filters_snapshot={},
            generated_by_user_id=u_dean.id,
            generated_by_name_snapshot="Prof. Central Dean",
            status=ExecutiveReportStatus.COMPLETED,
            storage_key="../../etc/passwd",
            file_name="evil.pdf",
        )
        db.add(evil)
        db.commit()
        assert client.get(f"{BASE_URL}/{evil.id}/download").status_code == 403
    finally:
        storage_service.set_provider(orig_provider)
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
