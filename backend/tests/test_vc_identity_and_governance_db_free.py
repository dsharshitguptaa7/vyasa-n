"""
Database-free test suite for Phase 2A: VC Identity, Authentication & Super Admin Account Governance.

Covers all 10 mandatory verification scenarios:
1. Super Admin can create a VC account.
2. VC can log in using Login ID and password.
3. VC login does not trigger TOTP.
4. Existing email-based login continues working.
5. Non-Super Admin cannot manage VC accounts.
6. Disabled VC cannot log in (and active sessions are invalidated).
7. Credential reset invalidates old sessions (REST & WebSocket token_version check).
8. VC cannot access Super Admin endpoints.
9. VC cannot access Dean-only / case-routing operations.
10. Existing authority & Super Admin TOTP requirements remain functional.
"""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch
import uuid

from fastapi.testclient import TestClient
import pytest

from app.api.dependencies import get_db, is_token_version_valid, require_vice_chancellor
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token, decode_access_token, hash_password
from app.main import app
from app.models.audit import AuditLog
from app.models.role import Role
from app.models.user import User
from app.services.seed_service import (
    INITIAL_PERMISSIONS,
    INITIAL_ROLES,
    ROLE_PERMISSION_MAP,
    VC_ONLY_PERMISSIONS,
)
from app.services.two_factor_service import TwoFactorService


def _make_role(name: str) -> Role:
    return Role(id=uuid.uuid4(), name=name, is_system=True)


def _make_user(
    *,
    email: str,
    login_id: str | None = None,
    password: str = "ValidPass123!",
    roles: list[str] | None = None,
    is_active: bool = True,
    is_deleted: bool = False,
    must_change_password: bool = False,
    token_version: int = 1,
    first_name: str = "Test",
    last_name: str = "User",
) -> User:
    now = datetime.now(timezone.utc)
    u = User(
        id=uuid.uuid4(),
        email=email,
        login_id=login_id,
        password_hash=hash_password(password),
        first_name=first_name,
        last_name=last_name,
        is_active=is_active,
        is_verified=True,
        is_deleted=is_deleted,
        must_change_password=must_change_password,
        token_version=token_version,
        created_at=now,
        updated_at=now,
    )
    u.roles = [_make_role(r) for r in (roles or [])]
    return u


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


class _FakeDb:
    """Minimal in-memory SQLAlchemy Session mock for DB-free API & service tests."""

    def __init__(self, users: list[User] | None = None, roles: list[Role] | None = None):
        self.users: list[User] = list(users or [])
        self.roles: list[Role] = list(roles or [_make_role("super_admin"), _make_role("vice_chancellor"), _make_role("applicant"), _make_role("authority")])
        self.added: list[object] = []
        self.audit_logs: list[AuditLog] = []
        self.active_authority_user_ids: set[uuid.UUID] = set()
        self.rate_limited_identifiers: set[str] = set()

    def add(self, obj):
        self.added.append(obj)
        if isinstance(obj, User) and obj not in self.users:
            self.users.append(obj)
        elif isinstance(obj, AuditLog):
            self.audit_logs.append(obj)

    def flush(self, objects=None):
        now = datetime.now(timezone.utc)
        for u in self.users:
            if not getattr(u, "id", None):
                u.id = uuid.uuid4()
            if not getattr(u, "created_at", None):
                u.created_at = now
            if not getattr(u, "updated_at", None):
                u.updated_at = now
            if getattr(u, "token_version", None) is None:
                u.token_version = 1

    def commit(self):
        self.flush()

    def refresh(self, obj):
        self.flush()

    def rollback(self):
        pass

    def scalar(self, stmt):
        return None

    def _find_user_by_id(self, uid: uuid.UUID) -> User | None:
        for u in self.users:
            if u.id == uid:
                return u
        return None


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ============================================================================
# 1. Schema, Migration & Seeding Verification
# ============================================================================


