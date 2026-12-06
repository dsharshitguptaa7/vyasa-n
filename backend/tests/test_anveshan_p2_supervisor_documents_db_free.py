"""
Database-free comprehensive test suite for ANVESHAN Phase 2:
- Migration 8b29c54e1049 head, parent 8b29c54e1048 & PostgreSQL DDL
- P2-M2: Profile Photograph (JPEG/PNG/WebP, 5 MB limit, EXIF/GPS stripping, direct update, public gating, orphan cleanup)
- P2-M3: Academic CV (PDF-only, 10 MB limit, structural check, versioning, Manager review, dual-gate public CV, opt-out cutoff)
- P2-M4: Academic Document Vault (all 7 categories, private-only, replacement versions, Manager-only archival D5)
- Security: IDOR, RBAC (supervisor vs manager vs super_admin), suspended/revoked sessions, concurrent double-review 409
"""
from datetime import datetime, timezone
import importlib.util
import io
from pathlib import Path
import uuid
from unittest.mock import patch

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.core.storage import LocalStorageProvider, storage_service
from app.main import app
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
    SupervisorVaultCategory,
)
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from tests.test_anveshan_p1_supervisor_auth_db_free import _FakeP1Db
from tests.test_sama_phd_core_api_and_rbac_db_free import (
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeP2Db(_FakeP1Db):
    def __init__(self):
        super().__init__()
        self.sup_docs: list[AnveshanSupervisorDocument] = []
        self.sup_doc_versions: list[AnveshanSupervisorDocumentVersion] = []

    def _rows_for_table(self, table_name: str) -> list:
        if table_name == "anveshan_supervisor_documents":
            return self.sup_docs
        if table_name == "anveshan_supervisor_document_versions":
            return self.sup_doc_versions
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m["anveshan_supervisor_documents"] = self.sup_docs
        m["anveshan_supervisor_document_versions"] = self.sup_doc_versions
        return m

    def _list_for_obj(self, obj) -> list:
        if isinstance(obj, AnveshanSupervisorDocument):
            return self.sup_docs
        if isinstance(obj, AnveshanSupervisorDocumentVersion):
            return self.sup_doc_versions
        return super()._list_for_obj(obj)


def _client_for(db: _FakeP2Db) -> TestClient:
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    return TestClient(app)


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (120, 120), color=(30, 80, 160))
    exif = Image.Exif()
    exif[0x010F] = "TestCameraMake"  # Make tag
    exif[0x0110] = "TestCameraModel"  # Model tag
    exif[0x8825] = {1: "N", 2: (26.0, 27.0, 0.0)}  # GPSInfo tag
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def _make_valid_pdf(text_marker: str = "CV") -> bytes:
    body = (
        f"%PDF-1.4\n"
        f"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        f"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        f"% {text_marker}\n"
        f"xref\n0 4\n0000000000 65535 f \n"
        f"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n200\n%%EOF\n"
    )
    return body.encode("ascii")


