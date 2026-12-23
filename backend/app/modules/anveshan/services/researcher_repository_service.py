"""
Centralized ANVESHAN Researcher Repository Service.

Unifies read, search, analytics, full 9-section Researcher Profile assembly,
and faculty superannuation override governance across all three institutional
categories:
- Research Scholars (`applicant_profiles` + `sama_phd_candidates` + `users`)
- Supervisors (`sama_phd_supervisors` with `faculty_category = 'SUPERVISOR'`)
- Faculty Researchers (`sama_phd_supervisors` with `faculty_category = 'FACULTY_RESEARCHER'`)

Strictly preserves separate identities for Scholars and Faculty without
ever merging entities by name alone or auto-importing SAMIKSHA CMS authors.
"""
from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.modules.anveshan.models import (
    AnveshanPublicProfile,
    AnveshanSuperannuationOverrideHistory,
)
from app.modules.anveshan.schemas import (
    ResearcherProfileFullOut,
    ResearcherRepositoryAnalyticsOut,
    SuperannuationHistoryItemOut,
    SuperannuationOverrideRequest,
    UnifiedRepositoryCountsOut,
    UnifiedResearcherItemOut,
)
from app.modules.anveshan.scopus_models import (
    AnveshanScopusLinkHistory,
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    AnveshanScopusSyncLog,
    ScopusVerificationStatus,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.anveshan.services.scholar_service import AnveshanScholarService
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdNotFoundError,
    PhdPermissionError,
    PhdRegistryService,
    PhdValidationError,
)
from app.modules.sama_veda.phd.services.superannuation_policy import (
    calculate_superannuation_date,
    is_dob_review_flagged,
)


def _norm_category(raw: str) -> str:
    val = (raw or "").strip().upper()
    if val in {"SCHOLAR", "RESEARCH_SCHOLAR", "SCHOLARS"}:
        return "SCHOLAR"
    if val in {"SUPERVISOR", "SUPERVISORS"}:
        return "SUPERVISOR"
    if val in {"FACULTY_RESEARCHER", "FACULTY_RESEARCHERS", "FACULTY"}:
        return "FACULTY_RESEARCHER"
    raise PhdValidationError(f"Unsupported researcher category '{raw}'.")


def _norm_visibility(raw: str) -> str:
    val = (raw or "").strip().upper()
    if val in {"ALL", "PUBLIC", "PRIVATE", "NOT_CONFIGURED"}:
        return val
    raise PhdValidationError(
        f"Unsupported visibility filter '{raw}'. Permitted values: ALL, PUBLIC, PRIVATE, NOT_CONFIGURED."
    )


