"""
Comprehensive database-free test suite for SHODHSETU Supervisor Self-Service
Google Scholar H-Index & Metrics Fetcher:
- Alembic migration 8b29c54e1055
- URL & SSRF validation
- Permitted provider retrieval, rate-limit/CAPTCHA handling, and unconfigured fallback
- Honest SELF_REPORTED manual entry with confirmation
- Source separation from Scopus
- Preservation of previous successful snapshot on failed retrieval
- Public Supervisor Profile, Researcher Profile, and Academic CV integration
- Secret Key Editor CSRF & authentication enforcement
"""
import io
from pathlib import Path
from types import SimpleNamespace
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from pypdf import PdfReader

from app.core.config import settings
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
from app.modules.anveshan.services.google_scholar_service import (
    GoogleScholarMetricsService,
    reset_google_scholar_throttle_for_tests,
)
from tests.test_anveshan_direct_public_profile_update_db_free import _seed_base_entities
from tests.test_anveshan_extended_profile_editor_db_free import (
    _FakeExtendedEditorDb,
    _client_for,
)
from tests.test_anveshan_self_service_publishing_and_spaces_db_free import _open_editor_session

ANVESHAN_BASE = "/api/modules/anveshan"


def test_alembic_migration_8b29c54e1055_head():
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert "8b29c54e1055" in script.get_heads()


def test_google_scholar_url_ssrf_and_auth_protections():
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    client = _client_for(db)
    # Unauthenticated rejected
    assert (
        client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
            json={"google_scholar_url": "https://scholar.google.com/citations?user=ABC12345"},
        ).status_code
        == 401
    )

    csrf_headers = _open_editor_session(client, ctx["mgr_headers"], sup)
    # Missing CSRF header rejected
    assert (
        client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
            json={"google_scholar_url": "https://scholar.google.com/citations?user=ABC12345"},
        ).status_code
        == 401
    )

    # SSRF & invalid URL checks
    for bad_url in [
        "https://evil.example.com/citations?user=ABC12345",
        "http://127.0.0.1:8000/citations?user=ABC12345",
        "https://scholar.google.com:8443/citations?user=ABC12345",
        "https://scholar.google.com/scholar?q=test",
        "https://scholar.google.com/citations",
        "ftp://scholar.google.com/citations?user=ABC12345",
    ]:
        r = client.post(
            f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
            json={"google_scholar_url": bad_url},
            headers=csrf_headers,
        )
        assert r.status_code == 422, f"Expected 422 for {bad_url}, got {r.status_code}"

    # Authenticated Supervisor endpoint rejects non-Supervisor (Manager)
    assert (
        client.post(
            f"{ANVESHAN_BASE}/supervisor/me/google-scholar/fetch",
            json={"google_scholar_url": "https://scholar.google.com/citations?user=ABC12345"},
            headers=ctx["mgr_headers"],
        ).status_code
        == 403
    )


