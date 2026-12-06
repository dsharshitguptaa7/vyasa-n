"""
Database-free end-to-end tests for NIVARAN Manager Final Closure & E-File Compilation:
- Successful Manager closure generates a real PDF E-File and links StudentMasterRecord
- Exact SHA-256 content_hash is calculated from generated PDF bytes, persisted, audited, and independently verified
- E-File compilation failure or commit failure rolls back cleanly without leaving grievance marked CLOSED
- Retrying after failure or after completion never creates duplicate E-Files or duplicate closure records
- Authority permissions and workflow preconditions (Manager-only, RESOLVED + feedback required) are enforced
"""
from datetime import datetime, timezone
import hashlib
import operator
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
from app.core.storage import LocalStorageProvider, StorageError, StorageResult, storage_service
from app.main import app
from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.models.notification import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
    NotificationTemplate,
)
from app.models.role import Role
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.document import Document
from app.modules.atharva_veda.nivaran.models.efile import EFile, EFileDocument
from app.modules.atharva_veda.nivaran.models.enums import (
    EFileStatus,
    GrievancePriority,
    GrievanceStatus,
    HistoryActorType,
    NivaranRole,
    StudentRecordStatus,
)
from app.modules.atharva_veda.nivaran.models.grievance import (
    Grievance,
    GrievanceFeedback,
    GrievanceStatusHistory,
    StudentMasterRecord,
)
from app.modules.atharva_veda.nivaran.models.taxonomy import Category, Subject, SubjectCluster
from app.modules.atharva_veda.nivaran.services.efile_service import EFileService
from app.services.notifications.engine import engine as notification_engine


def _eval_expr(obj: Any, expr: Any) -> bool:
    if expr is None or isinstance(expr, True_):
        return True
    if isinstance(expr, False_):
        return False
    if isinstance(expr, Grouping):
        return _eval_expr(obj, expr.element)
    if isinstance(expr, BooleanClauseList):
        if expr.operator == operators.and_:
            return all(_eval_expr(obj, c) for c in expr.clauses)
        if expr.operator == operators.or_:
            return any(_eval_expr(obj, c) for c in expr.clauses)
    if isinstance(expr, BinaryExpression):
        left = expr.left
        right = expr.right
        col_name = getattr(left, "key", None) or getattr(left, "name", None)
        if col_name is None:
            return True
        actual = getattr(obj, col_name, None)
        if isinstance(right, Null):
            target = None
        elif isinstance(right, True_):
            target = True
        elif isinstance(right, False_):
            target = False
        else:
            target = getattr(right, "value", None)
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
        if expr.operator == operators.ilike_op or expr.operator == operators.like_op:
            raw = str(target or "")
            val = str(actual or "")
            if expr.operator == operators.ilike_op:
                raw = raw.lower()
                val = val.lower()
            if raw.startswith("%") and raw.endswith("%"):
                return raw.strip("%") in val
            if raw.endswith("%"):
                return val.startswith(raw.rstrip("%"))
            if raw.startswith("%"):
                return val.endswith(raw.lstrip("%"))
            return val == raw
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


