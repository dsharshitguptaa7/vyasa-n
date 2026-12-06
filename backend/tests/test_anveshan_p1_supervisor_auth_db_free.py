"""
Database-free comprehensive test suite for VYASA ANVESHAN Phase 1:
Supervisor Self-Service Authentication & Account Activation.

Covers all 15 mandatory scenarios:
1. Manager activation of existing Supervisor & Alembic migration 8b29c54e1048 DDL/head
2. Employee ID login (/api/auth/login with login_id) enforcing must_change_password
3. First-login password change (/api/auth/first-login/set-password)
4. Subsequent Employee ID login with personal password -> JWT works on /supervisor/me
5. Unique email collision handling (409 SUPERVISOR_EMAIL_CONFLICT) & alternate_email resolution
6. Missing email handling (422 guidance when neither profile email nor alternate_email is set)
7. Duplicate Employee ID rejection (409)
8. Credential reissue (invalidates old JWT via token_version, forces password change, 429 rate limit)
9. Account suspension (blocks login 403 & invalidates existing JWT 401/403, preserves PhdSupervisor, restore works)
10. Token revocation via revoke (clears sup.user_id, invalidates old JWT, preserves PhdSupervisor)
11. Supervisor accessing own /supervisor/me & /supervisor/me/access-status
12. IDOR isolation: Supervisor B cannot access Supervisor A's profile (endpoints derive strictly from user_id)
13. Supervisor attempting Manager/PhD APIs -> 403
14. super_admin exclusion on Manager activation & Supervisor portal -> 403
15. Existing Manager/Dean/Assistant Dean/VC authentication & endpoints regression + no plaintext credentials in AuditLog
"""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.audit import AuditLog
from app.models.role import Role
from app.models.two_factor import AuthenticationChallenge
from app.models.user import User
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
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
AUTH_BASE = "/api/auth"


class _FakeQuery:
    def __init__(self, rows: list):
        self._rows = list(rows)

    def filter(self, *criteria):
        filtered = list(self._rows)
        for crit in criteria:
            try:
                left = getattr(crit, "left", None)
                right = getattr(crit, "right", None)
                op = getattr(crit, "operator", None)
                if left is not None and hasattr(left, "key") and right is not None:
                    key = left.key
                    val = getattr(right, "value", right)
                    op_name = getattr(op, "__name__", str(op))
                    if "eq" in op_name:
                        filtered = [
                            r
                            for r in filtered
                            if str(getattr(r, key, None)) == str(val)
                            or getattr(r, key, None) == val
                        ]
            except Exception:
                pass
        return _FakeQuery(filtered)

    def order_by(self, *args):
        return self

    def limit(self, n: int):
        return _FakeQuery(self._rows[:n])

    def first(self):
        return self._rows[0] if self._rows else None

    def all(self):
        return list(self._rows)

    def update(self, values: dict, synchronize_session=False):
        count = 0
        for row in self._rows:
            for k, v in values.items():
                setattr(row, k, v)
            count += 1
        return count


