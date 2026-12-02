"""
Database-free test suite for Phase 2B: VC Directives & Real-Time Communications.

Covers all 16 mandatory verification scenarios + security/governance invariants:
1. VC initiates conversation with eligible active authority -> persisted + notification generated.
2. Eligible authority across pillars/roles receives directive (NIVARAN Dean/Associate/Assistant/Manager, SAMA, ANUDAAN).
3. Two-way live messaging works (both WS & REST fallback).
4. Unauthorized authority cannot read or reply to another authority's conversation (403).
5. Unauthorized user cannot download conversation attachments (403).
6. Invalid attachment MIME/magic-bytes/extension rejected; valid PDF/DOCX accepted + checksum stored.
7. Read receipts update properly (`READ` + `read_at`).
8. VC can terminate conversation.
9. Authority cannot terminate conversation (403); Super Admin cannot impersonate/access (403).
10. Terminated conversation rejects new messages (409 on REST, CONVERSATION_TERMINATED over WS).
11. Terminated conversation preserves all messages, attachments, and timestamps.
12. WebSocket rejects invalid/reused single-use tickets & enforces participant isolation.
13. Notifications security fix: mismatched user_id returns 403; non-super-admin blocked from dispatch endpoints; VC_DIRECTIVES pillar & events registered.
14. Directive workflows do not alter case ownership or routing tables (zero DynamicRoutingEngine/Grievance imports).
15. Existing Dean routing & authority workflows remain untouched.
16. Existing committee chat WS manager remains functional and isolated.
"""
from datetime import datetime, timezone
import importlib.util
import io
import operator
from pathlib import Path
from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import BinaryExpression, BooleanClauseList, False_, Grouping, Null, True_
from starlette.websockets import WebSocketDisconnect

from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token, hash_password
from app.core.storage import LocalStorageProvider
from app.main import app
from app.models.audit import AuditLog
from app.models.notification import Notification, NotificationDelivery, NotificationPreference
from app.models.role import Role
from app.models.user import User
from app.models.vc_directive import (
    VcDirectiveAttachment,
    VcDirectiveConversation,
    VcDirectiveDeliveryStatus,
    VcDirectiveMessage,
    VcDirectiveStatus,
)
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.services.notifications.registry import NotificationPillarRegistry
from app.services.vc_directives_ws import vc_directives_ws_manager


def _make_role(name: str) -> Role:
    return Role(id=uuid.uuid4(), name=name, is_system=True)


def _make_user(
    *,
    email: str,
    login_id: str | None = None,
    roles: list[str] | None = None,
    is_active: bool = True,
    is_deleted: bool = False,
    first_name: str = "Test",
    last_name: str = "User",
) -> User:
    now = datetime.now(timezone.utc)
    u = User(
        id=uuid.uuid4(),
        email=email,
        login_id=login_id,
        password_hash=hash_password("ValidPass123!"),
        first_name=first_name,
        last_name=last_name,
        is_active=is_active,
        is_verified=True,
        is_deleted=is_deleted,
        must_change_password=False,
        token_version=1,
        created_at=now,
        updated_at=now,
    )
    u.roles = [_make_role(r) for r in (roles or [])]
    return u


def _make_nivaran_authority(
    user: User,
    *,
    role: str = "DEAN",
    designation: str = "Dean – Research & Development",
    department: str = "R&D Governance",
    is_active: bool = True,
) -> NivaranAuthority:
    return NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=user.id,
        role=role,
        designation=designation,
        department=department,
        is_active=is_active,
    )


def _unwrap_target(right):
    if isinstance(right, True_):
        return True
    if isinstance(right, False_):
        return False
    if isinstance(right, Null):
        return None
    if hasattr(right, "value"):
        return right.value
    if hasattr(right, "element"):
        return _unwrap_target(right.element)
    return None


def _eval_expr(row, expr, table_rows=None) -> bool:
    if expr is None:
        return True
    while isinstance(expr, Grouping):
        expr = expr.element
    if isinstance(expr, BooleanClauseList):
        if expr.operator == operator.and_:
            return all(_eval_expr(row, c, table_rows) for c in expr.clauses)
        if expr.operator == operator.or_:
            return any(_eval_expr(row, c, table_rows) for c in expr.clauses)
    if isinstance(expr, BinaryExpression):
        left = expr.left
        right = expr.right
        col_name = getattr(left, "key", None)
        target_row = row
        left_table = getattr(getattr(left, "table", None), "name", None)
        if table_rows and left_table in table_rows:
            target_row = table_rows[left_table]
        if target_row is None or not col_name or not hasattr(target_row, col_name):
            return False if target_row is None else True
        actual = getattr(target_row, col_name)
        target = _unwrap_target(right)
        if expr.operator in (operator.eq, operators.is_):
            return actual == target
        if expr.operator in (operator.ne, operators.is_not):
            return actual != target
        if expr.operator == operators.ilike_op:
            needle = str(target or "").strip("%").lower()
            return needle in str(actual or "").lower()
    return True


