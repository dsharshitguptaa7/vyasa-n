"""
DB-free tests for ANVESHAN Public Repository Inline Search:
- Searches across Researchers, Supervisors, Research Scholars, Publications,
  Departments, Research Topics/Areas, and verified Scopus Author IDs.
- Excludes private profiles, unverified Scopus IDs, and private fields
  (mobile, email, DOB, roll numbers, employee codes).
- Supports year and scopus_verified_only filters.
"""
import uuid

from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusVerificationStatus,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from tests.test_anveshan_public_repository_db_free import _FakePublicRepoDb


def _seed_search_universe():
    db = _FakePublicRepoDb()
    subj_cs = Subject(id=uuid.uuid4(), name="Computer Science", is_active=True)
    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        name="AI & Data Science Centre",
        centre_type="UNIVERSITY_CENTRE",
        city_or_campus="Main Campus",
        is_active=True,
    )
    db.subjects.append(subj_cs)
    db.centres.append(rc)

    sup_pub = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Ananya Verma",
        faculty_category="SUPERVISOR",
        designation="Professor",
        subject_id=subj_cs.id,
        research_centre_id=rc.id,
        employee_or_faculty_code="SECRET-EMP-001",
        email="private.ananya@example.com",
        is_active=True,
    )
    sup_priv = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Hidden Private",
        faculty_category="SUPERVISOR",
        designation="Associate Professor",
        subject_id=subj_cs.id,
        research_centre_id=rc.id,
        employee_or_faculty_code="SECRET-EMP-999",
        is_active=True,
    )
    db.supervisors.extend([sup_pub, sup_priv])
    db.public_profiles.extend(
        [
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_pub.id,
                public_slug="dr-ananya-verma",
                research_interests="Federated Learning & Edge AI",
                is_interests_public=True,
                is_public_visible=True,
            ),
            AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type="SUPERVISOR",
                supervisor_id=sup_priv.id,
                public_slug="dr-hidden-private",
                is_public_visible=False,
            ),
        ]
    )

    sc_verified = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup_pub.id,
        verified_scopus_id="57200011223",
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        is_public_enabled=True,
    )
    sc_unverified = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup_priv.id,
        candidate_submitted_scopus_id="57200099999",
        verification_status=ScopusVerificationStatus.PENDING_VERIFICATION.value,
        is_public_enabled=False,
    )
    db.scopus_profiles.extend([sc_verified, sc_unverified])

    pub_2024 = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-85111111111",
        scopus_pub_id="85111111111",
        title="Privacy-Preserving Federated Learning",
        source_title="IEEE Transactions on Neural Networks",
        doi="10.1109/TNNLS.2024.001",
        publication_year=2024,
        cited_by_count=18,
        co_authors_json=[{"authname": "Verma A."}],
        data_source="SCOPUS",
    )
    db.scopus_publications.append(pub_2024)
    db.scopus_pub_links.append(
        AnveshanScopusPublicationLink(
            id=uuid.uuid4(),
            scopus_profile_id=sc_verified.id,
            publication_id=pub_2024.id,
            is_active=True,
        )
    )
    db.commit()
    return db


def test_public_repository_search_across_entities_and_privacy_exclusion():
    db = _seed_search_universe()

    # Search by topic / research interest
    topic_res = AnveshanPublicRepositoryService.get_public_repository(db, search="Federated Learning")
    assert [s.full_name for s in topic_res.supervisors] == ["Dr. Ananya Verma"]
    assert [p.title for p in topic_res.publications] == ["Privacy-Preserving Federated Learning"]

    # Search by verified Scopus Author ID
    scopus_res = AnveshanPublicRepositoryService.get_public_repository(db, search="57200011223")
    assert len(scopus_res.supervisors) == 1
    assert scopus_res.supervisors[0].verified_scopus_id == "57200011223"
    assert len(scopus_res.scopus_profiles) == 1

    # Search by DOI / Journal in publications
    doi_res = AnveshanPublicRepositoryService.get_public_repository(db, search="10.1109/TNNLS.2024.001")
    assert len(doi_res.publications) == 1

    # Private supervisor & unverified Scopus ID must NEVER appear
    priv_res = AnveshanPublicRepositoryService.get_public_repository(db, search="Hidden Private")
    assert priv_res.supervisors == []
    assert priv_res.scopus_profiles == []

    unver_res = AnveshanPublicRepositoryService.get_public_repository(db, search="57200099999")
    assert unver_res.supervisors == []
    assert unver_res.scopus_profiles == []

    # Verify private fields are absent from serialized public payload
    dumped = topic_res.model_dump_json()
    assert "SECRET-EMP-001" not in dumped
    assert "private.ananya@example.com" not in dumped

    # Publication year + scopus_verified_only filters
    yr_match = AnveshanPublicRepositoryService.get_public_repository(
        db, year=2024, scopus_verified_only=True
    )
    assert len(yr_match.publications) == 1
    yr_miss = AnveshanPublicRepositoryService.get_public_repository(
        db, year=2020, scopus_verified_only=True
    )
    assert yr_miss.publications == []
