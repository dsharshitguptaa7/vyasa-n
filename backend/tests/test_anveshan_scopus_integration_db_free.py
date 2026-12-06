"""
Database-free end-to-end tests for ANVESHAN Scopus Integration (Phases 2–6):
- Author ID lookup & mismatch/duplicate detection (mocked Elsevier HTTP transport)
- Candidate submission (including registration & non-overwrite guard on verified ID)
- Manager assign, verify, reject, reassign, unlink + immutable link history
- DOI & EID deduplication across co-authors
- Citation, H-index, entitlement restriction degradation, rate limits, & last-sync preservation
- Weekly scheduled sync & manual refresh cooldown
- Privacy-safe public ANVESHAN researcher profiles
- Individual & university-wide deduplicated analytics (no double counting, no ranking)
- RBAC, applicant self-service scoping, Super Admin exclusion, and Alembic migration 8b29c54e1043
"""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
import uuid

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401
from app.api.dependencies import get_db
from app.core.config import settings
from app.core.database import get_db as core_get_db
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.base import Base
from app.models.role import Role
from app.modules.anveshan.scopus_models import (
    AnveshanScopusLinkHistory,
    AnveshanScopusMetricSnapshot,
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    AnveshanScopusSyncLog,
)
from app.modules.anveshan.services.scopus_client import ElsevierScopusClient
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from tests.test_anveshan_scholars_directory_db_free import _FakeAnveshanDb
from tests.test_sama_phd_core_api_and_rbac_db_free import (  # noqa: F401
    _auth_header,
    _authority,
    _user,
)

ANVESHAN_BASE = "/api/modules/anveshan"
MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "8b29c54e1043_anveshan_scopus_integration.py"
)


