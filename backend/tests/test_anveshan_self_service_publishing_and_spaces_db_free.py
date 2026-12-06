"""
Database-free verification suite for ANVESHAN Supervisor Self-Service Publishing,
Always-Public Replace-Only CV Policy, Profile Photo Visibility, and DigitalOcean Spaces.
"""
import io
from typing import Dict
import uuid

from fastapi.testclient import TestClient
from PIL import Image

from app.core.storage import SpacesStorageProvider, storage_service
from app.main import app
from app.modules.anveshan.document_models import SupervisorDocumentReviewStatus
from tests.test_anveshan_direct_public_profile_update_db_free import _seed_base_entities
from tests.test_anveshan_extended_profile_editor_db_free import (
    _FakeExtendedEditorDb,
    _client_for,
)

ANVESHAN_BASE = "/api/modules/anveshan"


class _FakeSpacesS3Client:
    """In-memory S3-compatible client simulating DigitalOcean Spaces."""

    def __init__(self, *, fail_on_put: bool = False):
        self.objects: Dict[str, dict] = {}
        self.fail_on_put = fail_on_put

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str, ACL: str, Metadata: dict):
        if self.fail_on_put:
            raise RuntimeError("Simulated Spaces upload outage")
        self.objects[Key] = {
            "Bucket": Bucket,
            "Key": Key,
            "Body": Body,
            "ContentType": ContentType,
            "ACL": ACL,
            "Metadata": Metadata,
        }

    def get_object(self, *, Bucket: str, Key: str):
        if Key not in self.objects:
            raise RuntimeError(f"404 NoSuchKey: {Key}")
        return {"Body": io.BytesIO(self.objects[Key]["Body"])}

    def head_object(self, *, Bucket: str, Key: str):
        if Key not in self.objects:
            raise RuntimeError(f"404 NoSuchKey: {Key}")
        obj = self.objects[Key]
        return {
            "ContentLength": len(obj["Body"]),
            "ContentType": obj["ContentType"],
            "Metadata": obj["Metadata"],
        }

    def delete_object(self, *, Bucket: str, Key: str):
        self.objects.pop(Key, None)


def _make_jpeg_bytes(color=(30, 80, 140)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=color)
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_pdf_bytes(marker: str) -> bytes:
    return (
        f"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        f"2 0 obj\n<< /Type /Pages /Count 0 /Kids [] /Note ({marker}) >>\nendobj\n"
        f"xref\n0 3\n0000000000 65535 f \n0000000009 00000 n \n"
        f"trailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n0\n%%EOF\n"
    ).encode("utf-8")


def _open_editor_session(client: TestClient, mgr_headers: dict, sup):
    r_gen = client.post(
        f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
        headers=mgr_headers,
    )
    assert r_gen.status_code in (200, 201)
    secret = r_gen.json()["data"]["secret_key"]

    r_ver = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
        json={"employee_id": sup.employee_or_faculty_code, "secret_key": secret},
    )
    assert r_ver.status_code == 200
    csrf = r_ver.json()["data"]["csrf_token"]
    return {"X-Anveshan-Edit-Csrf": csrf}


