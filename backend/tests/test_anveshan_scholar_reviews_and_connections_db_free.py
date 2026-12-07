"""
Database-free test suite for Stage B:
- Migration 8b29c54e1058 head, down_revision, and DDL for all 3 new tables
- Supervisor Scholar Reviews CRUD (WRITTEN & VIDEO), ownership (IDOR), YouTube validation
- Scholar Consent workflow (request, approve, decline, withdraw, audit preservation, publication gating)
- Public Read-Only Reviews endpoint (published + approved only, no private scholar data)
- Supervisor Connection Requests (create, duplicate pending 409, existing supervision 409, accept/decline, notifications)
"""
from datetime import date, datetime, timezone
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.notification import Notification
from app.models.role import Role
from app.models.user import User
from app.modules.anveshan.models import AnveshanPublicProfile, AnveshanScholarSupervision
from app.modules.anveshan.scholar_review_models import (
    AnveshanScholarReviewConsentAudit,
    AnveshanSupervisorConnectionRequest,
    AnveshanSupervisorScholarReview,
)
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from tests.test_anveshan_extended_profile_editor_db_free import _FakeExtendedEditorDb

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeScholarReviewDb(_FakeExtendedEditorDb):
    def __init__(self):
        super().__init__()
        self.scholar_reviews: list[AnveshanSupervisorScholarReview] = []
        self.consent_audits: list[AnveshanScholarReviewConsentAudit] = []
        self.connection_requests: list[AnveshanSupervisorConnectionRequest] = []
        self.notifications: list[Notification] = []
        self.applicant_profiles: list[ApplicantProfile] = []
        self.supervisions: list[AnveshanScholarSupervision] = []

    def add(self, obj):
        if isinstance(obj, AnveshanSupervisorScholarReview):
            if obj.id is None:
                obj.id = uuid.uuid4()
            now = datetime.now(timezone.utc)
            if obj.created_at is None:
                obj.created_at = now
            if obj.updated_at is None:
                obj.updated_at = now
            if obj not in self.scholar_reviews:
                self.scholar_reviews.append(obj)
            return
        if isinstance(obj, AnveshanScholarReviewConsentAudit):
            if obj.id is None:
                obj.id = uuid.uuid4()
            if obj.created_at is None:
                obj.created_at = datetime.now(timezone.utc)
            if obj not in self.consent_audits:
                self.consent_audits.append(obj)
            return
        if isinstance(obj, AnveshanSupervisorConnectionRequest):
            if obj.id is None:
                obj.id = uuid.uuid4()
            now = datetime.now(timezone.utc)
            if obj.created_at is None:
                obj.created_at = now
            if obj.updated_at is None:
                obj.updated_at = now
            if obj not in self.connection_requests:
                self.connection_requests.append(obj)
            return
        if isinstance(obj, Notification):
            if obj.id is None:
                obj.id = uuid.uuid4()
            if obj not in self.notifications:
                self.notifications.append(obj)
            return
        if isinstance(obj, ApplicantProfile):
            if obj not in self.applicant_profiles:
                self.applicant_profiles.append(obj)
            return
        if isinstance(obj, AnveshanScholarSupervision):
            if obj not in self.supervisions:
                self.supervisions.append(obj)
            return
        super().add(obj)

    def delete(self, obj):
        if isinstance(obj, AnveshanSupervisorScholarReview):
            if obj in self.scholar_reviews:
                self.scholar_reviews.remove(obj)
            self.consent_audits = [a for a in self.consent_audits if a.review_id != obj.id]
            return
        super().delete(obj)

    def _rows_for_table(self, table_name: str) -> list:
        mapping = {
            "anveshan_supervisor_scholar_reviews": self.scholar_reviews,
            "anveshan_scholar_review_consent_audits": self.consent_audits,
            "anveshan_supervisor_connection_requests": self.connection_requests,
            "notifications": self.notifications,
            "applicant_profiles": self.applicant_profiles,
            "anveshan_scholar_supervisions": self.supervisions,
        }
        if table_name in mapping:
            return mapping[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update({
            "anveshan_supervisor_scholar_reviews": self.scholar_reviews,
            "anveshan_scholar_review_consent_audits": self.consent_audits,
            "anveshan_supervisor_connection_requests": self.connection_requests,
            "notifications": self.notifications,
            "applicant_profiles": self.applicant_profiles,
            "anveshan_scholar_supervisions": self.supervisions,
        })
        return m

    def _list_for_obj(self, obj) -> list:
        cls_map = {
            AnveshanSupervisorScholarReview: self.scholar_reviews,
            AnveshanScholarReviewConsentAudit: self.consent_audits,
            AnveshanSupervisorConnectionRequest: self.connection_requests,
            Notification: self.notifications,
            ApplicantProfile: self.applicant_profiles,
            AnveshanScholarSupervision: self.supervisions,
        }
        if type(obj) in cls_map:
            return cls_map[type(obj)]
        return super()._list_for_obj(obj)

    def commit(self):
        now = datetime.now(timezone.utc)
        for r in self.scholar_reviews:
            r.updated_at = now
        for c in self.connection_requests:
            c.updated_at = now
        super().commit()


def _client_for(db):
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[core_get_db] = lambda: db
    return TestClient(app)


def _make_user(db: _FakeScholarReviewDb, *, email: str, first: str, last: str, role_name: str) -> tuple[User, dict[str, str]]:
    role = Role(id=uuid.uuid4(), name=role_name, description=role_name)
    user = User(
        id=uuid.uuid4(),
        email=email,
        login_id=email,
        first_name=first,
        last_name=last,
        password_hash="x",
        is_active=True,
        is_verified=True,
        must_change_password=False,
        token_version=1,
        roles=[role],
    )
    db.users.append(user)
    token = create_access_token({"sub": str(user.id), "token_version": 1})
    return user, {"Authorization": f"Bearer {token}"}


def _seed_stage_b_context(db: _FakeScholarReviewDb):
    sup_user, sup_headers = _make_user(
        db, email="sup1@csjmu.ac.in", first="Dr. Rajesh", last="Verma", role_name="supervisor"
    )
    sup2_user, sup2_headers = _make_user(
        db, email="sup2@csjmu.ac.in", first="Dr. Meera", last="Nair", role_name="supervisor"
    )
    scholar_user, scholar_headers = _make_user(
        db, email="scholar1@csjmu.ac.in", first="Ananya", last="Sharma", role_name="applicant"
    )
    other_scholar_user, other_scholar_headers = _make_user(
        db, email="scholar2@csjmu.ac.in", first="Rohan", last="Gupta", role_name="applicant"
    )
    prospective_user, prospective_headers = _make_user(
        db, email="prospective@csjmu.ac.in", first="Kavya", last="Patel", role_name="applicant"
    )

    sup1 = PhdSupervisor(
        id=uuid.uuid4(),
        user_id=sup_user.id,
        faculty_category="SUPERVISOR",
        full_name="Dr. Rajesh Verma",
        designation="Professor",
        employee_or_faculty_code="EMP-1001",
        is_active=True,
    )
    sup2 = PhdSupervisor(
        id=uuid.uuid4(),
        user_id=sup2_user.id,
        faculty_category="SUPERVISOR",
        full_name="Dr. Meera Nair",
        designation="Associate Professor",
        employee_or_faculty_code="EMP-1002",
        is_active=True,
    )
    db.supervisors.extend([sup1, sup2])

    pub1 = AnveshanPublicProfile(
        id=uuid.uuid4(),
        target_type="SUPERVISOR",
        supervisor_id=sup1.id,
        public_slug="dr-rajesh-verma",
        is_public_visible=True,
    )
    db.public_profiles.append(pub1)

    ap1 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=scholar_user.id,
        phd_registration_number="PHD-2024-001",
        department="Computer Science",
    )
    ap2 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=other_scholar_user.id,
        phd_registration_number="PHD-2024-002",
        department="Mathematics",
    )
    ap_prosp = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=prospective_user.id,
        phd_registration_number="PHD-2025-009",
        department="Computer Science",
    )
    db.applicant_profiles.extend([ap1, ap2, ap_prosp])

    # Verified supervision linking scholar1 (ap1) -> sup1
    supv1 = AnveshanScholarSupervision(
        id=uuid.uuid4(),
        applicant_profile_id=ap1.id,
        supervisor_id=sup1.id,
        supervision_role="SUPERVISOR",
        is_current=True,
        assigned_from=date(2024, 1, 15),
    )
    db.supervisions.append(supv1)

    return {
        "sup1": sup1,
        "sup2": sup2,
        "sup1_headers": sup_headers,
        "sup2_headers": sup2_headers,
        "scholar1_ap": ap1,
        "scholar1_headers": scholar_headers,
        "scholar2_ap": ap2,
        "scholar2_headers": other_scholar_headers,
        "prospective_headers": prospective_headers,
        "prospective_user": prospective_user,
        "sup1_user": sup_user,
        "scholar1_user": scholar_user,
    }


