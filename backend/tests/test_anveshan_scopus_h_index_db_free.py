"""
Database-free tests for ANVESHAN Scopus H-index retrieval, failure handling,
historical snapshot preservation, dual-role consistency, and retry/rate-limit behavior.
"""
from datetime import datetime, timedelta, timezone
import uuid

import httpx
import pytest

from app.core.config import settings
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.profile_extended_models import AnveshanSupervisorPublication
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusEntitlementStatus,
    ScopusSyncStatus,
    ScopusVerificationStatus,
)
from app.modules.anveshan.scopus_schemas import ManagerScopusLinkRequest
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.anveshan.services.researcher_repository_service import (
    AnveshanResearcherService,
)
from app.modules.anveshan.services.scopus_client import (
    ElsevierScopusClient,
    ScopusAuthError,
    ScopusClientError,
    ScopusNotFoundError,
    ScopusRateLimitError,
)
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import PhdValidationError
from tests.test_anveshan_scopus_integration_db_free import _FakeScopusDb
from tests.test_sama_phd_core_api_and_rbac_db_free import _user


def _manager_actor() -> PhdActorContext:
    mgr = _user(email="manager@csjmu.ac.in")
    return PhdActorContext(
        user=mgr,
        user_id=mgr.id,
        actor_role="MANAGER",
        authority=None,
        authority_id=None,
        display_name="Manager",
    )


def _audit_meta() -> RequestAuditMeta:
    return RequestAuditMeta(ip_address="127.0.0.1", user_agent="pytest-scopus")


def _make_verified_supervisor_profile(
    db: _FakeScopusDb, *, scopus_id: str = "57194700845", h_index=None
) -> tuple[PhdSupervisor, AnveshanScopusProfile]:
    now = datetime.now(timezone.utc)
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Asha Verma",
        email="asha.verma@csjmu.ac.in",
        designation="Professor",
        is_active=True,
        created_by_user_id=uuid.uuid4(),
        created_at=now,
        updated_at=now,
    )
    db.supervisors.append(sup)
    prof = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        verified_scopus_id=scopus_id,
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        sync_status=ScopusSyncStatus.NEVER_SYNCED.value,
        metrics_entitlement_status=ScopusEntitlementStatus.UNKNOWN.value,
        citations_entitlement_status=ScopusEntitlementStatus.UNKNOWN.value,
        h_index=h_index,
        is_public_enabled=True,
    )
    db.scopus_profiles.append(prof)
    return sup, prof


def test_successful_metrics_retrieval_and_zero_h_index_edge_case():
    seen_headers = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers["api_key"] = request.headers.get("X-ELS-APIKey")
        seen_headers["inst_token"] = request.headers.get("X-ELS-Insttoken")
        path = request.url.path
        view = request.url.params.get("view")
        if path.endswith("/content/author/author_id/57194700845"):
            if view == "STANDARD":
                return httpx.Response(
                    200,
                    json={
                        "author-retrieval-response": [
                            {
                                "coredata": {
                                    "eid": "9-s2.0-57194700845",
                                    "document-count": "12",
                                    "citation-count": "150",
                                },
                                "author-profile": {
                                    "preferred-name": {
                                        "given-name": "Asha",
                                        "surname": "Verma",
                                    }
                                },
                            }
                        ]
                    },
                )
            if view == "METRICS":
                return httpx.Response(
                    200,
                    json={
                        "author-retrieval-response": [
                            {
                                "h-index": "14",
                                "coredata": {
                                    "document-count": "12",
                                    "citation-count": "150",
                                },
                            }
                        ]
                    },
                )
        if path.endswith("/content/author/author_id/999000111"):
            if view == "STANDARD":
                return httpx.Response(
                    200,
                    json={
                        "author-retrieval-response": [
                            {"coredata": {"document-count": "0", "citation-count": "0"}}
                        ]
                    },
                )
            if view == "METRICS":
                return httpx.Response(
                    200,
                    json={
                        "author-retrieval-response": [
                            {
                                "h-index": "0",
                                "coredata": {"document-count": "0", "citation-count": "0"},
                            }
                        ]
                    },
                )
        return httpx.Response(404, json={})

    client = ElsevierScopusClient(
        api_key="test-key",
        inst_token="test-inst-token",
        transport=httpx.MockTransport(handler),
        max_retries=1,
    )

    res = client.fetch_author_profile("57194700845")
    assert seen_headers["api_key"] == "test-key"
    assert seen_headers["inst_token"] == "test-inst-token"
    assert res.h_index == 14
    assert res.total_publications == 12
    assert res.total_citations == 150
    assert res.metrics_entitlement_status == "AVAILABLE"

    zero_res = client.fetch_author_profile("999000111")
    assert zero_res.h_index == 0
    assert zero_res.total_publications == 0
    assert zero_res.total_citations == 0
    assert zero_res.metrics_entitlement_status == "AVAILABLE"