def test_direct_self_service_publishes_all_sections_immediately_and_prefers_canonical_data(tmp_path):
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    pub = ctx["pub"]

    # Simulate stale AnveshanPublicProfile values & disabled Manager flags
    pub.is_public_visible = True
    pub.is_qualifications_public = False
    pub.is_interests_public = False
    pub.is_achievements_public = False
    pub.academic_qualifications = "Stale Old Qualification"
    sup.academic_qualifications = "Ph.D. (Canonical Latest)"

    client = _client_for(db)
    try:
        headers = _open_editor_session(client, ctx["mgr_headers"], sup)

        # Update Research & Bio, Identifiers, Publications, Projects, Patents, Awards
        r_res = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/research-areas",
            headers=headers,
            json={
                "primary_research_area": "Distributed AI",
                "research_areas": ["Distributed AI", "Federated Learning"],
                "research_keywords": ["LLMs", "Privacy"],
                "research_expertise": "Cloud & Edge AI",
                "research_interests": "Indic NLP",
                "public_bio": "Professor of Computer Science.",
            },
        )
        assert r_res.status_code == 200

        r_id = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/identifiers",
            headers=headers,
            json={
                "orcid": "0000-0002-1825-0097",
                "wos_researcher_id": "ABC-1234-2025",
                "google_scholar_url": "https://scholar.google.com/citations?user=test",
            },
        )
        assert r_id.status_code == 200

        r_pub = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/publications",
            headers=headers,
            json={
                "publication_type": "JOURNAL",
                "title": "Self-Published Paper",
                "authors": "Dr. A. Verma",
                "venue_name": "IEEE Access",
                "publication_year": 2026,
                "indexing": "SCOPUS",
            },
        )
        assert r_pub.status_code == 200

        r_proj = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/projects",
            headers=headers,
            json={
                "title": "DST AI Grant",
                "role": "PRINCIPAL_INVESTIGATOR",
                "funding_agency": "DST",
                "status": "ONGOING",
            },
        )
        assert r_proj.status_code == 200

        r_pat = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/patents",
            headers=headers,
            json={
                "title": "Edge Inference Patent",
                "patent_number": "IN-2026-001",
                "inventors": "Dr. A. Verma",
                "current_status": "GRANTED",
            },
        )
        assert r_pat.status_code == 200

        r_aw = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/awards",
            headers=headers,
            json={
                "award_name": "Best Researcher Award",
                "awarding_organization": "CSJMU",
                "award_year": 2026,
            },
        )
        assert r_aw.status_code == 200

        # Public profile immediately reflects all sections WITHOUT Manager approval
        r_public = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert r_public.status_code == 200
        data = r_public.json()["data"]
        assert data["academic_qualifications"] == "Ph.D. (Canonical Latest)"
        assert data["public_bio"] == "Professor of Computer Science."
        assert data["primary_research_area"] == "Distributed AI"
        assert data["orcid"] == "0000-0002-1825-0097"
        assert any(p["title"] == "Self-Published Paper" for p in data["publications"])
        assert any(p["title"] == "DST AI Grant" for p in data["projects"])
        assert any(p["title"] == "Edge Inference Patent" for p in data["patents"])
        assert any(a["award_name"] == "Best Researcher Award" for a in data["awards"])

        # Missing CSRF is rejected
        r_no_csrf = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/identifiers",
            json={"orcid": "0000-0000-0000-0000"},
        )
        assert r_no_csrf.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_cv_always_public_replace_only_and_failed_replacement_preserves_previous(tmp_path):
    fake_s3 = _FakeSpacesS3Client()
    spaces = SpacesStorageProvider(
        bucket="vyasa-test-bucket",
        region="sgp1",
        endpoint_url="https://sgp1.digitaloceanspaces.com",
        access_key_id="test-key",
        secret_access_key="test-secret",
        s3_client=fake_s3,
        cache_dir=tmp_path / "spaces_cache",
    )
    storage_service.set_provider(spaces)

    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    client = _client_for(db)
    try:
        headers = _open_editor_session(client, ctx["mgr_headers"], sup)

        # 1. Upload first CV -> automatically public
        cv1 = _make_pdf_bytes("CV_VERSION_1")
        r_up1 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=headers,
            files={"file": ("cv_v1.pdf", cv1, "application/pdf")},
        )
        assert r_up1.status_code == 200
        ws1 = r_up1.json()["data"]
        assert ws1["has_cv"] is True
        assert ws1["cv_is_public_opted_in"] is True
        assert ws1["cv_is_publicly_accessible"] is True
        assert ws1["cv_review_status"] == SupervisorDocumentReviewStatus.APPROVED.value

        r_pub1 = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv")
        assert r_pub1.status_code == 200
        assert b"CV_VERSION_1" in r_pub1.content
        assert r_pub1.headers["content-type"].startswith("application/pdf")
        assert r_pub1.headers["accept-ranges"] == "bytes"
        assert r_pub1.headers["content-disposition"].startswith("inline;")

        # Byte-range request (206 Partial Content) & explicit download=true
        r_range = client.get(
            f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv",
            headers={"Range": "bytes=0-7"},
        )
        assert r_range.status_code == 206
        assert r_range.content == cv1[:8]
        assert r_range.headers["content-range"] == f"bytes 0-7/{len(cv1)}"

        r_dl = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv?download=true")
        assert r_dl.status_code == 200
        assert r_dl.headers["content-disposition"].startswith("attachment;")

        # Attempting to set CV private is rejected
        r_priv = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/cv/visibility",
            headers=headers,
            json={"is_public_opted_in": False},
        )
        assert r_priv.status_code == 422

        # 2. Replace with second CV -> v2 becomes current public CV, v1 superseded
        cv2 = _make_pdf_bytes("CV_VERSION_2")
        r_up2 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=headers,
            files={"file": ("cv_v2.pdf", cv2, "application/pdf")},
        )
        assert r_up2.status_code == 200
        assert r_up2.json()["data"]["cv_version_number"] == 2

        r_pub2 = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv")
        assert r_pub2.status_code == 200
        assert b"CV_VERSION_2" in r_pub2.content
        assert b"CV_VERSION_1" not in r_pub2.content

        superseded = [
            v for v in db.sup_doc_versions
            if v.version_number == 1
        ]
        assert superseded and superseded[0].review_status == SupervisorDocumentReviewStatus.SUPERSEDED.value

        # 3. Simulate failed replacement upload -> v2 remains intact & public
        fake_s3.fail_on_put = True
        cv3 = _make_pdf_bytes("CV_VERSION_3")
        r_up3 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=headers,
            files={"file": ("cv_v3.pdf", cv3, "application/pdf")},
        )
        assert r_up3.status_code in (400, 422, 500)
        fake_s3.fail_on_put = False

        r_pub_after_fail = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/cv")
        assert r_pub_after_fail.status_code == 200
        assert b"CV_VERSION_2" in r_pub_after_fail.content
    finally:
        storage_service.reset_provider()
        app.dependency_overrides.clear()