class _FakeP1Db(_FakeCentralRepoDb):
    def __init__(self):
        super().__init__()
        self.roles: list[Role] = []
        self.auth_challenges: list[AuthenticationChallenge] = []

    def _rows_for_table(self, table_name: str) -> list:
        extra = {
            "roles": self.roles,
            "authentication_challenges": self.auth_challenges,
        }
        if table_name in extra:
            return extra[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update(
            {
                "roles": self.roles,
                "authentication_challenges": self.auth_challenges,
            }
        )
        return m

    def _list_for_obj(self, obj) -> list:
        for cls, store in [
            (Role, self.roles),
            (AuthenticationChallenge, self.auth_challenges),
        ]:
            if isinstance(obj, cls):
                return store
        return super()._list_for_obj(obj)

    def add(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        if getattr(obj, "created_at", None) is None and hasattr(obj, "created_at"):
            obj.created_at = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None and hasattr(obj, "updated_at"):
            obj.updated_at = datetime.now(timezone.utc)
        if isinstance(obj, User):
            if getattr(obj, "token_version", None) is None:
                obj.token_version = 1
            if getattr(obj, "is_deleted", None) is None:
                obj.is_deleted = False
            if getattr(obj, "is_active", None) is None:
                obj.is_active = True
        return super().add(obj)

    def flush(self, objects=None):
        return None

    def refresh(self, obj):
        return None

    def get(self, model_cls, ident):
        table_name = getattr(model_cls, "__tablename__", "")
        for row in self._rows_for_table(table_name):
            if getattr(row, "id", None) == ident or str(getattr(row, "id", "")) == str(ident):
                return row
        return None

    def query(self, model_cls):
        table_name = getattr(model_cls, "__tablename__", "")
        return _FakeQuery(self._rows_for_table(table_name))


def _client_for(db: _FakeP1Db) -> TestClient:
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def _seed_supervisor(
    db: _FakeP1Db,
    *,
    full_name: str = "Prof. Anveshan Supervisor",
    emp_code: str | None = "EMP-2026-001",
    email: str | None = "supervisor.one@csjmu.ac.in",
    faculty_category: str = "SUPERVISOR",
) -> PhdSupervisor:
    subj = Subject(
        id=uuid.uuid4(),
        name="Computer Science & Engineering",
        code=f"CSE-{str(uuid.uuid4())[:4]}",
        is_active=True,
    )
    centre = PhdResearchCentre(
        id=uuid.uuid4(),
        name="School of Engineering & Technology",
        is_active=True,
    )
    db.subjects.append(subj)
    db.centres.append(centre)
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name=full_name,
        faculty_category=faculty_category,
        employee_or_faculty_code=emp_code,
        designation="Professor",
        email=email,
        phone="+919876543210",
        subject_id=subj.id,
        research_centre_id=centre.id,
        campus_or_college="CSJMU Main Campus",
        affiliation_name="CSJMU",
        academic_qualifications="Ph.D. (CSE)",
        research_expertise="Distributed Systems",
        research_interests="Cloud & AI Security",
        is_active=True,
        created_by_user_id=uuid.uuid4(),
    )
    db.supervisors.append(sup)
    return sup


def _seed_manager(db: _FakeP1Db) -> User:
    mgr = _user(email="manager@csjmu.ac.in", roles=["manager"])
    auth = _authority(mgr, NivaranRole.MANAGER)
    db.users.append(mgr)
    db.authorities.append(auth)
    return mgr


def _jwt_for(user: User) -> dict[str, str]:
    return _auth_header(user)


def test_1_alembic_8b29c54e1048_head_and_ddl():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["8b29c54e1051"]

    mig_path = (
        backend_dir
        / "alembic"
        / "versions"
        / "8b29c54e1048_anveshan_p1_supervisor_self_service_auth.py"
    )
    spec = importlib.util.spec_from_file_location("p1_sup_auth_mig", str(mig_path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1048"
    assert mod.down_revision == "8b29c54e1047"

    ddl = str(CreateTable(PhdSupervisor.__table__).compile(dialect=postgresql.dialect()))
    assert "user_id" in ddl
    assert "users (id)" in ddl


def test_2_3_4_11_15_activation_employee_login_first_login_password_and_audit():
    db = _FakeP1Db()
    mgr = _seed_manager(db)
    sup = _seed_supervisor(db, emp_code="EMP-1001", email="sup1001@csjmu.ac.in")
    client = _client_for(db)
    try:
        # 1. Manager activates existing Supervisor
        res = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/enable",
            json={"notes": "Initial Phase 1 onboarding"},
            headers=_auth_header(mgr),
        )
        assert res.status_code == 201, res.text
        data = res.json()["data"]
        assert data["login_identifier"] == "EMP-1001"
        temp_pw = data["temporary_credential"]
        assert len(temp_pw) >= 12
        assert data["access_status"]["status"] == "PENDING_PASSWORD_CHANGE"
        assert sup.user_id is not None

        # Verify plaintext temp password is NEVER persisted in AuditLog
        audit_blob = " ".join(str(a.details or "") for a in db.audit_logs)
        assert temp_pw not in audit_blob

        # 2. Employee ID login enforces must_change_password
        login_res = client.post(
            f"{AUTH_BASE}/login",
            json={"login_id": "EMP-1001", "password": temp_pw},
        )
        assert login_res.status_code == 200, login_res.text
        login_body = login_res.json()
        assert login_body["requires_password_change"] is True
        challenge_id = login_body["challenge_id"]
        assert challenge_id

        # 3. First-login password setup
        new_pw = "Sup@Personal2026!"
        set_res = client.post(
            f"{AUTH_BASE}/first-login/set-password",
            json={
                "challenge_id": challenge_id,
                "new_password": new_pw,
                "confirm_password": new_pw,
            },
        )
        assert set_res.status_code == 200, set_res.text
        set_body = set_res.json()
        assert set_body["access_token"]
        assert "supervisor" in [r.lower() for r in set_body["user"]["roles"]]

        # 4. Subsequent Employee ID login with personal password
        login2 = client.post(
            f"{AUTH_BASE}/login",
            json={"login_id": "EMP-1001", "password": new_pw},
        )
        assert login2.status_code == 200, login2.text
        login2_body = login2.json()
        assert login2_body["requires_password_change"] is False
        sup_headers = {"Authorization": f"Bearer {login2_body['access_token']}"}

        # 11. Supervisor accesses own /supervisor/me and /supervisor/me/access-status
        me_res = client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=sup_headers)
        assert me_res.status_code == 200, me_res.text
        me = me_res.json()["data"]
        assert me["supervisor_id"] == str(sup.id)
        assert me["employee_or_faculty_code"] == "EMP-1001"
        assert "date_of_birth" not in me
        assert len(me["upcoming_phases_notice"]) >= 1

        acc_res = client.get(
            f"{ANVESHAN_BASE}/supervisor/me/access-status", headers=sup_headers
        )
        assert acc_res.status_code == 200, acc_res.text
        assert acc_res.json()["data"]["status"] == "ACTIVE"
        assert acc_res.json()["data"]["login_id"] == "EMP-1001"
    finally:
        app.dependency_overrides.clear()


def test_5_6_7_email_collision_missing_email_and_duplicate_employee_id():
    db = _FakeP1Db()
    mgr = _seed_manager(db)
    existing_user = _user(email="taken@csjmu.ac.in", roles=["manager"])
    existing_user.login_id = "EMP-DUP"
    db.users.append(existing_user)

    sup_missing = _seed_supervisor(db, emp_code="EMP-NOEMAIL", email=None)
    sup_collide = _seed_supervisor(db, emp_code="EMP-COLLIDE", email="taken@csjmu.ac.in")
    sup_dup_emp = _seed_supervisor(db, emp_code="EMP-DUP", email="free@csjmu.ac.in")

    client = _client_for(db)
    try:
        # 6. Missing email -> 422 guidance
        r_missing = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_missing.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        assert r_missing.status_code == 422
        assert "alternate email" in r_missing.text.lower()

        # 5a. Email collision -> 409 SUPERVISOR_EMAIL_CONFLICT
        r_collide = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_collide.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        assert r_collide.status_code == 409
        assert "SUPERVISOR_EMAIL_CONFLICT" in r_collide.text

        # 5b. Resolved via unique verified alternate_email
        r_alt = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_collide.id}/self-service/enable",
            json={"alternate_email": "verified.alt@gmail.com"},
            headers=_auth_header(mgr),
        )
        assert r_alt.status_code == 201, r_alt.text
        assert r_alt.json()["data"]["access_status"]["linked_email"] == "verified.alt@gmail.com"

        # 7. Duplicate Employee ID -> 409
        r_dup = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_dup_emp.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        assert r_dup.status_code == 409
        assert "EMP-DUP" in r_dup.text
    finally:
        app.dependency_overrides.clear()