class _TransactionalFakeNivaranDb:
    """
    In-memory Session with real commit / rollback / flush semantics so transaction
    boundaries, autoflush=False behavior, and rollback integrity are exercised accurately.
    """

    def __init__(self):
        self.stores: dict[type, list[Any]] = {
            User: [],
            ApplicantProfile: [],
            NivaranAuthority: [],
            SubjectCluster: [],
            Subject: [],
            Category: [],
            StudentMasterRecord: [],
            Grievance: [],
            GrievanceFeedback: [],
            GrievanceStatusHistory: [],
            Document: [],
            EFile: [],
            EFileDocument: [],
            AuditLog: [],
            Notification: [],
            NotificationDelivery: [],
            NotificationPreference: [],
            NotificationTemplate: [],
        }
        self._table_map: dict[str, type] = {
            cls.__tablename__: cls for cls in self.stores
        }
        self._unflushed: list[tuple[type, Any]] = []
        self._flushed_in_tx: list[tuple[type, Any]] = []
        self._committed_snapshots: dict[int, tuple[Any, dict[str, Any]]] = {}
        self.fail_on_commit = False

    @staticmethod
    def _column_state(obj: Any) -> dict[str, Any]:
        table = getattr(obj, "__table__", None)
        if table is None:
            return {}
        return {col.key: getattr(obj, col.key, None) for col in table.columns}

    def _snapshot_all(self) -> None:
        self._committed_snapshots.clear()
        for items in self.stores.values():
            for obj in items:
                self._committed_snapshots[id(obj)] = (obj, self._column_state(obj))

    def _apply_defaults(self, obj: Any) -> None:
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
                    elif col.key in ("created_at", "updated_at"):
                        setattr(obj, col.key, now)

    def _wire_relationships(self, obj: Any) -> None:
        if isinstance(obj, EFile):
            obj.documents = [d for d in self.stores[EFileDocument] if d.efile_id == obj.id]
            obj.grievance = next((g for g in self.stores[Grievance] if g.id == obj.grievance_id), None)
            obj.applicant = next((u for u in self.stores[User] if u.id == obj.applicant_vyasa_user_id), None)
            obj.student_record = next(
                (r for r in self.stores[StudentMasterRecord] if r.id == obj.student_record_id),
                None,
            )
            obj.sealed_by = next(
                (a for a in self.stores[NivaranAuthority] if a.id == obj.sealed_by_authority_id),
                None,
            )
        elif isinstance(obj, EFileDocument):
            obj.document = next((d for d in self.stores[Document] if d.id == obj.document_id), None)
            ef = next((e for e in self.stores[EFile] if e.id == obj.efile_id), None)
            if ef is not None and obj not in ef.documents:
                ef.documents.append(obj)
        elif isinstance(obj, Grievance):
            obj.applicant = next((u for u in self.stores[User] if u.id == obj.applicant_vyasa_user_id), None)
            obj.subject = next((s for s in self.stores[Subject] if s.id == obj.subject_id), None)
            obj.category = next((c for c in self.stores[Category] if c.id == obj.category_id), None)

    def add(self, obj: Any) -> None:
        self._apply_defaults(obj)
        self._wire_relationships(obj)
        self._unflushed.append((type(obj), obj))

    def flush(self) -> None:
        while self._unflushed:
            cls, obj = self._unflushed.pop(0)
            store = self.stores[cls]
            if obj not in store:
                store.append(obj)
                self._flushed_in_tx.append((cls, obj))
            self._wire_relationships(obj)
        for ef in self.stores[EFile]:
            self._wire_relationships(ef)

    def commit(self) -> None:
        self.flush()
        if self.fail_on_commit:
            raise RuntimeError("Simulated database commit failure")
        self._flushed_in_tx.clear()
        self._snapshot_all()

    def rollback(self) -> None:
        self._unflushed.clear()
        for cls, obj in self._flushed_in_tx:
            store = self.stores[cls]
            if obj in store:
                store.remove(obj)
        self._flushed_in_tx.clear()
        # Restore committed attribute state on any modified committed objects
        for obj, state in self._committed_snapshots.values():
            for k, v in state.items():
                setattr(obj, k, v)
            self._wire_relationships(obj)

    def refresh(self, obj: Any) -> None:
        self._wire_relationships(obj)

    def get(self, model: type, ident: Any) -> Any:
        for obj in self.stores.get(model, []):
            if getattr(obj, "id", None) == ident:
                return obj
        return None

    def _run_select(self, stmt: Any) -> list[Any]:
        col_desc = stmt.column_descriptions[0]
        entity = col_desc.get("entity")
        expr = col_desc.get("expr")
        if entity is not None:
            table_name = entity.__tablename__
        else:
            table_name = stmt.froms[0].name
        model = self._table_map.get(table_name)
        rows = list(self.stores.get(model, [])) if model else []

        for criterion in getattr(stmt, "_where_criteria", ()):
            rows = [r for r in rows if _eval_expr(r, criterion)]

        if getattr(stmt, "_order_by_clauses", None):
            for ob in reversed(stmt._order_by_clauses):
                col = getattr(ob, "element", ob)
                key = getattr(col, "key", None) or getattr(col, "name", None)
                is_desc = getattr(getattr(ob, "modifier", None), "__name__", "") == "desc_op"
                if key:
                    rows.sort(key=lambda r: (getattr(r, key, None) is None, getattr(r, key, None)), reverse=is_desc)

        if expr is not None and entity is None:
            # Column-level select such as select(EFile.e_file_number) or select(EFile.id) or count()
            expr_str = str(expr)
            if "count(" in expr_str.lower():
                return [len(rows)]
            col_key = getattr(expr, "key", None) or getattr(expr, "name", None)
            if col_key:
                return [getattr(r, col_key, None) for r in rows]

        return rows

    def execute(self, stmt: Any) -> _FakeResult:
        return _FakeResult(self._run_select(stmt))

    def scalar(self, stmt: Any) -> Any:
        rows = self._run_select(stmt)
        return rows[0] if rows else None

    def scalars(self, stmt: Any) -> _FakeResult:
        return _FakeResult(self._run_select(stmt))


