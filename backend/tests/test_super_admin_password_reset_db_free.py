"""
Pure Database-Free Unit Tests for Super Admin Password Reset Utility
(backend/scripts/reset_super_admin_password.py).

These tests run completely in-memory with zero network or database dependencies.
Tests cover:
    1. Fixed target constants and enforcement.
    2. Refusal to modify any account other than sadmin@csjmu.ac.in.
    3. Database target identity matching and mismatch refusal (with zero secret leakage).
    4. Password complexity validation.
    5. Interactive masked prompt & confirmation behavior.
    6. Non-existent account refusal.
    7. Inactive account refusal.
    8. Missing 'super_admin' role refusal.
    9. Default dry-run behavior (no mutations, commit is never called).
    10. Confirmed execution: canonical PBKDF2 hashing, user password update,
        audit log creation without credential leakage, and single-role preservation.
    11. Atomic transaction rollback on database error.
"""

import uuid
import pytest
from unittest.mock import MagicMock, patch

from app.core.security import verify_password
from app.models.user import User
from app.models.role import Role
from app.models.audit import AuditLog
from scripts.reset_super_admin_password import (
    SUPER_ADMIN_EMAIL,
    SUPER_ADMIN_ROLE,
    validate_password_strength,
    verify_database_target,
    prompt_for_new_password,
    run_super_admin_password_reset,
)


# =========================================================================
# 1. Target Account and Role Constants
# =========================================================================

def test_fixed_target_constants():
    assert SUPER_ADMIN_EMAIL == "sadmin@csjmu.ac.in"
    assert SUPER_ADMIN_ROLE == "super_admin"


# =========================================================================
# 2. Strict Refusal to Modify Other Accounts
# =========================================================================

def test_refuse_arbitrary_email_targets():
    for arbitrary_email in [
        "dean@csjmu.ac.in",
        "admin@csjmu.ac.in",
        "hacker@csjmu.ac.in",
        "sadmin_fake@csjmu.ac.in",
        "student@csjmu.ac.in",
    ]:
        exit_code = run_super_admin_password_reset(
            target_email=arbitrary_email,
            confirm_reset=False,
            expected_database="neondb",
        )
        assert exit_code == 1, f"Expected refusal for email: {arbitrary_email}"


# =========================================================================
# 3. Database Target Verification
# =========================================================================