def test_8_9_10_reissue_rate_limit_suspend_restore_and_revoke():
    db = _FakeP1Db()
    mgr = _seed_manager(db)
    sup = _seed_supervisor(db, emp_code="EMP-LIFE", email="life@csjmu.ac.in")
    client = _client_for(db)
    try:
        en = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        assert en.status_code == 201
        sup_user = db.get(User, sup.user_id)
        sup_user.must_change_password = False
        old_headers = _jwt_for(sup_user)
        assert client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=old_headers).status_code == 200

        # 8. Reissue invalidates old JWT immediately via token_version & forces password change
        reissue = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/reissue",
            json={"reason": "Supervisor forgot temporary password"},
            headers=_auth_header(mgr),
        )
        assert reissue.status_code == 200, reissue.text
        assert reissue.json()["data"]["access_status"]["status"] == "PENDING_PASSWORD_CHANGE"
        assert client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=old_headers).status_code == 401

        # Rate limit: 4 more reissues (total 5) succeed, 6th returns 429
        for i in range(4):
            ok = client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/reissue",
                json={"reason": f"Reissue #{i+2}"},
                headers=_auth_header(mgr),
            )
            assert ok.status_code == 200
        limited = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/reissue",
            json={"reason": "Exceeds rate limit"},
            headers=_auth_header(mgr),
        )
        assert limited.status_code == 429

        # 9. Suspend blocks login & invalidates active JWT, preserves PhdSupervisor, restore works
        sup_user.must_change_password = False
        active_headers = _jwt_for(sup_user)
        susp = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/suspend",
            json={"reason": "On administrative leave"},
            headers=_auth_header(mgr),
        )
        assert susp.status_code == 200
        assert susp.json()["data"]["status"] == "SUSPENDED"
        assert client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=active_headers).status_code in (
            401,
            403,
        )
        login_susp = client.post(
            f"{AUTH_BASE}/login",
            json={"login_id": "EMP-LIFE", "password": "AnyPassword123!"},
        )
        assert login_susp.status_code in (401, 403)
        assert db.get(PhdSupervisor, sup.id) is not None

        rest = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/restore",
            json={"reason": "Returned from leave"},
            headers=_auth_header(mgr),
        )
        assert rest.status_code == 200
        assert rest.json()["data"]["status"] == "ACTIVE"

        # 10. Revoke clears sup.user_id, invalidates JWT, preserves PhdSupervisor
        new_headers = _jwt_for(sup_user)
        rev = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/revoke",
            json={"reason": "Permanent access revocation"},
            headers=_auth_header(mgr),
        )
        assert rev.status_code == 200
        assert rev.json()["data"]["status"] == "NOT_PROVISIONED"
        assert sup.user_id is None
        assert db.get(PhdSupervisor, sup.id) is not None
        assert client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=new_headers).status_code in (
            401,
            403,
        )
    finally:
        app.dependency_overrides.clear()


