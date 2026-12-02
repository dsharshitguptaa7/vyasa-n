# -*- coding: utf-8 -*-
"""
PostgreSQL Integration Test Suite for Dean Executive Report Generator.
Requires isolated TEST_DATABASE_URL (enforced by tests/conftest.py & safety_guard.py).
Verifies end-to-end persistence, PDF generation, storage, historical integrity,
section-level filtering, and RBAC enforcement.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import uuid
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.core.storage import LocalStorageProvider, storage_service
from app.models.role import Role, user_roles
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import (
    CategoryRoutingType,
    GrievancePriority,
    GrievanceStatus,
    NivaranRole,
    StudentRecordStatus,
)
from app.modules.atharva_veda.nivaran.models.executive_report import ExecutiveReport
from app.modules.atharva_veda.nivaran.models.grievance import (
    Grievance,
    StudentMasterRecord,
)
from app.modules.atharva_veda.nivaran.models.routing import Assignment
from app.modules.atharva_veda.nivaran.models.taxonomy import (
    Category,
    GrievanceCluster,
    Subject,
    SubjectCluster,
)

BASE_URL = "/api/modules/atharva-veda/nivaran/dean/reports"


def _get_or_create_user(db: Session, email: str, role_names: list[str]) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.email == email))
    if not user:
        user = User(
            email=email,
            password_hash="hashed_test_pw",
            first_name=email.split("@")[0].capitalize(),
            last_name="ReportTest",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    for r_name in role_names:
        role = db.scalar(select(Role).where(Role.name == r_name))
        if not role:
            role = Role(name=r_name, description=f"{r_name} role", is_system=True)
            db.add(role)
            db.commit()
            db.refresh(role)
        exists = db.execute(
            select(user_roles).where(user_roles.c.user_id == user.id, user_roles.c.role_id == role.id)
        ).first()
        if not exists:
            db.execute(user_roles.insert().values(user_id=user.id, role_id=role.id))
            db.commit()
    return user, create_access_token({"sub": str(user.id)})


def _get_or_create_authority(
    db: Session, email: str, role: NivaranRole, designation: str
) -> tuple[User, NivaranAuthority, str]:
    user, token = _get_or_create_user(db, email, ["authority"])
    auth = db.scalar(select(NivaranAuthority).where(NivaranAuthority.vyasa_user_id == user.id))
    if not auth:
        auth = NivaranAuthority(
            vyasa_user_id=user.id,
            role=role,
            designation=designation,
            is_active=True,
            name_snapshot=user.full_name,
            email_snapshot=user.email,
        )
        db.add(auth)
        db.commit()
        db.refresh(auth)
    else:
        auth.role = role
        auth.is_active = True
        db.commit()
    return user, auth, token


@pytest.fixture(scope="function")
def report_env(db_session: Session, tmp_path: Path):
    db = db_session
    now = datetime.now(timezone.utc)

    u_dean, auth_dean, tok_dean = _get_or_create_authority(
        db, "dean_rpt_test@csjmu.ac.in", NivaranRole.DEAN, "Dean"
    )
    u_asst, auth_asst, tok_asst = _get_or_create_authority(
        db, "asst_rpt_test@csjmu.ac.in", NivaranRole.ASSISTANT_DEAN, "Assistant Dean"
    )
    u_app, tok_app = _get_or_create_user(db, "scholar_rpt_test@csjmu.ac.in", ["applicant"])

    sc = SubjectCluster(
        cluster_number=98,
        name="Report Test Cluster 98",
        assistant_dean_id=auth_asst.id,
        is_active=True,
    )
    db.add(sc)
    db.flush()

    subj = Subject(subject_cluster_id=sc.id, name="Test Subject 98", code="TS98", is_active=True)
    db.add(subj)
    db.flush()

    gc = GrievanceCluster(cluster_number=98, name="Test Grievance Cluster 98", is_active=True)
    db.add(gc)
    db.flush()

    cat = Category(
        name="Report Test Category 98",
        routing_type=CategoryRoutingType.CLUSTER,
        grievance_cluster_id=gc.id,
        is_active=True,
    )
    db.add(cat)
    db.flush()

    smr = StudentMasterRecord(
        student_vyasa_user_id=u_app.id,
        record_number=f"SMR-RPT-{uuid.uuid4().hex[:8]}",
        full_name_snapshot="Confidential Scholar Name",
        email_snapshot="secret.scholar@csjmu.ac.in",
        subject_id=subj.id,
        status=StudentRecordStatus.ACTIVE,
    )
    db.add(smr)
    db.flush()

    g_res = Grievance(
        grievance_id=f"CSJMU-2026-{uuid.uuid4().hex[:5].upper()}",
        applicant_vyasa_user_id=u_app.id,
        student_record_id=smr.id,
        subject_id=subj.id,
        category_id=cat.id,
        final_category_id=cat.id,
        status=GrievanceStatus.RESOLVED,
        priority=GrievancePriority.HIGH,
        title="Resolved Test Grievance 98",
        description="Confidential grievance description text.",
        assigned_authority_id=auth_asst.id,
        resolved_by_authority_id=auth_asst.id,
        resolved_at=now - timedelta(days=1),
        created_at=now - timedelta(days=5),
    )
    g_act = Grievance(
        grievance_id=f"CSJMU-2026-{uuid.uuid4().hex[:5].upper()}",
        applicant_vyasa_user_id=u_app.id,
        student_record_id=smr.id,
        subject_id=subj.id,
        category_id=cat.id,
        final_category_id=cat.id,
        status=GrievanceStatus.IN_PROGRESS,
        priority=GrievancePriority.CRITICAL,
        assigned_authority_id=auth_asst.id,
        created_at=now - timedelta(days=40),
    )
    db.add_all([g_res, g_act])
    db.flush()

    db.add_all([
        Assignment(grievance_id=g_res.id, authority_id=auth_asst.id, is_active=True, assigned_at=now - timedelta(days=4)),
        Assignment(grievance_id=g_act.id, authority_id=auth_asst.id, is_active=True, assigned_at=now - timedelta(days=39)),
    ])
    db.commit()

    orig_provider = storage_service.get_provider()
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))
    try:
        yield {
            "tok_dean": tok_dean,
            "tok_asst": tok_asst,
            "tok_app": tok_app,
            "sc": sc,
            "g_act": g_act,
        }
    finally:
        storage_service.set_provider(orig_provider)


def test_end_to_end_report_generation_history_and_immutable_download(
    client: TestClient, db_session: Session, report_env
):
    dean_hdr = {"Authorization": f"Bearer {report_env['tok_dean']}"}
    asst_hdr = {"Authorization": f"Bearer {report_env['tok_asst']}"}

    # 1. RBAC: Assistant Dean cannot access scopes or generate
    assert client.get(f"{BASE_URL}/scopes", headers=asst_hdr).status_code == 403

    # 2. Dean fetches scopes
    scopes_resp = client.get(f"{BASE_URL}/scopes", headers=dean_hdr)
    assert scopes_resp.status_code == 200
    matching_sc = [
        sc for sc in scopes_resp.json()["data"]["subject_clusters"]
        if sc["id"] == str(report_env["sc"].id)
    ]
    assert len(matching_sc) == 1
    assert matching_sc[0]["total_grievances"] == 2
    assert matching_sc[0]["active_grievances"] == 1

    # 3. Generate Individual Section Report
    gen_resp = client.post(
        f"{BASE_URL}/generate",
        headers=dean_hdr,
        json={
            "report_type": "SECTION",
            "section_type": "SUBJECT_CLUSTER",
            "section_id": str(report_env["sc"].id),
            "period_preset": "ALL_TIME",
        },
    )
    assert gen_resp.status_code == 201
    report_data = gen_resp.json()["data"]
    report_id = report_data["id"]
    assert report_data["status"] == "COMPLETED"
    assert report_data["page_count"] >= 2

    # 4. List History & Filter
    list_resp = client.get(f"{BASE_URL}?report_type=SECTION&status=COMPLETED", headers=dean_hdr)
    assert list_resp.status_code == 200
    assert any(r["id"] == report_id for r in list_resp.json()["data"]["items"])

    # 5. Download stored PDF & verify zero PII + valid PDF
    dl_resp_1 = client.get(f"{BASE_URL}/{report_id}/download", headers=dean_hdr)
    assert dl_resp_1.status_code == 200
    assert dl_resp_1.headers["content-type"].startswith("application/pdf")
    bytes_before = dl_resp_1.content

    # Mutate live database grievance status AFTER generation
    report_env["g_act"].status = GrievanceStatus.CLOSED
    db_session.commit()

    # 6. Historical integrity: Re-downloading returns IDENTICAL bytes, NOT regenerated
    dl_resp_2 = client.get(f"{BASE_URL}/{report_id}/download", headers=dean_hdr)
    assert dl_resp_2.status_code == 200
    assert dl_resp_2.content == bytes_before

    # Verify PDF text excludes confidential scholar PII
    import io
    reader = PdfReader(io.BytesIO(bytes_before))
    text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert "Confidential Scholar Name" not in text
    assert "secret.scholar@csjmu.ac.in" not in text
