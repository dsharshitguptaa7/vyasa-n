"""
DB-free unit tests for ANVESHAN Unified Scopus Citation Analytics:
- Preserves cumulative metrics, metric snapshots, and publication-level citations
  even when annual Citation Overview is entitlement-restricted.
- Strictly distinguishes annual vs cumulative values and never fabricates annual citations.
- Verifies dual-role faculty metric consistency across Supervisor and Researcher endpoints.
- Verifies failed Scopus sync does not overwrite valid existing metrics.
"""
from datetime import date, datetime, timezone
import uuid

from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.scopus_models import (
    AnveshanScopusMetricSnapshot,
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusEntitlementStatus,
    ScopusSyncStatus,
    ScopusVerificationStatus,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.anveshan.services.scopus_client import ScopusClientError
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from tests.test_anveshan_public_repository_db_free import _FakePublicRepoDb


def _seed_supervisor_with_scopus(
    *,
    citations_entitlement: str = ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value,
    annual_by_year: dict | None = None,
):
    db = _FakePublicRepoDb()
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Vikramaditya Sen",
        faculty_category="SUPERVISOR",
        designation="Professor",
        employee_or_faculty_code="EMP-SC-101",
        is_active=True,
    )
    db.supervisors.append(sup)
    db.public_profiles.append(
        AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SUPERVISOR",
            supervisor_id=sup.id,
            public_slug="dr-vikramaditya-sen",
            is_public_visible=True,
        )
    )
    now = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
    sc_prof = AnveshanScopusProfile(
        id=uuid.uuid4(),
        supervisor_id=sup.id,
        verified_scopus_id="57200077777",
        verification_status=ScopusVerificationStatus.VERIFIED.value,
        scopus_author_name="Sen, Vikramaditya",
        scopus_profile_url="https://www.scopus.com/authid/detail.uri?authorId=57200077777",
        total_publications=2,
        total_citations=45,
        h_index=2,
        citation_count_by_year=annual_by_year,
        metrics_entitlement_status=ScopusEntitlementStatus.AVAILABLE.value,
        citations_entitlement_status=citations_entitlement,
        sync_status=(
            ScopusSyncStatus.PARTIAL.value
            if citations_entitlement == ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value
            else ScopusSyncStatus.SYNCED.value
        ),
        last_successful_sync_at=now,
        is_public_enabled=True,
    )
    db.scopus_profiles.append(sc_prof)

    pub1 = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-85000000001",
        scopus_pub_id="85000000001",
        title="Quantum Annealing in Academic Grids",
        source_title="Journal of Computational Science",
        publication_year=2023,
        cited_by_count=30,
        data_source="SCOPUS",
    )
    pub2 = AnveshanScopusPublication(
        id=uuid.uuid4(),
        scopus_eid="2-s2.0-85000000002",
        scopus_pub_id="85000000002",
        title="Hybrid Graph Neural Networks",
        source_title="IEEE Access",
        publication_year=2024,
        cited_by_count=15,
        data_source="SCOPUS",
    )
    db.scopus_publications.extend([pub1, pub2])
    db.scopus_pub_links.extend(
        [
            AnveshanScopusPublicationLink(
                id=uuid.uuid4(), scopus_profile_id=sc_prof.id, publication_id=pub1.id, is_active=True
            ),
            AnveshanScopusPublicationLink(
                id=uuid.uuid4(), scopus_profile_id=sc_prof.id, publication_id=pub2.id, is_active=True
            ),
        ]
    )
    db.scopus_snapshots.extend(
        [
            AnveshanScopusMetricSnapshot(
                id=uuid.uuid4(),
                scopus_profile_id=sc_prof.id,
                scopus_author_id="57200077777",
                snapshot_date=date(2026, 1, 15),
                total_publications=1,
                total_citations=30,
                h_index=1,
            ),
            AnveshanScopusMetricSnapshot(
                id=uuid.uuid4(),
                scopus_profile_id=sc_prof.id,
                scopus_author_id="57200077777",
                snapshot_date=date(2026, 6, 1),
                total_publications=2,
                total_citations=45,
                h_index=2,
            ),
        ]
    )
    db.commit()
    return db, sup, sc_prof


