"""
Regression test suite for ANVESHAN Scholar Creation + Scopus Linking Defect:
- POST /api/modules/anveshan/scholars previously crashed with
  AttributeError: type object 'AnveshanScopusService' has no attribute 'manager_link_or_verify'
- Verifies all 7 required scenarios using the canonical AnveshanScopusService workflow.
"""
from datetime import date
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    ScopusVerificationStatus,
)
from app.modules.anveshan.services.scopus_client import (
    ScopusAuthorLookupResult,
    ScopusCitationOverviewResult,
    ScopusClientError,
    ScopusNotFoundError,
    ScopusPublicationPayload,
    ScopusPublicationsFetchResult,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from tests.test_anveshan_centralized_repository_db_free import _FakeCentralRepoDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"


class _TrackingFakeDb(_FakeCentralRepoDb):
    def __init__(self):
        super().__init__()
        self.commit_count = 0
        self.rollback_count = 0

    def add(self, obj):
        if isinstance(obj, AnveshanScopusProfile):
            if getattr(obj, "metrics_entitlement_status", None) is None:
                obj.metrics_entitlement_status = "UNKNOWN"
            if getattr(obj, "citations_entitlement_status", None) is None:
                obj.citations_entitlement_status = "UNKNOWN"
            if getattr(obj, "sync_status", None) is None:
                obj.sync_status = "NEVER_SYNCED"
        return super().add(obj)

    def commit(self):
        self.commit_count += 1
        return super().commit()

    def rollback(self):
        self.rollback_count += 1
        return super().rollback()


def _client_for(db: _TrackingFakeDb) -> TestClient:
    def _override_db():
        try:
            yield db
        except Exception:
            db.rollback()
            raise

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def _seed_base(db: _TrackingFakeDb):
    mgr = _user(email="mgr.scopus@csjmu.ac.in", roles=["manager"])
    db.users.append(mgr)
    db.authorities.append(_authority(mgr, NivaranRole.MANAGER))

    subj = Subject(
        id=uuid.uuid4(),
        name="Computer Science",
        code="CSE-1",
        is_active=True,
    )
    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        name="School of Engineering",
        is_active=True,
    )
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Supervisor One",
        faculty_category="SUPERVISOR",
        email="sup.one@csjmu.ac.in",
        subject_id=subj.id,
        research_centre_id=rc.id,
        is_active=True,
        created_by_user_id=mgr.id,
    )
    db.subjects.append(subj)
    db.centres.append(rc)
    db.supervisors.append(sup)
    return mgr, subj, rc, sup


def _mock_lookup(author_id: str = "57194700845", name: str = "Aarav Scholar") -> ScopusAuthorLookupResult:
    return ScopusAuthorLookupResult(
        scopus_author_id=author_id,
        full_name=name,
        affiliation_name="CSJMU Kanpur",
        subject_areas=["Computer Science"],
        profile_url=f"https://www.scopus.com/authid/detail.uri?authorId={author_id}",
        orcid="0000-0001-2345-6789",
        total_publications=2,
        total_citations=15,
        h_index=2,
    )


def _mock_pubs() -> ScopusPublicationsFetchResult:
    pub = ScopusPublicationPayload(
        scopus_eid="2-s2.0-85100000001",
        scopus_pub_id="85100000001",
        doi="10.1000/test.doi.1",
        title="Graph Neural Networks for Academic Graphs",
        source_title="IEEE Access",
        issn="2169-3536",
        publication_date="2025-01-15",
        publication_year=2025,
        document_type="Article",
        cited_by_count=10,
        co_authors=[{"name": "Dr. Supervisor One"}],
        scopus_link_url="https://www.scopus.com/record/display.uri?eid=2-s2.0-85100000001",
        open_access_flag=True,
    )
    return ScopusPublicationsFetchResult(
        publications=[pub, pub],  # intentional duplicate EID
        api_requests_made=1,
        retries_attempted=0,
    )


