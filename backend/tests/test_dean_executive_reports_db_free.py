"""
Hermetic Unit, Analytics, PDF, Security & Contract Test Suite
for VYASA Dean Executive Report Generator.
Zero external database or network calls required.
"""
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pypdf import PdfReader
import pytest

from app.api.dependencies import get_current_user, get_db as api_get_db
from app.core.database import get_db as core_get_db
from app.core.storage import LocalStorageProvider, storage_service
from app.core.timezone import IST, UTC
from app.main import app
from app.modules.atharva_veda.nivaran.models.enums import (
    CategoryRoutingType,
    ExecutiveReportSectionType,
    ExecutiveReportStatus,
    ExecutiveReportType,
    GrievancePriority,
    GrievanceStatus,
    NivaranRole,
)
from app.modules.atharva_veda.nivaran.schemas.executive_report import (
    GenerateExecutiveReportRequest,
)
from app.modules.atharva_veda.nivaran.services.reports.authority_performance import (
    compute_authority_performance,
)
from app.modules.atharva_veda.nivaran.services.reports.findings_engine import (
    generate_factual_findings,
)
from app.modules.atharva_veda.nivaran.services.reports.pdf_builder import (
    build_executive_report_pdf,
)
from app.modules.atharva_veda.nivaran.services.reports.report_analytics import (
    compute_grievance_analytics,
)
from app.modules.atharva_veda.nivaran.services.reports.report_config import (
    ResolvedReportConfig,
    resolve_reporting_period,
)
from app.modules.atharva_veda.nivaran.services.reports.report_data_loader import (
    LoadedEcosystemDataset,
)
from app.modules.atharva_veda.nivaran.services.reports.report_service import (
    ExecutiveReportService,
)
from app.modules.atharva_veda.nivaran.services.reports.section_aggregator import (
    compute_section_performance,
)

BASE_URL = "/api/modules/atharva-veda/nivaran/dean/reports"


