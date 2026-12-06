"""
Database-free tests for ANVESHAN Public Research Directory & Repository:
- Default private exclusion for unreviewed Supervisors & Scholars
- Manager-only RBAC (`super_admin` & non-manager roles denied) on public visibility controls
- Selective optional field approvals (photo, qualifications, interests, co-supervisor, achievements)
- Strict PII & internal identifier exclusion across all public JSON payloads
- Slug and UUID URL resolution + 404 when visibility is disabled
- Supervisor <-> Public Associated Scholars visibility scoping
- Scopus verification gate (`VERIFIED` + `is_public_enabled`) & SAMIKSHA published CMS cross-linking
- Public search & filter parameters and Alembic migration `8b29c54e1045`
"""
from datetime import date, datetime, timezone
import importlib.util
import json
from pathlib import Path
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.modules.anveshan.models import AnveshanPublicProfile, AnveshanScholarSupervision
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusSyncStatus,
    ScopusVerificationStatus,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.models.author import ResearchAuthor
from app.modules.sama_veda.models.bulletin import ResearchBulletin
from app.modules.sama_veda.models.publication import PublicationAuthor, ResearchPublication
from app.modules.sama_veda.models.spotlight import ResearcherSpotlight
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from tests.test_anveshan_scopus_integration_db_free import _FakeScopusDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (  # noqa: F401
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"
MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "8b29c54e1045_anveshan_public_directory_visibility.py"
)


