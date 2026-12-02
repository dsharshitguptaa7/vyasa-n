"""
Database-free test suite for Applicant Directory & Account Management:
- User model soft-delete / suspension columns & Alembic migration verification
- Consistent applicant counting (active, non-deleted only) across public stats & directory summary
- Authority read-only directory API & RBAC enforcement
- Admin suspend, reactivate, soft-delete, restore workflows & immutable audit logging
- Login, token verification, grievance submission, and duplicate registration guards
"""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.sql.selectable import Select

from app.api.dependencies import get_current_user, get_db, require_super_admin_user
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.models.role import Role
from app.models.user import User
from app.modules.atharva_veda.nivaran.dependencies import (
    get_current_atharva_user,
    require_atharva_applicant,
)
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    GrievancePriority,
    GrievanceStatus,
    NivaranRole,
)
from app.modules.atharva_veda.nivaran.models.grievance import Grievance, StudentMasterRecord
from app.modules.atharva_veda.nivaran.schemas.grievance import GrievanceSubmitRequest
from app.modules.atharva_veda.nivaran.services.applicant_directory_service import (
    ApplicantDirectoryService,
)
from app.modules.atharva_veda.nivaran.services.grievance_service import GrievanceService


def _make_role(name: str) -> Role:
    return Role(id=uuid.uuid4(), name=name, is_system=True)


def _make_applicant_user(
    *,
    email: str = "scholar@csjmu.ac.in",
    first_name: str = "Aditi",
    last_name: str = "Sharma",
    phone: str = "9876543210",
    is_active: bool = True,
    is_deleted: bool = False,
    reg_no: str = "PHD-2026-001",
    roll_no: str = "24015001",
    subject_name: str = "Computer Science",
    department: str = "School of Engineering",
) -> User:
    now = datetime.now(timezone.utc)
    uid = uuid.uuid4()
    user = User(
        id=uid,
        email=email,
        password_hash=hash_password("SecurePass123"),
        first_name=first_name,
        last_name=last_name,
        phone=phone,
        is_active=is_active,
        is_verified=True,
        is_deleted=is_deleted,
        created_at=now,
        updated_at=now,
    )
    user.roles = [_make_role("applicant")]
    user.applicant_profile = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=uid,
        phd_registration_number=reg_no,
        university_roll_number=roll_no,
        department=department,
        subject_id=uuid.uuid4(),
        subject_name=subject_name,
        created_at=now,
        updated_at=now,
    )
    return user


# ============================================================================
# 1. Schema & Migration Verification
# ============================================================================

def test_user_model_has_suspension_and_soft_delete_columns():
    cols = set(User.__table__.columns.keys())
    expected = {
        "is_active",
        "is_deleted",
        "deleted_at",
        "deleted_by_user_id",
        "deletion_reason",
        "suspended_at",
        "suspended_by_user_id",
        "suspension_reason",
    }
    assert expected.issubset(cols)


