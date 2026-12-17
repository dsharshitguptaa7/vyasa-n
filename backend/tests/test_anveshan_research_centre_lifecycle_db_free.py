"""
Database-Free Integration Tests for SHODHSETU Research Centre Deactivation & Deletion.

Uses an isolated in-memory SQLite database and FastAPI TestClient — zero network calls
and zero mutations to the development or production PostgreSQL database.
"""

import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_db
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.user import User
from app.modules.anveshan.services.public_repository_service import AnveshanPublicRepositoryService
from app.modules.sama_veda.phd.dependencies import PhdActorContext, require_phd_all_actors, require_phd_manager
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.enums import PhdResearchCentreType
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import PhdRegistryService


@pytest.fixture()
def sqlite_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _seed_user(db, email: str = "manager@csjmu.ac.in") -> User:
    u = User(
        id=uuid.uuid4(),
        email=email,
        first_name="Test",
        last_name="Manager",
        is_active=True,
        is_verified=True,
    )
    db.add(u)
    db.flush()
    return u


def _seed_centre(
    db,
    created_by: uuid.UUID,
    name: str = "School of Sciences",
    code: str = "SOS-01",
    is_active: bool = True,
) -> PhdResearchCentre:
    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        centre_code=code,
        name=name,
        centre_type=PhdResearchCentreType.UNIVERSITY_DEPARTMENT.value,
        city_or_campus="Main Campus",
        is_active=is_active,
        created_by_user_id=created_by,
    )
    db.add(rc)
    db.flush()
    return rc


def _seed_candidate(
    db,
    created_by: uuid.UUID,
    centre: PhdResearchCentre,
    case_code: str = "CASE-2026-001",
    reg_no: str = "REG-2026-001",
) -> PhdCandidate:
    cand = PhdCandidate(
        id=uuid.uuid4(),
        case_code=case_code,
        registration_number=reg_no,
        candidate_name="Scholar One",
        candidate_email=f"{reg_no.lower()}@csjmu.ac.in",
        subject_id=uuid.uuid4(),
        subject_name_snapshot="Physics",
        research_centre_id=centre.id,
        research_centre_name_snapshot=centre.name,
        supervisor_name_snapshot="Dr. A. Sharma",
        admission_batch="2026",
        created_by_user_id=created_by,
    )
    db.add(cand)
    return cand


def _make_manager_actor(user: User) -> PhdActorContext:
    return PhdActorContext(
        user=user,
        user_id=user.id,
        actor_role="MANAGER",
        authority=None,
        authority_id=None,
        display_name="PhD Manager",
    )


def _make_non_manager_actor(user: User) -> PhdActorContext:
    return PhdActorContext(
        user=user,
        user_id=user.id,
        actor_role="ASSISTANT_DEAN",
        authority=None,
        authority_id=None,
        display_name="Assistant Dean",
    )


