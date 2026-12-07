import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user, get_db
from app.api.routes.contact_us import contact_us_rate_limiter
from app.core.config import settings
from app.main import app
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.contact_us import EnquiryStatus, WebsiteContact, WebsiteEnquiry
from app.models.role import Role, user_roles
from app.models.user import User
from app.services.notifications.email_service import EmailDispatchResult


@pytest.fixture
def contact_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        bind=engine,
        tables=[
            WebsiteContact.__table__,
            WebsiteEnquiry.__table__,
            User.__table__,
            Role.__table__,
            user_roles,
            AuditLog.__table__,
        ],
    )
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def public_client(contact_db):
    contact_us_rate_limiter.reset()

    def _override_db():
        yield contact_db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides.pop(get_current_user, None)
    yield TestClient(app)
    app.dependency_overrides.clear()
    contact_us_rate_limiter.reset()


@pytest.fixture
def sadmin_client(contact_db):
    contact_us_rate_limiter.reset()
    sadmin_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="sadmin@csjmu.ac.in",
        roles=[SimpleNamespace(name="super_admin")],
        is_active=True,
    )

    def _override_db():
        yield contact_db

    def _override_user():
        return sadmin_user

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = _override_user
    yield TestClient(app)
    app.dependency_overrides.clear()
    contact_us_rate_limiter.reset()


@pytest.fixture
def non_sadmin_client(contact_db):
    contact_us_rate_limiter.reset()
    regular_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="faculty@csjmu.ac.in",
        roles=[SimpleNamespace(name="faculty")],
        is_active=True,
    )

    def _override_db():
        yield contact_db

    def _override_user():
        return regular_user

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = _override_user
    yield TestClient(app)
    app.dependency_overrides.clear()
    contact_us_rate_limiter.reset()