def _make_role(name: str) -> Role:
    return Role(id=uuid.uuid4(), name=name, is_system=True)


def _make_user(
    *,
    email: str,
    first_name: str,
    last_name: str,
    role_name: str,
) -> User:
    now = datetime.now(timezone.utc)
    u = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password("SecurePass123!"),
        first_name=first_name,
        last_name=last_name,
        phone="9876543210",
        is_active=True,
        is_verified=True,
        is_deleted=False,
        token_version=1,
        created_at=now,
        updated_at=now,
    )
    u.roles = [_make_role(role_name)]
    return u


def _build_fixture_env():
    db = _TransactionalFakeNivaranDb()
    now = datetime.now(timezone.utc)

    # Taxonomy
    cluster = SubjectCluster(
        id=uuid.uuid4(),
        cluster_number=1,
        name="Engineering & Sciences",
        is_active=True,
    )
    subject = Subject(
        id=uuid.uuid4(),
        name="Computer Science",
        subject_cluster_id=cluster.id,
        is_active=True,
    )
    category = Category(
        id=uuid.uuid4(),
        name="Fellowship / Stipend",
        is_active=True,
    )

    # Users & Authorities
    applicant = _make_user(
        email="scholar@csjmu.ac.in",
        first_name="Aarav",
        last_name="Verma",
        role_name="applicant",
    )
    profile = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=applicant.id,
        phd_registration_number="PHD-2026-042",
        department="Computer Science",
        subject_id=subject.id,
        subject_name=subject.name,
    )
    applicant.applicant_profile = profile

    manager_user = _make_user(
        email="rdmmanager@csjmu.ac.in",
        first_name="Priya",
        last_name="Manager",
        role_name="authority",
    )
    manager_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=manager_user.id,
        role=NivaranRole.MANAGER,
        designation="Case Manager",
        department="R&D Cell",
        email_snapshot=manager_user.email,
        is_active=True,
    )
    manager_auth.user = manager_user

    asst_user = _make_user(
        email="assistantdean1@csjmu.ac.in",
        first_name="Rohan",
        last_name="Sharma",
        role_name="authority",
    )
    asst_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=asst_user.id,
        role=NivaranRole.ASSISTANT_DEAN,
        designation="Assistant Dean",
        department="Engineering",
        email_snapshot=asst_user.email,
        is_active=True,
    )
    asst_auth.user = asst_user

    assoc_user = _make_user(
        email="associatedean1@csjmu.ac.in",
        first_name="Meera",
        last_name="Singh",
        role_name="authority",
    )
    assoc_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=assoc_user.id,
        role=NivaranRole.ASSOCIATE_DEAN,
        designation="Associate Dean",
        department="Grievance Cell",
        email_snapshot=assoc_user.email,
        is_active=True,
    )
    assoc_auth.user = assoc_user

    dean_user = _make_user(
        email="research@csjmu.ac.in",
        first_name="Vikram",
        last_name="Dean",
        role_name="authority",
    )
    dean_auth = NivaranAuthority(
        id=uuid.uuid4(),
        vyasa_user_id=dean_user.id,
        role=NivaranRole.DEAN,
        designation="Dean",
        department="Office of the Dean",
        email_snapshot=dean_user.email,
        is_active=True,
    )
    dean_auth.user = dean_user

    # Grievance in RESOLVED state with feedback and attached evidence document
    grievance = Grievance(
        id=uuid.uuid4(),
        grievance_id="GRV-2026-0099",
        title="PhD Fellowship Stipend Delay",
        description="Current semester stipend pending reconciliation with finance.",
        applicant_vyasa_user_id=applicant.id,
        subject_id=subject.id,
        category_id=category.id,
        status=GrievanceStatus.RESOLVED,
        priority=GrievancePriority.HIGH,
        resolved_by_authority_id=asst_auth.id,
        resolved_at=now,
        resolution_summary="Finance cell cleared stipend disbursement.",
        created_at=now,
        updated_at=now,
    )
    grievance.applicant = applicant
    grievance.subject = subject
    grievance.category = category
    grievance.resolved_by = asst_auth

    feedback = GrievanceFeedback(
        id=uuid.uuid4(),
        grievance_id=grievance.id,
        rating=5,
        timeliness_rating=5,
        fairness_rating=5,
        feedback_text="Promptly resolved.",
        created_at=now,
    )

    doc_bytes = b"%PDF-1.4\n%Evidence\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
    doc = Document(
        id=uuid.uuid4(),
        grievance_id=grievance.id,
        uploaded_by_vyasa_user_id=applicant.id,
        file_name="stipend_receipt.pdf",
        file_path="nivaran/grievances/stipend_receipt.pdf",
        storage_key="nivaran/grievances/stipend_receipt.pdf",
        mime_type="application/pdf",
        file_size=len(doc_bytes),
        content_hash=hashlib.sha256(doc_bytes).hexdigest(),
        created_at=now,
    )

    initial_hist = GrievanceStatusHistory(
        id=uuid.uuid4(),
        grievance_id=grievance.id,
        from_status=None,
        to_status=GrievanceStatus.SUBMITTED.value,
        actor_type=HistoryActorType.USER,
        remarks="Submitted by scholar",
        created_at=now,
    )

    for entity in [
        cluster,
        subject,
        category,
        applicant,
        profile,
        manager_user,
        manager_auth,
        asst_user,
        asst_auth,
        assoc_user,
        assoc_auth,
        dean_user,
        dean_auth,
        grievance,
        feedback,
        doc,
        initial_hist,
    ]:
        db.add(entity)
    db.commit()

    return {
        "db": db,
        "grievance": grievance,
        "feedback": feedback,
        "doc": doc,
        "applicant": applicant,
        "applicant_token": create_access_token({"sub": str(applicant.id)}),
        "manager_user": manager_user,
        "manager_auth": manager_auth,
        "manager_token": create_access_token({"sub": str(manager_user.id)}),
        "asst_token": create_access_token({"sub": str(asst_user.id)}),
        "assoc_token": create_access_token({"sub": str(assoc_user.id)}),
        "dean_token": create_access_token({"sub": str(dean_user.id)}),
    }