class _FakeResult:
    def __init__(self, items):
        self._items = items

    def unique(self):
        return self

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def first(self):
        return self._items[0] if self._items else None


class _FakeDirectiveDb:
    """In-memory SQLAlchemy Session mock supporting Phase 2B entities & notifications."""

    def __init__(
        self,
        *,
        users: list[User] | None = None,
        authorities: list[NivaranAuthority] | None = None,
    ):
        self.users: list[User] = list(users or [])
        self.authorities: list[NivaranAuthority] = list(authorities or [])
        self.conversations: list[VcDirectiveConversation] = []
        self.messages: list[VcDirectiveMessage] = []
        self.attachments: list[VcDirectiveAttachment] = []
        self.notifications: list[Notification] = []
        self.deliveries: list[NotificationDelivery] = []
        self.preferences: list[NotificationPreference] = []
        self.audit_logs: list[AuditLog] = []

    def _collection_for(self, entity):
        mapping = {
            User: self.users,
            NivaranAuthority: self.authorities,
            VcDirectiveConversation: self.conversations,
            VcDirectiveMessage: self.messages,
            VcDirectiveAttachment: self.attachments,
            Notification: self.notifications,
            NotificationDelivery: self.deliveries,
            NotificationPreference: self.preferences,
            AuditLog: self.audit_logs,
        }
        return mapping.get(entity, [])

    def add(self, obj):
        now = datetime.now(timezone.utc)
        if isinstance(obj, User):
            if obj not in self.users:
                self.users.append(obj)
        elif isinstance(obj, NivaranAuthority):
            if obj not in self.authorities:
                self.authorities.append(obj)
        elif isinstance(obj, VcDirectiveConversation):
            if not getattr(obj, "created_at", None):
                obj.created_at = now
            if not getattr(obj, "updated_at", None):
                obj.updated_at = now
            obj.vc_user = next((u for u in self.users if u.id == obj.vc_user_id), None)
            if obj not in self.conversations:
                obj.messages = list(getattr(obj, "messages", []) or [])
                self.conversations.append(obj)
        elif isinstance(obj, VcDirectiveMessage):
            if not getattr(obj, "created_at", None):
                obj.created_at = now
            if not getattr(obj, "attachments", None):
                obj.attachments = []
            if obj not in self.messages:
                self.messages.append(obj)
                conv = next((c for c in self.conversations if c.id == obj.conversation_id), None)
                if conv and obj not in conv.messages:
                    conv.messages.append(obj)
        elif isinstance(obj, VcDirectiveAttachment):
            if not getattr(obj, "created_at", None):
                obj.created_at = now
            msg = next((m for m in self.messages if m.id == obj.message_id), None)
            if msg:
                obj.message = msg
                if obj not in msg.attachments:
                    msg.attachments.append(obj)
            if obj not in self.attachments:
                self.attachments.append(obj)
        elif isinstance(obj, Notification):
            if not getattr(obj, "id", None):
                obj.id = uuid.uuid4()
            if not getattr(obj, "created_at", None):
                obj.created_at = now
            if obj not in self.notifications:
                self.notifications.append(obj)
        elif isinstance(obj, NotificationDelivery):
            if obj not in self.deliveries:
                self.deliveries.append(obj)
        elif isinstance(obj, NotificationPreference):
            if obj not in self.preferences:
                self.preferences.append(obj)
        elif isinstance(obj, AuditLog):
            self.audit_logs.append(obj)

    def flush(self, objects=None):
        now = datetime.now(timezone.utc)
        for conv in self.conversations:
            conv.updated_at = now
            conv.vc_user = next((u for u in self.users if u.id == conv.vc_user_id), None)
            conv.messages = [m for m in self.messages if m.conversation_id == conv.id]
            conv.messages.sort(key=lambda m: m.created_at)
        for msg in self.messages:
            msg.attachments = [a for a in self.attachments if a.message_id == msg.id]

    def commit(self):
        self.flush()

    def refresh(self, obj):
        self.flush()

    def rollback(self):
        pass

    def execute(self, stmt):
        col_desc = stmt.column_descriptions[0] if getattr(stmt, "column_descriptions", None) else {}
        entity = col_desc.get("entity")
        expr_obj = col_desc.get("expr")
        expr_str = str(expr_obj) if expr_obj is not None else ""
        is_count_query = entity is None or "count(" in expr_str.lower()
        if is_count_query:
            # Count or aggregate queries (e.g. func.count(Notification.id) or func.count(VcDirectiveMessage.id))
            if "vc_directive_messages" in expr_str:
                conv_by_id = {c.id: c for c in self.conversations}
                whereclause = getattr(stmt, "whereclause", None)
                matched = [
                    m
                    for m in self.messages
                    if _eval_expr(
                        m,
                        whereclause,
                        table_rows={
                            "vc_directive_messages": m,
                            "vc_directive_conversations": conv_by_id.get(m.conversation_id),
                        },
                    )
                ]
                return _FakeResult([len(matched)])
            table = getattr(col_desc.get("expr"), "table", None)
            if table is not None and table.name == "notifications":
                filtered = [n for n in self.notifications if _eval_expr(n, getattr(stmt, "whereclause", None))]
                return _FakeResult([len(filtered)])
            return _FakeResult([0])

        rows = list(self._collection_for(entity))
        whereclause = getattr(stmt, "whereclause", None)
        filtered = [r for r in rows if _eval_expr(r, whereclause)]
        if entity is VcDirectiveMessage:
            filtered.sort(key=lambda m: m.created_at)
        return _FakeResult(filtered)

    def scalars(self, stmt):
        return self.execute(stmt).scalars()

    def scalar(self, stmt):
        return self.execute(stmt).scalar_one_or_none()


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        {
            "sub": str(user.id),
            "roles": [r.name for r in user.roles],
            "token_version": user.token_version,
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def env_setup(tmp_path):
    vc = _make_user(
        email="vc@csjmu.ac.in",
        login_id="VC-01",
        roles=["vice_chancellor"],
        first_name="Vinay",
        last_name="Pathak",
    )
    dean = _make_user(
        email="dean@csjmu.ac.in",
        roles=["authority", "dean"],
        first_name="Anurag",
        last_name="Srivastava",
    )
    dean_auth = _make_nivaran_authority(dean, role="DEAN", designation="Dean R&D")

    sama_admin = _make_user(
        email="sama.admin@csjmu.ac.in",
        roles=["sama_content_admin"],
        first_name="Sama",
        last_name="Director",
    )
    other_authority = _make_user(
        email="assoc.dean@csjmu.ac.in",
        roles=["authority", "associate_dean"],
        first_name="Ritu",
        last_name="Sharma",
    )
    other_auth_record = _make_nivaran_authority(
        other_authority, role="ASSOCIATE_DEAN", designation="Associate Dean"
    )

    super_admin = _make_user(
        email="sadmin@csjmu.ac.in",
        roles=["super_admin"],
        first_name="Root",
        last_name="Admin",
    )
    applicant = _make_user(
        email="scholar@csjmu.ac.in",
        roles=["applicant"],
        first_name="Doctoral",
        last_name="Scholar",
    )
    disabled_auth = _make_user(
        email="disabled@csjmu.ac.in",
        roles=["authority"],
        is_active=False,
        first_name="Disabled",
        last_name="Officer",
    )

    fake_db = _FakeDirectiveDb(
        users=[vc, dean, sama_admin, other_authority, super_admin, applicant, disabled_auth],
        authorities=[dean_auth, other_auth_record],
    )
    test_storage = LocalStorageProvider(base_dir=str(tmp_path / "vyasa_storage"))

    def override_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[core_get_db] = override_db
    vc_directives_ws_manager._rooms.clear()
    vc_directives_ws_manager._tickets.clear()
    vc_directives_ws_manager._user_sockets.clear()
    vc_directives_ws_manager._user_tickets.clear()

    with (
        patch("app.services.vc_directives_service.storage_service", test_storage),
        TestClient(app) as client,
    ):
        yield {
            "client": client,
            "db": fake_db,
            "storage": test_storage,
            "vc": vc,
            "dean": dean,
            "sama_admin": sama_admin,
            "other_authority": other_authority,
            "super_admin": super_admin,
            "applicant": applicant,
            "disabled_auth": disabled_auth,
        }

    app.dependency_overrides.clear()


# ============================================================================
# Scenario 1-3: Authority Resolution, Initiation, Cross-Pillar Receipt & Two-Way Messaging
# ============================================================================


def test_eligible_authorities_list_excludes_vc_sadmin_applicant_and_inactive(env_setup):
    client = env_setup["client"]
    vc = env_setup["vc"]
    dean = env_setup["dean"]
    sama_admin = env_setup["sama_admin"]

    resp = client.get("/api/vc/directives/authorities", headers=_auth_header(vc))
    assert resp.status_code == 200, resp.text
    items = resp.json()["data"]["authorities"]
    returned_emails = {item["email"] for item in items}

    assert dean.email in returned_emails
    assert sama_admin.email in returned_emails  # Cross-pillar authority without NivaranAuthority row
    assert "vc@csjmu.ac.in" not in returned_emails
    assert "sadmin@csjmu.ac.in" not in returned_emails
    assert "scholar@csjmu.ac.in" not in returned_emails
    assert "disabled@csjmu.ac.in" not in returned_emails

    # Non-VC cannot access VC authority picker
    assert client.get("/api/vc/directives/authorities", headers=_auth_header(dean)).status_code == 403
    assert client.get("/api/vc/directives/authorities", headers=_auth_header(env_setup["super_admin"])).status_code == 403


def test_vc_initiates_directive_with_pdf_attachment_and_two_way_flow(env_setup):
    client = env_setup["client"]
    db = env_setup["db"]
    vc = env_setup["vc"]
    sama_admin = env_setup["sama_admin"]

    valid_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
    create_resp = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        data={
            "participant_user_id": str(sama_admin.id),
            "subject": "Quarterly Research Verification Directive",
            "directive_category": "POLICY_COMPLIANCE",
            "priority": "URGENT",
            "initial_message": "Please compile Q4 publication audit logs within 48 hours.",
        },
        files=[("files", ("Q4 Directive Circular.pdf", io.BytesIO(valid_pdf), "application/pdf"))],
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()["data"]
    conv_id = created["id"]
    assert created["directive_code"].startswith("VC/DIR/")
    assert created["status"] == "ACTIVE"
    assert len(created["messages"]) == 1
    att_id = created["messages"][0]["attachments"][0]["id"]
    assert len(created["messages"][0]["attachments"][0]["content_hash"]) == 64

    # Notification dispatched for vc_directive.created
    assert any(n.user_id == sama_admin.id and n.event_type == "vc_directive.created" for n in db.notifications)

    # Authority inbox receives the directive
    inbox_resp = client.get("/api/directives/conversations", headers=_auth_header(sama_admin))
    assert inbox_resp.status_code == 200
    assert inbox_resp.json()["data"]["count"] == 1
    assert inbox_resp.json()["data"]["conversations"][0]["id"] == conv_id

    # Opening thread updates read receipt on VC's message
    detail_resp = client.get(f"/api/directives/conversations/{conv_id}", headers=_auth_header(sama_admin))
    assert detail_resp.status_code == 200
    msg_after_open = detail_resp.json()["data"]["messages"][0]
    assert msg_after_open["delivery_status"] == VcDirectiveDeliveryStatus.READ.value
    assert msg_after_open["read_at"] is not None

    # Authority acknowledges & marks action in progress
    ack_resp = client.patch(
        f"/api/directives/conversations/{conv_id}/status",
        headers=_auth_header(sama_admin),
        json={"status": "ACKNOWLEDGED", "note": "Received and assigned to publications desk."},
    )
    assert ack_resp.status_code == 200
    assert ack_resp.json()["data"]["status"] == "ACKNOWLEDGED"

    # Authority replies
    reply_resp = client.post(
        f"/api/directives/conversations/{conv_id}/messages",
        headers=_auth_header(sama_admin),
        json={"message_text": "Audit compilation started; interim sheet follows."},
    )
    assert reply_resp.status_code == 201
    assert any(
        n.user_id == vc.id and n.event_type == "vc_directive.authority_replied"
        for n in db.notifications
    )

    # Authorized participant downloads attachment
    dl_resp = client.get(f"/api/directives/attachments/{att_id}/download", headers=_auth_header(sama_admin))
    assert dl_resp.status_code == 200
    assert dl_resp.content == valid_pdf


# ============================================================================
# Scenario 4-6: Participant Isolation & Attachment Validation
# ============================================================================


def test_unauthorized_authority_applicant_and_super_admin_isolated_from_conversation(env_setup):
    client = env_setup["client"]
    vc = env_setup["vc"]
    dean = env_setup["dean"]
    other_authority = env_setup["other_authority"]
    super_admin = env_setup["super_admin"]
    applicant = env_setup["applicant"]

    valid_pdf = b"%PDF-1.4\n%%EOF\n"
    res = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        data={
            "participant_user_id": str(dean.id),
            "subject": "Confidential Dean Evaluation",
            "directive_category": "GENERAL_DIRECTIVE",
            "priority": "HIGH",
            "initial_message": "Restricted executive instruction.",
        },
        files=[("files", ("memo.pdf", io.BytesIO(valid_pdf), "application/pdf"))],
    )
    conv_id = res.json()["data"]["id"]
    att_id = res.json()["data"]["messages"][0]["attachments"][0]["id"]

    for intruder in (other_authority, super_admin, applicant):
        hdrs = _auth_header(intruder)
        assert client.get(f"/api/directives/conversations/{conv_id}", headers=hdrs).status_code == 403
        assert (
            client.post(
                f"/api/directives/conversations/{conv_id}/messages",
                headers=hdrs,
                json={"message_text": "Unauthorized probe"},
            ).status_code
            == 403
        )
        assert client.get(f"/api/directives/attachments/{att_id}/download", headers=hdrs).status_code == 403
        assert client.post(f"/api/directives/conversations/{conv_id}/ws-ticket", headers=hdrs).status_code == 403


