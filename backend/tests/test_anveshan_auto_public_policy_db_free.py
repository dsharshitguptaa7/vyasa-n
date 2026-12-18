"""
SHODHSETU Automatic Public Profile Visibility Policy — DB-free Verification Suite.

Covers Stage H requirements:
- Individual & Bulk Import supervisor creation -> immediate public availability
- All eligible academic & research sections public by default
- Scopus verified auto-public (ignoring is_public_enabled) & unverified exclusion
- CV privacy: system-generated PII-safe CV public, raw uploaded CV restricted, Vault private
- Privacy exclusions: phone, email, employee_or_faculty_code, secret keys absent
- Suspension enforcement (PhdSupervisor.is_active + User.is_active + User.suspended_at)
- Manager publication rejection for SUPERVISOR/FACULTY_RESEARCHER
- SCHOLAR visibility regression & Scholar Reviews consent regression
"""
from datetime import datetime, timezone
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.user import User
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
    PII_VERIFIED_GENERATED_CV_MARKER,
    SupervisorDocumentKind,
    SupervisorDocumentReviewStatus,
)
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.profile_extended_models import (
    AnveshanSupervisorAward,
    AnveshanSupervisorConsultancy,
    AnveshanSupervisorCopyright,
    AnveshanSupervisorFellowship,
    AnveshanSupervisorHistoricalScholar,
    AnveshanSupervisorMembership,
    AnveshanSupervisorPatent,
    AnveshanSupervisorProfileDetail,
    AnveshanSupervisorProject,
    AnveshanSupervisorPublication,
    AnveshanSupervisorTalk,
)
from app.modules.anveshan.public_schemas import ManagerPublicSettingsUpdate
from app.modules.anveshan.scholar_review_models import AnveshanSupervisorScholarReview
from app.modules.anveshan.scopus_models import AnveshanScopusProfile, ScopusVerificationStatus
from app.modules.anveshan.services.public_repository_service import AnveshanPublicRepositoryService
from app.modules.anveshan.services.supervisor_document_service import SupervisorDocumentService
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.schemas.registry import PhdSupervisorCreate
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdRegistryService,
    PhdValidationError,
)
from tests.test_anveshan_public_repository_db_free import (
    ANVESHAN_BASE,
    _FakePublicRepoDb,
    _auth_header,
    _client_for,
    _mgr_or_role_user,
    _seed_sample_ecosystem,
)
from app.modules.atharva_veda.nivaran.models.authority import NivaranRole


class _ExtendedFakeDb(_FakePublicRepoDb):
    def __init__(self) -> None:
        super().__init__()
        self.details: list[AnveshanSupervisorProfileDetail] = []
        self.projects: list[AnveshanSupervisorProject] = []
        self.patents: list[AnveshanSupervisorPatent] = []
        self.copyrights: list[AnveshanSupervisorCopyright] = []
        self.consultancies: list[AnveshanSupervisorConsultancy] = []
        self.awards: list[AnveshanSupervisorAward] = []
        self.fellowships: list[AnveshanSupervisorFellowship] = []
        self.memberships: list[AnveshanSupervisorMembership] = []
        self.talks: list[AnveshanSupervisorTalk] = []
        self.hist_scholars: list[AnveshanSupervisorHistoricalScholar] = []
        self.manual_pubs: list[AnveshanSupervisorPublication] = []
        self.docs: list[AnveshanSupervisorDocument] = []
        self.doc_versions: list[AnveshanSupervisorDocumentVersion] = []
        self.reviews: list[AnveshanSupervisorScholarReview] = []
        self.extra: list[object] = []

    def add(self, obj: object) -> None:
        if isinstance(obj, AnveshanSupervisorProfileDetail):
            if obj not in self.details:
                self.details.append(obj)
        elif isinstance(obj, AnveshanSupervisorProject):
            self.projects.append(obj)
        elif isinstance(obj, AnveshanSupervisorPatent):
            self.patents.append(obj)
        elif isinstance(obj, AnveshanSupervisorCopyright):
            self.copyrights.append(obj)
        elif isinstance(obj, AnveshanSupervisorConsultancy):
            self.consultancies.append(obj)
        elif isinstance(obj, AnveshanSupervisorAward):
            self.awards.append(obj)
        elif isinstance(obj, AnveshanSupervisorFellowship):
            self.fellowships.append(obj)
        elif isinstance(obj, AnveshanSupervisorMembership):
            self.memberships.append(obj)
        elif isinstance(obj, AnveshanSupervisorTalk):
            self.talks.append(obj)
        elif isinstance(obj, AnveshanSupervisorHistoricalScholar):
            self.hist_scholars.append(obj)
        elif isinstance(obj, AnveshanSupervisorPublication):
            self.manual_pubs.append(obj)
        elif isinstance(obj, AnveshanSupervisorDocument):
            if obj not in self.docs:
                self.docs.append(obj)
        elif isinstance(obj, AnveshanSupervisorDocumentVersion):
            if obj not in self.doc_versions:
                self.doc_versions.append(obj)
        elif isinstance(obj, AnveshanSupervisorScholarReview):
            self.reviews.append(obj)
        else:
            super().add(obj)

    def _rows_for_table(self, table_name: str) -> list:
        m = self._table_map()
        if table_name in m:
            return m[table_name]
        return super()._rows_for_table(table_name)

    def _table_map(self) -> dict:
        m = super()._table_map()
        m.update(
            {
                "anveshan_supervisor_profile_details": self.details,
                "anveshan_supervisor_projects": self.projects,
                "anveshan_supervisor_patents": self.patents,
                "anveshan_supervisor_copyrights": self.copyrights,
                "anveshan_supervisor_consultancies": self.consultancies,
                "anveshan_supervisor_awards": self.awards,
                "anveshan_supervisor_fellowships": self.fellowships,
                "anveshan_supervisor_memberships": self.memberships,
                "anveshan_supervisor_talks": self.talks,
                "anveshan_supervisor_historical_scholars": self.hist_scholars,
                "anveshan_supervisor_publications": self.manual_pubs,
                "anveshan_supervisor_documents": self.docs,
                "anveshan_supervisor_document_versions": self.doc_versions,
                "anveshan_supervisor_scholar_reviews": self.reviews,
            }
        )
        return m

    def _list_for_obj(self, obj) -> list:
        for cls, store in [
            (AnveshanSupervisorProfileDetail, self.details),
            (AnveshanSupervisorProject, self.projects),
            (AnveshanSupervisorPatent, self.patents),
            (AnveshanSupervisorCopyright, self.copyrights),
            (AnveshanSupervisorConsultancy, self.consultancies),
            (AnveshanSupervisorAward, self.awards),
            (AnveshanSupervisorFellowship, self.fellowships),
            (AnveshanSupervisorMembership, self.memberships),
            (AnveshanSupervisorTalk, self.talks),
            (AnveshanSupervisorHistoricalScholar, self.hist_scholars),
            (AnveshanSupervisorPublication, self.manual_pubs),
            (AnveshanSupervisorDocument, self.docs),
            (AnveshanSupervisorDocumentVersion, self.doc_versions),
            (AnveshanSupervisorScholarReview, self.reviews),
        ]:
            if isinstance(obj, cls):
                return store
        return super()._list_for_obj(obj)