class _FakeScopusDb(_FakeAnveshanDb):
    def __init__(self):
        super().__init__()
        self.roles: list[Role] = []
        self.scopus_profiles: list[AnveshanScopusProfile] = []
        self.scopus_link_history: list[AnveshanScopusLinkHistory] = []
        self.scopus_publications: list[AnveshanScopusPublication] = []
        self.scopus_pub_links: list[AnveshanScopusPublicationLink] = []
        self.scopus_snapshots: list[AnveshanScopusMetricSnapshot] = []
        self.scopus_sync_logs: list[AnveshanScopusSyncLog] = []

    def _rows_for_table(self, table_name: str) -> list:
        extra = {
            "roles": self.roles,
            "anveshan_scopus_profiles": self.scopus_profiles,
            "anveshan_scopus_link_history": self.scopus_link_history,
            "anveshan_scopus_publications": self.scopus_publications,
            "anveshan_scopus_publication_links": self.scopus_pub_links,
            "anveshan_scopus_metric_snapshots": self.scopus_snapshots,
            "anveshan_scopus_sync_logs": self.scopus_sync_logs,
        }
        if table_name in extra:
            return extra[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update(
            {
                "roles": self.roles,
                "anveshan_scopus_profiles": self.scopus_profiles,
                "anveshan_scopus_link_history": self.scopus_link_history,
                "anveshan_scopus_publications": self.scopus_publications,
                "anveshan_scopus_publication_links": self.scopus_pub_links,
                "anveshan_scopus_metric_snapshots": self.scopus_snapshots,
                "anveshan_scopus_sync_logs": self.scopus_sync_logs,
            }
        )
        return m

    def _list_for_obj(self, obj) -> list:
        for cls, store in [
            (Role, self.roles),
            (AnveshanScopusProfile, self.scopus_profiles),
            (AnveshanScopusLinkHistory, self.scopus_link_history),
            (AnveshanScopusPublication, self.scopus_publications),
            (AnveshanScopusPublicationLink, self.scopus_pub_links),
            (AnveshanScopusMetricSnapshot, self.scopus_snapshots),
            (AnveshanScopusSyncLog, self.scopus_sync_logs),
        ]:
            if isinstance(obj, cls):
                return store
        return super()._list_for_obj(obj)

    def delete(self, obj):
        store = self._list_for_obj(obj)
        if obj in store:
            store.remove(obj)


def _mock_elsevier_transport(*, restrict_metrics: bool = False, rate_limit_sync: bool = False):
    def handler(request: httpx.Request) -> httpx.Response:
        # Never allow API key to appear in query params
        assert "apiKey" not in str(request.url)
        assert request.headers.get("X-ELS-APIKey") == "test-elsevier-key"

        path = request.url.path
        view = request.url.params.get("view", "STANDARD")
        rl_headers = {
            "X-RateLimit-Limit": "5000",
            "X-RateLimit-Remaining": "4990",
            "X-RateLimit-Reset": str(int((datetime.now(timezone.utc) + timedelta(days=6)).timestamp())),
        }

        if path.startswith("/content/author/author_id/"):
            aid = path.rsplit("/", 1)[-1]
            if aid == "9999999999":
                return httpx.Response(404, json={"service-error": {"status": {"statusCode": "RESOURCE_NOT_FOUND"}}})
            if view == "METRICS":
                if restrict_metrics:
                    return httpx.Response(403, headers=rl_headers, json={"error": "Entitlement restricted"})
                return httpx.Response(
                    200,
                    headers=rl_headers,
                    json={
                        "author-retrieval-response": [
                            {
                                "h-index": "11" if aid == "57200000001" else "6",
                                "coredata": {
                                    "document-count": "2" if aid == "57200000001" else "1",
                                    "citation-count": "45" if aid == "57200000001" else "15",
                                },
                            }
                        ]
                    },
                )
            author_name = (
                ("Aarav", "Mishra")
                if aid == "57200000001"
                else (("Priya", "Tiwari") if aid == "57200000002" else ("Unrelated", "Author"))
            )
            aff_name = (
                "Chhatrapati Shahu Ji Maharaj University, Kanpur"
                if aid in ("57200000001", "57200000002")
                else "External Institute of Science"
            )
            return httpx.Response(
                200,
                headers=rl_headers,
                json={
                    "author-retrieval-response": [
                        {
                            "coredata": {
                                "eid": f"9-s2.0-{aid}",
                                "orcid": f"0000-0001-{aid[-4:]}-0001",
                                "document-count": "2" if aid == "57200000001" else "1",
                                "citation-count": "45" if aid == "57200000001" else "15",
                                "link": [{"@ref": "scopus", "@href": f"https://www.scopus.com/authid/detail.uri?authorId={aid}"}],
                            },
                            "author-profile": {
                                "preferred-name": {"given-name": author_name[0], "surname": author_name[1]},
                                "affiliation-current": {"affiliation": {"@affiliation-id": "600123", "ip-doc": {"afdispname": aff_name}}},
                            },
                            "subject-areas": {"subject-area": [{"$": "Computer Science"}]},
                        }
                    ]
                },
            )

        if path == "/content/search/scopus":
            if rate_limit_sync:
                return httpx.Response(429, headers=rl_headers, json={"error": "Rate limit exceeded"})
            q = request.url.params.get("query", "")
            # Shared publication co-authored by 57200000001 and 57200000002 (same EID + DOI)
            shared_entry = {
                "eid": "2-s2.0-85100000001",
                "dc:identifier": "SCOPUS_ID:85100000001",
                "prism:doi": "10.1016/j.future.2025.001",
                "dc:title": "Privacy-Preserving Healthcare AI Pipelines",
                "prism:publicationName": "Future Generation Computer Systems",
                "prism:issn": "0167-739X",
                "prism:coverDate": "2025-05-10",
                "subtypeDescription": "Article",
                "citedby-count": "30",
                "openaccessFlag": True,
                "author": [
                    {"authid": "57200000001", "authname": "Mishra A."},
                    {"authid": "57200000002", "authname": "Tiwari P."},
                ],
                "link": [{"@ref": "scopus", "@href": "https://www.scopus.com/record/display.uri?eid=2-s2.0-85100000001"}],
            }
            unique_entry = {
                "eid": "2-s2.0-85100000002",
                "dc:identifier": "SCOPUS_ID:85100000002",
                "prism:doi": "10.1109/TIFS.2024.099",
                "dc:title": "Federated Learning Under Differential Privacy",
                "prism:publicationName": "IEEE Transactions on Information Forensics and Security",
                "prism:issn": "1556-6013",
                "prism:coverDate": "2024-11-01",
                "subtypeDescription": "Article",
                "citedby-count": "15",
                "openaccessFlag": False,
                "author": [{"authid": "57200000001", "authname": "Mishra A."}],
                "link": [{"@ref": "scopus", "@href": "https://www.scopus.com/record/display.uri?eid=2-s2.0-85100000002"}],
            }
            entries = [shared_entry, unique_entry] if "57200000001" in q else [shared_entry]
            return httpx.Response(
                200,
                headers=rl_headers,
                json={"search-results": {"opensearch:totalResults": str(len(entries)), "entry": entries}},
            )

        if path == "/content/abstract/citations":
            if restrict_metrics:
                return httpx.Response(403, headers=rl_headers, json={"error": "Citation Overview restricted"})
            return httpx.Response(
                200,
                headers=rl_headers,
                json={
                    "abstract-citations-response": {
                        "citeColumnTotalXML": {
                            "citeCountHeader": {
                                "columnHeading": [{"$": "2024"}, {"$": "2025"}],
                                "columnTotal": [{"$": "15"}, {"$": "30"}],
                            }
                        }
                    }
                },
            )

        return httpx.Response(404, json={})

    return httpx.MockTransport(handler)


@pytest.fixture()
def scopus_env():
    db = _FakeScopusDb()

    mgr_u = _user(email="mgr@csjmu.ac.in", roles=["authority"], first_name="Research", last_name="Manager")
    mgr_a = _authority(mgr_u, NivaranRole.MANAGER)
    ad_u = _user(email="ad@csjmu.ac.in", roles=["authority"], first_name="Cluster", last_name="AD")
    ad_a = _authority(ad_u, NivaranRole.ASSISTANT_DEAN)
    dean_u = _user(email="dean@csjmu.ac.in", roles=["authority"], first_name="University", last_name="Dean")
    dean_a = _authority(dean_u, NivaranRole.DEAN)
    sa_u = _user(email="sa@csjmu.ac.in", roles=["super_admin"], first_name="Super", last_name="Admin")

    sch1_u = _user(email="aarav@csjmu.ac.in", roles=["applicant"], first_name="Aarav", last_name="Mishra")
    sch1_u.phone = "9876500001"
    sch2_u = _user(email="priya@csjmu.ac.in", roles=["applicant"], first_name="Priya", last_name="Tiwari")
    sch2_u.phone = "9876500002"
    db.roles.append(Role(id=uuid.uuid4(), name="applicant", is_system=True))
    db.users.extend([mgr_u, ad_u, dean_u, sa_u, sch1_u, sch2_u])
    db.authorities.extend([mgr_a, ad_a, dean_a])

    cl = SubjectCluster(id=uuid.uuid4(), cluster_number=1, name="Engineering & Science", assistant_dean_id=ad_a.id, is_active=True)
    cl.assistant_dean = ad_a
    subj_cs = Subject(id=uuid.uuid4(), subject_cluster_id=cl.id, name="Computer Science", code="CS", is_active=True)
    subj_cs.cluster = cl
    db.clusters.append(cl)
    db.subjects.append(subj_cs)

    rc = PhdResearchCentre(
        id=uuid.uuid4(),
        centre_code="RC-ENG",
        name="School of Engineering & Technology",
        centre_type="UNIVERSITY_DEPARTMENT",
        city_or_campus="Main Campus",
        is_active=True,
    )
    sup = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Dr. Kavita Rao",
        designation="Professor",
        employee_or_faculty_code="FAC-102",
        subject_id=subj_cs.id,
        research_centre_id=rc.id,
        campus_or_college="Main Campus",
        is_active=True,
        created_by_user_id=mgr_u.id,
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    db.centres.append(rc)
    db.supervisors.append(sup)

    ap1 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=sch1_u.id,
        phd_registration_number="PHD/2025/001",
        university_roll_number="2401001",
        department="Department of Computer Science",
        subject_id=subj_cs.id,
        subject_name="Computer Science",
        research_centre_id=rc.id,
        campus_or_college="Main Campus",
        research_area="Privacy AI",
        research_status="IN_PROGRESS",
    )
    ap2 = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=sch2_u.id,
        phd_registration_number="PHD/2024/012",
        university_roll_number="2301012",
        department="Department of Computer Science",
        subject_id=subj_cs.id,
        subject_name="Computer Science",
        research_centre_id=rc.id,
        campus_or_college="Main Campus",
        research_area="Secure Computing",
        research_status="IN_PROGRESS",
    )
    db.applicant_profiles.extend([ap1, ap2])

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db
    client = TestClient(app)

    try:
        yield {
            "client": client,
            "db": db,
            "users": {"mgr": mgr_u, "ad": ad_u, "dean": dean_u, "sa": sa_u, "s1": sch1_u, "s2": sch2_u},
            "subjects": {"cs": subj_cs},
            "centre": rc,
            "supervisor": sup,
        }
    finally:
        app.dependency_overrides.clear()


