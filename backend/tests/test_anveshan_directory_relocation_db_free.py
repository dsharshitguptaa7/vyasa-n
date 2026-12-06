"""
Database-free verification tests for ANVESHAN directory relocation (`/api/modules/anveshan/*`)
and compatibility with SAMIKSHA Ph.D. Process Tracking (`/api/modules/sama-veda/phd/*`).
"""
from fastapi.testclient import TestClient

from tests.test_sama_phd_core_api_and_rbac_db_free import (  # noqa: F401
    _auth_header,
    env,
)

ANVESHAN_BASE = "/api/modules/anveshan"
PHD_BASE = "/api/modules/sama-veda/phd"


def test_anveshan_directories_reuse_canonical_tables_and_preserve_phd_compatibility(env):
    c: TestClient = env["client"]
    u = env["users"]
    s = env["subjects"]

    # 1. Status endpoint
    status_res = c.get(f"{ANVESHAN_BASE}/status")
    assert status_res.status_code == 200
    assert status_res.json()["data"]["module_key"] == "anveshan"
    assert status_res.json()["data"]["sections"] == ["supervisors", "research-centres", "research-scholars"]

    # 2. RBAC & Super Admin operational exclusion preserved
    assert c.get(f"{ANVESHAN_BASE}/supervisors").status_code == 401
    assert c.get(f"{ANVESHAN_BASE}/supervisors", headers=_auth_header(u["sa"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/research-centres", headers=_auth_header(u["sa"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/supervisors", headers=_auth_header(u["applicant"])).status_code == 403
    assert c.get(f"{ANVESHAN_BASE}/supervisors", headers=_auth_header(u["assoc"])).status_code == 403
    assert (
        c.post(
            f"{ANVESHAN_BASE}/supervisors",
            json={"full_name": "Blocked AD", "phone": "9876543210"},
            headers=_auth_header(u["ad1"]),
        ).status_code
        == 403
    )

    # 3. Create Research Centre and Supervisor through ANVESHAN
    r_rc = c.post(
        f"{ANVESHAN_BASE}/research-centres",
        json={
            "centre_code": "RC-ANV-01",
            "name": "Department of Computer Applications",
            "centre_type": "UNIVERSITY_DEPARTMENT",
            "city_or_campus": "Main Campus",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_rc.status_code == 201
    rc_id = r_rc.json()["data"]["id"]

    r_sup = c.post(
        f"{ANVESHAN_BASE}/supervisors",
        json={
            "full_name": "Prof. Meera Iyer",
            "designation": "Professor",
            "employee_or_faculty_code": "FAC-ANV-101",
            "date_of_birth": "1974-04-12",
            "date_of_superannuation": "2036-04-30",
            "phone": "+91 9876543210",
            "email": "meera.iyer@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
            "campus_or_college": "Main Campus",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_sup.status_code == 201
    sup_id = r_sup.json()["data"]["id"]

    # 4. Same IDs & records visible to Ph.D. Process Tracking candidate forms without duplication
    phd_centres = c.get(f"{PHD_BASE}/research-centres", headers=_auth_header(u["mgr"])).json()["data"]["items"]
    phd_sups = c.get(f"{PHD_BASE}/supervisors", headers=_auth_header(u["mgr"])).json()["data"]["items"]
    assert [rc["id"] for rc in phd_centres] == [rc_id]
    assert [sup["id"] for sup in phd_sups] == [sup_id]

    # 5. Candidate registered in Ph.D. Process Tracking links cleanly to ANVESHAN supervisor & centre
    r_cand = c.post(
        f"{PHD_BASE}/candidates",
        json={
            "registration_number": "PHD/2026/ANV-001",
            "candidate_name": "Kiran Verma",
            "candidate_email": "kiran.verma@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
            "supervisor_id": sup_id,
            "admission_batch": "2026",
            "research_mode": "FULL_TIME",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_cand.status_code == 201
    cand_data = r_cand.json()["data"]
    assert cand_data["research_centre_id"] == rc_id
    assert cand_data["supervisor_id"] == sup_id
    assert cand_data["research_centre_name_snapshot"] == "Department of Computer Applications"
    assert cand_data["supervisor_name_snapshot"] == "Prof. Meera Iyer"

    # 6. ANVESHAN detail endpoints reflect live candidate_count & authorized read access for AD / Dean / VC
    sup_detail = c.get(f"{ANVESHAN_BASE}/supervisors/{sup_id}", headers=_auth_header(u["ad1"])).json()["data"]
    assert sup_detail["candidate_count"] == 1
    assert sup_detail["research_centre_id"] == rc_id

    rc_detail = c.get(f"{ANVESHAN_BASE}/research-centres/{rc_id}", headers=_auth_header(u["vc"])).json()["data"]
    assert rc_detail["candidate_count"] == 1
    assert rc_detail["supervisor_count"] == 1
    assert len(rc_detail["supervisors"]) == 1
    assert rc_detail["supervisors"][0]["id"] == sup_id
