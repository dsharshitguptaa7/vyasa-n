"""
Database-free comprehensive test suite for ANVESHAN Supervisor Direct Public Profile Update:
- Migration 8b29c54e1050 head, parent 8b29c54e1049 & PostgreSQL DDL
- Secret Key generation (8-char A-Z/a-z/0-9), one-time display, HMAC-SHA256 hash-only storage
- Regeneration & Revocation invalidating prior keys and active editing sessions
- Manager-only RBAC and super_admin / DEAN / supervisor exclusion
- Public verification: invalid Employee ID / Secret Key, rate limiting & lockout (429)
- Limited editing session: expiry, CSRF protection, privilege escalation / Bearer-token isolation
- Direct 7-field update, inactive Subject/Research Centre rejection, atomic rollback
- Public visibility flag preservation and filtered public profile projection
- Immutable identity & Scopus fields protection (extra='forbid')
"""
from datetime import datetime, timedelta, timezone
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.main import app
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.profile_key_models import AnveshanSupervisorProfileKey
from app.modules.anveshan.services.supervisor_profile_key_service import (
    EDIT_SESSION_COOKIE_NAME,
    generate_profile_secret_key,
    reset_profile_verification_throttle_for_tests,
)
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from tests.test_anveshan_p1_supervisor_auth_db_free import _FakeP1Db
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeDirectProfileDb(_FakeP1Db):
    def __init__(self):
        super().__init__()
        self.profile_keys: list[AnveshanSupervisorProfileKey] = []

    def _rows_for_table(self, table_name: str) -> list:
        if table_name == "anveshan_supervisor_profile_keys":
            return self.profile_keys
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m["anveshan_supervisor_profile_keys"] = self.profile_keys
        return m

    def _list_for_obj(self, obj) -> list:
        if isinstance(obj, AnveshanSupervisorProfileKey):
            return self.profile_keys
        return super()._list_for_obj(obj)


def _client_for(db: _FakeDirectProfileDb) -> TestClient:
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def _seed_base_entities(db: _FakeDirectProfileDb):
    reset_profile_verification_throttle_for_tests()
    mgr_user = _user(email="mgr@csjmu.ac.in", roles=["authority"])
    mgr_auth = _authority(mgr_user, NivaranRole.MANAGER)
    dean_user = _user(email="dean@csjmu.ac.in", roles=["authority"])
    dean_auth = _authority(dean_user, NivaranRole.DEAN)
    sa_user = _user(email="sa@csjmu.ac.in", roles=["super_admin"])
    sup_user = _user(email="sup@csjmu.ac.in", roles=["supervisor"])

    subj1 = Subject(id=uuid.uuid4(), name="Computer Science", code="CS", is_active=True)
    subj2 = Subject(id=uuid.uuid4(), name="Artificial Intelligence", code="AI", is_active=True)
    subj_inactive = Subject(id=uuid.uuid4(), name="Obsolete Subject", code="OBS", is_active=False)

    rc1 = PhdResearchCentre(
        id=uuid.uuid4(),
        name="CSJMU Main Research Centre",
        centre_code="RC-01",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Kanpur",
        is_active=True,
    )
    rc2 = PhdResearchCentre(
        id=uuid.uuid4(),
        name="School of Computing",
        centre_code="RC-02",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Kanpur",
        is_active=True,
    )
    rc_inactive = PhdResearchCentre(
        id=uuid.uuid4(),
        name="Closed Centre",
        centre_code="RC-OLD",
        centre_type="AFFILIATED_COLLEGE",
        city_or_campus="Kanpur",
        is_active=False,
    )

    sup = PhdSupervisor(
        id=uuid.uuid4(),
        user_id=sup_user.id,
        faculty_category="SUPERVISOR",
        full_name="Dr. Aarav Verma",
        designation="Professor",
        employee_or_faculty_code="EMP-2048",
        subject_id=subj1.id,
        research_centre_id=rc1.id,
        academic_qualifications="Ph.D. CS",
        research_expertise="Algorithms",
        research_interests="Graph Theory",
        is_active=True,
    )
    pub = AnveshanPublicProfile(
        id=uuid.uuid4(),
        target_type="SUPERVISOR",
        supervisor_id=sup.id,
        public_slug=f"dr-aarav-verma-{str(sup.id)[:8]}",
        is_public_visible=True,
        is_qualifications_public=True,
        is_interests_public=True,
        is_achievements_public=False,  # Intentionally hidden by Manager!
        academic_qualifications="Ph.D. CS",
        research_expertise="Algorithms",
        research_interests="Graph Theory",
        public_bio="Initial bio.",
        research_achievements="Initial hidden achievement.",
    )

    db.users.extend([mgr_user, dean_user, sa_user, sup_user])
    db.authorities.extend([mgr_auth, dean_auth])
    db.subjects.extend([subj1, subj2, subj_inactive])
    db.centres.extend([rc1, rc2, rc_inactive])
    db.supervisors.append(sup)
    db.public_profiles.append(pub)

    return {
        "mgr_headers": _auth_header(mgr_user),
        "dean_headers": _auth_header(dean_user),
        "sa_headers": _auth_header(sa_user),
        "sup_headers": _auth_header(sup_user),
        "sup": sup,
        "pub": pub,
        "subj1": subj1,
        "subj2": subj2,
        "subj_inactive": subj_inactive,
        "rc1": rc1,
        "rc2": rc2,
        "rc_inactive": rc_inactive,
    }