def test_http_401_and_403_distinguish_auth_vs_entitlement_and_preserve_h_index():
    db = _FakeScopusDb()
    _, prof = _make_verified_supervisor_profile(db, h_index=11)

    # 1. HTTP 401 AUTHORIZATION_ERROR on METRICS view (valid key, missing Insttoken)
    def ent_401_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        view = request.url.params.get("view")
        if path.endswith("/content/author/author_id/57194700845") and view == "STANDARD":
            return httpx.Response(
                200,
                json={"author-retrieval-response": [{"coredata": {"document-count": "10"}}]},
            )
        if path.endswith("/content/author/author_id/57194700845") and view == "METRICS":
            return httpx.Response(
                401,
                json={
                    "service-error": {
                        "status": {
                            "statusCode": "AUTHORIZATION_ERROR",
                            "statusText": "The requestor is not authorized to access the requested view or fields of the resource",
                        }
                    }
                },
            )
        if path.endswith("/content/search/scopus"):
            return httpx.Response(
                200,
                json={"search-results": {"opensearch:totalResults": "0", "entry": []}},
            )
        if path.endswith("/content/abstract/citations"):
            return httpx.Response(
                403,
                json={
                    "service-error": {
                        "status": {
                            "statusCode": "AUTHENTICATION_ERROR",
                            "statusText": "Requestor configuration settings insufficient for access to this resource.",
                        }
                    }
                },
            )
        return httpx.Response(404, json={})

    client_401 = ElsevierScopusClient(
        api_key="valid-key",
        transport=httpx.MockTransport(ent_401_handler),
        max_retries=1,
    )
    log_401 = AnveshanScopusService.sync_profile_by_id(
        db, prof.id, client=client_401, force=True
    )
    assert log_401.status == "PARTIAL"
    assert log_401.http_status == 401
    assert log_401.error_code == "AUTHORIZATION_ERROR"
    assert prof.metrics_entitlement_status == ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value
    # Existing valid h-index must NOT be overwritten with None
    assert prof.h_index == 11
    assert db.scopus_snapshots[-1].h_index == 11

    # 2. HTTP 401 APIKEY_INVALID -> ScopusAuthError -> FAILED log
    def auth_401_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={
                "service-error": {
                    "status": {
                        "statusCode": "AUTHENTICATION_ERROR",
                        "statusText": "APIKEY_INVALID: The provided apiKey is invalid.",
                    }
                }
            },
        )

    client_bad_key = ElsevierScopusClient(
        api_key="bad-key",
        transport=httpx.MockTransport(auth_401_handler),
        max_retries=1,
    )
    with pytest.raises(ScopusAuthError):
        client_bad_key.fetch_author_profile("57194700845")

    log_auth = AnveshanScopusService.sync_profile_by_id(
        db, prof.id, client=client_bad_key, force=True
    )
    assert log_auth.status == "FAILED"
    assert log_auth.http_status == 401
    assert log_auth.error_code == "SCOPUS_AUTH_FAILED"
    assert prof.h_index == 11


def test_invalid_author_id_and_missing_h_index_in_response():
    db = _FakeScopusDb()
    _, prof = _make_verified_supervisor_profile(db, h_index=None)

    # Format validation rejects non-numeric / short IDs
    with pytest.raises(PhdValidationError):
        AnveshanScopusService.lookup_author_preview(db, "abc-123")

    # HTTP 404 from Elsevier raises ScopusNotFoundError
    client_404 = ElsevierScopusClient(
        api_key="test-key",
        transport=httpx.MockTransport(lambda _r: httpx.Response(404, json={})),
        max_retries=1,
    )
    with pytest.raises(ScopusNotFoundError):
        client_404.fetch_author_profile("57194700845")

    # HTTP 200 METRICS response missing h-index: never substitutes citations or approximates
    def missing_h_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/content/author/author_id/57194700845"):
            return httpx.Response(
                200,
                json={
                    "author-retrieval-response": [
                        {"coredata": {"document-count": "15", "citation-count": "240"}}
                    ]
                },
            )
        if path.endswith("/content/search/scopus"):
            return httpx.Response(
                200,
                json={"search-results": {"opensearch:totalResults": "0", "entry": []}},
            )
        return httpx.Response(404, json={})

    client_missing = ElsevierScopusClient(
        api_key="test-key",
        transport=httpx.MockTransport(missing_h_handler),
        max_retries=1,
    )
    log = AnveshanScopusService.sync_profile_by_id(
        db, prof.id, client=client_missing, force=True
    )
    assert log.status == "SUCCESS"
    assert prof.h_index is None
    assert prof.total_publications == 15
    assert prof.total_citations == 240
    assert "did not include an h-index" in (prof.last_entitlement_note or "")