def test_deactivate_and_reactivate_preserves_relationships(sqlite_session):
    mgr = _seed_user(sqlite_session)
    rc = _seed_centre(sqlite_session, mgr.id, name="Dept of Physics", code="PHY-01")
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. A. Sharma",
        research_centre_id=rc.id,
        is_active=True,
        created_by_user_id=mgr.id,
    )
    sqlite_session.add(sup)
    cand = _seed_candidate(sqlite_session, mgr.id, rc)
    applicant_user = _seed_user(sqlite_session, email="app1@csjmu.ac.in")
    prof = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=applicant_user.id,
        phd_registration_number="PHD-2026-001",
        university_roll_number="ROLL-001",
        research_centre_id=rc.id,
    )
    sqlite_session.add(prof)
    sqlite_session.commit()

    actor = _make_manager_actor(mgr)
    app.dependency_overrides[get_db] = lambda: sqlite_session
    app.dependency_overrides[require_phd_manager] = lambda: actor
    app.dependency_overrides[require_phd_all_actors] = lambda: actor

    try:
        client = TestClient(app)

        # 1. Deactivate
        res = client.patch(f"/api/modules/anveshan/research-centres/{rc.id}/status", json={"is_active": False})
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["is_active"] is False
        assert data["supervisor_count"] == 1
        assert data["active_supervisor_count"] == 1
        assert data["candidate_count"] == 1
        assert data["applicant_profile_count"] == 1

        # Verify relationships preserved
        sqlite_session.refresh(sup)
        sqlite_session.refresh(cand)
        sqlite_session.refresh(prof)
        assert sup.research_centre_id == rc.id
        assert cand.research_centre_id == rc.id
        assert prof.research_centre_id == rc.id

        # Verify linked supervisor continues displaying centre name
        sup_out = PhdRegistryService.serialize_supervisors(sqlite_session, [sup])[0]
        assert sup_out.research_centre_name == "Dept of Physics"

        # Verify audit log created
        audit = sqlite_session.scalar(
            select(AuditLog).where(AuditLog.action == "RESEARCH_CENTRE_DEACTIVATED", AuditLog.entity_id == str(rc.id))
        )
        assert audit is not None

        # 2. Reactivate
        res_act = client.patch(f"/api/modules/anveshan/research-centres/{rc.id}/status", json={"is_active": True})
        assert res_act.status_code == 200
        assert res_act.json()["data"]["is_active"] is True
        audit_act = sqlite_session.scalar(
            select(AuditLog).where(AuditLog.action == "RESEARCH_CENTRE_ACTIVATED", AuditLog.entity_id == str(rc.id))
        )
        assert audit_act is not None
    finally:
        app.dependency_overrides.clear()


def test_unauthorized_user_cannot_deactivate_or_delete(sqlite_session):
    mgr = _seed_user(sqlite_session)
    rc = _seed_centre(sqlite_session, mgr.id)
    non_mgr_user = _seed_user(sqlite_session, email="assistant@csjmu.ac.in")
    sqlite_session.commit()

    app.dependency_overrides[get_db] = lambda: sqlite_session
    try:
        client = TestClient(app)
        # Unauthenticated
        assert client.patch(f"/api/modules/anveshan/research-centres/{rc.id}/status", json={"is_active": False}).status_code == 401
        assert client.delete(f"/api/modules/anveshan/research-centres/{rc.id}").status_code == 401

        # Authenticated non-manager (Assistant Dean)
        non_mgr = _make_non_manager_actor(non_mgr_user)
        app.dependency_overrides[require_phd_all_actors] = lambda: non_mgr
        assert client.patch(f"/api/modules/anveshan/research-centres/{rc.id}/status", json={"is_active": False}).status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_deletion_blocked_for_supervisor_candidate_and_applicant_references(sqlite_session):
    mgr = _seed_user(sqlite_session)
    rc_sup = _seed_centre(sqlite_session, mgr.id, name="Centre Sup", code="CS-1")
    rc_cand = _seed_centre(sqlite_session, mgr.id, name="Centre Cand", code="CC-1")
    rc_app = _seed_centre(sqlite_session, mgr.id, name="Centre App", code="CA-1")

    sqlite_session.add(
        PhdSupervisor(
            id=uuid.uuid4(),
            full_name="Dr. Linked",
            research_centre_id=rc_sup.id,
            is_active=True,
            created_by_user_id=mgr.id,
        )
    )
    _seed_candidate(sqlite_session, mgr.id, rc_cand, case_code="CASE-CAND-1", reg_no="REG-CAND-1")
    u_app = _seed_user(sqlite_session, email="app_linked@csjmu.ac.in")
    sqlite_session.add(
        ApplicantProfile(
            id=uuid.uuid4(),
            user_id=u_app.id,
            phd_registration_number="PHD-APP-1",
            university_roll_number="ROLL-APP-1",
            research_centre_id=rc_app.id,
        )
    )
    sqlite_session.commit()

    actor = _make_manager_actor(mgr)
    app.dependency_overrides[get_db] = lambda: sqlite_session
    app.dependency_overrides[require_phd_manager] = lambda: actor
    try:
        client = TestClient(app)

        for rc, expected_text in [
            (rc_sup, "supervisor"),
            (rc_cand, "PhD candidate"),
            (rc_app, "applicant profile"),
        ]:
            res = client.delete(f"/api/modules/anveshan/research-centres/{rc.id}")
            assert res.status_code == 409
            assert expected_text in res.text
            assert "Deactivate" in res.text
            assert sqlite_session.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == rc.id)) is not None
    finally:
        app.dependency_overrides.clear()