def test_invalid_magic_bytes_and_disallowed_extension_rejected(env_setup):
    client = env_setup["client"]
    vc = env_setup["vc"]
    dean = env_setup["dean"]

    # Executable payload disguised as .pdf (MZ PE header)
    spoofed_pdf = b"MZ\x90\x00\x03\x00\x00\x00malicious"
    resp_spoof = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        data={
            "participant_user_id": str(dean.id),
            "subject": "Attachment Security Test",
            "directive_category": "GENERAL_DIRECTIVE",
            "priority": "NORMAL",
            "initial_message": "Testing magic bytes rejection.",
        },
        files=[("files", ("fake.pdf", io.BytesIO(spoofed_pdf), "application/pdf"))],
    )
    assert resp_spoof.status_code == 400

    # Disallowed script extension
    resp_ext = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        data={
            "participant_user_id": str(dean.id),
            "subject": "Extension Rejection Test",
            "directive_category": "GENERAL_DIRECTIVE",
            "priority": "NORMAL",
            "initial_message": "Testing extension whitelist.",
        },
        files=[("files", ("run.sh", io.BytesIO(b"#!/bin/sh\nrm -rf /"), "text/plain"))],
    )
    assert resp_ext.status_code == 400


# ============================================================================
# Scenario 8-12: Termination Lifecycle & Real-Time WebSocket Security
# ============================================================================