class _FakePublicRepoDb(_FakeScopusDb):
    def __init__(self):
        super().__init__()
        self.public_profiles: list[AnveshanPublicProfile] = []
        self.sama_bulletins: list[ResearchBulletin] = []
        self.sama_publications: list[ResearchPublication] = []
        self.sama_authors: list[ResearchAuthor] = []
        self.sama_pub_authors: list[PublicationAuthor] = []
        self.sama_spotlights: list[ResearcherSpotlight] = []

    def _rows_for_table(self, table_name: str) -> list:
        extra = {
            "anveshan_public_profiles": self.public_profiles,
            "sama_research_bulletins": self.sama_bulletins,
            "sama_research_publications": self.sama_publications,
            "sama_research_authors": self.sama_authors,
            "sama_publication_authors": self.sama_pub_authors,
            "sama_researcher_spotlights": self.sama_spotlights,
        }
        if table_name in extra:
            return extra[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update(
            {
                "anveshan_public_profiles": self.public_profiles,
                "sama_research_bulletins": self.sama_bulletins,
                "sama_research_publications": self.sama_publications,
                "sama_research_authors": self.sama_authors,
                "sama_publication_authors": self.sama_pub_authors,
                "sama_researcher_spotlights": self.sama_spotlights,
            }
        )
        return m

    def _list_for_obj(self, obj) -> list:
        for cls, store in [
            (AnveshanPublicProfile, self.public_profiles),
            (ResearchBulletin, self.sama_bulletins),
            (ResearchPublication, self.sama_publications),
            (ResearchAuthor, self.sama_authors),
            (PublicationAuthor, self.sama_pub_authors),
            (ResearcherSpotlight, self.sama_spotlights),
        ]:
            if isinstance(obj, cls):
                return store
        return super()._list_for_obj(obj)


def _client_for(db: _FakePublicRepoDb) -> TestClient:
    def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    app.dependency_overrides[core_get_db] = _override
    return TestClient(app)


def _mgr_or_role_user(role: NivaranRole, email: str, first_name: str, last_name: str):
    u = _user(email=email, roles=["authority"], first_name=first_name, last_name=last_name)
    a = _authority(u, role)
    return u, a


def _seed_sample_ecosystem(db: _FakePublicRepoDb):
    now = datetime.now(timezone.utc)
    subj_cs = Subject(
        id=uuid.uuid4(),
        name="Computer Science & Engineering",
        code="CSE",
        is_active=True,
    )
    subj_bio = Subject(
        id=uuid.uuid4(),
        name="Biotechnology",
        code="BIO",
        is_active=True,
    )
    db.subjects.extend([subj_cs, subj_bio])

    centre_main = PhdResearchCentre(
        id=uuid.uuid4(),
        name="University Centre for AI Research",
        centre_code="UCAI-01",
        centre_type="UNIVERSITY_SCHOOL",
        city_or_campus="CSJMU Main Campus",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    centre_bio = PhdResearchCentre(
        id=uuid.uuid4(),
        name="School of Life Sciences",
        centre_code="SLS-02",
        centre_type="UNIVERSITY_SCHOOL",
        city_or_campus="North Campus",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.centres.extend([centre_main, centre_bio])

    sup_1 = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Prof. Arvind Mishra",
        designation="Professor",
        employee_or_faculty_code="EMP-SECRET-99",
        subject_id=subj_cs.id,
        research_centre_id=centre_main.id,
        campus_or_college="CSJMU Main Campus",
        email="private.sup@example.com",
        phone="9876543210",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    sup_2 = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Hidden Faculty",
        designation="Associate Professor",
        employee_or_faculty_code="EMP-HIDDEN-02",
        subject_id=subj_bio.id,
        research_centre_id=centre_bio.id,
        campus_or_college="North Campus",
        email="hidden.sup@example.com",
        phone="9000011111",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.supervisors.extend([sup_1, sup_2])

    sch_user_1 = _user(email="scholar.personal@gmail.com", roles=["applicant"], first_name="Ananya", last_name="Verma")
    sch_user_2 = _user(email="private.scholar2@gmail.com", roles=["applicant"], first_name="Rohit", last_name="Unlisted")
    db.users.extend([sch_user_1, sch_user_2])

    app_1 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=sch_user_1.id,
        department="Computer Science & Engineering",
        subject_id=subj_cs.id,
        subject_name=subj_cs.name,
        research_area="Graph Neural Networks for Scientific Literature",
        phd_registration_number="REG-SECRET-2024",
        university_roll_number="ROLL-999",
        research_centre_id=centre_main.id,
        campus_or_college="CSJMU Main Campus",
        co_supervisor_name="Dr. Meera Kulkarni",
        registration_date=date(2024, 7, 1),
        research_status="IN_PROGRESS",
        created_at=now,
        updated_at=now,
    )
    app_2 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=sch_user_2.id,
        department="Biotechnology",
        subject_id=subj_bio.id,
        subject_name=subj_bio.name,
        research_area="Confidential Enzyme Study",
        phd_registration_number="REG-SECRET-2025",
        university_roll_number="ROLL-888",
        research_centre_id=centre_bio.id,
        registration_date=date(2025, 7, 1),
        research_status="REGISTERED",
        created_at=now,
        updated_at=now,
    )
    db.applicant_profiles.extend([app_1, app_2])
    db.scholar_supervisions.append(
        AnveshanScholarSupervision(
            id=uuid.uuid4(),
            supervisor_id=sup_1.id,
            applicant_profile_id=app_1.id,
            is_current=True,
            assigned_from=date(2024, 7, 1),
            created_at=now,
            updated_at=now,
        )
    )

    # Verified Scopus on sup_1 + Pending/Unverified Scopus on app_2 (must never show publicly)
    scopus_sup1 = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup_1.id,
        verified_scopus_id="57194700845",
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        is_public_enabled=True,
        scopus_author_name="Mishra, Arvind",
        scopus_affiliation_name="CSJMU",
        scopus_profile_url="https://www.scopus.com/authid/detail.uri?authorId=57194700845",
        total_publications=14,
        total_citations=120,
        h_index=6,
        scopus_subject_areas=["Computer Science"],
        sync_status=ScopusSyncStatus.SYNCED.value,
        last_successful_sync_at=now,
        created_at=now,
        updated_at=now,
    )
    scopus_unverified = AnveshanScopusProfile(
        id=uuid.uuid4(),
        applicant_profile_id=app_2.id,
        pending_review_scopus_id="999999999",
        verification_status=ScopusVerificationStatus.PENDING_VERIFICATION.value,
        is_public_enabled=False,
        scopus_author_name="Unlisted, Rohit",
        total_publications=3,
        sync_status=ScopusSyncStatus.NEVER_SYNCED.value,
        created_at=now,
        updated_at=now,
    )
    db.scopus_profiles.extend([scopus_sup1, scopus_unverified])

    pub_scopus = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-85012345678",
        title="Graph Representation Learning in Indian Academic Archives",
        publication_year=2025,
        source_title="Journal of Scientometrics",
        doi="10.1000/j.sciento.2025.001",
        cited_by_count=18,
        document_type="Article",
        scopus_link_url="https://www.scopus.com/record/display.uri?eid=2-s2.0-85012345678",
        co_authors_json=[{"authname": "Mishra A."}, {"authname": "Verma A."}],
        created_at=now,
        updated_at=now,
    )
    db.scopus_publications.append(pub_scopus)
    db.scopus_pub_links.append(
        AnveshanScopusPublicationLink(
            id=uuid.uuid4(),
            scopus_profile_id=scopus_sup1.id,
            publication_id=pub_scopus.id,
            is_active=True,
            created_at=now,
        )
    )

    # SAMIKSHA published bulletin + draft bulletin
    bul_pub = ResearchBulletin(
        id=uuid.uuid4(),
        volume_number=2,
        issue_number=1,
        title="SAMIKSHA Research Bulletin 2025",
        publication_period="January - June 2025",
        file_path="/bulletins/samiksha-2025.pdf",
        status="published",
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    bul_draft = ResearchBulletin(
        id=uuid.uuid4(),
        volume_number=2,
        issue_number=2,
        title="Draft Internal Bulletin 2026",
        publication_period="July - December 2026",
        file_path="/bulletins/draft-2026.pdf",
        status="draft",
        is_active=False,
        created_at=now,
        updated_at=now,
    )
    db.sama_bulletins.extend([bul_pub, bul_draft])

    auth_sup1 = ResearchAuthor(
        id=uuid.uuid4(),
        full_name="Prof. Arvind Mishra",
        department="Computer Science & Engineering",
        scopus_id="57194700845",
        created_at=now,
        updated_at=now,
    )
    db.sama_authors.append(auth_sup1)

    rp_pub = ResearchPublication(
        id=uuid.uuid4(),
        bulletin_id=bul_pub.id,
        title="SAMIKSHA Showcase: AI-Assisted Research Analytics",
        source_journal="VYASA University Monograph",
        category="Journal Article",
        doi="10.1000/samiksha.2025.99",
        author_display="Prof. Arvind Mishra",
        status="published",
        created_at=now,
        updated_at=now,
    )
    rp_draft = ResearchPublication(
        id=uuid.uuid4(),
        bulletin_id=bul_draft.id,
        title="SECRET DRAFT PAPER DO NOT EXPOSE",
        author_display="Prof. Arvind Mishra",
        status="draft",
        created_at=now,
        updated_at=now,
    )
    db.sama_publications.extend([rp_pub, rp_draft])
    db.sama_pub_authors.append(
        PublicationAuthor(publication_id=rp_pub.id, author_id=auth_sup1.id, author_order=1)
    )

    spot_active = ResearcherSpotlight(
        id=uuid.uuid4(),
        headline="CSJMU AI Research Excellence Spotlight",
        summary="Featured national research recognition under SAMIKSHA.",
        display_order=1,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    spot_inactive = ResearcherSpotlight(
        id=uuid.uuid4(),
        headline="INACTIVE SPOTLIGHT SECRET",
        summary="Must stay hidden.",
        display_order=2,
        is_active=False,
        created_at=now,
        updated_at=now,
    )
    db.sama_spotlights.extend([spot_active, spot_inactive])

    return {
        "centre_main": centre_main,
        "sup_1": sup_1,
        "sup_2": sup_2,
        "sch_user_1": sch_user_1,
        "app_1": app_1,
        "app_2": app_2,
        "scopus_sup1": scopus_sup1,
    }


def test_default_private_exclusion_and_manager_rbac():
    db = _FakePublicRepoDb()
    data = _seed_sample_ecosystem(db)
    sup_1 = data["sup_1"]
    app_1 = data["app_1"]

    mgr_user, mgr_auth = _mgr_or_role_user(NivaranRole.MANAGER, "mgr@csjmu.ac.in", "PhD", "Manager")
    dean_user, dean_auth = _mgr_or_role_user(NivaranRole.DEAN, "dean@csjmu.ac.in", "Dean", "User")
    ad_user, ad_auth = _mgr_or_role_user(NivaranRole.ASSISTANT_DEAN, "ad@csjmu.ac.in", "Asst", "Dean")
    sa_user = _user(email="sa@csjmu.ac.in", roles=["super_admin"], first_name="Super", last_name="Admin")
    app_user = _user(email="student@csjmu.ac.in", roles=["applicant"], first_name="Student", last_name="One")
    db.users.extend([mgr_user, dean_user, ad_user, sa_user, app_user])
    db.authorities.extend([mgr_auth, dean_auth, ad_auth])

    client = _client_for(db)
    try:
        # 1. By default (no AnveshanPublicProfile enabled), zero supervisors or scholars are public
        r_sups = client.get(f"{ANVESHAN_BASE}/public/supervisors")
        assert r_sups.status_code == 200
        assert r_sups.json()["data"] == []

        r_schs = client.get(f"{ANVESHAN_BASE}/public/scholars")
        assert r_schs.status_code == 200
        assert r_schs.json()["data"] == []

        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_1.id}").status_code == 404
        assert client.get(f"{ANVESHAN_BASE}/public/scholars/{app_1.id}").status_code == 404

        # 2. Only MANAGER can update public settings (super_admin, dean, assistant_dean, applicant get 403)
        for denied_user in [sa_user, dean_user, ad_user, app_user]:
            assert (
                client.patch(
                    f"{ANVESHAN_BASE}/supervisors/{sup_1.id}/public-settings",
                    headers=_auth_header(denied_user),
                    json={"is_public_visible": True},
                ).status_code
                == 403
            )
            assert (
                client.patch(
                    f"{ANVESHAN_BASE}/scholars/{app_1.id}/public-settings",
                    headers=_auth_header(denied_user),
                    json={"is_public_visible": True},
                ).status_code
                == 403
            )

        # Manager reads default settings -> all False
        r_get = client.get(
            f"{ANVESHAN_BASE}/supervisors/{sup_1.id}/public-settings",
            headers=_auth_header(mgr_user),
        )
        assert r_get.status_code == 200
        body = r_get.json()["data"]
        assert body["is_public_visible"] is False
        assert body["is_photo_public"] is False
        assert body["is_qualifications_public"] is False
        assert body["is_interests_public"] is False
    finally:
        app.dependency_overrides.clear()


def test_selective_field_approvals_pii_exclusion_slug_and_repository():
    db = _FakePublicRepoDb()
    data = _seed_sample_ecosystem(db)
    sup_1 = data["sup_1"]
    app_1 = data["app_1"]
    centre_main = data["centre_main"]

    mgr_user, mgr_auth = _mgr_or_role_user(NivaranRole.MANAGER, "mgr2@csjmu.ac.in", "PhD", "Manager2")
    db.users.append(mgr_user)
    db.authorities.append(mgr_auth)

    client = _client_for(db)
    try:
        # Enable sup_1 publicly, approve qualifications + achievements, keep photo & interests hidden
        r_sup_patch = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup_1.id}/public-settings",
            headers=_auth_header(mgr_user),
            json={
                "is_public_visible": True,
                "public_photo_url": "https://cdn.example.edu/sup1-private.jpg",
                "is_photo_public": False,
                "academic_qualifications": "Ph.D. (IIT Kanpur), M.Tech.",
                "is_qualifications_public": True,
                "research_interests": "Secret internal note interests",
                "is_interests_public": False,
                "research_achievements": "DST Young Scientist Award 2024",
                "is_achievements_public": True,
                "public_bio": "Leads AI systems research at CSJMU.",
                "review_notes": "INTERNAL REVIEW NOTE DO NOT LEAK",
            },
        )
        assert r_sup_patch.status_code == 200
        sup_slug = r_sup_patch.json()["data"]["public_slug"]
        assert sup_slug.startswith("prof-arvind-mishra-")

        # Enable app_1 publicly, keep co-supervisor hidden initially, approve achievements
        r_sch_patch = client.patch(
            f"{ANVESHAN_BASE}/scholars/{app_1.id}/public-settings",
            headers=_auth_header(mgr_user),
            json={
                "is_public_visible": True,
                "public_photo_url": "https://cdn.example.edu/ananya.jpg",
                "is_photo_public": True,
                "is_co_supervisor_public": False,
                "research_achievements": "Best Paper Award IEEE India 2025",
                "is_achievements_public": True,
                "review_notes": "SCHOLAR INTERNAL NOTE DO NOT LEAK",
            },
        )
        assert r_sch_patch.status_code == 200
        sch_slug = r_sch_patch.json()["data"]["public_slug"]

        # Public Supervisors list & profile by slug
        r_sup_list = client.get(f"{ANVESHAN_BASE}/public/supervisors")
        assert r_sup_list.status_code == 200
        sups = r_sup_list.json()["data"]
        assert len(sups) == 1
        assert sups[0]["full_name"] == "Prof. Arvind Mishra"
        assert sups[0]["photo_url"] is None  # photo not approved!
        assert sups[0]["academic_qualifications"] == "Ph.D. (IIT Kanpur), M.Tech."
        assert sups[0]["research_interests"] is None  # interests not approved!
        assert sups[0]["verified_scopus_id"] == "57194700845"
        assert sups[0]["public_scholars_count"] == 1

        r_sup_detail = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_slug}")
        assert r_sup_detail.status_code == 200
        sup_detail = r_sup_detail.json()["data"]
        assert sup_detail["slug"] == sup_slug
        assert len(sup_detail["associated_scholars"]) == 1
        assert sup_detail["associated_scholars"][0]["full_name"] == "Ananya Verma"
        assert len(sup_detail["publications"]) == 2  # 1 Scopus + 1 Published SAMIKSHA
        assert {p["source"] for p in sup_detail["publications"]} == {"SCOPUS", "SAMIKSHA_CMS"}

        # Public Scholars list & profile by slug
        r_sch_detail = client.get(f"{ANVESHAN_BASE}/public/scholars/{sch_slug}")
        assert r_sch_detail.status_code == 200
        sch_detail = r_sch_detail.json()["data"]
        assert sch_detail["photo_url"] == "https://cdn.example.edu/ananya.jpg"
        assert sch_detail["co_supervisor_name"] is None  # hidden until approved!
        assert sch_detail["supervisor_public_slug"] == sup_slug
        assert sch_detail["approved_achievements"] == "Best Paper Award IEEE India 2025"

        # Now approve co-supervisor -> exposed
        assert (
            client.patch(
                f"{ANVESHAN_BASE}/scholars/{app_1.id}/public-settings",
                headers=_auth_header(mgr_user),
                json={"is_co_supervisor_public": True},
            ).status_code
            == 200
        )
        assert (
            client.get(f"{ANVESHAN_BASE}/public/scholars/{sch_slug}").json()["data"]["co_supervisor_name"]
            == "Dr. Meera Kulkarni"
        )

        # Repository endpoint + filters
        r_repo = client.get(f"{ANVESHAN_BASE}/public/repository")
        assert r_repo.status_code == 200
        repo = r_repo.json()["data"]
        assert repo["overview"]["public_supervisors_count"] == 1
        assert repo["overview"]["public_scholars_count"] == 1
        assert repo["overview"]["verified_scopus_profiles_count"] == 1
        assert len(repo["research_centres"]) == 2
        assert len(repo["publications"]) == 2
        assert len(repo["scopus_profiles"]) == 1
        assert len(repo["highlights"]) == 3  # 1 active spotlight + 1 sup achievement + 1 sch achievement

        # Filters work cleanly
        assert (
            len(
                client.get(
                    f"{ANVESHAN_BASE}/public/supervisors",
                    params={"research_centre_id": str(centre_main.id), "scopus_verified_only": "true"},
                ).json()["data"]
            )
            == 1
        )
        assert (
            len(
                client.get(
                    f"{ANVESHAN_BASE}/public/scholars",
                    params={"year": "2024", "research_status": "IN_PROGRESS"},
                ).json()["data"]
            )
            == 1
        )

        # STRICT PII & DRAFT LEAKAGE CHECK across every public JSON payload
        combined_text = json.dumps(
            [
                r_sup_list.json(),
                sup_detail,
                client.get(f"{ANVESHAN_BASE}/public/scholars").json(),
                client.get(f"{ANVESHAN_BASE}/public/scholars/{sch_slug}").json(),
                repo,
                client.get(f"{ANVESHAN_BASE}/public/centres").json(),
            ]
        )
        forbidden_substrings = [
            "9876543210",
            "9988776655",
            "9111122222",
            "private.sup@example.com",
            "hidden.sup@example.com",
            "scholar.personal@gmail.com",
            "EMP-SECRET-99",
            "EMP-HIDDEN-02",
            "REG-SECRET-2024",
            "REG-SECRET-2025",
            "ROLL-999",
            "ROLL-888",
            "999999999",
            "Dr. Hidden Faculty",
            "Rohit Unlisted",
            "INTERNAL REVIEW NOTE DO NOT LEAK",
            "SCHOLAR INTERNAL NOTE DO NOT LEAK",
            "SECRET DRAFT PAPER DO NOT EXPOSE",
            "INACTIVE SPOTLIGHT SECRET",
            "Secret internal note interests",
            "sup1-private.jpg",
        ]
        for secret in forbidden_substrings:
            assert secret not in combined_text, f"Sensitive data leaked publicly: {secret}"

        # Disable scholar visibility -> disappears from /public/scholars AND supervisor associated_scholars
        assert (
            client.patch(
                f"{ANVESHAN_BASE}/scholars/{app_1.id}/public-settings",
                headers=_auth_header(mgr_user),
                json={"is_public_visible": False},
            ).status_code
            == 200
        )
        assert client.get(f"{ANVESHAN_BASE}/public/scholars/{sch_slug}").status_code == 404
        assert (
            client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_slug}").json()["data"]["associated_scholars"]
            == []
        )
    finally:
        app.dependency_overrides.clear()