@pytest.fixture
def closure_env(tmp_path):
    env = _build_fixture_env()
    db = env["db"]

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[core_get_db] = override_get_db
    storage_service.set_provider(LocalStorageProvider(base_dir=tmp_path))

    try:
        env["client"] = TestClient(app, raise_server_exceptions=False)
        env["storage_dir"] = tmp_path
        yield env
    finally:
        storage_service.reset_provider()
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(core_get_db, None)


def test_successful_manager_closure_generates_efile_and_verifiable_hash(closure_env):
    """
    1. Successful Manager closure generates an E-File PDF dossier.
    2. Exact SHA-256 content_hash is calculated from generated bytes, persisted on EFile & AuditLog,
       and independently verified against stored bytes and /e-files/{id}/verify.
    """
    client: TestClient = closure_env["client"]
    db: _TransactionalFakeNivaranDb = closure_env["db"]
    grievance: Grievance = closure_env["grievance"]
    mgr_headers = {"Authorization": f"Bearer {closure_env['manager_token']}"}

    res = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
        json={"closure_notes": "Disbursement confirmed and dossier sealed."},
        headers=mgr_headers,
    )

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["success"] is True
    data = body["data"]
    assert data["status"] == "CLOSED"
    assert data["e_file_number"].startswith("NVR/EF/")
    assert len(data["content_hash"]) == 64

    # DB state assertions
    assert grievance.status == GrievanceStatus.CLOSED
    assert grievance.closed_at is not None
    assert grievance.closed_by_authority_id == closure_env["manager_auth"].id
    assert grievance.student_record_id is not None

    assert len(db.stores[EFile]) == 1
    efile = db.stores[EFile][0]
    assert efile.status == EFileStatus.FINALIZED
    assert efile.is_sealed is True
    assert efile.grievance_id == grievance.id
    assert efile.content_hash == data["content_hash"]

    # Independently hash the stored PDF bytes
    pdf_bytes = storage_service.get_file_bytes(efile.file_path)
    assert pdf_bytes.startswith(b"%PDF")
    expected_hash = hashlib.sha256(pdf_bytes).hexdigest()
    assert efile.content_hash == expected_hash

    # Audit log contains matching content_hash
    efile_audits = [a for a in db.stores[AuditLog] if a.action == "EFILE_GENERATED"]
    closure_audits = [a for a in db.stores[AuditLog] if a.action == "CLOSURE_FINALIZED"]
    assert len(efile_audits) == 1
    assert len(closure_audits) == 1
    assert efile_audits[0].details["content_hash"] == expected_hash

    # Evidence snapshot persisted
    assert len(db.stores[EFileDocument]) == 1
    assert db.stores[EFileDocument][0].document_sha256_snapshot == closure_env["doc"].content_hash

    # Status history includes RESOLVED -> CLOSED
    closed_hist = [h for h in db.stores[GrievanceStatusHistory] if h.to_status == "CLOSED"]
    assert len(closed_hist) == 1
    assert closed_hist[0].from_status == "RESOLVED"

    # Independent endpoint verification
    verify_res = client.get(f"/api/modules/atharva-veda/nivaran/e-files/{efile.id}/verify")
    assert verify_res.status_code == 200, verify_res.text
    vdata = verify_res.json()["data"]
    assert vdata["is_valid"] is True
    assert vdata["is_sealed"] is True
    assert vdata["calculated_hash"] == expected_hash
    assert vdata["stored_hash"] == expected_hash