def test_migration_8b29c54e1050_chain_and_ddl():
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    assert "8b29c54e1051" in script.get_heads()
    rev = script.get_revision("8b29c54e1050")
    assert rev is not None
    assert rev.down_revision == "8b29c54e1049"

    ddl = str(
        CreateTable(AnveshanSupervisorProfileKey.__table__).compile(
            dialect=postgresql.dialect()
        )
    )
    assert "anveshan_supervisor_profile_keys" in ddl
    assert "uq_anv_sup_profile_key_supervisor_id" in ddl


def test_secret_key_generation_format_randomness_hash_and_rbac():
    keys = {generate_profile_secret_key() for _ in range(25)}
    assert len(keys) == 25
    for k in keys:
        assert len(k) == 8
        assert k.isalnum() and k.isascii()

    db = _FakeDirectProfileDb()
    ctx = _seed_base_entities(db)
    _client_for(db)
    client = TestClient(app, base_url="https://testserver")
    sup = ctx["sup"]

    try:
        # Non-managers (super_admin, DEAN, supervisor) must be rejected
        for bad_headers in (ctx["sa_headers"], ctx["dean_headers"], ctx["sup_headers"]):
            r_get = client.get(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key",
                headers=bad_headers,
            )
            assert r_get.status_code == 403
            r_gen = client.post(
                f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
                headers=bad_headers,
            )
            assert r_gen.status_code == 403

        # Manager generates key -> one-time display
        r1 = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        assert r1.status_code == 201
        issued = r1.json()["data"]
        secret = issued["secret_key"]
        assert len(secret) == 8 and secret.isalnum()
        assert issued["status"]["is_configured"] is True

        # Hash-only persistence & never logged in audit logs
        key_row = db.profile_keys[0]
        assert key_row.key_hash is not None
        assert key_row.key_hash.startswith("hmac_sha256$")
        assert secret not in key_row.key_hash
        for log in db.audit_logs:
            assert secret not in str(log.details)

        # GET status never exposes plaintext or hash
        r_status = client.get(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key",
            headers=ctx["mgr_headers"],
        )
        assert r_status.status_code == 200
        status_data = r_status.json()["data"]
        assert "secret_key" not in status_data
        assert "key_hash" not in status_data
        assert status_data["is_configured"] is True

        # Double generate returns 409 Conflict
        r_dup = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        assert r_dup.status_code == 409
    finally:
        app.dependency_overrides.clear()


