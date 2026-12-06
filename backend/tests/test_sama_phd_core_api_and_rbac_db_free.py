"""
Database-free end-to-end API, RBAC, NIVARAN routing, optimistic locking,
stage-editability, private vault versioning, and compensating rollback tests
for SAMIKSHA Ph.D. Process Management (`/api/modules/sama-veda/phd/*`).
"""
from datetime import date, datetime, timedelta, timezone
import operator
from pathlib import Path
from typing import Any
from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.sql import operators
from sqlalchemy.sql.elements import (
    BinaryExpression,
    BooleanClauseList,
    ColumnElement,
    False_,
    Grouping,
    Null,
    True_,
)

from app.api.dependencies import get_db
from app.core.database import get_db as core_get_db
from app.core.security import create_access_token, hash_password
from app.core.storage import LocalStorageProvider, storage_service
from app.main import app
from app.models.audit import AuditLog
from app.models.notification import Notification
from app.models.role import Role
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.enums import NivaranRole
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject, SubjectCluster
from app.modules.sama_veda.phd.models import (
    PhdCandidate,
    PhdCandidateDocument,
    PhdCandidateStageHistory,
    PhdCommitteeReview,
    PhdDirective,
    PhdDirectiveMessage,
    PhdExpertAssignment,
    PhdExpertEvaluation,
    PhdResearchCentre,
    PhdStep1Approval,
    PhdSupervisor,
    PhdVcEofficeRecord,
    PhdVivaSchedule,
)


def _role(name: str) -> Role:
    return Role(id=uuid.uuid4(), name=name, is_system=True)


def _user(
    *,
    email: str,
    roles: list[str] | None = None,
    is_active: bool = True,
    is_deleted: bool = False,
    first_name: str = "Test",
    last_name: str = "User",
) -> User:
    now = datetime.now(timezone.utc)
    u = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password("ValidPass123!"),
        first_name=first_name,
        last_name=last_name,
        is_active=is_active,
        is_verified=True,
        is_deleted=is_deleted,
        must_change_password=False,
        token_version=1,
        created_at=now,
        updated_at=now,
    )
    u.roles = [_role(r) for r in (roles or [])]
    return u


def _authority(user: User, role: NivaranRole, *, is_active: bool = True) -> NivaranAuthority:
    now = datetime.now(timezone.utc)
    auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=user.id,
        role=role,
        name_snapshot=f"{user.first_name} {user.last_name}",
        email_snapshot=user.email,
        designation=role.value.replace("_", " ").title(),
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )
    auth.user = user
    return auth


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        data={"sub": str(user.id), "token_version": user.token_version},
    )
    return {"Authorization": f"Bearer {token}"}


def _extract_value(target: Any) -> Any:
    if isinstance(target, True_):
        return True
    if isinstance(target, False_):
        return False
    if isinstance(target, Null):
        return None
    if hasattr(target, "value"):
        return target.value
    if hasattr(target, "element"):
        return _extract_value(target.element)
    return target


def _eval_sql_func_or_col(expr: Any, row: Any) -> Any:
    name = getattr(expr, "name", None)
    if name in {"lower", "trim"}:
        clauses = list(getattr(expr, "clauses", []))
        inner = _eval_sql_func_or_col(clauses[0], row) if clauses else None
        if inner is None:
            return None
        return str(inner).lower() if name == "lower" else str(inner).strip()
    col_name = getattr(expr, "key", None)
    if col_name and row is not None and hasattr(row, col_name):
        return getattr(row, col_name)
    return None


def _eval_where(row: Any, expr: Any, table_map: dict[str, list[Any]], row_cache: dict[str, Any] | None = None) -> bool:
    if expr is None:
        return True
    while isinstance(expr, Grouping):
        expr = expr.element
    if isinstance(expr, BooleanClauseList):
        if expr.operator == operator.and_:
            return all(_eval_where(row, c, table_map, row_cache) for c in expr.clauses)
        if expr.operator == operator.or_:
            return any(_eval_where(row, c, table_map, row_cache) for c in expr.clauses)
    if isinstance(expr, BinaryExpression):
        left = expr.left
        right = expr.right
        left_table = getattr(getattr(left, "table", None), "name", None)
        target_row = row
        if row_cache and left_table in row_cache:
            target_row = row_cache[left_table]
        actual = _eval_sql_func_or_col(left, target_row)
        target = _extract_value(right)
        if isinstance(actual, uuid.UUID) and isinstance(target, str):
            try:
                target = uuid.UUID(target)
            except ValueError:
                pass
        if expr.operator in (operator.eq, operators.is_):
            return actual == target
        if expr.operator in (operator.ne, operators.is_not):
            return actual != target
        if expr.operator == operators.in_op:
            return actual in (list(target) if target is not None else [])
        if expr.operator == operators.ilike_op:
            needle = str(target or "").strip("%").lower()
            return needle in str(actual or "").lower()
    return True


class _FakeResult:
    def __init__(self, items: list[Any]):
        self._items = items

    def unique(self):
        return self

    def scalars(self):
        return self

    def all(self):
        return list(self._items)

    def scalar_one_or_none(self):
        return self._items[0] if self._items else None

    def scalar(self):
        return self._items[0] if self._items else None

    def first(self):
        return self._items[0] if self._items else None