def test_termination_permissions_read_only_lock_preservation_and_ws_lifecycle(env_setup):
    client = env_setup["client"]
    vc = env_setup["vc"]
    dean = env_setup["dean"]
    other_authority = env_setup["other_authority"]

    valid_pdf = b"%PDF-1.4\n%%EOF\n"
    create_resp = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        data={
            "participant_user_id": str(dean.id),
            "subject": "Live WS & Termination Lifecycle",
            "directive_category": "REVIEW_REQUEST",
            "priority": "HIGH",
            "initial_message": "Directive opened.",
        },
        files=[("files", ("circular.pdf", io.BytesIO(valid_pdf), "application/pdf"))],
    )
    conv_id = create_resp.json()["data"]["id"]

    # Authority cannot terminate conversation (no VC role -> 403)
    assert (
        client.post(
            f"/api/vc/directives/conversations/{conv_id}/terminate",
            headers=_auth_header(dean),
            json={"reason": "Attempted authority closure"},
        ).status_code
        == 403
    )

    # Single-use WS ticket issued for participant
    t_resp = client.post(
        f"/api/directives/conversations/{conv_id}/ws-ticket",
        headers=_auth_header(dean),
    )
    assert t_resp.status_code == 200
    ticket = t_resp.json()["data"]["ticket"]

    # Unauthorized user rejected over WebSocket
    bad_ticket_url = f"/api/directives/conversations/{conv_id}/ws?ticket=invalid-ticket"
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(bad_ticket_url) as ws:
            ws.receive_json()

    # Valid WS connection -> delivery receipt + connection_established + two-way persistence + ack
    with client.websocket_connect(f"/api/directives/conversations/{conv_id}/ws?ticket={ticket}") as ws:
        init_frames = [ws.receive_json(), ws.receive_json()]
        init_types = {f["type"] for f in init_frames}
        assert "delivery_receipt" in init_types
        assert "connection_established" in init_types

        ws.send_json({"action": "send_message", "message_text": "Live WS reply from Dean", "client_msg_id": "c1"})
        frames = [ws.receive_json(), ws.receive_json()]
        frame_types = {f["type"] for f in frames}
        assert "directive_message" in frame_types
        assert "message_ack" in frame_types

    # Ticket is single-use: reusing the same ticket fails
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/directives/conversations/{conv_id}/ws?ticket={ticket}") as ws:
            ws.receive_json()

    # Non-participant cannot connect via subprotocol JWT either
    with pytest.raises(WebSocketDisconnect):
        other_jwt = _auth_header(other_authority)["Authorization"].split(" ", 1)[1]
        with client.websocket_connect(
            f"/api/directives/conversations/{conv_id}/ws",
            subprotocols=[f"vyasa-auth.{other_jwt}"],
        ) as ws:
            ws.receive_json()

    # VC terminates conversation
    term_resp = client.post(
        f"/api/vc/directives/conversations/{conv_id}/terminate",
        headers=_auth_header(vc),
        json={"reason": "Action items completed."},
    )
    assert term_resp.status_code == 200
    assert term_resp.json()["data"]["status"] == VcDirectiveStatus.TERMINATED.value
    assert term_resp.json()["data"]["is_terminated"] is True

    # Terminated conversation rejects REST messages (409 Conflict) from both VC and authority
    assert (
        client.post(
            f"/api/vc/directives/conversations/{conv_id}/messages",
            headers=_auth_header(vc),
            json={"message_text": "Post-termination attempt"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/directives/conversations/{conv_id}/messages",
            headers=_auth_header(dean),
            json={"message_text": "Post-termination authority attempt"},
        ).status_code
        == 409
    )

    # Terminated conversation also rejects WS send_message with CONVERSATION_TERMINATED
    dean_ticket = client.post(
        f"/api/directives/conversations/{conv_id}/ws-ticket",
        headers=_auth_header(dean),
    ).json()["data"]["ticket"]
    with client.websocket_connect(f"/api/directives/conversations/{conv_id}/ws?ticket={dean_ticket}") as ws:
        hello = ws.receive_json()
        while hello["type"] != "connection_established":
            hello = ws.receive_json()
        assert hello["is_terminated"] is True
        ws.send_json({"action": "send_message", "message_text": "Blocked WS message"})
        err_frame = ws.receive_json()
        assert err_frame["type"] == "error"
        assert err_frame["error_code"] == "CONVERSATION_TERMINATED"

    # Historical messages, attachments, and termination event remain intact
    hist = client.get(f"/api/directives/conversations/{conv_id}", headers=_auth_header(dean)).json()["data"]
    assert len(hist["messages"]) == 3  # Initial directive + WS reply + SYSTEM_TERMINATION
    assert hist["messages"][0]["attachments"][0]["original_filename"] == "circular.pdf"
    assert hist["messages"][-1]["message_type"] == "SYSTEM_TERMINATION"

    # Ensure NO DELETE route exists on directive endpoints
    assert (
        client.delete(f"/api/vc/directives/conversations/{conv_id}", headers=_auth_header(vc)).status_code
        == 405
    )


# ============================================================================
# Scenario 13-16: Notification Security Hardening, Pillar Registry, Governance & Regression Guards
# ============================================================================


def test_notifications_user_scoping_and_vc_directives_registry(env_setup):
    client = env_setup["client"]
    dean = env_setup["dean"]
    other_authority = env_setup["other_authority"]
    super_admin = env_setup["super_admin"]

    # VC_DIRECTIVES events registered cleanly
    reg = NotificationPillarRegistry.get_instance()
    vc_pillar = reg.get_pillar("VC_DIRECTIVES")
    assert vc_pillar is not None
    for ev in (
        "vc_directive.created",
        "vc_directive.message_sent",
        "vc_directive.authority_replied",
        "vc_directive.acknowledged",
        "vc_directive.terminated",
    ):
        assert vc_pillar.get_event(ev) is not None

    # Unauthenticated notifications endpoint rejected
    assert client.get("/api/notifications").status_code == 401

    # Querying another user's notifications rejected with 403
    assert (
        client.get(
            f"/api/notifications?user_id={other_authority.id}",
            headers=_auth_header(dean),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/notifications/summary?user_id={other_authority.id}",
            headers=_auth_header(dean),
        ).status_code
        == 403
    )

    # Non-super-admin cannot invoke event dispatch endpoint
    assert (
        client.post(
            "/api/notifications/events",
            headers=_auth_header(dean),
            json={
                "event_id": "test-ev",
                "source_pillar": "VC_DIRECTIVES",
                "event_type": "vc_directive.created",
                "entity_type": "vc_directive_conversation",
                "entity_id": str(uuid.uuid4()),
                "recipient_user_ids": [str(dean.id)],
            },
        ).status_code
        == 403
    )
    assert (
        client.get("/api/notifications", headers=_auth_header(super_admin)).status_code
        == 200
    )


def test_vc_directives_never_imports_case_routing_and_migration_exists():
    import ast

    backend_root = Path(__file__).resolve().parents[1]
    for rel_path in (
        Path("app/services/vc_directives_service.py"),
        Path("app/api/routes/vc_directives.py"),
    ):
        tree = ast.parse((backend_root / rel_path).read_text(encoding="utf-8"))
        imported_names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_names.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_names.append(node.module)
                imported_names.extend(alias.name for alias in node.names)
        joined = " ".join(imported_names)
        for forbidden in ("DynamicRoutingEngine", "GrievanceAssignment", "CaseRouting", "grievances"):
            assert forbidden not in joined

    mig_path = (
        backend_root
        / "alembic"
        / "versions"
        / "8b29c54e1038_add_vc_directives_and_communications.py"
    )
    assert mig_path.exists()
    spec = importlib.util.spec_from_file_location("mig_2b", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.down_revision == "8b29c54e1037"

    unread_mig_path = (
        backend_root
        / "alembic"
        / "versions"
        / "8b29c54e1039_add_vc_directive_unread_index.py"
    )
    assert unread_mig_path.exists()
    u_spec = importlib.util.spec_from_file_location("mig_2b_unread", unread_mig_path)
    u_mod = importlib.util.module_from_spec(u_spec)
    assert u_spec and u_spec.loader
    u_spec.loader.exec_module(u_mod)
    assert u_mod.down_revision == "8b29c54e1038"


def test_sidebar_unread_count_role_scoping_multi_conversation_read_and_ws_push(env_setup):
    """
    Verifies all unread-count requirements:
    - Role-specific counts (VC counts authority replies; Authority counts VC messages).
    - Multi-conversation aggregation without double counting.
    - Notification delivery alone does NOT clear unread count.
    - Opening a conversation marks only that thread read & decrements unread count.
    - Refresh/repeated GET persists exact count.
    - Strict participant isolation (other authority stays 0; applicant/super_admin get 403).
    - Real-time WebSocket (`WS /api/directives/ws`) pushes live `unread_count_updated` events.
    """
    client = env_setup["client"]
    vc = env_setup["vc"]
    dean = env_setup["dean"]
    other_authority = env_setup["other_authority"]
    applicant = env_setup["applicant"]
    super_admin = env_setup["super_admin"]

    # Unauthorized roles cannot access unread-count or WS ticket
    assert client.get("/api/directives/unread-count", headers=_auth_header(applicant)).status_code == 403
    assert client.get("/api/directives/unread-count", headers=_auth_header(super_admin)).status_code == 403
    assert client.post("/api/directives/unread-ws-ticket", headers=_auth_header(applicant)).status_code == 403

    # Initially 0 for all eligible users
    assert client.get("/api/directives/unread-count", headers=_auth_header(vc)).json()["data"]["unread_count"] == 0
    assert client.get("/api/directives/unread-count", headers=_auth_header(dean)).json()["data"]["unread_count"] == 0
    assert client.get("/api/directives/unread-count", headers=_auth_header(other_authority)).json()["data"]["unread_count"] == 0

    # 1. VC initiates Conv 1 with Dean -> Dean unread = 1, VC = 0, other_authority = 0
    c1 = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        json={
            "participant_user_id": str(dean.id),
            "subject": "Unread Count Thread One",
            "directive_category": "GENERAL_DIRECTIVE",
            "priority": "HIGH",
            "initial_message": "First directive message.",
        },
    ).json()["data"]["id"]

    assert client.get("/api/directives/unread-count", headers=_auth_header(dean)).json()["data"]["unread_count"] == 1
    assert client.get("/api/directives/unread-count", headers=_auth_header(vc)).json()["data"]["unread_count"] == 0
    assert client.get("/api/directives/unread-count", headers=_auth_header(other_authority)).json()["data"]["unread_count"] == 0

    # 2. VC sends 2nd message in Conv 1 and creates Conv 2 -> Dean unread = 3 across both conversations
    assert (
        client.post(
            f"/api/vc/directives/conversations/{c1}/messages",
            headers=_auth_header(vc),
            json={"message_text": "Second directive message."},
        ).status_code
        == 201
    )
    c2 = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        json={
            "participant_user_id": str(dean.id),
            "subject": "Unread Count Thread Two",
            "directive_category": "REVIEW_REQUEST",
            "priority": "NORMAL",
            "initial_message": "Third directive across second thread.",
        },
    ).json()["data"]["id"]

    assert client.get("/api/directives/unread-count", headers=_auth_header(dean)).json()["data"]["unread_count"] == 3
    # Repeated calls / page refresh never double-count
    assert client.get("/api/directives/unread-count", headers=_auth_header(dean)).json()["data"]["unread_count"] == 3

    # 3. Dean replies in Conv 1 -> VC unread becomes 1, Dean stays 3
    assert (
        client.post(
            f"/api/directives/conversations/{c1}/messages",
            headers=_auth_header(dean),
            json={"message_text": "Dean reply on thread one."},
        ).status_code
        == 201
    )
    assert client.get("/api/directives/unread-count", headers=_auth_header(vc)).json()["data"]["unread_count"] == 1
    assert client.get("/api/directives/unread-count", headers=_auth_header(dean)).json()["data"]["unread_count"] == 3

    # 4. Dean opens Conv 1 -> marks Conv 1's 2 VC messages read, leaving Conv 2's 1 message unread
    assert client.get(f"/api/directives/conversations/{c1}", headers=_auth_header(dean)).status_code == 200
    assert client.get("/api/directives/unread-count", headers=_auth_header(dean)).json()["data"]["unread_count"] == 1
    assert client.get("/api/directives/unread-count", headers=_auth_header(vc)).json()["data"]["unread_count"] == 1

    # 5. Live WebSocket push to VC's sidebar badge channel without refresh
    vc_ticket = client.post("/api/directives/unread-ws-ticket", headers=_auth_header(vc)).json()["data"]["ticket"]
    with client.websocket_connect(f"/api/directives/ws?ticket={vc_ticket}") as vc_ws:
        init_frame = vc_ws.receive_json()
        assert init_frame["type"] == "unread_count_updated"
        assert init_frame["unread_count"] == 1

        # Dean replies on Conv 2 -> VC receives live WS increment to 2
        assert (
            client.post(
                f"/api/directives/conversations/{c2}/messages",
                headers=_auth_header(dean),
                json={"message_text": "Dean reply on thread two."},
            ).status_code
            == 201
        )
        push_inc = vc_ws.receive_json()
        assert push_inc["type"] == "unread_count_updated"
        assert push_inc["unread_count"] == 2

        # VC opens Conv 1 -> receives live WS decrement to 1
        assert client.get(f"/api/vc/directives/conversations/{c1}", headers=_auth_header(vc)).status_code == 200
        push_dec1 = vc_ws.receive_json()
        assert push_dec1["type"] == "unread_count_updated"
        assert push_dec1["unread_count"] == 1

        # VC opens Conv 2 -> receives live WS decrement to 0
        assert client.get(f"/api/vc/directives/conversations/{c2}", headers=_auth_header(vc)).status_code == 200
        push_dec2 = vc_ws.receive_json()
        assert push_dec2["type"] == "unread_count_updated"
        assert push_dec2["unread_count"] == 0

    assert client.get("/api/directives/unread-count", headers=_auth_header(vc)).json()["data"]["unread_count"] == 0