def test_1_create_scholar_without_scopus_author_id():
    db = _TrackingFakeDb()
    mgr, subj, rc, sup = _seed_base(db)
    client = _client_for(db)
    try:
        res = client.post(
            f"{ANVESHAN_BASE}/scholars",
            json={
                "full_name": "Neha Verma",
                "registration_number": "PHD-2026-001",
                "email": "neha.verma@csjmu.ac.in",
                "subject_id": str(subj.id),
                "research_centre_id": str(rc.id),
                "supervisor_id": str(sup.id),
                "research_title": "Quantum Machine Learning",
                "research_status": "IN_PROGRESS",
            },
            headers=_auth_header(mgr),
        )
        assert res.status_code == 201, res.text
        data = res.json()["data"]
        assert data["scholar_name"] == "Neha Verma"
        assert len(db.scopus_profiles) == 0
        assert db.commit_count == 1
    finally:
        app.dependency_overrides.clear()


def test_2_3_6_create_scholar_with_valid_scopus_verify_and_dedup_publications():
    db = _TrackingFakeDb()
    mgr, subj, rc, sup = _seed_base(db)
    client = _client_for(db)
    try:
        with patch(
            "app.modules.anveshan.services.scopus_service.ElsevierScopusClient"
        ) as mock_cls, patch(
            "app.modules.anveshan.services.scopus_client.ElsevierScopusClient",
            new=mock_cls,
        ):
            inst = mock_cls.return_value
            inst.is_configured = True
            inst.fetch_author_profile.return_value = _mock_lookup("57194700845", "Aarav Scholar")
            inst.search_author_publications.return_value = _mock_pubs()
            inst.fetch_citation_overview.return_value = ScopusCitationOverviewResult(
                yearly_citations={"2025": 10}
            )

            res = client.post(
                f"{ANVESHAN_BASE}/scholars",
                json={
                    "full_name": "Aarav Scholar",
                    "registration_number": "PHD-2026-002",
                    "email": "aarav.scholar@csjmu.ac.in",
                    "subject_id": str(subj.id),
                    "research_centre_id": str(rc.id),
                    "supervisor_id": str(sup.id),
                    "research_title": "Academic Knowledge Graphs",
                    "research_status": "IN_PROGRESS",
                    "scopus_author_id": "57194700845",
                    "verify_scopus_immediately": True,
                    "is_public_enabled": True,
                },
                headers=_auth_header(mgr),
            )

        assert res.status_code == 201, res.text
        data = res.json()["data"]
        assert data["scopus_verification_status"] == "VERIFIED"
        assert len(db.scopus_profiles) == 1
        assert db.scopus_profiles[0].verified_scopus_id == "57194700845"
        assert db.scopus_profiles[0].is_public_enabled is True
        # Duplicate EID in publications list must deduplicate to 1 publication record
        assert len(db.scopus_publications) == 1
        assert len(db.scopus_pub_links) == 1
        assert any(h.action_type == "VERIFIED" for h in db.scopus_link_history)
    finally:
        app.dependency_overrides.clear()


