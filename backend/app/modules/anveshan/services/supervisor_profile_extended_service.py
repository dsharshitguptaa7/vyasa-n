"""
Service layer for the 9-Section Supervisor Academic & Research Profile Editor.

Every operation is strictly scoped to the verified limited-purpose editing session
(`SupervisorProfileKeyService.authenticate_edit_session`) and enforces:
- Supervisor ownership (`supervisor_id == verified_sup.id`) on all reads/writes/deletes.
- Reuse of Phase 2 `SupervisorDocumentService` for Photo (5MB JPEG/PNG/WebP, EXIF stripped)
  and Academic CV (10MB PDF, private storage, triple-gate public visibility preserved).
- Publication deduplication against verified Scopus & manual publications.
- Read-only preservation of institutional HR identity (`full_name`, `employee_or_faculty_code`,
  `designation`, `email`, `phone`), verified Scopus status, and canonical PhD scholars.
"""
from datetime import date, datetime, timezone
import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar
import uuid

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.storage import storage_service
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
    SupervisorDocumentKind,
    SupervisorDocumentReviewStatus,
)
from app.modules.anveshan.models import AnveshanPublicProfile, AnveshanScholarSupervision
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
from app.modules.anveshan.profile_extended_schemas import (
    AdministrativeRoleItem,
    CompletionStatusLit,
    EditorAchievementsUpdate,
    EditorBasicProfileUpdate,
    EditorCanonicalScholarSearchItemOut,
    EditorIdentifiersUpdate,
    EditorOptionItemOut,
    EditorResearchAreasUpdate,
    EducationalQualificationItem,
    ScholarStatusGroupLit,
    SupervisorAwardIn,
    SupervisorAwardOut,
    SupervisorConsultancyIn,
    SupervisorConsultancyOut,
    SupervisorCopyrightIn,
    SupervisorCopyrightOut,
    SupervisorFellowshipIn,
    SupervisorFellowshipOut,
    SupervisorFullEditorWorkspaceOut,
    SupervisorHistoricalScholarIn,
    SupervisorMembershipIn,
    SupervisorMembershipOut,
    SupervisorPatentIn,
    SupervisorPatentOut,
    SupervisorProjectIn,
    SupervisorProjectOut,
    SupervisorPublicationIn,
    SupervisorPublicationOut,
    SupervisorScholarCompletionUpdateIn,
    SupervisorScholarItemOut,
    SupervisorScholarLinkIn,
    SupervisorTalkOut,
    TeachingExperienceItem,
    build_vidwan_url,
    extract_youtube_video_id,
)
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.anveshan.services.supervisor_document_service import (
    PDF_MAX_BYTES,
    PHOTO_MAX_BYTES,
    SupervisorDocumentService,
    _safe_delete_storage_key,
    validate_and_reencode_photo,
    validate_pdf_structure,
)
from app.modules.anveshan.services.supervisor_profile_key_service import (
    SupervisorProfileKeyService,
    _audit_profile_key_event,
)
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.dependencies import RequestAuditMeta
from app.modules.sama_veda.phd.exceptions import (
    PhdConflictError,
    PhdNotFoundError,
    PhdValidationError,
)
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.models.applicant_profile import ApplicantProfile
from app.models.user import User

TModel = TypeVar("TModel")


def normalize_doi(raw_doi: Optional[str]) -> Optional[str]:
    if not raw_doi:
        return None
    cleaned = raw_doi.strip().lower()
    cleaned = re.sub(r"^https?://(dx\.)?doi\.org/", "", cleaned)
    return cleaned.strip() or None


def normalize_title(raw_title: Optional[str]) -> str:
    if not raw_title:
        return ""
    return re.sub(r"\s+", " ", raw_title.strip().lower())


def _map_scholar_status_group(status_val: Optional[str]) -> ScholarStatusGroupLit:
    norm = (status_val or "").strip().upper()
    if norm in ("AWARDED", "COMPLETED", "COMPLETE", "DEGREE_AWARDED"):
        return "DEGREE_AWARDED"
    if norm in ("THESIS_SUBMITTED",):
        return "THESIS_SUBMITTED"
    return "CURRENTLY_ENROLLED"


def _map_completion_status(
    status_val: Optional[str], override_val: Optional[str] = None
) -> CompletionStatusLit:
    if override_val in ("ONGOING", "COMPLETE"):
        return override_val  # type: ignore[return-value]
    norm = (status_val or "").strip().upper()
    if norm in ("AWARDED", "COMPLETED", "COMPLETE", "DEGREE_AWARDED"):
        return "COMPLETE"
    return "ONGOING"