class _FakePhdDb:
    """In-memory relational Session supporting NIVARAN taxonomy + all 15 Ph.D. ORM entities cleanly."""

    def __init__(self):
        self.users: list[User] = []
        self.authorities: list[NivaranAuthority] = []
        self.clusters: list[SubjectCluster] = []
        self.subjects: list[Subject] = []
        self.centres: list[PhdResearchCentre] = []
        self.supervisors: list[PhdSupervisor] = []
        self.candidates: list[PhdCandidate] = []
        self.stage_history: list[PhdCandidateStageHistory] = []
        self.documents: list[PhdCandidateDocument] = []
        self.committee_reviews: list[PhdCommitteeReview] = []
        self.dean_records: list[PhdStep1Approval] = []
        self.vc_eoffice_records: list[PhdVcEofficeRecord] = []
        self.expert_assignments: list[PhdExpertAssignment] = []
        self.expert_evaluations: list[PhdExpertEvaluation] = []
        self.viva_schedules: list[PhdVivaSchedule] = []
        self.directives: list[PhdDirective] = []
        self.directive_messages: list[PhdDirectiveMessage] = []
        self.notifications: list[Notification] = []
        self.audit_logs: list[AuditLog] = []
        self._pending: list[Any] = []
        self.fail_on_commit = False

    def _rows_for_table(self, table_name: str) -> list[Any]:
        return {
            "users": self.users,
            "nivaran_authorities": self.authorities,
            "nivaran_subject_clusters": self.clusters,
            "nivaran_subjects": self.subjects,
            "sama_phd_research_centres": self.centres,
            "sama_phd_supervisors": self.supervisors,
            "sama_phd_candidates": self.candidates,
            "sama_phd_candidate_stage_history": self.stage_history,
            "sama_phd_documents": self.documents,
            "sama_phd_committee_reviews": self.committee_reviews,
            "sama_phd_step1_approvals": self.dean_records,
            "sama_phd_vc_eoffice_records": self.vc_eoffice_records,
            "sama_phd_expert_assignments": self.expert_assignments,
            "sama_phd_expert_evaluations": self.expert_evaluations,
            "sama_phd_viva_schedules": self.viva_schedules,
            "sama_phd_directives": self.directives,
            "sama_phd_directive_messages": self.directive_messages,
            "notifications": self.notifications,
            "audit_logs": self.audit_logs,
        }.get(table_name, [])

    def _list_for_obj(self, obj: Any) -> list[Any]:
        for cls, store in [
            (User, self.users),
            (NivaranAuthority, self.authorities),
            (SubjectCluster, self.clusters),
            (Subject, self.subjects),
            (PhdResearchCentre, self.centres),
            (PhdSupervisor, self.supervisors),
            (PhdCandidate, self.candidates),
            (PhdCandidateStageHistory, self.stage_history),
            (PhdCandidateDocument, self.documents),
            (PhdCommitteeReview, self.committee_reviews),
            (PhdStep1Approval, self.dean_records),
            (PhdVcEofficeRecord, self.vc_eoffice_records),
            (PhdExpertAssignment, self.expert_assignments),
            (PhdExpertEvaluation, self.expert_evaluations),
            (PhdVivaSchedule, self.viva_schedules),
            (PhdDirective, self.directives),
            (PhdDirectiveMessage, self.directive_messages),
            (Notification, self.notifications),
            (AuditLog, self.audit_logs),
        ]:
            if isinstance(obj, cls):
                return store
        return []

    def add(self, obj: Any) -> None:
        now = datetime.now(timezone.utc)
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()
        table = getattr(obj, "__table__", None)
        if table is not None:
            for col in table.columns:
                if getattr(obj, col.key, None) is None:
                    if col.default is not None:
                        arg = col.default.arg
                        if callable(arg):
                            try:
                                setattr(obj, col.key, arg(None))
                            except TypeError:
                                setattr(obj, col.key, arg())
                        else:
                            setattr(obj, col.key, arg)
                    elif col.key in ("submitted_at", "assigned_at", "scheduled_at", "last_activity_at", "created_at", "updated_at"):
                        setattr(obj, col.key, now)
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        if isinstance(obj, PhdCandidate):
            obj.stage_history = []
            obj.documents = []
            for s in self.subjects:
                if s.id == obj.subject_id:
                    obj.subject = s
                    break
        elif isinstance(obj, PhdCandidateStageHistory):
            for c in self.candidates:
                if c.id == obj.candidate_id:
                    c.stage_history.append(obj)
                    break
        elif isinstance(obj, PhdCandidateDocument):
            for c in self.candidates:
                if c.id == obj.candidate_id:
                    c.documents.append(obj)
                    break
        elif isinstance(obj, PhdDirective):
            if getattr(obj, "messages", None) is None:
                obj.messages = []
        elif isinstance(obj, PhdDirectiveMessage):
            for d in self.directives:
                if d.id == obj.directive_id:
                    if obj not in d.messages:
                        d.messages.append(obj)
                    break
        target = self._list_for_obj(obj)
        if obj not in target:
            target.append(obj)
            self._pending.append((target, obj))

    def flush(self, objects=None) -> None:
        pass

    def commit(self) -> None:
        if self.fail_on_commit:
            raise RuntimeError("Simulated database commit failure")
        self._pending.clear()

    def rollback(self) -> None:
        for target, obj in reversed(self._pending):
            if obj in target:
                target.remove(obj)
            if isinstance(obj, PhdCandidateDocument):
                for c in self.candidates:
                    if c.id == obj.candidate_id and obj in c.documents:
                        c.documents.remove(obj)
            if isinstance(obj, PhdCandidateStageHistory):
                for c in self.candidates:
                    if c.id == obj.candidate_id and obj in c.stage_history:
                        c.stage_history.remove(obj)
            if isinstance(obj, PhdDirectiveMessage):
                for d in self.directives:
                    if d.id == obj.directive_id and obj in d.messages:
                        d.messages.remove(obj)
        self._pending.clear()

    def refresh(self, obj: Any) -> None:
        if hasattr(obj, "updated_at"):
            obj.updated_at = datetime.now(timezone.utc)

    def _table_map(self) -> dict[str, list[Any]]:
        return {
            "users": self.users,
            "nivaran_authorities": self.authorities,
            "nivaran_subject_clusters": self.clusters,
            "nivaran_subjects": self.subjects,
            "sama_phd_research_centres": self.centres,
            "sama_phd_supervisors": self.supervisors,
            "sama_phd_candidates": self.candidates,
            "sama_phd_candidate_stage_history": self.stage_history,
            "sama_phd_documents": self.documents,
            "sama_phd_committee_reviews": self.committee_reviews,
            "sama_phd_step1_approvals": self.dean_records,
            "sama_phd_vc_eoffice_records": self.vc_eoffice_records,
            "sama_phd_expert_assignments": self.expert_assignments,
            "sama_phd_expert_evaluations": self.expert_evaluations,
            "sama_phd_viva_schedules": self.viva_schedules,
            "sama_phd_directives": self.directives,
            "sama_phd_directive_messages": self.directive_messages,
            "notifications": self.notifications,
        }

    def _row_context(self, primary_table: str, row: Any) -> dict[str, Any]:
        ctx = {primary_table: row}
        if primary_table == "sama_phd_candidates":
            subj = next((s for s in self.subjects if s.id == row.subject_id), None)
            if subj:
                ctx["nivaran_subjects"] = subj
                cl = next((c for c in self.clusters if c.id == subj.subject_cluster_id), None)
                if cl:
                    ctx["nivaran_subject_clusters"] = cl
        elif primary_table == "nivaran_subjects":
            cl = next((c for c in self.clusters if c.id == row.subject_cluster_id), None)
            if cl:
                ctx["nivaran_subject_clusters"] = cl
                if cl.assistant_dean_id:
                    au = next((a for a in self.authorities if a.id == cl.assistant_dean_id), None)
                    if au:
                        ctx["nivaran_authorities"] = au
        elif primary_table == "nivaran_authorities":
            u = next((usr for usr in self.users if usr.id == row.vyasa_user_id), None)
            if u:
                ctx["users"] = u
        elif primary_table == "sama_phd_expert_evaluations":
            asgn = next((a for a in self.expert_assignments if a.id == row.expert_assignment_id), None)
            if asgn:
                ctx["sama_phd_expert_assignments"] = asgn
        return ctx

    def execute(self, stmt):
        col_descs = stmt.column_descriptions
        first_desc = col_descs[0] if col_descs else {}
        entity = first_desc.get("entity")
        expr = first_desc.get("expr")
        table_map = self._table_map()

        is_count = "count(" in str(expr).lower()
        is_max = getattr(expr, "name", None) == "max"
        max_col = None
        if is_max:
            clauses = list(getattr(expr, "clauses", []))
            max_col = clauses[0] if clauses else None

        table_name = None
        if entity is not None and hasattr(entity, "__tablename__"):
            table_name = entity.__tablename__
        elif max_col is not None and hasattr(max_col, "table"):
            table_name = max_col.table.name
        elif isinstance(expr, ColumnElement) and hasattr(expr, "table"):
            table_name = expr.table.name

        if table_name == "nivaran_subject_clusters" and any(
            getattr(getattr(c, "left", None), "table", None) is not None
            and getattr(getattr(c, "left", None).table, "name", None) == "nivaran_subjects"
            for c in (getattr(stmt, "_where_criteria", ()) or ())
        ):
            matched_ids = []
            for subj in self.subjects:
                cl = next((c for c in self.clusters if c.id == subj.subject_cluster_id), None)
                if not cl:
                    continue
                ctx = {"nivaran_subject_clusters": cl, "nivaran_subjects": subj}
                if all(_eval_where(cl, cond, table_map, ctx) for cond in stmt._where_criteria):
                    matched_ids.append(cl.id)
            return _FakeResult(matched_ids)

        source_rows = self._rows_for_table(table_name) if table_name else []
        where_criteria = getattr(stmt, "_where_criteria", ()) or ()
        matched = []
        for r in source_rows:
            ctx = self._row_context(table_name or "", r)
            if all(_eval_where(r, cond, table_map, ctx) for cond in where_criteria):
                matched.append(r)

        if is_count:
            return _FakeResult([len(matched)])

        if is_max and max_col is not None and hasattr(max_col, "key"):
            vals = [getattr(r, max_col.key) for r in matched if getattr(r, max_col.key) is not None]
            return _FakeResult([max(vals) if vals else None])

        if expr is not entity and hasattr(expr, "key"):
            col_key = expr.key
            vals = [getattr(r, col_key) for r in matched]
            return _FakeResult(vals)

        order_clauses = list(getattr(stmt, "_order_by_clauses", ()) or ())
        for oc in reversed(order_clauses):
            modifier = getattr(oc, "modifier", None)
            is_desc = modifier == operators.desc_op
            col_el = getattr(oc, "element", oc)
            col_key = getattr(col_el, "key", None)
            if col_key:
                matched.sort(
                    key=lambda row: (getattr(row, col_key, None) is None, getattr(row, col_key, 0)),
                    reverse=is_desc,
                )

        limit = getattr(stmt, "_limit", None)
        offset = getattr(stmt, "_offset", None) or 0
        if offset:
            matched = matched[offset:]
        if limit is not None:
            matched = matched[:limit]
        return _FakeResult(matched)

    def scalars(self, stmt):
        return self.execute(stmt).scalars()

    def scalar(self, stmt):
        return self.execute(stmt).scalar()