def test_migration_8b29c54e1058_head_and_ddl():
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    assert "8b29c54e1058" in script.get_heads()
    rev = script.get_revision("8b29c54e1058")
    assert rev is not None
    assert rev.down_revision == "8b29c54e1057"

    for model_cls, table_name in [
        (AnveshanSupervisorScholarReview, "anveshan_supervisor_scholar_reviews"),
        (AnveshanScholarReviewConsentAudit, "anveshan_scholar_review_consent_audits"),
        (AnveshanSupervisorConnectionRequest, "anveshan_supervisor_connection_requests"),
    ]:
        ddl = str(CreateTable(model_cls.__table__).compile(dialect=postgresql.dialect()))
        assert table_name in ddl


def test_scholar_review_crud_validation_idor_and_consent_lifecycle():
    db = _FakeScholarReviewDb()
    ctx = _seed_stage_b_context(db)
    client = _client_for(db)
    sup1 = ctx["sup1"]

    # Non-supervisor cannot access supervisor review endpoints
    r_forbidden = client.get(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews",
        headers=ctx["scholar1_headers"],
    )
    assert r_forbidden.status_code == 403

    # Invalid review type rejected
    r_bad_type = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews",
        headers=ctx["sup1_headers"],
        json={"review_type": "AUDIO", "title": "Bad", "content": "At least ten chars"},
    )
    assert r_bad_type.status_code == 422

    # Invalid YouTube URL rejected
    r_bad_yt = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews",
        headers=ctx["sup1_headers"],
        json={
            "review_type": "VIDEO",
            "title": "Bad Video",
            "youtube_url": "https://evil.example.com/watch?v=dQw4w9WgXcQ",
        },
    )
    assert r_bad_yt.status_code == 422

    # Create WRITTEN review associated with verified scholar1
    r_create_written = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews",
        headers=ctx["sup1_headers"],
        json={
            "review_type": "WRITTEN",
            "title": "Outstanding Doctoral Guidance",
            "content": "Dr. Verma provided structured weekly research reviews and strong methodological mentoring.",
            "scholar_applicant_profile_id": str(ctx["scholar1_ap"].id),
        },
    )
    assert r_create_written.status_code == 201
    written = r_create_written.json()["data"]
    written_id = written["id"]
    assert written["consent_status"] == "NOT_REQUESTED"
    assert written["visibility_status"] == "DRAFT"
    assert written["scholar_verified_association"] is True
    assert written["scholar_display_name"] == "Ananya Sharma"

    # Create VIDEO testimonial with youtu.be link -> normalized
    r_create_video = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews",
        headers=ctx["sup1_headers"],
        json={
            "review_type": "VIDEO",
            "title": "PhD Journey Video Reflection",
            "content": "Reflections on thesis completion.",
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "scholar_applicant_profile_id": str(ctx["scholar1_ap"].id),
        },
    )
    assert r_create_video.status_code == 201
    video = r_create_video.json()["data"]
    assert video["youtube_url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert video["youtube_video_id"] == "dQw4w9WgXcQ"

    # Cross-supervisor IDOR denied
    r_idor_patch = client.patch(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{written_id}",
        headers=ctx["sup2_headers"],
        json={"title": "Tampered"},
    )
    assert r_idor_patch.status_code == 403

    r_idor_del = client.delete(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{written_id}",
        headers=ctx["sup2_headers"],
    )
    assert r_idor_del.status_code == 403

    # Cannot publish before scholar consent approval
    r_pub_blocked = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{written_id}/publish",
        headers=ctx["sup1_headers"],
    )
    assert r_pub_blocked.status_code == 400

    # Request scholar consent -> creates audit + notification for scholar1
    r_req_consent = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{written_id}/request-consent",
        headers=ctx["sup1_headers"],
    )
    assert r_req_consent.status_code == 200
    assert r_req_consent.json()["data"]["consent_status"] == "PENDING"
    assert any(
        n.user_id == ctx["scholar1_user"].id and n.event_type == "shodhsetu.scholar_review.consent_requested"
        for n in db.notifications
    )

    # Unauthorized scholar (scholar2) cannot approve scholar1's consent
    r_unauth_approve = client.post(
        f"{ANVESHAN_BASE}/scholar/review-consents/{written_id}/approve",
        headers=ctx["scholar2_headers"],
    )
    assert r_unauth_approve.status_code == 403

    # Still blocked from publishing while consent is PENDING
    r_pub_pending = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{written_id}/publish",
        headers=ctx["sup1_headers"],
    )
    assert r_pub_pending.status_code == 400

    # Correct scholar approves consent
    r_approve = client.post(
        f"{ANVESHAN_BASE}/scholar/review-consents/{written_id}/approve",
        headers=ctx["scholar1_headers"],
        json={"notes": "Confirmed and approved."},
    )
    assert r_approve.status_code == 200
    assert r_approve.json()["data"]["consent_status"] == "APPROVED"
    assert len(r_approve.json()["data"]["audit_history"]) == 2

    # Draft is still hidden from public endpoint until published
    r_pub_list_before = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/reviews")
    assert r_pub_list_before.status_code == 200
    assert r_pub_list_before.json()["data"] == []

    # Publish written review -> now visible on public endpoint with sanitized fields only
    r_publish = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{written_id}/publish",
        headers=ctx["sup1_headers"],
    )
    assert r_publish.status_code == 200
    assert r_publish.json()["data"]["visibility_status"] == "PUBLISHED"

    r_pub_list = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/reviews")
    assert r_pub_list.status_code == 200
    pub_items = r_pub_list.json()["data"]
    assert len(pub_items) == 1
    assert pub_items[0]["title"] == "Outstanding Doctoral Guidance"
    assert pub_items[0]["scholar_display_name"] == "Ananya Sharma"
    assert pub_items[0]["scholar_verified_attribution"] is True
    # Private scholar fields & internal consent metadata must not leak
    for forbidden_key in ["consent_status", "visibility_status", "phd_registration_number", "email"]:
        assert forbidden_key not in pub_items[0]

    # Scholar withdraws consent -> automatically unpublished and removed from public endpoint
    r_withdraw = client.post(
        f"{ANVESHAN_BASE}/scholar/review-consents/{written_id}/withdraw",
        headers=ctx["scholar1_headers"],
        json={"notes": "Withdrawing public attribution."},
    )
    assert r_withdraw.status_code == 200
    assert r_withdraw.json()["data"]["consent_status"] == "WITHDRAWN"
    assert r_withdraw.json()["data"]["visibility_status"] == "UNPUBLISHED"
    assert len(r_withdraw.json()["data"]["audit_history"]) == 3

    r_pub_after_withdraw = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/reviews")
    assert r_pub_after_withdraw.status_code == 200
    assert r_pub_after_withdraw.json()["data"] == []

    # Decline flow on video review -> cannot be published
    vid_id = video["id"]
    assert (
        client.post(
            f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{vid_id}/request-consent",
            headers=ctx["sup1_headers"],
        ).status_code
        == 200
    )
    r_decline = client.post(
        f"{ANVESHAN_BASE}/scholar/review-consents/{vid_id}/decline",
        headers=ctx["scholar1_headers"],
    )
    assert r_decline.status_code == 200
    assert r_decline.json()["data"]["consent_status"] == "DECLINED"
    assert (
        client.post(
            f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{vid_id}/publish",
            headers=ctx["sup1_headers"],
        ).status_code
        == 400
    )

    # Delete owned review
    r_del = client.delete(
        f"{ANVESHAN_BASE}/supervisor/me/scholar-reviews/{vid_id}",
        headers=ctx["sup1_headers"],
    )
    assert r_del.status_code == 200