def test_alembic_head_is_8b29c54e1046_and_migration_ddl():
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(alembic_cfg)
    assert script.get_current_head() == "8b29c54e1051"

    spec = importlib.util.spec_from_file_location("mig_pub_repo", str(MIGRATION_PATH))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1045"
    assert mod.down_revision == "8b29c54e1044"

    ddl = str(CreateTable(AnveshanPublicProfile.__table__).compile(dialect=postgresql.dialect()))
    assert "anveshan_public_profiles" in ddl
    assert "is_public_visible" in ddl
    idx_ddl = " ".join(
        str(CreateIndex(idx).compile(dialect=postgresql.dialect()))
        for idx in AnveshanPublicProfile.__table__.indexes
    )
    assert "ix_anveshan_public_profiles_public_slug" in idx_ddl


def test_manager_section_wise_governance_preview_audit_and_rbac():
    from app.models.audit import AuditLog
    from app.modules.anveshan.document_models import (
        AnveshanSupervisorDocument,
        AnveshanSupervisorDocumentVersion,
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

    class _GovFakeDb(_FakePublicRepoDb):
        def __init__(self):
            super().__init__()
            self.ext_details: list = []
            self.ext_projects: list = []
            self.ext_patents: list = []
            self.ext_copyrights: list = []
            self.ext_consultancies: list = []
            self.ext_awards: list = []
            self.ext_fellowships: list = []
            self.ext_memberships: list = []
            self.ext_hist: list = []
            self.ext_pubs: list = []
            self.sup_docs: list = []
            self.sup_doc_vers: list = []

        def _rows_for_table(self, table_name: str) -> list:
            extra = {
                "anveshan_supervisor_profile_details": self.ext_details,
                "anveshan_supervisor_projects": self.ext_projects,
                "anveshan_supervisor_patents": self.ext_patents,
                "anveshan_supervisor_copyrights": self.ext_copyrights,
                "anveshan_supervisor_consultancies": self.ext_consultancies,
                "anveshan_supervisor_awards": self.ext_awards,
                "anveshan_supervisor_fellowships": self.ext_fellowships,
                "anveshan_supervisor_memberships": self.ext_memberships,
                "anveshan_supervisor_historical_scholars": self.ext_hist,
                "anveshan_supervisor_publications": self.ext_pubs,
                "anveshan_supervisor_documents": self.sup_docs,
                "anveshan_supervisor_document_versions": self.sup_doc_vers,
            }
            if table_name in extra:
                return extra[table_name]
            return super()._rows_for_table(table_name)

        def _list_for_obj(self, obj):
            for cls, store in [
                (AnveshanSupervisorProfileDetail, self.ext_details),
                (AnveshanSupervisorProject, self.ext_projects),
                (AnveshanSupervisorPatent, self.ext_patents),
                (AnveshanSupervisorCopyright, self.ext_copyrights),
                (AnveshanSupervisorConsultancy, self.ext_consultancies),
                (AnveshanSupervisorAward, self.ext_awards),
                (AnveshanSupervisorFellowship, self.ext_fellowships),
                (AnveshanSupervisorMembership, self.ext_memberships),
                (AnveshanSupervisorHistoricalScholar, self.ext_hist),
                (AnveshanSupervisorPublication, self.ext_pubs),
                (AnveshanSupervisorDocument, self.sup_docs),
                (AnveshanSupervisorDocumentVersion, self.sup_doc_vers),
            ]:
                if isinstance(obj, cls):
                    return store
            return super()._list_for_obj(obj)

    db = _GovFakeDb()
    mgr_user, mgr_auth = _mgr_or_role_user(
        NivaranRole.MANAGER, "mgr-gov@csjmu.ac.in", "PhD", "Manager"
    )
    super_admin_user = _user(
        email="sa-gov@csjmu.ac.in", roles=["super_admin"], first_name="Super", last_name="Admin"
    )
    db.users.extend([mgr_user, super_admin_user])
    db.authorities.append(mgr_auth)

    faculty_sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Kavita Rao",
        faculty_category="FACULTY_RESEARCHER",
        designation="Associate Professor",
        email="private.kavita@example.com",
        phone="9123456789",
        is_active=True,
    )
    db.add(faculty_sup)
    db.add(
        AnveshanSupervisorProfileDetail(
            id=uuid.uuid4(),
            supervisor_id=faculty_sup.id,
            primary_research_area="Quantum Cryptography",
            orcid="0000-0001-2345-6789",
            is_identifiers_public=False,
            is_projects_public=False,
            is_ip_public=False,
            is_awards_public=False,
            is_historical_scholars_public=False,
        )
    )
    db.add(
        AnveshanSupervisorProject(
            id=uuid.uuid4(),
            supervisor_id=faculty_sup.id,
            title="DST Quantum Key Project",
            role="PRINCIPAL_INVESTIGATOR",
            funding_agency="DST",
            status="ONGOING",
        )
    )
    db.add(
        AnveshanSupervisorPatent(
            id=uuid.uuid4(),
            supervisor_id=faculty_sup.id,
            title="Lattice Key Exchange",
            inventors="Dr. Kavita Rao",
            current_status="GRANTED",
            country="India",
        )
    )
    db.add(
        AnveshanSupervisorAward(
            id=uuid.uuid4(),
            supervisor_id=faculty_sup.id,
            award_name="INSA Young Scientist",
            awarding_organization="INSA",
            award_year=2024,
        )
    )
    db.add(
        AnveshanSupervisorHistoricalScholar(
            id=uuid.uuid4(),
            supervisor_id=faculty_sup.id,
            scholar_name="Vikram Sen",
            supervision_role="SUPERVISOR",
            current_status="DEGREE_AWARDED",
        )
    )
    db.commit()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    client = TestClient(app)
    try:
        # super_admin must be blocked from Manager public-governance & public-settings PATCH
        r_sa_gov = client.get(
            f"{ANVESHAN_BASE}/supervisors/{faculty_sup.id}/public-governance",
            headers=_auth_header(super_admin_user),
        )
        assert r_sa_gov.status_code == 403

        r_sa_patch = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{faculty_sup.id}/public-settings",
            headers=_auth_header(super_admin_user),
            json={"is_public_visible": True},
        )
        assert r_sa_patch.status_code == 403

        # Manager loads governance before enabling public profile
        r_gov = client.get(
            f"{ANVESHAN_BASE}/supervisors/{faculty_sup.id}/public-governance",
            headers=_auth_header(mgr_user),
        )
        assert r_gov.status_code == 200
        gov = r_gov.json()["data"]
        assert gov["faculty_category"] == "FACULTY_RESEARCHER"
        assert gov["projects_count"] == 1
        assert gov["patents_count"] == 1
        assert gov["awards_count"] == 1
        assert gov["historical_scholars_count"] == 1
        # Preview respects hidden section flags
        assert gov["public_preview"]["projects"] == []
        assert gov["public_preview"]["patents"] == []
        assert gov["public_preview"]["awards"] == []
        assert gov["public_preview"]["historical_scholars"] == []
        assert gov["public_preview"]["orcid"] is None
        assert "private.kavita@example.com" not in json.dumps(gov)
        assert "9123456789" not in json.dumps(gov)

        # Manager enables master profile + projects + awards, keeping IP & historical hidden
        r_patch = client.patch(
            f"{ANVESHAN_BASE}/supervisors/{faculty_sup.id}/public-settings",
            headers=_auth_header(mgr_user),
            json={
                "is_public_visible": True,
                "is_projects_public": True,
                "is_awards_public": True,
            },
        )
        assert r_patch.status_code == 200

        # Public API enforces the exact same section-level visibility rules
        r_pub = client.get(f"{ANVESHAN_BASE}/public/supervisors/{faculty_sup.id}")
        assert r_pub.status_code == 200
        pub = r_pub.json()["data"]
        assert len(pub["projects"]) == 1
        assert len(pub["awards"]) == 1
        assert pub["patents"] == []
        assert pub["historical_scholars"] == []
        assert pub["orcid"] is None

        # Audit log records actor, target, and per-field previous/new values
        audits = [
            a
            for a in db.audit_logs
            if a.action == "ANVESHAN_SUPERVISOR_PUBLIC_SETTINGS_UPDATED"
        ]
        assert len(audits) == 1
        changed = audits[0].details["changed_fields"]
        assert changed["is_public_visible"] == {"previous": False, "new": True}
        assert changed["is_projects_public"] == {"previous": False, "new": True}
        assert changed["is_awards_public"] == {"previous": False, "new": True}
    finally:
        app.dependency_overrides.clear()