def test_google_scholar_automated_fetch_fallback_scopus_separation_and_cv(monkeypatch):
    db = _FakeExtendedEditorDb()
    ctx = _seed_base_entities(db)
    sup = ctx["sup"]
    client = _client_for(db)
    csrf_headers = _open_editor_session(client, ctx["mgr_headers"], sup)

    # Seed verified Scopus profile (H-index = 11) to verify strict source separation
    db.scopus_profiles.append(
        AnveshanScopusProfile(
            id=uuid.uuid4(),
            supervisor_id=sup.id,
            verified_scopus_id="57200112233",
            verification_status="VERIFIED",
            is_public_enabled=True,
            total_publications=20,
            total_citations=300,
            h_index=11,
            metrics_entitlement_status="AVAILABLE",
            citations_entitlement_status="AVAILABLE",
        )
    )

    valid_url = "https://scholar.google.co.in/citations?user=TESTUSER123&hl=en"

    # 1. When no SERPAPI_API_KEY is configured -> honest PROVIDER_UNAVAILABLE + manual fallback
    reset_google_scholar_throttle_for_tests()
    monkeypatch.setattr(settings, "SERPAPI_API_KEY", None)
    monkeypatch.setattr(settings, "GOOGLE_SCHOLAR_PROVIDER_API_KEY", None)
    r_unconf = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_unconf.status_code == 200
    d_unconf = r_unconf.json()["data"]
    assert d_unconf["status"] == "PROVIDER_UNAVAILABLE"
    assert d_unconf["retrieval_method"] == "SELF_REPORTED"
    assert d_unconf["manual_fallback_required"] is True
    assert d_unconf["google_scholar_user_id"] == "TESTUSER123"

    # 2. Manual fallback requires explicit confirmation
    r_unconfirmed = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/save",
        json={
            "google_scholar_url": valid_url,
            "h_index_all": 18,
            "citations_all": 950,
            "retrieval_method": "SELF_REPORTED",
            "confirmed_by_supervisor": False,
        },
        headers=csrf_headers,
    )
    assert r_unconfirmed.status_code == 422

    # 3. Save confirmed SELF_REPORTED snapshot (no Manager approval required)
    r_save_manual = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/save",
        json={
            "google_scholar_url": valid_url,
            "h_index_all": 18,
            "h_index_since_2021": 14,
            "citations_all": 950,
            "citations_since_2021": 620,
            "i10_index_all": 27,
            "i10_index_since_2021": None,  # unavailable -> stays None, never 0
            "retrieval_method": "SELF_REPORTED",
            "confirmed_by_supervisor": True,
        },
        headers=csrf_headers,
    )
    assert r_save_manual.status_code == 200
    ws_manual = r_save_manual.json()["data"]
    assert ws_manual["google_scholar_metrics"]["h_index_all"] == 18
    assert ws_manual["google_scholar_metrics"]["retrieval_method"] == "SELF_REPORTED"
    assert ws_manual["google_scholar_metrics"]["i10_index_since_2021"] is None

    # 4. Simulate SERPAPI_API_KEY configured & automated retrieval success
    monkeypatch.setattr(settings, "SERPAPI_API_KEY", "secret-serpapi-key-xyz")
    captured_kwargs = {}

    def _fake_requests_get(url, *, params, timeout, allow_redirects):
        captured_kwargs["url"] = url
        captured_kwargs["params"] = params
        captured_kwargs["timeout"] = timeout
        captured_kwargs["allow_redirects"] = allow_redirects
        return SimpleNamespace(
            status_code=200,
            json=lambda: {
                "cited_by": {
                    "table": [
                        {"citations": {"all": 1120, "since_2021": 740}},
                        {"h_index": {"all": 21, "since_2021": 16}},
                        {"i10_index": {"all": 32, "since_2021": 24}},
                    ]
                }
            },
        )

    monkeypatch.setattr("app.modules.anveshan.services.google_scholar_service.requests.get", _fake_requests_get)
    r_auto = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_auto.status_code == 200
    assert "secret-serpapi-key-xyz" not in r_auto.text
    d_auto = r_auto.json()["data"]
    assert d_auto["status"] == "SUCCESS"
    assert d_auto["retrieval_method"] == "AUTOMATICALLY_FETCHED"
    assert d_auto["h_index_all"] == 21
    assert d_auto["h_index_since_2021"] == 16
    assert d_auto["citations_all"] == 1120
    assert d_auto["citations_since_2021"] == 740
    assert d_auto["i10_index_all"] == 32
    assert d_auto["i10_index_since_2021"] == 24
    assert captured_kwargs["allow_redirects"] is False
    assert captured_kwargs["params"]["engine"] == "google_scholar_author"
    assert captured_kwargs["params"]["author_id"] == "TESTUSER123"
    assert captured_kwargs["params"]["api_key"] == "secret-serpapi-key-xyz"

    # 4b. Missing optional metrics (no i10_index) -> preserved as None, never fabricated as 0
    monkeypatch.setattr(
        "app.modules.anveshan.services.google_scholar_service.requests.get",
        lambda *a, **kw: SimpleNamespace(
            status_code=200,
            json=lambda: {
                "cited_by": {
                    "table": [
                        {"citations": {"all": 500}},
                        {"h_index": {"all": 10}},
                    ]
                }
            },
        ),
    )
    r_partial = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_partial.status_code == 200
    d_part = r_partial.json()["data"]
    assert d_part["citations_all"] == 500
    assert d_part["citations_since_2021"] is None
    assert d_part["i10_index_all"] is None
    assert d_part["i10_index_since_2021"] is None

    # Confirm & save automated snapshot (repeated update)
    r_save_auto = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/save",
        json={
            "google_scholar_url": d_auto["canonical_profile_url"],
            "h_index_all": d_auto["h_index_all"],
            "h_index_since_2021": d_auto["h_index_since_2021"],
            "citations_all": d_auto["citations_all"],
            "citations_since_2021": d_auto["citations_since_2021"],
            "i10_index_all": d_auto["i10_index_all"],
            "i10_index_since_2021": d_auto["i10_index_since_2021"],
            "retrieval_method": "AUTOMATICALLY_FETCHED",
            "confirmed_by_supervisor": True,
        },
        headers=csrf_headers,
    )
    assert r_save_auto.status_code == 200
    assert r_save_auto.json()["data"]["google_scholar_metrics"]["h_index_all"] == 21

    # 5. Subsequent CAPTCHA / 403, 401 auth failure, quota exhaustion, and timeout preserve previous snapshot!
    import requests as _requests

    reset_google_scholar_throttle_for_tests()
    monkeypatch.setattr(
        "app.modules.anveshan.services.google_scholar_service.requests.get",
        lambda *a, **kw: SimpleNamespace(status_code=403, json=lambda: {}),
    )
    r_blocked = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_blocked.status_code == 200
    assert r_blocked.json()["data"]["status"] == "ACCESS_RESTRICTED"
    assert r_blocked.json()["data"]["manual_fallback_required"] is True

    # 5b. SerpApi 401 auth failure
    monkeypatch.setattr(
        "app.modules.anveshan.services.google_scholar_service.requests.get",
        lambda *a, **kw: SimpleNamespace(status_code=401, json=lambda: {}),
    )
    r_auth_fail = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_auth_fail.status_code == 200
    assert r_auth_fail.json()["data"]["status"] == "ACCESS_RESTRICTED"
    assert "secret-serpapi-key-xyz" not in r_auth_fail.text

    # 5c. SerpApi quota exhaustion
    monkeypatch.setattr(
        "app.modules.anveshan.services.google_scholar_service.requests.get",
        lambda *a, **kw: SimpleNamespace(
            status_code=200,
            json=lambda: {"error": "Your account has run out of searches."},
        ),
    )
    r_quota = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_quota.status_code == 200
    assert r_quota.json()["data"]["status"] == "ACCESS_RESTRICTED"
    assert r_quota.json()["data"]["manual_fallback_required"] is True

    # 5d. SerpApi timeout
    def _raise_timeout(*a, **kw):
        raise _requests.Timeout("timed out")

    monkeypatch.setattr(
        "app.modules.anveshan.services.google_scholar_service.requests.get",
        _raise_timeout,
    )
    r_timeout = client.post(
        f"{ANVESHAN_BASE}/public/profile-editor/google-scholar/fetch",
        json={"google_scholar_url": valid_url},
        headers=csrf_headers,
    )
    assert r_timeout.status_code == 200
    assert r_timeout.json()["data"]["status"] == "FAILED"
    assert r_timeout.json()["data"]["manual_fallback_required"] is True

    # Previous valid snapshot is still active, and Scopus H-index (11) was never overwritten!
    pub_sup = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
    assert pub_sup.status_code == 200
    pub_data = pub_sup.json()["data"]
    assert pub_data["h_index"] == 11  # Scopus unchanged
    assert pub_data["google_scholar_metrics"]["h_index_all"] == 21
    assert pub_data["google_scholar_metrics"]["h_index_since_2021"] == 16
    assert pub_data["google_scholar_metrics"]["source"] == "GOOGLE_SCHOLAR"

    # Public Researcher Profile for the same Supervisor also reflects Google Scholar metrics
    pub_res = client.get(f"{ANVESHAN_BASE}/public/researchers/{sup.id}")
    assert pub_res.status_code == 200
    assert pub_res.json()["data"]["h_index"] == 11
    assert pub_res.json()["data"]["google_scholar_metrics"]["h_index_all"] == 21

    # Generated Academic CV includes Google Scholar Metrics separately from Scopus
    cv_res = client.get(
        f"{ANVESHAN_BASE}/supervisor/me/cv/generated-preview",
        headers=ctx["sup_headers"],
    )
    assert cv_res.status_code == 200
    reader = PdfReader(io.BytesIO(cv_res.content))
    cv_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert "Google Scholar Metrics" in cv_text
    assert "Google Scholar H-index" in cv_text
    assert "Google Scholar H-index (Since 2021)" in cv_text
    assert "Source: Google Scholar" in cv_text