@pytest.fixture
def env(tmp_path: Path):
    db = _FakePhdDb()

    # Users & roles
    mgr_user = _user(email="mgr.phd@csjmu.ac.in", roles=["manager"], first_name="Manoj", last_name="Manager")
    ad1_user = _user(email="ad1@csjmu.ac.in", roles=["assistant_dean"], first_name="Asha", last_name="ClusterOne")
    ad2_user = _user(email="ad2@csjmu.ac.in", roles=["assistant_dean"], first_name="Vikram", last_name="ClusterTwo")
    ad_empty_user = _user(email="ad.empty@csjmu.ac.in", roles=["assistant_dean"], first_name="Neha", last_name="Empty")
    dean_user = _user(email="dean@csjmu.ac.in", roles=["dean"], first_name="Dr. Raj", last_name="Dean")
    vc_user = _user(email="vc@csjmu.ac.in", roles=["vice_chancellor"], first_name="Prof. VC", last_name="Head")
    sa_user = _user(email="super@csjmu.ac.in", roles=["super_admin"], first_name="Root", last_name="SuperAdmin")
    applicant_user = _user(email="student@gmail.com", roles=["applicant"], first_name="Riya", last_name="Applicant")
    assoc_user = _user(email="assoc@csjmu.ac.in", roles=["associate_dean"], first_name="Assoc", last_name="Dean")
    inactive_user = _user(email="inactive@csjmu.ac.in", roles=["manager"], is_active=False)
    inactive_auth_user = _user(email="inact_auth@csjmu.ac.in", roles=["assistant_dean"])

    db.users.extend(
        [
            mgr_user,
            ad1_user,
            ad2_user,
            ad_empty_user,
            dean_user,
            vc_user,
            sa_user,
            applicant_user,
            assoc_user,
            inactive_user,
            inactive_auth_user,
        ]
    )

    mgr_auth = _authority(mgr_user, NivaranRole.MANAGER)
    ad1_auth = _authority(ad1_user, NivaranRole.ASSISTANT_DEAN)
    ad2_auth = _authority(ad2_user, NivaranRole.ASSISTANT_DEAN)
    ad_empty_auth = _authority(ad_empty_user, NivaranRole.ASSISTANT_DEAN)
    dean_auth = _authority(dean_user, NivaranRole.DEAN)
    assoc_auth = _authority(assoc_user, NivaranRole.ASSOCIATE_DEAN)
    inactive_auth = _authority(inactive_auth_user, NivaranRole.ASSISTANT_DEAN, is_active=False)
    db.authorities.extend([mgr_auth, ad1_auth, ad2_auth, ad_empty_auth, dean_auth, assoc_auth, inactive_auth])

    # Subject Clusters & Subjects (NIVARAN canonical mapping)
    cl1 = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=1,
        name="Engineering & CS",
        assistant_dean_id=ad1_auth.id,
        is_active=True,
    )
    cl1.assistant_dean = ad1_auth

    cl2 = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=2,
        name="Life Sciences",
        assistant_dean_id=ad2_auth.id,
        is_active=True,
    )
    cl2.assistant_dean = ad2_auth

    cl_unassigned = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=3,
        name="Law & Humanities",
        assistant_dean_id=None,
        is_active=True,
    )
    cl_unassigned.assistant_dean = None

    cl_inactive_auth = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=4,
        name="Physics Inactive Dean",
        assistant_dean_id=inactive_auth.id,
        is_active=True,
    )
    cl_inactive_auth.assistant_dean = inactive_auth

    db.clusters.extend([cl1, cl2, cl_unassigned, cl_inactive_auth])

    subj_cs = Subject(id=uuid.uuid4(), subject_cluster_id=cl1.id, name="Computer Science", code="CS", is_active=True)
    subj_cs.cluster = cl1
    subj_bio = Subject(id=uuid.uuid4(), subject_cluster_id=cl2.id, name="Biotechnology", code="BIO", is_active=True)
    subj_bio.cluster = cl2
    subj_law = Subject(id=uuid.uuid4(), subject_cluster_id=cl_unassigned.id, name="Constitutional Law", code="LAW", is_active=True)
    subj_law.cluster = cl_unassigned
    subj_phy = Subject(id=uuid.uuid4(), subject_cluster_id=cl_inactive_auth.id, name="Astrophysics", code="PHY", is_active=True)
    subj_phy.cluster = cl_inactive_auth
    db.subjects.extend([subj_cs, subj_bio, subj_law, subj_phy])

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[core_get_db] = _override_db

    provider = LocalStorageProvider(base_dir=str(tmp_path))
    storage_service.set_provider(provider)

    client = TestClient(app)

    yield {
        "client": client,
        "db": db,
        "tmp_path": tmp_path,
        "users": {
            "mgr": mgr_user,
            "ad1": ad1_user,
            "ad2": ad2_user,
            "ad_empty": ad_empty_user,
            "dean": dean_user,
            "vc": vc_user,
            "sa": sa_user,
            "applicant": applicant_user,
            "assoc": assoc_user,
            "inactive": inactive_user,
            "inactive_auth": inactive_auth_user,
        },
        "subjects": {
            "cs": subj_cs,
            "bio": subj_bio,
            "law": subj_law,
            "phy": subj_phy,
        },
        "clusters": {
            "cl1": cl1,
            "cl2": cl2,
        },
    }

    app.dependency_overrides.clear()
    storage_service.reset_provider()


BASE = "/api/modules/sama-veda/phd"


def _candidate_payload(subject_id: uuid.UUID, reg_no: str = "PHD/2026/001", **extra) -> dict:
    payload = {
        "registration_number": reg_no,
        "enrollment_number": "ENR-2026-101",
        "candidate_name": "Aarav Sharma",
        "candidate_email": "aarav.sharma@csjmu.ac.in",
        "candidate_phone": "9876543210",
        "subject_id": str(subject_id),
        "research_centre_name_snapshot": "University Institute of Engineering & Technology",
        "supervisor_name_snapshot": "Prof. K. Verma",
        "supervisor_email_snapshot": "kverma@csjmu.ac.in",
        "supervisor_designation_snapshot": "Professor",
        "admission_batch": "2026-Jan",
        "research_mode": "FULL_TIME",
        "thesis_title": "Federated Learning for Rural Healthcare Analytics",
    }
    payload.update(extra)
    return payload