def test_dual_role_faculty_citation_trends_and_no_fabrication():
    from app.modules.anveshan.scopus_models import ScopusEntitlementStatus

    db = _FakePublicRepoDb()
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Prof. Vikram Sethi",
        faculty_category="FACULTY_RESEARCHER",
        designation="Professor",
        is_active=True,
    )
    db.supervisors.append(sup)
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="FACULTY_RESEARCHER",
            supervisor_id=sup.id,
            public_slug="prof-vikram-sethi",
            is_public_visible=True,
            is_qualifications_public=True,
            academic_qualifications="Ph.D. (CS)",
        )
    )
    sc_prof = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        verified_scopus_id="57200077777",
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        is_public_enabled=True,
        total_publications=2,
        total_citations=50,
        h_index=4,
        metrics_entitlement_status=ScopusEntitlementStatus.AVAILABLE.value,
        citations_entitlement_status=ScopusEntitlementStatus.AVAILABLE.value,
        citation_count_by_year={"2023": 14, "2024": 29},
        sync_status=ScopusSyncStatus.SYNCED.value,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.scopus_profiles.append(sc_prof)
    pub = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-999999",
        title="Annual Citation Test Paper",
        publication_year=2024,
        cited_by_count=50,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.scopus_publications.append(pub)
    db.scopus_pub_links.append(
        AnveshanScopusPublicationLink(
            id=uuid.uuid4(),
            scopus_profile_id=sc_prof.id,
            publication_id=pub.id,
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )
    )

    client = _client_for(db)
    try:
        r_sup = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_sup.status_code == 200
        sup_data = r_sup.json()["data"]
        assert sup_data["annual_citations_available"] is True
        assert sup_data["yearly_trends"] == [
            {"year": 2023, "publications": 0, "citations": 14},
            {"year": 2024, "publications": 1, "citations": 29},
        ]

        r_res = client.get(f"{ANVESHAN_BASE}/public/researchers/{sup.id}")
        assert r_res.status_code == 200
        res_data = r_res.json()["data"]
        assert res_data["supervisor_id"] == str(sup.id)
        assert res_data["yearly_trends"] == [
            {"year": 2023, "publications": 0, "citations": 14},
            {"year": 2024, "publications": 1, "citations": 29},
        ]

        # When entitlement is restricted, annual citations must NOT be fabricated from paper cited_by_count (50)
        sc_prof.citations_entitlement_status = ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value
        r_sup_restricted = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_sup_restricted.status_code == 200
        sup_restricted = r_sup_restricted.json()["data"]
        assert sup_restricted["annual_citations_available"] is False
        assert sup_restricted["yearly_trends"] == [
            {"year": 2023, "publications": 0, "citations": None},
            {"year": 2024, "publications": 1, "citations": None},
        ]
    finally:
        app.dependency_overrides.clear()