class TestPublicContactsAndSadminCrud:
    def test_public_contacts_returns_only_active_sorted_by_display_order(self, contact_db, public_client):
        contact_db.add_all(
            [
                WebsiteContact(
                    name="Dr. Second",
                    designation="Joint Coordinator",
                    email="second@csjmu.ac.in",
                    is_active=True,
                    display_order=2,
                ),
                WebsiteContact(
                    name="Dr. Hidden",
                    designation="Inactive Contact",
                    email="hidden@csjmu.ac.in",
                    is_active=False,
                    display_order=0,
                ),
                WebsiteContact(
                    name="Prof. First",
                    designation="Chief Coordinator",
                    email="first@csjmu.ac.in",
                    is_active=True,
                    display_order=1,
                ),
            ]
        )
        contact_db.commit()

        resp = public_client.get("/api/public/contact-us")
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert [c["name"] for c in body["data"]] == ["Prof. First", "Dr. Second"]
        assert all(c["email"] != "hidden@csjmu.ac.in" for c in body["data"])

    def test_sadmin_contact_crud_lifecycle(self, sadmin_client, contact_db):
        # Create
        create_resp = sadmin_client.post(
            "/api/admin/contact-us",
            json={
                "name": "Dr. A. Sharma",
                "designation": "Director, Research Cell",
                "email": "Director.Research@csjmu.ac.in",
                "is_active": True,
                "display_order": 5,
            },
        )
        assert create_resp.status_code == 201
        created = create_resp.json()["data"]
        assert created["email"] == "director.research@csjmu.ac.in"
        contact_id = created["id"]

        # List
        list_resp = sadmin_client.get("/api/admin/contact-us")
        assert list_resp.status_code == 200
        assert len(list_resp.json()["data"]) == 1

        # Update (deactivate & reorder)
        patch_resp = sadmin_client.patch(
            f"/api/admin/contact-us/{contact_id}",
            json={"is_active": False, "display_order": 1},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["data"]["is_active"] is False
        assert patch_resp.json()["data"]["display_order"] == 1

        # Delete
        del_resp = sadmin_client.delete(f"/api/admin/contact-us/{contact_id}")
        assert del_resp.status_code == 200
        assert contact_db.get(WebsiteContact, uuid.UUID(contact_id)) is None

    def test_unauthorized_access_blocked_on_admin_endpoints(self, public_client, non_sadmin_client):
        # Unauthenticated (HTTPBearer returns 403 when Authorization header is absent)
        assert public_client.get("/api/admin/contact-us").status_code in (401, 403)
        assert public_client.get("/api/admin/contact-us/enquiries").status_code in (401, 403)

        # Non-super-admin
        assert non_sadmin_client.get("/api/admin/contact-us").status_code == 403
        assert (
            non_sadmin_client.post(
                "/api/admin/contact-us",
                json={
                    "name": "Test",
                    "designation": "Role",
                    "email": "test@csjmu.ac.in",
                    "is_active": True,
                    "display_order": 1,
                },
            ).status_code
            == 403
        )
        assert non_sadmin_client.get("/api/admin/contact-us/enquiries").status_code == 403


class TestPublicEnquirySubmissionAndEmail:
    def test_submit_enquiry_success_and_dispatches_emails(self, public_client, contact_db):
        with patch(
            "app.services.contact_us_service.email_sender_service.send_email",
            return_value=EmailDispatchResult(success=True, message_id="msg-123"),
        ) as mock_send, patch.object(
            settings, "CONTACT_US_NOTIFICATION_EMAIL", "admin-desk@csjmu.ac.in"
        ):
            resp = public_client.post(
                "/api/public/contact-us/enquiries",
                json={
                    "name": "Ravi Verma",
                    "email": "Ravi.Verma@example.com",
                    "subject": "Ph.D. Admission Query",
                    "message": "Could you please share the schedule for the upcoming entrance examination?",
                },
            )

        assert resp.status_code == 201
        data = resp.json()["data"]
        assert data["subject"] == "Ph.D. Admission Query"

        saved = contact_db.query(WebsiteEnquiry).all()
        assert len(saved) == 1
        assert saved[0].email == "ravi.verma@example.com"
        assert saved[0].status == EnquiryStatus.NEW.value

        # Visitor ack + Admin notification
        assert mock_send.call_count == 2
        recipients = [call.kwargs["to_email"] for call in mock_send.call_args_list]
        assert "ravi.verma@example.com" in recipients
        assert "admin-desk@csjmu.ac.in" in recipients

    def test_duplicate_rapid_submission_does_not_send_duplicate_emails(self, public_client, contact_db):
        payload = {
            "name": "Anita Singh",
            "email": "anita@example.com",
            "subject": "Portal Access Question",
            "message": "I need help accessing the ANUDAAN portal for my recent publication.",
        }
        with patch(
            "app.services.contact_us_service.email_sender_service.send_email",
            return_value=EmailDispatchResult(success=True),
        ) as mock_send:
            r1 = public_client.post("/api/public/contact-us/enquiries", json=payload)
            r2 = public_client.post("/api/public/contact-us/enquiries", json=payload)

        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["data"]["id"] == r2.json()["data"]["id"]
        assert contact_db.query(WebsiteEnquiry).count() == 1
        assert mock_send.call_count == 2  # Only from first submission

    def test_email_failure_does_not_rollback_saved_enquiry(self, public_client, contact_db):
        with patch(
            "app.services.contact_us_service.email_sender_service.send_email",
            side_effect=RuntimeError("Brevo unreachable"),
        ):
            resp = public_client.post(
                "/api/public/contact-us/enquiries",
                json={
                    "name": "Suresh Kumar",
                    "email": "suresh@example.com",
                    "subject": "Research Grant Enquiry",
                    "message": "Please clarify the eligibility criteria for seed funding.",
                },
            )

        assert resp.status_code == 201
        assert contact_db.query(WebsiteEnquiry).count() == 1

    def test_invalid_enquiry_and_honeypot_rejected(self, public_client):
        # Invalid email & short message
        bad_resp = public_client.post(
            "/api/public/contact-us/enquiries",
            json={
                "name": "A",
                "email": "not-an-email",
                "subject": "Hi",
                "message": "Short",
            },
        )
        assert bad_resp.status_code == 422

        # Honeypot filled
        bot_resp = public_client.post(
            "/api/public/contact-us/enquiries",
            json={
                "name": "Spam Bot",
                "email": "bot@example.com",
                "subject": "Buy something",
                "message": "This is an automated spam message with enough length.",
                "website": "https://spam.example.com",
            },
        )
        assert bot_resp.status_code == 400

    def test_rate_limiting_enforced(self, public_client):
        with patch.object(settings, "CONTACT_US_RATE_LIMIT_PER_MINUTE", 2), patch(
            "app.services.contact_us_service.email_sender_service.send_email",
            return_value=EmailDispatchResult(success=True),
        ):
            for idx in range(2):
                r = public_client.post(
                    "/api/public/contact-us/enquiries",
                    json={
                        "name": f"Visitor {idx}",
                        "email": f"visitor{idx}@example.com",
                        "subject": f"Subject {idx}",
                        "message": f"Valid enquiry message number {idx} for rate limit test.",
                    },
                )
                assert r.status_code == 201

            blocked = public_client.post(
                "/api/public/contact-us/enquiries",
                json={
                    "name": "Visitor 3",
                    "email": "visitor3@example.com",
                    "subject": "Subject 3",
                    "message": "This third request within the same minute should be blocked.",
                },
            )
            assert blocked.status_code == 429
            assert blocked.json()["success"] is False


class TestSadminEnquiryManagement:
    def test_list_search_filter_paginate_update_and_delete(self, sadmin_client, contact_db):
        e1 = WebsiteEnquiry(
            name="Alice Johnson",
            email="alice@example.com",
            subject="Scholarship Query",
            message="Details about scholarship.",
            status=EnquiryStatus.NEW.value,
        )
        e2 = WebsiteEnquiry(
            name="Bob Patel",
            email="bob@example.com",
            subject="Grievance Portal",
            message="Details about grievance.",
            status=EnquiryStatus.IN_PROGRESS.value,
        )
        e3 = WebsiteEnquiry(
            name="Charlie Rao",
            email="charlie@example.com",
            subject="Publication Verification",
            message="Details about publication.",
            status=EnquiryStatus.RESOLVED.value,
        )
        contact_db.add_all([e1, e2, e3])
        contact_db.commit()

        # List all with pagination
        list_resp = sadmin_client.get("/api/admin/contact-us/enquiries?skip=0&limit=2")
        assert list_resp.status_code == 200
        payload = list_resp.json()["data"]
        assert payload["total"] == 3
        assert payload["new_count"] == 1
        assert len(payload["items"]) == 2

        # Filter by status
        filtered = sadmin_client.get("/api/admin/contact-us/enquiries?status=IN_PROGRESS")
        assert filtered.status_code == 200
        assert filtered.json()["data"]["total"] == 1
        assert filtered.json()["data"]["items"][0]["name"] == "Bob Patel"

        # Search by subject/email/name
        searched = sadmin_client.get("/api/admin/contact-us/enquiries?search=Scholarship")
        assert searched.status_code == 200
        assert searched.json()["data"]["total"] == 1
        assert searched.json()["data"]["items"][0]["id"] == str(e1.id)

        # Get details
        detail = sadmin_client.get(f"/api/admin/contact-us/enquiries/{e1.id}")
        assert detail.status_code == 200
        assert detail.json()["data"]["message"] == "Details about scholarship."

        # Update status
        upd = sadmin_client.patch(
            f"/api/admin/contact-us/enquiries/{e1.id}",
            json={"status": "RESOLVED"},
        )
        assert upd.status_code == 200
        assert upd.json()["data"]["status"] == "RESOLVED"

        # Delete
        dele = sadmin_client.delete(f"/api/admin/contact-us/enquiries/{e2.id}")
        assert dele.status_code == 200
        assert contact_db.get(WebsiteEnquiry, e2.id) is None