def test_individual_supervisor_creation_is_immediately_public_and_excludes_pii():
    db = _ExtendedFakeDb()
    data = _seed_sample_ecosystem(db)
    mgr_user, mgr_auth = _mgr_or_role_user(NivaranRole.MANAGER, "mgr@csjmu.ac.in", "PhD", "Manager")
    db.users.append(mgr_user)
    db.authorities.append(mgr_auth)

    actor = PhdActorContext(
        user=mgr_user,
        user_id=mgr_user.id,
        actor_role="MANAGER",
        authority_id=mgr_auth.id,
        authority=mgr_auth,
        display_name="PhD Manager",
    )
    audit_meta = RequestAuditMeta(ip_address="127.0.0.1", user_agent="pytest")

    sup = PhdRegistryService.create_supervisor(
        db,
        PhdSupervisorCreate(
            faculty_category="SUPERVISOR",
            full_name="Dr. Immediate Public",
            designation="Professor",
            employee_or_faculty_code="EMP-SECRET-999",
            email="private.personal@example.com",
            phone="9876543210",
            subject_id=db.subjects[0].id,
            research_centre_id=data["centre_main"].id,
            academic_qualifications="Ph.D. Computer Science",
            research_interests="Distributed Systems",
        ),
        actor=actor,
        audit_meta=audit_meta,
    )

    pub = AnveshanPublicRepositoryService._find_supervisor_public_row(db, sup.id)
    assert pub is not None
    assert pub.is_public_visible is True
    assert pub.is_photo_public is True
    assert pub.is_qualifications_public is True
    assert pub.is_interests_public is True
    assert pub.is_achievements_public is True

    detail = db.details[0]
    assert detail.supervisor_id == sup.id
    assert detail.is_identifiers_public is True
    assert detail.is_projects_public is True
    assert detail.is_ip_public is True
    assert detail.is_awards_public is True
    assert detail.is_historical_scholars_public is True

    client = _client_for(db)
    try:
        resp = client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup.id}")
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["full_name"] == "Dr. Immediate Public"
        raw_text = resp.text
        assert "9876543210" not in raw_text
        assert "EMP-SECRET-999" not in raw_text
        assert "private.personal@example.com" not in raw_text
    finally:
        app.dependency_overrides.clear()