def test_compilation_failure_rolls_back_and_does_not_mark_grievance_closed(closure_env):
    """
    Compilation failure (PDF generation failure or storage hash mismatch) MUST roll back
    the entire transaction so the grievance remains RESOLVED with zero closure/E-File artifacts.
    """
    client: TestClient = closure_env["client"]
    db: _TransactionalFakeNivaranDb = closure_env["db"]
    grievance: Grievance = closure_env["grievance"]
    mgr_headers = {"Authorization": f"Bearer {closure_env['manager_token']}"}

    with patch(
        "app.modules.atharva_veda.nivaran.services.efile_service.create_efile_pdf",
        side_effect=RuntimeError("Simulated PDF engine failure"),
    ):
        res = client.post(
            f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
            json={"closure_notes": "Should roll back"},
            headers=mgr_headers,
        )

    assert res.status_code == 500
    assert grievance.status == GrievanceStatus.RESOLVED
    assert grievance.closed_at is None
    assert grievance.closed_by_authority_id is None
    assert grievance.student_record_id is None
    assert len(db.stores[EFile]) == 0
    assert len(db.stores[EFileDocument]) == 0
    assert len(db.stores[StudentMasterRecord]) == 0
    assert [h for h in db.stores[GrievanceStatusHistory] if h.to_status == "CLOSED"] == []
    assert [a for a in db.stores[AuditLog] if a.action in ("CLOSURE_FINALIZED", "EFILE_GENERATED")] == []
    assert len(db.stores[Notification]) == 0