def test_restricted_annual_citations_preserves_cumulative_and_snapshots_without_fabrication():
    db, sup, _ = _seed_supervisor_with_scopus(
        citations_entitlement=ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value,
        # Even if fallback dict exists in DB, it must NOT be exposed as annual citations
        annual_by_year={"2023": 30, "2024": 15},
    )

    sup_out = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup.id))
    assert sup_out.scopus_verified is True
    assert sup_out.total_publications == 2
    assert sup_out.total_citations == 45
    assert sup_out.h_index == 2
    assert sup_out.annual_citations_available is False
    assert sup_out.citations_entitlement_status == "ENTITLEMENT_RESTRICTED"
    # Publication-year output is preserved, annual citations remain None (not fabricated!)
    assert [(t.year, t.publications, t.citations) for t in sup_out.yearly_trends] == [
        (2023, 1, None),
        (2024, 1, None),
    ]
    # Cumulative snapshots are preserved chronologically
    assert [(s.snapshot_date, s.total_citations, s.h_index) for s in sup_out.metric_snapshots] == [
        (date(2026, 1, 15), 30, 1),
        (date(2026, 6, 1), 45, 2),
    ]
    # Dual-role Researcher endpoint returns identical canonical Scopus metrics
    res_out = AnveshanScopusService.get_public_researcher_profile(db, sup.id)
    assert res_out.scopus_author_id == sup_out.verified_scopus_id
    assert res_out.total_citations == sup_out.total_citations == 45
    assert res_out.total_publications == sup_out.total_publications == 2
    assert res_out.h_index == sup_out.h_index == 2
    assert res_out.annual_citations_available is False
    assert len(res_out.metric_snapshots) == 2


def test_available_annual_citations_returns_chronological_series():
    db, sup, _ = _seed_supervisor_with_scopus(
        citations_entitlement=ScopusEntitlementStatus.AVAILABLE.value,
        annual_by_year={"2024": 22, "2023": 18, "2025": 5},
    )

    sup_out = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup.id))
    assert sup_out.annual_citations_available is True
    assert [(t.year, t.citations) for t in sup_out.yearly_trends] == [
        (2023, 18),
        (2024, 22),
        (2025, 5),
    ]

    res_out = AnveshanScopusService.get_public_researcher_profile(db, sup.id)
    assert res_out.annual_citations_available is True
    assert [(t.year, t.citations) for t in res_out.yearly_trends] == [
        (2023, 18),
        (2024, 22),
        (2025, 5),
    ]


def test_failed_sync_does_not_overwrite_valid_existing_metrics():
    db, _, sc_prof = _seed_supervisor_with_scopus(
        citations_entitlement=ScopusEntitlementStatus.AVAILABLE.value,
        annual_by_year={"2024": 22, "2025": 23},
    )
    prev_sync_at = sc_prof.last_successful_sync_at

    class _FailingClient:
        is_configured = True

        def fetch_author_profile(self, _author_id: str):
            raise ScopusClientError("Upstream Elsevier 500", code="SCOPUS_UPSTREAM", http_status=500)

    log = AnveshanScopusService.sync_profile_by_id(
        db, sc_prof.id, trigger_type="MANUAL_REFRESH", client=_FailingClient()  # type: ignore[arg-type]
    )
    assert log.status == "FAILED"
    assert sc_prof.total_citations == 45
    assert sc_prof.total_publications == 2
    assert sc_prof.h_index == 2
    assert sc_prof.citation_count_by_year == {"2024": 22, "2025": 23}
    assert sc_prof.last_successful_sync_at == prev_sync_at