def test_spaces_profile_photo_upload_visibility_and_cache_busting(tmp_path):
    fake_s3 = _FakeSpacesS3Client()
    spaces = SpacesStorageProvider(
        bucket="vyasa-test-bucket",
        region="sgp1",
        endpoint_url="https://sgp1.digitaloceanspaces.com",
        access_key_id="test-key",
        secret_access_key="test-secret",
        s3_client=fake_s3,
        cache_dir=tmp_path / "spaces_cache",
    )
    storage_service.set_provider(spaces)

    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    client = _client_for(db)
    try:
        headers = _open_editor_session(client, ctx["mgr_headers"], sup)

        # Upload photo v1
        r_p1 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/photo",
            headers=headers,
            files={"file": ("avatar.jpg", _make_jpeg_bytes((10, 20, 30)), "image/jpeg")},
        )
        assert r_p1.status_code == 200
        ws1 = r_p1.json()["data"]
        assert ws1["has_photo"] is True
        assert ws1["photo_preview_url"] == "/api/modules/anveshan/public/profile-editor/photo?v=1"
        assert sup.photo_url == f"/api/modules/anveshan/public/supervisors/{sup.id}/photo?v=1"

        # Spaces object stored with private ACL & image/jpeg ContentType
        assert len(fake_s3.objects) == 1
        stored_obj = next(iter(fake_s3.objects.values()))
        assert stored_obj["ACL"] == "private"
        assert stored_obj["ContentType"] == "image/jpeg"
        assert stored_obj["Key"].startswith(f"anveshan/sup/{sup.id.hex}/photo/")

        # Private photo stays 404 publicly even if CV is uploaded/public
        client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/cv",
            headers=headers,
            files={"file": ("cv.pdf", _make_pdf_bytes("CV_ONLY"), "application/pdf")},
        )
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/photo").status_code == 404

        # Supervisor enables photo visibility -> public photo returns 200 with image/jpeg
        r_vis = client.patch(
            f"{ANVESHAN_BASE}/public/profile-editor/photo/visibility",
            headers=headers,
            json={"is_photo_public": True},
        )
        assert r_vis.status_code == 200
        assert r_vis.json()["data"]["is_photo_public"] is True

        r_pub_photo = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/photo")
        assert r_pub_photo.status_code == 200
        assert r_pub_photo.headers["content-type"].startswith("image/jpeg")

        # Replace photo -> version increments to ?v=2
        r_p2 = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/photo",
            headers=headers,
            files={"file": ("avatar2.jpg", _make_jpeg_bytes((200, 100, 50)), "image/jpeg")},
        )
        assert r_p2.status_code == 200
        assert r_p2.json()["data"]["photo_preview_url"] == "/api/modules/anveshan/public/profile-editor/photo?v=2"
        assert sup.photo_url == f"/api/modules/anveshan/public/supervisors/{sup.id}/photo?v=2"
    finally:
        storage_service.reset_provider()
        app.dependency_overrides.clear()