def test_regeneration_revocation_rate_limit_and_session_isolation():
    db = _FakeDirectProfileDb()
    ctx = _seed_base_entities(db)
    _client_for(db)
    client = TestClient(app, base_url="https://testserver")
    sup = ctx["sup"]

    try:
        r_gen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        secret_1 = r_gen.json()["data"]["secret_key"]

        # Verify succeeds and sets HttpOnly cookie + CSRF token
        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret_1},
        )
        assert r_ver.status_code == 200
        csrf_1 = r_ver.json()["data"]["csrf_token"]
        session_cookie = client.cookies.get(EDIT_SESSION_COOKIE_NAME)
        assert session_cookie

        # Editing session token CANNOT be used as general Bearer token for Manager/PhD APIs
        r_priv = client.get(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key",
            headers={"Authorization": f"Bearer {session_cookie}"},
        )
        assert r_priv.status_code == 401

        # Missing/wrong CSRF header rejected
        r_no_csrf = client.get(f"{ANVESHAN_BASE}/public/profile-editor/session")
        assert r_no_csrf.status_code == 401

        # Regenerate invalidates old key AND active session
        r_regen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/regenerate",
            headers=ctx["mgr_headers"],
        )
        assert r_regen.status_code == 200
        secret_2 = r_regen.json()["data"]["secret_key"]
        assert secret_2 != secret_1

        r_stale_sess = client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/session",
            headers={"X-Anveshan-Edit-Csrf": csrf_1},
        )
        assert r_stale_sess.status_code == 401

        # Old key fails verification
        r_old_key = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret_1},
        )
        assert r_old_key.status_code == 401

        # 4 more wrong attempts -> 5th triggers 429 lockout
        for i in range(3):
            r_bad = client.post(
                f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
                json={"employee_id": "EMP-2048", "secret_key": "Wrong123"},
            )
            assert r_bad.status_code == 401
        r_lock = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": "Wrong123"},
        )
        assert r_lock.status_code == 429

        # Even valid secret_2 is blocked while locked
        r_locked_valid = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret_2},
        )
        assert r_locked_valid.status_code == 429

        # Revoke disables verification immediately
        r_rev = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/revoke",
            headers=ctx["mgr_headers"],
        )
        assert r_rev.status_code == 200
        assert r_rev.json()["data"]["is_configured"] is False

        r_after_rev = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret_2},
        )
        assert r_after_rev.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_direct_seven_field_update_visibility_and_rollback():
    db = _FakeDirectProfileDb()
    ctx = _seed_base_entities(db)
    _client_for(db)
    client = TestClient(app, base_url="https://testserver")
    sup = ctx["sup"]
    pub = ctx["pub"]

    try:
        r_gen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        secret = r_gen.json()["data"]["secret_key"]

        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret},
        )
        assert r_ver.status_code == 200
        csrf = r_ver.json()["data"]["csrf_token"]

        # Unknown / immutable fields (supervisor_id, full_name, is_public_visible) rejected
        r_forbid = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/profile",
            headers={"X-Anveshan-Edit-Csrf": csrf},
            json={"full_name": "Hacked Name", "academic_qualifications": "Ph.D. AI"},
        )
        assert r_forbid.status_code == 422

        # Inactive Research Centre rejected & entire update fails atomically (no partial save)
        r_inactive = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/profile",
            headers={"X-Anveshan-Edit-Csrf": csrf},
            json={
                "academic_qualifications": "Should Not Persist",
                "subject_id": str(ctx["subj2"].id),
                "research_centre_id": str(ctx["rc_inactive"].id),
            },
        )
        assert r_inactive.status_code == 422
        assert sup.academic_qualifications == "Ph.D. CS"
        assert sup.subject_id == ctx["subj1"].id

        # Valid 7-field update succeeds
        r_ok = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/profile",
            headers={"X-Anveshan-Edit-Csrf": csrf},
            json={
                "academic_qualifications": "Ph.D. (AI & ML), IIT Kanpur",
                "research_expertise": "Deep Learning & NLP",
                "research_interests": "Indic LLMs, Federated Learning",
                "public_bio": "Updated academic biography.",
                "research_achievements": "Best Paper Award 2025",
                "subject_id": str(ctx["subj2"].id),
                "research_centre_id": str(ctx["rc2"].id),
            },
        )
        assert r_ok.status_code == 200
        updated = r_ok.json()["data"]
        assert updated["academic_qualifications"] == "Ph.D. (AI & ML), IIT Kanpur"
        assert updated["subject_id"] == str(ctx["subj2"].id)
        assert updated["research_centre_id"] == str(ctx["rc2"].id)

        # Visibility flags preserved (is_achievements_public remains False)
        assert pub.is_public_visible is True
        assert pub.is_achievements_public is False

        # Public profile reflects updated visible fields, hides achievements
        r_pub = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_pub.status_code == 200
        pub_data = r_pub.json()["data"]
        assert pub_data["academic_qualifications"] == "Ph.D. (AI & ML), IIT Kanpur"
        assert pub_data["research_expertise"] == "Deep Learning & NLP"
        assert pub_data["research_interests"] == "Indic LLMs, Federated Learning"
        assert pub_data["public_bio"] == "Updated academic biography."
        assert pub_data["department_or_subject"] == "Artificial Intelligence"
        assert pub_data["research_centre_name"] == "School of Computing"
        assert pub_data["public_achievements"] is None

        # No fixed time-based expiry: active_session_expires_at is None and session remains valid
        assert db.profile_keys[0].active_session_expires_at is None
        r_still_active = client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/session",
            headers={"X-Anveshan-Edit-Csrf": csrf},
        )
        assert r_still_active.status_code == 200
        assert r_still_active.json()["data"]["session_expires_at"] is None
    finally:
        app.dependency_overrides.clear()