def _sort_qualifications(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(items, key=lambda x: int(x.get("passing_year") or 0), reverse=True)


def _sort_experiences(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(
        items,
        key=lambda x: (
            1 if x.get("is_current") else 0,
            int(x.get("end_year") or 9999) if x.get("is_current") else int(x.get("end_year") or x.get("start_year") or 0),
            int(x.get("start_year") or 0),
        ),
        reverse=True,
    )


class SupervisorProfileExtendedService:
    """Comprehensive 9-section academic & research profile editor service."""

    @staticmethod
    def _ensure_supervisor_self_published(
        db: Session, sup: PhdSupervisor
    ) -> tuple[AnveshanPublicProfile, AnveshanSupervisorProfileDetail]:
        pub, _ = AnveshanPublicRepositoryService._get_or_create_public_row(
            db, target_type=(sup.faculty_category or "SUPERVISOR"), target_id=sup.id
        )
        pub.is_public_visible = True
        pub.is_qualifications_public = True
        pub.is_interests_public = True
        pub.is_achievements_public = True
        detail = SupervisorProfileExtendedService._get_or_create_detail(db, sup.id)
        detail.is_identifiers_public = True
        detail.is_projects_public = True
        detail.is_ip_public = True
        detail.is_awards_public = True
        detail.is_historical_scholars_public = True
        return pub, detail

    @staticmethod
    def _get_or_create_detail(
        db: Session, supervisor_id: uuid.UUID
    ) -> AnveshanSupervisorProfileDetail:
        row = db.scalar(
            select(AnveshanSupervisorProfileDetail).where(
                AnveshanSupervisorProfileDetail.supervisor_id == supervisor_id
            )
        )
        if not row:
            row = AnveshanSupervisorProfileDetail(supervisor_id=supervisor_id)
            db.add(row)
            db.flush()
        return row

    @staticmethod
    def _get_owned_record(
        db: Session,
        model_cls: Type[TModel],
        record_id: uuid.UUID,
        supervisor_id: uuid.UUID,
        label: str,
    ) -> TModel:
        row = db.scalar(
            select(model_cls).where(
                model_cls.id == record_id,  # type: ignore[attr-defined]
                model_cls.supervisor_id == supervisor_id,  # type: ignore[attr-defined]
            )
        )
        if not row:
            raise PhdNotFoundError(f"{label} record not found.")
        return row

    @classmethod
    def _collect_publications(
        cls, db: Session, sup: PhdSupervisor
    ) -> List[SupervisorPublicationOut]:
        items: List[SupervisorPublicationOut] = []
        seen_dois = set()
        seen_titles = set()

        sc_prof = db.scalar(
            select(AnveshanScopusProfile).where(
                AnveshanScopusProfile.supervisor_id == sup.id
            )
        )
        if sc_prof:
            links = db.scalars(
                select(AnveshanScopusPublicationLink).where(
                    AnveshanScopusPublicationLink.scopus_profile_id == sc_prof.id,
                    AnveshanScopusPublicationLink.is_active.is_(True),
                )
            ).all()
            pub_ids = {lk.publication_id for lk in links}
            if pub_ids:
                sc_pubs = db.scalars(
                    select(AnveshanScopusPublication).where(
                        AnveshanScopusPublication.id.in_(pub_ids)
                    )
                ).all()
                for sp in sc_pubs:
                    ndoi = normalize_doi(sp.doi)
                    ntitle = normalize_title(sp.title)
                    if ndoi:
                        seen_dois.add(ndoi)
                    if ntitle:
                        seen_titles.add(ntitle)
                    authors_str = None
                    if isinstance(sp.co_authors_json, list):
                        names = [
                            str(a.get("authname") or "").strip()
                            for a in sp.co_authors_json
                            if isinstance(a, dict) and a.get("authname")
                        ]
                        authors_str = ", ".join(names) if names else None
                    items.append(
                        SupervisorPublicationOut(
                            id=f"scopus:{sp.id}",
                            source="SCOPUS",
                            is_verified=True,
                            is_editable=False,
                            publication_type=sp.document_type or "JOURNAL",
                            title=sp.title,
                            authors=authors_str,
                            venue_name=sp.source_title,
                            publication_year=sp.publication_year,
                            doi=sp.doi,
                            indexing="SCOPUS",
                            issn_isbn=sp.issn,
                            publication_url=sp.scopus_link_url,
                            cited_by_count=sp.cited_by_count,
                        )
                    )

        manual_pubs = db.scalars(
            select(AnveshanSupervisorPublication)
            .where(AnveshanSupervisorPublication.supervisor_id == sup.id)
            .order_by(
                AnveshanSupervisorPublication.publication_year.desc(),
                AnveshanSupervisorPublication.created_at.desc(),
            )
        ).all()
        for mp in manual_pubs:
            ndoi = normalize_doi(mp.doi)
            ntitle = normalize_title(mp.title)
            if (ndoi and ndoi in seen_dois) or (ntitle and ntitle in seen_titles):
                continue
            items.append(
                SupervisorPublicationOut(
                    id=str(mp.id),
                    source="MANUAL",
                    is_verified=False,
                    is_editable=True,
                    publication_type=mp.publication_type,
                    title=mp.title,
                    authors=mp.authors,
                    venue_name=mp.venue_name,
                    publisher=mp.publisher,
                    publication_year=mp.publication_year,
                    volume=mp.volume,
                    issue=mp.issue,
                    page_numbers=mp.page_numbers,
                    doi=mp.doi,
                    indexing=mp.indexing,
                    issn_isbn=mp.issn_isbn,
                    publication_url=mp.publication_url,
                )
            )

        items.sort(key=lambda x: (x.publication_year or 0, x.title.lower()), reverse=True)
        return items

    @classmethod
    def _collect_scholars(
        cls, db: Session, sup: PhdSupervisor
    ) -> List[SupervisorScholarItemOut]:
        out: List[SupervisorScholarItemOut] = []

        supvs = db.scalars(
            select(AnveshanScholarSupervision)
            .where(AnveshanScholarSupervision.supervisor_id == sup.id)
            .order_by(
                AnveshanScholarSupervision.is_current.desc(),
                AnveshanScholarSupervision.assigned_from.desc(),
            )
        ).all()

        ap_ids = {s.applicant_profile_id for s in supvs if s.applicant_profile_id}
        cand_ids = {s.phd_candidate_id for s in supvs if s.phd_candidate_id}

        aps = (
            {
                a.id: a
                for a in db.scalars(
                    select(ApplicantProfile).where(ApplicantProfile.id.in_(ap_ids))
                ).all()
            }
            if ap_ids
            else {}
        )
        cands = (
            {
                c.id: c
                for c in db.scalars(
                    select(PhdCandidate).where(PhdCandidate.id.in_(cand_ids))
                ).all()
            }
            if cand_ids
            else {}
        )
        user_ids = {a.user_id for a in aps.values() if a.user_id}
        users = (
            {
                u.id: u
                for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()
            }
            if user_ids
            else {}
        )

        seen_canonical_keys = set()
        for sv in supvs:
            ap = aps.get(sv.applicant_profile_id) if sv.applicant_profile_id else None
            cand = cands.get(sv.phd_candidate_id) if sv.phd_candidate_id else None
            if not ap and not cand:
                continue
            dedup_key = (
                f"{'ap:' + str(ap.id) if ap else 'cand:' + str(cand.id)}:{sv.supervision_role}"  # type: ignore[union-attr]
            )
            if dedup_key in seen_canonical_keys:
                continue
            seen_canonical_keys.add(dedup_key)

            usr = users.get(ap.user_id) if (ap and ap.user_id) else None
            name = (
                (ap.manual_full_name if ap else None)
                or (f"{usr.first_name} {usr.last_name}".strip() if usr else None)
                or (cand.candidate_name if cand else None)
                or "Research Scholar"
            )
            reg_no = (ap.phd_registration_number if ap else None) or (
                cand.registration_number if cand else None
            )
            dept = (
                (ap.subject_name or ap.department if ap else None)
                or (cand.subject_name_snapshot or cand.anveshan_department if cand else None)
            )
            topic = (
                (ap.research_title or ap.research_area if ap else None)
                or (cand.thesis_title or cand.anveshan_research_area if cand else None)
            )
            reg_date = (ap.registration_date if ap else None) or (
                cand.admission_date if cand else None
            )
            batch_val = (
                ((getattr(ap, "batch", None) or "").strip() or None)
                or (((cand.admission_batch or "").strip() or None) if cand else None)
            )
            thesis_date = cand.thesis_sent_date if cand else None
            raw_status = (
                (ap.research_status if ap else None)
                or (cand.anveshan_research_status if cand else None)
                or "REGISTERED"
            )
            award_date = ap.award_or_completion_date if ap else None
            if award_date is None and cand and cand.closed_at and raw_status in ("AWARDED", "COMPLETED"):
                award_date = cand.closed_at.date()

            comp_status = _map_completion_status(raw_status, getattr(sv, "completion_status_override", None))
            comp_year = (
                getattr(sv, "completion_year_override", None)
                if getattr(sv, "completion_year_override", None) is not None
                else (award_date.year if award_date else None)
            )
            if comp_status != "COMPLETE":
                comp_year = None

            out.append(
                SupervisorScholarItemOut(
                    id=f"canonical:{sv.id}",
                    supervision_id=str(sv.id),
                    source="INSTITUTIONAL_CANONICAL",
                    is_editable=False,
                    is_current=bool(sv.is_current),
                    scholar_name=name,
                    registration_number=reg_no,
                    department=dept,
                    research_topic=topic,
                    supervision_role=sv.supervision_role or "SUPERVISOR",
                    batch=batch_val,
                    registration_date=reg_date,
                    thesis_submission_date=thesis_date,
                    degree_award_date=award_date,
                    completion_year=comp_year,
                    current_status=raw_status,
                    status_group=_map_scholar_status_group(raw_status),
                    completion_status=comp_status,
                )
            )

        hist_rows = db.scalars(
            select(AnveshanSupervisorHistoricalScholar)
            .where(AnveshanSupervisorHistoricalScholar.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorHistoricalScholar.created_at.desc())
        ).all()
        for hr in hist_rows:
            hr_comp_status = _map_completion_status(hr.current_status)
            hr_comp_year = (
                hr.completion_year
                if hr.completion_year is not None
                else (hr.degree_award_date.year if hr.degree_award_date else None)
            )
            if hr_comp_status != "COMPLETE":
                hr_comp_year = None
            out.append(
                SupervisorScholarItemOut(
                    id=str(hr.id),
                    source="HISTORICAL_SELF_REPORTED",
                    is_editable=True,
                    scholar_name=hr.scholar_name,
                    registration_number=hr.registration_number,
                    department=hr.department,
                    research_topic=hr.research_topic,
                    supervision_role=hr.supervision_role,
                    registration_date=hr.registration_date,
                    thesis_submission_date=hr.thesis_submission_date,
                    degree_award_date=hr.degree_award_date,
                    completion_year=hr_comp_year,
                    current_status=hr.current_status,
                    status_group=_map_scholar_status_group(hr.current_status),
                    completion_status=hr_comp_status,
                )
            )
        return out

    @classmethod
    def get_workspace(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def _get_google_scholar_latest(cls, db: Session, supervisor_id: uuid.UUID):
        from app.modules.anveshan.services.google_scholar_service import GoogleScholarMetricsService

        return GoogleScholarMetricsService.get_latest_successful_snapshot(db, supervisor_id)

    @classmethod
    def _get_google_scholar_attempt(cls, db: Session, supervisor_id: uuid.UUID):
        from app.modules.anveshan.services.google_scholar_service import GoogleScholarMetricsService

        return GoogleScholarMetricsService.get_latest_attempt(db, supervisor_id)

    @classmethod
    def _get_google_scholar_history(cls, db: Session, supervisor_id: uuid.UUID):
        from app.modules.anveshan.services.google_scholar_service import GoogleScholarMetricsService

        return GoogleScholarMetricsService.get_history(db, supervisor_id)

    @classmethod
    def _build_workspace(
        cls,
        db: Session,
        *,
        sup: PhdSupervisor,
        session_expires_at: Optional[datetime] = None,
    ) -> SupervisorFullEditorWorkspaceOut:
        pub = db.scalar(
            select(AnveshanPublicProfile).where(
                AnveshanPublicProfile.supervisor_id == sup.id
            )
        )
        detail = db.scalar(
            select(AnveshanSupervisorProfileDetail).where(
                AnveshanSupervisorProfileDetail.supervisor_id == sup.id
            )
        )
        sc_prof = db.scalar(
            select(AnveshanScopusProfile).where(
                AnveshanScopusProfile.supervisor_id == sup.id
            )
        )
        from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
            batch_load_supervisor_subjects,
        )

        sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
        primary_subj = next((s for s in sup_subjs if s.id == sup.subject_id), None)
        rc = (
            db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == sup.research_centre_id))
            if sup.research_centre_id
            else None
        )
        active_subjects = db.scalars(
            select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.name.asc())
        ).all()
        active_centres = db.scalars(
            select(PhdResearchCentre)
            .where(PhdResearchCentre.is_active.is_(True))
            .order_by(PhdResearchCentre.name.asc())
        ).all()

        # Phase 2 Photo & CV state
        photo_doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        cv_doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        cv_latest_ver = (
            db.scalar(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.id == cv_doc.latest_version_id
                )
            )
            if cv_doc and cv_doc.latest_version_id
            else None
        )

        is_pub_visible = bool(pub and pub.is_public_visible)
        is_photo_pub = bool(pub and pub.is_photo_public)
        has_photo = bool(photo_doc and photo_doc.current_approved_version_id)
        photo_ver = (
            db.scalar(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.id == photo_doc.current_approved_version_id
                )
            )
            if has_photo and photo_doc
            else None
        )
        photo_preview_ver = photo_ver.version_number if photo_ver else 1

        projects = db.scalars(
            select(AnveshanSupervisorProject)
            .where(AnveshanSupervisorProject.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorProject.created_at.desc())
        ).all()
        patents = db.scalars(
            select(AnveshanSupervisorPatent)
            .where(AnveshanSupervisorPatent.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorPatent.created_at.desc())
        ).all()
        copyrights = db.scalars(
            select(AnveshanSupervisorCopyright)
            .where(AnveshanSupervisorCopyright.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorCopyright.created_at.desc())
        ).all()
        consultancies = db.scalars(
            select(AnveshanSupervisorConsultancy)
            .where(AnveshanSupervisorConsultancy.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorConsultancy.created_at.desc())
        ).all()
        awards = db.scalars(
            select(AnveshanSupervisorAward)
            .where(AnveshanSupervisorAward.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorAward.award_year.desc())
        ).all()
        fellowships = db.scalars(
            select(AnveshanSupervisorFellowship)
            .where(AnveshanSupervisorFellowship.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorFellowship.award_year.desc())
        ).all()
        memberships = db.scalars(
            select(AnveshanSupervisorMembership)
            .where(AnveshanSupervisorMembership.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorMembership.created_at.desc())
        ).all()
        talks = db.scalars(
            select(AnveshanSupervisorTalk)
            .where(AnveshanSupervisorTalk.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorTalk.event_date.desc(), AnveshanSupervisorTalk.created_at.desc())
        ).all()

        return SupervisorFullEditorWorkspaceOut(
            supervisor_id=sup.id,
            session_expires_at=session_expires_at,
            full_name=sup.full_name,
            employee_or_faculty_code=sup.employee_or_faculty_code,
            designation=sup.designation,
            email=sup.email,
            phone=sup.phone,
            subject_id=sup.subject_id,
            subject_name=primary_subj.name if primary_subj else None,
            subject_ids=[s.id for s in sup_subjs],
            subject_names=[s.name for s in sup_subjs],
            research_centre_id=sup.research_centre_id,
            research_centre_name=rc.name if rc else None,
            has_photo=has_photo,
            is_photo_public=is_photo_pub,
            photo_preview_url=(
                f"/api/modules/anveshan/public/profile-editor/photo?v={photo_preview_ver}"
                if has_photo
                else None
            ),
            subjects=[
                EditorOptionItemOut(id=s.id, name=s.name, code=s.code)
                for s in active_subjects
            ],
            research_centres=[
                EditorOptionItemOut(
                    id=c.id,
                    name=c.name,
                    code=c.centre_code,
                    city_or_campus=c.city_or_campus,
                )
                for c in active_centres
            ],
            educational_qualifications=[
                EducationalQualificationItem.model_validate(q)
                for q in _sort_qualifications(list(detail.educational_qualifications_json or []))
            ]
            if detail
            else [],
            teaching_experience=[
                TeachingExperienceItem.model_validate(t)
                for t in _sort_experiences(list(detail.teaching_experience_json or []))
            ]
            if detail
            else [],
            administrative_roles=[
                AdministrativeRoleItem.model_validate(r)
                for r in _sort_experiences(list(detail.administrative_roles_json or []))
            ]
            if detail
            else [],
            primary_research_area=detail.primary_research_area if detail else None,
            research_areas=list(detail.research_areas_list or []) if detail else [],
            academic_qualifications=(
                sup.academic_qualifications
                if sup.academic_qualifications is not None
                else (pub.academic_qualifications if pub else None)
            ),
            research_expertise=(
                sup.research_expertise
                if sup.research_expertise is not None
                else (pub.research_expertise if pub else None)
            ),
            research_interests=(
                sup.research_interests
                if sup.research_interests is not None
                else (pub.research_interests if pub else None)
            ),
            research_keywords=list(detail.research_keywords_list or []) if detail else [],
            public_bio=pub.public_bio if pub else None,
            orcid=(detail.orcid if detail else None) or (sc_prof.orcid if sc_prof else None),
            scopus_author_id=detail.scopus_author_id_link if detail else None,
            verified_scopus_id=sc_prof.verified_scopus_id if sc_prof else None,
            scopus_verification_status=(
                sc_prof.verification_status if sc_prof else "UNLINKED"
            ),
            wos_researcher_id=detail.wos_researcher_id if detail else None,
            google_scholar_url=detail.google_scholar_url if detail else None,
            vidwan_id=detail.vidwan_id if detail else None,
            vidwan_url=build_vidwan_url(detail.vidwan_id) if detail else None,
            google_scholar_metrics=cls._get_google_scholar_latest(db, sup.id),
            google_scholar_latest_attempt=cls._get_google_scholar_attempt(db, sup.id),
            google_scholar_history=cls._get_google_scholar_history(db, sup.id),
            publications=cls._collect_publications(db, sup),
            projects=[
                SupervisorProjectOut(
                    id=p.id,
                    title=p.title,
                    role=p.role,
                    funding_agency=p.funding_agency,
                    sanctioned_amount=p.sanctioned_amount,
                    currency=p.currency,
                    start_date=p.start_date,
                    end_date=p.end_date,
                    duration=p.duration,
                    status=p.status,
                    description=p.description,
                )
                for p in projects
            ],
            patents=[
                SupervisorPatentOut(
                    id=p.id,
                    title=p.title,
                    patent_number=p.patent_number,
                    inventors=p.inventors,
                    filing_date=p.filing_date,
                    grant_date=p.grant_date,
                    current_status=p.current_status,
                    country=p.country,
                )
                for p in patents
            ],
            copyrights=[
                SupervisorCopyrightOut(
                    id=c.id,
                    title=c.title,
                    registration_number=c.registration_number,
                    registration_date=c.registration_date,
                    category=c.category,
                    description=c.description,
                )
                for c in copyrights
            ],
            consultancies=[
                SupervisorConsultancyOut(
                    id=c.id,
                    title=c.title,
                    organization=c.organization,
                    supervisor_role=c.supervisor_role,
                    amount=c.amount,
                    currency=c.currency,
                    duration=c.duration,
                    description=c.description,
                )
                for c in consultancies
            ],
            scholars=cls._collect_scholars(db, sup),
            awards=[
                SupervisorAwardOut(
                    id=a.id,
                    award_name=a.award_name,
                    awarding_organization=a.awarding_organization,
                    award_year=a.award_year,
                    description=a.description,
                )
                for a in awards
            ],
            fellowships=[
                SupervisorFellowshipOut(
                    id=f.id,
                    fellowship_name=f.fellowship_name,
                    funding_organization=f.funding_organization,
                    award_year=f.award_year,
                    duration=f.duration,
                    description=f.description,
                )
                for f in fellowships
            ],
            memberships=[
                SupervisorMembershipOut(
                    id=m.id,
                    organization=m.organization,
                    membership_type=m.membership_type,
                    membership_id=m.membership_id,
                    start_date=m.start_date,
                    expiry_date=m.expiry_date,
                    current_status=m.current_status,
                )
                for m in memberships
            ],
            talks=[
                SupervisorTalkOut(
                    id=t.id,
                    entry_type=t.entry_type,  # type: ignore[arg-type]
                    title=t.title,
                    event_date=t.event_date,
                    youtube_url=t.youtube_url,
                    youtube_video_id=extract_youtube_video_id(t.youtube_url),
                    organizer=t.organizer,
                    venue=t.venue,
                    description=t.description,
                )
                for t in talks
            ],
            research_achievements=pub.research_achievements if pub else None,
            professional_recognitions=detail.professional_recognitions if detail else None,
            has_cv=bool(cv_doc and cv_latest_ver),
            cv_filename=cv_latest_ver.original_filename if cv_latest_ver else None,
            cv_version_number=cv_latest_ver.version_number if cv_latest_ver else None,
            cv_review_status=cv_latest_ver.review_status if cv_latest_ver else None,
            cv_review_comment=cv_latest_ver.review_comment if cv_latest_ver else None,
            cv_is_public_opted_in=bool(cv_doc and (cv_doc.current_approved_version_id or cv_doc.latest_version_id)),
            cv_has_approved_version=bool(cv_doc and (cv_doc.current_approved_version_id or cv_doc.latest_version_id)),
            cv_is_publicly_accessible=bool(
                is_pub_visible
                and cv_doc
                and (cv_doc.current_approved_version_id or cv_doc.latest_version_id)
            ),
            cv_last_updated_at=cv_latest_ver.created_at if cv_latest_ver else None,
            is_public_visible=is_pub_visible,
            is_qualifications_public=bool(pub and pub.is_qualifications_public),
            is_interests_public=bool(pub and pub.is_interests_public),
            is_achievements_public=bool(pub and pub.is_achievements_public),
            is_identifiers_public=bool(detail.is_identifiers_public) if detail else True,
            is_projects_public=bool(detail.is_projects_public) if detail else False,
            is_ip_public=bool(detail.is_ip_public) if detail else False,
            is_awards_public=bool(detail.is_awards_public) if detail else False,
            is_historical_scholars_public=bool(detail.is_historical_scholars_public) if detail else False,
        )

    # -----------------------------------------------------------------------
    # Section 1, 2, 3, 9 Scalar Updates
    # -----------------------------------------------------------------------

    @classmethod
    def update_basic_profile(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: EditorBasicProfileUpdate,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        fields = payload.model_fields_set
        if "research_centre_id" in fields and payload.research_centre_id is not None:
            rc = db.scalar(
                select(PhdResearchCentre).where(PhdResearchCentre.id == payload.research_centre_id)
            )
            if not rc or not rc.is_active:
                raise PhdValidationError("Selected Research Centre is inactive or invalid.")

        locked_sup = db.scalar(
            select(PhdSupervisor).where(PhdSupervisor.id == sup.id).with_for_update()
        )
        if not locked_sup:
            raise PhdNotFoundError("Supervisor record not found.")
        if "subject_id" in fields or "subject_ids" in fields:
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                sync_supervisor_subjects,
            )

            sync_supervisor_subjects(
                db,
                locked_sup,
                subject_id_provided=("subject_id" in fields),
                subject_id_val=payload.subject_id,
                subject_ids_provided=("subject_ids" in fields),
                subject_ids_val=payload.subject_ids,
                actor_user_id=None,
            )
        if "research_centre_id" in fields:
            locked_sup.research_centre_id = payload.research_centre_id
        _, detail = cls._ensure_supervisor_self_published(db, locked_sup)
        if "educational_qualifications" in fields and payload.educational_qualifications is not None:
            qual_dicts = []
            for q in payload.educational_qualifications:
                qd = q.model_dump()
                qd["id"] = qd.get("id") or str(uuid.uuid4())
                qual_dicts.append(qd)
            detail.educational_qualifications_json = _sort_qualifications(qual_dicts)
        if "teaching_experience" in fields and payload.teaching_experience is not None:
            exp_dicts = []
            for t in payload.teaching_experience:
                td = t.model_dump()
                td["id"] = td.get("id") or str(uuid.uuid4())
                exp_dicts.append(td)
            detail.teaching_experience_json = _sort_experiences(exp_dicts)
        if "administrative_roles" in fields and payload.administrative_roles is not None:
            role_dicts = []
            for r in payload.administrative_roles:
                rd = r.model_dump()
                rd["id"] = rd.get("id") or str(uuid.uuid4())
                role_dicts.append(rd)
            detail.administrative_roles_json = _sort_experiences(role_dicts)

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_EDITOR_BASIC_UPDATED",
            actor_user_id=None,
            entity_id=locked_sup.id,
            audit_meta=audit_meta,
            details={"fields": sorted(fields)},
        )
        db.commit()
        return cls._build_workspace(db, sup=locked_sup, session_expires_at=exp_dt)

    @classmethod
    def update_research_areas(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: EditorResearchAreasUpdate,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        locked_sup = db.scalar(
            select(PhdSupervisor).where(PhdSupervisor.id == sup.id).with_for_update()
        )
        if not locked_sup:
            raise PhdNotFoundError("Supervisor record not found.")
        pub, detail = cls._ensure_supervisor_self_published(db, locked_sup)
        fields = payload.model_fields_set

        if "primary_research_area" in fields:
            detail.primary_research_area = payload.primary_research_area
        if "research_areas" in fields:
            detail.research_areas_list = payload.research_areas
        if "research_keywords" in fields:
            detail.research_keywords_list = payload.research_keywords
        if "research_expertise" in fields:
            locked_sup.research_expertise = payload.research_expertise
            pub.research_expertise = payload.research_expertise
        if "research_interests" in fields:
            locked_sup.research_interests = payload.research_interests
            pub.research_interests = payload.research_interests
        if "public_bio" in fields:
            pub.public_bio = payload.public_bio

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_EDITOR_RESEARCH_AREAS_UPDATED",
            actor_user_id=None,
            entity_id=locked_sup.id,
            audit_meta=audit_meta,
            details={"fields": sorted(fields)},
        )
        db.commit()
        return cls._build_workspace(db, sup=locked_sup, session_expires_at=exp_dt)

    @classmethod
    def update_identifiers(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: EditorIdentifiersUpdate,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        _, detail = cls._ensure_supervisor_self_published(db, sup)
        fields = payload.model_fields_set
        if "orcid" in fields:
            detail.orcid = payload.orcid
        if "scopus_author_id" in fields:
            detail.scopus_author_id_link = payload.scopus_author_id
        if "wos_researcher_id" in fields:
            detail.wos_researcher_id = payload.wos_researcher_id
        if "google_scholar_url" in fields:
            detail.google_scholar_url = payload.google_scholar_url
        if "vidwan_id" in fields:
            detail.vidwan_id = payload.vidwan_id

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_EDITOR_IDENTIFIERS_UPDATED",
            actor_user_id=None,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={"fields": sorted(fields)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_achievements(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: EditorAchievementsUpdate,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        pub, detail = cls._ensure_supervisor_self_published(db, sup)
        fields = payload.model_fields_set
        if "research_achievements" in fields:
            pub.research_achievements = payload.research_achievements
        if "professional_recognitions" in fields:
            detail.professional_recognitions = payload.professional_recognitions

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_EDITOR_ACHIEVEMENTS_UPDATED",
            actor_user_id=None,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={"fields": sorted(fields)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    # -----------------------------------------------------------------------
    # M3: Profile Photograph & Academic CV Integration (Phase 2 Storage Reuse)
    # -----------------------------------------------------------------------

    @classmethod
    def upload_editor_photo(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        raw_bytes: bytes,
        filename: Optional[str],
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sanitized_bytes, mime_type, canonical_ext = validate_and_reencode_photo(raw_bytes, filename)
        saved = SupervisorDocumentService._save_private_file(
            supervisor_id=sup.id,
            kind_slug="photo",
            filename=f"profile{canonical_ext}",
            content_bytes=sanitized_bytes,
            mime_type=mime_type,
            max_bytes=PHOTO_MAX_BYTES,
        )
        now = datetime.now(timezone.utc)
        old_keys: List[str] = []
        try:
            doc = db.scalar(
                select(AnveshanSupervisorDocument).where(
                    AnveshanSupervisorDocument.supervisor_id == sup.id,
                    AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                    AnveshanSupervisorDocument.is_archived.is_(False),
                )
            )
            if not doc:
                doc = AnveshanSupervisorDocument(
                    supervisor_id=sup.id,
                    document_kind=SupervisorDocumentKind.PROFILE_PHOTO.value,
                    category=SupervisorDocumentKind.PROFILE_PHOTO.value,
                    title="Profile Photograph",
                    is_public_opted_in=True,
                    public_opted_in_at=now,
                    is_archived=False,
                )
                db.add(doc)
                db.flush()

            existing_vers = db.scalars(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.document_id == doc.id
                )
            ).all()
            next_num = max((v.version_number for v in existing_vers), default=0) + 1
            for ev in existing_vers:
                if ev.review_status == SupervisorDocumentReviewStatus.APPROVED.value and not ev.is_deleted:
                    ev.review_status = SupervisorDocumentReviewStatus.SUPERSEDED.value
                    old_keys.append(ev.storage_key)

            ver = AnveshanSupervisorDocumentVersion(
                document_id=doc.id,
                supervisor_id=sup.id,
                version_number=next_num,
                storage_provider=saved.storage_provider,
                storage_key=saved.storage_key,
                original_filename=f"profile{canonical_ext}",
                detected_mime_type=mime_type,
                file_size_bytes=len(sanitized_bytes),
                sha256_checksum=hashlib.sha256(sanitized_bytes).hexdigest(),
                review_status=SupervisorDocumentReviewStatus.APPROVED.value,
                uploaded_by_user_id=sup.user_id,
                submitted_at=now,
                reviewed_by_user_id=sup.user_id,
                reviewed_at=now,
            )
            db.add(ver)
            db.flush()
            doc.latest_version_id = ver.id
            doc.current_approved_version_id = ver.id
            doc.is_public_opted_in = True
            doc.public_opted_in_at = now

            photo_url = f"/api/modules/anveshan/public/supervisors/{sup.id}/photo?v={next_num}"
            sup.photo_url = photo_url
            db.add(sup)

            pub, _ = cls._ensure_supervisor_self_published(db, sup)
            pub.public_photo_url = photo_url
            pub.is_photo_public = True

            _audit_profile_key_event(
                db,
                action="ANVESHAN_SUPERVISOR_EDITOR_PHOTO_UPLOADED",
                actor_user_id=None,
                entity_id=sup.id,
                audit_meta=audit_meta,
                details={"version_number": next_num, "mime_type": mime_type},
            )
            db.commit()
        except Exception:
            db.rollback()
            _safe_delete_storage_key(saved.storage_key)
            raise

        for k in old_keys:
            _safe_delete_storage_key(k)
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def get_editor_photo_bytes(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
    ) -> Tuple[bytes, str, str]:
        sup, _, _ = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if not doc or not doc.current_approved_version_id:
            raise PhdNotFoundError("Profile photograph not found.")
        ver = db.scalar(
            select(AnveshanSupervisorDocumentVersion).where(
                AnveshanSupervisorDocumentVersion.id == doc.current_approved_version_id,
                AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
            )
        )
        if not ver:
            raise PhdNotFoundError("Profile photograph version not found.")
        return storage_service.get_file_bytes(ver.storage_key), ver.detected_mime_type, ver.original_filename

    @classmethod
    def set_editor_photo_visibility(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        is_photo_public: bool,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        pub, _ = AnveshanPublicRepositoryService._get_or_create_public_row(
            db, target_type=(sup.faculty_category or "SUPERVISOR"), target_id=sup.id
        )
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if not doc:
            raise PhdNotFoundError("No profile photograph has been uploaded yet.")
        prev = bool(pub.is_photo_public)
        pub.is_photo_public = bool(is_photo_public)
        doc.is_public_opted_in = bool(is_photo_public)
        doc.public_opted_in_at = datetime.now(timezone.utc)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_EDITOR_PHOTO_VISIBILITY_CHANGED",
            actor_user_id=None,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={"previous": prev, "is_photo_public": bool(is_photo_public)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def upload_editor_cv(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        raw_bytes: bytes,
        filename: Optional[str],
        audit_meta: RequestAuditMeta,
        is_system_generated_pii_safe: bool = False,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        validate_pdf_structure(raw_bytes, filename)
        saved = SupervisorDocumentService._save_private_file(
            supervisor_id=sup.id,
            kind_slug="cv",
            filename=filename or "academic_cv.pdf",
            content_bytes=raw_bytes,
            mime_type="application/pdf",
            max_bytes=PDF_MAX_BYTES,
        )
        now = datetime.now(timezone.utc)
        try:
            doc = db.scalar(
                select(AnveshanSupervisorDocument).where(
                    AnveshanSupervisorDocument.supervisor_id == sup.id,
                    AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                    AnveshanSupervisorDocument.is_archived.is_(False),
                )
            )
            from app.modules.anveshan.document_models import PII_VERIFIED_GENERATED_CV_MARKER

            if not doc:
                doc = AnveshanSupervisorDocument(
                    supervisor_id=sup.id,
                    document_kind=SupervisorDocumentKind.ACADEMIC_CV.value,
                    category=SupervisorDocumentKind.ACADEMIC_CV.value,
                    title="Academic CV",
                    is_public_opted_in=bool(is_system_generated_pii_safe),
                    public_opted_in_at=now if is_system_generated_pii_safe else None,
                    is_archived=False,
                )
                db.add(doc)
                db.flush()

            existing_vers = db.scalars(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.document_id == doc.id
                )
            ).all()
            next_num = max((v.version_number for v in existing_vers), default=0) + 1
            if is_system_generated_pii_safe:
                for ev in existing_vers:
                    if not ev.is_deleted and ev.review_status == SupervisorDocumentReviewStatus.APPROVED.value:
                        ev.review_status = SupervisorDocumentReviewStatus.SUPERSEDED.value
                        db.add(ev)

            ver = AnveshanSupervisorDocumentVersion(
                document_id=doc.id,
                supervisor_id=sup.id,
                version_number=next_num,
                storage_provider=saved.storage_provider,
                storage_key=saved.storage_key,
                original_filename=(filename or "academic_cv.pdf")[:255],
                detected_mime_type="application/pdf",
                file_size_bytes=len(raw_bytes),
                sha256_checksum=hashlib.sha256(raw_bytes).hexdigest(),
                review_status=(
                    SupervisorDocumentReviewStatus.APPROVED.value
                    if is_system_generated_pii_safe
                    else SupervisorDocumentReviewStatus.UPLOADED.value
                ),
                uploaded_by_user_id=sup.user_id,
                submitted_at=now,
                reviewed_by_user_id=sup.user_id if is_system_generated_pii_safe else None,
                reviewed_at=now if is_system_generated_pii_safe else None,
                review_comment=(
                    f"{PII_VERIFIED_GENERATED_CV_MARKER} System-generated PII-safe Academic CV."
                    if is_system_generated_pii_safe
                    else "Uploaded Academic CV (restricted pending PII verification)."
                ),
            )
            db.add(ver)
            db.flush()
            doc.latest_version_id = ver.id
            if is_system_generated_pii_safe:
                doc.current_approved_version_id = ver.id
                doc.is_public_opted_in = True
                doc.public_opted_in_at = now
            cls._ensure_supervisor_self_published(db, sup)

            _audit_profile_key_event(
                db,
                action="ANVESHAN_SUPERVISOR_EDITOR_CV_UPLOADED",
                actor_user_id=None,
                entity_id=sup.id,
                audit_meta=audit_meta,
                details={"version_number": next_num, "size_bytes": len(raw_bytes)},
            )
            db.commit()
        except Exception:
            db.rollback()
            _safe_delete_storage_key(saved.storage_key)
            raise
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def get_editor_cv_bytes(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
    ) -> Tuple[bytes, str, str]:
        sup, _, _ = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        target_ver_id = (doc.current_approved_version_id or doc.latest_version_id) if doc else None
        if not doc or not target_ver_id:
            raise PhdNotFoundError("Academic CV not found.")
        ver = db.scalar(
            select(AnveshanSupervisorDocumentVersion).where(
                AnveshanSupervisorDocumentVersion.id == target_ver_id,
                AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
            )
        )
        if not ver:
            raise PhdNotFoundError("Academic CV version not found.")
        return storage_service.get_file_bytes(ver.storage_key), ver.detected_mime_type, ver.original_filename

    @classmethod
    def set_editor_cv_visibility(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        is_public_opted_in: bool,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        if not is_public_opted_in:
            raise PhdValidationError(
                "Academic CV is always public and cannot be set to private."
            )
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if not doc:
            raise PhdNotFoundError("No Academic CV has been uploaded yet.")
        doc.is_public_opted_in = True
        doc.public_opted_in_at = datetime.now(timezone.utc)
        cls._ensure_supervisor_self_published(db, sup)
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    # -----------------------------------------------------------------------
    # M4: Publications (with Scopus/Manual Deduplication), Projects, IP
    # -----------------------------------------------------------------------

    @classmethod
    def _assert_publication_not_duplicate(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        doi: Optional[str],
        title: str,
        exclude_pub_id: Optional[uuid.UUID] = None,
    ) -> None:
        ndoi = normalize_doi(doi)
        ntitle = normalize_title(title)

        # Check Scopus linked publications
        sc_prof = db.scalar(
            select(AnveshanScopusProfile).where(
                AnveshanScopusProfile.supervisor_id == supervisor_id
            )
        )
        if sc_prof:
            links = db.scalars(
                select(AnveshanScopusPublicationLink).where(
                    AnveshanScopusPublicationLink.scopus_profile_id == sc_prof.id,
                    AnveshanScopusPublicationLink.is_active.is_(True),
                )
            ).all()
            pub_ids = {lk.publication_id for lk in links}
            if pub_ids:
                for sp in db.scalars(
                    select(AnveshanScopusPublication).where(
                        AnveshanScopusPublication.id.in_(pub_ids)
                    )
                ).all():
                    sp_doi = normalize_doi(sp.doi)
                    sp_title = normalize_title(sp.title)
                    if (ndoi and sp_doi and ndoi == sp_doi) or (ntitle and sp_title and ntitle == sp_title):
                        raise PhdConflictError(
                            "This publication is already linked through your verified Scopus profile."
                        )

        # Check existing manual publications
        for mp in db.scalars(
            select(AnveshanSupervisorPublication).where(
                AnveshanSupervisorPublication.supervisor_id == supervisor_id
            )
        ).all():
            if exclude_pub_id and mp.id == exclude_pub_id:
                continue
            mp_doi = normalize_doi(mp.doi)
            mp_title = normalize_title(mp.title)
            if (ndoi and mp_doi and ndoi == mp_doi) or (ntitle and mp_title and ntitle == mp_title):
                raise PhdConflictError("A publication with this DOI or title already exists.")

    @classmethod
    def create_publication(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: SupervisorPublicationIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        cls._assert_publication_not_duplicate(
            db, supervisor_id=sup.id, doi=payload.doi, title=payload.title
        )
        row = AnveshanSupervisorPublication(
            supervisor_id=sup.id,
            **payload.model_dump(),
        )
        db.add(row)
        db.flush()
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PUBLICATION_CREATED",
            actor_user_id=None,
            entity_id=row.id,
            audit_meta=audit_meta,
            details={"supervisor_id": str(sup.id)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_publication(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        record_id: uuid.UUID,
        payload: SupervisorPublicationIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        row = cls._get_owned_record(db, AnveshanSupervisorPublication, record_id, sup.id, "Publication")
        cls._assert_publication_not_duplicate(
            db, supervisor_id=sup.id, doi=payload.doi, title=payload.title, exclude_pub_id=row.id
        )
        for k, v in payload.model_dump().items():
            setattr(row, k, v)
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PUBLICATION_UPDATED",
            actor_user_id=None,
            entity_id=row.id,
            audit_meta=audit_meta,
            details={"supervisor_id": str(sup.id)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def delete_publication(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        record_id: uuid.UUID,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        row = cls._get_owned_record(db, AnveshanSupervisorPublication, record_id, sup.id, "Publication")
        db.delete(row)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PUBLICATION_DELETED",
            actor_user_id=None,
            entity_id=record_id,
            audit_meta=audit_meta,
            details={"supervisor_id": str(sup.id)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    # Generic CRUD helper for repeatable relational entities owned by Supervisor
    @classmethod
    def _create_owned(
        cls,
        db: Session,
        *,
        model_cls: Type[TModel],
        action: str,
        session_token: Optional[str],
        csrf_header: Optional[str],
        data: dict[str, Any],
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        clean_data = {k: v for k, v in data.items() if hasattr(model_cls, k)}
        row = model_cls(supervisor_id=sup.id, **clean_data)  # type: ignore[call-arg]
        db.add(row)
        db.flush()
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action=action,
            actor_user_id=None,
            entity_id=getattr(row, "id"),
            audit_meta=audit_meta,
            details={"supervisor_id": str(sup.id)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def _update_owned(
        cls,
        db: Session,
        *,
        model_cls: Type[TModel],
        label: str,
        action: str,
        session_token: Optional[str],
        csrf_header: Optional[str],
        record_id: uuid.UUID,
        data: dict[str, Any],
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        row = cls._get_owned_record(db, model_cls, record_id, sup.id, label)
        for k, v in data.items():
            if hasattr(model_cls, k):
                setattr(row, k, v)
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action=action,
            actor_user_id=None,
            entity_id=record_id,
            audit_meta=audit_meta,
            details={"supervisor_id": str(sup.id)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def _delete_owned(
        cls,
        db: Session,
        *,
        model_cls: Type[TModel],
        label: str,
        action: str,
        session_token: Optional[str],
        csrf_header: Optional[str],
        record_id: uuid.UUID,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        row = cls._get_owned_record(db, model_cls, record_id, sup.id, label)
        db.delete(row)
        _audit_profile_key_event(
            db,
            action=action,
            actor_user_id=None,
            entity_id=record_id,
            audit_meta=audit_meta,
            details={"supervisor_id": str(sup.id)},
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def unlink_canonical_scholar(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        row = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if not row:
            raise PhdNotFoundError("Supervision relationship not found for this supervisor.")
        if not row.is_current:
            raise PhdValidationError("This supervision relationship is already inactive.")

        today = datetime.now(timezone.utc).date()
        row.is_current = False
        row.ended_at = max(today, row.assigned_from)
        row.ended_by_user_id = None
        row.change_reason = "Unlinked in Supervisor Profile Editor"

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_UNLINKED",
            actor_user_id=None,
            entity_id=row.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "supervision_role": row.supervision_role,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    # -----------------------------------------------------------------------
    # Section 7: Canonical Research Scholar Search, Linking & Soft-Unlinking
    # -----------------------------------------------------------------------

    @classmethod
    def _resolve_canonical_scholar_targets(
        cls,
        db: Session,
        scholar_key: str,
    ) -> Tuple[Optional[uuid.UUID], Optional[uuid.UUID], Optional[ApplicantProfile], Optional[PhdCandidate]]:
        prefix, raw_id = scholar_key.split(":", 1)
        try:
            target_uuid = uuid.UUID(raw_id)
        except ValueError as exc:
            raise PhdValidationError("Invalid canonical scholar ID.") from exc

        ap: Optional[ApplicantProfile] = None
        cand: Optional[PhdCandidate] = None

        if prefix == "ap":
            ap = db.scalar(select(ApplicantProfile).where(ApplicantProfile.id == target_uuid))
            if not ap:
                raise PhdNotFoundError("Research scholar profile not found.")
            cand = db.scalar(
                select(PhdCandidate).where(PhdCandidate.applicant_profile_id == ap.id)
            )
            if cand is None and ap.user_id is not None:
                cand = db.scalar(
                    select(PhdCandidate).where(PhdCandidate.vyasa_user_id == ap.user_id)
                )
        elif prefix == "cand":
            cand = db.scalar(select(PhdCandidate).where(PhdCandidate.id == target_uuid))
            if not cand:
                raise PhdNotFoundError("Ph.D. candidate record not found.")
            if cand.applicant_profile_id is not None:
                ap = db.scalar(
                    select(ApplicantProfile).where(ApplicantProfile.id == cand.applicant_profile_id)
                )
            elif cand.vyasa_user_id is not None:
                ap = db.scalar(
                    select(ApplicantProfile).where(ApplicantProfile.user_id == cand.vyasa_user_id)
                )
        else:
            raise PhdValidationError("Invalid canonical scholar identifier prefix.")

        return (ap.id if ap else None, cand.id if cand else None, ap, cand)

    @classmethod
    def search_canonical_scholars(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        q: str = "",
        limit: int = 20,
    ) -> List[EditorCanonicalScholarSearchItemOut]:
        sup, _, _ = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        query_text = (q or "").strip()
        capped_limit = max(1, min(limit, 50))

        ap_stmt = (
            select(ApplicantProfile)
            .outerjoin(User, ApplicantProfile.user_id == User.id)
            .where(
                ApplicantProfile.is_active.is_(True),
                or_(
                    ApplicantProfile.phd_registration_number.isnot(None),
                    ApplicantProfile.research_status.isnot(None),
                ),
            )
        )
        if query_text:
            like = f"%{query_text}%"
            ap_stmt = ap_stmt.where(
                or_(
                    ApplicantProfile.manual_full_name.ilike(like),
                    ApplicantProfile.phd_registration_number.ilike(like),
                    User.first_name.ilike(like),
                    User.last_name.ilike(like),
                )
            )
        aps = list(db.scalars(ap_stmt.limit(capped_limit)).all())

        cand_stmt = select(PhdCandidate)
        if query_text:
            like = f"%{query_text}%"
            cand_stmt = cand_stmt.where(
                or_(
                    PhdCandidate.candidate_name.ilike(like),
                    PhdCandidate.registration_number.ilike(like),
                )
            )
        cands = list(db.scalars(cand_stmt.limit(capped_limit)).all())

        ap_ids = {a.id for a in aps} | {c.applicant_profile_id for c in cands if c.applicant_profile_id}
        cand_ids = {c.id for c in cands}

        # Map linked candidates for APs and APs for candidates
        if ap_ids:
            extra_cands = db.scalars(
                select(PhdCandidate).where(PhdCandidate.applicant_profile_id.in_(ap_ids))
            ).all()
            for ec in extra_cands:
                if ec.id not in cand_ids:
                    cands.append(ec)
                    cand_ids.add(ec.id)

        user_ids = {a.user_id for a in aps if a.user_id}
        users = (
            {u.id: u for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()}
            if user_ids
            else {}
        )

        centre_ids = {
            a.research_centre_id for a in aps if a.research_centre_id
        } | {
            c.research_centre_id for c in cands if c.research_centre_id
        }
        centres = (
            {
                rc.id: rc.name
                for rc in db.scalars(
                    select(PhdResearchCentre).where(PhdResearchCentre.id.in_(centre_ids))
                ).all()
            }
            if centre_ids
            else {}
        )

        # Fetch active supervisions for matched scholars to surface primary supervisor & already-linked roles
        supv_filters = []
        if ap_ids:
            supv_filters.append(AnveshanScholarSupervision.applicant_profile_id.in_(ap_ids))
        if cand_ids:
            supv_filters.append(AnveshanScholarSupervision.phd_candidate_id.in_(cand_ids))
        active_supvs = (
            list(
                db.scalars(
                    select(AnveshanScholarSupervision).where(
                        AnveshanScholarSupervision.is_current.is_(True),
                        or_(*supv_filters),
                    )
                ).all()
            )
            if supv_filters
            else []
        )
        sup_ids = {s.supervisor_id for s in active_supvs}
        sup_names = (
            {
                s.id: s.full_name
                for s in db.scalars(select(PhdSupervisor).where(PhdSupervisor.id.in_(sup_ids))).all()
            }
            if sup_ids
            else {}
        )

        cand_by_ap = {c.applicant_profile_id: c for c in cands if c.applicant_profile_id}
        results: List[EditorCanonicalScholarSearchItemOut] = []
        seen_cand_ids = set()

        for ap in aps:
            cand = cand_by_ap.get(ap.id)
            if cand:
                seen_cand_ids.add(cand.id)
            usr = users.get(ap.user_id) if ap.user_id else None
            name = (
                ap.manual_full_name
                or (f"{usr.first_name} {usr.last_name}".strip() if usr else None)
                or (cand.candidate_name if cand else None)
                or "Research Scholar"
            )
            rel_supvs = [
                sv
                for sv in active_supvs
                if sv.applicant_profile_id == ap.id or (cand and sv.phd_candidate_id == cand.id)
            ]
            primary_name = next(
                (sup_names.get(sv.supervisor_id) for sv in rel_supvs if sv.supervision_role == "SUPERVISOR"),
                None,
            )
            linked_roles = [
                sv.supervision_role  # type: ignore[misc]
                for sv in rel_supvs
                if sv.supervisor_id == sup.id and sv.supervision_role in ("SUPERVISOR", "CO_SUPERVISOR")
            ]
            results.append(
                EditorCanonicalScholarSearchItemOut(
                    scholar_key=f"ap:{ap.id}",
                    applicant_profile_id=str(ap.id),
                    phd_candidate_id=str(cand.id) if cand else None,
                    scholar_name=name,
                    registration_number=ap.phd_registration_number or (cand.registration_number if cand else None),
                    department=ap.subject_name or ap.department or (cand.subject_name_snapshot if cand else None),
                    research_centre_name=centres.get(ap.research_centre_id)
                    if ap.research_centre_id
                    else (centres.get(cand.research_centre_id) if cand and cand.research_centre_id else None),
                    current_status=ap.research_status or (cand.anveshan_research_status if cand else None) or "REGISTERED",
                    research_topic=ap.research_title or ap.research_area or (cand.thesis_title if cand else None),
                    existing_primary_supervisor_name=primary_name,
                    already_linked_roles=linked_roles,
                )
            )

        for cand in cands:
            if cand.id in seen_cand_ids or (cand.applicant_profile_id and cand.applicant_profile_id in ap_ids):
                continue
            rel_supvs = [sv for sv in active_supvs if sv.phd_candidate_id == cand.id]
            primary_name = next(
                (sup_names.get(sv.supervisor_id) for sv in rel_supvs if sv.supervision_role == "SUPERVISOR"),
                None,
            )
            linked_roles = [
                sv.supervision_role  # type: ignore[misc]
                for sv in rel_supvs
                if sv.supervisor_id == sup.id and sv.supervision_role in ("SUPERVISOR", "CO_SUPERVISOR")
            ]
            results.append(
                EditorCanonicalScholarSearchItemOut(
                    scholar_key=f"cand:{cand.id}",
                    applicant_profile_id=str(cand.applicant_profile_id) if cand.applicant_profile_id else None,
                    phd_candidate_id=str(cand.id),
                    scholar_name=cand.candidate_name or "Research Scholar",
                    registration_number=cand.registration_number,
                    department=cand.subject_name_snapshot or cand.anveshan_department,
                    research_centre_name=centres.get(cand.research_centre_id) if cand.research_centre_id else None,
                    current_status=cand.anveshan_research_status or "REGISTERED",
                    research_topic=cand.thesis_title or cand.anveshan_research_area,
                    existing_primary_supervisor_name=primary_name,
                    already_linked_roles=linked_roles,
                )
            )

        return results[:capped_limit]

    @classmethod
    def link_canonical_scholar(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: SupervisorScholarLinkIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        ap_id, cand_id, ap, cand = cls._resolve_canonical_scholar_targets(db, payload.scholar_key)

        target_filters = []
        if ap_id is not None:
            target_filters.append(AnveshanScholarSupervision.applicant_profile_id == ap_id)
        if cand_id is not None:
            target_filters.append(AnveshanScholarSupervision.phd_candidate_id == cand_id)

        active_for_scholar = list(
            db.scalars(
                select(AnveshanScholarSupervision).where(
                    AnveshanScholarSupervision.is_current.is_(True),
                    or_(*target_filters),
                )
            ).all()
        )

        # Prevent duplicate active (supervisor, scholar, role)
        if any(
            sv.supervisor_id == sup.id and sv.supervision_role == payload.supervision_role
            for sv in active_for_scholar
        ):
            raise PhdConflictError(
                f"This scholar is already actively linked under the {payload.supervision_role} role."
            )

        # Enforce institutional cardinality: at most one active primary SUPERVISOR per scholar
        if payload.supervision_role == "SUPERVISOR" and any(
            sv.supervision_role == "SUPERVISOR" for sv in active_for_scholar
        ):
            raise PhdConflictError(
                "This scholar already has an active primary Supervisor. Link as Co-Supervisor instead."
            )

        effective_date = payload.assigned_from or datetime.now(timezone.utc).date()
        new_row = AnveshanScholarSupervision(
            id=uuid.uuid4(),
            applicant_profile_id=ap_id,
            phd_candidate_id=cand_id,
            supervisor_id=sup.id,
            supervision_role=payload.supervision_role,
            is_current=True,
            assigned_from=effective_date,
            change_reason=payload.change_reason or f"Linked as {payload.supervision_role} in Profile Editor",
            assigned_by_user_id=None,
        )
        db.add(new_row)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise PhdConflictError(
                "Supervision relationship conflicts with an existing active assignment."
            ) from exc

        if payload.supervision_role == "SUPERVISOR" and cand is not None and cand.supervisor_id is None:
            cand.supervisor_id = sup.id

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_LINKED",
            actor_user_id=None,
            entity_id=new_row.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "scholar_key": payload.scholar_key,
                "supervision_role": payload.supervision_role,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_canonical_scholar_completion(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        supervision_id: uuid.UUID,
        payload: SupervisorScholarCompletionUpdateIn,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorFullEditorWorkspaceOut:
        sup, _, exp_dt = SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        sv = db.scalar(
            select(AnveshanScholarSupervision).where(
                AnveshanScholarSupervision.id == supervision_id,
                AnveshanScholarSupervision.supervisor_id == sup.id,
            )
        )
        if sv is None:
            raise PhdNotFoundError("Supervision link not found for this supervisor.")
        sv.completion_status_override = payload.completion_status
        sv.completion_year_override = (
            payload.completion_year if payload.completion_status == "COMPLETE" else None
        )
        cls._ensure_supervisor_self_published(db, sup)
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SCHOLAR_COMPLETION_UPDATED",
            actor_user_id=None,
            entity_id=sv.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "completion_status": sv.completion_status_override,
                "completion_year": sv.completion_year_override,
            },
        )
        db.commit()
        return cls._build_workspace(db, sup=sup, session_expires_at=exp_dt)