def test_alembic_migration_chain_for_applicant_directory():
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "8b29c54e1036_applicant_directory_account_management.py"
    )
    assert mig_path.exists()
    spec = importlib.util.spec_from_file_location("mig_1036", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1036"
    assert mod.down_revision == "8b29c54e1035"
    assert callable(mod.upgrade)
    assert callable(mod.downgrade)


# ============================================================================
# 2. Consistent Counting & Status Derivation
# ============================================================================

def test_derive_account_status():
    active_u = _make_applicant_user(is_active=True, is_deleted=False)
    suspended_u = _make_applicant_user(is_active=False, is_deleted=False)
    deleted_u = _make_applicant_user(is_active=False, is_deleted=True)

    assert ApplicantDirectoryService.derive_account_status(active_u) == "ACTIVE"
    assert ApplicantDirectoryService.derive_account_status(suspended_u) == "SUSPENDED"
    assert ApplicantDirectoryService.derive_account_status(deleted_u) == "DELETED"


def test_count_registered_applicants_excludes_suspended_and_deleted():
    mock_db = MagicMock()
    mock_db.scalar.return_value = 42

    count = ApplicantDirectoryService.count_registered_applicants(mock_db)
    assert count == 42

    stmt = mock_db.scalar.call_args[0][0]
    assert isinstance(stmt, Select)
    sql_text = str(stmt)
    assert "users.is_active IS true" in sql_text
    assert "users.is_deleted IS false" in sql_text
    assert "roles.name" in sql_text


def test_public_stats_and_directory_summary_use_consistent_counting():
    mock_db = MagicMock()
    # Public stats executes: 1) active non-deleted applicants count, 2) resolved grievances count
    mock_db.scalar.side_effect = [25, 11]
    stats = GrievanceService.get_public_transparency_stats(mock_db)
    assert stats == {"registered_applicants": 25, "grievances_resolved": 11}

    # Status summary executes: 1) active count, 2) suspended count, 3) deleted count
    mock_db2 = MagicMock()
    mock_db2.scalar.side_effect = [25, 3, 2]
    summary = ApplicantDirectoryService.get_status_counts(mock_db2, include_deleted=True)
    assert summary == {
        "registered_applicants": 25,
        "active_applicants": 25,
        "suspended_applicants": 3,
        "deleted_applicants": 2,
        "total_applicants": 30,
    }


# ============================================================================
# 3. Auth, Token, & Grievance Submission Enforcement
# ============================================================================

def test_login_blocks_suspended_and_deleted_applicants():
    mock_db = MagicMock()
    client = TestClient(app)
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    try:
        suspended_user = _make_applicant_user(
            email="suspended@csjmu.ac.in", is_active=False, is_deleted=False
        )
        deleted_user = _make_applicant_user(
            email="deleted@csjmu.ac.in", is_active=False, is_deleted=True
        )

        with patch("app.api.routes.auth.TwoFactorService.is_rate_limited", return_value=False):
            # 1. Suspended user login rejected with 403
            mock_db.execute.return_value.unique.return_value.scalar_one_or_none.return_value = suspended_user
            res_susp = client.post(
                "/api/auth/login",
                json={"email": "suspended@csjmu.ac.in", "password": "SecurePass123"},
            )
            assert res_susp.status_code == 403
            msg = (res_susp.json().get("message") or res_susp.json().get("detail") or "").lower()
            assert "suspended" in msg or "deactivated" in msg

            # 2. Deleted user login rejected with 403
            mock_db.execute.return_value.unique.return_value.scalar_one_or_none.return_value = deleted_user
            res_del = client.post(
                "/api/auth/login",
                json={"email": "deleted@csjmu.ac.in", "password": "SecurePass123"},
            )
            assert res_del.status_code == 403
            msg_del = (res_del.json().get("message") or res_del.json().get("detail") or "").lower()
            assert "deleted" in msg_del
    finally:
        app.dependency_overrides.clear()


def test_verify_token_and_get_current_user_reject_suspended_and_deleted():
    mock_db = MagicMock()
    client = TestClient(app)
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    try:
        suspended_user = _make_applicant_user(is_active=False, is_deleted=False)
        deleted_user = _make_applicant_user(is_active=False, is_deleted=True)

        token_susp = create_access_token({"sub": str(suspended_user.id), "email": suspended_user.email})
        token_del = create_access_token({"sub": str(deleted_user.id), "email": deleted_user.email})

        # Token verify -> valid=False for suspended
        mock_db.execute.return_value.unique.return_value.scalar_one_or_none.return_value = suspended_user
        resp1 = client.post("/api/auth/verify", json={"token": token_susp})
        assert resp1.status_code == 200
        assert resp1.json()["valid"] is False

        # Token verify -> valid=False for deleted
        mock_db.execute.return_value.unique.return_value.scalar_one_or_none.return_value = deleted_user
        resp2 = client.post("/api/auth/verify", json={"token": token_del})
        assert resp2.status_code == 200
        assert resp2.json()["valid"] is False

        # get_current_user -> 401 for deleted
        with pytest.raises(HTTPException) as exc_del:
            get_current_user(authorization=f"Bearer {token_del}", db=mock_db)
        assert exc_del.value.status_code == 401
        assert "deleted" in exc_del.value.detail.lower()

        # require_atharva_applicant -> 403 for suspended & deleted
        with pytest.raises(HTTPException) as exc_app_susp:
            require_atharva_applicant(current_user=suspended_user)
        assert exc_app_susp.value.status_code == 403

        with pytest.raises(HTTPException) as exc_app_del:
            require_atharva_applicant(current_user=deleted_user)
        assert exc_app_del.value.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_grievance_submission_blocked_for_suspended_and_deleted_applicants():
    mock_db = MagicMock()
    req = GrievanceSubmitRequest(
        title="Laboratory Fee Refund Grievance",
        description="Requesting review of laboratory fee adjustment for autumn semester.",
    )

    suspended = _make_applicant_user(is_active=False, is_deleted=False)
    with pytest.raises(HTTPException) as exc1:
        GrievanceService.submit_grievance(mock_db, suspended, req)
    assert exc1.value.status_code == 403

    deleted = _make_applicant_user(is_active=False, is_deleted=True)
    with pytest.raises(HTTPException) as exc2:
        GrievanceService.submit_grievance(mock_db, deleted, req)
    assert exc2.value.status_code == 403


def test_deleted_applicant_prevents_duplicate_registration():
    mock_db = MagicMock()
    client = TestClient(app)
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    try:
        deleted_user = _make_applicant_user(
            email="archived@csjmu.ac.in",
            reg_no="PHD-DEL-2026",
            is_active=False,
            is_deleted=True,
        )

        # 1. Duplicate email held by deleted user -> 409
        mock_db.execute.return_value.scalar_one_or_none.return_value = deleted_user
        resp_email = client.post(
            "/api/auth/register",
            json={
                "full_name": "New Applicant",
                "email": "archived@csjmu.ac.in",
                "password": "Password123",
                "phone": "9876543210",
                "phd_registration_number": "PHD-NEW-999",
                "university_roll_number": "24099999",
                "subject_id": str(uuid.uuid4()),
            },
        )
        assert resp_email.status_code == 409
        assert "already exists" in (resp_email.json().get("detail") or resp_email.json().get("message", "")).lower()

        # 2. Duplicate PhD registration number held by deleted user -> 409
        mock_db.execute.return_value.scalar_one_or_none.side_effect = [
            None,  # email not found
            deleted_user.applicant_profile,  # phd_registration_number found
        ]
        mock_db.get.return_value = deleted_user
        resp_reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "New Applicant",
                "email": "fresh@csjmu.ac.in",
                "password": "Password123",
                "phone": "9876543210",
                "phd_registration_number": "PHD-DEL-2026",
                "university_roll_number": "24099999",
                "subject_id": str(uuid.uuid4()),
            },
        )
        assert resp_reg.status_code == 409
        assert "phd registration number already exists" in (
            resp_reg.json().get("detail") or resp_reg.json().get("message", "")
        ).lower()
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# 4. Authority Read-Only Directory Endpoints & Strict RBAC
# ============================================================================

