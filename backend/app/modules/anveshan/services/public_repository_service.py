"""
ANVESHAN Public Research Directory & Repository Service.

Serves strictly privacy-filtered, Manager-approved public data for:
- Public Supervisor Directory & individual profile pages
- Public Research Scholars Directory & individual profile pages
- Active Research Centres overview
- ANVESHAN Public Repository (Overview, Directories, Centres, Publications, Scopus Profiles, Highlights)
- Manager public visibility & optional public field review/approval controls

Reuses existing canonical models (`sama_phd_supervisors`, `sama_phd_research_centres`,
`applicant_profiles`, `sama_phd_candidates`, `anveshan_scopus_*`, `sama_research_publications`,
`sama_researcher_spotlights`) without duplicating researcher or supervisor records.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.audit import AuditLog
from app.models.user import User
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
    SupervisorDocumentKind,
    SupervisorDocumentReviewStatus,
    is_cv_version_publicly_verified,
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
from app.modules.anveshan.profile_extended_schemas import (
    extract_youtube_video_id,
)
from app.modules.anveshan.profile_extended_schemas import build_vidwan_url
from app.modules.anveshan.public_schemas import (
    ManagerGovernanceDocumentSummaryOut,
    ManagerPublicSettingsOut,
    ManagerPublicSettingsUpdate,
    ManagerSupervisorGovernanceOut,
    PublicAnveshanOverviewOut,
    PublicAnveshanRepositoryOut,
    PublicAssociatedPublicationOut,
    PublicAssociatedScholarOut,
    PublicResearchCentreOut,
    PublicResearchHighlightOut,
    PublicScholarCardOut,
    PublicScholarProfileOut,
    PublicSupervisorCardOut,
    PublicSupervisorProfileOut,
)
from app.modules.anveshan.scopus_models import (
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    ScopusVerificationStatus,
)
from app.modules.anveshan.services.scholar_service import AnveshanScholarService
from app.modules.anveshan.services.scopus_service import (
    SCOPUS_ATTRIBUTION,
    AnveshanScopusService,
    extract_scopus_eid,
    publications_are_duplicate,
)
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.sama_veda.models.author import ResearchAuthor
from app.modules.sama_veda.models.bulletin import ResearchBulletin
from app.modules.sama_veda.models.publication import PublicationAuthor, ResearchPublication
from app.modules.sama_veda.models.spotlight import ResearcherSpotlight
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdNotFoundError,
    PhdPermissionError,
    PhdValidationError,
)


def build_public_slug(full_name: str, entity_id: uuid.UUID) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (full_name or "researcher").lower()).strip("-")
    base = base[:120] or "researcher"
    short_id = str(entity_id).split("-")[0]
    return f"{base}-{short_id}"


def _norm_name(name: Optional[str]) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def _try_parse_uuid(raw: str) -> Optional[uuid.UUID]:
    try:
        return uuid.UUID(str(raw).strip())
    except (ValueError, AttributeError):
        return None


def _audit_public_change(
    db: Session,
    *,
    action: str,
    entity_id: uuid.UUID,
    actor: PhdActorContext,
    audit_meta: RequestAuditMeta,
    details: Dict[str, Any],
) -> None:
    db.add(
        AuditLog(
            id=uuid.uuid4(),
            user_id=actor.user_id,
            action=action,
            module="ANVESHAN_PUBLIC",
            entity_name="anveshan_public_profiles",
            entity_id=str(entity_id),
            details=details,
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
    )


class AnveshanPublicRepositoryService:
    """Service managing public ANVESHAN directories, profiles, repository data, and visibility controls."""

    @staticmethod
    def _find_supervisor_public_row(
        db: Session, supervisor_id: uuid.UUID
    ) -> Optional[AnveshanPublicProfile]:
        stmt = select(AnveshanPublicProfile).where(
            AnveshanPublicProfile.target_type.in_(("SUPERVISOR", "FACULTY_RESEARCHER")),
            AnveshanPublicProfile.supervisor_id == supervisor_id,
        )
        for pp in db.scalars(stmt).all():
            if pp.target_type in ("SUPERVISOR", "FACULTY_RESEARCHER") and pp.supervisor_id == supervisor_id:
                return pp
        return None

    @staticmethod
    def _find_scholar_public_row(
        db: Session, bundle
    ) -> Optional[AnveshanPublicProfile]:
        ap_id = bundle.profile.id if bundle.profile else None
        cand_id = bundle.candidate.id if bundle.candidate else None
        stmt = select(AnveshanPublicProfile).where(AnveshanPublicProfile.target_type == "SCHOLAR")
        for pp in db.scalars(stmt).all():
            if pp.target_type != "SCHOLAR":
                continue
            if ap_id is not None and pp.applicant_profile_id == ap_id:
                return pp
            if cand_id is not None and pp.phd_candidate_id == cand_id:
                return pp
        return None

    @staticmethod
    def is_supervisor_publicly_active(
        db: Session,
        sup: PhdSupervisor,
        user_by_id: Optional[Dict[uuid.UUID, User]] = None,
    ) -> bool:
        """Return True iff the supervisor is active and any linked user account is not suspended/deleted."""
        if not bool(sup.is_active):
            return False
        if sup.user_id is not None:
            user = (
                user_by_id.get(sup.user_id)
                if user_by_id is not None
                else db.scalar(select(User).where(User.id == sup.user_id))
            )
            if user is not None and (
                bool(getattr(user, "is_deleted", False))
                or not bool(getattr(user, "is_active", True))
                or getattr(user, "suspended_at", None) is not None
            ):
                return False
        return True

    @classmethod
    def ensure_supervisor_public_profile(
        cls,
        db: Session,
        sup: PhdSupervisor,
    ) -> AnveshanPublicProfile:
        """
        Transactionally ensure an AnveshanPublicProfile and AnveshanSupervisorProfileDetail
        exist for a Supervisor / Faculty Researcher with automatic public visibility enabled.
        Does NOT commit the session.
        """
        resolved_type = (sup.faculty_category or "SUPERVISOR").upper()
        if resolved_type not in ("SUPERVISOR", "FACULTY_RESEARCHER"):
            resolved_type = "SUPERVISOR"
        existing = cls._find_supervisor_public_row(db, sup.id)
        if existing is not None:
            existing.target_type = resolved_type
            if not existing.public_slug:
                existing.public_slug = build_public_slug(sup.full_name, sup.id)
            existing.is_public_visible = True
            existing.is_photo_public = True
            existing.is_qualifications_public = True
            existing.is_interests_public = True
            existing.is_achievements_public = True
            if sup.photo_url and not existing.public_photo_url:
                existing.public_photo_url = sup.photo_url
            if sup.academic_qualifications is not None and existing.academic_qualifications is None:
                existing.academic_qualifications = sup.academic_qualifications
            if sup.research_interests is not None and existing.research_interests is None:
                existing.research_interests = sup.research_interests
            if sup.research_expertise is not None and existing.research_expertise is None:
                existing.research_expertise = sup.research_expertise
            row = existing
        else:
            row = AnveshanPublicProfile(
                id=uuid.uuid4(),
                target_type=resolved_type,
                supervisor_id=sup.id,
                public_slug=build_public_slug(sup.full_name, sup.id),
                public_photo_url=sup.photo_url,
                academic_qualifications=sup.academic_qualifications,
                research_interests=sup.research_interests,
                research_expertise=sup.research_expertise,
                is_public_visible=True,
                is_photo_public=True,
                is_qualifications_public=True,
                is_interests_public=True,
                is_achievements_public=True,
            )
            db.add(row)
            db.flush()

        detail = db.scalar(
            select(AnveshanSupervisorProfileDetail).where(
                AnveshanSupervisorProfileDetail.supervisor_id == sup.id
            )
        )
        if detail is None:
            detail = AnveshanSupervisorProfileDetail(
                id=uuid.uuid4(),
                supervisor_id=sup.id,
                is_identifiers_public=True,
                is_projects_public=True,
                is_ip_public=True,
                is_awards_public=True,
                is_historical_scholars_public=True,
            )
            db.add(detail)
            db.flush()
        else:
            detail.is_identifiers_public = True
            detail.is_projects_public = True
            detail.is_ip_public = True
            detail.is_awards_public = True
            detail.is_historical_scholars_public = True
        return row

    @classmethod
    def _get_or_create_public_row(
        cls,
        db: Session,
        *,
        target_type: str,
        target_id: uuid.UUID,
    ) -> Tuple[AnveshanPublicProfile, str]:
        if target_type in ("SUPERVISOR", "FACULTY_RESEARCHER"):
            sup = next(
                (s for s in db.scalars(select(PhdSupervisor).where(PhdSupervisor.id == target_id)).all() if s.id == target_id),
                None,
            )
            if sup is None:
                raise PhdNotFoundError("Faculty Researcher / Supervisor not found.")
            row = cls.ensure_supervisor_public_profile(db, sup)
            return row, sup.full_name

        bundle = AnveshanScholarService._find_bundle(db, target_id)
        existing = cls._find_scholar_public_row(db, bundle)
        sch_uuid = uuid.UUID(bundle.item.scholar_id)
        if existing is not None:
            if not existing.public_slug:
                existing.public_slug = build_public_slug(bundle.item.scholar_name, sch_uuid)
            return existing, bundle.item.scholar_name

        ap = bundle.profile
        if ap is None and bundle.user is not None and bundle.candidate is None:
            ap = AnveshanScholarService._ensure_applicant_profile(db, bundle)
        row = AnveshanPublicProfile(
            id=uuid.uuid4(),
            target_type="SCHOLAR",
            applicant_profile_id=ap.id if ap else None,
            phd_candidate_id=bundle.candidate.id if bundle.candidate else None,
            public_slug=build_public_slug(bundle.item.scholar_name, sch_uuid),
            is_public_visible=False,
        )
        db.add(row)
        db.flush()
        return row, bundle.item.scholar_name

    @classmethod
    def get_manager_public_settings(
        cls,
        db: Session,
        *,
        target_type: str,
        target_id: uuid.UUID,
    ) -> ManagerPublicSettingsOut:
        resolved_type = target_type
        if target_type in ("SUPERVISOR", "FACULTY_RESEARCHER"):
            sup = next(
                (s for s in db.scalars(select(PhdSupervisor).where(PhdSupervisor.id == target_id)).all() if s.id == target_id),
                None,
            )
            if sup is None:
                raise PhdNotFoundError("Faculty Researcher / Supervisor not found.")
            row = cls._find_supervisor_public_row(db, sup.id)
            resolved_type = sup.faculty_category or target_type
            display_name = sup.full_name
            default_slug = build_public_slug(sup.full_name, sup.id)
            default_photo = sup.photo_url
            default_qual = sup.academic_qualifications
            default_int = sup.research_interests
            default_exp = sup.research_expertise
        else:
            bundle = AnveshanScholarService._find_bundle(db, target_id)
            row = cls._find_scholar_public_row(db, bundle)
            display_name = bundle.item.scholar_name
            default_slug = build_public_slug(display_name, uuid.UUID(bundle.item.scholar_id))
            default_photo = bundle.item.profile_photo_url
            default_qual = None
            default_int = None
            default_exp = None

        if row is None:
            is_sup_target = resolved_type in ("SUPERVISOR", "FACULTY_RESEARCHER")
            return ManagerPublicSettingsOut(
                target_type=resolved_type,  # type: ignore[arg-type]
                target_id=str(target_id),
                target_name=display_name,
                public_slug=default_slug,
                public_photo_url=default_photo,
                academic_qualifications=default_qual,
                research_interests=default_int,
                research_expertise=default_exp,
                is_public_visible=is_sup_target,
                is_photo_public=is_sup_target,
                is_qualifications_public=is_sup_target,
                is_interests_public=is_sup_target,
                is_achievements_public=is_sup_target,
                is_identifiers_public=True,
                is_projects_public=is_sup_target,
                is_ip_public=is_sup_target,
                is_awards_public=is_sup_target,
                is_historical_scholars_public=is_sup_target,
            )

        detail = (
            db.scalar(
                select(AnveshanSupervisorProfileDetail).where(
                    AnveshanSupervisorProfileDetail.supervisor_id == target_id
                )
            )
            if resolved_type in ("SUPERVISOR", "FACULTY_RESEARCHER")
            else None
        )

        return ManagerPublicSettingsOut(
            target_type=resolved_type,  # type: ignore[arg-type]
            target_id=str(target_id),
            target_name=display_name,
            public_slug=row.public_slug or default_slug,
            is_public_visible=bool(row.is_public_visible),
            public_photo_url=row.public_photo_url or default_photo,
            is_photo_public=bool(row.is_photo_public),
            academic_qualifications=row.academic_qualifications or default_qual,
            is_qualifications_public=bool(row.is_qualifications_public),
            research_interests=row.research_interests or default_int,
            research_expertise=row.research_expertise or default_exp,
            is_interests_public=bool(row.is_interests_public),
            is_co_supervisor_public=bool(row.is_co_supervisor_public),
            research_achievements=row.research_achievements,
            is_achievements_public=bool(row.is_achievements_public),
            public_bio=row.public_bio,
            review_notes=row.review_notes,
            approved_at=row.approved_at,
            is_identifiers_public=bool(detail.is_identifiers_public) if detail else True,
            is_projects_public=bool(detail.is_projects_public) if detail else False,
            is_ip_public=bool(detail.is_ip_public) if detail else False,
            is_awards_public=bool(detail.is_awards_public) if detail else False,
            is_historical_scholars_public=bool(detail.is_historical_scholars_public) if detail else False,
        )

    @classmethod
    def update_manager_public_settings(
        cls,
        db: Session,
        *,
        target_type: str,
        target_id: uuid.UUID,
        payload: ManagerPublicSettingsUpdate,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ManagerPublicSettingsOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may configure public directory visibility."
            )

        fields = payload.model_fields_set
        if target_type in ("SUPERVISOR", "FACULTY_RESEARCHER"):
            sup_auto_public_flags = (
                "is_public_visible",
                "is_photo_public",
                "is_qualifications_public",
                "is_interests_public",
                "is_achievements_public",
                "is_identifiers_public",
                "is_projects_public",
                "is_ip_public",
                "is_awards_public",
                "is_historical_scholars_public",
            )
            if any(f in fields and getattr(payload, f) is False for f in sup_auto_public_flags):
                raise PhdValidationError(
                    "Supervisor and Faculty Researcher profiles and eligible sections are automatically "
                    "public and cannot be set to private. Use administrative suspension to deactivate a profile."
                )

        row, display_name = cls._get_or_create_public_row(
            db, target_type=target_type, target_id=target_id
        )
        prev_visible = bool(row.is_public_visible)
        detail: Optional[AnveshanSupervisorProfileDetail] = None
        if target_type in ("SUPERVISOR", "FACULTY_RESEARCHER"):
            detail = db.scalar(
                select(AnveshanSupervisorProfileDetail).where(
                    AnveshanSupervisorProfileDetail.supervisor_id == target_id
                )
            )

        prev_snapshot: Dict[str, Any] = {
            "is_public_visible": bool(row.is_public_visible),
            "public_photo_url": row.public_photo_url,
            "is_photo_public": bool(row.is_photo_public),
            "academic_qualifications": row.academic_qualifications,
            "is_qualifications_public": bool(row.is_qualifications_public),
            "research_interests": row.research_interests,
            "research_expertise": row.research_expertise,
            "is_interests_public": bool(row.is_interests_public),
            "is_co_supervisor_public": bool(row.is_co_supervisor_public),
            "research_achievements": row.research_achievements,
            "is_achievements_public": bool(row.is_achievements_public),
            "public_bio": row.public_bio,
            "review_notes": row.review_notes,
            "is_identifiers_public": bool(detail.is_identifiers_public) if detail else True,
            "is_projects_public": bool(detail.is_projects_public) if detail else False,
            "is_ip_public": bool(detail.is_ip_public) if detail else False,
            "is_awards_public": bool(detail.is_awards_public) if detail else False,
            "is_historical_scholars_public": bool(detail.is_historical_scholars_public) if detail else False,
        }

        if "is_public_visible" in fields and payload.is_public_visible is not None:
            row.is_public_visible = bool(payload.is_public_visible)
            if row.is_public_visible:
                row.approved_by_user_id = actor.user_id
                row.approved_at = datetime.now(timezone.utc)
        if "public_photo_url" in fields:
            row.public_photo_url = payload.public_photo_url
        if "is_photo_public" in fields and payload.is_photo_public is not None:
            row.is_photo_public = bool(payload.is_photo_public)
        if "academic_qualifications" in fields:
            row.academic_qualifications = payload.academic_qualifications
        if "is_qualifications_public" in fields and payload.is_qualifications_public is not None:
            row.is_qualifications_public = bool(payload.is_qualifications_public)
        if "research_interests" in fields:
            row.research_interests = payload.research_interests
        if "research_expertise" in fields:
            row.research_expertise = payload.research_expertise
        if "is_interests_public" in fields and payload.is_interests_public is not None:
            row.is_interests_public = bool(payload.is_interests_public)
        if "is_co_supervisor_public" in fields and payload.is_co_supervisor_public is not None:
            row.is_co_supervisor_public = bool(payload.is_co_supervisor_public)
        if "research_achievements" in fields:
            row.research_achievements = payload.research_achievements
        if "is_achievements_public" in fields and payload.is_achievements_public is not None:
            row.is_achievements_public = bool(payload.is_achievements_public)
        if "public_bio" in fields:
            row.public_bio = payload.public_bio
        if "review_notes" in fields:
            row.review_notes = payload.review_notes

        if target_type in ("SUPERVISOR", "FACULTY_RESEARCHER"):
            ext_fields = (
                "is_identifiers_public",
                "is_projects_public",
                "is_ip_public",
                "is_awards_public",
                "is_historical_scholars_public",
            )
            if any(f in fields for f in ext_fields):
                if not detail:
                    detail = AnveshanSupervisorProfileDetail(supervisor_id=target_id)
                    db.add(detail)
                for f in ext_fields:
                    if f in fields and getattr(payload, f) is not None:
                        setattr(detail, f, bool(getattr(payload, f)))

        new_snapshot: Dict[str, Any] = {
            "is_public_visible": bool(row.is_public_visible),
            "public_photo_url": row.public_photo_url,
            "is_photo_public": bool(row.is_photo_public),
            "academic_qualifications": row.academic_qualifications,
            "is_qualifications_public": bool(row.is_qualifications_public),
            "research_interests": row.research_interests,
            "research_expertise": row.research_expertise,
            "is_interests_public": bool(row.is_interests_public),
            "is_co_supervisor_public": bool(row.is_co_supervisor_public),
            "research_achievements": row.research_achievements,
            "is_achievements_public": bool(row.is_achievements_public),
            "public_bio": row.public_bio,
            "review_notes": row.review_notes,
            "is_identifiers_public": bool(detail.is_identifiers_public) if detail else True,
            "is_projects_public": bool(detail.is_projects_public) if detail else False,
            "is_ip_public": bool(detail.is_ip_public) if detail else False,
            "is_awards_public": bool(detail.is_awards_public) if detail else False,
            "is_historical_scholars_public": bool(detail.is_historical_scholars_public) if detail else False,
        }
        changed_fields = {
            k: {"previous": prev_snapshot[k], "new": new_snapshot[k]}
            for k in prev_snapshot
            if prev_snapshot[k] != new_snapshot[k]
        }

        _audit_public_change(
            db,
            action=f"ANVESHAN_{target_type}_PUBLIC_SETTINGS_UPDATED",
            entity_id=row.id,
            actor=actor,
            audit_meta=audit_meta,
            details={
                "target_type": target_type,
                "target_id": str(target_id),
                "target_name": display_name,
                "previous_public_visible": prev_visible,
                "new_public_visible": bool(row.is_public_visible),
                "changed_fields": changed_fields,
            },
        )
        db.commit()
        return cls.get_manager_public_settings(db, target_type=target_type, target_id=target_id)

    @staticmethod
    def _is_scopus_publicly_permitted(prof: Optional[AnveshanScopusProfile]) -> bool:
        if not (
            settings.SCOPUS_ALLOW_PUBLIC_DISPLAY
            and prof is not None
            and prof.verification_status == ScopusVerificationStatus.VERIFIED.value
            and prof.verified_scopus_id
        ):
            return False
        # Supervisor/Faculty Researcher verified Scopus profiles are automatically public.
        if getattr(prof, "supervisor_id", None) is not None:
            return True
        return bool(prof.is_public_enabled)

    @staticmethod
    def _collect_samiksha_published(
        db: Session,
    ) -> Tuple[List[ResearchPublication], Dict[uuid.UUID, ResearchBulletin], Dict[uuid.UUID, ResearchAuthor], Dict[uuid.UUID, List[uuid.UUID]]]:
        pubs = [
            p
            for p in db.scalars(select(ResearchPublication)).all()
            if (p.status or "").lower() == "published"
        ]
        bulletins = {b.id: b for b in db.scalars(select(ResearchBulletin)).all()}
        authors = {a.id: a for a in db.scalars(select(ResearchAuthor)).all()}
        links_by_pub: Dict[uuid.UUID, List[uuid.UUID]] = {}
        for lnk in db.scalars(select(PublicationAuthor)).all():
            links_by_pub.setdefault(lnk.publication_id, []).append(lnk.author_id)
        return pubs, bulletins, authors, links_by_pub

    @classmethod
    def _publications_for_person(
        cls,
        db: Session,
        *,
        full_name: str,
        user_id: Optional[uuid.UUID],
        scopus_prof: Optional[AnveshanScopusProfile],
    ) -> List[PublicAssociatedPublicationOut]:
        items: List[PublicAssociatedPublicationOut] = []
        seen_keys: Set[str] = set()

        if cls._is_scopus_publicly_permitted(scopus_prof) and scopus_prof is not None:
            sc_pubs, _ = AnveshanScopusService._get_profile_publications_and_trends(db, scopus_prof)
            expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)
            for sp in sc_pubs:
                key = (sp.doi or sp.scopus_eid or sp.title).strip().lower()
                seen_keys.add(key)
                items.append(
                    PublicAssociatedPublicationOut(
                        id=str(sp.id),
                        source="SCOPUS",
                        title=sp.title,
                        source_title=sp.source_title,
                        year=sp.publication_year,
                        doi=sp.doi,
                        external_url=sp.scopus_link_url,
                        category=sp.document_type,
                        cited_by_count=sp.cited_by_count if expose_cites else None,
                        authors_display=", ".join(
                            a.get("authname", "") for a in (sp.co_authors or []) if a.get("authname")
                        )
                        or None,
                        attribution=SCOPUS_ATTRIBUTION,
                    )
                )

        # Cross-link published SAMIKSHA ResearchBulletin publications without exposing drafts/archived
        samiksha_pubs, bulletins, authors, links_by_pub = cls._collect_samiksha_published(db)
        norm_person = _norm_name(full_name)
        verified_sc_id = (
            scopus_prof.verified_scopus_id if cls._is_scopus_publicly_permitted(scopus_prof) else None
        )
        matched_author_ids: Set[uuid.UUID] = set()
        for a_id, author in authors.items():
            if user_id is not None and getattr(author, "user_id", None) == user_id:
                matched_author_ids.add(a_id)
            elif verified_sc_id and (author.scopus_id or "").strip() == verified_sc_id:
                matched_author_ids.add(a_id)
            elif norm_person and _norm_name(author.full_name) == norm_person:
                matched_author_ids.add(a_id)

        for pub in samiksha_pubs:
            pub_author_ids = set(links_by_pub.get(pub.id, []))
            if pub_author_ids.isdisjoint(matched_author_ids):
                continue
            key = (pub.doi or pub.title).strip().lower()
            if key in seen_keys:
                continue
            seen_keys.add(key)
            bul = bulletins.get(pub.bulletin_id)
            items.append(
                PublicAssociatedPublicationOut(
                    id=str(pub.id),
                    source="SAMIKSHA_CMS",
                    title=pub.title,
                    source_title=pub.source_journal,
                    year=getattr(bul, "publication_year", None) if bul else None,
                    doi=pub.doi,
                    external_url=pub.external_url,
                    category=pub.category,
                    cited_by_count=None,
                    authors_display=pub.author_display,
                    attribution="Source: SAMIKSHA Institutional Bulletin",
                )
            )
        items.sort(key=lambda p: (p.year or 0, p.title.lower()), reverse=True)
        return items

    @classmethod
    def list_public_supervisors(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        subject: Optional[str] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        campus: Optional[str] = None,
        scopus_verified_only: bool = False,
        faculty_category: Optional[str] = "SUPERVISOR",
    ) -> List[PublicSupervisorCardOut]:
        public_rows = {
            pp.supervisor_id: pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type in ("SUPERVISOR", "FACULTY_RESEARCHER") and pp.supervisor_id is not None
        }
        if not any(pp.is_public_visible for pp in public_rows.values()):
            return []

        all_sups = list(db.scalars(select(PhdSupervisor)).all())
        sup_user_ids = {s.user_id for s in all_sups if s.user_id is not None}
        user_by_id: Dict[uuid.UUID, User] = (
            {
                u.id: u
                for u in db.scalars(select(User).where(User.id.in_(sup_user_ids))).all()
            }
            if sup_user_ids
            else {}
        )
        supervisors = [
            s
            for s in all_sups
            if cls.is_supervisor_publicly_active(db, s, user_by_id=user_by_id)
            and (
                not faculty_category
                or faculty_category == "ALL"
                or (s.faculty_category or "SUPERVISOR") == faculty_category
            )
        ]
        centres = {c.id: c for c in db.scalars(select(PhdResearchCentre)).all()}
        subjects = {s.id: s for s in db.scalars(select(Subject)).all()}
        scopus_by_sup = {
            sp.supervisor_id: sp
            for sp in db.scalars(select(AnveshanScopusProfile)).all()
            if sp.supervisor_id is not None
        }
        scholar_bundles = AnveshanScholarService._build_universe(db)
        public_scholar_counts_by_sup: Dict[uuid.UUID, int] = {}
        for b in scholar_bundles:
            it = b.item
            if it.supervisor_id is not None and it.is_public_visible:
                public_scholar_counts_by_sup[it.supervisor_id] = (
                    public_scholar_counts_by_sup.get(it.supervisor_id, 0) + 1
                )

        from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
            batch_load_supervisor_subjects,
        )

        sup_subjects_map = batch_load_supervisor_subjects(db, supervisors)
        expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)
        out: List[PublicSupervisorCardOut] = []
        for sup in sorted(supervisors, key=lambda s: s.full_name.lower()):
            pub = public_rows.get(sup.id)
            if pub is None or not pub.is_public_visible:
                continue

            rc = centres.get(sup.research_centre_id) if sup.research_centre_id else None
            sup_subjs = sup_subjects_map.get(sup.id, [])
            subj_names = [s.name for s in sup_subjs]
            subj_ids = [str(s.id) for s in sup_subjs]
            subj_name = ", ".join(subj_names) if subj_names else None
            rc_name = rc.name if rc and rc.is_active else (rc.name if rc else None)
            campus_name = sup.campus_or_college or (rc.city_or_campus if rc else None)

            sc_prof = scopus_by_sup.get(sup.id)
            scopus_ok = cls._is_scopus_publicly_permitted(sc_prof)
            if scopus_verified_only and not scopus_ok:
                continue
            if research_centre_id is not None and sup.research_centre_id != research_centre_id:
                continue
            if subject and not any(subject.strip().lower() in sn.lower() for sn in subj_names):
                continue
            if campus and campus.strip().lower() != (campus_name or "").strip().lower():
                continue
            if search and search.strip():
                q = search.strip().lower()
                hay = " ".join(
                    filter(
                        None,
                        [
                            sup.full_name,
                            sup.designation,
                            subj_name,
                            rc_name,
                            campus_name,
                            pub.research_interests,
                            pub.research_expertise,
                            sc_prof.verified_scopus_id if scopus_ok and sc_prof else None,
                            " ".join(sc_prof.scopus_subject_areas or []) if scopus_ok and sc_prof else None,
                        ],
                    )
                ).lower()
                if q not in hay:
                    continue

            slug = pub.public_slug or build_public_slug(sup.full_name, sup.id)
            out.append(
                PublicSupervisorCardOut(
                    id=str(sup.id),
                    slug=slug,
                    faculty_category=(sup.faculty_category or "SUPERVISOR"),  # type: ignore[arg-type]
                    full_name=sup.full_name,
                    photo_url=sup.photo_url or pub.public_photo_url,
                    designation=sup.designation,
                    department_or_subject=subj_name,
                    subject_ids=subj_ids,
                    subject_names=subj_names,
                    campus_or_college=campus_name,
                    research_centre_id=str(rc.id) if rc else None,
                    research_centre_name=rc_name,
                    academic_qualifications=(
                        sup.academic_qualifications
                        if sup.academic_qualifications is not None
                        else pub.academic_qualifications
                    ),
                    research_interests=(
                        sup.research_interests
                        if sup.research_interests is not None
                        else pub.research_interests
                    ),
                    research_expertise=(
                        sup.research_expertise
                        if sup.research_expertise is not None
                        else pub.research_expertise
                    ),
                    public_achievements=pub.research_achievements,
                    scopus_verified=scopus_ok,
                    verified_scopus_id=sc_prof.verified_scopus_id if scopus_ok and sc_prof else None,
                    scopus_profile_url=sc_prof.scopus_profile_url if scopus_ok and sc_prof else None,
                    total_publications=sc_prof.total_publications if scopus_ok and sc_prof else None,
                    total_citations=(
                        sc_prof.total_citations if scopus_ok and sc_prof and expose_cites else None
                    ),
                    h_index=sc_prof.h_index if scopus_ok and sc_prof and expose_cites else None,
                    public_scholars_count=public_scholar_counts_by_sup.get(sup.id, 0),
                    attribution=SCOPUS_ATTRIBUTION if scopus_ok else None,
                )
            )
        return out

    @classmethod
    def list_public_faculty_researchers(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        subject: Optional[str] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        campus: Optional[str] = None,
        scopus_verified_only: bool = False,
    ) -> List[PublicSupervisorCardOut]:
        return cls.list_public_supervisors(
            db,
            search=search,
            subject=subject,
            research_centre_id=research_centre_id,
            campus=campus,
            scopus_verified_only=scopus_verified_only,
            faculty_category="FACULTY_RESEARCHER",
        )

    @classmethod
    def get_public_supervisor_profile(
        cls, db: Session, id_or_slug: str
    ) -> PublicSupervisorProfileOut:
        parsed_uuid = _try_parse_uuid(id_or_slug)
        public_rows = [
            pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type in ("SUPERVISOR", "FACULTY_RESEARCHER") and pp.supervisor_id is not None
        ]
        matched_pub: Optional[AnveshanPublicProfile] = None
        for pp in public_rows:
            if (parsed_uuid is not None and pp.supervisor_id == parsed_uuid) or (
                pp.public_slug and pp.public_slug.lower() == id_or_slug.strip().lower()
            ):
                matched_pub = pp
                break

        if matched_pub is None or not matched_pub.is_public_visible or matched_pub.supervisor_id is None:
            raise PhdNotFoundError("Public supervisor profile not found.")

        sup = next(
            (
                s
                for s in db.scalars(select(PhdSupervisor)).all()
                if s.id == matched_pub.supervisor_id and cls.is_supervisor_publicly_active(db, s)
            ),
            None,
        )
        if sup is None:
            raise PhdNotFoundError("Public supervisor profile not found.")

        return cls._build_public_supervisor_profile(db, sup=sup, matched_pub=matched_pub)

    @classmethod
    def _build_public_supervisor_profile(
        cls,
        db: Session,
        *,
        sup: PhdSupervisor,
        matched_pub: AnveshanPublicProfile,
    ) -> PublicSupervisorProfileOut:
        rc = (
            next(
                (
                    c
                    for c in db.scalars(
                        select(PhdResearchCentre).where(PhdResearchCentre.id == sup.research_centre_id)
                    ).all()
                    if c.id == sup.research_centre_id
                ),
                None,
            )
            if sup.research_centre_id
            else None
        )
        from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
            batch_load_supervisor_subjects,
        )

        sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
        subj_names = [s.name for s in sup_subjs]
        subj_ids = [str(s.id) for s in sup_subjs]
        subj_display = ", ".join(subj_names) if subj_names else None
        sc_prof = next(
            (
                sp
                for sp in db.scalars(
                    select(AnveshanScopusProfile).where(AnveshanScopusProfile.supervisor_id == sup.id)
                ).all()
                if sp.supervisor_id == sup.id
            ),
            None,
        )
        scopus_ok = cls._is_scopus_publicly_permitted(sc_prof)
        expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)

        # Associated scholars: ONLY expose scholars whose OWN public visibility is enabled!
        bundles = AnveshanScholarService._build_universe(db)
        public_sch_rows = {
            pp.applicant_profile_id or pp.phd_candidate_id: pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type == "SCHOLAR" and pp.is_public_visible
        }
        assoc_scholars: List[PublicAssociatedScholarOut] = []
        for b in bundles:
            it = b.item
            if not it.is_public_visible:
                continue
            matching_rows = [h for h in b.history if h.supervisor_id == sup.id]
            is_cur_via_item = it.supervisor_id == sup.id
            if not matching_rows and not is_cur_via_item:
                continue
            sch_pub = public_sch_rows.get(it.applicant_profile_id) or public_sch_rows.get(it.phd_candidate_id)
            sch_slug = (sch_pub.public_slug if sch_pub else None) or build_public_slug(
                it.scholar_name, uuid.UUID(it.scholar_id)
            )
            if matching_rows:
                seen_roles: set[Optional[str]] = set()
                for row in matching_rows:
                    norm_role = (row.supervision_role or "").strip().upper() or None
                    if norm_role in seen_roles:
                        continue
                    seen_roles.add(norm_role)
                    ov_status = getattr(row, "completion_status_override", None)
                    ov_year = getattr(row, "completion_year_override", None)
                    if ov_status in ("ONGOING", "COMPLETE"):
                        comp_status = ov_status
                    elif (it.research_status or "").strip().upper() in (
                        "AWARDED",
                        "COMPLETED",
                        "COMPLETE",
                        "DEGREE_AWARDED",
                    ):
                        comp_status = "COMPLETE"
                    else:
                        comp_status = "ONGOING"
                    comp_year = (
                        ov_year
                        if ov_year is not None
                        else (it.award_or_completion_date.year if getattr(it, "award_or_completion_date", None) else None)
                    )
                    if comp_status != "COMPLETE":
                        comp_year = None
                    assoc_scholars.append(
                        PublicAssociatedScholarOut(
                            id=it.scholar_id,
                            slug=sch_slug,
                            full_name=it.scholar_name,
                            research_area=it.research_area,
                            research_status=it.research_status,
                            batch=it.batch,
                            registration_year=it.registration_year,
                            completion_status=comp_status,  # type: ignore[arg-type]
                            completion_year=comp_year,
                            is_current=bool(row.is_current),
                            supervision_role=norm_role,
                        )
                    )
            else:
                comp_status = (
                    "COMPLETE"
                    if (it.research_status or "").strip().upper()
                    in ("AWARDED", "COMPLETED", "COMPLETE", "DEGREE_AWARDED")
                    else "ONGOING"
                )
                comp_year = (
                    it.award_or_completion_date.year
                    if comp_status == "COMPLETE" and getattr(it, "award_or_completion_date", None)
                    else None
                )
                assoc_scholars.append(
                    PublicAssociatedScholarOut(
                        id=it.scholar_id,
                        slug=sch_slug,
                        full_name=it.scholar_name,
                        research_area=it.research_area,
                        research_status=it.research_status,
                        batch=it.batch,
                        registration_year=it.registration_year,
                        completion_status=comp_status,  # type: ignore[arg-type]
                        completion_year=comp_year,
                        is_current=True,
                        supervision_role=None,
                    )
                )

        pubs = cls._publications_for_person(
            db,
            full_name=sup.full_name,
            user_id=sc_prof.user_id if sc_prof else None,
            scopus_prof=sc_prof,
        )

        # Merge manual supervisor publications (deduplicated against Scopus & SAMIKSHA)
        for mp in db.scalars(
            select(AnveshanSupervisorPublication)
            .where(AnveshanSupervisorPublication.supervisor_id == sup.id)
            .order_by(AnveshanSupervisorPublication.publication_year.desc())
        ).all():
            mp_eid = extract_scopus_eid(mp.publication_url)
            if any(
                publications_are_duplicate(
                    doi_a=mp.doi,
                    eid_a=mp_eid,
                    title_a=mp.title,
                    year_a=mp.publication_year,
                    authors_a=mp.authors,
                    doi_b=p.doi,
                    eid_b=extract_scopus_eid(p.external_url),
                    title_b=p.title,
                    year_b=p.year,
                    authors_b=p.authors_display,
                )
                for p in pubs
            ):
                continue
            pubs.append(
                PublicAssociatedPublicationOut(
                    id=f"manual:{mp.id}",
                    source="MANUAL",
                    title=mp.title,
                    source_title=mp.venue_name,
                    year=mp.publication_year,
                    doi=mp.doi,
                    external_url=mp.publication_url,
                    category=mp.publication_type,
                    authors_display=mp.authors,
                )
            )
        pubs.sort(key=lambda p: (p.year or 0, p.title.lower()), reverse=True)

        detail = db.scalar(
            select(AnveshanSupervisorProfileDetail).where(
                AnveshanSupervisorProfileDetail.supervisor_id == sup.id
            )
        )
        allow_ids = True
        allow_proj = True
        allow_ip = True
        allow_awards = True
        allow_hist = True

        pub_projects = (
            [
                {
                    "id": str(pr.id),
                    "title": pr.title,
                    "role": pr.role,
                    "funding_agency": pr.funding_agency,
                    "sanctioned_amount": str(pr.sanctioned_amount) if pr.sanctioned_amount is not None else None,
                    "currency": pr.currency,
                    "status": pr.status,
                    "duration": pr.duration,
                }
                for pr in db.scalars(
                    select(AnveshanSupervisorProject).where(
                        AnveshanSupervisorProject.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_proj
            else []
        )
        pub_patents = (
            [
                {
                    "id": str(pt.id),
                    "title": pt.title,
                    "patent_number": pt.patent_number,
                    "inventors": pt.inventors,
                    "current_status": pt.current_status,
                    "country": pt.country,
                }
                for pt in db.scalars(
                    select(AnveshanSupervisorPatent).where(
                        AnveshanSupervisorPatent.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_ip
            else []
        )
        pub_copyrights = (
            [
                {
                    "id": str(cp.id),
                    "title": cp.title,
                    "registration_number": cp.registration_number,
                    "category": cp.category,
                }
                for cp in db.scalars(
                    select(AnveshanSupervisorCopyright).where(
                        AnveshanSupervisorCopyright.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_ip
            else []
        )
        pub_consultancies = (
            [
                {
                    "id": str(cn.id),
                    "title": cn.title,
                    "organization": cn.organization,
                    "supervisor_role": cn.supervisor_role,
                    "duration": cn.duration,
                }
                for cn in db.scalars(
                    select(AnveshanSupervisorConsultancy).where(
                        AnveshanSupervisorConsultancy.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_ip
            else []
        )
        pub_awards = (
            [
                {
                    "id": str(aw.id),
                    "award_name": aw.award_name,
                    "awarding_organization": aw.awarding_organization,
                    "award_year": aw.award_year,
                }
                for aw in db.scalars(
                    select(AnveshanSupervisorAward).where(
                        AnveshanSupervisorAward.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_awards
            else []
        )
        pub_fellowships = (
            [
                {
                    "id": str(fw.id),
                    "fellowship_name": fw.fellowship_name,
                    "funding_organization": fw.funding_organization,
                    "award_year": fw.award_year,
                    "duration": fw.duration,
                }
                for fw in db.scalars(
                    select(AnveshanSupervisorFellowship).where(
                        AnveshanSupervisorFellowship.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_awards
            else []
        )
        pub_memberships = (
            [
                {
                    "id": str(mb.id),
                    "organization": mb.organization,
                    "membership_type": mb.membership_type,
                    "current_status": mb.current_status,
                }
                for mb in db.scalars(
                    select(AnveshanSupervisorMembership).where(
                        AnveshanSupervisorMembership.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_awards
            else []
        )
        pub_talks = [
            {
                "id": str(tk.id),
                "entry_type": tk.entry_type,
                "title": tk.title,
                "event_date": tk.event_date.isoformat(),
                "youtube_url": tk.youtube_url,
                "youtube_video_id": extract_youtube_video_id(tk.youtube_url),
                "organizer": tk.organizer,
                "venue": tk.venue,
                "description": tk.description,
            }
            for tk in db.scalars(
                select(AnveshanSupervisorTalk)
                .where(AnveshanSupervisorTalk.supervisor_id == sup.id)
                .order_by(
                    AnveshanSupervisorTalk.event_date.desc(),
                    AnveshanSupervisorTalk.created_at.desc(),
                )
            ).all()
        ]
        pub_hist_scholars = (
            [
                {
                    "id": str(hs.id),
                    "scholar_name": hs.scholar_name,
                    "department": hs.department,
                    "research_topic": hs.research_topic,
                    "supervision_role": hs.supervision_role,
                    "current_status": hs.current_status,
                    "registration_year": hs.registration_date.year if hs.registration_date else None,
                    "completion_status": "COMPLETE" if hs.current_status == "DEGREE_AWARDED" else "ONGOING",
                    "completion_year": (
                        (hs.completion_year if hs.completion_year is not None else (hs.degree_award_date.year if hs.degree_award_date else None))
                        if hs.current_status == "DEGREE_AWARDED"
                        else None
                    ),
                }
                for hs in db.scalars(
                    select(AnveshanSupervisorHistoricalScholar).where(
                        AnveshanSupervisorHistoricalScholar.supervisor_id == sup.id
                    )
                ).all()
            ]
            if allow_hist
            else []
        )

        cv_doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        cv_target_ver_id = (
            (cv_doc.current_approved_version_id or cv_doc.latest_version_id) if cv_doc else None
        )
        cv_candidate_ver = (
            db.scalar(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.id == cv_target_ver_id,
                    AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
                    AnveshanSupervisorDocumentVersion.is_archived.is_(False),
                )
            )
            if cv_target_ver_id
            else None
        )
        cv_approved_ver = cv_candidate_ver if is_cv_version_publicly_verified(cv_candidate_ver) else None

        yearly_trends = []
        annual_cites_ok = False
        metric_snapshots = []
        if scopus_ok and sc_prof is not None:
            yearly_trends, annual_cites_ok = AnveshanScopusService._get_annual_citation_trends(
                db, sc_prof, expose_cites=expose_cites
            )
            metric_snapshots = AnveshanScopusService._get_public_metric_snapshots(
                db, sc_prof, expose_cites=expose_cites
            )

        scopus_indexed_count, total_all_count = AnveshanScopusService.compute_researcher_publication_counts(
            db,
            scopus_prof=sc_prof,
            supervisor_id=sup.id,
            scopus_permitted=scopus_ok,
        )

        return PublicSupervisorProfileOut(
            id=str(sup.id),
            slug=matched_pub.public_slug or build_public_slug(sup.full_name, sup.id),
            faculty_category=(sup.faculty_category or "SUPERVISOR"),  # type: ignore[arg-type]
            full_name=sup.full_name,
            photo_url=sup.photo_url or matched_pub.public_photo_url,
            designation=sup.designation,
            department_or_subject=subj_display,
            subject_ids=subj_ids,
            subject_names=subj_names,
            campus_or_college=sup.campus_or_college or (rc.city_or_campus if rc else None),
            research_centre_id=str(rc.id) if rc else None,
            research_centre_name=rc.name if rc else None,
            academic_qualifications=(
                sup.academic_qualifications
                if sup.academic_qualifications is not None
                else matched_pub.academic_qualifications
            ),
            research_interests=(
                sup.research_interests
                if sup.research_interests is not None
                else matched_pub.research_interests
            ),
            research_expertise=(
                sup.research_expertise
                if sup.research_expertise is not None
                else matched_pub.research_expertise
            ),
            public_achievements=matched_pub.research_achievements,
            scopus_verified=scopus_ok,
            verified_scopus_id=sc_prof.verified_scopus_id if scopus_ok and sc_prof else None,
            scopus_profile_url=sc_prof.scopus_profile_url if scopus_ok and sc_prof else None,
            total_publications=sc_prof.total_publications if scopus_ok and sc_prof else None,
            scopus_indexed_publications=scopus_indexed_count,
            total_all_publications=total_all_count,
            total_citations=(
                sc_prof.total_citations if scopus_ok and sc_prof and expose_cites else None
            ),
            h_index=sc_prof.h_index if scopus_ok and sc_prof and expose_cites else None,
            public_scholars_count=len(assoc_scholars),
            attribution=SCOPUS_ATTRIBUTION if scopus_ok else None,
            public_bio=matched_pub.public_bio,
            primary_research_area=detail.primary_research_area if detail else None,
            research_areas=list(detail.research_areas_list or []) if detail else [],
            research_keywords=list(detail.research_keywords_list or []) if detail else [],
            orcid=(
                (sc_prof.orcid if scopus_ok and sc_prof else None)
                or (detail.orcid if (detail and allow_ids) else None)
            ),
            wos_researcher_id=detail.wos_researcher_id if (detail and allow_ids) else None,
            google_scholar_url=detail.google_scholar_url if (detail and allow_ids) else None,
            vidwan_id=detail.vidwan_id if (detail and allow_ids) else None,
            vidwan_url=build_vidwan_url(detail.vidwan_id) if (detail and allow_ids) else None,
            educational_qualifications=sorted(
                list(detail.educational_qualifications_json or []),
                key=lambda x: int(x.get("passing_year") or 0),
                reverse=True,
            )
            if detail
            else [],
            teaching_experience=sorted(
                list(detail.teaching_experience_json or []),
                key=lambda x: (
                    1 if x.get("is_current") else 0,
                    int(x.get("end_year") or 9999) if x.get("is_current") else int(x.get("end_year") or x.get("start_year") or 0),
                    int(x.get("start_year") or 0),
                ),
                reverse=True,
            )
            if detail
            else [],
            administrative_roles=sorted(
                list(detail.administrative_roles_json or []),
                key=lambda x: (
                    1 if x.get("is_current") else 0,
                    int(x.get("end_year") or 9999) if x.get("is_current") else int(x.get("end_year") or x.get("start_year") or 0),
                    int(x.get("start_year") or 0),
                ),
                reverse=True,
            )
            if detail
            else [],
            professional_recognitions=detail.professional_recognitions if detail else None,
            scopus_subject_areas=list(sc_prof.scopus_subject_areas or []) if scopus_ok and sc_prof else [],
            last_scopus_sync_at=sc_prof.last_successful_sync_at if scopus_ok and sc_prof else None,
            publications=pubs,
            associated_scholars=assoc_scholars,
            projects=pub_projects,
            patents=pub_patents,
            copyrights=pub_copyrights,
            consultancies=pub_consultancies,
            awards=pub_awards,
            fellowships=pub_fellowships,
            memberships=pub_memberships,
            talks=pub_talks,
            historical_scholars=pub_hist_scholars,
            has_public_cv=bool(cv_approved_ver),
            public_cv_updated_at=cv_approved_ver.created_at if cv_approved_ver else None,
            yearly_trends=yearly_trends,
            citations_entitlement_status=sc_prof.citations_entitlement_status if scopus_ok and sc_prof else None,
            annual_citations_available=annual_cites_ok,
            metric_snapshots=metric_snapshots,
            google_scholar_metrics=cls._get_public_google_scholar_metrics(
                db, sup.id, is_identifiers_public=True
            ),
        )

    @classmethod
    def _get_public_google_scholar_metrics(
        cls, db: Session, supervisor_id: uuid.UUID, *, is_identifiers_public: bool = True
    ):
        if not is_identifiers_public:
            return None
        from app.modules.anveshan.scopus_schemas import PublicGoogleScholarMetricsOut
        from app.modules.anveshan.services.google_scholar_service import GoogleScholarMetricsService

        snap = GoogleScholarMetricsService.get_latest_successful_snapshot(db, supervisor_id)
        if snap is None:
            return None
        return PublicGoogleScholarMetricsOut(
            google_scholar_user_id=snap.google_scholar_user_id,
            profile_url=snap.profile_url,
            h_index_all=snap.h_index_all,
            h_index_since_2021=snap.h_index_since_2021,
            citations_all=snap.citations_all,
            citations_since_2021=snap.citations_since_2021,
            i10_index_all=snap.i10_index_all,
            i10_index_since_2021=snap.i10_index_since_2021,
            source=snap.source,
            retrieval_method=snap.retrieval_method,
            fetched_at=snap.fetched_at,
        )

    @classmethod
    def get_manager_supervisor_governance(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
    ) -> ManagerSupervisorGovernanceOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may access supervisor public governance."
            )

        sup = next(
            (s for s in db.scalars(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id)).all() if s.id == supervisor_id),
            None,
        )
        if sup is None:
            raise PhdNotFoundError("Faculty Researcher / Supervisor not found.")

        settings_out = cls.get_manager_public_settings(
            db, target_type=sup.faculty_category or "SUPERVISOR", target_id=sup.id
        )
        matched_pub = cls._find_supervisor_public_row(db, sup.id) or AnveshanPublicProfile(
            target_type=sup.faculty_category or "SUPERVISOR",
            supervisor_id=sup.id,
            public_slug=settings_out.public_slug,
            is_public_visible=False,
        )
        preview = cls._build_public_supervisor_profile(db, sup=sup, matched_pub=matched_pub)

        rc = (
            next(
                (
                    c
                    for c in db.scalars(
                        select(PhdResearchCentre).where(PhdResearchCentre.id == sup.research_centre_id)
                    ).all()
                    if c.id == sup.research_centre_id
                ),
                None,
            )
            if sup.research_centre_id
            else None
        )
        from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
            batch_load_supervisor_subjects,
        )

        gov_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
        gov_subj_display = ", ".join(s.name for s in gov_subjs) if gov_subjs else None
        sc_prof = next(
            (
                sp
                for sp in db.scalars(
                    select(AnveshanScopusProfile).where(AnveshanScopusProfile.supervisor_id == sup.id)
                ).all()
                if sp.supervisor_id == sup.id
            ),
            None,
        )
        detail = db.scalar(
            select(AnveshanSupervisorProfileDetail).where(
                AnveshanSupervisorProfileDetail.supervisor_id == sup.id
            )
        )

        # Counts of underlying records (Manager-authorized counts only, no private content)
        manual_pubs_count = len(
            db.scalars(
                select(AnveshanSupervisorPublication).where(
                    AnveshanSupervisorPublication.supervisor_id == sup.id
                )
            ).all()
        )
        scopus_pubs_count = (
            len(AnveshanScopusService._get_profile_publications_and_trends(db, sc_prof)[0])
            if sc_prof
            else 0
        )
        samiksha_pubs_count = sum(
            1 for p in preview.publications if p.source == "SAMIKSHA_CMS"
        )

        bundles = AnveshanScholarService._build_universe(db)
        total_scholars = sum(
            1
            for b in bundles
            if b.item.supervisor_id == sup.id
            or any(h.supervisor_id == sup.id for h in b.history)
        )
        public_scholars = len(preview.associated_scholars)
        hist_count = len(
            db.scalars(
                select(AnveshanSupervisorHistoricalScholar).where(
                    AnveshanSupervisorHistoricalScholar.supervisor_id == sup.id
                )
            ).all()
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
        cv_approved_ver = (
            db.scalar(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.id == cv_doc.current_approved_version_id,
                    AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
                    AnveshanSupervisorDocumentVersion.is_archived.is_(False),
                    AnveshanSupervisorDocumentVersion.review_status
                    == SupervisorDocumentReviewStatus.APPROVED.value,
                )
            )
            if cv_doc and cv_doc.current_approved_version_id
            else None
        )

        vault_docs = db.scalars(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.VAULT_DOCUMENT.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        ).all()
        vault_approved_count = sum(1 for vd in vault_docs if vd.current_approved_version_id is not None)
        vault_categories = sorted({vd.category for vd in vault_docs if vd.category})

        return ManagerSupervisorGovernanceOut(
            settings=settings_out,
            faculty_category=(sup.faculty_category or "SUPERVISOR"),  # type: ignore[arg-type]
            designation=sup.designation,
            department_or_subject=gov_subj_display,
            research_centre_name=rc.name if rc else None,
            campus_or_college=sup.campus_or_college or (rc.city_or_campus if rc else None),
            primary_research_area=detail.primary_research_area if detail else None,
            research_areas=list(detail.research_areas_list or []) if detail else [],
            research_keywords=list(detail.research_keywords_list or []) if detail else [],
            scopus_verification_status=(
                sc_prof.verification_status if sc_prof else ScopusVerificationStatus.UNLINKED.value
            ),
            verified_scopus_id=sc_prof.verified_scopus_id if sc_prof else None,
            is_scopus_public_enabled=bool(sc_prof.is_public_enabled) if sc_prof else False,
            orcid=(sc_prof.orcid if sc_prof else None) or (detail.orcid if detail else None),
            wos_researcher_id=detail.wos_researcher_id if detail else None,
            google_scholar_url=detail.google_scholar_url if detail else None,
            professional_recognitions=detail.professional_recognitions if detail else None,
            publications_counts={
                "total_public": len(preview.publications),
                "scopus": scopus_pubs_count,
                "samiksha": samiksha_pubs_count,
                "manual": manual_pubs_count,
            },
            supervision_counts={
                "total_canonical": total_scholars,
                "public_canonical": public_scholars,
                "historical": hist_count,
            },
            projects_count=len(
                db.scalars(
                    select(AnveshanSupervisorProject).where(
                        AnveshanSupervisorProject.supervisor_id == sup.id
                    )
                ).all()
            ),
            patents_count=len(
                db.scalars(
                    select(AnveshanSupervisorPatent).where(
                        AnveshanSupervisorPatent.supervisor_id == sup.id
                    )
                ).all()
            ),
            copyrights_count=len(
                db.scalars(
                    select(AnveshanSupervisorCopyright).where(
                        AnveshanSupervisorCopyright.supervisor_id == sup.id
                    )
                ).all()
            ),
            consultancies_count=len(
                db.scalars(
                    select(AnveshanSupervisorConsultancy).where(
                        AnveshanSupervisorConsultancy.supervisor_id == sup.id
                    )
                ).all()
            ),
            awards_count=len(
                db.scalars(
                    select(AnveshanSupervisorAward).where(
                        AnveshanSupervisorAward.supervisor_id == sup.id
                    )
                ).all()
            ),
            fellowships_count=len(
                db.scalars(
                    select(AnveshanSupervisorFellowship).where(
                        AnveshanSupervisorFellowship.supervisor_id == sup.id
                    )
                ).all()
            ),
            memberships_count=len(
                db.scalars(
                    select(AnveshanSupervisorMembership).where(
                        AnveshanSupervisorMembership.supervisor_id == sup.id
                    )
                ).all()
            ),
            historical_scholars_count=hist_count,
            documents=ManagerGovernanceDocumentSummaryOut(
                has_cv_uploaded=bool(cv_doc),
                cv_review_status=cv_latest_ver.review_status if cv_latest_ver else None,
                cv_latest_version_id=str(cv_latest_ver.id) if cv_latest_ver else None,
                cv_latest_version_number=cv_latest_ver.version_number if cv_latest_ver else None,
                cv_latest_filename=cv_latest_ver.original_filename if cv_latest_ver else None,
                cv_latest_review_comment=cv_latest_ver.review_comment if cv_latest_ver else None,
                cv_approved_version_id=str(cv_approved_ver.id) if cv_approved_ver else None,
                cv_approved_version_number=cv_approved_ver.version_number if cv_approved_ver else None,
                cv_is_public_opted_in=bool(cv_doc.is_public_opted_in) if cv_doc else False,
                cv_is_publicly_accessible=bool(
                    cv_doc and cv_doc.is_public_opted_in and cv_approved_ver
                ),
                cv_updated_at=cv_approved_ver.created_at if cv_approved_ver else None,
                vault_total_count=len(vault_docs),
                vault_approved_count=vault_approved_count,
                vault_categories=vault_categories,
            ),
            public_preview=preview,
        )

    @classmethod
    def list_public_scholars(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        subject: Optional[str] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        research_status: Optional[str] = None,
        year: Optional[int] = None,
        scopus_verified_only: bool = False,
    ) -> List[PublicScholarCardOut]:
        public_scholars = [
            pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type == "SCHOLAR" and pp.is_public_visible
        ]
        if not public_scholars:
            return []

        pub_by_ap = {pp.applicant_profile_id: pp for pp in public_scholars if pp.applicant_profile_id}
        pub_by_cand = {pp.phd_candidate_id: pp for pp in public_scholars if pp.phd_candidate_id}

        public_sups = {
            pp.supervisor_id: pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type == "SUPERVISOR" and pp.supervisor_id is not None and pp.is_public_visible
        }
        scopus_profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        sc_by_ap = {sp.applicant_profile_id: sp for sp in scopus_profiles if sp.applicant_profile_id}
        sc_by_cand = {sp.phd_candidate_id: sp for sp in scopus_profiles if sp.phd_candidate_id}
        sc_by_user = {sp.user_id: sp for sp in scopus_profiles if sp.user_id}

        expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)
        out: List[PublicScholarCardOut] = []
        for b in AnveshanScholarService._build_universe(db):
            it = b.item
            if not it.is_public_visible or it.account_status in ("DELETED", "SUSPENDED"):
                continue
            pub = (
                (pub_by_ap.get(it.applicant_profile_id) if it.applicant_profile_id else None)
                or (pub_by_cand.get(it.phd_candidate_id) if it.phd_candidate_id else None)
            )
            if pub is None or not pub.is_public_visible:
                continue

            sc_prof = (
                (sc_by_ap.get(it.applicant_profile_id) if it.applicant_profile_id else None)
                or (sc_by_cand.get(it.phd_candidate_id) if it.phd_candidate_id else None)
                or (sc_by_user.get(it.user_id) if it.user_id else None)
            )
            scopus_ok = cls._is_scopus_publicly_permitted(sc_prof)
            if scopus_verified_only and not scopus_ok:
                continue
            if research_centre_id is not None and it.research_centre_id != research_centre_id:
                continue
            if subject and subject.strip().lower() not in (it.subject_name or "").lower():
                continue
            if research_status and research_status.strip().upper() != (it.research_status or "").upper():
                continue
            if year is not None and it.registration_year != year:
                continue
            if search and search.strip():
                q = search.strip().lower()
                hay = " ".join(
                    filter(
                        None,
                        [
                            it.scholar_name,
                            it.subject_name,
                            it.department,
                            it.research_centre_name,
                            it.campus_or_college,
                            it.research_area,
                            it.supervisor_name,
                            sc_prof.verified_scopus_id if scopus_ok and sc_prof else None,
                        ],
                    )
                ).lower()
                if q not in hay:
                    continue

            sup_pub = public_sups.get(it.supervisor_id) if it.supervisor_id else None
            out.append(
                PublicScholarCardOut(
                    id=it.scholar_id,
                    slug=pub.public_slug or build_public_slug(it.scholar_name, uuid.UUID(it.scholar_id)),
                    full_name=it.scholar_name,
                    photo_url=pub.public_photo_url if pub.is_photo_public else None,
                    department=it.department,
                    subject_name=it.subject_name,
                    research_centre_id=str(it.research_centre_id) if it.research_centre_id else None,
                    research_centre_name=it.research_centre_name,
                    campus_or_college=it.campus_or_college,
                    supervisor_name=it.supervisor_name,
                    supervisor_public_id=str(it.supervisor_id) if sup_pub else None,
                    supervisor_public_slug=sup_pub.public_slug if sup_pub else None,
                    co_supervisor_name=it.co_supervisor_name if pub.is_co_supervisor_public else None,
                    research_area=it.research_area,
                    batch=it.batch,
                    registration_year=it.registration_year,
                    research_status=it.research_status,
                    award_year=it.award_or_completion_date.year if it.award_or_completion_date else None,
                    approved_achievements=pub.research_achievements if pub.is_achievements_public else None,
                    scopus_verified=scopus_ok,
                    verified_scopus_id=sc_prof.verified_scopus_id if scopus_ok and sc_prof else None,
                    scopus_profile_url=sc_prof.scopus_profile_url if scopus_ok and sc_prof else None,
                    total_publications=sc_prof.total_publications if scopus_ok and sc_prof else None,
                    total_citations=(
                        sc_prof.total_citations if scopus_ok and sc_prof and expose_cites else None
                    ),
                    h_index=sc_prof.h_index if scopus_ok and sc_prof and expose_cites else None,
                    attribution=SCOPUS_ATTRIBUTION if scopus_ok else None,
                )
            )
        return out

    @classmethod
    def get_public_scholar_profile(cls, db: Session, id_or_slug: str) -> PublicScholarProfileOut:
        parsed_uuid = _try_parse_uuid(id_or_slug)
        public_scholars = [
            pp
            for pp in db.scalars(select(AnveshanPublicProfile)).all()
            if pp.target_type == "SCHOLAR" and pp.is_public_visible
        ]
        matched_card: Optional[PublicScholarCardOut] = None
        matched_bundle = None
        matched_pub: Optional[AnveshanPublicProfile] = None

        bundles = AnveshanScholarService._build_universe(db)
        slug_norm = id_or_slug.strip().lower()
        for b in bundles:
            it = b.item
            if not it.is_public_visible or it.account_status in ("DELETED", "SUSPENDED"):
                continue
            pp = next(
                (
                    p
                    for p in public_scholars
                    if (it.applicant_profile_id and p.applicant_profile_id == it.applicant_profile_id)
                    or (it.phd_candidate_id and p.phd_candidate_id == it.phd_candidate_id)
                ),
                None,
            )
            if pp is None:
                continue
            if (
                (parsed_uuid is not None and (str(parsed_uuid) == it.scholar_id or parsed_uuid == it.applicant_profile_id or parsed_uuid == it.phd_candidate_id))
                or (pp.public_slug and pp.public_slug.lower() == slug_norm)
            ):
                matched_bundle = b
                matched_pub = pp
                break

        if matched_bundle is None or matched_pub is None:
            raise PhdNotFoundError("Public research scholar profile not found.")

        for card in cls.list_public_scholars(db):
            if card.id == matched_bundle.item.scholar_id:
                matched_card = card
                break
        if matched_card is None:
            raise PhdNotFoundError("Public research scholar profile not found.")

        sc_prof = AnveshanScopusService._find_profile_for_bundle(db, matched_bundle)
        scopus_ok = cls._is_scopus_publicly_permitted(sc_prof)
        pubs = cls._publications_for_person(
            db,
            full_name=matched_card.full_name,
            user_id=matched_bundle.user.id if matched_bundle.user else None,
            scopus_prof=sc_prof,
        )

        sch_yearly_trends = []
        sch_annual_cites_ok = False
        sch_metric_snapshots = []
        if scopus_ok and sc_prof is not None:
            sch_yearly_trends, sch_annual_cites_ok = AnveshanScopusService._get_annual_citation_trends(
                db, sc_prof, expose_cites=bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)
            )
            sch_metric_snapshots = AnveshanScopusService._get_public_metric_snapshots(
                db, sc_prof, expose_cites=bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)
            )

        sch_scopus_indexed, sch_total_all = AnveshanScopusService.compute_researcher_publication_counts(
            db,
            scopus_prof=sc_prof,
            supervisor_id=sc_prof.supervisor_id if sc_prof else None,
            scopus_permitted=scopus_ok,
        )

        return PublicScholarProfileOut(
            **matched_card.model_dump(),
            public_bio=matched_pub.public_bio,
            orcid=sc_prof.orcid if scopus_ok and sc_prof else None,
            scopus_subject_areas=list(sc_prof.scopus_subject_areas or []) if scopus_ok and sc_prof else [],
            scopus_indexed_publications=sch_scopus_indexed,
            total_all_publications=sch_total_all,
            last_scopus_sync_at=sc_prof.last_successful_sync_at if scopus_ok and sc_prof else None,
            publications=pubs,
            yearly_trends=sch_yearly_trends,
            citations_entitlement_status=sc_prof.citations_entitlement_status if scopus_ok and sc_prof else None,
            annual_citations_available=sch_annual_cites_ok,
            metric_snapshots=sch_metric_snapshots,
        )

    @classmethod
    def list_public_centres(cls, db: Session) -> List[PublicResearchCentreOut]:
        centres = [c for c in db.scalars(select(PhdResearchCentre)).all() if c.is_active]
        pub_sups = cls.list_public_supervisors(db)
        pub_schs = cls.list_public_scholars(db)
        sup_counts: Dict[str, int] = {}
        sch_counts: Dict[str, int] = {}
        for s in pub_sups:
            if s.research_centre_id:
                sup_counts[s.research_centre_id] = sup_counts.get(s.research_centre_id, 0) + 1
        for sc in pub_schs:
            if sc.research_centre_id:
                sch_counts[sc.research_centre_id] = sch_counts.get(sc.research_centre_id, 0) + 1

        return [
            PublicResearchCentreOut(
                id=rc.id,
                name=rc.name,
                centre_code=rc.centre_code,
                centre_type=rc.centre_type,
                city_or_campus=rc.city_or_campus,
                public_supervisors_count=sup_counts.get(str(rc.id), 0),
                public_scholars_count=sch_counts.get(str(rc.id), 0),
            )
            for rc in sorted(centres, key=lambda c: c.name.lower())
        ]

    @classmethod
    def get_public_repository(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        subject: Optional[str] = None,
        research_centre_id: Optional[uuid.UUID] = None,
        campus: Optional[str] = None,
        year: Optional[int] = None,
        scopus_verified_only: bool = False,
    ) -> PublicAnveshanRepositoryOut:
        supervisors = cls.list_public_supervisors(
            db,
            search=search,
            subject=subject,
            research_centre_id=research_centre_id,
            campus=campus,
            scopus_verified_only=scopus_verified_only,
            faculty_category="SUPERVISOR",
        )
        faculty_researchers = cls.list_public_faculty_researchers(
            db,
            search=search,
            subject=subject,
            research_centre_id=research_centre_id,
            campus=campus,
            scopus_verified_only=scopus_verified_only,
        )
        scholars = cls.list_public_scholars(
            db,
            search=search,
            subject=subject,
            research_centre_id=research_centre_id,
            scopus_verified_only=scopus_verified_only,
        )
        centres = cls.list_public_centres(db)
        scopus_profiles = [
            s.model_dump()
            for s in AnveshanScopusService.list_public_researchers(
                db,
                search=search,
                subject_name=subject,
                research_centre_id=research_centre_id,
            )
        ]

        # Unified Publications Repository: published SAMIKSHA + verified public Scopus publications
        pub_items: List[PublicAssociatedPublicationOut] = []
        seen_pub_keys: Set[str] = set()
        expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)

        verified_sc_profiles = [
            sp
            for sp in db.scalars(
                select(AnveshanScopusProfile).where(
                    AnveshanScopusProfile.verification_status == "VERIFIED",
                )
            ).all()
            if cls._is_scopus_publicly_permitted(sp)
        ]
        if verified_sc_profiles:
            verified_sp_ids = {sp.id for sp in verified_sc_profiles}
            pub_links = {
                lnk.publication_id
                for lnk in db.scalars(
                    select(AnveshanScopusPublicationLink).where(
                        AnveshanScopusPublicationLink.is_active.is_(True),
                        AnveshanScopusPublicationLink.scopus_profile_id.in_(verified_sp_ids),
                    )
                ).all()
                if lnk.is_active and lnk.scopus_profile_id in verified_sp_ids
            }
            sc_pub_stmt = select(AnveshanScopusPublication)
            if pub_links:
                sc_pub_stmt = sc_pub_stmt.where(AnveshanScopusPublication.id.in_(pub_links))
            if year is not None:
                sc_pub_stmt = sc_pub_stmt.where(AnveshanScopusPublication.publication_year == year)
            for sc_p in (db.scalars(sc_pub_stmt).all() if pub_links else []):
                if sc_p.id not in pub_links:
                    continue
                if year is not None and sc_p.publication_year != year:
                    continue
                if search and search.strip():
                    q = search.strip().lower()
                    authors_str = " ".join(
                        a.get("authname", "") for a in (sc_p.co_authors_json or []) if a.get("authname")
                    )
                    pub_hay = " ".join(
                        filter(
                            None,
                            [
                                sc_p.title,
                                sc_p.source_title,
                                sc_p.doi,
                                str(sc_p.publication_year) if sc_p.publication_year else None,
                                authors_str,
                            ],
                        )
                    ).lower()
                    if q not in pub_hay:
                        continue
                k = (sc_p.doi or sc_p.scopus_eid or sc_p.title).strip().lower()
                if k in seen_pub_keys:
                    continue
                seen_pub_keys.add(k)
                pub_items.append(
                    PublicAssociatedPublicationOut(
                        id=str(sc_p.id),
                        source="SCOPUS",
                        title=sc_p.title,
                        source_title=sc_p.source_title,
                        year=sc_p.publication_year,
                        doi=sc_p.doi,
                        external_url=sc_p.scopus_link_url,
                        category=sc_p.document_type,
                        cited_by_count=sc_p.cited_by_count if expose_cites else None,
                        authors_display=", ".join(
                            a.get("authname", "") for a in (sc_p.co_authors_json or []) if a.get("authname")
                        )
                        or None,
                        attribution=SCOPUS_ATTRIBUTION,
                    )
                )

        samiksha_pubs, bulletins, _, _ = cls._collect_samiksha_published(db)
        samiksha_count = len(samiksha_pubs)
        scopus_pub_count = len(pub_items)
        for rp in samiksha_pubs:
            if scopus_verified_only:
                continue
            bul = bulletins.get(rp.bulletin_id)
            rp_year = getattr(bul, "publication_year", None) if bul else None
            if year is not None and rp_year != year:
                continue
            if search and search.strip():
                q = search.strip().lower()
                rp_hay = " ".join(
                    filter(
                        None,
                        [
                            rp.title,
                            rp.author_display,
                            rp.source_journal,
                            rp.doi,
                            str(rp_year) if rp_year else None,
                        ],
                    )
                ).lower()
                if q not in rp_hay:
                    continue
            k = (rp.doi or rp.title).strip().lower()
            if k in seen_pub_keys:
                continue
            seen_pub_keys.add(k)
            pub_items.append(
                PublicAssociatedPublicationOut(
                    id=str(rp.id),
                    source="SAMIKSHA_CMS",
                    title=rp.title,
                    source_title=rp.source_journal,
                    year=getattr(bul, "publication_year", None) if bul else None,
                    doi=rp.doi,
                    external_url=rp.external_url,
                    category=rp.category,
                    cited_by_count=None,
                    authors_display=rp.author_display,
                    attribution="Source: SAMIKSHA Institutional Bulletin",
                )
            )
        pub_items.sort(key=lambda x: (x.year or 0, x.title.lower()), reverse=True)

        # Research Highlights: active SAMIKSHA spotlights + approved supervisor & scholar achievements
        highlights: List[PublicResearchHighlightOut] = []
        spotlights = [
            sp for sp in db.scalars(select(ResearcherSpotlight)).all() if sp.is_active
        ]
        spotlights.sort(key=lambda sp: sp.display_order or 0)
        for sp in spotlights[:12]:
            highlights.append(
                PublicResearchHighlightOut(
                    id=f"spot-{sp.id}",
                    kind="SPOTLIGHT",
                    title=sp.headline,
                    summary=sp.summary,
                    researcher_name=None,
                    media_url=sp.media_url,
                    source_label="SAMIKSHA Researcher Spotlight",
                )
            )
        for sup in supervisors:
            if sup.public_achievements:
                highlights.append(
                    PublicResearchHighlightOut(
                        id=f"sup-ach-{sup.id}",
                        kind="SUPERVISOR_ACHIEVEMENT",
                        title=f"{sup.full_name} — Research Recognition",
                        summary=sup.public_achievements,
                        researcher_name=sup.full_name,
                        researcher_url=f"/anveshan/supervisors/{sup.slug}",
                        media_url=sup.photo_url,
                        source_label=sup.research_centre_name or "Research Supervisor",
                    )
                )
        for sch in scholars:
            if sch.approved_achievements:
                highlights.append(
                    PublicResearchHighlightOut(
                        id=f"sch-ach-{sch.id}",
                        kind="SCHOLAR_ACHIEVEMENT",
                        title=f"{sch.full_name} — Scholar Milestone",
                        summary=sch.approved_achievements,
                        researcher_name=sch.full_name,
                        researcher_url=f"/anveshan/scholars/{sch.slug}",
                        media_url=sch.photo_url,
                        source_label=sch.research_centre_name or "Research Scholar",
                    )
                )

        all_faculty = supervisors + faculty_researchers
        all_subjects = sorted(
            {
                s
                for s in (
                    [sup.department_or_subject for sup in all_faculty]
                    + [sch.subject_name for sch in scholars]
                )
                if s
            }
        )
        all_campuses = sorted(
            {
                c
                for c in (
                    [sup.campus_or_college for sup in all_faculty]
                    + [sch.campus_or_college for sch in scholars]
                    + [rc.city_or_campus for rc in centres]
                )
                if c
            }
        )
        all_years = sorted({sch.registration_year for sch in scholars if sch.registration_year}, reverse=True)

        overview = PublicAnveshanOverviewOut(
            public_supervisors_count=len(supervisors),
            public_faculty_researchers_count=len(faculty_researchers),
            public_scholars_count=len(scholars),
            active_centres_count=len(centres),
            verified_scopus_profiles_count=len(scopus_profiles),
            published_samiksha_count=samiksha_count,
            verified_scopus_publications_count=scopus_pub_count,
            highlights_count=len(highlights),
        )

        return PublicAnveshanRepositoryOut(
            overview=overview,
            supervisors=supervisors,
            faculty_researchers=faculty_researchers,
            scholars=scholars,
            research_centres=centres,
            publications=pub_items[:60],
            scopus_profiles=scopus_profiles,
            highlights=highlights,
            available_subjects=all_subjects,
            available_campuses=all_campuses,
            available_years=all_years,
        )