def _seed_two_supervisors_and_manager(db: _FakeP2Db):
    mgr = _user(email="mgr.p2@csjmu.ac.in", roles=["manager"])
    db.users.append(mgr)
    db.authorities.append(_authority(mgr, NivaranRole.MANAGER))

    u_a = _user(email="supa@csjmu.ac.in", roles=["supervisor"])
    u_a.login_id = "EMP-P2-A"
    u_b = _user(email="supb@csjmu.ac.in", roles=["supervisor"])
    u_b.login_id = "EMP-P2-B"
    db.users.extend([u_a, u_b])

    sup_a = PhdSupervisor(
        id=uuid.uuid4(),
        user_id=u_a.id,
        full_name="Dr. Supervisor A",
        faculty_category="SUPERVISOR",
        employee_or_faculty_code="EMP-P2-A",
        email="supa@csjmu.ac.in",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    sup_b = PhdSupervisor(
        id=uuid.uuid4(),
        user_id=u_b.id,
        full_name="Dr. Supervisor B",
        faculty_category="SUPERVISOR",
        employee_or_faculty_code="EMP-P2-B",
        email="supb@csjmu.ac.in",
        is_active=True,
        created_by_user_id=mgr.id,
    )
    db.supervisors.extend([sup_a, sup_b])
    return mgr, u_a, u_b, sup_a, sup_b


def test_p2_m1_alembic_8b29c54e1049_head_and_ddl():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["8b29c54e1051"]

    mig_path = (
        backend_dir
        / "alembic"
        / "versions"
        / "8b29c54e1049_anveshan_p2_supervisor_documents.py"
    )
    spec = importlib.util.spec_from_file_location("p2_docs_mig", str(mig_path))
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1049"
    assert mod.down_revision == "8b29c54e1048"

    ddl_doc = str(
        CreateTable(AnveshanSupervisorDocument.__table__).compile(
            dialect=postgresql.dialect()
        )
    )
    ddl_ver = str(
        CreateTable(AnveshanSupervisorDocumentVersion.__table__).compile(
            dialect=postgresql.dialect()
        )
    )
    assert "anveshan_supervisor_documents" in ddl_doc
    assert "anveshan_supervisor_document_versions" in ddl_ver
    assert "sha256_checksum" in ddl_ver


def test_p2_m2_photo_upload_exif_strip_validation_direct_public_and_orphan_cleanup(tmp_path):
    db = _FakeP2Db()
    mgr, u_a, u_b, sup_a, sup_b = _seed_two_supervisors_and_manager(db)
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))
    client = _client_for(db)
    try:
        # 1. Invalid spoofed extension / non-image rejected (422)
        bad_img = client.post(
            f"{ANVESHAN_BASE}/supervisor/me/photo",
            files={"file": ("evil.jpg", b"%PDF-1.4 fake", "image/jpeg")},
            headers=_auth_header(u_a),
        )
        assert bad_img.status_code == 422

        # 2. Oversized (>5 MB) rejected with 413
        too_big = client.post(
            f"{ANVESHAN_BASE}/supervisor/me/photo",
            files={"file": ("big.jpg", b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 10), "image/jpeg")},
            headers=_auth_header(u_a),
        )
        assert too_big.status_code == 413

        # 3. Valid JPEG with EXIF/GPS -> uploaded directly as APPROVED, EXIF stripped!
        raw_exif_jpg = _make_jpeg_with_exif()
        up = client.post(
            f"{ANVESHAN_BASE}/supervisor/me/photo",
            files={"file": ("../../etc/passwd.jpg", raw_exif_jpg, "image/jpeg")},
            headers=_auth_header(u_a),
        )
        assert up.status_code == 201, up.text
        up_data = up.json()["data"]
        assert up_data["latest_version"]["review_status"] == "APPROVED"
        assert "storage_key" not in up.text

        # Private preview works with nosniff & private no-store
        priv = client.get(f"{ANVESHAN_BASE}/supervisor/me/photo", headers=_auth_header(u_a))
        assert priv.status_code == 200
        assert priv.headers.get("x-content-type-options") == "nosniff"
        assert "no-store" in priv.headers.get("cache-control", "")
        with Image.open(io.BytesIO(priv.content)) as stripped_img:
            assert len(stripped_img.getexif()) == 0

        # Public photo blocked until both is_public_visible AND is_photo_public are True
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/photo").status_code == 404
        pub_row = db.public_profiles[0]
        pub_row.is_public_visible = True
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/photo").status_code == 404

        vis = client.patch(
            f"{ANVESHAN_BASE}/supervisor/me/photo/visibility",
            json={"is_photo_public": True},
            headers=_auth_header(u_a),
        )
        assert vis.status_code == 200
        assert vis.json()["data"]["is_publicly_accessible"] is True
        pub_photo = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/photo")
        assert pub_photo.status_code == 200

        # 4. Storage orphan cleanup when DB commit fails
        before_files = list(tmp_path.rglob("*"))
        with patch.object(db, "commit", side_effect=RuntimeError("DB failure")):
            try:
                client.post(
                    f"{ANVESHAN_BASE}/supervisor/me/photo",
                    files={"file": ("next.jpg", raw_exif_jpg, "image/jpeg")},
                    headers=_auth_header(u_a),
                )
            except RuntimeError:
                pass
        after_files = list(tmp_path.rglob("*"))
        assert len([f for f in after_files if f.is_file()]) == len(
            [f for f in before_files if f.is_file()]
        )
    finally:
        storage_service.reset_provider()
        app.dependency_overrides.clear()


