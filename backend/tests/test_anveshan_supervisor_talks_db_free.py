"""
Database-free test suite for SHODHSETU Supervisor Invited Talks & Lectures:
- Migration 8b29c54e1056 head & DDL for anveshan_supervisor_talks
- YouTube URL validation & normalization (watch, youtu.be, embed, shorts, invalid/arbitrary URLs)
- CRUD via Profile Editor (create Invited Talk, create Lecture, edit, delete)
- Strict Supervisor ownership (IDOR prevention) & CSRF/session security
- Public profile & dual-role Faculty Researcher profile consistency + descending date sort
- Academic CV PDF generation & completeness summary integration
"""
from datetime import date
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.main import app
from app.modules.anveshan.profile_extended_models import AnveshanSupervisorTalk
from app.modules.anveshan.profile_extended_schemas import (
    extract_youtube_video_id,
    normalize_youtube_url,
)
from app.modules.anveshan.services.supervisor_cv_generator import SupervisorCvGeneratorService
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from tests.test_anveshan_direct_public_profile_update_db_free import _seed_base_entities
from tests.test_anveshan_extended_profile_editor_db_free import _FakeExtendedEditorDb

ANVESHAN_BASE = "/api/modules/anveshan"


def _client_for(db):
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[core_get_db] = lambda: db
    return TestClient(app)


def test_migration_8b29c54e1056_head_and_ddl():
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    assert "8b29c54e1056" in script.get_heads()
    rev = script.get_revision("8b29c54e1056")
    assert rev is not None
    assert rev.down_revision == "8b29c54e1055"

    ddl = str(CreateTable(AnveshanSupervisorTalk.__table__).compile(dialect=postgresql.dialect()))
    assert "anveshan_supervisor_talks" in ddl
    assert "entry_type" in ddl
    assert "youtube_url" in ddl


def test_youtube_url_validation_and_normalization():
    vid = "dQw4w9WgXcQ"
    assert normalize_youtube_url(f"https://www.youtube.com/watch?v={vid}&t=12s") == f"https://www.youtube.com/watch?v={vid}"
    assert normalize_youtube_url(f"https://youtu.be/{vid}?si=abc") == f"https://www.youtube.com/watch?v={vid}"
    assert normalize_youtube_url(f"https://www.youtube.com/embed/{vid}") == f"https://www.youtube.com/watch?v={vid}"
    assert normalize_youtube_url(f"https://youtube.com/shorts/{vid}?feature=share") == f"https://www.youtube.com/watch?v={vid}"
    assert normalize_youtube_url("   ") is None
    assert normalize_youtube_url(None) is None

    for bad in [
        "https://vimeo.com/123456789",
        "https://evil.example.com/embed/dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/playlist?list=PL12345",
        "javascript:alert(1)",
        "not-a-url",
    ]:
        assert extract_youtube_video_id(bad) is None
        try:
            normalize_youtube_url(bad)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass


def test_supervisor_talks_crud_ownership_public_dual_role_and_cv():
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]

    # Seed second supervisor to verify IDOR ownership protection
    sup_b = PhdSupervisor(
        id=uuid.uuid4(),
        faculty_category="SUPERVISOR",
        full_name="Dr. Meera Nair",
        employee_or_faculty_code="EMP-9998",
        is_active=True,
    )
    db.supervisors.append(sup_b)
    foreign_talk = AnveshanSupervisorTalk(
        id=uuid.uuid4(),
        supervisor_id=sup_b.id,
        entry_type="INVITED_TALK",
        title="Foreign Talk",
        event_date=date(2025, 1, 10),
    )
    db.sup_talks.append(foreign_talk)

    client = _client_for(db)

    r_gen = client.post(
        f"{ANVESHAN_BASE}/supervisors/{sup.id}/profile-key/generate",
        headers=ctx["mgr_headers"],
    )
    assert r_gen.status_code in {200, 201}
    secret = r_gen.json()["data"]["secret_key"]

    r_ver = client.post(
        f"{ANVESHAN_BASE}/public/supervisors/{sup.id}/verify-profile-key",
        json={"employee_id": "EMP-2048", "secret_key": secret},
    )
    assert r_ver.status_code == 200
    csrf = r_ver.json()["data"]["csrf_token"]
    hdrs = {"X-Anveshan-Edit-Csrf": csrf}

    # 1. Invalid YouTube URL rejected (422)
    r_bad = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/talks",
        headers=hdrs,
        json={
            "entry_type": "INVITED_TALK",
            "title": "Invalid Video Talk",
            "event_date": "2025-05-01",
            "youtube_url": "https://vimeo.com/123456",
        },
    )
    assert r_bad.status_code == 422

    # 2. Missing CSRF rejected (401/403)
    r_nocsrf = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/talks",
        json={
            "entry_type": "INVITED_TALK",
            "title": "No CSRF Talk",
            "event_date": "2025-05-01",
        },
    )
    assert r_nocsrf.status_code in {401, 403}

    # 3. Create Invited Talk (with youtu.be URL)
    r_talk = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/talks",
        headers=hdrs,
        json={
            "entry_type": "INVITED_TALK",
            "title": "Keynote on Quantum NLP",
            "event_date": "2025-02-15",
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ?t=5",
            "organizer": "IIT Bombay",
            "venue": "National AI Conclave",
            "description": "Opening keynote session.",
        },
    )
    assert r_talk.status_code == 200
    talks_ws = r_talk.json()["data"]["talks"]
    assert len(talks_ws) == 1
    assert talks_ws[0]["youtube_url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert talks_ws[0]["youtube_video_id"] == "dQw4w9WgXcQ"
    talk_id = talks_ws[0]["id"]

    # 4. Create Lecture (newer date, no video)
    r_lec = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/talks",
        headers=hdrs,
        json={
            "entry_type": "LECTURE",
            "title": "Guest Lecture on Ethics in AI",
            "event_date": "2025-06-20",
            "organizer": "Delhi University",
        },
    )
    assert r_lec.status_code == 200
    talks_ws2 = r_lec.json()["data"]["talks"]
    assert len(talks_ws2) == 2
    # Sorted descending by event_date
    assert talks_ws2[0]["title"] == "Guest Lecture on Ethics in AI"
    assert talks_ws2[1]["title"] == "Keynote on Quantum NLP"
    lec_id = talks_ws2[0]["id"]

    # 5. Edit existing entry
    r_edit = client.patch(
        f"{ANVESHAN_BASE}/public/profile-editor/talks/{lec_id}",
        headers=hdrs,
        json={
            "entry_type": "LECTURE",
            "title": "Distinguished Lecture on Ethics in AI",
            "event_date": "2025-06-20",
            "youtube_url": "https://www.youtube.com/shorts/abcDEF12345",
            "organizer": "Delhi University",
            "venue": "North Campus Auditorium",
        },
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["data"]["talks"][0]["title"] == "Distinguished Lecture on Ethics in AI"
    assert r_edit.json()["data"]["talks"][0]["youtube_video_id"] == "abcDEF12345"

    # 6. IDOR check: cannot edit or delete foreign supervisor's talk
    assert client.patch(
        f"{ANVESHAN_BASE}/public/profile-editor/talks/{foreign_talk.id}",
        headers=hdrs,
        json={
            "entry_type": "INVITED_TALK",
            "title": "Hacked",
            "event_date": "2025-01-10",
        },
    ).status_code == 404
    assert client.delete(
        f"{ANVESHAN_BASE}/public/profile-editor/talks/{foreign_talk.id}",
        headers=hdrs,
    ).status_code == 404

    # 7. Public Supervisor & Faculty Researcher endpoints return the same canonical talks
    r_pub_sup = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
    r_pub_res = client.get(f"{ANVESHAN_BASE}/public/faculty-researchers/{sup.id}")
    assert r_pub_sup.status_code == 200
    assert r_pub_res.status_code == 200
    assert r_pub_sup.json()["data"]["talks"] == r_pub_res.json()["data"]["talks"]
    assert len(r_pub_sup.json()["data"]["talks"]) == 2
    assert r_pub_sup.json()["data"]["talks"][0]["event_date"] == "2025-06-20"

    # 8. Academic CV PDF & completeness include Invited Talks & Lectures
    comp = SupervisorCvGeneratorService.get_completeness_summary(db, supervisor=sup)
    talks_comp = next(s for s in comp.sections if s.key == "talks")
    assert talks_comp.available is True
    assert talks_comp.count == 2

    import io
    pdf_bytes = SupervisorCvGeneratorService.generate_cv_pdf_bytes(db, supervisor=sup)
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "INVITED TALKS & LECTURES" in pdf_text
    assert "Invited Talks (1)" in pdf_text
    assert "Lectures (1)" in pdf_text
    assert "Keynote on Quantum NLP" in pdf_text
    assert "Distinguished Lecture on Ethics in AI" in pdf_text
    assert "https://www.youtube.com/watch?v=dQw4w9WgXcQ" in pdf_text

    # 9. Delete entry & verify CV omits empty subsection
    r_del = client.delete(
        f"{ANVESHAN_BASE}/public/profile-editor/talks/{talk_id}",
        headers=hdrs,
    )
    assert r_del.status_code == 200
    assert len(r_del.json()["data"]["talks"]) == 1

    pdf_bytes_2 = SupervisorCvGeneratorService.generate_cv_pdf_bytes(db, supervisor=sup)
    reader_2 = PdfReader(io.BytesIO(pdf_bytes_2))
    pdf_text_2 = "\n".join(page.extract_text() or "" for page in reader_2.pages)
    assert "Invited Talks (" not in pdf_text_2
    assert "Lectures (1)" in pdf_text_2