def test_storage_hash_mismatch_fails_closed_and_rolls_back(closure_env):
    """
    If storage returns a checksum inconsistent with the compiled PDF bytes, E-File compilation
    deletes the stored artifact, fails closed, and rolls back grievance status to RESOLVED.
    """
    client: TestClient = closure_env["client"]
    db: _TransactionalFakeNivaranDb = closure_env["db"]
    grievance: Grievance = closure_env["grievance"]
    mgr_headers = {"Authorization": f"Bearer {closure_env['manager_token']}"}

    bad_res = StorageResult(
        storage_key="nivaran/efiles/2026/corrupt.pdf",
        original_filename="corrupt.pdf",
        stored_filename="corrupt.pdf",
        sha256_checksum="0" * 64,
        file_size_bytes=123,
        mime_type="application/pdf",
    )

    with patch.object(storage_service, "save_file", return_value=bad_res), \
         patch.object(storage_service, "delete_file", return_value=True) as mock_del:
        res = client.post(
            f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
            json={"closure_notes": "Checksum mismatch test"},
            headers=mgr_headers,
        )

    assert res.status_code == 500
    mock_del.assert_called_once_with("nivaran/efiles/2026/corrupt.pdf")
    assert grievance.status == GrievanceStatus.RESOLVED
    assert len(db.stores[EFile]) == 0


def test_commit_failure_rolls_back_and_cleans_up_orphaned_storage_file(closure_env):
    """
    If db.commit() fails after E-File PDF persistence, transaction rolls back cleanly,
    grievance stays RESOLVED, and compensating cleanup removes the orphaned PDF file.
    """
    client: TestClient = closure_env["client"]
    db: _TransactionalFakeNivaranDb = closure_env["db"]
    grievance: Grievance = closure_env["grievance"]
    mgr_headers = {"Authorization": f"Bearer {closure_env['manager_token']}"}

    db.fail_on_commit = True
    res = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
        json={"closure_notes": "Commit failure test"},
        headers=mgr_headers,
    )
    db.fail_on_commit = False

    assert res.status_code == 500
    assert grievance.status == GrievanceStatus.RESOLVED
    assert grievance.closed_at is None
    assert len(db.stores[EFile]) == 0
    assert len(db.stores[Notification]) == 0
    # Compensating delete must have removed any PDF written under storage_dir/nivaran/efiles
    pdf_files = list(closure_env["storage_dir"].rglob("*.pdf"))
    assert pdf_files == []