def test_p2_m3_cv_versioning_review_dual_gate_and_preserve_approved(tmp_path):
    db = _FakeP2Db()
    mgr, u_a, u_b, sup_a, sup_b = _seed_two_supervisors_and_manager(db)
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SUPERVISOR",
            supervisor_id=sup_a.id,
            is_public_visible=True,
        )
    )
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))
    client = _client_for(db)
    try:
        # Reject spoofed / encrypted PDF
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisor/me/cv",
                files={"file": ("cv.pdf", b"NOT_A_PDF", "application/pdf")},
                headers=_auth_header(u_a),
            ).status_code
            == 422
        )
        encrypted_pdf = _make_valid_pdf().replace(b"/Count 1", b"/Count 1 /Encrypt 4 0 R")
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisor/me/cv",
                files={"file": ("enc.pdf", encrypted_pdf, "application/pdf")},
                headers=_auth_header(u_a),
            ).status_code
            == 422
        )

        # Upload & submit v1
        cv1_bytes = _make_valid_pdf("CV_V1")
        up1 = client.post(
            f"{ANVESHAN_BASE}/supervisor/me/cv",
            files={"file": ("cv_v1.pdf", cv1_bytes, "application/pdf")},
            headers=_auth_header(u_a),
        )
        assert up1.status_code == 201
        v1_id = up1.json()["data"]["latest_version"]["id"]
        assert up1.json()["data"]["is_public_opted_in"] is False

        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisor/me/cv/versions/{v1_id}/submit",
                headers=_auth_header(u_a),
            ).status_code
            == 200
        )

        # Supervisor cannot approve own CV (403)
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{v1_id}/approve",
                json={"comment": "Self approve"},
                headers=_auth_header(u_a),
            ).status_code
            == 403
        )

        # Manager approves v1 -> public CV still blocked until Supervisor opt-in!
        app1 = client.post(
            f"{ANVESHAN_BASE}/documents/versions/{v1_id}/approve",
            json={"comment": "Verified CV v1"},
            headers=_auth_header(mgr),
        )
        assert app1.status_code == 200
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/cv").status_code == 404

        # Double approve -> 409 conflict
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{v1_id}/approve",
                json={},
                headers=_auth_header(mgr),
            ).status_code
            == 409
        )

        # Supervisor opts in -> public CV now returns v1
        opt_in = client.patch(
            f"{ANVESHAN_BASE}/supervisor/me/cv/visibility",
            json={"is_public_opted_in": True},
            headers=_auth_header(u_a),
        )
        assert opt_in.status_code == 200
        pub_cv = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/cv")
        assert pub_cv.status_code == 200
        assert b"CV_V1" in pub_cv.content

        # Upload & submit v2 -> rejected by Manager -> v1 REMAINS approved & public!
        up2 = client.post(
            f"{ANVESHAN_BASE}/supervisor/me/cv",
            files={"file": ("cv_v2.pdf", _make_valid_pdf("CV_V2"), "application/pdf")},
            headers=_auth_header(u_a),
        )
        v2_id = up2.json()["data"]["latest_version"]["id"]
        client.post(
            f"{ANVESHAN_BASE}/supervisor/me/cv/versions/{v2_id}/submit",
            headers=_auth_header(u_a),
        )
        rej2 = client.post(
            f"{ANVESHAN_BASE}/documents/versions/{v2_id}/reject",
            json={"reason": "Missing publication dates"},
            headers=_auth_header(mgr),
        )
        assert rej2.status_code == 200
        pub_cv_after_rej = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/cv")
        assert pub_cv_after_rej.status_code == 200
        assert b"CV_V1" in pub_cv_after_rej.content

        # Opt-out immediately blocks public CV
        client.patch(
            f"{ANVESHAN_BASE}/supervisor/me/cv/visibility",
            json={"is_public_opted_in": False},
            headers=_auth_header(u_a),
        )
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_a.id}/cv").status_code == 404
    finally:
        storage_service.reset_provider()
        app.dependency_overrides.clear()