def test_unreferenced_centre_permanently_deleted(sqlite_session):
    mgr = _seed_user(sqlite_session)
    rc = _seed_centre(sqlite_session, mgr.id, name="Empty Centre", code="EMP-01")
    sqlite_session.commit()

    actor = _make_manager_actor(mgr)
    app.dependency_overrides[get_db] = lambda: sqlite_session
    app.dependency_overrides[require_phd_manager] = lambda: actor
    try:
        client = TestClient(app)
        res = client.delete(f"/api/modules/anveshan/research-centres/{rc.id}")
        assert res.status_code == 200
        assert res.json()["data"]["deleted"] is True
        assert sqlite_session.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == rc.id)) is None
    finally:
        app.dependency_overrides.clear()


def test_concurrent_reference_creation_integrity_error_aborts_deletion(sqlite_session):
    mgr = _seed_user(sqlite_session)
    rc = _seed_centre(sqlite_session, mgr.id, name="Race Centre", code="RACE-01")
    sqlite_session.commit()

    actor = _make_manager_actor(mgr)
    app.dependency_overrides[get_db] = lambda: sqlite_session
    app.dependency_overrides[require_phd_manager] = lambda: actor
    try:
        client = TestClient(app)
        with patch.object(sqlite_session, "commit", side_effect=IntegrityError("stmt", "params", "orig")):
            res = client.delete(f"/api/modules/anveshan/research-centres/{rc.id}")
        assert res.status_code == 409
        assert "Deactivate" in res.text
    finally:
        app.dependency_overrides.clear()


def test_inactive_centre_excluded_from_selection_and_public_directory(sqlite_session):
    mgr = _seed_user(sqlite_session)
    active_rc = _seed_centre(sqlite_session, mgr.id, name="Active Centre", code="ACT-01", is_active=True)
    inactive_rc = _seed_centre(sqlite_session, mgr.id, name="Inactive Centre", code="INACT-01", is_active=False)
    sqlite_session.commit()

    actor = _make_manager_actor(mgr)
    app.dependency_overrides[get_db] = lambda: sqlite_session
    app.dependency_overrides[require_phd_manager] = lambda: actor
    app.dependency_overrides[require_phd_all_actors] = lambda: actor
    try:
        client = TestClient(app)

        # active_only=True excludes inactive centre
        res = client.get("/api/modules/anveshan/research-centres?active_only=true")
        assert res.status_code == 200
        ids = [item["id"] for item in res.json()["data"]["items"]]
        assert str(active_rc.id) in ids
        assert str(inactive_rc.id) not in ids

        # Creating a supervisor in an inactive centre is rejected
        sup_res = client.post(
            "/api/modules/anveshan/supervisors",
            json={
                "full_name": "Dr. New Sup",
                "research_centre_id": str(inactive_rc.id),
            },
        )
        assert sup_res.status_code == 422
        assert "inactive" in sup_res.text.lower()

        # Public directory excludes inactive centres
        public_centres = AnveshanPublicRepositoryService.list_public_centres(sqlite_session)
        public_ids = [str(c.id) for c in public_centres]
        assert str(active_rc.id) in public_ids
        assert str(inactive_rc.id) not in public_ids
    finally:
        app.dependency_overrides.clear()