def test_api_timeout_retries_and_rate_limiting_preserve_snapshots():
    db = _FakeScopusDb()
    _, prof = _make_verified_supervisor_profile(db, h_index=9)

    sleep_calls = []
    attempts = {"count": 0}

    def timeout_handler(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        raise httpx.ReadTimeout("Timed out")

    client_timeout = ElsevierScopusClient(
        api_key="test-key",
        transport=httpx.MockTransport(timeout_handler),
        max_retries=3,
        sleep_fn=lambda s: sleep_calls.append(s),
    )
    log_to = AnveshanScopusService.sync_profile_by_id(
        db, prof.id, client=client_timeout, force=True
    )
    assert attempts["count"] == 3
    assert sleep_calls == [1.0, 2.0]
    assert log_to.status == "FAILED"
    assert log_to.error_code == "SCOPUS_TIMEOUT"
    assert prof.h_index == 9

    # Rate limit (429) stops weekly sync loop cleanly and preserves h_index
    def rate_limit_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            headers={"X-RateLimit-Limit": "20000", "X-RateLimit-Remaining": "0"},
            json={"error-response": {"error-code": "TOO_MANY_REQUESTS", "error-message": "Quota exceeded"}},
        )

    client_429 = ElsevierScopusClient(
        api_key="test-key",
        transport=httpx.MockTransport(rate_limit_handler),
        max_retries=1,
    )
    prof.next_scheduled_sync_at = datetime.now(timezone.utc) - timedelta(hours=1)
    weekly_res = AnveshanScopusService.run_due_weekly_syncs(db, client=client_429)
    assert weekly_res["rate_limited"] == 1
    assert prof.sync_status == ScopusSyncStatus.RATE_LIMITED.value
    assert prof.h_index == 9


def test_historical_snapshot_preservation_and_dual_role_consistency(monkeypatch):
    monkeypatch.setattr(settings, "SCOPUS_ALLOW_PUBLIC_DISPLAY", True)
    monkeypatch.setattr(settings, "SCOPUS_PUBLIC_EXPOSE_CITATIONS", True)

    db = _FakeScopusDb()
    sup, prof = _make_verified_supervisor_profile(db, scopus_id="57194700845", h_index=None)

    # Dual-role: same person is also a PhD Candidate with matching email
    u = _user(email="asha.verma@csjmu.ac.in")
    db.users.append(u)
    cand = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-DUAL1",
        registration_number="PHD-DUAL-01",
        candidate_name="Dr. Asha Verma",
        candidate_email="asha.verma@csjmu.ac.in",
        anveshan_research_status="REGISTERED",
        workflow_stage="REGISTERED",
    )
    db.candidates.append(cand)

    # Link same Scopus ID to the scholar identity -> must share the SAME profile
    AnveshanScopusService.manager_link_or_reassign_scopus_id(
        db,
        cand.id,
        ManagerScopusLinkRequest(
            scopus_author_id="57194700845",
            verify_immediately=True,
            is_public_enabled=True,
        ),
        _manager_actor(),
        _audit_meta(),
        client=ElsevierScopusClient(api_key=""),
    )
    assert len(db.scopus_profiles) == 1
    assert prof.phd_candidate_id == cand.id
    assert prof.supervisor_id == sup.id

    # Sync 1: h_index = 12, Sync 2: h_index = 13 -> both historical snapshots preserved
    current_h = {"val": "12"}

    def sync_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        view = request.url.params.get("view")
        if path.endswith("/content/author/author_id/57194700845"):
            if view == "STANDARD":
                return httpx.Response(
                    200,
                    json={"author-retrieval-response": [{"coredata": {"document-count": "10", "citation-count": "120"}}]},
                )
            if view == "METRICS":
                return httpx.Response(
                    200,
                    json={"author-retrieval-response": [{"h-index": current_h["val"]}]},
                )
        if path.endswith("/content/search/scopus"):
            return httpx.Response(
                200,
                json={"search-results": {"opensearch:totalResults": "0", "entry": []}},
            )
        if path.endswith("/content/abstract/citations"):
            return httpx.Response(
                200,
                json={
                    "abstract-citations-response": {
                        "citeColumnTotalXML": {
                            "citeCountHeader": {
                                "columnHeading": [{"$": "2024"}, {"$": "2025"}],
                                "columnTotal": [{"$": "40"}, {"$": "80"}],
                            }
                        }
                    }
                },
            )
        return httpx.Response(404, json={})

    client = ElsevierScopusClient(
        api_key="test-key",
        inst_token="test-inst",
        transport=httpx.MockTransport(sync_handler),
        max_retries=1,
    )
    AnveshanScopusService.sync_profile_by_id(db, prof.id, client=client, force=True)
    current_h["val"] = "13"
    AnveshanScopusService.sync_profile_by_id(db, prof.id, client=client, force=True)

    assert len(db.scopus_snapshots) == 2
    assert [s.h_index for s in db.scopus_snapshots] == [12, 13]
    assert prof.h_index == 13

    sup_detail = AnveshanScopusService.get_supervisor_scopus_detail(db, sup.id)
    sch_detail = AnveshanScopusService.get_scholar_scopus_detail(db, cand.id)
    assert sup_detail.profile_id == sch_detail.profile_id
    assert sup_detail.h_index == sch_detail.h_index == 13

    pub_res = AnveshanScopusService.get_public_researcher_profile(db, cand.id)
    assert pub_res.h_index == 13
    assert pub_res.directory_role == "SCHOLAR_AND_SUPERVISOR"

    analytics = AnveshanScopusService.get_university_analytics(db)
    assert analytics.verified_researchers == 1
    assert analytics.shared_profiles_count == 1
    assert len(analytics.researcher_metrics) == 1
    assert analytics.researcher_metrics[0].h_index == 13

    # Unified Researcher Repository shows consistent h_index without duplicating profile
    repo_sup = AnveshanResearcherService.get_researcher_full_profile(
        db, category="SUPERVISOR", entity_id=sup.id
    )
    assert repo_sup.research_metrics["h_index"] == 13