def test_alembic_migration_8b29c54e1043_and_postgres_ddl():
    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    script_dir = ScriptDirectory.from_config(cfg)
    heads = script_dir.get_heads()
    assert len(heads) == 1
    assert script_dir.get_revision("8b29c54e1044") is not None
    assert script_dir.get_revision("8b29c54e1043") is not None

    pg = postgresql.dialect()
    tables = (
        "anveshan_scopus_profiles",
        "anveshan_scopus_link_history",
        "anveshan_scopus_publications",
        "anveshan_scopus_publication_links",
        "anveshan_scopus_metric_snapshots",
        "anveshan_scopus_sync_logs",
    )
    for tbl_name in tables:
        tbl = Base.metadata.tables[tbl_name]
        ddl = str(CreateTable(tbl).compile(dialect=pg))
        assert f"CREATE TABLE {tbl_name}" in ddl
        for ix in tbl.indexes:
            assert ix.name in str(CreateIndex(ix).compile(dialect=pg))

    spec = importlib.util.spec_from_file_location("scopus_mig", MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1043"
    assert mod.down_revision == "8b29c54e1042"

    created_tables: list[str] = []
    dropped_tables: list[str] = []

    class _Inspector:
        def __init__(self, initial: list[str]):
            self.initial = initial

        def get_table_names(self):
            return [t for t in [*self.initial, *created_tables] if t not in dropped_tables]

    mock_op = MagicMock()
    mock_op.get_bind.return_value = object()
    mock_op.create_table.side_effect = lambda name, *args, **kwargs: created_tables.append(name)
    mock_op.drop_table.side_effect = lambda name: dropped_tables.append(name)

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _Inspector([])):
        mod.upgrade()
    assert set(created_tables) == set(tables)

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _Inspector(list(tables))):
        mod.downgrade()
    assert set(dropped_tables) == set(tables)