def test_supervisor_cv_opt_in_manager_approval_revocation_and_replacement(tmp_path):
    from app.core.storage import LocalStorageProvider, storage_service
    from app.modules.anveshan.document_models import (
        AnveshanSupervisorDocument,
        AnveshanSupervisorDocumentVersion,
    )
    from app.modules.anveshan.profile_key_models import AnveshanSupervisorProfileKey
    from app.modules.anveshan.services.supervisor_profile_key_service import (
        SupervisorProfileKeyService,
    )

    class _CvFakeDb(_FakePublicRepoDb):
        def __init__(self):
            super().__init__()
            self.sup_docs: list = []
            self.sup_doc_vers: list = []
            self.profile_keys: list = []

        def _rows_for_table(self, table_name: str) -> list:
            extra = {
                "anveshan_supervisor_documents": self.sup_docs,
                "anveshan_supervisor_document_versions": self.sup_doc_vers,
                "anveshan_supervisor_profile_keys": self.profile_keys,
            }
            if table_name in extra:
                return extra[table_name]
            return super()._rows_for_table(table_name)

        def _list_for_obj(self, obj):
            for cls, store in [
                (AnveshanSupervisorDocument, self.sup_docs),
                (AnveshanSupervisorDocumentVersion, self.sup_doc_vers),
                (AnveshanSupervisorProfileKey, self.profile_keys),
            ]:
                if isinstance(obj, cls):
                    return store
            return super()._list_for_obj(obj)

    old_provider = storage_service._provider
    storage_service._provider = LocalStorageProvider(base_dir=str(tmp_path))

    db = _CvFakeDb()
    mgr_user, mgr_auth = _mgr_or_role_user(
        NivaranRole.MANAGER, "mgr-cv@csjmu.ac.in", "PhD", "Manager"
    )
    sa_user = _user(email="sa-cv@csjmu.ac.in", roles=["super_admin"], first_name="Super", last_name="Admin")
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Neha Kapoor",
        faculty_category="SUPERVISOR",
        employee_or_faculty_code="EMP-CV-1",
        is_active=True,
    )
    db.users.extend([mgr_user, sa_user])
    db.authorities.append(mgr_auth)
    db.supervisors.append(sup)
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SUPERVISOR",
            supervisor_id=sup.id,
            public_slug="dr-neha-kapoor",
            is_public_visible=True,
        )
    )
    db.commit()

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    client = TestClient(app)

    def _pdf(tag: str) -> bytes:
        return (
            f"%PDF-1.4\n% {tag}\n"
            "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            "2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
            "xref\n0 3\n0000000000 65535 f \n0000000009 00000 n \n"
            "trailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
        ).encode()

    try:
        # Generate Secret Key & verify editor session
        r_gen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=_auth_header(mgr_user),
        )
        assert r_gen.status_code in (200, 201)
        secret_key = r_gen.json()["data"]["secret_key"]
        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-CV-1", "secret_key": secret_key},
        )
        assert r_ver.status_code == 200
        csrf = r_ver.json()["data"]["csrf_token"]
        headers = {"X-Anveshan-Edit-Csrf": csrf}

        # 1. Upload CV v1 -> private by default, 404 publicly
        r_up1 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=headers,
            files={"file": ("cv_v1.pdf", _pdf("CV_V1"), "application/pdf")},
        )
        assert r_up1.status_code == 200
        ws1 = r_up1.json()["data"]
        assert ws1["cv_is_public_opted_in"] is False
        assert ws1["cv_is_publicly_accessible"] is False
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 404

        # 2. Supervisor opts in -> transitions UPLOADED -> SUBMITTED, still 404 until Manager approval
        r_opt = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/cv/visibility",
            headers=headers,
            json={"is_public_opted_in": True},
        )
        assert r_opt.status_code == 200
        ws_opt = r_opt.json()["data"]
        assert ws_opt["cv_is_public_opted_in"] is True
        assert ws_opt["cv_review_status"] == "SUBMITTED"
        assert ws_opt["cv_is_publicly_accessible"] is False
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 404

        v1_id = str(db.sup_docs[0].latest_version_id)

        # 3. super_admin cannot approve CV
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{v1_id}/approve",
                headers=_auth_header(sa_user),
                json={"comment": "Denied"},
            ).status_code
            == 403
        )

        # 4. Manager approves v1 -> public CV now accessible (200)
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{v1_id}/approve",
                headers=_auth_header(mgr_user),
                json={"comment": "Approved for public view"},
            ).status_code
            == 200
        )
        r_pub1 = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv")
        assert r_pub1.status_code == 200
        assert b"CV_V1" in r_pub1.content

        # 5. Supervisor withdraws opt-in -> immediately 404
        assert (
            client.patch(
                f"{ANVESHAN_BASE}/public/profile-editor/cv/visibility",
                headers=headers,
                json={"is_public_opted_in": False},
            ).status_code
            == 200
        )
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 404

        # Re-opt-in -> 200 again; disable master profile -> 404; re-enable -> 200
        client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/cv/visibility",
            headers=headers,
            json={"is_public_opted_in": True},
        )
        client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/public-settings",
            headers=_auth_header(mgr_user),
            json={"is_public_visible": False},
        )
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 404
        client.patch(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/public-settings",
            headers=_auth_header(mgr_user),
            json={"is_public_visible": True},
        )
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 200

        # 6. Replace CV with v2 -> v2 is UPLOADED (never inherits v1 approval; v2 is not served)
        r_up2 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=headers,
            files={"file": ("cv_v2.pdf", _pdf("CV_V2"), "application/pdf")},
        )
        assert r_up2.status_code == 200
        assert r_up2.json()["data"]["cv_review_status"] == "UPLOADED"
        assert b"CV_V2" not in client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").content

        # 7. Manager revokes v1 approval -> immediately 404
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{v1_id}/archive",
                headers=_auth_header(mgr_user),
                json={"reason": "Revoked by Manager"},
            ).status_code
            == 200
        )
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv").status_code == 404
    finally:
        storage_service._provider = old_provider
        app.dependency_overrides.clear()