class _FakePubCountDb(_FakeScopusDb):
    def __init__(self):
        super().__init__()
        self.sup_publications: list[AnveshanSupervisorPublication] = []
        self.public_profiles: list[AnveshanPublicProfile] = []

    def _rows_for_table(self, table_name: str) -> list:
        if table_name == "anveshan_supervisor_publications":
            return self.sup_publications
        if table_name == "anveshan_public_profiles":
            return self.public_profiles
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m["anveshan_supervisor_publications"] = self.sup_publications
        m["anveshan_public_profiles"] = self.public_profiles
        return m

    def _list_for_obj(self, obj) -> list:
        if isinstance(obj, AnveshanSupervisorPublication):
            return self.sup_publications
        if isinstance(obj, AnveshanPublicProfile):
            return self.public_profiles
        return super()._list_for_obj(obj)


def test_publication_counts_dedup_manual_and_scopus_across_roles(monkeypatch):
    monkeypatch.setattr(settings, "SCOPUS_ALLOW_PUBLIC_DISPLAY", True)
    monkeypatch.setattr(settings, "SCOPUS_PUBLIC_EXPOSE_CITATIONS", True)

    db = _FakePubCountDb()
    now = datetime.now(timezone.utc)
    sup, prof = _make_verified_supervisor_profile(db, scopus_id="57194700845", h_index=10)
    prof.total_publications = 2
    prof.total_citations = 95
    prof.last_successful_sync_at = now
    db.add(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SUPERVISOR",
            supervisor_id=sup.id,
            public_slug="dr-asha-verma",
            is_public_visible=True,
        )
    )

    # Dual-role candidate sharing the same profile
    cand = PhdCandidate(
        id=uuid.uuid4(),
        case_code="PHD-2026-DUAL2",
        registration_number="PHD-DUAL-02",
        candidate_name="Dr. Asha Verma",
        candidate_email="asha.verma@csjmu.ac.in",
        anveshan_research_status="REGISTERED",
        workflow_stage="REGISTERED",
    )
    db.candidates.append(cand)
    prof.phd_candidate_id = cand.id

    # Two genuine Scopus-linked publications
    sp1 = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-85000000001",
        scopus_pub_id="85000000001",
        doi="10.1000/scopus-1",
        title="AI Hydrology Models",
        source_title="Journal of Hydrology",
        publication_year=2023,
        cited_by_count=55,
    )
    sp2 = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-85000000002",
        scopus_pub_id="85000000002",
        doi=None,
        title="Deep Learning for Groundwater Forecasting",
        source_title="Water Resources",
        publication_year=2024,
        cited_by_count=40,
        co_authors_json=[{"authname": "Verma A.", "surname": "Verma"}],
    )
    db.scopus_publications.extend([sp1, sp2])
    db.scopus_pub_links.extend(
        [
            AnveshanScopusPublicationLink(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                publication_id=sp1.id,
                is_active=True,
            ),
            AnveshanScopusPublicationLink(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                publication_id=sp2.id,
                is_active=True,
            ),
        ]
    )

    # Manual publications:
    # 1. Duplicate by DOI (with https://doi.org/ prefix & uppercase) -> count once
    m_dup_doi = AnveshanSupervisorPublication(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        publication_type="JOURNAL",
        title="AI Hydrology Models (Preprint)",
        authors="Asha Verma",
        venue_name="Journal of Hydrology",
        publication_year=2023,
        doi="https://doi.org/10.1000/SCOPUS-1",
        indexing="SCOPUS",
    )
    # 2. Duplicate by normalized title + year + author (no DOI) -> count once
    m_dup_title = AnveshanSupervisorPublication(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        publication_type="JOURNAL",
        title="Deep Learning for Groundwater Forecasting!",
        authors="Asha Verma, R. Singh",
        venue_name="Water Resources",
        publication_year=2024,
        doi=None,
        indexing="OTHER",
    )
    # 3. Distinct manual paper marked indexing='SCOPUS' -> MUST NOT inflate Scopus Indexed Publications
    m_manual_claimed_scopus = AnveshanSupervisorPublication(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        publication_type="CONFERENCE_PAPER",
        title="Edge Sensors in Urban Drainage",
        authors="Asha Verma",
        venue_name="IEEE Conf",
        publication_year=2025,
        doi="10.1000/manual-claimed-scopus",
        indexing="SCOPUS",
    )
    # 4. Distinct manual book chapter
    m_manual_book = AnveshanSupervisorPublication(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        publication_type="BOOK_CHAPTER",
        title="Sustainable Watershed Planning",
        authors="Asha Verma",
        venue_name="Springer",
        publication_year=2022,
        doi=None,
        indexing="OTHER",
    )
    # 5. Another supervisor's manual publication -> MUST NOT be counted
    other_sup_id = uuid.uuid4()
    m_other = AnveshanSupervisorPublication(
        id=uuid.uuid4(),
        supervisor_id=other_sup_id,
        publication_type="JOURNAL",
        title="Unrelated Researcher Paper",
        authors="Someone Else",
        venue_name="Other Journal",
        publication_year=2025,
        doi="10.1000/other-1",
        indexing="OTHER",
    )
    db.sup_publications.extend(
        [m_dup_doi, m_dup_title, m_manual_claimed_scopus, m_manual_book, m_other]
    )

    # Canonical counting helper
    sc_idx, tot_all = AnveshanScopusService.compute_researcher_publication_counts(
        db, scopus_prof=prof, supervisor_id=sup.id, scopus_permitted=True
    )
    assert sc_idx == 2
    assert tot_all == 4  # 2 Scopus + 2 distinct non-Scopus manual

    # Public Supervisor Profile & Public Researcher Directory Profile match identically
    pub_sup = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup.id))
    assert pub_sup.scopus_indexed_publications == 2
    assert pub_sup.total_all_publications == 4
    assert pub_sup.total_citations == 95
    assert pub_sup.h_index == 10
    assert pub_sup.last_scopus_sync_at == now
    assert len(pub_sup.publications) == 4  # deduplicated in list too

    pub_res = AnveshanScopusService.get_public_researcher_profile(db, cand.id)
    assert pub_res.scopus_indexed_publications == 2
    assert pub_res.total_all_publications == 4
    assert pub_res.total_citations == 95
    assert pub_res.h_index == 10

    repo_sup = AnveshanResearcherService.get_researcher_full_profile(
        db, category="SUPERVISOR", entity_id=sup.id
    )
    assert repo_sup.research_metrics["scopus_indexed_publications"] == 2
    assert repo_sup.research_metrics["total_all_publications"] == 4
    assert repo_sup.research_metrics["total_citations"] == 95
    assert repo_sup.research_metrics["h_index"] == 10

    # Pure Research Scholar (no supervisor_id) does NOT pull supervisor manual publications
    sch_sc_idx, sch_tot_all = AnveshanScopusService.compute_researcher_publication_counts(
        db, scopus_prof=prof, supervisor_id=None, scopus_permitted=True
    )
    assert sch_sc_idx == 2
    assert sch_tot_all == 2