def _build_synthetic_dataset(now_utc: datetime):
    sc1_id, sc2_id = uuid.uuid4(), uuid.uuid4()
    gc1_id = uuid.uuid4()
    sub1_id, sub2_id = uuid.uuid4(), uuid.uuid4()
    cat_cluster_id, cat_direct_id = uuid.uuid4(), uuid.uuid4()
    auth_asst_1_id, auth_asst_2_id, auth_assoc_id, auth_idle_id = (
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
    )

    auth_asst_1 = SimpleNamespace(
        id=auth_asst_1_id,
        name_snapshot="Dr. Ankit Trivedi",
        role=NivaranRole.ASSISTANT_DEAN,
        designation="Assistant Dean (Sciences)",
        department="R&D",
        is_active=True,
    )
    auth_asst_2 = SimpleNamespace(
        id=auth_asst_2_id,
        name_snapshot="Dr. Pooja Singh",
        role=NivaranRole.ASSISTANT_DEAN,
        designation="Assistant Dean (Humanities)",
        department="R&D",
        is_active=True,
    )
    auth_assoc = SimpleNamespace(
        id=auth_assoc_id,
        name_snapshot="Dr. Sweta Pandey",
        role=NivaranRole.ASSOCIATE_DEAN,
        designation="Associate Dean (Academic)",
        department="R&D",
        is_active=True,
    )
    auth_idle = SimpleNamespace(
        id=auth_idle_id,
        name_snapshot="Dr. Idle Authority",
        role=NivaranRole.ASSISTANT_DEAN,
        designation="Assistant Dean (Idle)",
        department="R&D",
        is_active=True,
    )

    sc1 = SimpleNamespace(
        id=sc1_id,
        cluster_number=1,
        name="Physical Sciences",
        assistant_dean_id=auth_asst_1_id,
        is_active=True,
    )
    sc2 = SimpleNamespace(
        id=sc2_id,
        cluster_number=2,
        name="Humanities & Arts",
        assistant_dean_id=auth_asst_2_id,
        is_active=True,
    )
    gc1 = SimpleNamespace(
        id=gc1_id,
        cluster_number=1,
        name="Academic & Evaluation",
        associate_dean_id=auth_assoc_id,
        is_active=True,
    )
    sub1 = SimpleNamespace(id=sub1_id, name="Physics", code="PHY", subject_cluster_id=sc1_id)
    sub2 = SimpleNamespace(id=sub2_id, name="History", code="HIS", subject_cluster_id=sc2_id)
    cat_cluster = SimpleNamespace(
        id=cat_cluster_id,
        name="Thesis_Evaluation",
        routing_type=CategoryRoutingType.GRIEVANCE_CLUSTER,
        grievance_cluster_id=gc1_id,
        fixed_authority_id=None,
    )
    cat_direct = SimpleNamespace(
        id=cat_direct_id,
        name="Course_Work",
        routing_type=CategoryRoutingType.SUBJECT_ASSISTANT_DEAN,
        grievance_cluster_id=None,
        fixed_authority_id=None,
    )

    # Grievances with carefully crafted timestamps, reassignments, missing timestamps, and ageing
    g1_id, g2_id, g3_id, g4_id, g5_id = [uuid.uuid4() for _ in range(5)]

    # G1: Created 10 days ago, reassigned from auth_asst_1 to auth_assoc, resolved by auth_assoc 2 days ago
    g1 = SimpleNamespace(
        id=g1_id,
        grievance_id="CSJMU-2026-00001",
        subject_id=sub1_id,
        category_id=cat_cluster_id,
        final_category_id=cat_cluster_id,
        status=GrievanceStatus.RESOLVED,
        priority=GrievancePriority.HIGH,
        assigned_authority_id=auth_assoc_id,
        resolved_by_authority_id=auth_assoc_id,
        resolved_at=now_utc - timedelta(days=2),
        closed_at=None,
        reopen_count=0,
        created_at=now_utc - timedelta(days=10),
    )
    # G2: Created 5 days ago, assigned to auth_asst_1, IN_PROGRESS (age 5d -> 0-7d bucket)
    g2 = SimpleNamespace(
        id=g2_id,
        grievance_id="CSJMU-2026-00002",
        subject_id=sub1_id,
        category_id=cat_direct_id,
        final_category_id=cat_direct_id,
        status=GrievanceStatus.IN_PROGRESS,
        priority=GrievancePriority.CRITICAL,
        assigned_authority_id=auth_asst_1_id,
        resolved_by_authority_id=None,
        resolved_at=None,
        closed_at=None,
        reopen_count=0,
        created_at=now_utc - timedelta(days=5),
    )
    # G3: Created 45 days ago (outside 30d intake window, STILL ACTIVE -> 31-60d bucket & long-pending)
    # Also has NO active Assignment row -> tests fallback ownership!
    g3 = SimpleNamespace(
        id=g3_id,
        grievance_id="CSJMU-2026-00003",
        subject_id=sub1_id,
        category_id=cat_cluster_id,
        final_category_id=cat_cluster_id,
        status=GrievanceStatus.ESCALATED,
        priority=GrievancePriority.HIGH,
        assigned_authority_id=auth_assoc_id,
        resolved_by_authority_id=None,
        resolved_at=None,
        closed_at=None,
        reopen_count=1,
        created_at=now_utc - timedelta(days=45),
    )
    # G4: Created 70 days ago (outside 30d window, STILL ACTIVE -> 60+d bucket, in SC2)
    g4 = SimpleNamespace(
        id=g4_id,
        grievance_id="CSJMU-2026-00004",
        subject_id=sub2_id,
        category_id=cat_direct_id,
        final_category_id=cat_direct_id,
        status=GrievanceStatus.AWAITING_INFORMATION,
        priority=GrievancePriority.MEDIUM,
        assigned_authority_id=auth_asst_2_id,
        resolved_by_authority_id=None,
        resolved_at=None,
        closed_at=None,
        reopen_count=0,
        created_at=now_utc - timedelta(days=70),
    )
    # G5: Created 12 days ago, CLOSED but missing resolved_at timestamp (data quality edge case!)
    g5 = SimpleNamespace(
        id=g5_id,
        grievance_id="CSJMU-2026-00005",
        subject_id=sub2_id,
        category_id=cat_cluster_id,
        final_category_id=cat_cluster_id,
        status=GrievanceStatus.CLOSED,
        priority=GrievancePriority.LOW,
        assigned_authority_id=auth_assoc_id,
        resolved_by_authority_id=auth_assoc_id,
        resolved_at=None,
        closed_at=now_utc - timedelta(days=1),
        reopen_count=0,
        created_at=now_utc - timedelta(days=12),
    )

    assignments_by_grievance = {
        g1_id: [
            SimpleNamespace(
                grievance_id=g1_id,
                authority_id=auth_asst_1_id,
                is_active=False,
                assigned_at=now_utc - timedelta(days=9),
                unassigned_at=now_utc - timedelta(days=6),
            ),
            SimpleNamespace(
                grievance_id=g1_id,
                authority_id=auth_assoc_id,
                is_active=True,
                assigned_at=now_utc - timedelta(days=6),
                unassigned_at=None,
            ),
        ],
        g2_id: [
            # Assigned twice to same authority (re-assignment test: unique must stay 1, events=2)
            SimpleNamespace(
                grievance_id=g2_id,
                authority_id=auth_asst_1_id,
                is_active=False,
                assigned_at=now_utc - timedelta(days=4),
                unassigned_at=now_utc - timedelta(days=3),
            ),
            SimpleNamespace(
                grievance_id=g2_id,
                authority_id=auth_asst_1_id,
                is_active=True,
                assigned_at=now_utc - timedelta(days=3),
                unassigned_at=None,
            ),
        ],
        g4_id: [
            SimpleNamespace(
                grievance_id=g4_id,
                authority_id=auth_asst_2_id,
                is_active=True,
                assigned_at=now_utc - timedelta(days=68),
                unassigned_at=None,
            )
        ],
    }

    active_assignment_by_grievance = {
        g1_id: assignments_by_grievance[g1_id][1],
        g2_id: assignments_by_grievance[g2_id][1],
        g4_id: assignments_by_grievance[g4_id][0],
    }

    dataset = LoadedEcosystemDataset(
        subject_clusters=[sc1, sc2],
        subjects=[sub1, sub2],
        grievance_clusters=[gc1],
        categories=[cat_cluster, cat_direct],
        authorities=[auth_asst_1, auth_asst_2, auth_assoc, auth_idle],
        subject_cluster_map={sc1_id: sc1, sc2_id: sc2},
        subject_map={sub1_id: sub1, sub2_id: sub2},
        grievance_cluster_map={gc1_id: gc1},
        category_map={cat_cluster_id: cat_cluster, cat_direct_id: cat_direct},
        authority_map={
            auth_asst_1_id: auth_asst_1,
            auth_asst_2_id: auth_asst_2,
            auth_assoc_id: auth_assoc,
            auth_idle_id: auth_idle,
        },
        scoped_grievances=[g1, g2, g3, g4, g5],
        assignments_by_grievance=assignments_by_grievance,
        active_assignment_by_grievance=active_assignment_by_grievance,
        history_by_grievance={},
        confirmations_by_grievance={},
        feedback_by_grievance={},
    )
    return dataset, {
        "sc1_id": sc1_id,
        "sc2_id": sc2_id,
        "gc1_id": gc1_id,
        "auth_asst_1_id": auth_asst_1_id,
        "auth_asst_2_id": auth_asst_2_id,
        "auth_assoc_id": auth_assoc_id,
        "auth_idle_id": auth_idle_id,
    }