def test_workspace_cookie_csrf_logout_and_bearer_isolation_regression():
    db = _FakeDirectProfileDb()
    ctx = _seed_base_entities(db)
    _client_for(db)
    client = TestClient(app, base_url="https://testserver")
    sup = ctx["sup"]

    try:
        r_gen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        secret = r_gen.json()["data"]["secret_key"]

        # 1. Valid key verification sets HttpOnly cookie on /api/modules/anveshan/public/profile-editor
        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret},
        )
        assert r_ver.status_code == 200
        set_cookie_hdr = r_ver.headers.get("set-cookie", "")
        assert EDIT_SESSION_COOKIE_NAME in set_cookie_hdr
        assert "HttpOnly" in set_cookie_hdr
        assert "Path=/api/modules/anveshan/public/profile-editor" in set_cookie_hdr
        csrf = r_ver.json()["data"]["csrf_token"]

        # 2 & 5. Browser-equivalent workspace GET succeeds with cookie + exact CSRF header
        r_ws_ok = client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": csrf},
        )
        assert r_ws_ok.status_code == 200
        assert r_ws_ok.json()["data"]["supervisor_id"] == str(sup.id)

        # 3. Missing CSRF token is rejected
        r_missing_csrf = client.get(f"{ANVESHAN_BASE}/public/profile-editor/workspace")
        assert r_missing_csrf.status_code == 401

        # 4. Incorrect CSRF token is rejected
        r_bad_csrf = client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": "wrong-csrf-token"},
        )
        assert r_bad_csrf.status_code == 401

        # 9. Ordinary Bearer authentication (even Manager/Supervisor JWT) cannot access workspace without edit session
        r_bearer_only = TestClient(app).get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={**ctx["mgr_headers"], "X-Anveshan-Edit-Csrf": csrf},
        )
        assert r_bearer_only.status_code == 401

        # 7. Logout invalidates the session
        r_logout = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/logout",
            headers={"X-Anveshan-Edit-Csrf": csrf},
        )
        assert r_logout.status_code == 200
        r_after_logout = client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": csrf},
        )
        assert r_after_logout.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_editor_session_persists_past_15_minutes_and_revokes_on_logout_or_key_rotation(monkeypatch):
    import jwt as pyjwt
    from app.core.config import settings
    from app.modules.anveshan.services import supervisor_profile_key_service as key_svc_mod

    db = _FakeDirectProfileDb()
    ctx = _seed_base_entities(db)
    _client_for(db)
    client = TestClient(app, base_url="https://testserver")
    sup = ctx["sup"]

    try:
        r_gen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
            headers=ctx["mgr_headers"],
        )
        secret = r_gen.json()["data"]["secret_key"]

        # Verify in production mode 2 hours in the past, then restore real clock (> 15 minutes later)
        real_datetime = key_svc_mod.datetime

        class _TwoHoursAgoDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return real_datetime.now(tz or timezone.utc) - timedelta(hours=2)

        monkeypatch.setattr(settings, "NODE_ENV", "production")
        monkeypatch.setattr(key_svc_mod, "datetime", _TwoHoursAgoDatetime)
        r_ver = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": secret},
        )
        monkeypatch.setattr(key_svc_mod, "datetime", real_datetime)

        assert r_ver.status_code == 200
        verify_data = r_ver.json()["data"]
        assert verify_data["expires_at"] is None
        assert verify_data["edit_state"]["session_expires_at"] is None
        csrf = verify_data["csrf_token"]

        set_cookie_hdr = r_ver.headers.get("set-cookie", "")
        assert EDIT_SESSION_COOKIE_NAME in set_cookie_hdr
        assert "HttpOnly" in set_cookie_hdr
        assert "Secure" in set_cookie_hdr
        assert "samesite=lax" in set_cookie_hdr.lower()
        assert "max-age=" not in set_cookie_hdr.lower()
        assert "expires=" not in set_cookie_hdr.lower()

        editor_cookie = r_ver.cookies.get(EDIT_SESSION_COOKIE_NAME)
        assert editor_cookie
        decoded = pyjwt.decode(
            editor_cookie,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            issuer=key_svc_mod.EDIT_SESSION_ISSUER,
        )
        assert "exp" not in decoded
        assert decoded["purpose"] == key_svc_mod.EDIT_SESSION_PURPOSE
        assert decoded["sup_id"] == str(sup.id)

        # More than 15 minutes (2 hours) have passed since verification; editor access must continue
        r_ws_after_2h = client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": csrf},
        )
        assert r_ws_after_2h.status_code == 200
        assert r_ws_after_2h.json()["data"]["supervisor_id"] == str(sup.id)

        r_patch_after_2h = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/profile",
            headers={"X-Anveshan-Edit-Csrf": csrf},
            json={"public_bio": "Updated after 2 hours without re-auth."},
        )
        assert r_patch_after_2h.status_code == 200
        assert r_patch_after_2h.json()["data"]["public_bio"] == "Updated after 2 hours without re-auth."

        # Editor JWT cannot authenticate against normal app, Manager, Scopus, or PhD APIs
        editor_bearer = {"Authorization": f"Bearer {editor_cookie}"}
        assert TestClient(app).get(f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key", headers=editor_bearer).status_code in (401, 403)
        assert TestClient(app).get(f"{ANVESHAN_BASE}/supervisors", headers=editor_bearer).status_code in (401, 403)
        assert TestClient(app).get(f"{ANVESHAN_BASE}/scopus/lookup?scopus_id=12345", headers=editor_bearer).status_code in (401, 403)
        assert TestClient(app).get("/api/modules/sama-veda/phd/supervisors", headers=editor_bearer).status_code in (401, 403)

        # Manager regeneration immediately invalidates existing session
        r_regen = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/regenerate",
            headers=ctx["mgr_headers"],
        )
        assert r_regen.status_code == 200
        new_secret = r_regen.json()["data"]["secret_key"]
        assert client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": csrf},
        ).status_code == 401

        # Re-verify with regenerated key -> new session works, then Manager revoke invalidates it
        r_ver2 = client.post(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
            json={"employee_id": "EMP-2048", "secret_key": new_secret},
        )
        assert r_ver2.status_code == 200
        csrf2 = r_ver2.json()["data"]["csrf_token"]
        assert client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": csrf2},
        ).status_code == 200

        r_rev = client.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/revoke",
            headers=ctx["mgr_headers"],
        )
        assert r_rev.status_code == 200
        assert client.get(
            f"{ANVESHAN_BASE}/public/profile-editor/workspace",
            headers={"X-Anveshan-Edit-Csrf": csrf2},
        ).status_code == 401
    finally:
        app.dependency_overrides.clear()