def test_authority_directory_rbac_and_read_only_access():
    mock_db = MagicMock()
    client = TestClient(app)
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    try:
        # 1. Unauthenticated -> 401
        res_unauth = client.get("/api/modules/atharva-veda/nivaran/applicants")
        assert res_unauth.status_code == 401

        # 2. Applicant -> 403 (no NivaranAuthority profile)
        applicant = _make_applicant_user()
        app.dependency_overrides[get_current_atharva_user] = lambda: applicant
        mock_db.scalar.return_value = None
        res_app = client.get("/api/modules/atharva-veda/nivaran/applicants")
        assert res_app.status_code == 403

        # 3. Authorized Authority (Dean / Manager / Assistant Dean) -> 200
        auth_user = User(
            id=uuid.uuid4(),
            email="dean@csjmu.ac.in",
            first_name="Dr. Dean",
            last_name="Verma",
            is_active=True,
        )
        auth_user.roles = [_make_role("authority")]
        authority = NivaranAuthority(
            id=uuid.uuid4(),
            vyasa_user_id=auth_user.id,
            role=NivaranRole.DEAN,
            name_snapshot="Dr. Dean Verma",
            email_snapshot="dean@csjmu.ac.in",
            is_active=True,
        )
        app.dependency_overrides[get_current_atharva_user] = lambda: auth_user
        mock_db.scalar.return_value = authority

        sample_item = {
            "user_id": uuid.uuid4(),
            "full_name": "Aditi Sharma",
            "first_name": "Aditi",
            "last_name": "Sharma",
            "registration_id": "PHD-2026-001",
            "university_roll_number": "24015001",
            "email": "aditi@csjmu.ac.in",
            "mobile_number": "9876543210",
            "department": "Engineering",
            "subject_id": uuid.uuid4(),
            "subject_name": "Computer Science",
            "registration_date": datetime.now(timezone.utc),
            "account_status": "ACTIVE",
            "is_active": True,
            "is_verified": True,
            "is_deleted": False,
            "total_grievances": 2,
            "open_grievances": 1,
            "resolved_grievances": 1,
            "closed_grievances": 0,
            "student_record_id": None,
            "student_record_number": None,
        }
        sample_summary = {
            "registered_applicants": 1,
            "active_applicants": 1,
            "suspended_applicants": 0,
            "deleted_applicants": 0,
            "total_applicants": 1,
        }

        with patch.object(
            ApplicantDirectoryService,
            "list_applicants",
            return_value=([sample_item], 1, sample_summary),
        ) as mock_list:
            res_ok = client.get(
                "/api/modules/atharva-veda/nivaran/applicants?search=9876543210&status=ACTIVE"
            )
            assert res_ok.status_code == 200
            body = res_ok.json()
            assert body["success"] is True
            assert body["data"]["total"] == 1
            assert body["data"]["items"][0]["email"] == "aditi@csjmu.ac.in"
            assert body["data"]["items"][0]["total_grievances"] == 2
            mock_list.assert_called_once()
            assert mock_list.call_args.kwargs["include_deleted"] is False

        # 4. Authority cannot access Admin suspend/delete routes -> 403
        app.dependency_overrides[get_current_user] = lambda: auth_user
        res_admin_forbid = client.post(
            f"/api/admin/atharva/applicants/{uuid.uuid4()}/suspend",
            json={"reason": "Unauthorized attempt"},
        )
        assert res_admin_forbid.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_authority_cannot_view_deleted_applicant_detail():
    mock_db = MagicMock()
    deleted_user = _make_applicant_user(is_active=False, is_deleted=True)
    mock_db.scalar.return_value = deleted_user

    with pytest.raises(HTTPException) as exc:
        ApplicantDirectoryService.get_applicant_detail(
            mock_db, deleted_user.id, include_deleted=False
        )
    assert exc.value.status_code == 404