def test_supervisor_connection_requests_workflow_and_security():
    db = _FakeScholarReviewDb()
    ctx = _seed_stage_b_context(db)
    client = _client_for(db)
    sup1 = ctx["sup1"]

    # Unauthenticated user cannot create connection request
    r_unauth = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/connect",
        json={"message": "Hello"},
    )
    assert r_unauth.status_code == 401

    # Existing supervised scholar (scholar1) is detected as CONNECTED and blocked from duplicate request
    r_existing_status = client.get(
        f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/connection-status",
        headers=ctx["scholar1_headers"],
    )
    assert r_existing_status.status_code == 200
    assert r_existing_status.json()["data"]["state"] == "CONNECTED"
    assert r_existing_status.json()["data"]["is_existing_supervision"] is True

    r_existing_connect = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/connect",
        headers=ctx["scholar1_headers"],
        json={"message": "Already supervised"},
    )
    assert r_existing_connect.status_code == 409

    # Prospective scholar creates connection request -> notifies supervisor
    r_connect = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/connect",
        headers=ctx["prospective_headers"],
        json={"message": "Interested in AI & Data Science PhD supervision."},
    )
    assert r_connect.status_code == 201
    req_id = r_connect.json()["data"]["id"]
    assert r_connect.json()["data"]["status"] == "PENDING"
    assert any(
        n.user_id == ctx["sup1_user"].id and n.event_type == "shodhsetu.supervisor.connection_requested"
        for n in db.notifications
    )

    # Duplicate pending request blocked (409)
    r_dup = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/connect",
        headers=ctx["prospective_headers"],
        json={"message": "Second attempt"},
    )
    assert r_dup.status_code == 409

    # Cross-supervisor cannot accept/decline sup1's request
    r_idor_accept = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/connection-requests/{req_id}/accept",
        headers=ctx["sup2_headers"],
    )
    assert r_idor_accept.status_code == 403

    # Sup1 accepts request -> does NOT create AnveshanScholarSupervision
    supv_count_before = len(db.supervisions)
    r_accept = client.post(
        f"{ANVESHAN_BASE}/supervisor/me/connection-requests/{req_id}/accept",
        headers=ctx["sup1_headers"],
        json={"response_note": "Happy to discuss research topics."},
    )
    assert r_accept.status_code == 200
    assert r_accept.json()["data"]["status"] == "ACCEPTED"
    assert len(db.supervisions) == supv_count_before

    # Prospective scholar sees CONNECTED status & outgoing request
    r_out = client.get(
        f"{ANVESHAN_BASE}/scholar/connection-requests",
        headers=ctx["prospective_headers"],
    )
    assert r_out.status_code == 200
    assert len(r_out.json()["data"]) == 1
    assert r_out.json()["data"][0]["status"] == "ACCEPTED"