def test_ist_timezone_boundaries_and_validation():
    s_utc, e_utc, disp = resolve_reporting_period(
        "CUSTOM", date(2026, 11, 1), date(2026, 11, 30)
    )
    # 2026-11-01 00:00:00 IST == 2026-10-31 18:30:00 UTC
    assert s_utc == datetime(2026, 10, 31, 18, 30, 0, tzinfo=UTC)
    assert e_utc.astimezone(IST).date() == date(2026, 11, 30)
    assert "IST" in disp

    with pytest.raises(HTTPException) as exc_inv:
        resolve_reporting_period("CUSTOM", date(2026, 11, 30), date(2026, 11, 1))
    assert exc_inv.value.status_code == 400

    with pytest.raises(HTTPException) as exc_missing:
        resolve_reporting_period("CUSTOM", date(2026, 11, 1), None)
    assert exc_missing.value.status_code == 400


def test_analytics_authority_dedup_ageing_and_pdf_rendering(tmp_path: Path):
    now_utc = datetime(2026, 12, 2, 10, 0, 0, tzinfo=UTC)
    dataset, ids = _build_synthetic_dataset(now_utc)
    config = ResolvedReportConfig(
        report_type=ExecutiveReportType.OVERALL,
        section_type=None,
        section_id=None,
        section_name=None,
        period_preset="LAST_30_DAYS",
        period_start_utc=now_utc - timedelta(days=30),
        period_end_utc=now_utc,
        period_display="Last 30 Days (IST)",
        selected_components=[
            "executive_summary",
            "grievance_analytics",
            "section_performance",
            "authority_performance",
            "pending_analysis",
            "analytical_findings",
            "methodology",
        ],
        title="Test Overall Executive Report",
        as_of_utc=now_utc,
    )

    analytics = compute_grievance_analytics(dataset, config)
    summary = analytics["executive_summary"]

    # G1, G2, G5 were created within last 30d; G3 (45d) & G4 (70d) were NOT
    assert summary["period_received_count"] == 3
    # G1 has resolved_at within last 30d; G5 is CLOSED without resolved_at
    assert summary["period_resolved_count"] == 1
    assert summary["period_closed_count"] == 1
    # Current outstanding active across scope: G2 (5d), G3 (45d), G4 (70d)
    assert summary["current_outstanding_active"] == 3
    assert summary["long_pending_over_30d_count"] == 2
    assert summary["overdue_supported"] is False
    assert analytics["data_quality"]["resolved_missing_timestamp_count"] == 1

    # Ageing buckets check: G2 in 0-7d, G3 in 31-60d, G4 in 60+d
    buckets = {b["bucket_key"]: b["count"] for b in analytics["pending_analysis"]["ageing_distribution"]}
    assert buckets == {"0-7d": 1, "8-15d": 0, "16-30d": 0, "31-60d": 1, "60+d": 1}

    # Section aggregation check
    sec_perf = compute_section_performance(dataset, config)
    assert len(sec_perf["subject_clusters"]) == 2
    assert any(gc["code_or_number"] == "DIRECT" for gc in sec_perf["grievance_clusters"])

    # Authority performance check (unique counts, reassignment, fallback, zero-case authority)
    auth_perf = compute_authority_performance(dataset, config)
    auth_by_id = {a["authority_id"]: a for a in auth_perf["authorities"]}

    asst1 = auth_by_id[str(ids["auth_asst_1_id"])]
    assert asst1["period_assigned_unique"] == 2  # G1 + G2 (G2 counted ONCE despite 2 assignments!)
    assert asst1["period_assignment_events"] == 3  # 1 on G1 + 2 on G2
    assert asst1["period_reassigned_out_unique"] == 2  # G1 forwarded + G2 reassigned
    assert asst1["current_active_workload"] == 1  # G2

    assoc = auth_by_id[str(ids["auth_assoc_id"])]
    assert assoc["period_assigned_unique"] == 1  # G1
    assert assoc["period_resolved_unique"] == 1  # G1
    assert assoc["current_active_workload"] == 1  # G3 via fallback ownership!
    assert assoc["fallback_ownership_count"] == 1
    assert assoc["avg_handling_hours"] == pytest.approx(96.0, abs=0.1)  # G1 assigned 6d ago, resolved 2d ago

    idle = auth_by_id[str(ids["auth_idle_id"])]
    assert idle["current_active_workload"] == 0
    assert idle["period_engaged_unique"] == 0

    findings = generate_factual_findings(analytics, sec_perf, auth_perf, config)
    assert len(findings["findings"]) >= 4
    assert any("sla_deadline" in lim for lim in findings["data_limitations"])
    assert any("Missing Resolution Timestamps" in lim for lim in findings["data_limitations"])

    # Render actual PDF and verify with pypdf
    pdf_path = tmp_path / "exec_report.pdf"
    page_count = build_executive_report_pdf(
        output_path=str(pdf_path),
        report_code="NVR/RPT/2026/000001",
        config=config,
        generated_by_name="Prof. Namita Tiwari",
        generated_by_designation="Dean",
        analytics=analytics,
        section_perf=sec_perf,
        authority_perf=auth_perf,
        findings_data=findings,
    )
    assert pdf_path.exists()
    assert page_count >= 3

    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) == page_count
    all_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert "NVR/RPT/2026/000001" in all_text
    assert "Prof. Namita Tiwari" in all_text
    assert "Dr. Ankit Trivedi" in all_text
    assert f"Page {page_count} of {page_count}" in all_text
    # Ensure zero applicant PII leakage terms
    assert "scholar_email" not in all_text.lower()