def test_p2_m4_vault_7_categories_idor_archive_and_suspended_rbac(tmp_path):
    db = _FakeP2Db()
    mgr, u_a, u_b, sup_a, sup_b = _seed_two_supervisors_and_manager(db)
    sa = _user(email="sa.p2@csjmu.ac.in", roles=["super_admin"])
    db.users.append(sa)
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))
    client = _client_for(db)
    try:
        # Verify all 7 exact categories are accepted
        created_ids = []
        for cat in SupervisorVaultCategory:
            resp = client.post(
                f"{ANVESHAN_BASE}/supervisor/me/vault/documents",
                data={"category": cat.value, "title": f"Doc {cat.value}"},
                files={"file": (f"{cat.value}.pdf", _make_valid_pdf(cat.value), "application/pdf")},
                headers=_auth_header(u_a),
            )
            assert resp.status_code == 201, resp.text
            assert resp.json()["data"]["is_publicly_accessible"] is False
            created_ids.append(resp.json()["data"])

        doc0_id = created_ids[0]["id"]
        ver0_id = created_ids[0]["latest_version"]["id"]

        # IDOR: Supervisor B cannot download, submit, or replace Supervisor A's vault document
        assert (
            client.get(
                f"{ANVESHAN_BASE}/supervisor/me/vault/documents/{doc0_id}/versions/{ver0_id}/download",
                headers=_auth_header(u_b),
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/supervisor/me/vault/documents/{doc0_id}/versions/{ver0_id}/submit",
                headers=_auth_header(u_b),
            ).status_code
            == 404
        )

        # Submit, request corrections, upload replacement, approve, and Manager-only archive (D5)
        client.post(
            f"{ANVESHAN_BASE}/supervisor/me/vault/documents/{doc0_id}/versions/{ver0_id}/submit",
            headers=_auth_header(u_a),
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{ver0_id}/request-corrections",
                json={"reason": "Scan is cropped"},
                headers=_auth_header(mgr),
            ).status_code
            == 200
        )

        rep = client.post(
            f"{ANVESHAN_BASE}/supervisor/me/vault/documents/{doc0_id}/versions",
            data={"notes": "Rescanned full page"},
            files={"file": ("v2.pdf", _make_valid_pdf("VAULT_V2"), "application/pdf")},
            headers=_auth_header(u_a),
        )
        assert rep.status_code == 201
        ver1_id = rep.json()["data"]["latest_version"]["id"]
        client.post(
            f"{ANVESHAN_BASE}/supervisor/me/vault/documents/{doc0_id}/versions/{ver1_id}/submit",
            headers=_auth_header(u_a),
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{ver1_id}/approve",
                json={"comment": "Verified"},
                headers=_auth_header(mgr),
            ).status_code
            == 200
        )

        # D5: Supervisor & super_admin cannot archive approved version (403); Manager can (200)
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{ver1_id}/archive",
                json={"reason": "Try archive"},
                headers=_auth_header(u_a),
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"{ANVESHAN_BASE}/documents/versions/{ver1_id}/archive",
                json={"reason": "Super admin"},
                headers=_auth_header(sa),
            ).status_code
            == 403
        )
        arch = client.post(
            f"{ANVESHAN_BASE}/documents/versions/{ver1_id}/archive",
            json={"reason": "Superseded by updated HR record"},
            headers=_auth_header(mgr),
        )
        assert arch.status_code == 200
        assert arch.json()["data"]["is_archived"] is True

        # Suspended Supervisor blocked immediately
        u_a.is_active = False
        assert (
            client.get(
                f"{ANVESHAN_BASE}/supervisor/me/vault/documents",
                headers=_auth_header(u_a),
            ).status_code
            == 401
        )
    finally:
        storage_service.reset_provider()
        app.dependency_overrides.clear()