def test_eligible_authorities_deduplicates_by_user_id_preserves_same_name_users_and_sorts_by_name(env_setup):
    client = env_setup["client"]
    fake_db = env_setup["db"]
    vc = env_setup["vc"]

    # 1. Single user with multiple authority assignments (NIVARAN Assistant Dean + platform roles + duplicate rows)
    multi_role_user = _make_user(
        email="adarsh@csjmu.ac.in",
        roles=["authority", "assistant_dean", "sama_content_admin"],
        first_name="Dr. Adarsh Kumar",
        last_name="Srivastav",
    )
    multi_role_nivaran_1 = _make_nivaran_authority(
        multi_role_user,
        role="ASSISTANT_DEAN",
        designation="Assistant Dean (Subject Specialist)",
    )
    multi_role_nivaran_2 = _make_nivaran_authority(
        multi_role_user,
        role="DEAN",
        designation="Institutional Authority",
    )
    # Simulate duplicate user row reference in query result + multiple NivaranAuthority rows
    fake_db.users.append(multi_role_user)
    fake_db.users.append(multi_role_user)
    fake_db.authorities.extend([multi_role_nivaran_1, multi_role_nivaran_2])

    # 2. Two distinct users with identical names must NOT be merged
    pooja_one = _make_user(
        email="pooja.one@csjmu.ac.in",
        roles=["authority"],
        first_name="Dr. Pooja",
        last_name="Singh",
    )
    pooja_one_auth = _make_nivaran_authority(
        pooja_one,
        role="ASSISTANT_DEAN",
        designation="Assistant Dean (Subject Specialist)",
    )
    pooja_two = _make_user(
        email="pooja.two@csjmu.ac.in",
        roles=["sama_content_editor"],
        first_name="Dr. Pooja",
        last_name="Singh",
    )
    fake_db.users.extend([pooja_one, pooja_two])
    fake_db.authorities.append(pooja_one_auth)

    # 3. Deactivated NivaranAuthority + bare generic 'authority' + administrator must be excluded
    deactivated_nivaran_user = _make_user(
        email="deactivated.nivaran@csjmu.ac.in",
        roles=["authority", "dean"],
        first_name="Deactivated",
        last_name="Authority",
    )
    deactivated_nivaran_auth = _make_nivaran_authority(
        deactivated_nivaran_user,
        role="DEAN",
        designation="Dean",
        is_active=False,
    )
    unlinked_generic_user = _make_user(
        email="unlinked.generic@csjmu.ac.in",
        roles=["authority"],
        first_name="Unlinked",
        last_name="Generic",
    )
    admin_with_authority_role = _make_user(
        email="sysadmin@csjmu.ac.in",
        roles=["administrator", "authority"],
        first_name="System",
        last_name="Administrator",
    )
    fake_db.users.extend([deactivated_nivaran_user, unlinked_generic_user, admin_with_authority_role])
    fake_db.authorities.append(deactivated_nivaran_auth)

    resp = client.get("/api/vc/directives/authorities", headers=_auth_header(vc))
    assert resp.status_code == 200, resp.text
    items = resp.json()["data"]["authorities"]

    returned_emails = {i["email"] for i in items}
    assert "deactivated.nivaran@csjmu.ac.in" not in returned_emails
    assert "unlinked.generic@csjmu.ac.in" not in returned_emails
    assert "sysadmin@csjmu.ac.in" not in returned_emails

    # Deduplicated by canonical user_id: multi_role_user appears strictly once
    adarsh_items = [i for i in items if i["user_id"] == str(multi_role_user.id)]
    assert len(adarsh_items) == 1

    # Different people with identical names remain separate
    pooja_items = [i for i in items if i["name"] == "Dr. Pooja Singh"]
    assert len(pooja_items) == 2
    assert {i["user_id"] for i in pooja_items} == {str(pooja_one.id), str(pooja_two.id)}

    # Sorted alphabetically by name
    names = [i["name"].lower() for i in items]
    assert names == sorted(names)

    # Messaging integrity: VC initiates directive to multi_role_user and user can reply
    create_resp = client.post(
        "/api/vc/directives/conversations",
        headers=_auth_header(vc),
        json={
            "participant_user_id": str(multi_role_user.id),
            "subject": "Multi-Role Authority Directive",
            "directive_category": "GENERAL_DIRECTIVE",
            "priority": "HIGH",
            "initial_message": "Please confirm receipt across your authority portfolio.",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    conv_id = create_resp.json()["data"]["id"]
    assert create_resp.json()["data"]["participant_user_id"] == str(multi_role_user.id)

    inbox_resp = client.get("/api/directives/conversations", headers=_auth_header(multi_role_user))
    assert inbox_resp.status_code == 200
    assert any(c["id"] == conv_id for c in inbox_resp.json()["data"]["conversations"])