def test_profile_editor_session_scholar_reviews_csrf_and_ownership():
    from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
    from tests.test_sama_phd_core_api_and_rbac_db_free import _authority

    db = _FakeScholarReviewDb()
    ctx = _seed_stage_b_context(db)
    sup1 = ctx["sup1"]
    sup2 = ctx["sup2"]
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SUPERVISOR",
            supervisor_id=sup2.id,
            public_slug="dr-meera-nair",
            is_public_visible=True,
        )
    )

    mgr_user, mgr_headers = _make_user(
        db, email="mgr@csjmu.ac.in", first="Research", last="Manager", role_name="authority"
    )
    db.authorities.append(_authority(mgr_user, NivaranRole.MANAGER))
    client = _client_for(db)

    r_gen1 = client.post(
        f"{ANVESHAN_BASE}/supervisors/{sup1.id}/profile-key/generate",
        headers=mgr_headers,
    )
    assert r_gen1.status_code in {200, 201}
    secret1 = r_gen1.json()["data"]["secret_key"]

    r_gen2 = client.post(
        f"{ANVESHAN_BASE}/supervisors/{sup2.id}/profile-key/generate",
        headers=mgr_headers,
    )
    assert r_gen2.status_code in {200, 201}
    secret2 = r_gen2.json()["data"]["secret_key"]

    # Missing session rejected
    r_no_sess = client.get(f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews")
    assert r_no_sess.status_code == 401

    # Verify sup1 edit session (sets HttpOnly edit_session cookie + returns csrf_token)
    r_ver1 = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup1.id}/verify-profile-key",
        json={"employee_id": "EMP-1001", "secret_key": secret1},
    )
    assert r_ver1.status_code == 200
    csrf1 = r_ver1.json()["data"]["csrf_token"]
    cookie1 = dict(r_ver1.cookies)

    # List eligible scholars & reviews for sup1
    r_scholars = client.get(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews/eligible-scholars",
        cookies=cookie1,
    )
    assert r_scholars.status_code == 200
    assert len(r_scholars.json()["data"]) == 1

    # Missing CSRF blocks mutation
    r_no_csrf = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews",
        cookies=cookie1,
        json={
            "review_type": "WRITTEN",
            "title": "CSRF Guard Test",
            "content": "Valid review content with at least ten characters.",
        },
    )
    assert r_no_csrf.status_code in {401, 403}

    # Valid cookie + CSRF creates review for sup1
    r_create = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews",
        cookies=cookie1,
        headers={"X-Anveshan-Edit-Csrf": csrf1},
        json={
            "review_type": "WRITTEN",
            "title": "Direct Editor Written Review",
            "content": "Created directly inside Update Profile with verified scholar.",
            "scholar_applicant_profile_id": str(ctx["scholar1_ap"].id),
        },
    )
    assert r_create.status_code == 201
    rev_id = r_create.json()["data"]["id"]

    # Request consent via editor session
    r_req = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews/{rev_id}/request-consent",
        cookies=cookie1,
        headers={"X-Anveshan-Edit-Csrf": csrf1},
    )
    assert r_req.status_code == 200
    assert r_req.json()["data"]["consent_status"] == "PENDING"

    # Publish blocked before scholar approval
    r_pub_blocked = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews/{rev_id}/publish",
        cookies=cookie1,
        headers={"X-Anveshan-Edit-Csrf": csrf1},
    )
    assert r_pub_blocked.status_code == 400

    # Scholar approves via Stage D endpoint
    r_approve = client.post(
        f"{ANVESHAN_BASE}/scholar/review-consents/{rev_id}/approve",
        headers=ctx["scholar1_headers"],
    )
    assert r_approve.status_code == 200

    # Now editor session can publish
    r_pub = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews/{rev_id}/publish",
        cookies=cookie1,
        headers={"X-Anveshan-Edit-Csrf": csrf1},
    )
    assert r_pub.status_code == 200
    assert r_pub.json()["data"]["visibility_status"] == "PUBLISHED"

    # Cross-supervisor editor session (sup2) cannot modify or delete sup1's review
    r_ver2 = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup2.id}/verify-profile-key",
        json={"employee_id": "EMP-1002", "secret_key": secret2},
    )
    assert r_ver2.status_code == 200
    csrf2 = r_ver2.json()["data"]["csrf_token"]
    cookie2 = dict(r_ver2.cookies)

    r_idor = client.patch(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews/{rev_id}",
        cookies=cookie2,
        headers={"X-Anveshan-Edit-Csrf": csrf2},
        json={"title": "Cross-supervisor tamper"},
    )
    assert r_idor.status_code == 403

    r_idor_del = client.delete(
        f"{ANVESHAN_BASE}/public/profile-editor/scholar-reviews/{rev_id}",
        cookies=cookie2,
        headers={"X-Anveshan-Edit-Csrf": csrf2},
    )
    assert r_idor_del.status_code == 403