def test_rbac_persona_isolation_excludes_super_admin_applicants_and_inactive_accounts(env):
    c: TestClient = env["client"]
    u = env["users"]
    cs_id = env["subjects"]["cs"].id

    # Missing auth -> 401
    assert c.get(f"{BASE}/candidates").status_code == 401

    # Super Admin strictly excluded from PhD endpoints -> 403
    for method, path, body in [
        ("get", f"{BASE}/routing/subjects", None),
        ("get", f"{BASE}/candidates", None),
        ("post", f"{BASE}/candidates", _candidate_payload(cs_id)),
        ("post", f"{BASE}/research-centres", {"name": "Blocked RC", "centre_type": "UNIVERSITY_DEPARTMENT"}),
        ("get", f"{BASE}/supervisors", None),
    ]:
        resp = getattr(c, method)(path, json=body, headers=_auth_header(u["sa"])) if body else getattr(c, method)(
            path, headers=_auth_header(u["sa"])
        )
        assert resp.status_code == 403

    # Applicant, Associate Dean, Inactive Authority, and Inactive User rejected
    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["applicant"])).status_code == 403
    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["assoc"])).status_code == 403
    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["inactive_auth"])).status_code == 403
    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["inactive"])).status_code == 401

    # Dean, VC, Assistant Dean CANNOT create candidates or registries -> 403
    for actor_key in ("ad1", "dean", "vc"):
        r = c.post(
            f"{BASE}/candidates",
            json=_candidate_payload(cs_id, reg_no=f"PHD/BLOCK/{actor_key}"),
            headers=_auth_header(u[actor_key]),
        )
        assert r.status_code == 403
        r_rc = c.post(
            f"{BASE}/research-centres",
            json={"name": f"Blocked RC {actor_key}", "centre_type": "UNIVERSITY_DEPARTMENT"},
            headers=_auth_header(u[actor_key]),
        )
        assert r_rc.status_code == 403