def test_retry_after_failure_and_retry_after_success_create_no_duplicates(closure_env):
    """
    1. Retrying closure after a transient E-File compilation failure succeeds cleanly with 1 E-File.
    2. Retrying closure after success returns 409 Conflict with zero duplicate E-Files or closure logs.
    3. Direct duplicate calls to EFileService.generate_efile_dossier are idempotent.
    """
    client: TestClient = closure_env["client"]
    db: _TransactionalFakeNivaranDb = closure_env["db"]
    grievance: Grievance = closure_env["grievance"]
    mgr_headers = {"Authorization": f"Bearer {closure_env['manager_token']}"}

    # Step 1: Transient failure
    with patch(
        "app.modules.atharva_veda.nivaran.services.efile_service.create_efile_pdf",
        side_effect=RuntimeError("Transient failure"),
    ):
        fail_res = client.post(
            f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
            json={"closure_notes": "First attempt"},
            headers=mgr_headers,
        )
    assert fail_res.status_code == 500
    assert grievance.status == GrievanceStatus.RESOLVED
    assert len(db.stores[EFile]) == 0

    # Step 2: Retry succeeds
    ok_res = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
        json={"closure_notes": "Retry attempt"},
        headers=mgr_headers,
    )
    assert ok_res.status_code == 200, ok_res.text
    assert grievance.status == GrievanceStatus.CLOSED
    assert len(db.stores[EFile]) == 1

    # Step 3: Duplicate closure attempt rejected with 409
    dup_res = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
        json={"closure_notes": "Duplicate attempt"},
        headers=mgr_headers,
    )
    assert dup_res.status_code == 409
    assert len(db.stores[EFile]) == 1
    assert len([h for h in db.stores[GrievanceStatusHistory] if h.to_status == "CLOSED"]) == 1
    assert len([a for a in db.stores[AuditLog] if a.action == "CLOSURE_FINALIZED"]) == 1
    assert len([a for a in db.stores[AuditLog] if a.action == "EFILE_GENERATED"]) == 1

    # Step 4: Direct EFileService idempotency check
    existing_efile = db.stores[EFile][0]
    returned_efile = EFileService.generate_efile_dossier(
        db=db,
        grievance=grievance,
        sealed_by_authority=closure_env["manager_auth"],
        closure_remarks="Idempotent check",
    )
    assert returned_efile.id == existing_efile.id
    assert len(db.stores[EFile]) == 1


def test_closure_authority_permissions_and_preconditions(closure_env):
    """
    Regression test for RBAC and workflow preconditions on finalize-closure:
    - Non-managers (Applicant, Assistant Dean, Associate Dean, Dean) receive 403 Forbidden.
    - Unresolved grievance receives 400 Bad Request.
    - Missing applicant feedback receives 400 Bad Request.
    - Missing grievance receives 404 Not Found.
    """
    client: TestClient = closure_env["client"]
    db: _TransactionalFakeNivaranDb = closure_env["db"]
    grievance: Grievance = closure_env["grievance"]

    for role_token_key in ("applicant_token", "asst_token", "assoc_token", "dean_token"):
        res = client.post(
            f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
            json={"closure_notes": "Unauthorized attempt"},
            headers={"Authorization": f"Bearer {closure_env[role_token_key]}"},
        )
        assert res.status_code == 403, f"{role_token_key} unexpectedly returned {res.status_code}"

    mgr_headers = {"Authorization": f"Bearer {closure_env['manager_token']}"}

    # Missing feedback precondition -> 400
    saved_feedback = db.stores[GrievanceFeedback].pop()
    res_no_fb = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
        json={"closure_notes": "No feedback"},
        headers=mgr_headers,
    )
    assert res_no_fb.status_code == 400
    assert grievance.status == GrievanceStatus.RESOLVED
    db.stores[GrievanceFeedback].append(saved_feedback)

    # Non-RESOLVED status precondition -> 400
    grievance.status = GrievanceStatus.SUBMITTED
    db.commit()
    res_bad_status = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{grievance.id}/finalize-closure",
        json={"closure_notes": "Not resolved"},
        headers=mgr_headers,
    )
    assert res_bad_status.status_code == 400
    grievance.status = GrievanceStatus.RESOLVED
    db.commit()

    # Unknown grievance -> 404
    res_404 = client.post(
        f"/api/modules/atharva-veda/nivaran/manager/grievances/{uuid.uuid4()}/finalize-closure",
        json={"closure_notes": "Missing"},
        headers=mgr_headers,
    )
    assert res_404.status_code == 404