# ============================================================================
# 5. Admin Lifecycle: Suspend, Reactivate, Soft-Delete, Restore & Audit Trail
# ============================================================================

def test_admin_suspend_reactivate_delete_restore_and_audit_logs():
    mock_db = MagicMock()
    admin_user = User(
        id=uuid.uuid4(),
        email="superadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=True,
    )
    admin_user.roles = [_make_role("super_admin")]

    target = _make_applicant_user(is_active=True, is_deleted=False)
    mock_db.scalar.side_effect = [
        target,  # _load_applicant_user in suspend_applicant
        None,    # _ensure_manageable_applicant active authority check
    ]

    sample_detail = {
        "user_id": target.id,
        "full_name": target.full_name,
        "first_name": target.first_name,
        "last_name": target.last_name,
        "registration_id": "PHD-2026-001",
        "university_roll_number": "24015001",
        "email": target.email,
        "mobile_number": target.phone,
        "department": "School of Engineering",
        "subject_id": target.applicant_profile.subject_id,
        "subject_name": "Computer Science",
        "registration_date": target.created_at,
        "account_status": "SUSPENDED",
        "is_active": False,
        "is_verified": True,
        "is_deleted": False,
        "total_grievances": 3,
        "open_grievances": 1,
        "resolved_grievances": 1,
        "closed_grievances": 1,
        "student_record_id": None,
        "student_record_number": None,
        "suspended_at": datetime.now(timezone.utc),
        "suspension_reason": "Policy violation under review",
        "deleted_at": None,
        "deletion_reason": None,
        "updated_at": target.updated_at,
        "grievances": [],
        "efiles": [],
        "audit_history": [],
    }

    with patch.object(
        ApplicantDirectoryService, "get_applicant_detail", return_value=sample_detail
    ):
        # 1. Suspend
        res = ApplicantDirectoryService.suspend_applicant(
            mock_db,
            applicant_user_id=target.id,
            actor_user=admin_user,
            reason="Policy violation under review",
            ip_address="10.0.0.5",
        )
        assert target.is_active is False
        assert target.is_deleted is False
        assert target.suspension_reason == "Policy violation under review"
        assert target.suspended_by_user_id == admin_user.id
        assert res["account_status"] == "SUSPENDED"
        assert res["total_grievances"] == 3  # Grievances remain intact

        # Verify AuditLog added
        added_audits = [
            call.args[0] for call in mock_db.add.call_args_list if isinstance(call.args[0], AuditLog)
        ]
        assert len(added_audits) == 1
        assert added_audits[0].action == "applicant.suspended"
        assert added_audits[0].user_id == admin_user.id
        assert added_audits[0].entity_id == str(target.id)
        assert added_audits[0].details["reason"] == "Policy violation under review"
        assert added_audits[0].details["actor_email"] == "superadmin@csjmu.ac.in"

        # 2. Reactivate
        mock_db.add.reset_mock()
        mock_db.scalar.side_effect = [target, None]
        sample_detail["account_status"] = "ACTIVE"
        sample_detail["is_active"] = True
        res_react = ApplicantDirectoryService.reactivate_applicant(
            mock_db,
            applicant_user_id=target.id,
            actor_user=admin_user,
            reason="Review cleared",
        )
        assert target.is_active is True
        assert target.suspended_at is None
        assert target.suspension_reason is None
        assert res_react["account_status"] == "ACTIVE"
        react_audits = [
            call.args[0] for call in mock_db.add.call_args_list if isinstance(call.args[0], AuditLog)
        ]
        assert react_audits[0].action == "applicant.reactivated"
        assert react_audits[0].details["reason"] == "Review cleared"

        # 3. Soft-delete
        mock_db.add.reset_mock()
        mock_db.scalar.side_effect = [target, None]
        sample_detail["account_status"] = "DELETED"
        sample_detail["is_active"] = False
        sample_detail["is_deleted"] = True
        res_del = ApplicantDirectoryService.delete_applicant(
            mock_db,
            applicant_user_id=target.id,
            actor_user=admin_user,
            reason="Duplicate archival request",
        )
        assert target.is_deleted is True
        assert target.is_active is False
        assert target.deletion_reason == "Duplicate archival request"
        assert target.deleted_by_user_id == admin_user.id
        assert res_del["account_status"] == "DELETED"
        del_audits = [
            call.args[0] for call in mock_db.add.call_args_list if isinstance(call.args[0], AuditLog)
        ]
        assert del_audits[0].action == "applicant.deleted"
        assert del_audits[0].details["reason"] == "Duplicate archival request"
        assert not mock_db.delete.called  # Soft-delete must NEVER hard-delete DB row

        # 4. Restore
        mock_db.add.reset_mock()
        mock_db.scalar.side_effect = [target, None]
        sample_detail["account_status"] = "ACTIVE"
        sample_detail["is_active"] = True
        sample_detail["is_deleted"] = False
        res_rest = ApplicantDirectoryService.restore_applicant(
            mock_db,
            applicant_user_id=target.id,
            actor_user=admin_user,
            reason="Verified legitimate scholar",
        )
        assert target.is_deleted is False
        assert target.is_active is True
        assert target.deletion_reason is None
        assert res_rest["account_status"] == "ACTIVE"
        rest_audits = [
            call.args[0] for call in mock_db.add.call_args_list if isinstance(call.args[0], AuditLog)
        ]
        assert rest_audits[0].action == "applicant.restored"