def test_public_supervisor_and_scholar_supervision_roles_and_legacy_safety():
    db = _FakePublicRepoDb()
    sup_a = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Dual Role",
        designation="Professor",
        employee_or_faculty_code="EMP-ROLE-A",
        email="duala@uni.edu",
        is_active=True,
    )
    sup_b = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Primary Sup",
        designation="Associate Professor",
        employee_or_faculty_code="EMP-ROLE-B",
        email="primaryb@uni.edu",
        is_active=True,
    )
    db.supervisors.extend([sup_a, sup_b])

    def _make_cand(sup_id: uuid.UUID, name: str, area: str) -> PhdCandidate:
        return PhdCandidate(
            id=uuid.uuid4(),
            candidate_name=name,
            admission_batch="2024",
            admission_date=date(2024, 1, 10),
            workflow_stage="REGISTERED",
            registration_number=f"REG-{name.replace(' ', '-').upper()}",
            supervisor_id=sup_id,
            thesis_title=area,
            anveshan_research_area=area,
        )

    cand1 = _make_cand(sup_a.id, "Scholar One", "NLP")
    cand2 = _make_cand(sup_b.id, "Scholar Two", "Quantum")
    cand3 = _make_cand(sup_b.id, "Scholar Three", "Robotics")
    cand4 = _make_cand(sup_a.id, "Legacy Scholar Four", "Algebra")
    cand5 = _make_cand(sup_a.id, "Private Scholar Five", "Secret")
    db.candidates.extend([cand1, cand2, cand3, cand4, cand5])

    db.scholar_supervisions.extend(
        [
            AnveshanScholarSupervision(
                id=uuid.uuid4(),
                phd_candidate_id=cand1.id,
                supervisor_id=sup_a.id,
                supervision_role="SUPERVISOR",
                is_current=True,
                assigned_from=date(2024, 1, 10),
            ),
            AnveshanScholarSupervision(
                id=uuid.uuid4(),
                phd_candidate_id=cand2.id,
                supervisor_id=sup_b.id,
                supervision_role="SUPERVISOR",
                is_current=True,
                assigned_from=date(2024, 2, 1),
            ),
            AnveshanScholarSupervision(
                id=uuid.uuid4(),
                phd_candidate_id=cand2.id,
                supervisor_id=sup_a.id,
                supervision_role="CO_SUPERVISOR",
                is_current=True,
                assigned_from=date(2024, 3, 1),
            ),
            AnveshanScholarSupervision(
                id=uuid.uuid4(),
                phd_candidate_id=cand3.id,
                supervisor_id=sup_b.id,
                supervision_role="SUPERVISOR",
                is_current=True,
                assigned_from=date(2023, 1, 1),
            ),
            AnveshanScholarSupervision(
                id=uuid.uuid4(),
                phd_candidate_id=cand3.id,
                supervisor_id=sup_a.id,
                supervision_role="CO_SUPERVISOR",
                is_current=False,
                assigned_from=date(2022, 1, 1),
                ended_at=date(2023, 1, 1),
            ),
            AnveshanScholarSupervision(
                id=uuid.uuid4(),
                phd_candidate_id=cand5.id,
                supervisor_id=sup_a.id,
                supervision_role="SUPERVISOR",
                is_current=True,
                assigned_from=date(2024, 5, 1),
            ),
        ]
    )

    db.public_profiles.extend(
        [
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_a.id,
                public_slug="dr-dual-role",
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_b.id,
                public_slug="dr-primary-sup",
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SCHOLAR",
                phd_candidate_id=cand1.id,
                public_slug="scholar-one",
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SCHOLAR",
                phd_candidate_id=cand2.id,
                public_slug="scholar-two",
                is_public_visible=True,
                is_co_supervisor_public=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SCHOLAR",
                phd_candidate_id=cand3.id,
                public_slug="scholar-three",
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SCHOLAR",
                phd_candidate_id=cand4.id,
                public_slug="legacy-scholar-four",
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SCHOLAR",
                phd_candidate_id=cand5.id,
                public_slug="private-scholar-five",
                is_public_visible=False,
            ),
        ]
    )

    client = _client_for(db)
    try:
        r_sup = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}")
        assert r_sup.status_code == 200
        data = r_sup.json()["data"]

        by_name = {s["full_name"]: s for s in data["associated_scholars"]}
        assert "Private Scholar Five" not in by_name
        assert by_name["Scholar One"]["supervision_role"] == "SUPERVISOR"
        assert by_name["Scholar One"]["is_current"] is True
        assert by_name["Scholar Two"]["supervision_role"] == "CO_SUPERVISOR"
        assert by_name["Scholar Two"]["is_current"] is True
        assert by_name["Scholar Three"]["supervision_role"] == "CO_SUPERVISOR"
        assert by_name["Scholar Three"]["is_current"] is False
        assert by_name["Legacy Scholar Four"]["supervision_role"] is None
        assert by_name["Legacy Scholar Four"]["is_current"] is True

        # Scholar Two public profile reflects Primary Supervisor and Co-Supervisor accurately
        r_sch2 = client.get(f"{ANVESHAN_BASE}/public/scholars/{cand2.id}")
        assert r_sch2.status_code == 200
        sch2_data = r_sch2.json()["data"]
        assert sch2_data["supervisor_name"] == "Dr. Primary Sup"
        assert sch2_data["co_supervisor_name"] == "Dr. Dual Role"
    finally:
        app.dependency_overrides.clear()