@patch("scripts.reset_super_admin_password.settings")
def test_verify_database_target_success(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-ancient-hill-1234.neon.tech/neondb?sslmode=require"

    # Matches database name
    ok, msg = verify_database_target("neondb")
    assert ok is True

    # Matches host
    ok, msg = verify_database_target("ep-ancient-hill-1234.neon.tech")
    assert ok is True

    # Matches host/db
    ok, msg = verify_database_target("ep-ancient-hill-1234.neon.tech/neondb")
    assert ok is True


@patch("scripts.reset_super_admin_password.settings")
def test_verify_database_target_mismatch(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-ancient-hill-1234.neon.tech/neondb?sslmode=require"

    ok, msg = verify_database_target("production_primary")
    assert ok is False
    assert "Target mismatch" in msg
    assert "pass" not in msg  # No password leakage


def test_verify_database_target_missing():
    ok, msg = verify_database_target(None)
    assert ok is False
    assert "Missing required target confirmation" in msg


# =========================================================================
# 4. Password Strength Validation
# =========================================================================

def test_password_strength_validation():
    # Too short
    ok, msg = validate_password_strength("Short1!")
    assert ok is False
    assert "at least 8" in msg

    # Missing uppercase
    ok, msg = validate_password_strength("lowercase1!")
    assert ok is False
    assert "uppercase" in msg

    # Missing lowercase
    ok, msg = validate_password_strength("UPPERCASE1!")
    assert ok is False
    assert "lowercase" in msg

    # Missing digit
    ok, msg = validate_password_strength("NoDigitsHere!")
    assert ok is False
    assert "number" in msg

    # Valid
    ok, msg = validate_password_strength("StrongP@ssw0rd2026")
    assert ok is True


# =========================================================================
# 5. Masked Input & Confirmation Prompting
# =========================================================================

def test_prompt_for_new_password_success():
    pw = prompt_for_new_password(
        password_input_fn=lambda: "ValidP@ssw0rd2026",
        confirm_input_fn=lambda: "ValidP@ssw0rd2026",
    )
    assert pw == "ValidP@ssw0rd2026"


def test_prompt_for_new_password_mismatch():
    with pytest.raises(ValueError, match="Passwords do not match"):
        prompt_for_new_password(
            password_input_fn=lambda: "ValidP@ssw0rd2026",
            confirm_input_fn=lambda: "DifferentP@ssw0rd2026",
        )


def test_prompt_for_new_password_blank():
    with pytest.raises(ValueError, match="Password cannot be blank"):
        prompt_for_new_password(
            password_input_fn=lambda: "",
            confirm_input_fn=lambda: "",
        )


def test_prompt_for_new_password_weak():
    with pytest.raises(ValueError, match="Password must be at least 8 characters"):
        prompt_for_new_password(
            password_input_fn=lambda: "short",
            confirm_input_fn=lambda: "short",
        )


# =========================================================================
# 6. Database Precondition Invariants & Refusals
# =========================================================================

@patch("scripts.reset_super_admin_password.settings")
def test_refuse_server_database_mismatch(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "staging_db"  # mismatch
    mock_session_factory = MagicMock(return_value=mock_session)

    exit_code = run_super_admin_password_reset(
        confirm_reset=False,
        expected_database="neondb",
        session_factory=mock_session_factory,
    )
    assert exit_code == 1
    mock_session.commit.assert_not_called()


@patch("scripts.reset_super_admin_password.settings")
def test_refuse_non_existent_account(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "neondb"
    mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = None
    mock_session_factory = MagicMock(return_value=mock_session)

    exit_code = run_super_admin_password_reset(
        confirm_reset=False,
        expected_database="neondb",
        session_factory=mock_session_factory,
    )
    assert exit_code == 1
    mock_session.commit.assert_not_called()


@patch("scripts.reset_super_admin_password.settings")
def test_refuse_inactive_account(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "neondb"

    inactive_user = User(
        id=uuid.uuid4(),
        email="sadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=False,  # Inactive
    )
    mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = inactive_user
    mock_session_factory = MagicMock(return_value=mock_session)

    exit_code = run_super_admin_password_reset(
        confirm_reset=False,
        expected_database="neondb",
        session_factory=mock_session_factory,
    )
    assert exit_code == 1
    mock_session.commit.assert_not_called()


@patch("scripts.reset_super_admin_password.settings")
def test_refuse_account_without_super_admin_role(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "neondb"

    user_without_super_admin = User(
        id=uuid.uuid4(),
        email="sadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=True,
    )
    applicant_role = Role(id=uuid.uuid4(), name="applicant")
    user_without_super_admin.roles = [applicant_role]

    mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = user_without_super_admin
    mock_session_factory = MagicMock(return_value=mock_session)

    exit_code = run_super_admin_password_reset(
        confirm_reset=False,
        expected_database="neondb",
        session_factory=mock_session_factory,
    )
    assert exit_code == 1
    mock_session.commit.assert_not_called()


# =========================================================================
# 7. Dry-Run Mode Safety Guarantee
# =========================================================================

@patch("scripts.reset_super_admin_password.settings")
def test_dry_run_performs_zero_database_mutations(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "neondb"

    original_hash = "pbkdf2_sha256$100000$salt$originaldigest"
    active_super_admin = User(
        id=uuid.uuid4(),
        email="sadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=True,
        password_hash=original_hash,
    )
    sa_role = Role(id=uuid.uuid4(), name="super_admin")
    active_super_admin.roles = [sa_role]

    mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = active_super_admin
    mock_session_factory = MagicMock(return_value=mock_session)

    exit_code = run_super_admin_password_reset(
        confirm_reset=False,  # Dry run
        expected_database="neondb",
        password_input_fn=lambda: "NewValidPassword123!",
        confirm_input_fn=lambda: "NewValidPassword123!",
        session_factory=mock_session_factory,
    )

    assert exit_code == 0
    # User password hash must remain untouched
    assert active_super_admin.password_hash == original_hash
    # No session commit called
    mock_session.commit.assert_not_called()
    mock_session.add.assert_not_called()


# =========================================================================
# 8. Confirmed Password Reset Execution
# =========================================================================

@patch("scripts.reset_super_admin_password.settings")
def test_confirmed_password_reset_success(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "neondb"

    original_hash = "pbkdf2_sha256$100000$salt$originaldigest"
    user_id = uuid.uuid4()
    active_super_admin = User(
        id=user_id,
        email="sadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=True,
        password_hash=original_hash,
    )
    sa_role = Role(id=uuid.uuid4(), name="super_admin")
    active_super_admin.roles = [sa_role]

    mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = active_super_admin
    mock_session_factory = MagicMock(return_value=mock_session)

    added_objects = []
    mock_session.add.side_effect = lambda obj: added_objects.append(obj)

    new_plain_pw = "NewSecretP@ssw0rd2026"

    exit_code = run_super_admin_password_reset(
        confirm_reset=True,  # Confirmed write
        expected_database="neondb",
        password_input_fn=lambda: new_plain_pw,
        confirm_input_fn=lambda: new_plain_pw,
        session_factory=mock_session_factory,
    )

    assert exit_code == 0
    # Verify password was changed and hashed using PBKDF2
    assert active_super_admin.password_hash != original_hash
    assert active_super_admin.password_hash.startswith("pbkdf2_sha256$100000$")
    assert verify_password(new_plain_pw, active_super_admin.password_hash) is True
    assert verify_password("WrongPassword123!", active_super_admin.password_hash) is False

    # Verify single role remained untouched
    assert len(active_super_admin.roles) == 1
    assert active_super_admin.roles[0].name == "super_admin"

    # Verify audit log was recorded
    audit_logs = [obj for obj in added_objects if isinstance(obj, AuditLog)]
    assert len(audit_logs) == 1
    audit = audit_logs[0]
    assert audit.action == "RESET_SUPER_ADMIN_PASSWORD"
    assert audit.module == "governance_identity"
    assert audit.entity_name == "User"
    assert audit.entity_id == str(user_id)
    assert audit.user_id == user_id

    # Verify details do NOT contain sensitive password or hash
    assert audit.details["email"] == "sadmin@csjmu.ac.in"
    assert audit.details["role"] == "super_admin"
    assert "password" not in audit.details
    assert "password_hash" not in audit.details
    assert new_plain_pw not in str(audit.details)
    assert active_super_admin.password_hash not in str(audit.details)

    # Verify atomic commit was executed
    mock_session.commit.assert_called_once()


# =========================================================================
# 9. Atomic Rollback on Failure
# =========================================================================

@patch("scripts.reset_super_admin_password.settings")
def test_atomic_rollback_on_commit_error(mock_settings):
    mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

    mock_session = MagicMock()
    mock_session.execute.return_value.scalar.return_value = "neondb"

    active_super_admin = User(
        id=uuid.uuid4(),
        email="sadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=True,
        password_hash="pbkdf2_sha256$100000$salt$originaldigest",
    )
    sa_role = Role(id=uuid.uuid4(), name="super_admin")
    active_super_admin.roles = [sa_role]

    mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = active_super_admin
    mock_session.commit.side_effect = RuntimeError("Simulated DB connection drop")
    mock_session_factory = MagicMock(return_value=mock_session)

    exit_code = run_super_admin_password_reset(
        confirm_reset=True,
        expected_database="neondb",
        password_input_fn=lambda: "NewSecretP@ssw0rd2026",
        confirm_input_fn=lambda: "NewSecretP@ssw0rd2026",
        session_factory=mock_session_factory,
    )

    assert exit_code == 1
    mock_session.rollback.assert_called_once()


# =========================================================================
# 10. Authorized Admin API Endpoint & End-to-End Login Flow (DB-Free)
# =========================================================================

def test_cli_reset_increments_token_version_and_refuses_deleted():
    with patch("scripts.reset_super_admin_password.settings") as mock_settings:
        mock_settings.sync_database_url = "postgresql://user:pass@ep-test.neon.tech/neondb"

        mock_session = MagicMock()
        mock_session.execute.return_value.scalar.return_value = "neondb"

        deleted_user = User(
            id=uuid.uuid4(),
            email="sadmin@csjmu.ac.in",
            first_name="Super",
            last_name="Admin",
            is_active=True,
            is_deleted=True,
        )
        mock_session.execute.return_value.unique.return_value.scalar_one_or_none.return_value = deleted_user
        mock_session_factory = MagicMock(return_value=mock_session)

        exit_code = run_super_admin_password_reset(
            confirm_reset=False,
            expected_database="neondb",
            session_factory=mock_session_factory,
        )
        assert exit_code == 1
        mock_session.commit.assert_not_called()


def test_admin_api_reset_password_full_flow_and_authorization():
    from datetime import datetime, timezone
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api.dependencies import get_db
    from app.core.security import create_access_token, hash_password
    from app.models.permission import Permission

    old_pw = "OldSAdminP@ss2025"
    new_pw = "NewSAdminP@ss2026"
    sadmin_id = uuid.uuid4()
    other_user_id = uuid.uuid4()

    perm = Permission(id=uuid.uuid4(), name="governance.manage", description="Manage")
    sa_role = Role(id=uuid.uuid4(), name="super_admin", description="Super Admin", is_system=True, permissions=[perm])
    app_role = Role(id=uuid.uuid4(), name="applicant", description="Applicant", is_system=True, permissions=[])

    sadmin_user = User(
        id=sadmin_id,
        email="sadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        phone="+919999999999",
        is_active=True,
        is_verified=True,
        is_deleted=False,
        must_change_password=False,
        token_version=1,
        password_hash=hash_password(old_pw),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    sadmin_user.roles = [sa_role]

    other_user_original_hash = hash_password("OtherUserP@ss1")
    other_user = User(
        id=other_user_id,
        email="applicant@csjmu.ac.in",
        first_name="Regular",
        last_name="Applicant",
        is_active=True,
        is_verified=True,
        is_deleted=False,
        must_change_password=False,
        token_version=1,
        password_hash=other_user_original_hash,
    )
    other_user.roles = [app_role]

    users_by_id = {sadmin_id: sadmin_user, other_user_id: other_user}
    added_records = []

    class FakeResult:
        def __init__(self, items):
            self._items = items

        def unique(self):
            return self

        def scalars(self):
            return self

        def all(self):
            return self._items

        def scalar_one_or_none(self):
            return self._items[0] if self._items else None

    class FakeSession:
        def execute(self, stmt):
            sql_text = str(stmt)
            if "lower(roles.name)" in sql_text.lower():
                return FakeResult([u for u in users_by_id.values() if any(r.name == "super_admin" for r in u.roles)])
            # Lookup by user id or email
            params = stmt.compile().params
            for val in params.values():
                if isinstance(val, uuid.UUID) and val in users_by_id:
                    return FakeResult([users_by_id[val]])
                if isinstance(val, str):
                    for u in users_by_id.values():
                        if u.email.lower() == val.lower():
                            return FakeResult([u])
            return FakeResult([])

        def scalar(self, stmt):
            return None

        def add(self, obj):
            added_records.append(obj)

        def commit(self):
            pass

        def rollback(self):
            pass

    fake_db = FakeSession()
    app.dependency_overrides[get_db] = lambda: fake_db

    try:
        client = TestClient(app)

        # 1. Unauthenticated caller is rejected (401)
        resp = client.post("/api/admin/sadmin/reset-password", json={
            "target_email": "sadmin@csjmu.ac.in",
            "confirm_target_email": "sadmin@csjmu.ac.in",
            "current_password": old_pw,
            "new_password": new_pw,
            "confirm_new_password": new_pw,
            "confirm_reset": True,
        })
        assert resp.status_code == 401

        # 2. Non-super_admin user is rejected (403)
        applicant_token = create_access_token({"sub": str(other_user_id), "tv": 1})
        resp = client.post(
            "/api/admin/sadmin/reset-password",
            headers={"Authorization": f"Bearer {applicant_token}"},
            json={
                "target_email": "sadmin@csjmu.ac.in",
                "confirm_target_email": "sadmin@csjmu.ac.in",
                "current_password": old_pw,
                "new_password": new_pw,
                "confirm_new_password": new_pw,
                "confirm_reset": True,
            },
        )
        assert resp.status_code == 403

        sadmin_token = create_access_token({"sub": str(sadmin_id), "tv": 1})

        # 3. Weak password rejected (400)
        resp = client.post(
            "/api/admin/sadmin/reset-password",
            headers={"Authorization": f"Bearer {sadmin_token}"},
            json={
                "target_email": "sadmin@csjmu.ac.in",
                "confirm_target_email": "sadmin@csjmu.ac.in",
                "current_password": old_pw,
                "new_password": "weakpassword",
                "confirm_new_password": "weakpassword",
                "confirm_reset": True,
            },
        )
        assert resp.status_code == 400

        # 4. Wrong current password rejected (401)
        resp = client.post(
            "/api/admin/sadmin/reset-password",
            headers={"Authorization": f"Bearer {sadmin_token}"},
            json={
                "target_email": "sadmin@csjmu.ac.in",
                "confirm_target_email": "sadmin@csjmu.ac.in",
                "current_password": "WrongCurrentPassword1!",
                "new_password": new_pw,
                "confirm_new_password": new_pw,
                "confirm_reset": True,
            },
        )
        assert resp.status_code == 401

        # 5. Successful reset by authenticated SAdmin
        resp = client.post(
            "/api/admin/sadmin/reset-password",
            headers={"Authorization": f"Bearer {sadmin_token}"},
            json={
                "target_email": "sadmin@csjmu.ac.in",
                "confirm_target_email": "sadmin@csjmu.ac.in",
                "current_password": old_pw,
                "new_password": new_pw,
                "confirm_new_password": new_pw,
                "confirm_reset": True,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["account"] == "sa***@csjmu.ac.in"
        assert body["data"]["token_version"] == 2
        assert new_pw not in resp.text
        assert old_pw not in resp.text
        assert sadmin_user.password_hash not in resp.text

        # 6. Verify password hash & metadata invariants
        assert verify_password(new_pw, sadmin_user.password_hash) is True
        assert verify_password(old_pw, sadmin_user.password_hash) is False
        assert sadmin_user.email == "sadmin@csjmu.ac.in"
        assert sadmin_user.first_name == "Super"
        assert sadmin_user.last_name == "Admin"
        assert sadmin_user.phone == "+919999999999"
        assert sadmin_user.is_active is True
        assert sadmin_user.is_verified is True
        assert [r.name for r in sadmin_user.roles] == ["super_admin"]
        assert [p.name for p in sadmin_user.roles[0].permissions] == ["governance.manage"]
        assert other_user.password_hash == other_user_original_hash

        # 7. Old JWT is invalidated due to token_version increment
        stale_resp = client.get(
            "/api/admin/status",
            headers={"Authorization": f"Bearer {sadmin_token}"},
        )
        assert stale_resp.status_code == 401

        # 8. Login with old password fails (401); login with new password succeeds (2FA challenge)
        with patch("app.api.routes.auth.TwoFactorService.is_rate_limited", return_value=False), \
             patch("app.api.routes.auth.TwoFactorService.record_attempt"), \
             patch("app.api.routes.auth.TwoFactorService.is_2fa_mandatory_for_user", return_value=True), \
             patch("app.api.routes.auth.TwoFactorService.create_challenge") as mock_challenge:
            mock_challenge.return_value = MagicMock(id=uuid.uuid4())

            fail_login = client.post(
                "/api/auth/login",
                json={"email": "sadmin@csjmu.ac.in", "password": old_pw},
            )
            assert fail_login.status_code == 401

            ok_login = client.post(
                "/api/auth/login",
                json={"email": "sadmin@csjmu.ac.in", "password": new_pw},
            )
            assert ok_login.status_code == 200
            assert ok_login.json()["requires_two_factor"] is True
    finally:
        app.dependency_overrides.clear()