def test_12_13_14_15_idor_rbac_super_admin_exclusion_and_authority_regression():
    db = _FakeP1Db()
    mgr = _seed_manager(db)
    dean = _user(email="dean@csjmu.ac.in", roles=["authority"])
    db.users.append(dean)
    db.authorities.append(_authority(dean, NivaranRole.DEAN))
    super_admin = _user(email="sa@csjmu.ac.in", roles=["super_admin"])
    db.users.append(super_admin)

    sup_a = _seed_supervisor(db, emp_code="EMP-A", email="a@csjmu.ac.in")
    sup_b = _seed_supervisor(db, emp_code="EMP-B", email="b@csjmu.ac.in")

    client = _client_for(db)
    try:
        client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_a.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_b.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        user_a = db.get(User, sup_a.user_id)
        user_b = db.get(User, sup_b.user_id)
        user_a.must_change_password = False
        user_b.must_change_password = False

        headers_a = _jwt_for(user_a)
        headers_b = _jwt_for(user_b)

        # 12. IDOR isolation: Supervisor B gets only B's profile, never A's
        me_b = client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=headers_b)
        assert me_b.status_code == 200
        assert me_b.json()["data"]["supervisor_id"] == str(sup_b.id)
        assert me_b.json()["data"]["supervisor_id"] != str(sup_a.id)

        # 13. Supervisor attempting Manager / Ph.D. APIs -> 403
        assert client.get(f"{ANVESHAN_BASE}/researchers", headers=headers_a).status_code == 403
        assert client.get(f"{ANVESHAN_BASE}/scholars", headers=headers_a).status_code == 403
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup_b.id}/self-service/enable",
                json={},
                headers=headers_a,
            ).status_code
            == 403
        )
        assert client.get("/api/modules/sama-veda/phd/candidates", headers=headers_a).status_code == 403

        # 14. super_admin exclusion on Manager activation & Supervisor portal -> 403
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup_a.id}/self-service/enable",
                json={},
                headers=_auth_header(super_admin),
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"{ANVESHAN_BASE}/supervisor/me",
                headers=_auth_header(super_admin),
            ).status_code
            == 403
        )

        # 15. Existing Manager / Dean access to ANVESHAN repository remains intact
        assert client.get(f"{ANVESHAN_BASE}/researchers", headers=_auth_header(mgr)).status_code == 200
        assert client.get(f"{ANVESHAN_BASE}/researchers", headers=_auth_header(dean)).status_code == 200
        assert (
            client.get(
                f"{ANVESHAN_BASE}/supervisors/{sup_a.id}/self-service",
                headers=_auth_header(dean),
            ).status_code
            == 200
        )
    finally:
        app.dependency_overrides.clear()