def test_user_model_and_alembic_migration_for_vc_identity():
    cols = set(User.__table__.columns.keys())
    assert {"login_id", "token_version"}.issubset(cols)
    assert User.__table__.columns["login_id"].nullable is True
    assert User.__table__.columns["token_version"].nullable is False

    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "8b29c54e1037_add_vc_identity_login_id_and_token_version.py"
    )
    assert mig_path.exists()
    spec = importlib.util.spec_from_file_location("mig_1037", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1037"
    assert mod.down_revision == "8b29c54e1036"


def test_vc_role_and_permission_isolation_in_seed_definitions():
    role_names = {r["name"] for r in INITIAL_ROLES}
    perm_names = {p["name"] for p in INITIAL_PERMISSIONS}

    assert "vice_chancellor" in role_names
    assert "vc:accounts:manage" in perm_names
    for p in VC_ONLY_PERMISSIONS:
        assert p in perm_names

    vc_perms = set(ROLE_PERMISSION_MAP["vice_chancellor"])
    super_admin_perms = set(ROLE_PERMISSION_MAP["super_admin"])
    admin_perms = set(ROLE_PERMISSION_MAP["administrator"])

    # VC-specific permissions assigned ONLY to vice_chancellor
    assert vc_perms == set(VC_ONLY_PERMISSIONS)
    assert vc_perms.isdisjoint(super_admin_perms)
    assert vc_perms.isdisjoint(admin_perms)

    # vc:accounts:manage assigned EXCLUSIVELY to super_admin
    assert "vc:accounts:manage" in super_admin_perms
    assert "vc:accounts:manage" not in vc_perms
    assert "vc:accounts:manage" not in admin_perms
    for role_name, perms in ROLE_PERMISSION_MAP.items():
        if role_name != "super_admin":
            assert "vc:accounts:manage" not in perms


# ============================================================================
# 2. Super Admin VC Account Management Endpoints (Tests 1, 5, 6, 7)
# ============================================================================


def test_01_super_admin_can_create_vc_account_and_list_without_credential_leak(client):
    super_admin = _make_user(email="sadmin@csjmu.ac.in", roles=["super_admin"])
    fake_db = _FakeDb(users=[super_admin])
    vc_role = next(r for r in fake_db.roles if r.name == "vice_chancellor")

    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db
    sadmin_token = create_access_token({"sub": str(super_admin.id), "roles": ["super_admin"], "tv": 1})

    def fake_execute(stmt):
        sql = str(stmt)
        if "FROM users" in sql and "WHERE users.id" in sql:
            return _FakeResult([super_admin])
        if "JOIN user_roles" in sql:
            vcs = [u for u in fake_db.users if any(r.name == "vice_chancellor" for r in u.roles) and not u.is_deleted]
            return _FakeResult(vcs)
        return _FakeResult([])

    def fake_scalar(stmt):
        sql = str(stmt)
        if "FROM roles" in sql:
            return vc_role
        return None

    fake_db.execute = fake_execute
    fake_db.scalar = fake_scalar

    # Create VC account with auto-generated password
    create_res = client.post(
        "/api/admin/vc/accounts",
        headers={"Authorization": f"Bearer {sadmin_token}"},
        json={
            "full_name": "Prof. Vinay Kumar Pathak",
            "email": "vc@csjmu.ac.in",
            "login_id": "VC-CSJMU-01",
            "phone": "0512-2581280",
        },
    )
    assert create_res.status_code == 201
    body = create_res.json()
    assert body["success"] is True
    created_acc = body["data"]["account"]
    assert created_acc["login_id"] == "VC-CSJMU-01"
    assert created_acc["email"] == "vc@csjmu.ac.in"
    assert created_acc["roles"] == ["vice_chancellor"]
    assert created_acc["token_version"] == 1
    assert "password_hash" not in created_acc
    assert body["data"]["generated_temporary_password"]
    assert any(a.action == "CREATE_VC_ACCOUNT" for a in fake_db.audit_logs)

    # List endpoint must never return passwords or password_hash
    list_res = client.get(
        "/api/admin/vc/accounts",
        headers={"Authorization": f"Bearer {sadmin_token}"},
    )
    assert list_res.status_code == 200
    listed = list_res.json()["data"]["accounts"]
    assert len(listed) == 1
    assert "password_hash" not in listed[0]
    assert "generated_temporary_password" not in listed[0]


def test_05_non_super_admin_cannot_manage_vc_accounts(client):
    vc_user = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    dean_user = _make_user(email="dean@csjmu.ac.in", roles=["authority"])
    applicant_user = _make_user(email="scholar@csjmu.ac.in", roles=["applicant"])

    for caller, role_name in [
        (vc_user, "vice_chancellor"),
        (dean_user, "authority"),
        (applicant_user, "applicant"),
    ]:
        fake_db = _FakeDb(users=[caller])
        fake_db.execute = lambda stmt, u=caller: _FakeResult([u])
        app.dependency_overrides[get_db] = lambda db=fake_db: db
        app.dependency_overrides[core_get_db] = lambda db=fake_db: db
        tok = create_access_token({"sub": str(caller.id), "roles": [role_name], "tv": 1})

        assert client.get("/api/admin/vc/accounts", headers={"Authorization": f"Bearer {tok}"}).status_code == 403
        assert (
            client.post(
                "/api/admin/vc/accounts",
                headers={"Authorization": f"Bearer {tok}"},
                json={"full_name": "X Y", "email": "x@csjmu.ac.in", "login_id": "VC-X"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/admin/vc/accounts/{vc_user.id}/disable",
                headers={"Authorization": f"Bearer {tok}"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/admin/vc/accounts/{vc_user.id}/reactivate",
                headers={"Authorization": f"Bearer {tok}"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/admin/vc/accounts/{vc_user.id}/reset-credentials",
                headers={"Authorization": f"Bearer {tok}"},
            ).status_code
            == 403
        )


# ============================================================================
# 3. Authentication, No-TOTP VC Exemption, Rate Limit & Session Invalidation (Tests 2, 3, 4, 6, 7, 10)
# ============================================================================


def test_02_03_vc_login_with_login_id_succeeds_without_totp(client):
    vc_user = _make_user(
        email="vc@csjmu.ac.in",
        login_id="VC-CSJMU-01",
        password="VcStrongPassword123!",
        roles=["vice_chancellor"],
        first_name="Vinay",
        last_name="Pathak",
    )
    fake_db = _FakeDb(users=[vc_user])
    fake_db.execute = lambda stmt: _FakeResult([vc_user])
    fake_db.scalar = lambda stmt: 0  # no NivaranAuthority rows
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    assert TwoFactorService.is_2fa_mandatory_for_user(vc_user, fake_db) is False

    with (
        patch("app.api.routes.auth.TwoFactorService.is_rate_limited", return_value=False),
        patch("app.api.routes.auth.TwoFactorService.record_attempt"),
        patch("app.api.routes.auth.AuthoritySecurityEmailService.handle_successful_authority_login"),
    ):
        res = client.post(
            "/api/auth/login",
            json={"login_id": "vc-csjmu-01", "password": "VcStrongPassword123!"},
        )

    assert res.status_code == 200
    data = res.json()
    assert data["requires_two_factor"] is False
    assert data["requires_password_change"] is False
    assert data["access_token"]
    assert data["user"]["login_id"] == "VC-CSJMU-01"
    assert data["user"]["roles"] == ["vice_chancellor"]

    decoded = decode_access_token(data["access_token"])
    assert decoded is not None
    assert decoded["tv"] == 1
    assert decoded["login_id"] == "VC-CSJMU-01"


def test_04_10_existing_email_login_and_authority_super_admin_totp_intact(client):
    applicant = _make_user(
        email="scholar@csjmu.ac.in",
        password="ScholarPass123!",
        roles=["applicant"],
    )
    authority_user = _make_user(
        email="dean@csjmu.ac.in",
        password="DeanPass123!",
        roles=["authority"],
    )
    super_admin = _make_user(
        email="sadmin@csjmu.ac.in",
        password="AdminPass123!",
        roles=["super_admin"],
    )

    fake_db = _FakeDb(users=[applicant, authority_user, super_admin])

    # 1. TOTP mandatory checks remain strict for authority & super_admin
    fake_db.scalar = lambda stmt: 0
    assert TwoFactorService.is_2fa_mandatory_for_user(authority_user, fake_db) is True
    assert TwoFactorService.is_2fa_mandatory_for_user(super_admin, fake_db) is True

    # 2. Email login works for applicant directly
    fake_db.execute = lambda stmt: _FakeResult([applicant])
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db
    with (
        patch("app.api.routes.auth.TwoFactorService.is_rate_limited", return_value=False),
        patch("app.api.routes.auth.TwoFactorService.record_attempt"),
    ):
        res_app = client.post(
            "/api/auth/login",
            json={"email": "scholar@csjmu.ac.in", "password": "ScholarPass123!"},
        )
    assert res_app.status_code == 200
    assert res_app.json()["access_token"]

    # 3. Email login for authority still enforces 2FA challenge
    fake_db.execute = lambda stmt: _FakeResult([authority_user])
    fake_db.scalar = lambda stmt: None  # no UserTwoFactorAuth enrolled yet
    mock_challenge = MagicMock(id=uuid.uuid4())
    with (
        patch("app.api.routes.auth.TwoFactorService.is_rate_limited", return_value=False),
        patch("app.api.routes.auth.TwoFactorService.record_attempt"),
        patch("app.api.routes.auth.TwoFactorService.create_challenge", return_value=mock_challenge),
    ):
        res_auth = client.post(
            "/api/auth/login",
            json={"email": "dean@csjmu.ac.in", "password": "DeanPass123!"},
        )
    assert res_auth.status_code == 200
    assert res_auth.json()["requires_two_factor"] is True
    assert res_auth.json()["two_factor_setup_required"] is True
    assert res_auth.json()["access_token"] is None


def test_06_07_disable_and_credential_reset_invalidate_old_sessions(client):
    sadmin = _make_user(email="sadmin@csjmu.ac.in", roles=["super_admin"])
    vc_user = _make_user(
        email="vc@csjmu.ac.in",
        login_id="VC-01",
        password="InitialVcPass123!",
        roles=["vice_chancellor"],
        token_version=1,
    )
    fake_db = _FakeDb(users=[sadmin, vc_user])
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    sadmin_token = create_access_token({"sub": str(sadmin.id), "roles": ["super_admin"], "tv": 1})
    old_vc_token = create_access_token({"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 1})

    def _exec_by_sub(stmt):
        sql = str(stmt)
        if str(sadmin.id) in str(stmt.compile().params.values()):
            return _FakeResult([sadmin])
        if str(vc_user.id) in str(stmt.compile().params.values()):
            return _FakeResult([vc_user])
        return _FakeResult([vc_user])

    fake_db.execute = _exec_by_sub

    # Old VC token works before reset/disable
    assert is_token_version_valid({"tv": 1}, vc_user) is True
    me_ok = client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_vc_token}"})
    assert me_ok.status_code == 200

    # Reset credentials -> increments token_version to 2
    reset_res = client.post(
        f"/api/admin/vc/accounts/{vc_user.id}/reset-credentials",
        headers={"Authorization": f"Bearer {sadmin_token}"},
        json={"new_password": "RotatedVcPass456!", "reason": "Routine rotation"},
    )
    assert reset_res.status_code == 200
    assert reset_res.json()["data"]["sessions_invalidated"] is True
    assert vc_user.token_version == 2

    # Old token (tv=1) is rejected on REST & WebSocket token_version check
    assert is_token_version_valid({"tv": 1}, vc_user) is False
    assert is_token_version_valid({}, vc_user) is False  # legacy token without tv also rejected once tv > 1
    assert is_token_version_valid({"tv": 2}, vc_user) is True
    me_revoked = client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_vc_token}"})
    assert me_revoked.status_code == 401
    verify_revoked = client.post("/api/auth/verify", json={"token": old_vc_token})
    assert verify_revoked.json()["valid"] is False

    # Disable VC -> blocks login and increments token_version to 3
    dis_res = client.patch(
        f"/api/admin/vc/accounts/{vc_user.id}/disable",
        headers={"Authorization": f"Bearer {sadmin_token}"},
        json={"reason": "Administrative hold"},
    )
    assert dis_res.status_code == 200
    assert vc_user.is_active is False
    assert vc_user.token_version == 3

    with (
        patch("app.api.routes.auth.TwoFactorService.is_rate_limited", return_value=False),
        patch("app.api.routes.auth.TwoFactorService.record_attempt"),
    ):
        login_disabled = client.post(
            "/api/auth/login",
            json={"login_id": "VC-01", "password": "RotatedVcPass456!"},
        )
    assert login_disabled.status_code == 403

    # Reactivate VC -> login succeeds with rotated password
    react_res = client.patch(
        f"/api/admin/vc/accounts/{vc_user.id}/reactivate",
        headers={"Authorization": f"Bearer {sadmin_token}"},
    )
    assert react_res.status_code == 200
    assert vc_user.is_active is True


# ============================================================================
# 4. Strict Privilege Boundaries: VC vs Super Admin & Dean Routing (Tests 8 & 9)
# ============================================================================


def test_08_vc_cannot_access_super_admin_endpoints(client):
    vc_user = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    fake_db = _FakeDb(users=[vc_user])
    fake_db.execute = lambda stmt: _FakeResult([vc_user])
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    vc_token = create_access_token({"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 1})
    headers = {"Authorization": f"Bearer {vc_token}"}

    for method, path in [
        ("GET", "/api/admin/status"),
        ("GET", "/api/admin/modules"),
        ("GET", "/api/users"),
        ("GET", "/api/roles"),
        ("GET", "/api/permissions"),
        ("GET", "/api/admin/atharva/authorities"),
        ("GET", "/api/admin/vc/accounts"),
    ]:
        res = client.request(method, path, headers=headers)
        assert res.status_code == 403, f"Expected 403 for VC on {method} {path}, got {res.status_code}"


def test_09_vc_cannot_access_dean_routing_or_case_transfer_endpoints(client):
    vc_user = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    fake_db = _FakeDb(users=[vc_user])
    fake_db.execute = lambda stmt: _FakeResult([vc_user])
    fake_db.scalar = lambda stmt: None  # No NivaranAuthority record for VC
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    vc_token = create_access_token({"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 1})
    headers = {"Authorization": f"Bearer {vc_token}"}
    sample_id = uuid.uuid4()

    routing_endpoints = [
        ("GET", "/api/modules/atharva-veda/nivaran/dean/cases"),
        ("POST", f"/api/modules/atharva-veda/nivaran/manager/grievances/{sample_id}/review"),
        ("POST", f"/api/modules/atharva-veda/nivaran/assistant-dean/grievances/{sample_id}/forward"),
        ("POST", f"/api/modules/atharva-veda/nivaran/associate-dean/grievances/{sample_id}/forward"),
        ("POST", f"/api/modules/atharva-veda/nivaran/grievances/{sample_id}/escalate"),
        ("POST", "/api/modules/atharva-veda/nivaran/committees/direct"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/requests/{sample_id}/review"),
        ("POST", f"/api/admin/atharva/authorities/{sample_id}/transfer"),
    ]
    for method, path in routing_endpoints:
        res = client.request(method, path, headers=headers, json={})
        assert res.status_code == 403, f"Expected 403 for VC on {method} {path}, got {res.status_code}"


def test_institutional_jurisdiction_allows_dean_and_vc_denies_unauthorized(client):
    """
    Regression suite for Institutional Jurisdiction authorization fix:
    - DEAN (with active NivaranAuthority) -> Allowed on Executive Command Center & Reports.
    - VICE_CHANCELLOR (via existing `vice_chancellor` role without DEAN role) -> Allowed on Executive Command Center & Reports.
    - Other unauthorized authorities (ASSISTANT_DEAN, ASSOCIATE_DEAN, MANAGER, unassigned authority, applicant, super_admin) -> Denied (403).
    - Dean-only routing/queue endpoints -> VC remains Denied (403).
    """
    from fastapi import HTTPException
    from app.modules.atharva_veda.nivaran.dependencies import (
        require_atharva_dean,
        require_atharva_dean_or_vc,
    )
    from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
    from app.modules.atharva_veda.nivaran.models.enums import NivaranRole

    vc_user = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    dean_user = _make_user(email="dean@csjmu.ac.in", roles=["authority", "dean"])
    dean_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=dean_user.id,
        role=NivaranRole.DEAN,
        designation="Dean, Research & Development",
        department="R&D",
        is_active=True,
    )
    asst_user = _make_user(email="asst@csjmu.ac.in", roles=["authority", "assistant_dean"])
    asst_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=asst_user.id,
        role=NivaranRole.ASSISTANT_DEAN,
        designation="Assistant Dean",
        department="Academics",
        is_active=True,
    )
    assoc_user = _make_user(email="assoc@csjmu.ac.in", roles=["authority", "associate_dean"])
    assoc_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=assoc_user.id,
        role=NivaranRole.ASSOCIATE_DEAN,
        designation="Associate Dean",
        department="Hostel",
        is_active=True,
    )
    manager_user = _make_user(email="mgr@csjmu.ac.in", roles=["authority", "manager"])
    manager_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=manager_user.id,
        role=NivaranRole.MANAGER,
        designation="Grievance Manager",
        department="Triage",
        is_active=True,
    )
    applicant_user = _make_user(email="scholar@csjmu.ac.in", roles=["applicant"])
    sadmin_user = _make_user(email="sadmin@csjmu.ac.in", roles=["super_admin"])

    auth_map = {
        dean_user.id: dean_auth,
        asst_user.id: asst_auth,
        assoc_user.id: assoc_auth,
        manager_user.id: manager_auth,
    }
    user_map = {
        u.id: u
        for u in (vc_user, dean_user, asst_user, assoc_user, manager_user, applicant_user, sadmin_user)
    }

    fake_db = _FakeDb(users=list(user_map.values()))

    def _scalar_dispatch(stmt):
        params = [str(v) for v in stmt.compile().params.values()]
        for uid, auth_rec in auth_map.items():
            if str(uid) in params:
                return auth_rec
        return None

    def _exec_dispatch(stmt):
        params = [str(v) for v in stmt.compile().params.values()]
        for uid, u_obj in user_map.items():
            if str(uid) in params:
                return _FakeResult([u_obj])
        return _FakeResult([])

    fake_db.scalar = _scalar_dispatch
    fake_db.execute = _exec_dispatch

    # Direct dependency checks: Dean & VC Allowed; VC has no Dean role or NivaranAuthority
    resolved_vc = require_atharva_dean_or_vc(current_user=vc_user, db=fake_db)
    assert resolved_vc.id == vc_user.id
    assert getattr(resolved_vc, "active_authority", None) is None
    assert "dean" not in {r.name.lower() for r in vc_user.roles}

    resolved_dean = require_atharva_dean_or_vc(current_user=dean_user, db=fake_db)
    assert resolved_dean.id == dean_user.id
    assert getattr(resolved_dean, "active_authority", None) is dean_auth

    # Dean-only dependency still rejects VC
    with pytest.raises(HTTPException) as vc_dean_only_exc:
        require_atharva_dean(current_user=vc_user, db=fake_db)
    assert vc_dean_only_exc.value.status_code == 403

    # Other roles rejected on require_atharva_dean_or_vc
    for denied_user in (asst_user, assoc_user, manager_user, applicant_user, sadmin_user):
        with pytest.raises(HTTPException) as exc_info:
            require_atharva_dean_or_vc(current_user=denied_user, db=fake_db)
        assert exc_info.value.status_code == 403

    # End-to-end HTTP checks on Executive Dashboard & Report Scopes endpoints
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    with (
        patch(
            "app.modules.atharva_veda.nivaran.router.DeanDashboardService.get_dashboard_data",
            return_value=MagicMock(model_dump=lambda: {"summary": {"total": 0}}),
        ),
        patch(
            "app.modules.atharva_veda.nivaran.router.get_available_report_scopes",
            return_value=MagicMock(model_dump=lambda: {"subject_clusters": []}),
        ),
    ):
        for allowed_u in (dean_user, vc_user):
            tok = create_access_token(
                {"sub": str(allowed_u.id), "roles": [r.name for r in allowed_u.roles], "tv": 1}
            )
            hdr = {"Authorization": f"Bearer {tok}"}
            assert client.get("/api/modules/atharva-veda/nivaran/dean/dashboard", headers=hdr).status_code == 200
            assert client.get("/api/modules/atharva-veda/nivaran/dean/reports/scopes", headers=hdr).status_code == 200

        for denied_u in (asst_user, assoc_user, manager_user, applicant_user, sadmin_user):
            tok = create_access_token(
                {"sub": str(denied_u.id), "roles": [r.name for r in denied_u.roles], "tv": 1}
            )
            hdr = {"Authorization": f"Bearer {tok}"}
            assert client.get("/api/modules/atharva-veda/nivaran/dean/dashboard", headers=hdr).status_code == 403
            assert client.get("/api/modules/atharva-veda/nivaran/dean/reports/scopes", headers=hdr).status_code == 403


def test_require_vice_chancellor_guard_accepts_only_vc():
    vc = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    sadmin = _make_user(email="sadmin@csjmu.ac.in", roles=["super_admin"])
    assert require_vice_chancellor(vc) == vc
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        require_vice_chancellor(sadmin)
    assert exc.value.status_code == 403


def test_vc_executive_committee_read_only_access_and_mutation_restrictions(client):
    """
    Issue 2 regression test:
    - VC receives 200 (read-only executive oversight) on:
      - GET /committees/requests
      - GET /committees/requests/{request_id}
      - GET /committees
      - GET /committees/overview-metrics
      without needing or creating any NivaranAuthority record.
    - VC remains strictly 403 on operational committee mutation, review, formation,
      dissolution, voting, messaging, ws-ticket, and inquiry room endpoints.
    - Unappointed/plain users (applicant, super_admin) remain 403 on read-only endpoints too.
    """
    from fastapi import HTTPException
    from app.modules.atharva_veda.nivaran.dependencies import (
        require_atharva_authority,
        require_atharva_authority_or_vc,
    )

    vc_user = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    inactive_vc = _make_user(email="vc.inactive@csjmu.ac.in", login_id="VC-02", roles=["vice_chancellor"], is_active=False)
    applicant_user = _make_user(email="applicant@csjmu.ac.in", roles=["applicant"])
    sadmin_user = _make_user(email="sadmin@csjmu.ac.in", roles=["super_admin"])

    current_actor = [vc_user]
    fake_db = _FakeDb(users=[vc_user, inactive_vc, applicant_user, sadmin_user])
    fake_db.execute = lambda stmt: _FakeResult([current_actor[0]])
    fake_db.scalar = lambda stmt: None  # No NivaranAuthority record exists for VC
    fake_db.scalars = lambda stmt: _FakeResult([])
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    # Service-level check: CommitteeService resolves VC read-only oversight without NivaranAuthority
    from app.modules.atharva_veda.nivaran.services.committee_service import CommitteeService

    svc_auth, is_vc = CommitteeService._resolve_authority_or_vc_read_only(fake_db, vc_user)
    assert svc_auth is None
    assert is_vc is True
    assert CommitteeService.list_requests(db=fake_db, user=vc_user) == []
    assert CommitteeService.list_committees(db=fake_db, user=vc_user) == []
    metrics = CommitteeService.get_overview_metrics(db=fake_db, user=vc_user)
    assert metrics.pending_polls_for_user == 0

    # Operational mutation & inquiry-room methods still reject VC inside CommitteeService
    with pytest.raises(HTTPException) as svc_mut_exc:
        CommitteeService.dissolve_committee(db=fake_db, committee_id=uuid.uuid4(), user=vc_user, reason="Test")
    assert svc_mut_exc.value.status_code == 403

    # Dependency-level check: require_atharva_authority_or_vc admits VC without NivaranAuthority,
    # whereas require_atharva_authority continues to reject VC with 403.
    resolved_vc = require_atharva_authority_or_vc(current_user=vc_user, db=fake_db)
    assert resolved_vc.id == vc_user.id
    assert getattr(resolved_vc, "active_authority", None) is None

    with pytest.raises(HTTPException) as auth_only_exc:
        require_atharva_authority(current_user=vc_user, db=fake_db)
    assert auth_only_exc.value.status_code == 403

    for denied_user in (inactive_vc, applicant_user, sadmin_user):
        with pytest.raises(HTTPException) as denied_exc:
            require_atharva_authority_or_vc(current_user=denied_user, db=fake_db)
        assert denied_exc.value.status_code == 403

    vc_token = create_access_token({"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 1})
    vc_headers = {"Authorization": f"Bearer {vc_token}"}
    sample_id = uuid.uuid4()

    with (
        patch("app.modules.atharva_veda.nivaran.router.CommitteeService.list_requests", return_value=[]),
        patch(
            "app.modules.atharva_veda.nivaran.router.CommitteeService.get_request_detail",
            return_value=MagicMock(model_dump=lambda: {"id": str(sample_id)}),
        ),
        patch("app.modules.atharva_veda.nivaran.router.CommitteeService.list_committees", return_value=[]),
        patch(
            "app.modules.atharva_veda.nivaran.router.CommitteeService.get_overview_metrics",
            return_value=MagicMock(
                model_dump=lambda: {
                    "total_committees": 0,
                    "active_committees": 0,
                    "dissolved_committees": 0,
                    "pending_requests": 0,
                    "pending_polls_for_user": 0,
                    "upcoming_meetings": 0,
                }
            ),
        ),
    ):
        for read_path in (
            "/api/modules/atharva-veda/nivaran/committees/requests",
            f"/api/modules/atharva-veda/nivaran/committees/requests/{sample_id}",
            "/api/modules/atharva-veda/nivaran/committees",
            "/api/modules/atharva-veda/nivaran/committees/overview-metrics",
        ):
            res = client.get(read_path, headers=vc_headers)
            assert res.status_code == 200, f"Expected 200 for VC on GET {read_path}, got {res.status_code}: {res.text}"

        # Non-authorized roles still get 403 on read-only committee endpoints
        for denied_u in (applicant_user, sadmin_user):
            current_actor[0] = denied_u
            tok = create_access_token({"sub": str(denied_u.id), "roles": [r.name for r in denied_u.roles], "tv": 1})
            hdr = {"Authorization": f"Bearer {tok}"}
            assert client.get("/api/modules/atharva-veda/nivaran/committees/requests", headers=hdr).status_code == 403
            assert client.get("/api/modules/atharva-veda/nivaran/committees", headers=hdr).status_code == 403
            assert client.get("/api/modules/atharva-veda/nivaran/committees/overview-metrics", headers=hdr).status_code == 403

    current_actor[0] = vc_user
    # Operational committee mutations & inquiry-room endpoints remain 403 for VC
    restricted_endpoints = [
        ("POST", "/api/modules/atharva-veda/nivaran/committees/direct"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/requests/{sample_id}"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/requests/{sample_id}/review"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/{sample_id}/dissolve"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/{sample_id}/messages"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/{sample_id}/ws-ticket"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/{sample_id}/polls"),
        ("POST", f"/api/modules/atharva-veda/nivaran/committees/{sample_id}/decisions"),
        ("GET", f"/api/modules/atharva-veda/nivaran/committees/{sample_id}"),
        ("GET", "/api/modules/atharva-veda/nivaran/authorities/eligible-committee-members"),
    ]
    for method, path in restricted_endpoints:
        res = client.request(method, path, headers=vc_headers, json={})
        assert res.status_code == 403, f"Expected 403 for VC on {method} {path}, got {res.status_code}"


def test_notifications_summary_enforces_strict_jwt_and_token_version(client):
    """
    Issue 3 regression test:
    - Unauthenticated requests to GET /api/notifications/summary return 401.
    - Expired JWT or stale token_version (`tv`) returns 401.
    - Active authenticated Vice Chancellor receives 200.
    """
    from datetime import timedelta

    vc_user = _make_user(email="vc@csjmu.ac.in", login_id="VC-01", roles=["vice_chancellor"])
    vc_user.token_version = 2
    fake_db = _FakeDb(users=[vc_user])
    fake_db.execute = lambda stmt: _FakeResult([vc_user])
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[core_get_db] = lambda: fake_db

    # Missing token -> 401
    assert client.get("/api/notifications/summary").status_code == 401

    # Expired token -> 401
    expired_tok = create_access_token(
        {"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 2},
        expires_delta=timedelta(minutes=-5),
    )
    assert client.get("/api/notifications/summary", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # Stale token_version -> 401
    stale_tok = create_access_token({"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 1})
    assert client.get("/api/notifications/summary", headers={"Authorization": f"Bearer {stale_tok}"}).status_code == 401

    # Valid active token -> 200
    valid_tok = create_access_token({"sub": str(vc_user.id), "roles": ["vice_chancellor"], "tv": 2})
    with patch(
        "app.api.routes.notifications.notification_engine.get_user_summary",
        return_value={"total_count": 1, "unread_count": 1, "action_required_count": 0, "by_pillar": {}, "by_priority": {}},
    ):
        res = client.get("/api/notifications/summary", headers={"Authorization": f"Bearer {valid_tok}"})
        assert res.status_code == 200