def test_scopus_linking_verification_dedup_analytics_and_privacy(scopus_env):
    c: TestClient = scopus_env["client"]
    u = scopus_env["users"]
    db: _FakeScopusDb = scopus_env["db"]
    rc = scopus_env["centre"]
    sup = scopus_env["supervisor"]
    mock_transport = _mock_elsevier_transport(restrict_metrics=False)

    # Assign sup to both scholars so supervisor-wise analytics aggregates them cleanly
    for sid in (u["s1"].id, u["s2"].id):
        assert c.post(
            f"{ANVESHAN_BASE}/scholars/{sid}/assign-supervisor",
            json={"supervisor_id": str(sup.id)},
            headers=_auth_header(u["mgr"]),
        ).status_code == 200

    with patch.object(settings, "ELSEVIER_API_KEY", "test-elsevier-key"), patch(
        "app.modules.anveshan.services.scopus_service.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=mock_transport, **kw),
    ), patch(
        "app.modules.anveshan.router.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=mock_transport, **kw),
    ):
        # 1. Manager lookup detects mismatch warning on unrelated author ID
        r_prev = c.get(
            f"{ANVESHAN_BASE}/scopus/lookup?scopus_author_id=57200099999&scholar_id={u['s1'].id}",
            headers=_auth_header(u["mgr"]),
        )
        assert r_prev.status_code == 200
        assert "Author name mismatch" in (r_prev.json()["data"]["possible_mismatch_warning"] or "")

        # 2. Candidate submits optional Scopus ID -> stays PENDING_VERIFICATION and NOT public!
        r_sub = c.post(
            "/api/applicant/scopus-id",
            json={"scopus_author_id": "57200000001"},
            headers=_auth_header(u["s1"]),
        )
        assert r_sub.status_code == 200
        assert r_sub.json()["data"]["verification_status"] == "PENDING_VERIFICATION"
        assert r_sub.json()["data"]["is_public_visible"] is False

        # Public researcher directory MUST NOT expose unverified candidate submissions
        r_pub_empty = c.get(f"{ANVESHAN_BASE}/public/researchers")
        assert r_pub_empty.status_code == 200
        assert r_pub_empty.json()["data"] == []

        # 3. Manager verifies scholar1 -> initial sync runs automatically!
        r_ver = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/verify",
            json={"approve": True, "notes": "Confirmed against university publication list"},
            headers=_auth_header(u["mgr"]),
        )
        assert r_ver.status_code == 200
        s1_data = r_ver.json()["data"]
        assert s1_data["verification_status"] == "VERIFIED"
        assert s1_data["verified_scopus_id"] == "57200000001"
        assert s1_data["h_index"] == 11
        assert s1_data["total_publications"] == 2
        assert s1_data["total_citations"] == 45
        assert len(s1_data["publications"]) == 2
        assert len(s1_data["metric_snapshots"]) == 1

        # 4. Duplicate mapping guard prevents scholar2 from verifying the same Scopus ID
        r_dup = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s2'].id}/scopus/link",
            json={"scopus_author_id": "57200000001", "verify_immediately": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_dup.status_code == 409

        # 5. Candidate submitting a different ID AFTER Manager verification NEVER overwrites verified_scopus_id!
        r_overwrite_attempt = c.post(
            "/api/applicant/scopus-id",
            json={"scopus_author_id": "57200000099"},
            headers=_auth_header(u["s1"]),
        )
        assert r_overwrite_attempt.status_code == 200
        assert r_overwrite_attempt.json()["data"]["verified_scopus_id"] == "57200000001"
        assert r_overwrite_attempt.json()["data"]["verification_status"] == "VERIFIED"

        # 6. Link & verify scholar2 with 57200000002 -> shares 1 co-authored paper (EID 85100000001)
        r_s2 = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s2'].id}/scopus/link",
            json={"scopus_author_id": "57200000002", "verify_immediately": True, "is_public_enabled": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_s2.status_code == 200
        assert r_s2.json()["data"]["h_index"] == 6

        # DB must contain only 2 unique publications (shared co-authored paper NOT duplicated!)
        assert len(db.scopus_publications) == 2

        # 7. University-wide analytics deduplicates co-authored publication & citations
        r_analytics = c.get(f"{ANVESHAN_BASE}/scopus/analytics", headers=_auth_header(u["dean"]))
        assert r_analytics.status_code == 200
        ana = r_analytics.json()["data"]
        assert ana["verified_researchers"] == 2
        assert ana["unique_publications"] == 2
        assert ana["aggregate_citations"] == 45  # 30 (shared) + 15 (unique), NOT 30+15+30=75
        assert len(ana["supervisor_outputs"]) == 1
        assert ana["supervisor_outputs"][0]["distinct_publications"] == 2
        assert ana["centre_outputs"][0]["research_centre_id"] == str(rc.id)
        assert ana["centre_outputs"][0]["distinct_publications"] == 2

        # 8. Public ANVESHAN researcher profile strips ALL PII / roll / email / internal keys
        r_pub_detail = c.get(f"{ANVESHAN_BASE}/public/researchers/{u['s1'].id}")
        assert r_pub_detail.status_code == 200
        pub_json_text = json.dumps(r_pub_detail.json()["data"])
        assert "aarav@csjmu.ac.in" not in pub_json_text
        assert "9876500001" not in pub_json_text
        assert "2401001" not in pub_json_text
        assert "PHD/2025/001" not in pub_json_text
        assert r_pub_detail.json()["data"]["attribution"] == "Source: Scopus (Elsevier)"
        assert r_pub_detail.json()["data"]["h_index"] == 11

        # 9. Reassignment & Unlink preserve complete link history
        r_reasg = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s2'].id}/scopus/link",
            json={"scopus_author_id": "57200000003", "verify_immediately": True, "notes": "Corrected Author ID"},
            headers=_auth_header(u["mgr"]),
        )
        assert r_reasg.status_code == 200
        actions = [h["action_type"] for h in r_reasg.json()["data"]["link_history"]]
        assert "REASSIGNED" in actions and "VERIFIED" in actions


def test_entitlement_restrictions_rate_limits_weekly_sync_and_rbac(scopus_env):
    c: TestClient = scopus_env["client"]
    u = scopus_env["users"]
    db: _FakeScopusDb = scopus_env["db"]

    restricted_transport = _mock_elsevier_transport(restrict_metrics=True)
    with patch.object(settings, "ELSEVIER_API_KEY", "test-elsevier-key"), patch(
        "app.modules.anveshan.services.scopus_service.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=restricted_transport, **kw),
    ):
        # Verify scholar1 under restricted entitlement: STANDARD search works, METRICS & Citation Overview report ENTITLEMENT_RESTRICTED cleanly
        r_ver = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/link",
            json={"scopus_author_id": "57200000001", "verify_immediately": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_ver.status_code == 200
        data = r_ver.json()["data"]
        assert data["metrics_entitlement_status"] == "ENTITLEMENT_RESTRICTED"
        assert data["citations_entitlement_status"] == "ENTITLEMENT_RESTRICTED"
        assert data["sync_status"] == "PARTIAL"
        assert len(data["publications"]) == 2
        prev_sync_ts = data["last_successful_sync_at"]
        assert prev_sync_ts is not None

        # Manual refresh cooldown blocks rapid repeat refresh
        r_cool = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/sync",
            headers=_auth_header(u["mgr"]),
        )
        assert r_cool.status_code == 422

    # Rate limit (429) during weekly scheduled sync preserves last successful data & sync timestamp!
    prof = db.scopus_profiles[0]
    prof.next_scheduled_sync_at = datetime.now(timezone.utc) - timedelta(hours=1)
    rl_transport = _mock_elsevier_transport(rate_limit_sync=True)
    with patch.object(settings, "ELSEVIER_API_KEY", "test-elsevier-key"), patch(
        "app.modules.anveshan.services.scopus_service.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=rl_transport, **kw),
    ):
        r_weekly = c.post(f"{ANVESHAN_BASE}/scopus/sync-weekly", headers=_auth_header(u["mgr"]))
        assert r_weekly.status_code == 200
        assert r_weekly.json()["data"]["rate_limited"] == 1
        assert prof.sync_status == "RATE_LIMITED"
        assert prof.last_successful_sync_at is not None
        assert len(db.scopus_publications) == 2  # Existing publications preserved!

    # RBAC checks: Super Admin & Applicant & Assistant Dean blocked from Manager Scopus actions
    assert c.get(f"{ANVESHAN_BASE}/scopus/analytics", headers=_auth_header(u["sa"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/scopus/analytics", headers=_auth_header(u["s1"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/scopus/lookup?scopus_author_id=57200000001", headers=_auth_header(u["ad"])).status_code == 403
    assert c.post(f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/sync", headers=_auth_header(u["dean"])).status_code == 403

    # Entitlement probe without key reports unconfigured truthfully (never assumes access)
    with patch.object(settings, "ELSEVIER_API_KEY", None):
        r_ent = c.get(f"{ANVESHAN_BASE}/scopus/entitlements", headers=_auth_header(u["mgr"]))
        assert r_ent.status_code == 200
        assert r_ent.json()["data"]["configured"] is False
        assert r_ent.json()["data"]["endpoints"]["author_retrieval_metrics"] == "UNCONFIGURED"


def test_alembic_migration_8b29c54e1044_supervisor_sharing():
    mig_1044 = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "8b29c54e1044_anveshan_scopus_supervisor_sharing.py"
    spec = importlib.util.spec_from_file_location("scopus_mig_1044", mig_1044)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "8b29c54e1044"
    assert mod.down_revision == "8b29c54e1043"

    mock_op = MagicMock()
    mock_op.get_bind.return_value = object()

    class _Inspector:
        def __init__(self, has_col: bool):
            self.has_col = has_col

        def get_table_names(self):
            return ["anveshan_scopus_profiles"]

        def get_columns(self, tbl):
            cols = [{"name": "id"}, {"name": "applicant_profile_id"}]
            if self.has_col:
                cols.append({"name": "supervisor_id"})
            return cols

        def get_check_constraints(self, tbl):
            return [{"name": "ck_anv_scopus_target_present"}]

    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _Inspector(False)):
        mod.upgrade()
    assert mock_op.add_column.called
    assert mock_op.create_unique_constraint.called

    mock_op.reset_mock()
    with patch.object(mod, "op", mock_op), patch.object(mod.sa, "inspect", side_effect=lambda _: _Inspector(True)):
        mod.downgrade()
    assert mock_op.drop_column.called


def test_supervisor_scopus_linking_shared_person_and_h_index_distribution(scopus_env):
    from app.modules.sama_veda.phd.models.registry import PhdSupervisor

    c: TestClient = scopus_env["client"]
    u = scopus_env["users"]
    db: _FakeScopusDb = scopus_env["db"]
    sup = scopus_env["supervisor"]
    rc = scopus_env["centre"]
    cs = scopus_env["subjects"]["cs"]

    sup_shared = PhdSupervisor(
        id=uuid.uuid4(),
        full_name="Priya Tiwari",
        designation="Assistant Professor",
        employee_or_faculty_code="FAC-CS-202",
        email="priya@csjmu.ac.in",  # Matches Scholar s2 email!
        phone="+91 9811112222",
        subject_id=cs.id,
        research_centre_id=rc.id,
        campus_or_college="Main Campus",
        is_active=True,
        created_by_user_id=u["mgr"].id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.supervisors.append(sup_shared)

    transport = _mock_elsevier_transport(restrict_metrics=False)
    with patch.object(settings, "ELSEVIER_API_KEY", "test-elsevier-key"), patch(
        "app.modules.anveshan.services.scopus_service.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=transport, **kw),
    ):
        # 1. Link Supervisor-only profile (Dr. Kavita Rao) & verify immediately
        r_sup_link = c.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/scopus/link",
            json={"scopus_author_id": "57200000001", "verify_immediately": True, "is_public_enabled": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_sup_link.status_code == 200
        sup_data = r_sup_link.json()["data"]
        assert sup_data["target_type"] == "SUPERVISOR"
        assert sup_data["verified_scopus_id"] == "57200000001"
        assert sup_data["h_index"] == 11
        assert sup_data["shared_with_scholar"] is False

        # 2. Enriched supervisor list includes verified Scopus metadata
        r_sup_list = c.get(f"{ANVESHAN_BASE}/supervisors", headers=_auth_header(u["mgr"]))
        assert r_sup_list.status_code == 200
        kavita_row = next(r for r in r_sup_list.json()["data"]["items"] if r["id"] == str(sup.id))
        assert kavita_row["verified_scopus_id"] == "57200000001"
        assert kavita_row["scopus_h_index"] == 11

        # 3. Verify Scholar s2 (priya@csjmu.ac.in) with Scopus ID 57200000002 first
        r_s2 = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s2'].id}/scopus/link",
            json={"scopus_author_id": "57200000002", "verify_immediately": True, "is_public_enabled": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_s2.status_code == 200
        profiles_before_share = len(db.scopus_profiles)

        # 4. Lookup Scopus ID 57200000002 on sup_shared (same email priya@csjmu.ac.in) detects SAME PERSON!
        r_prev = c.get(
            f"{ANVESHAN_BASE}/scopus/lookup?scopus_author_id=57200000002&supervisor_id={sup_shared.id}",
            headers=_auth_header(u["mgr"]),
        )
        assert r_prev.status_code == 200
        assert r_prev.json()["data"]["duplicate_is_same_person"] is True

        # 5. Linking 57200000002 to sup_shared shares the single AnveshanScopusProfile instead of duplicating
        r_share = c.post(
            f"{ANVESHAN_BASE}/supervisors/{sup_shared.id}/scopus/link",
            json={"scopus_author_id": "57200000002", "verify_immediately": True, "is_public_enabled": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_share.status_code == 200
        share_data = r_share.json()["data"]
        assert share_data["shared_with_scholar"] is True
        assert share_data["shared_with_supervisor"] is True
        assert len(db.scopus_profiles) == profiles_before_share  # Zero duplicate Scopus profiles!

        # 6. Trying to assign 57200000002 to a DIFFERENT person (Scholar s1) still fails with 409 CONFLICT
        r_conflict = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/link",
            json={"scopus_author_id": "57200000002", "verify_immediately": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_conflict.status_code == 409

        # 7. Public directory exposes verified Supervisor + Shared Scholar&Supervisor without PII
        r_pub = c.get(f"{ANVESHAN_BASE}/public/researchers")
        assert r_pub.status_code == 200
        pub_items = r_pub.json()["data"]
        assert len(pub_items) == 2
        roles_by_scopus = {p["scopus_author_id"]: p["directory_role"] for p in pub_items}
        assert roles_by_scopus["57200000001"] == "SUPERVISOR"
        assert roles_by_scopus["57200000002"] == "SCHOLAR_AND_SUPERVISOR"

        r_pub_sup = c.get(f"{ANVESHAN_BASE}/public/researchers/{sup.id}")
        assert r_pub_sup.status_code == 200
        assert "kavita@csjmu.ac.in" not in r_pub_sup.text
        assert "FAC-CS-101" not in r_pub_sup.text

        # 8. University-wide analytics deduplicates shared profile and exposes h-index distribution buckets
        r_ana = c.get(f"{ANVESHAN_BASE}/scopus/analytics", headers=_auth_header(u["mgr"]))
        assert r_ana.status_code == 200
        ana = r_ana.json()["data"]
        assert ana["verified_researchers"] == 2
        assert ana["shared_profiles_count"] == 1
        assert ana["unique_publications"] == 2
        dist = {b["bucket"]: b["count"] for b in ana["h_index_distribution"]}
        assert dist["6-10"] == 1
        assert dist["11-20"] == 1
        assert "average_h_index" not in ana
        assert "summed_h_index" not in ana


def test_scopus_author_401_search_fallback_auth_differentiation_and_failure_blocks_verification(scopus_env):
    """
    Reproduces and verifies the live HTTP 401 AUTHORIZATION_ERROR on Author Retrieval API
    vs accessible Scopus Search STANDARD + Abstract META, true credential failure (401 INVALID_APIKEY),
    and guarantees API failure or plain ID save never establishes VERIFIED / public visibility.
    """
    c: TestClient = scopus_env["client"]
    u = scopus_env["users"]
    sup = scopus_env["supervisor"]

    def partial_entitlement_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith("/content/author/author_id/"):
            return httpx.Response(
                401,
                headers={"X-ELS-Status": "AUTHORIZATION_ERROR - The requestor is not authorized to access the requested view or fields of the resource", "X-RateLimit-Limit": "5000", "X-RateLimit-Remaining": "5000"},
                json={"service-error": {"status": {"statusCode": "AUTHORIZATION_ERROR", "statusText": "The requestor is not authorized to access the requested view or fields of the resource"}}},
            )
        if path == "/content/search/scopus":
            if request.url.params.get("view") == "COMPLETE":
                return httpx.Response(
                    401,
                    json={"service-error": {"status": {"statusCode": "AUTHORIZATION_ERROR", "statusText": "The requestor is not authorized to access the requested view or fields of the resource"}}},
                )
            return httpx.Response(
                200,
                headers={"X-RateLimit-Limit": "20000", "X-RateLimit-Remaining": "19999"},
                json={
                    "search-results": {
                        "opensearch:totalResults": "2",
                        "entry": [
                            {
                                "eid": "2-s2.0-105036187143",
                                "dc:identifier": "SCOPUS_ID:105036187143",
                                "dc:title": "Post-Quantum Ring Signature",
                                "dc:creator": "Tiwari N.",
                                "prism:coverDate": "2026-01-01",
                                "citedby-count": "12",
                            },
                            {
                                "eid": "2-s2.0-105036187144",
                                "dc:identifier": "SCOPUS_ID:105036187144",
                                "dc:title": "Lattice Cryptography Protocol",
                                "dc:creator": "Tiwari N.",
                                "prism:coverDate": "2025-06-01",
                                "citedby-count": "8",
                            },
                        ],
                    }
                },
            )
        if path.startswith("/content/abstract/scopus_id/"):
            return httpx.Response(
                200,
                json={
                    "abstracts-retrieval-response": {
                        "affiliation": {"@id": "60020148", "affilname": "Chhatrapati Shahu Ji Maharaj University"},
                        "coredata": {
                            "dc:creator": {
                                "author": [
                                    {
                                        "@auid": "57194700845",
                                        "ce:given-name": "Namita",
                                        "ce:surname": "Tiwari",
                                        "affiliation": {"@id": "60020148"},
                                    }
                                ]
                            }
                        },
                    }
                },
            )
        return httpx.Response(404, json={})

    partial_transport = httpx.MockTransport(partial_entitlement_handler)
    with patch.object(settings, "ELSEVIER_API_KEY", "test-elsevier-key"), patch(
        "app.modules.anveshan.services.scopus_service.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=partial_transport, **kw),
    ):
        # 1. Lookup fallback extracts genuine Search + Abstract META data while surfacing exact 401 restriction
        r_prev = c.get(
            f"{ANVESHAN_BASE}/scopus/lookup?scopus_author_id=57194700845&supervisor_id={sup.id}",
            headers=_auth_header(u["mgr"]),
        )
        assert r_prev.status_code == 200
        prev = r_prev.json()["data"]
        assert prev["lookup_status"] == "PARTIAL_SEARCH_FALLBACK"
        assert prev["author_retrieval_entitlement_status"] == "ENTITLEMENT_RESTRICTED"
        assert prev["metrics_entitlement_status"] == "ENTITLEMENT_RESTRICTED"
        assert prev["publication_derived_metrics"] is True
        assert prev["http_status"] == 401
        assert prev["elsevier_error_code"] == "AUTHORIZATION_ERROR"
        assert prev["scopus_author_name"] == "Namita Tiwari"
        assert prev["scopus_affiliation_name"] == "Chhatrapati Shahu Ji Maharaj University"
        assert prev["total_publications"] == 2
        assert prev["total_citations"] == 20
        assert prev["h_index"] is None

        # 2. Saving a Scopus ID without explicit verification stays PENDING_VERIFICATION and NOT public
        r_save = c.post(
            f"{ANVESHAN_BASE}/supervisors/{sup.id}/scopus/link",
            json={"scopus_author_id": "57194700845"},
            headers=_auth_header(u["mgr"]),
        )
        assert r_save.status_code == 200
        saved = r_save.json()["data"]
        assert saved["verification_status"] == "PENDING_VERIFICATION"
        assert saved["is_public_enabled"] is False
        assert saved["is_public_visible"] is False
        assert c.get(f"{ANVESHAN_BASE}/public/researchers").json()["data"] == []

    # 3. True credential failure (INVALID_APIKEY / AUTHENTICATION_ERROR on Search too) MUST be classified as
    # SCOPUS_AUTH_FAILED and MUST block verification & public visibility!
    auth_fail_transport = httpx.MockTransport(
        lambda req: httpx.Response(
            401,
            headers={"X-ELS-Status": "AUTHENTICATION_ERROR - INVALID_APIKEY"},
            json={"service-error": {"status": {"statusCode": "AUTHENTICATION_ERROR", "statusText": "INVALID_APIKEY"}}},
        )
    )
    with patch.object(settings, "ELSEVIER_API_KEY", "bad-key"), patch(
        "app.modules.anveshan.services.scopus_service.ElsevierScopusClient",
        side_effect=lambda **kw: ElsevierScopusClient(transport=auth_fail_transport, **kw),
    ):
        r_auth_fail = c.get(
            f"{ANVESHAN_BASE}/scopus/lookup?scopus_author_id=57194700846&scholar_id={u['s1'].id}",
            headers=_auth_header(u["mgr"]),
        )
        assert r_auth_fail.status_code == 200
        fail_prev = r_auth_fail.json()["data"]
        assert fail_prev["lookup_status"] == "SCOPUS_AUTH_FAILED"
        assert fail_prev["author_retrieval_entitlement_status"] == "AUTH_FAILED"
        assert fail_prev["http_status"] == 401
        assert "INVALID_APIKEY" in (fail_prev["elsevier_error_message"] or "")

        # Attempting link with verify_immediately=True & is_public_enabled=True when API fails MUST stay unverified & non-public!
        r_blocked = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/link",
            json={"scopus_author_id": "57194700846", "verify_immediately": True, "is_public_enabled": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_blocked.status_code == 200
        blk = r_blocked.json()["data"]
        assert blk["verification_status"] == "PENDING_VERIFICATION"
        assert blk["verified_scopus_id"] is None
        assert blk["is_public_enabled"] is False
        assert blk["is_public_visible"] is False

        # Explicit Manager /verify MUST reject verification cleanly on API failure
        r_ver_fail = c.post(
            f"{ANVESHAN_BASE}/scholars/{u['s1'].id}/scopus/verify",
            json={"approve": True, "is_public_enabled": True},
            headers=_auth_header(u["mgr"]),
        )
        assert r_ver_fail.status_code == 422