class AnveshanResearcherService:
    """Service powering ANVESHAN Centralized Researcher Repository, profiles, and analytics."""

    @classmethod
    def list_researchers(
        cls,
        db: Session,
        *,
        category: Optional[str] = None,
        search: Optional[str] = None,
        department: Optional[str] = None,
        designation: Optional[str] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        research_area: Optional[str] = None,
        scopus_status: Optional[str] = None,
        visibility: Optional[str] = None,
        active_only: Optional[bool] = None,
        include_incomplete: bool = False,
        include_governance_metadata: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        vis_filter = _norm_visibility(visibility) if (visibility and visibility.strip()) else "ALL"
        if vis_filter != "ALL" and not include_governance_metadata:
            raise PhdPermissionError(
                "Visibility governance filtering is restricted to SHODHSETU Research Managers."
            )
        bundles, sch_stats = AnveshanScholarService._build_universe_and_stats(
            db, include_incomplete=include_incomplete
        )
        buckets = AnveshanScholarService._compute_supervisor_buckets(bundles)
        supervisors = list(db.scalars(select(PhdSupervisor)).all())
        sup_outs = PhdRegistryService.serialize_supervisors(db, supervisors)

        scopus_profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        scopus_by_sup: Dict[uuid.UUID, AnveshanScopusProfile] = {
            p.supervisor_id: p for p in scopus_profiles if p.supervisor_id is not None
        }
        scopus_by_ap: Dict[uuid.UUID, AnveshanScopusProfile] = {
            p.applicant_profile_id: p for p in scopus_profiles if p.applicant_profile_id is not None
        }
        scopus_by_cand: Dict[uuid.UUID, AnveshanScopusProfile] = {
            p.phd_candidate_id: p for p in scopus_profiles if p.phd_candidate_id is not None
        }
        scopus_by_user: Dict[uuid.UUID, AnveshanScopusProfile] = {
            p.user_id: p for p in scopus_profiles if p.user_id is not None
        }

        pub_by_sup: Dict[uuid.UUID, AnveshanPublicProfile] = {
            pp.supervisor_id: pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type in ("SUPERVISOR", "FACULTY_RESEARCHER") and pp.supervisor_id is not None
        }

        all_items: List[UnifiedResearcherItemOut] = []

        # 1. Faculty items (Supervisors & Faculty Researchers)
        for sup_raw, sup in zip(supervisors, sup_outs):
            cat = "FACULTY_RESEARCHER" if sup_raw.faculty_category == "FACULTY_RESEARCHER" else "SUPERVISOR"
            sc = scopus_by_sup.get(sup.id)
            pub = pub_by_sup.get(sup.id)
            bkt = buckets.get(sup.id)
            active_count = len(bkt["current"]) if bkt else 0
            if include_governance_metadata:
                has_pub = pub is not None
                vis_status = (
                    "NOT_CONFIGURED"
                    if pub is None
                    else ("PUBLIC" if pub.is_public_visible else "PRIVATE")
                )
                missing_fields: List[str] = []
                qual_val = (
            sup_raw.academic_qualifications
            if sup_raw.academic_qualifications is not None
            else (pub.academic_qualifications if pub else None)
            or ""
        ).strip()
                int_val = ((pub.research_interests if pub else None) or sup_raw.research_interests or "").strip()
                if not qual_val:
                    missing_fields.append("academic_qualifications")
                if not int_val:
                    missing_fields.append("research_interests")
                if pub is None:
                    missing_fields.append("public_profile")
            else:
                has_pub = None
                vis_status = None
                missing_fields = []
            all_items.append(
                UnifiedResearcherItemOut(
                    category=cat,  # type: ignore[arg-type]
                    entity_id=str(sup.id),
                    full_name=sup.full_name,
                    institutional_id=sup.employee_or_faculty_code,
                    designation_or_status=sup.designation or ("Research Supervisor" if cat == "SUPERVISOR" else "Faculty Researcher"),
                    department_or_subject=", ".join(sup.subject_names) if sup.subject_names else sup.subject_name,
                    subject_ids=[str(sid) for sid in sup.subject_ids],
                    subject_names=list(sup.subject_names),
                    research_centre_id=str(sup.research_centre_id) if sup.research_centre_id else None,
                    research_centre_name=sup.research_centre_name,
                    campus_or_college=sup.campus_or_college or sup.research_centre_campus,
                    research_area_or_topic=sup.research_interests or sup.research_expertise,
                    active_scholars_count=active_count,
                    scopus_verification_status=sc.verification_status if sc else "UNLINKED",
                    verified_scopus_id=sc.verified_scopus_id if sc else None,
                    pending_scopus_id=(sc.pending_review_scopus_id or sc.candidate_submitted_scopus_id) if sc else None,
                    total_publications=sc.total_publications if sc else None,
                    total_citations=sc.total_citations if sc else None,
                    h_index=sc.h_index if sc else None,
                    is_active=sup.is_active,
                    is_public_visible=bool(pub.is_public_visible) if pub else False,
                    has_public_profile=has_pub,
                    public_visibility_status=vis_status,  # type: ignore[arg-type]
                    missing_public_fields=missing_fields,
                    public_slug=pub.public_slug if pub else None,
                    superannuation_review_required=bool(sup_raw.superannuation_review_required),
                    effective_superannuation_date=sup_raw.effective_superannuation_date or sup_raw.date_of_superannuation,
                    photo_url=sup_raw.photo_url or (pub.public_photo_url if pub else None),
                    updated_at=sup_raw.updated_at,
                )
            )

        # 2. Research Scholars (strictly separate identity)
        for b in bundles:
            it = b.item
            sc = (
                (scopus_by_ap.get(it.applicant_profile_id) if it.applicant_profile_id else None)
                or (scopus_by_cand.get(it.phd_candidate_id) if it.phd_candidate_id else None)
                or (scopus_by_user.get(it.user_id) if it.user_id else None)
            )
            all_items.append(
                UnifiedResearcherItemOut(
                    category="SCHOLAR",
                    entity_id=it.scholar_id,
                    full_name=it.scholar_name,
                    institutional_id=it.registration_number or it.university_roll_number,
                    record_source=it.record_source,
                    designation_or_status=it.research_status,
                    department_or_subject=it.department or it.subject_name,
                    research_centre_id=str(it.research_centre_id) if it.research_centre_id else None,
                    research_centre_name=it.research_centre_name,
                    campus_or_college=it.campus_or_college,
                    research_area_or_topic=it.research_title or it.research_area,
                    supervisor_name=it.supervisor_name,
                    active_scholars_count=0,
                    scopus_verification_status=it.scopus_verification_status,
                    verified_scopus_id=it.verified_scopus_id,
                    pending_scopus_id=it.pending_review_scopus_id,
                    total_publications=sc.total_publications if sc else None,
                    total_citations=sc.total_citations if sc else None,
                    h_index=sc.h_index if sc else None,
                    is_active=it.is_active and it.account_status not in {"DELETED", "SUSPENDED", "INACTIVE"},
                    is_public_visible=it.is_public_visible,
                    public_slug=it.public_slug,
                    photo_url=it.profile_photo_url,
                )
            )

        summary = UnifiedRepositoryCountsOut(
            total_researchers=len(all_items),
            total_research_scholars=sum(1 for r in all_items if r.category == "SCHOLAR"),
            active_research_scholars=sch_stats["active_research_scholars"],
            inactive_research_scholars=sch_stats["inactive_research_scholars"],
            pending_incomplete_records=sch_stats["pending_incomplete_records"],
            excluded_closed_phd_candidates=sch_stats["excluded_closed_phd_candidates"],
            total_supervisors=sum(1 for r in all_items if r.category == "SUPERVISOR"),
            total_faculty_researchers=sum(1 for r in all_items if r.category == "FACULTY_RESEARCHER"),
            active_researchers=sum(1 for r in all_items if r.is_active),
            verified_scopus_profiles=sum(
                1 for r in all_items if r.scopus_verification_status == ScopusVerificationStatus.VERIFIED.value
            ),
        )

        available_departments = sorted(
            {r.department_or_subject.strip() for r in all_items if r.department_or_subject and r.department_or_subject.strip()}
        )
        available_designations = sorted(
            {
                r.designation_or_status.strip()
                for r in all_items
                if r.category != "SCHOLAR" and r.designation_or_status and r.designation_or_status.strip()
            }
        )
        available_research_areas = sorted(
            {
                r.research_area_or_topic.strip()[:120]
                for r in all_items
                if r.research_area_or_topic and r.research_area_or_topic.strip()
            }
        )[:40]

        filtered = all_items
        if category and category.strip() and category.strip().upper() != "ALL":
            cat_filter = _norm_category(category)
            filtered = [r for r in filtered if r.category == cat_filter]
        if active_only is not None:
            filtered = [r for r in filtered if r.is_active is active_only]
        if department and department.strip():
            dep_q = department.strip().lower()
            filtered = [r for r in filtered if dep_q in (r.department_or_subject or "").lower()]
        if designation and designation.strip():
            des_q = designation.strip().lower()
            filtered = [r for r in filtered if des_q in (r.designation_or_status or "").lower()]
        if research_centre_id is not None:
            rc_str = str(research_centre_id)
            filtered = [r for r in filtered if r.research_centre_id == rc_str]
        if research_area and research_area.strip():
            area_q = research_area.strip().lower()
            filtered = [r for r in filtered if area_q in (r.research_area_or_topic or "").lower()]
        if scopus_status and scopus_status.strip() and scopus_status.strip().upper() != "ALL":
            st_u = scopus_status.strip().upper()
            filtered = [r for r in filtered if r.scopus_verification_status == st_u]
        if vis_filter != "ALL":
            filtered = [
                r
                for r in filtered
                if r.category == "SUPERVISOR" and r.public_visibility_status == vis_filter
            ]
        if search and search.strip():
            q = search.strip().lower()
            filtered = [
                r
                for r in filtered
                if q in r.full_name.lower()
                or q in (r.institutional_id or "").lower()
                or q in (r.department_or_subject or "").lower()
                or q in (r.designation_or_status or "").lower()
                or q in (r.research_centre_name or "").lower()
                or q in (r.research_area_or_topic or "").lower()
                or q in (r.verified_scopus_id or "").lower()
                or q in (r.pending_scopus_id or "").lower()
            ]

        filtered.sort(key=lambda r: (0 if r.is_active else 1, r.full_name.lower()))
        total = len(filtered)
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
        offset = (page - 1) * page_size
        page_items = filtered[offset : offset + page_size]

        return {
            "items": page_items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "summary": summary,
            "available_departments": available_departments,
            "available_designations": available_designations,
            "available_research_areas": available_research_areas,
        }

    @classmethod
    def get_researcher_full_profile(
        cls,
        db: Session,
        *,
        category: str,
        entity_id: uuid.UUID,
    ) -> ResearcherProfileFullOut:
        cat = _norm_category(category)
        if cat in {"SUPERVISOR", "FACULTY_RESEARCHER"}:
            return cls._assemble_faculty_profile(db, entity_id)
        return cls._assemble_scholar_profile(db, entity_id)

    @classmethod
    def _assemble_faculty_profile(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> ResearcherProfileFullOut:
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
        if sup is None:
            raise PhdNotFoundError(f"Faculty researcher '{supervisor_id}' not found.")

        detail = AnveshanScholarService.get_enriched_supervisor_detail(db, sup.id)
        cat = "FACULTY_RESEARCHER" if sup.faculty_category == "FACULTY_RESEARCHER" else "SUPERVISOR"
        sc_detail = AnveshanScopusService.get_supervisor_scopus_detail(db, sup.id)
        pub_settings = AnveshanPublicRepositoryService.get_manager_public_settings(
            db, target_type=cat, target_id=sup.id
        )
        sup_hist = list(
            db.scalars(
                select(AnveshanSuperannuationOverrideHistory)
                .where(AnveshanSuperannuationOverrideHistory.supervisor_id == sup.id)
                .order_by(AnveshanSuperannuationOverrideHistory.created_at.desc())
            ).all()
        )
        audit_logs = list(
            db.scalars(
                select(AuditLog)
                .where(
                    AuditLog.entity_id == str(sup.id),
                    AuditLog.module.in_(["ANVESHAN", "ANVESHAN_SCOPUS", "ANVESHAN_PUBLIC", "SAMA_PHD"]),
                )
                .order_by(AuditLog.created_at.desc())
                .limit(30)
            ).all()
        )

        sc_prof = sc_detail
        activity: List[Dict[str, Any]] = []
        for log in sc_detail.sync_logs:
            activity.append(
                {
                    "timestamp": log.started_at,
                    "kind": "SCOPUS_SYNC",
                    "title": f"Scopus {log.trigger_type} — {log.status}",
                    "details": log.error_message or f"Fetched {log.publications_fetched} publications",
                    "actor": None,
                }
            )
        for lh in sc_detail.link_history:
            activity.append(
                {
                    "timestamp": lh.created_at,
                    "kind": "SCOPUS_LINK",
                    "title": f"Scopus ID {lh.action_type}",
                    "details": lh.reason or f"ID: {lh.new_scopus_id or lh.previous_scopus_id or '—'}",
                    "actor": None,
                }
            )
        for sh in sup_hist:
            activity.append(
                {
                    "timestamp": sh.created_at,
                    "kind": "SUPERANNUATION",
                    "title": f"Superannuation {sh.event_type}",
                    "details": f"Effective {sh.new_effective_date.isoformat()} — {sh.reason}",
                    "actor": str(sh.changed_by_user_id) if sh.changed_by_user_id else None,
                }
            )
        for al in audit_logs:
            activity.append(
                {
                    "timestamp": al.created_at,
                    "kind": "AUDIT",
                    "title": al.action,
                    "details": str((al.details or {}).get("reason") or (al.details or {}).get("new_category") or ""),
                    "actor": str(al.user_id) if al.user_id else None,
                }
            )
        activity.sort(key=lambda a: a.get("timestamp") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

        raw_sc_prof = next(
            (sp for sp in db.scalars(select(AnveshanScopusProfile)).all() if sp.supervisor_id == sup.id),
            None,
        )
        scopus_indexed_count, total_all_count = AnveshanScopusService.compute_researcher_publication_counts(
            db,
            scopus_prof=raw_sc_prof,
            supervisor_id=sup.id,
            scopus_permitted=sc_prof.verification_status == ScopusVerificationStatus.VERIFIED.value,
        )

        return ResearcherProfileFullOut(
            category=cat,  # type: ignore[arg-type]
            entity_id=str(sup.id),
            full_name=sup.full_name,
            is_active=sup.is_active,
            overview={
                "category": cat,
                "full_name": sup.full_name,
                "designation": sup.designation,
                "institutional_id": sup.employee_or_faculty_code,
                "department_or_subject": ", ".join(detail.subject_names) if detail.subject_names else detail.subject_name,
                "research_centre_id": str(sup.research_centre_id) if sup.research_centre_id else None,
                "research_centre_name": detail.research_centre_name,
                "campus_or_college": detail.campus_or_college or detail.research_centre_campus,
                "photo_url": sup.photo_url or (pub_settings.public_photo_url if pub_settings else None),
                "is_active": sup.is_active,
                "scopus_verification_status": sc_prof.verification_status,
                "verified_scopus_id": sc_prof.verified_scopus_id,
                "is_public_visible": pub_settings.is_public_visible,
                "public_slug": pub_settings.public_slug,
            },
            institutional_info={
                "employee_or_faculty_code": sup.employee_or_faculty_code,
                "designation": sup.designation,
                "faculty_category": cat,
                "email": sup.email,
                "phone": sup.phone,
                "date_of_birth": sup.date_of_birth.isoformat() if sup.date_of_birth else None,
                "date_of_superannuation": sup.date_of_superannuation.isoformat() if sup.date_of_superannuation else None,
                "calculated_superannuation_date": sup.calculated_superannuation_date.isoformat() if sup.calculated_superannuation_date else None,
                "effective_superannuation_date": (sup.effective_superannuation_date or sup.date_of_superannuation).isoformat()
                if (sup.effective_superannuation_date or sup.date_of_superannuation)
                else None,
                "is_superannuation_overridden": sup.is_superannuation_overridden,
                "superannuation_override_reason": sup.superannuation_override_reason,
                "superannuation_override_at": sup.superannuation_override_at.isoformat() if sup.superannuation_override_at else None,
                "superannuation_review_required": sup.superannuation_review_required,
                "superannuation_history": [
                    SuperannuationHistoryItemOut.model_validate(h).model_dump() for h in sup_hist
                ],
                "subject_id": str(sup.subject_id) if sup.subject_id else None,
                "subject_name": detail.subject_name,
                "subject_ids": [str(sid) for sid in detail.subject_ids],
                "subject_names": list(detail.subject_names),
                "research_centre_id": str(sup.research_centre_id) if sup.research_centre_id else None,
                "research_centre_name": detail.research_centre_name,
                "campus_or_college": detail.campus_or_college,
                "affiliation_name": sup.affiliation_name,
            },
            research_interests_expertise={
                "academic_qualifications": sup.academic_qualifications,
                "research_expertise": sup.research_expertise,
                "research_interests": sup.research_interests,
                "scopus_subject_areas": list(sc_prof.scopus_subject_areas or []),
            },
            scopus_profile=sc_prof.model_dump(),
            publications=[p.model_dump() for p in sc_detail.publications],
            research_metrics={
                "total_publications": sc_prof.total_publications,
                "scopus_indexed_publications": scopus_indexed_count,
                "total_all_publications": total_all_count,
                "total_citations": sc_prof.total_citations,
                "h_index": sc_prof.h_index,
                "last_successful_sync_at": sc_prof.last_successful_sync_at.isoformat() if sc_prof.last_successful_sync_at else None,
                "citation_count_by_year": {str(t.year): (t.citations or 0) for t in (sc_prof.yearly_trends or [])},
                "metrics_entitlement_status": sc_prof.metrics_entitlement_status,
                "attribution": sc_prof.attribution,
            },
            supervision={
                "applicable": True,
                "metrics": detail.scholar_metrics.model_dump(),
                "currently_guided_scholars": [s.model_dump() for s in detail.currently_guided_scholars],
                "completed_scholars": [s.model_dump() for s in detail.completed_scholars],
                "previously_guided_scholars": [s.model_dump() for s in detail.previously_guided_scholars],
            },
            verification_visibility={
                "scopus_verification_status": sc_prof.verification_status,
                "is_scopus_public_enabled": sc_prof.is_public_enabled,
                "public_settings": pub_settings.model_dump(),
            },
            activity_sync_history=activity,
        )

    @classmethod
    def _assemble_scholar_profile(
        cls, db: Session, scholar_id: uuid.UUID
    ) -> ResearcherProfileFullOut:
        detail = AnveshanScholarService.get_scholar_detail(db, scholar_id)
        sid = uuid.UUID(detail.scholar_id)
        sc_detail = AnveshanScopusService.get_scholar_scopus_detail(db, sid)
        pub_settings = AnveshanPublicRepositoryService.get_manager_public_settings(
            db, target_type="SCHOLAR", target_id=sid
        )
        sc_prof = sc_detail
        activity: List[Dict[str, Any]] = []
        for log in sc_detail.sync_logs:
            activity.append(
                {
                    "timestamp": log.started_at,
                    "kind": "SCOPUS_SYNC",
                    "title": f"Scopus {log.trigger_type} — {log.status}",
                    "details": log.error_message or f"Fetched {log.publications_fetched} publications",
                    "actor": None,
                }
            )
        for lh in sc_detail.link_history:
            activity.append(
                {
                    "timestamp": lh.created_at,
                    "kind": "SCOPUS_LINK",
                    "title": f"Scopus ID {lh.action_type}",
                    "details": lh.reason or f"ID: {lh.new_scopus_id or lh.previous_scopus_id or '—'}",
                    "actor": None,
                }
            )
        activity.sort(key=lambda a: a.get("timestamp") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

        raw_sch_sc_prof = (
            next(
                (sp for sp in db.scalars(select(AnveshanScopusProfile)).all() if sp.id == sc_prof.profile_id),
                None,
            )
            if sc_prof.profile_id
            else None
        )
        sch_scopus_indexed, sch_total_all = AnveshanScopusService.compute_researcher_publication_counts(
            db,
            scopus_prof=raw_sch_sc_prof,
            supervisor_id=raw_sch_sc_prof.supervisor_id if raw_sch_sc_prof else None,
            scopus_permitted=sc_prof.verification_status == ScopusVerificationStatus.VERIFIED.value,
        )

        return ResearcherProfileFullOut(
            category="SCHOLAR",
            entity_id=detail.scholar_id,
            full_name=detail.scholar_name,
            is_active=detail.is_active and detail.account_status not in {"DELETED", "SUSPENDED", "INACTIVE"},
            overview={
                "category": "SCHOLAR",
                "full_name": detail.scholar_name,
                "research_status": detail.research_status,
                "institutional_id": detail.registration_number or detail.university_roll_number,
                "department_or_subject": detail.department or detail.subject_name,
                "research_centre_id": str(detail.research_centre_id) if detail.research_centre_id else None,
                "research_centre_name": detail.research_centre_name,
                "campus_or_college": detail.campus_or_college,
                "photo_url": detail.profile_photo_url,
                "is_active": detail.is_active,
                "scopus_verification_status": sc_prof.verification_status,
                "verified_scopus_id": sc_prof.verified_scopus_id,
                "is_public_visible": pub_settings.is_public_visible,
                "public_slug": pub_settings.public_slug,
            },
            institutional_info={
                "scholar_id": detail.scholar_id,
                "applicant_profile_id": str(detail.applicant_profile_id) if detail.applicant_profile_id else None,
                "phd_candidate_id": str(detail.phd_candidate_id) if detail.phd_candidate_id else None,
                "record_source": detail.record_source,
                "account_status": detail.account_status,
                "registration_number": detail.registration_number,
                "university_roll_number": detail.university_roll_number,
                "email": detail.email,
                "contact_number": detail.contact_number,
                "department": detail.department,
                "subject_id": str(detail.subject_id) if detail.subject_id else None,
                "subject_name": detail.subject_name,
                "research_centre_id": str(detail.research_centre_id) if detail.research_centre_id else None,
                "research_centre_name": detail.research_centre_name,
                "campus_or_college": detail.campus_or_college,
                "registration_date": detail.registration_date.isoformat() if detail.registration_date else None,
                "award_or_completion_date": detail.award_or_completion_date.isoformat() if detail.award_or_completion_date else None,
                "research_status": detail.research_status,
                "phd_case_code": detail.phd_case_code,
                "phd_workflow_stage": detail.phd_workflow_stage,
                "research_mode": detail.research_mode,
            },
            research_interests_expertise={
                "research_title": detail.research_title,
                "research_area": detail.research_area,
                "scopus_subject_areas": list(sc_prof.scopus_subject_areas or []),
            },
            scopus_profile=sc_prof.model_dump(),
            publications=[p.model_dump() for p in sc_detail.publications],
            research_metrics={
                "total_publications": sc_prof.total_publications,
                "scopus_indexed_publications": sch_scopus_indexed,
                "total_all_publications": sch_total_all,
                "total_citations": sc_prof.total_citations,
                "h_index": sc_prof.h_index,
                "last_successful_sync_at": sc_prof.last_successful_sync_at.isoformat() if sc_prof.last_successful_sync_at else None,
                "citation_count_by_year": {str(t.year): (t.citations or 0) for t in (sc_prof.yearly_trends or [])},
                "metrics_entitlement_status": sc_prof.metrics_entitlement_status,
                "attribution": sc_prof.attribution,
            },
            supervision={
                "applicable": True,
                "current_supervisor_id": str(detail.supervisor_id) if detail.supervisor_id else None,
                "current_supervisor_name": detail.supervisor_name,
                "current_supervisor_designation": detail.supervisor_designation,
                "current_supervisor_email": detail.supervisor_email,
                "current_supervisor_code": detail.supervisor_code,
                "co_supervisor_name": detail.co_supervisor_name,
                "supervisor_assigned_from": detail.supervisor_assigned_from.isoformat() if detail.supervisor_assigned_from else None,
                "supervision_history": [h.model_dump() for h in detail.supervision_history],
            },
            verification_visibility={
                "scopus_verification_status": sc_prof.verification_status,
                "is_scopus_public_enabled": sc_prof.is_public_enabled,
                "public_settings": pub_settings.model_dump(),
            },
            activity_sync_history=activity,
        )

    @classmethod
    def override_faculty_superannuation(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: SuperannuationOverrideRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ResearcherProfileFullOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may override superannuation dates.")
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
        if sup is None:
            raise PhdNotFoundError(f"Faculty researcher '{supervisor_id}' not found.")
        if sup.date_of_birth is not None and payload.override_date <= sup.date_of_birth:
            raise PhdValidationError("Overridden superannuation date must be after Date of Birth.")

        prev_calc = sup.calculated_superannuation_date or calculate_superannuation_date(sup.date_of_birth)
        prev_eff = sup.effective_superannuation_date or sup.date_of_superannuation
        now_ts = datetime.now(timezone.utc)

        sup.calculated_superannuation_date = prev_calc
        sup.effective_superannuation_date = payload.override_date
        sup.date_of_superannuation = payload.override_date
        sup.is_superannuation_overridden = True
        sup.superannuation_override_reason = payload.reason
        sup.superannuation_override_by_user_id = actor.user_id
        sup.superannuation_override_at = now_ts
        sup.superannuation_review_required = False

        db.add(
            AnveshanSuperannuationOverrideHistory(
                supervisor_id=sup.id,
                event_type="MANUAL_OVERRIDE",
                previous_dob=sup.date_of_birth,
                new_dob=sup.date_of_birth,
                previous_calculated_date=prev_calc,
                new_calculated_date=prev_calc,
                previous_effective_date=prev_eff,
                new_effective_date=payload.override_date,
                reason=payload.reason,
                changed_by_user_id=actor.user_id,
            )
        )
        db.add(
            AuditLog(
                id=uuid.uuid4(),
                user_id=actor.user_id,
                action="FACULTY_SUPERANNUATION_OVERRIDDEN",
                module="ANVESHAN",
                entity_name="sama_phd_supervisors",
                entity_id=str(sup.id),
                details={
                    "previous_effective_date": prev_eff.isoformat() if prev_eff else None,
                    "new_effective_date": payload.override_date.isoformat(),
                    "reason": payload.reason,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
            )
        )
        db.commit()
        return cls._assemble_faculty_profile(db, sup.id)

    @classmethod
    def clear_faculty_superannuation_override(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ResearcherProfileFullOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may clear superannuation overrides.")
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
        if sup is None:
            raise PhdNotFoundError(f"Faculty researcher '{supervisor_id}' not found.")
        calc_date = calculate_superannuation_date(sup.date_of_birth)
        if calc_date is None:
            raise PhdValidationError("Cannot restore auto-calculated superannuation date without Date of Birth.")

        prev_eff = sup.effective_superannuation_date or sup.date_of_superannuation
        sup.calculated_superannuation_date = calc_date
        sup.effective_superannuation_date = calc_date
        sup.date_of_superannuation = calc_date
        sup.is_superannuation_overridden = False
        sup.superannuation_override_reason = None
        sup.superannuation_override_by_user_id = None
        sup.superannuation_override_at = None
        sup.superannuation_review_required = is_dob_review_flagged(sup.date_of_birth)

        db.add(
            AnveshanSuperannuationOverrideHistory(
                supervisor_id=sup.id,
                event_type="OVERRIDE_CLEARED",
                previous_dob=sup.date_of_birth,
                new_dob=sup.date_of_birth,
                previous_calculated_date=calc_date,
                new_calculated_date=calc_date,
                previous_effective_date=prev_eff,
                new_effective_date=calc_date,
                reason="Manual override cleared; restored 62-year institutional calculation",
                changed_by_user_id=actor.user_id,
            )
        )
        db.commit()
        return cls._assemble_faculty_profile(db, sup.id)

    @classmethod
    def get_repository_analytics(cls, db: Session) -> ResearcherRepositoryAnalyticsOut:
        res_data = cls.list_researchers(db, page=1, page_size=10000)
        items: List[UnifiedResearcherItemOut] = res_data["items"]
        summary: UnifiedRepositoryCountsOut = res_data["summary"]

        scopus_profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        verified_profiles = [
            p for p in scopus_profiles if p.verification_status == ScopusVerificationStatus.VERIFIED.value
        ]
        pending_count = sum(
            1 for p in scopus_profiles if p.verification_status == ScopusVerificationStatus.PENDING_VERIFICATION.value
        )
        public_enabled = sum(
            1 for pp in db.scalars(select(AnveshanPublicProfile)).all() if pp.is_public_visible
        )

        # Strictly deduplicate publications and citations across shared researcher identities
        pub_links = list(
            db.scalars(
                select(AnveshanScopusPublicationLink).where(
                    AnveshanScopusPublicationLink.is_active.is_(True)
                )
            ).all()
        )
        verified_prof_ids = {p.id for p in verified_profiles}
        linked_pub_ids = {lnk.publication_id for lnk in pub_links if lnk.scopus_profile_id in verified_prof_ids}
        pubs_by_id = {
            p.id: p
            for p in db.scalars(select(AnveshanScopusPublication)).all()
            if p.id in linked_pub_ids
        }
        dedup_pubs: Dict[str, AnveshanScopusPublication] = {}
        synced_prof_ids: Set[uuid.UUID] = set()
        for lnk in pub_links:
            if lnk.scopus_profile_id in verified_prof_ids:
                synced_prof_ids.add(lnk.scopus_profile_id)
        for p in pubs_by_id.values():
            key = (p.scopus_eid or (p.doi or "").lower() or f"{(p.title or '').strip().lower()}:{p.publication_year or ''}").strip()
            if key and key not in dedup_pubs:
                dedup_pubs[key] = p

        dedup_pub_count = len(dedup_pubs)
        dedup_cite_count = sum(int(p.cited_by_count or 0) for p in dedup_pubs.values())

        # Include verified profiles that have summary counts but haven't synced individual pub rows yet
        # (deduplicated by verified_scopus_id so shared identities are counted once).
        seen_scopus_ids: Set[str] = {
            (p.verified_scopus_id or "").strip()
            for p in verified_profiles
            if p.id in synced_prof_ids and p.verified_scopus_id
        }
        for p in verified_profiles:
            sid = (p.verified_scopus_id or "").strip()
            if not sid or sid in seen_scopus_ids:
                continue
            seen_scopus_ids.add(sid)
            dedup_pub_count += int(p.total_publications or 0)
            dedup_cite_count += int(p.total_citations or 0)

        dept_map: Dict[str, Dict[str, Any]] = {}
        rc_map: Dict[str, Dict[str, Any]] = {}
        for r in items:
            dname = (r.department_or_subject or "Unassigned Department").strip()
            d_entry = dept_map.setdefault(
                dname,
                {"name": dname, "scholars": 0, "supervisors": 0, "faculty_researchers": 0, "total": 0},
            )
            d_entry["total"] += 1
            if r.category == "SCHOLAR":
                d_entry["scholars"] += 1
            elif r.category == "SUPERVISOR":
                d_entry["supervisors"] += 1
            else:
                d_entry["faculty_researchers"] += 1

            if r.research_centre_id:
                cid = r.research_centre_id
                cname = (r.research_centre_name or "Unassigned / Pending Centre").strip()
            else:
                cid = "unassigned"
                cname = "Unassigned / Pending Centre"
            c_entry = rc_map.setdefault(
                cid,
                {"id": r.research_centre_id, "name": cname, "scholars": 0, "supervisors": 0, "faculty_researchers": 0, "total": 0},
            )
            c_entry["total"] += 1
            if r.category == "SCHOLAR":
                c_entry["scholars"] += 1
            elif r.category == "SUPERVISOR":
                c_entry["supervisors"] += 1
            else:
                c_entry["faculty_researchers"] += 1

        by_dept = sorted(dept_map.values(), key=lambda x: x["total"], reverse=True)
        by_rc = sorted(rc_map.values(), key=lambda x: x["total"], reverse=True)

        return ResearcherRepositoryAnalyticsOut(
            total_researchers=summary.total_researchers,
            total_research_scholars=summary.total_research_scholars,
            active_research_scholars=summary.active_research_scholars,
            inactive_research_scholars=summary.inactive_research_scholars,
            pending_incomplete_records=summary.pending_incomplete_records,
            excluded_closed_phd_candidates=summary.excluded_closed_phd_candidates,
            total_supervisors=summary.total_supervisors,
            total_faculty_researchers=summary.total_faculty_researchers,
            active_researchers=summary.active_researchers,
            inactive_researchers=max(0, summary.total_researchers - summary.active_researchers),
            verified_scopus_profiles=len({(p.verified_scopus_id or str(p.id)) for p in verified_profiles}),
            pending_scopus_verifications=pending_count,
            public_profiles_enabled=public_enabled,
            deduplicated_publications_count=dedup_pub_count,
            deduplicated_citations_count=dedup_cite_count,
            by_department=by_dept,
            by_research_centre=by_rc,
            superannuation_review_alerts=sum(1 for r in items if r.superannuation_review_required),
        )