def test_admin_endpoints_validation_and_rbac():
    mock_db = MagicMock()
    admin_user = User(
        id=uuid.uuid4(),
        email="superadmin@csjmu.ac.in",
        first_name="Super",
        last_name="Admin",
        is_active=True,
    )
    admin_user.roles = [_make_role("super_admin")]

    app.dependency_overrides[require_super_admin_user] = lambda: admin_user
    app.dependency_overrides[get_db] = lambda: mock_db
    client = TestClient(app)

    try:
        # Missing / short reason on suspend -> 422
        r_bad = client.post(
            f"/api/admin/atharva/applicants/{uuid.uuid4()}/suspend",
            json={"reason": "ab"},
        )
        assert r_bad.status_code == 422

        # Missing reason on delete -> 422
        r_del_bad = client.post(
            f"/api/admin/atharva/applicants/{uuid.uuid4()}/delete",
            json={"reason": ""},
        )
        assert r_del_bad.status_code == 422

        # Valid admin summary includes applicant counts
        mock_db.scalar.side_effect = [5, 4, 2, 2, 10, 10, 3, 3, 8, 8, 20, 1, 0]
        mock_db.execute.return_value.all.side_effect = [[("DEAN", 1)], [("CLUSTER", 4)]]
        r_sum = client.get("/api/admin/atharva/summary")
        assert r_sum.status_code == 200
        sum_data = r_sum.json()["data"]
        assert sum_data["registered_applicants"] == 20
        assert sum_data["suspended_applicants"] == 1
        assert sum_data["deleted_applicants"] == 0
    finally:
        app.dependency_overrides.clear()