def test_zero_data_section_pdf_generation(tmp_path: Path):
    now_utc = datetime(2026, 12, 2, 10, 0, 0, tzinfo=UTC)
    empty_dataset = LoadedEcosystemDataset(
        subject_clusters=[],
        subjects=[],
        grievance_clusters=[],
        categories=[],
        authorities=[],
        subject_cluster_map={},
        subject_map={},
        grievance_cluster_map={},
        category_map={},
        authority_map={},
        scoped_grievances=[],
        assignments_by_grievance={},
        active_assignment_by_grievance={},
        history_by_grievance={},
        confirmations_by_grievance={},
        feedback_by_grievance={},
    )
    config = ResolvedReportConfig(
        report_type=ExecutiveReportType.SECTION,
        section_type=ExecutiveReportSectionType.SUBJECT_CLUSTER,
        section_id=uuid.uuid4(),
        section_name="Subject Cluster 9: Empty Section",
        period_preset="LAST_7_DAYS",
        period_start_utc=now_utc - timedelta(days=7),
        period_end_utc=now_utc,
        period_display="Last 7 Days (IST)",
        selected_components=[
            "executive_summary",
            "grievance_analytics",
            "section_performance",
            "authority_performance",
            "pending_analysis",
            "analytical_findings",
            "methodology",
        ],
        title="Empty Section Test Report",
        as_of_utc=now_utc,
    )

    analytics = compute_grievance_analytics(empty_dataset, config)
    sec_perf = compute_section_performance(empty_dataset, config)
    auth_perf = compute_authority_performance(empty_dataset, config)
    findings = generate_factual_findings(analytics, sec_perf, auth_perf, config)

    assert analytics["executive_summary"]["period_received_count"] == 0
    assert analytics["executive_summary"]["cohort_resolution_rate_pct"] is None

    pdf_path = tmp_path / "empty_report.pdf"
    pages = build_executive_report_pdf(
        output_path=str(pdf_path),
        report_code="NVR/RPT/2026/000002",
        config=config,
        generated_by_name="Prof. Namita Tiwari",
        generated_by_designation="Dean",
        analytics=analytics,
        section_perf=sec_perf,
        authority_perf=auth_perf,
        findings_data=findings,
    )
    assert pages >= 2
    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) == pages