def test_nivaran_subject_routing_and_registry_uniqueness(env):
    c: TestClient = env["client"]
    u = env["users"]
    s = env["subjects"]

    # Routing preview shows CS/Bio routable and Law/Phy unroutable
    r_route = c.get(f"{BASE}/routing/subjects", headers=_auth_header(u["mgr"]))
    assert r_route.status_code == 200
    by_name = {item["subject_name"]: item for item in r_route.json()["data"]}
    assert by_name["Computer Science"]["is_routable"] is True
    assert by_name["Biotechnology"]["is_routable"] is True
    assert by_name["Constitutional Law"]["is_routable"] is False
    assert by_name["Constitutional Law"]["routing_issue_code"] == "UNASSIGNED_CLUSTER"
    assert by_name["Astrophysics"]["is_routable"] is False
    assert by_name["Astrophysics"]["routing_issue_code"] == "INACTIVE_AUTHORITY"

    # Clarified business rule: Manager can register candidates even when cluster AD is unassigned/inactive
    # while surfacing live_routing diagnostics instead of blocking manual registration.
    r_unassigned = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["law"].id, reg_no="PHD/2026/LAW1"),
        headers=_auth_header(u["mgr"]),
    )
    assert r_unassigned.status_code == 201
    assert r_unassigned.json()["data"]["workflow_stage"] == "QC_DRAFT"
    assert r_unassigned.json()["data"]["live_routing"]["is_routable"] is False
    assert r_unassigned.json()["data"]["live_routing"]["routing_issue_code"] == "UNASSIGNED_CLUSTER"

    r_inact_auth = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["phy"].id, reg_no="PHD/2026/PHY1"),
        headers=_auth_header(u["mgr"]),
    )
    assert r_inact_auth.status_code == 201
    assert r_inact_auth.json()["data"]["live_routing"]["routing_issue_code"] == "INACTIVE_AUTHORITY"

    # Explicit strict override OPTION_A_BLOCK still blocks unroutable subjects cleanly when requested
    from app.modules.sama_veda.phd.exceptions import PhdRoutingError
    from app.modules.sama_veda.phd.services.routing_adapter import PhdRoutingAdapter

    with pytest.raises(PhdRoutingError) as exc_info:
        PhdRoutingAdapter.check_onboarding_routing(
            env["db"], s["law"].id, policy_mode="OPTION_A_BLOCK"
        )
    assert exc_info.value.code == "UNASSIGNED_CLUSTER"

    # Research Centre CRUD & normalized duplicate rejection
    r_rc = c.post(
        f"{BASE}/research-centres",
        json={"centre_code": "RC-UIET", "name": "UIET Kanpur", "centre_type": "UNIVERSITY_DEPARTMENT"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_rc.status_code == 201
    rc_id = r_rc.json()["data"]["id"]

    r_rc_dup = c.post(
        f"{BASE}/research-centres",
        json={"name": "  uiet kanpur ", "centre_type": "UNIVERSITY_DEPARTMENT"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_rc_dup.status_code == 409

    # Supervisor CRUD & employee_code uniqueness
    r_sup = c.post(
        f"{BASE}/supervisors",
        json={
            "full_name": "Dr.Meena Iyer",
            "designation": "Professor",
            "employee_or_faculty_code": "FAC-CS-01",
            "email": "meena@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc_id,
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_sup.status_code == 201
    r_sup_dup = c.post(
        f"{BASE}/supervisors",
        json={"full_name": "Dr. Duplicate", "employee_or_faculty_code": " fac-cs-01 "},
        headers=_auth_header(u["mgr"]),
    )
    assert r_sup_dup.status_code == 409


def test_candidate_creation_cluster_isolation_optimistic_locking_and_stage_guards(env):
    c: TestClient = env["client"]
    db: _FakePhdDb = env["db"]
    u = env["users"]
    s = env["subjects"]

    # Create candidate 1 in Cluster 1 (CS) and candidate 2 in Cluster 2 (BIO)
    r1 = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["cs"].id, reg_no="PHD/2026/CS01", candidate_name="Candidate CS"),
        headers=_auth_header(u["mgr"]),
    )
    assert r1.status_code == 201
    cand_cs = r1.json()["data"]
    assert cand_cs["workflow_stage"] == "QC_DRAFT"
    assert cand_cs["step1_status"] == "NOT_SUBMITTED"
    assert cand_cs["step2_status"] == "NOT_STARTED"
    assert cand_cs["case_code"].startswith("PHD-")
    assert cand_cs["version"] == 1
    assert cand_cs["live_routing"]["assistant_dean_name"] == "Asha ClusterOne"
    assert len(cand_cs["stage_history"]) == 1
    assert cand_cs["stage_history"][0]["action_name"] == "CANDIDATE_CREATED"
    assert any(a.action == "CANDIDATE_CREATED" and a.module == "SAMA_PHD" for a in db.audit_logs)

    # Duplicate normalized registration number blocked with 409
    r_dup = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["cs"].id, reg_no="  phd/2026/cs01  "),
        headers=_auth_header(u["mgr"]),
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error"]["code"] == "PHD_DUPLICATE_REGISTRATION_NUMBER"

    r2 = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["bio"].id, reg_no="PHD/2026/BIO01", candidate_name="Candidate BIO"),
        headers=_auth_header(u["mgr"]),
    )
    assert r2.status_code == 201
    cand_bio_id = r2.json()["data"]["id"]

    # Cluster scoping: ad1 sees only CS candidate; ad2 sees only BIO; ad_empty sees 0; Dean & VC see all 2
    list_ad1 = c.get(f"{BASE}/candidates", headers=_auth_header(u["ad1"])).json()["data"]
    assert list_ad1["total"] == 1
    assert list_ad1["items"][0]["id"] == cand_cs["id"]

    assert c.get(f"{BASE}/candidates/{cand_bio_id}", headers=_auth_header(u["ad1"])).status_code == 403
    assert c.get(f"{BASE}/candidates/{cand_cs['id']}", headers=_auth_header(u["ad1"])).status_code == 200
    assert c.get(f"{BASE}/candidates/{cand_bio_id}", headers=_auth_header(u["ad2"])).status_code == 200
    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["ad_empty"])).json()["data"]["total"] == 0
    assert c.get(f"{BASE}/candidates/{cand_cs['id']}", headers=_auth_header(u["ad_empty"])).status_code == 403

    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["dean"])).json()["data"]["total"] == 2
    assert c.get(f"{BASE}/candidates", headers=_auth_header(u["vc"])).json()["data"]["total"] == 2

    # N+1 prevention check: list_candidates builds snapshots from eager-loaded Subject graph
    from app.modules.sama_veda.phd.services.routing_adapter import PhdRoutingAdapter

    with patch.object(
        PhdRoutingAdapter, "resolve_subject_routing", side_effect=AssertionError("Unexpected N+1 routing query")
    ):
        list_res = c.get(f"{BASE}/candidates", headers=_auth_header(u["mgr"]))
        assert list_res.status_code == 200
        assert list_res.json()["data"]["total"] == 2

    # Optimistic locking & metadata update in QC_DRAFT: G5 contact ok without reason; G6 subject_id needs edit_reason
    r_upd = c.patch(
        f"{BASE}/candidates/{cand_cs['id']}",
        json={"expected_version": 1, "candidate_phone": "9999900000"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["data"]["version"] == 2

    # Subject update without explicit edit_reason succeeds in manual register (defaults audit reason)
    r_g6_ok = c.patch(
        f"{BASE}/candidates/{cand_cs['id']}",
        json={"expected_version": 2, "subject_id": str(s["bio"].id)},
        headers=_auth_header(u["mgr"]),
    )
    assert r_g6_ok.status_code == 200
    assert r_g6_ok.json()["data"]["version"] == 3

    # Switch back to CS for AD1 checks below
    assert (
        c.patch(
            f"{BASE}/candidates/{cand_cs['id']}",
            json={"expected_version": 3, "subject_id": str(s["cs"].id), "edit_reason": "Restore CS"},
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 200
    )

    # Stale expected_version -> 409 PHD_VERSION_CONFLICT
    r_stale = c.patch(
        f"{BASE}/candidates/{cand_cs['id']}",
        json={"expected_version": 1, "candidate_phone": "1111111111"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_stale.status_code == 409
    assert r_stale.json()["error"]["code"] == "PHD_VERSION_CONFLICT"

    # Manual tracking allows corrections across active stages (including SUBMITTED_TO_DEAN & REPORTS_PENDING)
    cand_orm = next(x for x in db.candidates if str(x.id) == cand_cs["id"])
    cand_orm.workflow_stage = "SUBMITTED_TO_DEAN"
    r_sub_ok = c.patch(
        f"{BASE}/candidates/{cand_cs['id']}",
        json={"expected_version": 4, "candidate_phone": "8888800000", "edit_reason": "Correction note"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_sub_ok.status_code == 200
    assert r_sub_ok.json()["data"]["version"] == 5

    cand_orm.workflow_stage = "REPORTS_PENDING"
    r_late_edit_ok = c.patch(
        f"{BASE}/candidates/{cand_cs['id']}",
        json={"expected_version": 5, "thesis_title": "Revised Manual Title", "edit_reason": "Typo fix"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_late_edit_ok.status_code == 200
    assert r_late_edit_ok.json()["data"]["version"] == 6

    # VC_REJECTED keeps only contact (G5) editable
    cand_orm.workflow_stage = "VC_REJECTED"
    assert (
        c.patch(
            f"{BASE}/candidates/{cand_cs['id']}",
            json={"expected_version": 6, "candidate_name": "Blocked Rename", "edit_reason": "VC_REJECTED lock"},
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 409
    )
    assert (
        c.patch(
            f"{BASE}/candidates/{cand_cs['id']}",
            json={"expected_version": 6, "candidate_phone": "7777711111"},
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 200
    )

    # Terminal CANCELLED & CLOSED stages block metadata edits
    cand_orm.workflow_stage = "CLOSED"
    assert (
        c.patch(
            f"{BASE}/candidates/{cand_cs['id']}",
            json={"expected_version": 7, "candidate_phone": "7777700000"},
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 409
    )
    cand_orm.workflow_stage = "CANCELLED"
    r_term = c.patch(
        f"{BASE}/candidates/{cand_cs['id']}",
        json={"expected_version": 7, "candidate_phone": "7777700000", "edit_reason": "Should fail"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_term.status_code == 409


def test_private_vault_versioning_magic_bytes_download_audit_and_rollback(env):
    c: TestClient = env["client"]
    db: _FakePhdDb = env["db"]
    u = env["users"]
    cs_id = env["subjects"]["cs"].id

    r_cand = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(cs_id, reg_no="PHD/2026/DOC01"),
        headers=_auth_header(u["mgr"]),
    )
    cand_id = r_cand.json()["data"]["id"]

    # Reject spoofed executable masquerading as PDF
    r_bad_magic = c.post(
        f"{BASE}/candidates/{cand_id}/documents",
        data={"category": "PLAGIARISM_REPORT", "document_group_key": "plag_rep", "title": "Bad File"},
        files={"file": ("malware.pdf", b"MZ\x90\x00not-a-pdf", "application/pdf")},
        headers=_auth_header(u["mgr"]),
    )
    assert r_bad_magic.status_code == 415

    # Dean cannot upload PLAGIARISM_REPORT (403); AD cannot upload PLAGIARISM_REPORT (403); VC & AD2 blocked
    pdf_v1 = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    assert (
        c.post(
            f"{BASE}/candidates/{cand_id}/documents",
            data={"category": "PLAGIARISM_REPORT", "document_group_key": "plag_rep", "title": "Dean Blocked"},
            files={"file": ("plag.pdf", pdf_v1, "application/pdf")},
            headers=_auth_header(u["dean"]),
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"{BASE}/candidates/{cand_id}/documents",
            data={"category": "PLAGIARISM_REPORT", "document_group_key": "plag_rep", "title": "AD1 QC Blocked"},
            files={"file": ("plag.pdf", pdf_v1, "application/pdf")},
            headers=_auth_header(u["ad1"]),
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"{BASE}/candidates/{cand_id}/documents",
            data={"category": "DIRECTIVE_ATTACHMENT", "document_group_key": "dir_att", "title": "AD2 Blocked"},
            files={"file": ("dir.pdf", pdf_v1, "application/pdf")},
            headers=_auth_header(u["ad2"]),
        ).status_code
        == 403
    )
    # Late report upload allowed for Manager record archival
    assert (
        c.post(
            f"{BASE}/candidates/{cand_id}/documents",
            data={"category": "REPLACED_EXPERT_LATE_REPORT", "document_group_key": "late_1", "title": "Late Archival"},
            files={"file": ("late.pdf", pdf_v1, "application/pdf")},
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 201
    )

    # Manager uploads v1 and v2 of PLAGIARISM_REPORT -> demotes v1 and sets v2 current
    r_v1 = c.post(
        f"{BASE}/candidates/{cand_id}/documents",
        data={"category": "PLAGIARISM_REPORT", "document_group_key": "plag_rep", "title": "Plagiarism Check v1"},
        files={"file": ("plag_v1.pdf", pdf_v1, "application/pdf")},
        headers=_auth_header(u["mgr"]),
    )
    assert r_v1.status_code == 201
    v1_data = r_v1.json()["data"]
    assert v1_data["version_number"] == 1
    assert v1_data["is_current"] is True
    assert "storage_key" not in v1_data  # Never expose internal vault storage path

    pdf_v2 = b"%PDF-1.4\n2 0 obj\n<< /V 2 >>\nendobj\n%%EOF\n"
    r_v2 = c.post(
        f"{BASE}/candidates/{cand_id}/documents",
        data={"category": "PLAGIARISM_REPORT", "document_group_key": "plag_rep", "title": "Plagiarism Check v2"},
        files={"file": ("plag_v2.pdf", pdf_v2, "application/pdf")},
        headers=_auth_header(u["mgr"]),
    )
    assert r_v2.status_code == 201
    v2_data = r_v2.json()["data"]
    assert v2_data["version_number"] == 2
    assert v2_data["is_current"] is True
    assert v2_data["replaces_document_id"] == v1_data["id"]

    # Cluster-1 Assistant Dean CAN upload DIRECTIVE_ATTACHMENT within own cluster
    r_ad_dir = c.post(
        f"{BASE}/candidates/{cand_id}/documents",
        data={"category": "DIRECTIVE_ATTACHMENT", "document_group_key": "dir_turn_1", "title": "Directive Reply"},
        files={"file": ("reply.pdf", pdf_v1, "application/pdf")},
        headers=_auth_header(u["ad1"]),
    )
    assert r_ad_dir.status_code == 201

    # Only 1 document in plag_rep group is marked is_current=True
    docs_in_list = c.get(
        f"{BASE}/candidates/{cand_id}/documents?category=PLAGIARISM_REPORT", headers=_auth_header(u["dean"])
    ).json()["data"]
    assert len(docs_in_list) == 2
    assert sum(1 for d in docs_in_list if d["is_current"]) == 1

    # Cross-cluster AD2 download blocked -> 403
    assert (
        c.get(
            f"{BASE}/candidates/{cand_id}/documents/{v2_data['id']}/download",
            headers=_auth_header(u["ad2"]),
        ).status_code
        == 403
    )

    # VC download allowed, streams exact bytes, sets security headers, and creates audit entry
    r_dl = c.get(
        f"{BASE}/candidates/{cand_id}/documents/{v2_data['id']}/download",
        headers=_auth_header(u["vc"]),
    )
    assert r_dl.status_code == 200
    assert r_dl.content == pdf_v2
    assert r_dl.headers.get("x-content-type-options") == "nosniff"
    assert "attachment" in r_dl.headers.get("content-disposition", "")
    assert any(a.action == "DOCUMENT_DOWNLOADED" and a.user_id == u["vc"].id for a in db.audit_logs)

    # Compensating physical file rollback if DB commit fails during upload
    before_files = {p for p in env["tmp_path"].rglob("*.pdf")}
    db.fail_on_commit = True
    try:
        with pytest.raises(RuntimeError):
            c.post(
                f"{BASE}/candidates/{cand_id}/documents",
                data={"category": "OTHER", "document_group_key": "rollback_test", "title": "Rollback PDF"},
                files={"file": ("orphan_check.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")},
                headers=_auth_header(u["mgr"]),
            )
    finally:
        db.fail_on_commit = False
    after_files = {p for p in env["tmp_path"].rglob("*.pdf")}
    assert after_files == before_files


def _upload_pdf(c: TestClient, cand_id: str, category: str, group_key: str, title: str, actor_user: User) -> str:
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
    res = c.post(
        f"{BASE}/candidates/{cand_id}/documents",
        data={"category": category, "document_group_key": group_key, "title": title},
        files={"file": (f"{group_key}.pdf", pdf_bytes, "application/pdf")},
        headers=_auth_header(actor_user),
    )
    assert res.status_code == 201
    return res.json()["data"]["id"]


def test_manual_timeline_committee_dean_and_vc_eoffice_tracking(env):
    c: TestClient = env["client"]
    u = env["users"]
    s = env["subjects"]

    r_cand = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["cs"].id, reg_no="PHD/2026/TML1"),
        headers=_auth_header(u["mgr"]),
    )
    assert r_cand.status_code == 201
    cand = r_cand.json()["data"]
    cand_id = cand["id"]

    # Manual stage update -> SUBMITTED_TO_DEAN
    r_stage = c.post(
        f"{BASE}/candidates/{cand_id}/timeline/events",
        json={
            "expected_version": cand["version"],
            "target_stage": "SUBMITTED_TO_DEAN",
            "activity_date": "2026-08-01",
            "reference_number": "FILE-2026-01",
            "remarks": "Dossier forwarded offline to Dean R&D office",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_stage.status_code == 200
    assert r_stage.json()["data"]["workflow_stage"] == "SUBMITTED_TO_DEAN"

    # Assistant Dean and VC cannot mutate timeline
    assert (
        c.post(
            f"{BASE}/candidates/{cand_id}/timeline/committee-reviews",
            json={
                "committee_name": "RAC CS",
                "meeting_date": "2026-08-05",
                "review_outcome": "RECOMMENDED",
                "remarks": "Unauthorized attempt",
            },
            headers=_auth_header(u["ad1"]),
        ).status_code
        == 403
    )

    # Manager logs Committee Review
    r_comm = c.post(
        f"{BASE}/candidates/{cand_id}/timeline/committee-reviews",
        json={
            "committee_name": "RAC Computer Science",
            "meeting_date": "2026-08-05",
            "committee_members_json": [{"name": "Prof. A", "role": "Chair"}],
            "review_outcome": "RECOMMENDED",
            "remarks": "Recommended for panel approval",
            "update_workflow_stage": "DEAN_APPROVED",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_comm.status_code == 201
    assert r_comm.json()["data"]["review_cycle_number"] == 1

    # Manager or Dean logs Dean Scrutiny record
    r_dean = c.post(
        f"{BASE}/candidates/{cand_id}/timeline/dean-records",
        json={
            "decision": "APPROVED",
            "activity_date": "2026-08-06",
            "decision_remarks": "Cleared physically by Dean",
            "committee_review_id": r_comm.json()["data"]["id"],
        },
        headers=_auth_header(u["dean"]),
    )
    assert r_dean.status_code == 201
    assert r_dean.json()["data"]["decision"] == "APPROVED"

    # Manager initiates VC e-Office round
    r_vc_init = c.post(
        f"{BASE}/candidates/{cand_id}/timeline/vc-eoffice",
        json={
            "eoffice_file_number": "EOFF-VC-2026-88",
            "sent_to_vc_date": "2026-08-07",
            "vc_status": "VC_EOFFICE_PENDING",
            "initiation_remarks": "Sent to Hon VC Secretariat via e-Office",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_vc_init.status_code == 201
    vc_round_id = r_vc_init.json()["data"]["id"]

    # VC_APPROVED without proof_document_id fails validation cleanly (422)
    r_vc_no_proof = c.patch(
        f"{BASE}/candidates/{cand_id}/timeline/vc-eoffice/{vc_round_id}",
        json={
            "vc_status": "VC_APPROVED",
            "vc_decision_date": "2026-08-10",
            "decision_remarks": "Approved without doc",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_vc_no_proof.status_code == 422

    # Upload VC proof & mark VC_APPROVED -> 200 + dossier moves to VC_APPROVED
    proof_id = _upload_pdf(c, cand_id, "VC_EOFFICE_PROOF", "vc_proof_r1", "VC Approval Note", u["mgr"])
    r_vc_ok = c.patch(
        f"{BASE}/candidates/{cand_id}/timeline/vc-eoffice/{vc_round_id}",
        json={
            "vc_status": "VC_APPROVED",
            "vc_decision_date": "2026-08-10",
            "decision_remarks": "Approved by Hon VC on e-Office",
            "proof_document_id": proof_id,
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_vc_ok.status_code == 200
    assert r_vc_ok.json()["data"]["vc_status"] == "VC_APPROVED"

    detail = c.get(f"{BASE}/candidates/{cand_id}", headers=_auth_header(u["vc"])).json()["data"]
    assert detail["workflow_stage"] == "VC_APPROVED"
    assert len(detail["committee_reviews"]) == 1
    assert len(detail["vc_eoffice_records"]) == 1


def test_thesis_dispatch_3_experts_replacement_reports_and_viva(env):
    c: TestClient = env["client"]
    u = env["users"]
    cs_id = env["subjects"]["cs"].id

    cand_id = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(cs_id, reg_no="PHD/2026/EXP1"),
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["id"]

    # Record thesis dispatch
    r_disp = c.post(
        f"{BASE}/candidates/{cand_id}/dispatch",
        json={
            "thesis_sent_date": "2026-09-01",
            "thesis_dispatch_reference": "SPD-POST-991",
            "thesis_dispatch_remarks": "Dispatched physically to 3 approved external examiners",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_disp.status_code == 200
    assert r_disp.json()["data"]["workflow_stage"] == "REPORTS_PENDING"

    # Assign 3 experts in slots 1, 2, 3
    for slot in (1, 2, 3):
        r_ex = c.post(
            f"{BASE}/candidates/{cand_id}/experts",
            json={
                "slot_number": slot,
                "expert_name": f"Prof. Expert {slot}",
                "expert_institution": f"IIT Campus {slot}",
                "expert_email": f"expert{slot}@iit.ac.in",
                "dispatch_date": "2026-09-02",
                "dispatch_reference": f"REF-EXP-{slot}",
            },
            headers=_auth_header(u["mgr"]),
        )
        assert r_ex.status_code == 201

    slots_now = c.get(f"{BASE}/candidates/{cand_id}", headers=_auth_header(u["mgr"])).json()["data"]["expert_slots"]
    assert len(slots_now) == 3

    # Replace slot 2 keeping prior assignment & reason in audit history (slot resets to PENDING)
    r_rep = c.post(
        f"{BASE}/candidates/{cand_id}/experts",
        json={
            "slot_number": 2,
            "expert_name": "Prof. Replacement Two",
            "expert_institution": "NIT Bhopal",
            "expert_email": "rep2@nit.ac.in",
            "dispatch_date": "2026-09-05",
            "replacement_reason": "Original expert expressed unavailability",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_rep.status_code == 201
    all_slots = r_rep.json()["data"]
    assert len(all_slots) == 4  # 3 current + 1 superseded
    current_by_slot = {s["slot_number"]: s for s in all_slots if s["is_current"]}
    old_slot2 = next(s for s in all_slots if not s["is_current"])
    assert old_slot2["evaluation"]["report_status"] == "SUPERSEDED_BY_REPLACEMENT"

    # Archive late report on replaced slot 2
    assert (
        c.patch(
            f"{BASE}/candidates/{cand_id}/experts/{old_slot2['id']}/report",
            json={
                "report_status": "SUPERSEDED_BY_REPLACEMENT",
                "late_report_received_date": "2026-09-25",
                "late_report_remarks": "Late response archived for reference only",
            },
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 200
    )

    # Mark Slot 1 and Slot 2 RECEIVED -> VIVA still blocked (needs 3/3 active RECEIVED)
    for slot_num in (1, 2):
        assert (
            c.patch(
                f"{BASE}/candidates/{cand_id}/experts/{current_by_slot[slot_num]['id']}/report",
                json={
                    "report_status": "RECEIVED",
                    "report_received_date": "2026-09-18",
                    "recommendation": "RECOMMENDED_FOR_AWARD",
                    "remarks": "Positive evaluation",
                },
                headers=_auth_header(u["mgr"]),
            ).status_code
            == 200
        )

    assert (
        c.post(
            f"{BASE}/candidates/{cand_id}/viva",
            json={
                "selected_expert_assignment_id": current_by_slot[1]["id"],
                "viva_date": "2026-10-15",
            },
            headers=_auth_header(u["mgr"]),
        ).status_code
        == 409
    )

    # Mark Slot 3 RECEIVED -> stage auto-syncs to READY_FOR_VIVA, then VIVA recording succeeds
    r_rep3 = c.patch(
        f"{BASE}/candidates/{cand_id}/experts/{current_by_slot[3]['id']}/report",
        json={
            "report_status": "RECEIVED",
            "report_received_date": "2026-09-20",
            "recommendation": "MINOR_REVISION",
            "remarks": "Minor edits before defence",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_rep3.status_code == 200
    assert (
        c.get(f"{BASE}/candidates/{cand_id}", headers=_auth_header(u["mgr"])).json()["data"]["workflow_stage"]
        == "READY_FOR_VIVA"
    )

    r_viva = c.post(
        f"{BASE}/candidates/{cand_id}/viva",
        json={
            "selected_expert_assignment_id": current_by_slot[2]["id"],
            "viva_date": "2026-10-15",
            "viva_venue_or_mode": "CSJMU Auditorium / Hybrid",
            "remarks": "External expert confirmed attendance",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_viva.status_code == 201
    viva_data = r_viva.json()["data"]
    assert viva_data["selected_expert_name_snapshot"] == "Prof. Replacement Two"
    assert viva_data["all_three_reports_verified"] is True


def test_authority_sharing_notifications_and_pendency_dashboard(env):
    c: TestClient = env["client"]
    db: _FakePhdDb = env["db"]
    u = env["users"]
    s = env["subjects"]

    cs_id = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["cs"].id, reg_no="PHD/2026/DASH1", candidate_name="CS Scholar"),
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["id"]
    bio_id = c.post(
        f"{BASE}/candidates",
        json=_candidate_payload(s["bio"].id, reg_no="PHD/2026/DASH2", candidate_name="Bio Scholar"),
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["id"]

    # Overdue pending expert on CS candidate (dispatched 25 days ago in IST)
    old_date = (date.today() - timedelta(days=25)).isoformat()
    recent_date = (date.today() - timedelta(days=5)).isoformat()
    c.post(
        f"{BASE}/candidates/{cs_id}/experts",
        json={
            "slot_number": 1,
            "expert_name": "Prof. Overdue CS",
            "expert_institution": "IIT Delhi",
            "expert_email": "overdue@iitd.ac.in",
            "dispatch_date": old_date,
        },
        headers=_auth_header(u["mgr"]),
    )
    c.post(
        f"{BASE}/candidates/{bio_id}/experts",
        json={
            "slot_number": 1,
            "expert_name": "Prof. Timely Bio",
            "expert_institution": "JNU",
            "expert_email": "timely@jnu.ac.in",
            "dispatch_date": recent_date,
        },
        headers=_auth_header(u["mgr"]),
    )

    # Dean posts instruction on CS dossier -> best-effort SAMIKSHA_PHD notification runs post-commit
    with patch("app.services.notifications.engine.engine.process_event") as mock_notify:
        r_ins = c.post(
            f"{BASE}/candidates/{cs_id}/instructions",
            json={
                "subject_title": "Verify Examiner Dispatch Proof",
                "priority": "HIGH",
                "body": "Please confirm physical courier receipt in file.",
            },
            headers=_auth_header(u["dean"]),
        )
        assert r_ins.status_code == 201
        ins_id = r_ins.json()["data"]["id"]
        assert mock_notify.call_count == 1
        assert mock_notify.call_args[0][1].source_pillar == "SAMIKSHA_PHD"
        assert mock_notify.call_args[0][1].event_type == "phd.instruction_posted"

    # Cross-cluster AD2 blocked from replying to CS instruction (403); CS AD1 reply succeeds (201)
    assert (
        c.post(
            f"{BASE}/instructions/{ins_id}/messages",
            json={"body": "Cross-cluster unauthorized"},
            headers=_auth_header(u["ad2"]),
        ).status_code
        == 403
    )
    with patch("app.services.notifications.engine.engine.process_event") as mock_reply_notify:
        r_rep = c.post(
            f"{BASE}/instructions/{ins_id}/messages",
            json={"body": "Verified receipt on CS cluster register."},
            headers=_auth_header(u["ad1"]),
        )
        assert r_rep.status_code == 201
        assert r_rep.json()["data"]["status"] == "RESPONDED"
        assert len(r_rep.json()["data"]["messages"]) == 2
        assert mock_reply_notify.call_args[0][1].event_type == "phd.instruction_responded"

    # Manager adds shared process note
    r_note = c.post(
        f"{BASE}/candidates/{cs_id}/notes",
        json={"remarks": "Spoke with expert office; report expected Friday", "activity_date": "2026-09-20"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_note.status_code == 201
    assert r_note.json()["data"]["action_name"] == "MANAGER_PROCESS_UPDATE"

    # Pendency dashboard (Manager sees both CS & Bio; AD1 sees strictly scoped CS)
    dash_mgr = c.get(f"{BASE}/dashboard/pendency?overdue_threshold_days=15", headers=_auth_header(u["mgr"])).json()["data"]
    assert dash_mgr["total_registered"] == 2
    assert dash_mgr["awaiting_expert_reports_count"] == 2
    assert dash_mgr["overdue_expert_reports_count"] == 1
    assert dash_mgr["pending_expert_evaluations"][0]["expert_name"] == "Prof. Overdue CS"
    assert dash_mgr["pending_expert_evaluations"][0]["is_overdue"] is True

    dash_ad1 = c.get(f"{BASE}/dashboard/pendency", headers=_auth_header(u["ad1"])).json()["data"]
    assert dash_ad1["total_registered"] == 1
    assert len(dash_ad1["pending_expert_evaluations"]) == 1
    assert dash_ad1["pending_expert_evaluations"][0]["candidate_name"] == "CS Scholar"


def test_supervisor_and_research_centre_directories_analytics_linking_and_privacy(env):
    c: TestClient = env["client"]
    u = env["users"]
    s = env["subjects"]

    # Create two Research Centres across distinct campuses
    r_rc1 = c.post(
        f"{BASE}/research-centres",
        json={
            "centre_code": "RC-MAIN-01",
            "name": "Department of Computer Science",
            "centre_type": "UNIVERSITY_DEPARTMENT",
            "city_or_campus": "Main Campus",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_rc1.status_code == 201
    rc1_id = r_rc1.json()["data"]["id"]
    assert r_rc1.json()["data"]["supervisor_count"] == 0

    r_rc2 = c.post(
        f"{BASE}/research-centres",
        json={
            "centre_code": "RC-AFF-02",
            "name": "DAV Post Graduate Centre",
            "centre_type": "AFFILIATED_COLLEGE_CENTRE",
            "city_or_campus": "Civil Lines Campus",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_rc2.status_code == 201
    rc2_id = r_rc2.json()["data"]["id"]

    # Validation checks: bad phone, future DOB, superannuation <= DOB
    bad_phone = c.post(
        f"{BASE}/supervisors",
        json={"full_name": "Prof. Invalid Phone", "phone": "abc-123"},
        headers=_auth_header(u["mgr"]),
    )
    assert bad_phone.status_code == 422

    bad_dob = c.post(
        f"{BASE}/supervisors",
        json={
            "full_name": "Prof. Future DOB",
            "phone": "9876543210",
            "date_of_birth": "2099-01-01",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert bad_dob.status_code == 422

    bad_order = c.post(
        f"{BASE}/supervisors",
        json={
            "full_name": "Prof. Bad Order",
            "phone": "9876543210",
            "date_of_birth": "1980-05-10",
            "date_of_superannuation": "1979-05-10",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert bad_order.status_code == 422

    # Valid Supervisor creation linked to RC1 + Campus + Subject + Dates + Contact
    r_sup = c.post(
        f"{BASE}/supervisors",
        json={
            "full_name": "Prof. Anita Roy",
            "designation": "Professor",
            "employee_or_faculty_code": "EMP-CS-404",
            "date_of_birth": "1974-06-15",
            "date_of_superannuation": "2036-06-30",
            "phone": "+91 9876543210",
            "email": "anita.roy@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "campus_or_college": "Main Campus",
            "research_centre_id": rc1_id,
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_sup.status_code == 201
    sup_data = r_sup.json()["data"]
    sup_id = sup_data["id"]
    assert sup_data["date_of_birth"] == "1974-06-15"
    assert sup_data["date_of_superannuation"] == "2036-06-30"
    assert sup_data["campus_or_college"] == "Main Campus"
    assert sup_data["research_centre_name"] == "Department of Computer Science"
    assert sup_data["subject_name"] == "Computer Science"

    # Duplicate checks: email & name+phone
    dup_email = c.post(
        f"{BASE}/supervisors",
        json={
            "full_name": "Prof. Another Name",
            "phone": "9123456789",
            "email": "ANITA.ROY@CSJMU.AC.IN",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert dup_email.status_code == 409

    dup_name_phone = c.post(
        f"{BASE}/supervisors",
        json={
            "full_name": "prof. anita roy",
            "phone": "91-98765-43210",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert dup_name_phone.status_code == 409

    # Candidate referencing Prof. Anita Roy preserves link even when supervisor changes centre
    r_cand = c.post(
        f"{BASE}/candidates",
        json={
            "registration_number": "PHD/2026/SUP-LINK-1",
            "candidate_name": "Scholar Linked",
            "candidate_email": "scholar.link@csjmu.ac.in",
            "subject_id": str(s["cs"].id),
            "research_centre_id": rc1_id,
            "supervisor_id": sup_id,
            "admission_batch": "2026",
            "research_mode": "FULL_TIME",
        },
        headers=_auth_header(u["mgr"]),
    )
    assert r_cand.status_code == 201

    # Partial update checks DOB vs superannuation order against stored DOB
    bad_patch_sup = c.patch(
        f"{BASE}/supervisors/{sup_id}",
        json={"date_of_superannuation": "1970-01-01"},
        headers=_auth_header(u["mgr"]),
    )
    assert bad_patch_sup.status_code == 422

    # Reassign supervisor to RC2 & update campus -> counts synchronize, candidate count remains 1
    r_patch = c.patch(
        f"{BASE}/supervisors/{sup_id}",
        json={"research_centre_id": rc2_id, "campus_or_college": "Civil Lines Campus"},
        headers=_auth_header(u["mgr"]),
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["data"]["research_centre_id"] == rc2_id
    assert r_patch.json()["data"]["candidate_count"] == 1

    # Verify centre profiles and zero-supervisor filter
    rc1_detail = c.get(f"{BASE}/research-centres/{rc1_id}", headers=_auth_header(u["mgr"])).json()["data"]
    assert rc1_detail["supervisor_count"] == 0
    assert rc1_detail["supervisors"] == []

    rc2_detail = c.get(f"{BASE}/research-centres/{rc2_id}", headers=_auth_header(u["mgr"])).json()["data"]
    assert rc2_detail["supervisor_count"] == 1
    assert len(rc2_detail["supervisors"]) == 1
    assert rc2_detail["supervisors"][0]["full_name"] == "Prof. Anita Roy"

    zero_list = c.get(
        f"{BASE}/research-centres?without_supervisors_only=true&active_only=false",
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["items"]
    assert [x["id"] for x in zero_list] == [rc1_id]

    # Search supervisor by subject name and filter by campus
    subj_search = c.get(
        f"{BASE}/supervisors?search=Computer&campus=Civil+Lines",
        headers=_auth_header(u["mgr"]),
    ).json()["data"]["items"]
    assert len(subj_search) == 1
    assert subj_search[0]["id"] == sup_id

    # RBAC & Privacy enforcement on profile endpoints
    assert c.get(f"{BASE}/supervisors/{sup_id}", headers=_auth_header(u["ad1"])).status_code == 200
    assert c.get(f"{BASE}/research-centres/{rc2_id}", headers=_auth_header(u["vc"])).status_code == 200
    assert c.get(f"{BASE}/supervisors/{sup_id}", headers=_auth_header(u["sa"])).status_code == 403
    assert c.get(f"{BASE}/supervisors/{sup_id}", headers=_auth_header(u["applicant"])).status_code == 403
    assert c.get(f"{BASE}/supervisors/{sup_id}").status_code in (401, 403)
    assert c.patch(
        f"{BASE}/supervisors/{sup_id}",
        json={"designation": "Dean"},
        headers=_auth_header(u["ad1"]),
    ).status_code == 403