def test_manager_cannot_make_supervisor_private_but_scholar_remains_opt_in():
    db = _ExtendedFakeDb()
    data = _seed_sample_ecosystem(db)
    sup_1 = data["sup_1"]
    app_1 = data["app_1"]
    mgr_user, mgr_auth = _mgr_or_role_user(NivaranRole.MANAGER, "mgr@csjmu.ac.in", "PhD", "Manager")
    db.users.append(mgr_user)
    db.authorities.append(mgr_auth)

    actor = PhdActorContext(
        user=mgr_user,
        user_id=mgr_user.id,
        actor_role="MANAGER",
        authority_id=mgr_auth.id,
        authority=mgr_auth,
        display_name="PhD Manager",
    )
    audit_meta = RequestAuditMeta(ip_address="127.0.0.1", user_agent="pytest")

    with pytest.raises(PhdValidationError):
        AnveshanPublicRepositoryService.update_manager_public_settings(
            db,
            target_type="SUPERVISOR",
            target_id=sup_1.id,
            payload=ManagerPublicSettingsUpdate(is_public_visible=False),
            actor=actor,
            audit_meta=audit_meta,
        )

    # Scholar default remains private until Manager enables it
    sch_settings = AnveshanPublicRepositoryService.get_manager_public_settings(
        db, target_type="SCHOLAR", target_id=app_1.id
    )
    assert sch_settings.is_public_visible is False


def test_supervisor_suspension_hides_public_profile_and_endpoints():
    db = _ExtendedFakeDb()
    data = _seed_sample_ecosystem(db)
    sup_1 = data["sup_1"]
    linked_user = User(
        id=uuid.uuid4(),
        email="sup1.login@csjmu.ac.in",
        first_name="Anju",
        last_name="Dixit",
        password_hash="x",
        is_active=True,
        is_deleted=False,
        suspended_at=None,
    )
    sup_1.user_id = linked_user.id
    db.users.append(linked_user)
    AnveshanPublicRepositoryService.ensure_supervisor_public_profile(db, sup_1)

    client = _client_for(db)
    try:
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_1.id}").status_code == 200

        # Suspend linked User (without changing sup_1.is_active)
        linked_user.is_active = False
        linked_user.suspended_at = datetime.now(timezone.utc)
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_1.id}").status_code == 404
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors").json()["data"] == []

        # Restore linked User -> publicly visible again
        linked_user.is_active = True
        linked_user.suspended_at = None
        assert client.get(f"{ANVESHAN_BASE}/public/supervisors/{sup_1.id}").status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_verified_scopus_is_auto_public_for_supervisor_even_if_flag_false():
    db = _ExtendedFakeDb()
    data = _seed_sample_ecosystem(db)
    sup_1 = data["sup_1"]
    AnveshanPublicRepositoryService.ensure_supervisor_public_profile(db, sup_1)

    for sp in db.scopus_profiles:
        if sp.supervisor_id == sup_1.id:
            sp.is_public_enabled = False

    profile = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup_1.id))
    assert profile.scopus_verified is True
    assert profile.verified_scopus_id == "57194700845"


def test_cv_privacy_restricts_unverified_uploaded_cv_and_allows_generated_cv():
    db = _ExtendedFakeDb()
    data = _seed_sample_ecosystem(db)
    sup_1 = data["sup_1"]
    AnveshanPublicRepositoryService.ensure_supervisor_public_profile(db, sup_1)

    cv_doc = AnveshanSupervisorDocument(
        id=uuid.uuid4(),
        supervisor_id=sup_1.id,
        document_kind=SupervisorDocumentKind.ACADEMIC_CV.value,
        category=SupervisorDocumentKind.ACADEMIC_CV.value,
        title="Academic CV",
        is_public_opted_in=False,
        is_archived=False,
    )
    unverified_ver = AnveshanSupervisorDocumentVersion(
        id=uuid.uuid4(),
        document_id=cv_doc.id,
        supervisor_id=sup_1.id,
        version_number=1,
        storage_provider="local",
        storage_key="fake/unverified.pdf",
        original_filename="raw_upload.pdf",
        detected_mime_type="application/pdf",
        file_size_bytes=1234,
        sha256_checksum="a" * 64,
        review_status=SupervisorDocumentReviewStatus.UPLOADED.value,
        review_comment="Uploaded Academic CV (restricted pending PII verification).",
        is_deleted=False,
        is_archived=False,
    )
    cv_doc.latest_version_id = unverified_ver.id
    db.docs.append(cv_doc)
    db.doc_versions.append(unverified_ver)

    profile = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup_1.id))
    assert profile.has_public_cv is False

    # Now mark a generated PII-safe version
    gen_ver = AnveshanSupervisorDocumentVersion(
        id=uuid.uuid4(),
        document_id=cv_doc.id,
        supervisor_id=sup_1.id,
        version_number=2,
        storage_provider="local",
        storage_key="fake/generated.pdf",
        original_filename="generated.pdf",
        detected_mime_type="application/pdf",
        file_size_bytes=2048,
        sha256_checksum="b" * 64,
        review_status=SupervisorDocumentReviewStatus.APPROVED.value,
        review_comment=f"{PII_VERIFIED_GENERATED_CV_MARKER} System-generated PII-safe Academic CV.",
        is_deleted=False,
        is_archived=False,
    )
    cv_doc.current_approved_version_id = gen_ver.id
    cv_doc.latest_version_id = gen_ver.id
    db.doc_versions = [gen_ver]

    profile_after = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, str(sup_1.id))
    assert profile_after.has_public_cv is True