def test_api_security_and_download_path_traversal_guard(tmp_path: Path):
    client = TestClient(app)
    mock_db = MagicMock()
    app.dependency_overrides[api_get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    try:
        # 1. Unauthenticated requests blocked (401/403)
        resp_unauth = client.get(f"{BASE_URL}/scopes")
        assert resp_unauth.status_code in (401, 403)

        # 2. Non-Dean user blocked (403)
        non_dean_user = SimpleNamespace(
            id=uuid.uuid4(),
            email="asst@csjmu.ac.in",
            is_active=True,
            roles=[SimpleNamespace(name="authority")],
        )
        app.dependency_overrides[get_current_user] = lambda: non_dean_user
        mock_db.scalar.return_value = SimpleNamespace(
            id=uuid.uuid4(),
            vyasa_user_id=non_dean_user.id,
            role=NivaranRole.ASSISTANT_DEAN,
            is_active=True,
        )
        resp_forbid_gen = client.post(
            f"{BASE_URL}/generate",
            json={"report_type": "OVERALL", "period_preset": "LAST_30_DAYS"},
        )
        assert resp_forbid_gen.status_code == 403
        resp_forbid_list = client.get(BASE_URL)
        assert resp_forbid_list.status_code == 403

        # 3. Path traversal on stored storage_key is blocked with 403
        dean_user = SimpleNamespace(
            id=uuid.uuid4(),
            email="dean@csjmu.ac.in",
            full_name="Prof. Namita Tiwari",
            is_active=True,
            roles=[SimpleNamespace(name="authority")],
        )
        app.dependency_overrides[get_current_user] = lambda: dean_user
        mock_db.scalar.return_value = SimpleNamespace(
            id=uuid.uuid4(),
            vyasa_user_id=dean_user.id,
            role=NivaranRole.DEAN,
            is_active=True,
            name_snapshot="Prof. Namita Tiwari",
            designation="Dean",
        )
        traversal_report = SimpleNamespace(
            id=uuid.uuid4(),
            report_code="NVR/RPT/2026/000099",
            status=ExecutiveReportStatus.COMPLETED,
            storage_key="../../etc/passwd",
            file_name="evil.pdf",
        )
        mock_db.get.return_value = traversal_report
        orig_provider = storage_service.get_provider()
        storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))
        try:
            resp_trav = client.get(f"{BASE_URL}/{traversal_report.id}/download")
            assert resp_trav.status_code == 403
        finally:
            storage_service.set_provider(orig_provider)

        # 4. Failed report cannot be downloaded (409 Conflict)
        failed_report = SimpleNamespace(
            id=uuid.uuid4(),
            report_code="NVR/RPT/2026/000100",
            status=ExecutiveReportStatus.FAILED,
            storage_key=None,
            file_name=None,
        )
        mock_db.get.return_value = failed_report
        resp_failed = client.get(f"{BASE_URL}/{failed_report.id}/download")
        assert resp_failed.status_code == 409
    finally:
        app.dependency_overrides.clear()


def test_failed_generation_records_failed_history():
    mock_db = MagicMock()
    dean_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="dean@csjmu.ac.in",
        full_name="Prof. Namita Tiwari",
    )
    dean_auth = SimpleNamespace(
        id=uuid.uuid4(),
        name_snapshot="Prof. Namita Tiwari",
        designation="Dean",
    )

    added_reports = []

    def track_add(obj):
        if hasattr(obj, "report_code"):
            added_reports.append(obj)

    mock_db.add.side_effect = track_add
    mock_db.scalar.return_value = None
    mock_db.get.side_effect = lambda model, rid: added_reports[0] if added_reports else None

    payload = GenerateExecutiveReportRequest(
        report_type="OVERALL",
        period_preset="LAST_30_DAYS",
    )

    with patch(
        "app.modules.atharva_veda.nivaran.services.reports.report_service.build_executive_report_pdf",
        side_effect=RuntimeError("Simulated PDF rendering crash"),
    ):
        with pytest.raises(HTTPException) as exc:
            ExecutiveReportService.generate_report(
                db=mock_db,
                payload=payload,
                dean_user=dean_user,
                dean_authority=dean_auth,
            )
        assert exc.value.status_code == 500
        assert len(added_reports) == 1
        assert added_reports[0].status == ExecutiveReportStatus.FAILED
        assert "Simulated PDF rendering crash" in (added_reports[0].error_details or "")
        assert added_reports[0].storage_key is None