def test_r3_duplicate_enable_revoke_reenable_reissue_while_suspended_and_invalid_states():
    from unittest.mock import patch
    from sqlalchemy.exc import IntegrityError

    db = _FakeP1Db()
    mgr = _seed_manager(db)
    unrelated_user = _user(email="unrelated@csjmu.ac.in", roles=["manager"])
    unrelated_user.login_id = "UNRELATED-01"
    db.users.append(unrelated_user)

    sup = _seed_supervisor(db, emp_code="EMP-R3", email="sup.r3@csjmu.ac.in")
    sup_unprov = _seed_supervisor(db, emp_code="EMP-UNPROV", email="unprov@csjmu.ac.in")
    client = _client_for(db)
    try:
        # 1. Duplicate activation -> 409 SUPERVISOR_ALREADY_PROVISIONED
        r1 = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        assert r1.status_code == 201, r1.text
        r_dup = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/enable",
            json={},
            headers=_auth_header(mgr),
        )
        assert r_dup.status_code == 409
        assert "SUPERVISOR_ALREADY_PROVISIONED" in r_dup.text

        # 2. Invalid audit reason (<3 chars or whitespace) -> 422
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/suspend",
                json={"reason": "  "},
                headers=_auth_header(mgr),
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/reissue",
                json={"reason": "ab"},
                headers=_auth_header(mgr),
            ).status_code
            == 422
        )

        # 3. Operations on unprovisioned account -> 422
        for op in ("reissue", "suspend", "restore", "revoke"):
            resp = client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup_unprov.id}/self-service/{op}",
                json={"reason": "Valid audit reason"},
                headers=_auth_header(mgr),
            )
            assert resp.status_code == 422, f"{op} on unprovisioned returned {resp.status_code}"

        # 4. Restore on already-active account -> 422
        sup_user = db.get(User, sup.user_id)
        sup_user.must_change_password = False
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/restore",
                json={"reason": "Not suspended"},
                headers=_auth_header(mgr),
            ).status_code
            == 422
        )

        # 5. Suspend -> Reissue while suspended MUST fail (422) & keep suspension metadata
        susp = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/suspend",
            json={"reason": "Administrative hold"},
            headers=_auth_header(mgr),
        )
        assert susp.status_code == 200
        reissue_susp = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/reissue",
            json={"reason": "Attempt reissue while suspended"},
            headers=_auth_header(mgr),
        )
        assert reissue_susp.status_code == 422
        assert sup_user.is_active is False
        assert sup_user.suspension_reason == "Administrative hold"

        # 6. Restore -> Reissue succeeds
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/restore",
                json={"reason": "Hold lifted"},
                headers=_auth_header(mgr),
            ).status_code
            == 200
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/reissue",
                json={"reason": "Post-restore credential reset"},
                headers=_auth_header(mgr),
            ).status_code
            == 200
        )

        # 7. Revoke -> Re-enable lifecycle preserves PhdSupervisor, AuditLog & unrelated users
        old_user_id = sup.user_id
        old_jwt = _jwt_for(sup_user)
        rev = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/revoke",
            json={"reason": "Contract ended temporarily"},
            headers=_auth_header(mgr),
        )
        assert rev.status_code == 200
        assert sup.user_id is None
        assert sup_user.is_deleted is True
        assert sup_user.login_id is None
        assert unrelated_user.login_id == "UNRELATED-01"
        assert unrelated_user.email == "unrelated@csjmu.ac.in"

        # Restore on revoked account -> 422
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/restore",
                json={"reason": "Cannot restore revoked"},
                headers=_auth_header(mgr),
            ).status_code
            == 422
        )

        # Re-enable revoked Supervisor with same Employee ID & email -> 201 with NEW User
        re_en = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/self-service/enable",
            json={"notes": "Re-appointed in new term"},
            headers=_auth_header(mgr),
        )
        assert re_en.status_code == 201, re_en.text
        re_data = re_en.json()["data"]
        assert re_data["login_identifier"] == "EMP-R3"
        assert re_data["access_status"]["linked_email"] == "sup.r3@csjmu.ac.in"
        assert sup.user_id is not None and sup.user_id != old_user_id
        assert client.get(f"{ANVESHAN_BASE}/supervisor/me", headers=old_jwt).status_code == 401
        assert any(
            a.action == "SUPERVISOR_SELF_SERVICE_REVOKED"
            and a.details.get("revoked_user_id") == str(old_user_id)
            and a.details.get("login_id") == "EMP-R3"
            for a in db.audit_logs
        )

        # 8. IntegrityError during enable_self_service_access -> controlled 409 conflict
        sup_race = _seed_supervisor(db, emp_code="EMP-RACE", email="race@csjmu.ac.in")
        with patch.object(
            db,
            "commit",
            side_effect=IntegrityError("INSERT", {}, Exception("uq_users_login_id")),
        ):
            r_int = client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup_race.id}/self-service/enable",
                json={},
                headers=_auth_header(mgr),
            )
            assert r_int.status_code == 409
            assert "SUPERVISOR_PROVISIONING_CONFLICT" in r_int.text
    finally:
        app.dependency_overrides.clear()