def test_4_7_invalid_or_unavailable_scopus_author_and_rollback():
    db = _TrackingFakeDb()
    mgr, subj, rc, sup = _seed_base(db)
    client = _client_for(db)
    try:
        # 4a. Non-existent Scopus author -> 404 and NO commit (atomic rollback)
        with patch(
            "app.modules.anveshan.services.scopus_service.ElsevierScopusClient"
        ) as mock_cls:
            inst = mock_cls.return_value
            inst.is_configured = True
            inst.fetch_author_profile.side_effect = ScopusNotFoundError(
                "Scopus Author ID not found."
            )
            res_404 = client.post(
                f"{ANVESHAN_BASE}/scholars",
                json={
                    "full_name": "Missing Author Scholar",
                    "registration_number": "PHD-2026-003",
                    "email": "missing@csjmu.ac.in",
                    "subject_id": str(subj.id),
                    "research_centre_id": str(rc.id),
                    "supervisor_id": str(sup.id),
                    "research_status": "IN_PROGRESS",
                    "scopus_author_id": "99999999999",
                    "verify_scopus_immediately": True,
                },
                headers=_auth_header(mgr),
            )
        assert res_404.status_code == 404
        assert db.commit_count == 0
        assert db.rollback_count >= 1

        # 4b. Elsevier API failure -> Scholar created, but Scopus stays PENDING_VERIFICATION (never auto-verified)
        db.commit_count = 0
        db.rollback_count = 0
        with patch(
            "app.modules.anveshan.services.scopus_service.ElsevierScopusClient"
        ) as mock_cls:
            inst = mock_cls.return_value
            inst.is_configured = True
            inst.fetch_author_profile.side_effect = ScopusClientError(
                "Upstream unavailable", code="SCOPUS_UPSTREAM_ERROR", http_status=503
            )
            res_pending = client.post(
                f"{ANVESHAN_BASE}/scholars",
                json={
                    "full_name": "API Down Scholar",
                    "registration_number": "PHD-2026-004",
                    "email": "apidown@csjmu.ac.in",
                    "subject_id": str(subj.id),
                    "research_centre_id": str(rc.id),
                    "supervisor_id": str(sup.id),
                    "research_status": "IN_PROGRESS",
                    "scopus_author_id": "57194700846",
                    "verify_scopus_immediately": True,
                    "is_public_enabled": True,
                },
                headers=_auth_header(mgr),
            )
        assert res_pending.status_code == 201, res_pending.text
        assert res_pending.json()["data"]["scopus_verification_status"] == "PENDING_VERIFICATION"
        assert db.scopus_profiles[-1].is_public_enabled is False
    finally:
        app.dependency_overrides.clear()


def test_5_7_existing_scopus_profile_conflict_and_shared_identity():
    db = _TrackingFakeDb()
    mgr, subj, rc, sup = _seed_base(db)
    # Existing verified Scopus profile belonging to Supervisor (email sup.one@csjmu.ac.in)
    existing_prof = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        verified_scopus_id="57194700999",
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        is_public_enabled=True,
        metrics_entitlement_status="UNKNOWN",
        citations_entitlement_status="UNKNOWN",
        sync_status="NEVER_SYNCED",
    )
    db.scopus_profiles.append(existing_prof)
    client = _client_for(db)
    try:
        with patch(
            "app.modules.anveshan.services.scopus_service.ElsevierScopusClient"
        ) as mock_cls:
            mock_cls.return_value.is_configured = False

            # 5a. Different person trying to claim already-verified Scopus ID -> 409 & zero commits
            res_conflict = client.post(
                f"{ANVESHAN_BASE}/scholars",
                json={
                    "full_name": "Different Scholar",
                    "registration_number": "PHD-2026-005",
                    "email": "other.person@csjmu.ac.in",
                    "subject_id": str(subj.id),
                    "research_centre_id": str(rc.id),
                    "supervisor_id": str(sup.id),
                    "research_status": "IN_PROGRESS",
                    "scopus_author_id": "57194700999",
                    "verify_scopus_immediately": True,
                },
                headers=_auth_header(mgr),
            )
            assert res_conflict.status_code == 409
            assert "SCOPUS_DUPLICATE_AUTHOR_ID" in res_conflict.text
            assert db.commit_count == 0
            assert db.rollback_count >= 1

            # 5b. Same person (matching email) links to the existing shared Scopus profile
            res_shared = client.post(
                f"{ANVESHAN_BASE}/scholars",
                json={
                    "full_name": "Dr. Supervisor One",
                    "registration_number": "PHD-2026-006",
                    "email": "sup.one@csjmu.ac.in",
                    "subject_id": str(subj.id),
                    "research_centre_id": str(rc.id),
                    "supervisor_id": str(sup.id),
                    "research_status": "IN_PROGRESS",
                    "scopus_author_id": "57194700999",
                    "verify_scopus_immediately": True,
                    "is_public_enabled": True,
                },
                headers=_auth_header(mgr),
            )
            assert res_shared.status_code == 201, res_shared.text
            assert len(db.scopus_profiles) == 1
            assert existing_prof.applicant_profile_id is not None
            assert any(h.action_type == "SHARED_DIRECTORY_LINKED" for h in db.scopus_link_history)
    finally:
        app.dependency_overrides.clear()