def test_api_full_lifecycle_generate_list_detail_and_historical_download(tmp_path: Path):
    now_utc = datetime(2026, 12, 2, 10, 0, 0, tzinfo=UTC)
    dataset, _ = _build_synthetic_dataset(now_utc)
    client = TestClient(app)
    mock_db = MagicMock()
    app.dependency_overrides[api_get_db] = lambda: mock_db
    app.dependency_overrides[core_get_db] = lambda: mock_db

    dean_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="dean@csjmu.ac.in",
        full_name="Prof. Namita Tiwari",
        is_active=True,
        roles=[SimpleNamespace(name="authority")],
    )
    dean_auth = SimpleNamespace(
        id=uuid.uuid4(),
        vyasa_user_id=dean_user.id,
        role=NivaranRole.DEAN,
        is_active=True,
        name_snapshot="Prof. Namita Tiwari",
        designation="Dean",
    )
    app.dependency_overrides[get_current_user] = lambda: dean_user

    stored_reports = {}

    def track_add(obj):
        if hasattr(obj, "report_code"):
            stored_reports[obj.id] = obj

    mock_db.add.side_effect = track_add
    # scalar used by require_atharva_dean -> dean_auth, then sequential code -> None
    mock_db.scalar.side_effect = lambda stmt, *a, **kw: (
        dean_auth if "nivaran_authorities" in str(stmt) else None
    )
    mock_db.get.side_effect = lambda model, rid: stored_reports.get(rid)

    orig_provider = storage_service.get_provider()
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))
    try:
        with patch(
            "app.modules.atharva_veda.nivaran.services.reports.report_service.load_ecosystem_dataset",
            return_value=dataset,
        ):
            gen_resp = client.post(
                f"{BASE_URL}/generate",
                json={"report_type": "OVERALL", "period_preset": "LAST_30_DAYS"},
            )
        assert gen_resp.status_code == 201
        gen_data = gen_resp.json()["data"]
        rpt_id = uuid.UUID(gen_data["id"])
        assert gen_data["status"] == "COMPLETED"
        assert gen_data["page_count"] >= 3

        # Detail endpoint returns frozen metrics snapshot
        det_resp = client.get(f"{BASE_URL}/{rpt_id}")
        assert det_resp.status_code == 200
        assert det_resp.json()["data"]["summary_metrics_snapshot"]["executive_summary"]["period_received_count"] == 3

        # Download returns exact PDF bytes and does NOT regenerate even if dataset is empty now
        with patch(
            "app.modules.atharva_veda.nivaran.services.reports.report_service.load_ecosystem_dataset",
            side_effect=AssertionError("Must not regenerate historical report on download!"),
        ):
            dl_resp = client.get(f"{BASE_URL}/{rpt_id}/download")
        assert dl_resp.status_code == 200
        assert dl_resp.content.startswith(b"%PDF")
        assert dl_resp.headers["content-type"].startswith("application/pdf")
    finally:
        storage_service.set_provider(orig_provider)
        app.dependency_overrides.clear()


def _create_sqlite_scopes_session():
    from sqlalchemy import create_engine
    from sqlalchemy.dialects.postgresql import UUID as PG_UUID
    from sqlalchemy.ext.compiler import compiles
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    @compiles(PG_UUID, "sqlite")
    def _compile_pg_uuid_for_sqlite(type_, compiler, **kw):
        return "CHAR(36)"

    from app.models.user import User
    from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
    from app.modules.atharva_veda.nivaran.models.grievance import (
        Grievance,
        StudentMasterRecord,
    )
    from app.modules.atharva_veda.nivaran.models.taxonomy import (
        Category,
        GrievanceCluster,
        Subject,
        SubjectCluster,
    )

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    for table in [
        User.__table__,
        NivaranAuthority.__table__,
        SubjectCluster.__table__,
        Subject.__table__,
        GrievanceCluster.__table__,
        Category.__table__,
        StudentMasterRecord.__table__,
        Grievance.__table__,
    ]:
        table.create(engine)
    return engine, Session(engine)