def test_applicant_directory_all_five_roles_and_vc_read_only_isolation():
    mock_db = MagicMock()
    client = TestClient(app)
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    sample_item = {
        "user_id": uuid.uuid4(),
        "full_name": "Aditi Sharma",
        "first_name": "Aditi",
        "last_name": "Sharma",
        "registration_id": "PHD-2026-001",
        "university_roll_number": "24015001",
        "email": "aditi@csjmu.ac.in",
        "mobile_number": "9876543210",
        "department": "Engineering",
        "subject_id": uuid.uuid4(),
        "subject_name": "Computer Science",
        "registration_date": datetime.now(timezone.utc),
        "account_status": "ACTIVE",
        "is_active": True,
        "is_verified": True,
        "is_deleted": False,
        "total_grievances": 1,
        "open_grievances": 1,
        "resolved_grievances": 0,
        "closed_grievances": 0,
        "student_record_id": None,
        "student_record_number": None,
    }
    sample_detail = {
        **sample_item,
        "updated_at": datetime.now(timezone.utc),
        "grievances": [],
        "efiles": [],
        "audit_history": [],
    }
    sample_summary = {
        "registered_applicants": 1,
        "active_applicants": 1,
        "suspended_applicants": 0,
        "deleted_applicants": 0,
        "total_applicants": 1,
    }

    try:
        # 1. All 4 NIVARAN authority roles (MANAGER, ASSISTANT_DEAN, ASSOCIATE_DEAN, DEAN) succeed on list + detail
        for role_enum in (
            NivaranRole.MANAGER,
            NivaranRole.ASSISTANT_DEAN,
            NivaranRole.ASSOCIATE_DEAN,
            NivaranRole.DEAN,
        ):
            u = User(
                id=uuid.uuid4(),
                email=f"{role_enum.value.lower()}@csjmu.ac.in",
                first_name="Authority",
                last_name=role_enum.value,
                is_active=True,
                is_deleted=False,
            )
            u.roles = [_make_role("authority")]
            auth_rec = NivaranAuthority(
                id=uuid.uuid4(),
                vyasa_user_id=u.id,
                role=role_enum,
                name_snapshot=f"Authority {role_enum.value}",
                email_snapshot=u.email,
                is_active=True,
            )
            app.dependency_overrides[get_current_atharva_user] = lambda user_obj=u: user_obj
            mock_db.scalar.return_value = auth_rec

            with (
                patch.object(
                    ApplicantDirectoryService,
                    "list_applicants",
                    return_value=([sample_item], 1, sample_summary),
                ),
                patch.object(
                    ApplicantDirectoryService,
                    "get_applicant_detail",
                    return_value=sample_detail,
                ),
            ):
                res_list = client.get("/api/modules/atharva-veda/nivaran/applicants")
                assert res_list.status_code == 200, f"{role_enum} list failed: {res_list.text}"
                res_det = client.get(f"/api/modules/atharva-veda/nivaran/applicants/{sample_item['user_id']}")
                assert res_det.status_code == 200, f"{role_enum} detail failed: {res_det.text}"

        # 2. GUEST_MEMBER (unauthorized NIVARAN role) is denied
        guest_u = User(
            id=uuid.uuid4(),
            email="guest@csjmu.ac.in",
            first_name="Guest",
            last_name="Member",
            is_active=True,
            is_deleted=False,
        )
        guest_u.roles = [_make_role("authority")]
        guest_auth = NivaranAuthority(
            id=uuid.uuid4(),
            vyasa_user_id=guest_u.id,
            role=NivaranRole.GUEST_MEMBER,
            name_snapshot="Guest Member",
            email_snapshot=guest_u.email,
            is_active=True,
        )
        app.dependency_overrides[get_current_atharva_user] = lambda: guest_u
        mock_db.scalar.return_value = guest_auth
        assert client.get("/api/modules/atharva-veda/nivaran/applicants").status_code == 403

        # 3. Vice Chancellor (vice_chancellor role, NO NivaranAuthority row) gets read-only list + detail
        vc_u = User(
            id=uuid.uuid4(),
            email="vc@csjmu.ac.in",
            first_name="Vice",
            last_name="Chancellor",
            is_active=True,
            is_deleted=False,
        )
        vc_u.roles = [_make_role("vice_chancellor")]
        app.dependency_overrides[get_current_atharva_user] = lambda: vc_u
        app.dependency_overrides[get_current_user] = lambda: vc_u
        mock_db.scalar.return_value = None

        with (
            patch.object(
                ApplicantDirectoryService,
                "list_applicants",
                return_value=([sample_item], 1, sample_summary),
            ) as vc_list_mock,
            patch.object(
                ApplicantDirectoryService,
                "get_applicant_detail",
                return_value=sample_detail,
            ) as vc_detail_mock,
        ):
            res_vc_list = client.get("/api/modules/atharva-veda/nivaran/applicants")
            assert res_vc_list.status_code == 200
            assert vc_list_mock.call_args.kwargs["include_admin_metadata"] is False
            res_vc_det = client.get(f"/api/modules/atharva-veda/nivaran/applicants/{sample_item['user_id']}")
            assert res_vc_det.status_code == 200
            assert vc_detail_mock.call_args.kwargs["include_audit_logs"] is False

        # 4. Inactive VC is denied
        inactive_vc = User(
            id=uuid.uuid4(),
            email="inactive.vc@csjmu.ac.in",
            first_name="Inactive",
            last_name="VC",
            is_active=False,
            is_deleted=False,
        )
        inactive_vc.roles = [_make_role("vice_chancellor")]
        app.dependency_overrides[get_current_atharva_user] = lambda: inactive_vc
        assert client.get("/api/modules/atharva-veda/nivaran/applicants").status_code == 403

        # 5. Active VC remains denied on grievance routing, assignment, and admin mutation endpoints
        app.dependency_overrides[get_current_atharva_user] = lambda: vc_u
        app.dependency_overrides[get_current_user] = lambda: vc_u
        mock_db.scalar.return_value = None
        assert client.get("/api/modules/atharva-veda/nivaran/manager/queue").status_code == 403
        assert (
            client.post(
                f"/api/modules/atharva-veda/nivaran/assignments/{uuid.uuid4()}",
                json={"authority_id": str(uuid.uuid4()), "remarks": "test"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/admin/atharva/applicants/{uuid.uuid4()}/suspend",
                json={"reason": "VC cannot mutate applicant status"},
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()