def test_scopes_endpoint_real_sqlalchemy_empty_and_populated():
    """
    Exercises GET /api/modules/atharva-veda/nivaran/dean/reports/scopes with a real
    SQLAlchemy Session (unmocked db.scalars & db.execute) for empty tables, multiple
    taxonomy records, active vs inactive scopes, active vs resolved/closed grievances,
    and final_category_id overrides.
    """
    from app.models.user import User
    from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
    from app.modules.atharva_veda.nivaran.models.enums import StudentRecordStatus
    from app.modules.atharva_veda.nivaran.models.grievance import (
        Grievance,
        StudentMasterRecord,
    )
    from app.modules.atharva_veda.nivaran.models.taxonomy import (
        Category,
        GrievanceCluster,
        Subject,
        SubjectCluster,
    )

    engine, db = _create_sqlite_scopes_session()
    client = TestClient(app)

    dean_user_obj = User(
        email="dean_scopes@csjmu.ac.in",
        password_hash="hashed",
        first_name="Namita",
        last_name="Tiwari",
        is_active=True,
        is_verified=True,
    )
    db.add(dean_user_obj)
    db.flush()

    dean_auth = NivaranAuthority(
        vyasa_user_id=dean_user_obj.id,
        role=NivaranRole.DEAN,
        designation="Dean",
        name_snapshot="Prof. Namita Tiwari",
        email_snapshot="dean_scopes@csjmu.ac.in",
        is_active=True,
    )
    db.add(dean_auth)
    db.commit()

    # Override auth user with roles claim & share the real SQLAlchemy session
    auth_principal = SimpleNamespace(
        id=dean_user_obj.id,
        email=dean_user_obj.email,
        full_name="Prof. Namita Tiwari",
        is_active=True,
        roles=[SimpleNamespace(name="authority")],
    )
    app.dependency_overrides[api_get_db] = lambda: db
    app.dependency_overrides[core_get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: auth_principal

    try:
        # 1. Empty taxonomy & empty grievances -> HTTP 200 with zero counts
        resp_empty = client.get(f"{BASE_URL}/scopes")
        assert resp_empty.status_code == 200
        empty_data = resp_empty.json()["data"]
        assert empty_data["subject_clusters"] == []
        assert empty_data["grievance_clusters"] == []
        assert empty_data["categories"] == []
        assert empty_data["timezone"] == "Asia/Kolkata"
        assert len(empty_data["period_presets"]) >= 1
        assert len(empty_data["components"]) >= 1

        # 2. Populate multiple authorities, active/inactive clusters, categories, and grievances
        u_asst = User(
            email="asst_scope@csjmu.ac.in",
            password_hash="hashed",
            first_name="Ankit",
            last_name="Trivedi",
            is_active=True,
            is_verified=True,
        )
        u_assoc = User(
            email="assoc_scope@csjmu.ac.in",
            password_hash="hashed",
            first_name="Sweta",
            last_name="Pandey",
            is_active=True,
            is_verified=True,
        )
        u_student = User(
            email="scholar_scope@csjmu.ac.in",
            password_hash="hashed",
            first_name="Aarav",
            last_name="Verma",
            is_active=True,
            is_verified=True,
        )
        db.add_all([u_asst, u_assoc, u_student])
        db.flush()

        auth_asst = NivaranAuthority(
            vyasa_user_id=u_asst.id,
            role=NivaranRole.ASSISTANT_DEAN,
            designation="Assistant Dean",
            name_snapshot="Dr. Ankit Trivedi",
            email_snapshot="asst_scope@csjmu.ac.in",
            is_active=True,
        )
        auth_assoc = NivaranAuthority(
            vyasa_user_id=u_assoc.id,
            role=NivaranRole.ASSOCIATE_DEAN,
            designation="Associate Dean",
            name_snapshot="Dr. Sweta Pandey",
            email_snapshot="assoc_scope@csjmu.ac.in",
            is_active=True,
        )
        db.add_all([auth_asst, auth_assoc])
        db.flush()

        sc_active = SubjectCluster(
            cluster_number=1,
            name="Physical Sciences",
            assistant_dean_id=auth_asst.id,
            is_active=True,
        )
        sc_inactive = SubjectCluster(
            cluster_number=2,
            name="Legacy Cluster",
            assistant_dean_id=None,
            is_active=False,
        )
        db.add_all([sc_active, sc_inactive])
        db.flush()

        sub_phy = Subject(subject_cluster_id=sc_active.id, name="Physics", code="PHY", is_active=True)
        sub_leg = Subject(subject_cluster_id=sc_inactive.id, name="Old Subject", code="OLD", is_active=False)
        db.add_all([sub_phy, sub_leg])
        db.flush()

        gc_active = GrievanceCluster(
            cluster_number=1,
            name="Academic & Evaluation",
            associate_dean_id=auth_assoc.id,
            is_active=True,
        )
        gc_inactive = GrievanceCluster(
            cluster_number=2,
            name="Archived Cluster",
            associate_dean_id=None,
            is_active=False,
        )
        db.add_all([gc_active, gc_inactive])
        db.flush()

        cat_clustered = Category(
            name="Thesis_Evaluation",
            routing_type=CategoryRoutingType.GRIEVANCE_CLUSTER,
            grievance_cluster_id=gc_active.id,
            is_active=True,
        )
        cat_direct = Category(
            name="Course_Work",
            routing_type=CategoryRoutingType.SUBJECT_ASSISTANT_DEAN,
            grievance_cluster_id=None,
            is_active=True,
        )
        cat_inactive_fixed = Category(
            name="Deprecated_Finance",
            routing_type=CategoryRoutingType.FIXED_AUTHORITY,
            fixed_authority_id=auth_assoc.id,
            is_active=False,
        )
        db.add_all([cat_clustered, cat_direct, cat_inactive_fixed])
        db.flush()

        smr = StudentMasterRecord(
            student_vyasa_user_id=u_student.id,
            record_number="SMR-SCOPE-001",
            full_name_snapshot="Aarav Verma",
            email_snapshot="scholar_scope@csjmu.ac.in",
            subject_id=sub_phy.id,
            status=StudentRecordStatus.ACTIVE,
        )
        db.add(smr)
        db.flush()

        # Grievances:
        # - g1: sc_active, cat_clustered, IN_PROGRESS (active)
        # - g2: sc_active, cat_direct overridden -> final_category_id=cat_clustered, REOPENED (active)
        # - g3: sc_active, cat_direct, RESOLVED (non-active)
        # - g4: sc_inactive, cat_inactive_fixed, CLOSED (non-active)
        db.add_all([
            Grievance(
                grievance_id="CSJMU-2026-80001",
                applicant_vyasa_user_id=u_student.id,
                student_record_id=smr.id,
                subject_id=sub_phy.id,
                category_id=cat_clustered.id,
                final_category_id=None,
                status=GrievanceStatus.IN_PROGRESS,
                priority=GrievancePriority.HIGH,
                title="Scope G1",
                description="Active grievance in clustered category",
            ),
            Grievance(
                grievance_id="CSJMU-2026-80002",
                applicant_vyasa_user_id=u_student.id,
                student_record_id=smr.id,
                subject_id=sub_phy.id,
                category_id=cat_direct.id,
                final_category_id=cat_clustered.id,
                status=GrievanceStatus.REOPENED,
                priority=GrievancePriority.CRITICAL,
                title="Scope G2",
                description="Reopened grievance reassigned to clustered category",
            ),
            Grievance(
                grievance_id="CSJMU-2026-80003",
                applicant_vyasa_user_id=u_student.id,
                student_record_id=smr.id,
                subject_id=sub_phy.id,
                category_id=cat_direct.id,
                final_category_id=cat_direct.id,
                status=GrievanceStatus.RESOLVED,
                priority=GrievancePriority.MEDIUM,
                title="Scope G3",
                description="Resolved grievance in direct category",
            ),
            Grievance(
                grievance_id="CSJMU-2026-80004",
                applicant_vyasa_user_id=u_student.id,
                student_record_id=smr.id,
                subject_id=sub_leg.id,
                category_id=cat_inactive_fixed.id,
                final_category_id=None,
                status=GrievanceStatus.CLOSED,
                priority=GrievancePriority.LOW,
                title="Scope G4",
                description="Closed grievance in inactive category and cluster",
            ),
        ])
        db.commit()

        resp_pop = client.get(f"{BASE_URL}/scopes")
        assert resp_pop.status_code == 200
        body = resp_pop.json()
        assert body["success"] is True
        data = body["data"]

        sc_by_id = {item["id"]: item for item in data["subject_clusters"]}
        assert sc_by_id[str(sc_active.id)]["total_grievances"] == 3
        assert sc_by_id[str(sc_active.id)]["active_grievances"] == 2
        assert sc_by_id[str(sc_active.id)]["is_active"] is True
        assert sc_by_id[str(sc_active.id)]["authority_name"] == "Dr. Ankit Trivedi"

        assert sc_by_id[str(sc_inactive.id)]["total_grievances"] == 1
        assert sc_by_id[str(sc_inactive.id)]["active_grievances"] == 0
        assert sc_by_id[str(sc_inactive.id)]["is_active"] is False
        assert sc_by_id[str(sc_inactive.id)]["authority_name"] == "Unassigned"

        gc_by_id = {item["id"]: item for item in data["grievance_clusters"]}
        assert gc_by_id[str(gc_active.id)]["total_grievances"] == 2  # g1 + g2 (via final_category_id)
        assert gc_by_id[str(gc_active.id)]["active_grievances"] == 2
        assert gc_by_id[str(gc_active.id)]["authority_name"] == "Dr. Sweta Pandey"
        assert gc_by_id[str(gc_inactive.id)]["total_grievances"] == 0
        assert gc_by_id[str(gc_inactive.id)]["is_active"] is False

        cat_by_id = {item["id"]: item for item in data["categories"]}
        assert cat_by_id[str(cat_clustered.id)]["total_grievances"] == 2
        assert cat_by_id[str(cat_clustered.id)]["active_grievances"] == 2
        assert cat_by_id[str(cat_direct.id)]["total_grievances"] == 1
        assert cat_by_id[str(cat_direct.id)]["active_grievances"] == 0
        assert cat_by_id[str(cat_inactive_fixed.id)]["total_grievances"] == 1
        assert cat_by_id[str(cat_inactive_fixed.id)]["active_grievances"] == 0
        assert cat_by_id[str(cat_inactive_fixed.id)]["is_active"] is False
        assert cat_by_id[str(cat_inactive_fixed.id)]["authority_name"] == "Dr. Sweta Pandey"
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
