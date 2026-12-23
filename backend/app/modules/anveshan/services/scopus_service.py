"""
ANVESHAN Scopus Integration Service (Phases 2–6).

Handles:
- Candidate & Manager Scopus Author ID linking, mismatch detection, and duplicate guards
- Mandatory Manager verification before public profile exposure
- Non-overwriting link history and institutional-vs-Scopus field separation
- Scopus Author, Search, and Citation retrieval + DOI/EID deduplication
- Historical metric snapshots, quota tracking, rate limits, and weekly scheduler runs
- Public ANVESHAN researcher profiles (strictly stripped of PII/internal data)
- Deduplicated individual & university-wide Scopus research analytics
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.models.notification import Notification
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.anveshan.scopus_models import (
    AnveshanScopusLinkHistory,
    AnveshanScopusMetricSnapshot,
    AnveshanScopusProfile,
    AnveshanScopusPublication,
    AnveshanScopusPublicationLink,
    AnveshanScopusSyncLog,
    ScopusEntitlementStatus,
    ScopusSyncStatus,
    ScopusVerificationStatus,
)
from app.modules.anveshan.scopus_schemas import (
    AnveshanScopusAnalyticsOut,
    CandidateScopusSubmitRequest,
    ManagerScopusLinkRequest,
    ManagerScopusUnlinkRequest,
    ManagerScopusVerifyRequest,
    PublicResearcherProfileOut,
    PublicResearcherSummaryOut,
    PublicScopusMetricSnapshotOut,
    ScholarScopusDetailOut,
    ScholarScopusSummaryOut,
    ScopusAuthorPreviewOut,
    ScopusCentreOutputRowOut,
    ScopusHIndexBucketOut,
    ScopusLinkHistoryOut,
    ScopusMetricSnapshotOut,
    ScopusPublicationOut,
    ScopusResearcherMetricRowOut,
    ScopusSupervisorOutputRowOut,
    ScopusSyncLogOut,
    ScopusYearCountOut,
)
from app.modules.anveshan.services.scholar_service import AnveshanScholarService
from app.modules.anveshan.services.scopus_client import (
    ElsevierScopusClient,
    ScopusAuthError,
    ScopusAuthorLookupResult,
    ScopusClientError,
    ScopusEntitlementError,
    ScopusNotFoundError,
    ScopusPublicationPayload,
    ScopusRateLimitError,
)
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.candidate import PhdCandidate
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdConflictError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdValidationError,
)

SCOPUS_ATTRIBUTION = "Source: Scopus (Elsevier)"


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(val[:10])
    except ValueError:
        return None


def _norm_str(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def normalize_doi(raw: Optional[str]) -> Optional[str]:
    val = _norm_str(raw)
    if not val:
        return None
    for prefix in (
        "https://doi.org/",
        "http://doi.org/",
        "https://dx.doi.org/",
        "http://dx.doi.org/",
        "doi:",
    ):
        if val.startswith(prefix):
            val = val[len(prefix) :].strip()
    return val or None


def extract_scopus_eid(raw: Optional[str]) -> Optional[str]:
    val = _norm_str(raw)
    if not val:
        return None
    m = re.search(r"2-s2\.0-\d+", val)
    if m:
        return m.group(0)
    return val if val.startswith("2-s2.0-") else None


def normalize_pub_title(raw: Optional[str]) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (raw or "").lower())
    return " ".join(cleaned.split())


def extract_author_tokens(authors: Any) -> Set[str]:
    tokens: Set[str] = set()
    if isinstance(authors, str):
        for tok in re.findall(r"[a-z]{3,}", authors.lower()):
            tokens.add(tok)
    elif isinstance(authors, list):
        for item in authors:
            if isinstance(item, dict):
                raw = " ".join(
                    str(item.get(k) or "")
                    for k in ("surname", "authname", "given_name", "name")
                )
            else:
                raw = str(item or "")
            for tok in re.findall(r"[a-z]{3,}", raw.lower()):
                tokens.add(tok)
    return tokens


def publications_are_duplicate(
    *,
    doi_a: Optional[str] = None,
    eid_a: Optional[str] = None,
    title_a: Optional[str] = None,
    year_a: Optional[int] = None,
    authors_a: Any = None,
    doi_b: Optional[str] = None,
    eid_b: Optional[str] = None,
    title_b: Optional[str] = None,
    year_b: Optional[int] = None,
    authors_b: Any = None,
) -> bool:
    """
    Canonical publication deduplication matcher:
    1. Exact normalized DOI match (if both have DOIs, differing DOIs mean distinct works).
    2. Exact normalized Scopus EID match.
    3. Fallback normalized title (>= 12 chars or >= 3 words) + year (±1) + shared author token.
    """
    n_doi_a = normalize_doi(doi_a)
    n_doi_b = normalize_doi(doi_b)
    if n_doi_a and n_doi_b:
        return n_doi_a == n_doi_b

    n_eid_a = extract_scopus_eid(eid_a)
    n_eid_b = extract_scopus_eid(eid_b)
    if n_eid_a and n_eid_b and n_eid_a == n_eid_b:
        return True

    n_title_a = normalize_pub_title(title_a)
    n_title_b = normalize_pub_title(title_b)
    if not n_title_a or not n_title_b or n_title_a != n_title_b:
        return False
    # Guard against short generic titles like "Editorial" or "Preface"
    if len(n_title_a) < 12 and len(n_title_a.split()) < 3:
        return False
    if year_a is not None and year_b is not None and abs(int(year_a) - int(year_b)) > 1:
        return False
    toks_a = extract_author_tokens(authors_a)
    toks_b = extract_author_tokens(authors_b)
    if toks_a and toks_b and toks_a.isdisjoint(toks_b):
        return False
    return True


def validate_scopus_author_id(raw: Optional[str]) -> str:
    if not raw or not isinstance(raw, str):
        raise PhdValidationError("Scopus Author ID cannot be empty.")
    cleaned = raw.strip()
    if not re.match(r"^\d{8,12}$", cleaned):
        raise PhdValidationError(
            "Invalid Scopus Author ID. Scopus Author IDs must be an 8 to 12-digit numeric identifier."
        )
    return cleaned


def _audit(
    db: Session,
    *,
    action: str,
    entity_name: str,
    entity_id: uuid.UUID,
    actor_user_id: Optional[uuid.UUID],
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> None:
    db.add(
        AuditLog(
            id=uuid.uuid4(),
            user_id=actor_user_id,
            action=action,
            module="ANVESHAN_SCOPUS",
            entity_name=entity_name,
            entity_id=str(entity_id),
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )


def _notify_scholar(
    db: Session,
    *,
    user_id: Optional[uuid.UUID],
    title: str,
    message: str,
) -> None:
    if user_id is None:
        return
    db.add(
        Notification(
            id=uuid.uuid4(),
            user_id=user_id,
            title=title,
            message=message,
            type="SCOPUS_VERIFICATION",
            is_read=False,
        )
    )


def _detect_author_mismatch(
    scholar_name: str,
    lookup: Optional[ScopusAuthorLookupResult],
) -> Optional[str]:
    if lookup is None:
        return None
    warnings: List[str] = []
    if lookup.full_name and scholar_name:
        scholar_tokens = {t.lower() for t in re.findall(r"[A-Za-z]+", scholar_name) if len(t) > 1}
        scopus_tokens = {t.lower() for t in re.findall(r"[A-Za-z]+", lookup.full_name) if len(t) > 1}
        if scholar_tokens and scopus_tokens and scholar_tokens.isdisjoint(scopus_tokens):
            warnings.append(
                f"Author name mismatch: VYASA scholar '{scholar_name}' vs Scopus '{lookup.full_name}'."
            )
    if lookup.affiliation_name:
        aff = lookup.affiliation_name.lower()
        if "csjmu" not in aff and "shahu ji maharaj" not in aff and "kanpur" not in aff:
            warnings.append(
                f"Affiliation notice: Scopus current affiliation is '{lookup.affiliation_name}'."
            )
    return " ".join(warnings) if warnings else None


def _get_row(db: Session, model: Any, pk: Optional[uuid.UUID]) -> Any:
    if pk is None:
        return None
    for row in db.scalars(select(model)).all():
        if row.id == pk:
            return row
    return None


@dataclass
class _ScopusTarget:
    kind: str  # "SCHOLAR" | "SUPERVISOR"
    target_id: uuid.UUID
    display_name: str
    email: Optional[str]
    user_id: Optional[uuid.UUID]
    applicant_profile_id: Optional[uuid.UUID]
    phd_candidate_id: Optional[uuid.UUID]
    supervisor_id: Optional[uuid.UUID]
    bundle: Any = None


class AnveshanScopusService:
    """Service coordinating Scopus verification, sync, public profiles, and analytics."""

    @staticmethod
    def _find_profile_for_bundle(db: Session, bundle) -> Optional[AnveshanScopusProfile]:
        ap = bundle.profile
        cand = bundle.candidate
        user = bundle.user
        all_profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        for p in all_profiles:
            if ap is not None and p.applicant_profile_id == ap.id:
                return p
            if cand is not None and p.phd_candidate_id == cand.id:
                return p
            if user is not None and p.user_id == user.id:
                return p
        return None

    @classmethod
    def _resolve_target(
        cls,
        db: Session,
        *,
        scholar_id: Optional[uuid.UUID] = None,
        supervisor_id: Optional[uuid.UUID] = None,
    ) -> _ScopusTarget:
        if (scholar_id is None and supervisor_id is None) or (
            scholar_id is not None and supervisor_id is not None
        ):
            raise PhdValidationError("Specify exactly one target: scholar_id or supervisor_id.")
        if scholar_id is not None:
            bundle = AnveshanScholarService._find_bundle(db, scholar_id)
            return _ScopusTarget(
                kind="SCHOLAR",
                target_id=scholar_id,
                display_name=bundle.item.scholar_name,
                email=_norm_str(bundle.item.email) or None,
                user_id=bundle.user.id if bundle.user else None,
                applicant_profile_id=bundle.profile.id if bundle.profile else None,
                phd_candidate_id=bundle.candidate.id if bundle.candidate else None,
                supervisor_id=None,
                bundle=bundle,
            )
        sup = _get_row(db, PhdSupervisor, supervisor_id)
        if sup is None:
            raise PhdNotFoundError("Research Supervisor not found.")
        return _ScopusTarget(
            kind="SUPERVISOR",
            target_id=sup.id,
            display_name=sup.full_name,
            email=_norm_str(sup.email) or None,
            user_id=None,
            applicant_profile_id=None,
            phd_candidate_id=None,
            supervisor_id=sup.id,
            bundle=None,
        )

    @classmethod
    def _find_profile_for_target(
        cls, db: Session, target: _ScopusTarget
    ) -> Optional[AnveshanScopusProfile]:
        if target.kind == "SCHOLAR":
            return cls._find_profile_for_bundle(db, target.bundle)
        for p in db.scalars(select(AnveshanScopusProfile)).all():
            if p.supervisor_id == target.supervisor_id:
                return p
        return None

    @staticmethod
    def _profile_identity_emails(db: Session, prof: AnveshanScopusProfile) -> Set[str]:
        emails: Set[str] = set()
        if prof.user_id is not None:
            u = _get_row(db, User, prof.user_id)
            if u and u.email:
                emails.add(_norm_str(u.email))
        if prof.applicant_profile_id is not None:
            ap = _get_row(db, ApplicantProfile, prof.applicant_profile_id)
            if ap and ap.user_id:
                u = _get_row(db, User, ap.user_id)
                if u and u.email:
                    emails.add(_norm_str(u.email))
        if prof.phd_candidate_id is not None:
            cand = _get_row(db, PhdCandidate, prof.phd_candidate_id)
            if cand and cand.email:
                emails.add(_norm_str(cand.email))
        if prof.supervisor_id is not None:
            sup = _get_row(db, PhdSupervisor, prof.supervisor_id)
            if sup and sup.email:
                emails.add(_norm_str(sup.email))
        return {e for e in emails if e}

    @classmethod
    def _can_share_profile_with_target(
        cls, db: Session, existing_prof: AnveshanScopusProfile, target: _ScopusTarget
    ) -> bool:
        if target.kind == "SUPERVISOR":
            if existing_prof.supervisor_id is not None and existing_prof.supervisor_id != target.supervisor_id:
                return False
            if existing_prof.applicant_profile_id is None and existing_prof.phd_candidate_id is None:
                return False
        else:
            if (
                existing_prof.applicant_profile_id is not None
                and existing_prof.applicant_profile_id != target.applicant_profile_id
            ):
                return False
            if (
                existing_prof.phd_candidate_id is not None
                and existing_prof.phd_candidate_id != target.phd_candidate_id
            ):
                return False
            if existing_prof.supervisor_id is None:
                return False

        if target.user_id is not None and existing_prof.user_id == target.user_id:
            return True
        existing_emails = cls._profile_identity_emails(db, existing_prof)
        return bool(target.email and target.email in existing_emails)

    @classmethod
    def _attach_target_to_profile(
        cls, db: Session, prof: AnveshanScopusProfile, target: _ScopusTarget
    ) -> None:
        if target.kind == "SUPERVISOR":
            if prof.supervisor_id is None:
                prof.supervisor_id = target.supervisor_id
        else:
            bundle = target.bundle
            ap = bundle.profile
            if ap is None and bundle.user is not None and bundle.candidate is None:
                ap = AnveshanScholarService._ensure_applicant_profile(db, bundle)
            if bundle.user is not None and prof.user_id is None:
                prof.user_id = bundle.user.id
            if ap is not None and prof.applicant_profile_id is None:
                prof.applicant_profile_id = ap.id
            if bundle.candidate is not None and prof.phd_candidate_id is None:
                prof.phd_candidate_id = bundle.candidate.id

    @classmethod
    def _get_or_create_profile_for_target(
        cls, db: Session, target: _ScopusTarget
    ) -> AnveshanScopusProfile:
        if target.kind == "SCHOLAR":
            return cls._get_or_create_profile_for_bundle(db, target.bundle)
        existing = cls._find_profile_for_target(db, target)
        if existing is not None:
            return existing
        prof = AnveshanScopusProfile(
            id=uuid.uuid4(),
            supervisor_id=target.supervisor_id,
            verification_status=ScopusVerificationStatus.UNLINKED.value,
            sync_status=ScopusSyncStatus.NEVER_SYNCED.value,
        )
        db.add(prof)
        db.flush()
        return prof

    @classmethod
    def _get_or_create_profile_for_bundle(
        cls, db: Session, bundle
    ) -> AnveshanScopusProfile:
        existing = cls._find_profile_for_bundle(db, bundle)
        if existing is not None:
            if bundle.user is not None and existing.user_id is None:
                existing.user_id = bundle.user.id
            if bundle.profile is not None and existing.applicant_profile_id is None:
                existing.applicant_profile_id = bundle.profile.id
            if bundle.candidate is not None and existing.phd_candidate_id is None:
                existing.phd_candidate_id = bundle.candidate.id
            return existing

        ap = bundle.profile
        if ap is None and bundle.user is not None and bundle.candidate is None:
            ap = AnveshanScholarService._ensure_applicant_profile(db, bundle)

        prof = AnveshanScopusProfile(
            id=uuid.uuid4(),
            user_id=bundle.user.id if bundle.user else None,
            applicant_profile_id=ap.id if ap else None,
            phd_candidate_id=bundle.candidate.id if bundle.candidate else None,
            verification_status=ScopusVerificationStatus.UNLINKED.value,
            sync_status=ScopusSyncStatus.NEVER_SYNCED.value,
        )
        db.add(prof)
        db.flush()
        return prof

    @staticmethod
    def _find_duplicate_holder(
        db: Session,
        scopus_author_id: str,
        *,
        exclude_profile_id: Optional[uuid.UUID] = None,
    ) -> Optional[AnveshanScopusProfile]:
        clean = scopus_author_id.strip()
        for prof in db.scalars(select(AnveshanScopusProfile)).all():
            if exclude_profile_id is not None and prof.id == exclude_profile_id:
                continue
            if (
                prof.verification_status == ScopusVerificationStatus.VERIFIED.value
                and (prof.verified_scopus_id or "").strip() == clean
            ):
                return prof
            if (
                prof.verification_status == ScopusVerificationStatus.PENDING_VERIFICATION.value
                and (prof.pending_review_scopus_id or "").strip() == clean
            ):
                return prof
        return None

    @classmethod
    def _describe_profile_owner(
        cls, db: Session, prof: AnveshanScopusProfile
    ) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        for b in AnveshanScholarService._build_universe(db):
            if (
                (prof.user_id is not None and b.item.user_id == prof.user_id)
                or (prof.applicant_profile_id is not None and b.item.applicant_profile_id == prof.applicant_profile_id)
                or (prof.phd_candidate_id is not None and b.item.phd_candidate_id == prof.phd_candidate_id)
            ):
                role = "SUPERVISOR_AND_SCHOLAR" if prof.supervisor_id else "RESEARCH_SCHOLAR"
                return b.item.scholar_id, b.item.scholar_name, role
        if prof.supervisor_id is not None:
            sup = _get_row(db, PhdSupervisor, prof.supervisor_id)
            if sup is not None:
                return str(sup.id), sup.full_name, (sup.faculty_category or "SUPERVISOR")
        return None, None, None

    @classmethod
    def lookup_author_preview(
        cls,
        db: Session,
        scopus_author_id: str,
        *,
        scholar_id: Optional[uuid.UUID] = None,
        supervisor_id: Optional[uuid.UUID] = None,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScopusAuthorPreviewOut:
        clean_id = validate_scopus_author_id(scopus_author_id)
        sc_client = client or ElsevierScopusClient()

        target: Optional[_ScopusTarget] = None
        scholar_name = ""
        current_prof_id: Optional[uuid.UUID] = None
        if scholar_id is not None or supervisor_id is not None:
            target = cls._resolve_target(db, scholar_id=scholar_id, supervisor_id=supervisor_id)
            scholar_name = target.display_name
            cur = cls._find_profile_for_target(db, target)
            if cur is not None:
                current_prof_id = cur.id

        dup_prof = cls._find_duplicate_holder(db, clean_id, exclude_profile_id=current_prof_id)
        dup_sid: Optional[str] = None
        dup_name: Optional[str] = None
        dup_role: Optional[str] = None
        dup_same_person = False
        if dup_prof is not None:
            dup_sid, dup_name, dup_role = cls._describe_profile_owner(db, dup_prof)
            if target is not None and cls._can_share_profile_with_target(db, dup_prof, target):
                dup_same_person = True

        if not sc_client.is_configured:
            note = "Elsevier API key is not configured on backend; live Scopus lookup was skipped."
            if dup_same_person:
                note += " Same individual detected across SHODHSETU directories: saving will share the existing Scopus profile."
            return ScopusAuthorPreviewOut(
                scopus_author_id=clean_id,
                lookup_performed=False,
                lookup_status="API_KEY_NOT_CONFIGURED",
                author_retrieval_entitlement_status="UNCONFIGURED",
                entitlement_note=note,
                duplicate_conflict_scholar_id=dup_sid,
                duplicate_conflict_scholar_name=dup_name,
                duplicate_is_same_person=dup_same_person,
                duplicate_conflict_role=dup_role,
            )

        try:
            lookup = sc_client.fetch_author_profile(clean_id)
            mismatch = _detect_author_mismatch(scholar_name, lookup)
            ent_note = lookup.entitlement_note
            if dup_same_person:
                prefix = (
                    "Same individual matched across Research Scholars and Supervisor directories; "
                    "saving will share the existing Scopus profile without duplicating data."
                )
                ent_note = f"{prefix} {ent_note}".strip() if ent_note else prefix
            db.add(
                AnveshanScopusSyncLog(
                    id=uuid.uuid4(),
                    scopus_profile_id=current_prof_id,
                    scopus_author_id=clean_id,
                    trigger_type="LOOKUP_PREVIEW",
                    status="PARTIAL" if lookup.publication_derived_metrics else "SUCCESS",
                    api_requests_made=lookup.api_requests_made,
                    retries_attempted=lookup.retries_attempted,
                    http_status=lookup.http_status or 200,
                    error_code=lookup.elsevier_error_code,
                    error_message=lookup.elsevier_error_detail,
                    rate_limit_limit=lookup.rate_limit.limit,
                    rate_limit_remaining=lookup.rate_limit.remaining,
                    rate_limit_reset_at=lookup.rate_limit.reset_at,
                    started_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                )
            )
            db.commit()
            return ScopusAuthorPreviewOut(
                scopus_author_id=clean_id,
                lookup_performed=True,
                lookup_status="PARTIAL_SEARCH_FALLBACK" if lookup.publication_derived_metrics else "MATCHED",
                scopus_author_name=lookup.full_name,
                scopus_affiliation_name=lookup.affiliation_name,
                scopus_subject_areas=lookup.subject_areas,
                scopus_profile_url=lookup.profile_url,
                orcid=lookup.orcid,
                total_publications=lookup.total_publications,
                total_citations=lookup.total_citations,
                h_index=lookup.h_index,
                metrics_entitlement_status=lookup.metrics_entitlement_status,
                author_retrieval_entitlement_status=lookup.author_retrieval_entitlement_status,
                publication_derived_metrics=lookup.publication_derived_metrics,
                http_status=lookup.http_status or 200,
                elsevier_error_code=lookup.elsevier_error_code,
                elsevier_error_message=lookup.elsevier_error_detail,
                entitlement_note=ent_note,
                possible_mismatch_warning=mismatch,
                duplicate_conflict_scholar_id=dup_sid,
                duplicate_conflict_scholar_name=dup_name,
                duplicate_is_same_person=dup_same_person,
                duplicate_conflict_role=dup_role,
                recent_publications=[
                    p for p in (getattr(lookup, "recent_publications", None) or [])
                ],
                co_authors=list(getattr(lookup, "co_authors", None) or []),
            )
        except ScopusNotFoundError as exc:
            return ScopusAuthorPreviewOut(
                scopus_author_id=clean_id,
                lookup_performed=True,
                lookup_status="NOT_FOUND",
                author_retrieval_entitlement_status="NOT_FOUND",
                http_status=exc.http_status or 404,
                elsevier_error_code=exc.elsevier_error_code,
                elsevier_error_message=exc.elsevier_error_detail,
                entitlement_note=exc.message,
                duplicate_conflict_scholar_id=dup_sid,
                duplicate_conflict_scholar_name=dup_name,
                duplicate_is_same_person=dup_same_person,
                duplicate_conflict_role=dup_role,
            )
        except ScopusClientError as exc:
            db.add(
                AnveshanScopusSyncLog(
                    id=uuid.uuid4(),
                    scopus_profile_id=current_prof_id,
                    scopus_author_id=clean_id,
                    trigger_type="LOOKUP_PREVIEW",
                    status="FAILED",
                    http_status=exc.http_status,
                    error_code=exc.elsevier_error_code or exc.code,
                    error_message=exc.message,
                    rate_limit_limit=exc.rate_limit_limit,
                    rate_limit_remaining=exc.rate_limit_remaining,
                    rate_limit_reset_at=exc.rate_limit_reset_at,
                    started_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                )
            )
            db.commit()
            return ScopusAuthorPreviewOut(
                scopus_author_id=clean_id,
                lookup_performed=True,
                lookup_status=exc.code,
                author_retrieval_entitlement_status="AUTH_FAILED" if isinstance(exc, ScopusAuthError) else "ENTITLEMENT_RESTRICTED",
                http_status=exc.http_status,
                elsevier_error_code=exc.elsevier_error_code,
                elsevier_error_message=exc.elsevier_error_detail,
                entitlement_note=exc.message,
                duplicate_conflict_scholar_id=dup_sid,
                duplicate_conflict_scholar_name=dup_name,
                duplicate_is_same_person=dup_same_person,
                duplicate_conflict_role=dup_role,
            )

    @classmethod
    def candidate_submit_scopus_id(
        cls,
        db: Session,
        current_user: User,
        payload: CandidateScopusSubmitRequest,
        *,
        client: Optional[ElsevierScopusClient] = None,
        commit: bool = True,
    ) -> ScholarScopusSummaryOut:
        clean_id = validate_scopus_author_id(payload.scopus_author_id)
        bundle = AnveshanScholarService._find_bundle(db, current_user.id)
        prof = cls._get_or_create_profile_for_bundle(db, bundle)
        now = datetime.now(timezone.utc)

        prev_status = prof.verification_status
        prev_verified = prof.verified_scopus_id

        # Check duplicates against other verified/pending scholars or supervisors
        dup_holder = cls._find_duplicate_holder(db, clean_id, exclude_profile_id=prof.id)
        dup_warning: Optional[str] = None
        if dup_holder is not None:
            target = cls._resolve_target(db, scholar_id=current_user.id)
            if cls._can_share_profile_with_target(db, dup_holder, target):
                if (
                    prof.id != dup_holder.id
                    and prof.verification_status == ScopusVerificationStatus.UNLINKED.value
                    and not prof.verified_scopus_id
                    and not prof.pending_review_scopus_id
                ):
                    db.delete(prof)
                    db.flush()
                cls._attach_target_to_profile(db, dup_holder, target)
                prof = dup_holder
                dup_holder = None
            else:
                _, dup_name, _ = cls._describe_profile_owner(db, dup_holder)
                dup_warning = f"Duplicate Scopus Author ID warning: already linked/pending for '{dup_name or dup_holder.id}'."

        lookup: Optional[ScopusAuthorLookupResult] = None
        sc_client = client or ElsevierScopusClient()
        if sc_client.is_configured:
            try:
                lookup = sc_client.fetch_author_profile(clean_id)
            except ScopusClientError:
                lookup = None

        mismatch_warning = _detect_author_mismatch(bundle.item.scholar_name, lookup)
        combined_warning = " ".join(w for w in (dup_warning, mismatch_warning) if w) or None

        # CRITICAL: Never let candidate submission overwrite already verified institutional ID
        prof.candidate_submitted_scopus_id = clean_id
        prof.candidate_submitted_at = now
        if combined_warning:
            prof.possible_mismatch_warning = combined_warning

        if prof.verification_status == ScopusVerificationStatus.VERIFIED.value and prof.verified_scopus_id:
            if prof.verified_scopus_id != clean_id:
                prof.pending_review_scopus_id = clean_id
                note = payload.notes or "Candidate submitted an alternate Scopus Author ID; verified ID preserved pending Manager review."
            else:
                note = payload.notes or "Candidate confirmed verified Scopus Author ID."
            new_status = prof.verification_status
        else:
            prof.pending_review_scopus_id = clean_id
            new_status = (
                ScopusVerificationStatus.CONFLICT.value
                if dup_holder is not None
                else ScopusVerificationStatus.PENDING_VERIFICATION.value
            )
            prof.verification_status = new_status
            if lookup is not None:
                cls._apply_lookup_metadata(prof, lookup)
            note = payload.notes or "Candidate submitted Scopus Author ID for Manager verification."

        db.add(
            AnveshanScopusLinkHistory(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                action_type="CANDIDATE_SUBMITTED",
                previous_scopus_id=prev_verified or prof.pending_review_scopus_id,
                new_scopus_id=clean_id,
                previous_status=prev_status,
                new_status=new_status,
                actor_user_id=current_user.id,
                actor_role="APPLICANT",
                reason=note,
                matched_author_snapshot={
                    "scopus_author_name": lookup.full_name,
                    "scopus_affiliation_name": lookup.affiliation_name,
                    "h_index": lookup.h_index,
                    "total_publications": lookup.total_publications,
                }
                if lookup
                else None,
            )
        )
        _audit(
            db,
            action="CANDIDATE_SCOPUS_ID_SUBMITTED",
            entity_name="anveshan_scopus_profiles",
            entity_id=prof.id,
            actor_user_id=current_user.id,
            details={"submitted_scopus_id": clean_id, "new_status": new_status},
        )
        if commit:
            db.commit()
            db.refresh(prof)
        return cls._to_summary(prof)

    @staticmethod
    def _apply_lookup_metadata(prof: AnveshanScopusProfile, lookup: ScopusAuthorLookupResult) -> None:
        prof.scopus_author_eid = lookup.scopus_author_eid
        prof.scopus_author_name = lookup.full_name
        prof.scopus_affiliation_name = lookup.affiliation_name
        prof.scopus_affiliation_id = lookup.affiliation_id
        prof.scopus_subject_areas = lookup.subject_areas
        prof.scopus_profile_url = lookup.profile_url
        prof.orcid = lookup.orcid
        if lookup.total_publications is not None:
            prof.total_publications = lookup.total_publications
        if lookup.total_citations is not None:
            prof.total_citations = lookup.total_citations
        if lookup.h_index is not None:
            prof.h_index = lookup.h_index
        prof.metrics_entitlement_status = lookup.metrics_entitlement_status
        if lookup.entitlement_note:
            prof.last_entitlement_note = lookup.entitlement_note

    @classmethod
    def _manager_link_target(
        cls,
        db: Session,
        target: _ScopusTarget,
        payload: ManagerScopusLinkRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
        commit: bool = True,
    ) -> ScholarScopusDetailOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers can link or verify Scopus Author IDs.")

        clean_id = validate_scopus_author_id(payload.scopus_author_id)
        prof = cls._get_or_create_profile_for_target(db, target)

        dup_holder = cls._find_duplicate_holder(db, clean_id, exclude_profile_id=prof.id)
        shared_existing_profile = False
        if dup_holder is not None:
            if cls._can_share_profile_with_target(db, dup_holder, target):
                # Same individual across Research Scholars & Supervisor directories -> share ONE Scopus profile
                if (
                    prof.id != dup_holder.id
                    and prof.verification_status == ScopusVerificationStatus.UNLINKED.value
                    and not prof.verified_scopus_id
                    and not prof.pending_review_scopus_id
                ):
                    db.delete(prof)
                    db.flush()
                cls._attach_target_to_profile(db, dup_holder, target)
                prof = dup_holder
                shared_existing_profile = True
            elif (
                payload.verify_immediately
                or dup_holder.verification_status == ScopusVerificationStatus.VERIFIED.value
            ):
                _, dup_name, _ = cls._describe_profile_owner(db, dup_holder)
                raise PhdConflictError(
                    f"Scopus Author ID '{clean_id}' is already verified or pending for '{dup_name or dup_holder.id}'. Unlink the existing assignment first.",
                    code="SCOPUS_DUPLICATE_AUTHOR_ID",
                )

        lookup: Optional[ScopusAuthorLookupResult] = None
        api_lookup_failed = False
        api_failure_msg: Optional[str] = None
        sc_client = client or ElsevierScopusClient()
        if sc_client.is_configured:
            try:
                lookup = sc_client.fetch_author_profile(clean_id)
                cls._apply_lookup_metadata(prof, lookup)
            except ScopusNotFoundError as exc:
                raise PhdNotFoundError(exc.message) from exc
            except ScopusClientError as exc:
                # Preserve existing verified/cached data on API failure; never auto-verify or expose publicly
                api_lookup_failed = True
                api_failure_msg = exc.message
                prof.last_entitlement_note = exc.message
                prof.last_sync_error = exc.message

        prev_verified = prof.verified_scopus_id
        prev_status = prof.verification_status
        now = datetime.now(timezone.utc)
        if lookup is not None:
            prof.possible_mismatch_warning = _detect_author_mismatch(target.display_name, lookup)
        if payload.notes is not None:
            prof.verification_notes = payload.notes

        already_verified_shared = (
            shared_existing_profile
            and prof.verification_status == ScopusVerificationStatus.VERIFIED.value
            and prof.verified_scopus_id == clean_id
        )
        # Critical safeguards:
        # 1) Only Manager actions verify.
        # 2) An API failure must NEVER produce a verified or publicly visible profile.
        should_verify = (payload.verify_immediately and not api_lookup_failed) or already_verified_shared
        if should_verify:
            if shared_existing_profile and prev_verified == clean_id:
                action_type = "SHARED_DIRECTORY_LINKED"
            elif prev_verified and prev_verified != clean_id:
                action_type = "REASSIGNED"
            else:
                action_type = "VERIFIED"
            prof.verified_scopus_id = clean_id
            prof.pending_review_scopus_id = None
            prof.verification_status = ScopusVerificationStatus.VERIFIED.value
            prof.verified_by_user_id = prof.verified_by_user_id or actor.user_id
            prof.verified_at = prof.verified_at or now
            prof.is_public_enabled = bool(payload.is_public_enabled)
            if not prof.scopus_profile_url:
                prof.scopus_profile_url = f"https://www.scopus.com/authid/detail.uri?authorId={clean_id}"
            if prof.next_scheduled_sync_at is None:
                prof.next_scheduled_sync_at = now + timedelta(days=settings.SCOPUS_SYNC_INTERVAL_DAYS)
        else:
            if api_lookup_failed and prev_verified:
                # Keep previously verified Scopus ID intact when reassign/verification API lookup fails
                action_type = "API_VERIFICATION_BLOCKED"
                prof.pending_review_scopus_id = clean_id
                prof.verification_status = prev_status
            else:
                action_type = (
                    "API_VERIFICATION_BLOCKED"
                    if api_lookup_failed and payload.verify_immediately
                    else ("SHARED_DIRECTORY_LINKED" if shared_existing_profile else "MANAGER_ASSIGNED")
                )
                prof.pending_review_scopus_id = clean_id
                prof.verification_status = ScopusVerificationStatus.PENDING_VERIFICATION.value
                prof.is_public_enabled = False

        db.add(
            AnveshanScopusLinkHistory(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                action_type=action_type,
                previous_scopus_id=prev_verified,
                new_scopus_id=clean_id,
                previous_status=prev_status,
                new_status=prof.verification_status,
                actor_user_id=actor.user_id,
                actor_role=actor.actor_role,
                reason=payload.notes or f"Manager action ({target.kind}): {action_type}",
                matched_author_snapshot={
                    "scopus_author_name": lookup.full_name,
                    "scopus_affiliation_name": lookup.affiliation_name,
                    "h_index": lookup.h_index,
                    "total_publications": lookup.total_publications,
                }
                if lookup
                else None,
            )
        )
        _audit(
            db,
            action=f"SCOPUS_{action_type}",
            entity_name="anveshan_scopus_profiles",
            entity_id=prof.id,
            actor_user_id=actor.user_id,
            details={
                "target_type": target.kind,
                "target_id": str(target.target_id),
                "previous_scopus_id": prev_verified,
                "new_scopus_id": clean_id,
                "verification_status": prof.verification_status,
                "shared_existing_profile": shared_existing_profile,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        if should_verify and not shared_existing_profile:
            _notify_scholar(
                db,
                user_id=prof.user_id,
                title="Scopus Author ID Verified",
                message=f"Your Scopus Author ID ({clean_id}) has been verified by the SHODHSETU Research Manager.",
            )
        if commit:
            db.commit()

            if should_verify and sc_client.is_configured and prof.last_successful_sync_at is None:
                cls.sync_profile_by_id(
                    db,
                    prof.id,
                    trigger_type="INITIAL_VERIFICATION",
                    actor_user_id=actor.user_id,
                    client=sc_client,
                    force=True,
                )
        else:
            db.flush()

        return cls._target_scopus_detail(db, target)

    @classmethod
    def manager_link_or_reassign_scopus_id(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        payload: ManagerScopusLinkRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
        commit: bool = True,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, scholar_id=scholar_id)
        return cls._manager_link_target(
            db, target, payload, actor, audit_meta, client=client, commit=commit
        )

    @classmethod
    def manager_link_supervisor_scopus_id(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: ManagerScopusLinkRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
        commit: bool = True,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, supervisor_id=supervisor_id)
        return cls._manager_link_target(
            db, target, payload, actor, audit_meta, client=client, commit=commit
        )

    @classmethod
    def _manager_verify_target(
        cls,
        db: Session,
        target: _ScopusTarget,
        payload: ManagerScopusVerifyRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScholarScopusDetailOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may verify Scopus IDs.")

        prof = cls._find_profile_for_target(db, target)
        if prof is None:
            raise PhdNotFoundError("No Scopus link record found for this researcher.")

        target_id = prof.pending_review_scopus_id or prof.candidate_submitted_scopus_id
        if not target_id:
            raise PhdValidationError("No pending Scopus Author ID is awaiting verification.")

        prev_verified = prof.verified_scopus_id
        prev_status = prof.verification_status
        now = datetime.now(timezone.utc)
        sc_client = client or ElsevierScopusClient()

        if payload.approve:
            dup_holder = cls._find_duplicate_holder(db, target_id, exclude_profile_id=prof.id)
            if dup_holder is not None and dup_holder.verification_status == ScopusVerificationStatus.VERIFIED.value:
                _, dup_name, _ = cls._describe_profile_owner(db, dup_holder)
                raise PhdConflictError(
                    f"Cannot verify Scopus Author ID '{target_id}' because it is already verified for '{dup_name or dup_holder.id}'.",
                    code="SCOPUS_DUPLICATE_AUTHOR_ID",
                )
            if sc_client.is_configured:
                try:
                    lookup = sc_client.fetch_author_profile(target_id)
                    cls._apply_lookup_metadata(prof, lookup)
                    prof.possible_mismatch_warning = _detect_author_mismatch(target.display_name, lookup)
                except ScopusClientError as exc:
                    prof.last_entitlement_note = exc.message
                    prof.last_sync_error = exc.message
                    if not prev_verified:
                        prof.is_public_enabled = False
                    db.add(
                        AnveshanScopusLinkHistory(
                            id=uuid.uuid4(),
                            scopus_profile_id=prof.id,
                            action_type="API_VERIFICATION_BLOCKED",
                            previous_scopus_id=prev_verified,
                            new_scopus_id=target_id,
                            previous_status=prev_status,
                            new_status=prof.verification_status,
                            actor_user_id=actor.user_id,
                            actor_role=actor.actor_role,
                            reason=f"Verification blocked because Elsevier API failed: {exc.message}",
                        )
                    )
                    db.commit()
                    raise PhdValidationError(
                        f"Cannot verify Scopus Author ID '{target_id}' because Elsevier API verification failed: {exc.message}"
                    ) from exc

            action_type = "REASSIGNED" if (prev_verified and prev_verified != target_id) else "VERIFIED"
            prof.verified_scopus_id = target_id
            prof.pending_review_scopus_id = None
            prof.verification_status = ScopusVerificationStatus.VERIFIED.value
            prof.verified_by_user_id = actor.user_id
            prof.verified_at = now
            prof.is_public_enabled = payload.is_public_enabled
            if not prof.scopus_profile_url:
                prof.scopus_profile_url = f"https://www.scopus.com/authid/detail.uri?authorId={target_id}"
            prof.next_scheduled_sync_at = now + timedelta(days=settings.SCOPUS_SYNC_INTERVAL_DAYS)
        else:
            action_type = "REJECTED"
            prof.pending_review_scopus_id = None
            if prev_verified:
                prof.verification_status = ScopusVerificationStatus.VERIFIED.value
            else:
                prof.verification_status = ScopusVerificationStatus.REJECTED.value

        prof.verification_notes = payload.notes
        db.add(
            AnveshanScopusLinkHistory(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                action_type=action_type,
                previous_scopus_id=prev_verified,
                new_scopus_id=target_id,
                previous_status=prev_status,
                new_status=prof.verification_status,
                actor_user_id=actor.user_id,
                actor_role=actor.actor_role,
                reason=payload.notes or (
                    "Verified by Research Manager" if payload.approve else "Rejected by Research Manager"
                ),
            )
        )
        _audit(
            db,
            action=f"SCOPUS_{action_type}",
            entity_name="anveshan_scopus_profiles",
            entity_id=prof.id,
            actor_user_id=actor.user_id,
            details={
                "target_type": target.kind,
                "target_id": str(target.target_id),
                "scopus_id": target_id,
                "approved": payload.approve,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        _notify_scholar(
            db,
            user_id=prof.user_id,
            title="Scopus Author ID Verification Update",
            message=(
                f"Your submitted Scopus Author ID ({target_id}) has been verified."
                if payload.approve
                else f"Your submitted Scopus Author ID ({target_id}) was not approved: {payload.notes or 'Please review and resubmit.'}"
            ),
        )
        db.commit()

        if payload.approve and sc_client.is_configured:
            cls.sync_profile_by_id(
                db,
                prof.id,
                trigger_type="INITIAL_VERIFICATION",
                actor_user_id=actor.user_id,
                client=sc_client,
                force=True,
            )

        return cls._target_scopus_detail(db, target)

    @classmethod
    def manager_verify_pending(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        payload: ManagerScopusVerifyRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, scholar_id=scholar_id)
        return cls._manager_verify_target(db, target, payload, actor, audit_meta, client=client)

    @classmethod
    def manager_verify_supervisor_pending(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: ManagerScopusVerifyRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, supervisor_id=supervisor_id)
        return cls._manager_verify_target(db, target, payload, actor, audit_meta, client=client)

    @classmethod
    def _manager_unlink_target(
        cls,
        db: Session,
        target: _ScopusTarget,
        payload: ManagerScopusUnlinkRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ScholarScopusDetailOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may unlink Scopus Author IDs.")

        prof = cls._find_profile_for_target(db, target)
        if prof is None:
            raise PhdNotFoundError("No Scopus link record found for this researcher.")

        prev_verified = prof.verified_scopus_id or prof.pending_review_scopus_id
        prev_status = prof.verification_status

        prof.verified_scopus_id = None
        prof.pending_review_scopus_id = None
        prof.verification_status = ScopusVerificationStatus.UNLINKED.value
        prof.verification_notes = payload.reason
        prof.next_scheduled_sync_at = None

        db.add(
            AnveshanScopusLinkHistory(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                action_type="UNLINKED",
                previous_scopus_id=prev_verified,
                new_scopus_id=None,
                previous_status=prev_status,
                new_status=ScopusVerificationStatus.UNLINKED.value,
                actor_user_id=actor.user_id,
                actor_role=actor.actor_role,
                reason=payload.reason or "Scopus Author ID unlinked by Research Manager",
            )
        )
        _audit(
            db,
            action="SCOPUS_UNLINKED",
            entity_name="anveshan_scopus_profiles",
            entity_id=prof.id,
            actor_user_id=actor.user_id,
            details={
                "target_type": target.kind,
                "target_id": str(target.target_id),
                "previous_scopus_id": prev_verified,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        return cls._target_scopus_detail(db, target)

    @classmethod
    def manager_unlink_scopus_id(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        payload: ManagerScopusUnlinkRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, scholar_id=scholar_id)
        return cls._manager_unlink_target(db, target, payload, actor, audit_meta)

    @classmethod
    def manager_unlink_supervisor_scopus_id(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        payload: ManagerScopusUnlinkRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, supervisor_id=supervisor_id)
        return cls._manager_unlink_target(db, target, payload, actor, audit_meta)

    @staticmethod
    def _upsert_publication(
        db: Session,
        prof: AnveshanScopusProfile,
        pub_payload: ScopusPublicationPayload,
        now: datetime,
    ) -> AnveshanScopusPublication:
        existing_pubs = list(db.scalars(select(AnveshanScopusPublication)).all())
        matched: Optional[AnveshanScopusPublication] = None
        norm_eid = _norm_str(pub_payload.scopus_eid)
        norm_doi = _norm_str(pub_payload.doi)
        norm_pub_id = _norm_str(pub_payload.scopus_pub_id)

        for cand in existing_pubs:
            if norm_eid and _norm_str(cand.scopus_eid) == norm_eid:
                matched = cand
                break
            if norm_doi and _norm_str(cand.doi) == norm_doi:
                matched = cand
                break
            if norm_pub_id and _norm_str(cand.scopus_pub_id) == norm_pub_id:
                matched = cand
                break

        parsed_date = _parse_iso_date(pub_payload.publication_date)
        if matched is None:
            matched = AnveshanScopusPublication(
                id=uuid.uuid4(),
                scopus_eid=pub_payload.scopus_eid,
                scopus_pub_id=pub_payload.scopus_pub_id,
                doi=pub_payload.doi,
                title=pub_payload.title,
                source_title=pub_payload.source_title,
                issn=pub_payload.issn,
                publication_date=parsed_date,
                publication_year=pub_payload.publication_year or (parsed_date.year if parsed_date else None),
                document_type=pub_payload.document_type,
                cited_by_count=pub_payload.cited_by_count,
                co_authors_json=pub_payload.co_authors or None,
                scopus_link_url=pub_payload.scopus_link_url,
                open_access_flag=pub_payload.open_access_flag,
                data_source="SCOPUS",
                last_synced_at=now,
            )
            db.add(matched)
            db.flush()
        else:
            if pub_payload.scopus_eid and not matched.scopus_eid:
                matched.scopus_eid = pub_payload.scopus_eid
            if pub_payload.scopus_pub_id and not matched.scopus_pub_id:
                matched.scopus_pub_id = pub_payload.scopus_pub_id
            if pub_payload.doi and not matched.doi:
                matched.doi = pub_payload.doi
            if pub_payload.title:
                matched.title = pub_payload.title
            if pub_payload.source_title:
                matched.source_title = pub_payload.source_title
            if pub_payload.issn:
                matched.issn = pub_payload.issn
            if parsed_date:
                matched.publication_date = parsed_date
                matched.publication_year = pub_payload.publication_year or parsed_date.year
            elif pub_payload.publication_year:
                matched.publication_year = pub_payload.publication_year
            if pub_payload.document_type:
                matched.document_type = pub_payload.document_type
            matched.cited_by_count = max(matched.cited_by_count or 0, pub_payload.cited_by_count or 0)
            if pub_payload.co_authors:
                matched.co_authors_json = pub_payload.co_authors
            if pub_payload.scopus_link_url:
                matched.scopus_link_url = pub_payload.scopus_link_url
            if pub_payload.open_access_flag is not None:
                matched.open_access_flag = pub_payload.open_access_flag
            matched.last_synced_at = now

        existing_link = next(
            (
                lnk
                for lnk in db.scalars(
                    select(AnveshanScopusPublicationLink).where(
                        AnveshanScopusPublicationLink.scopus_profile_id == prof.id
                    )
                ).all()
                if lnk.publication_id == matched.id
            ),
            None,
        )
        if existing_link is None:
            db.add(
                AnveshanScopusPublicationLink(
                    id=uuid.uuid4(),
                    scopus_profile_id=prof.id,
                    publication_id=matched.id,
                    is_active=True,
                )
            )
        else:
            existing_link.is_active = True

        return matched

    @classmethod
    def _weekly_requests_used(cls, db: Session, now: datetime) -> int:
        cutoff = now - timedelta(days=7)
        total = 0
        for log in db.scalars(select(AnveshanScopusSyncLog)).all():
            started = log.started_at
            if started is not None and started.tzinfo is None:
                started = started.replace(tzinfo=timezone.utc)
            if started is not None and started >= cutoff:
                total += int(log.api_requests_made or 0)
        return total

    @classmethod
    def sync_profile_by_id(
        cls,
        db: Session,
        profile_id: uuid.UUID,
        *,
        trigger_type: str = "MANUAL_REFRESH",
        actor_user_id: Optional[uuid.UUID] = None,
        client: Optional[ElsevierScopusClient] = None,
        force: bool = False,
    ) -> AnveshanScopusSyncLog:
        prof = db.scalar(select(AnveshanScopusProfile).where(AnveshanScopusProfile.id == profile_id))
        if prof is None:
            raise PhdNotFoundError("Scopus profile not found.")
        if prof.verification_status != ScopusVerificationStatus.VERIFIED.value or not prof.verified_scopus_id:
            raise PhdValidationError("Scopus synchronization is only permitted after Manager verification.")

        now = datetime.now(timezone.utc)
        if trigger_type == "MANUAL_REFRESH" and not force and prof.last_sync_attempt_at is not None:
            last_att = prof.last_sync_attempt_at
            if last_att.tzinfo is None:
                last_att = last_att.replace(tzinfo=timezone.utc)
            cooldown = timedelta(minutes=settings.SCOPUS_MANUAL_REFRESH_COOLDOWN_MINUTES)
            if now - last_att < cooldown:
                raise PhdValidationError(
                    f"Manual refresh cooldown active. Please wait {settings.SCOPUS_MANUAL_REFRESH_COOLDOWN_MINUTES} minutes between manual refreshes."
                )

        if cls._weekly_requests_used(db, now) >= settings.SCOPUS_WEEKLY_QUOTA_BUDGET:
            log = AnveshanScopusSyncLog(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                scopus_author_id=prof.verified_scopus_id,
                trigger_type=trigger_type,
                triggered_by_user_id=actor_user_id,
                status="RATE_LIMITED",
                error_code="SCOPUS_WEEKLY_QUOTA_BUDGET_REACHED",
                error_message="Backend weekly Scopus API safety budget reached; existing verified data preserved.",
                started_at=now,
                completed_at=now,
            )
            prof.sync_status = ScopusSyncStatus.RATE_LIMITED.value
            prof.last_sync_attempt_at = now
            prof.last_sync_error = log.error_message
            db.add(log)
            db.commit()
            return log

        sc_client = client or ElsevierScopusClient()
        if not sc_client.is_configured:
            log = AnveshanScopusSyncLog(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                scopus_author_id=prof.verified_scopus_id,
                trigger_type=trigger_type,
                triggered_by_user_id=actor_user_id,
                status="SKIPPED",
                error_code="SCOPUS_NOT_CONFIGURED",
                error_message="ELSEVIER_API_KEY is not configured; synchronization skipped safely.",
                started_at=now,
                completed_at=now,
            )
            db.add(log)
            db.commit()
            return log

        author_id = prof.verified_scopus_id
        prof.last_sync_attempt_at = now
        total_requests = 0
        total_retries = 0
        last_rl = None

        try:
            author_res = sc_client.fetch_author_profile(author_id)
            total_requests += author_res.api_requests_made
            total_retries += author_res.retries_attempted
            last_rl = author_res.rate_limit
            cls._apply_lookup_metadata(prof, author_res)

            pubs_res = sc_client.search_author_publications(author_id)
            total_requests += pubs_res.api_requests_made
            total_retries += pubs_res.retries_attempted
            if pubs_res.rate_limit.limit is not None:
                last_rl = pubs_res.rate_limit

            upserted_pubs: List[AnveshanScopusPublication] = []
            for p_item in pubs_res.publications:
                upserted_pubs.append(cls._upsert_publication(db, prof, p_item, now))

            # Fallback totals derived from retrieved publications if metrics view was restricted
            yearly_pubs: Dict[str, int] = {}
            yearly_cites_fallback: Dict[str, int] = {}
            pub_ids_for_citations: List[str] = []
            for pub in upserted_pubs:
                if pub.scopus_pub_id:
                    pub_ids_for_citations.append(pub.scopus_pub_id)
                if pub.publication_year:
                    yr_key = str(pub.publication_year)
                    yearly_pubs[yr_key] = yearly_pubs.get(yr_key, 0) + 1
                    yearly_cites_fallback[yr_key] = yearly_cites_fallback.get(yr_key, 0) + int(pub.cited_by_count or 0)

            if prof.total_publications is None:
                prof.total_publications = pubs_res.total_results_reported or len(upserted_pubs)
            if prof.total_citations is None:
                prof.total_citations = sum(int(p.cited_by_count or 0) for p in upserted_pubs)

            # Query year-by-year citations via Abstract Citation Overview API if permitted
            cur_year = now.year
            start_yr = min([p.publication_year for p in upserted_pubs if p.publication_year] or [cur_year - 5])
            cit_res = sc_client.fetch_citation_overview(
                pub_ids_for_citations,
                start_year=max(start_yr, cur_year - 15),
                end_year=cur_year,
            )
            total_requests += cit_res.api_requests_made
            total_retries += cit_res.retries_attempted
            if cit_res.rate_limit.limit is not None:
                last_rl = cit_res.rate_limit

            prof.citations_entitlement_status = cit_res.citations_entitlement_status
            if cit_res.yearly_citations:
                prof.citation_count_by_year = cit_res.yearly_citations
            elif yearly_cites_fallback:
                prof.citation_count_by_year = yearly_cites_fallback

            views_used = [f"SEARCH:{pubs_res.search_view_used}"]
            if author_res.metrics_entitlement_status == "AVAILABLE":
                views_used.append("AUTHOR:METRICS")
            else:
                views_used.append("AUTHOR:STANDARD")
            if cit_res.citations_entitlement_status == "AVAILABLE":
                views_used.append("CITATIONS:OVERVIEW")

            partial = (
                author_res.metrics_entitlement_status == ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value
                or cit_res.citations_entitlement_status == ScopusEntitlementStatus.ENTITLEMENT_RESTRICTED.value
            )
            prof.sync_status = ScopusSyncStatus.PARTIAL.value if partial else ScopusSyncStatus.SYNCED.value
            prof.last_successful_sync_at = now
            prof.next_scheduled_sync_at = now + timedelta(days=settings.SCOPUS_SYNC_INTERVAL_DAYS)
            prof.last_sync_error = None
            prof.consecutive_failures = 0

            notes = [n for n in (author_res.entitlement_note, pubs_res.entitlement_note, cit_res.entitlement_note) if n]
            if notes:
                prof.last_entitlement_note = " | ".join(notes)

            db.add(
                AnveshanScopusMetricSnapshot(
                    id=uuid.uuid4(),
                    scopus_profile_id=prof.id,
                    scopus_author_id=author_id,
                    snapshot_date=now.date(),
                    total_publications=prof.total_publications,
                    total_citations=prof.total_citations,
                    h_index=prof.h_index,
                    yearly_publications_json=yearly_pubs,
                    yearly_citations_json=prof.citation_count_by_year,
                    source_views_used=views_used,
                )
            )
            sync_log = AnveshanScopusSyncLog(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                scopus_author_id=author_id,
                trigger_type=trigger_type,
                triggered_by_user_id=actor_user_id,
                status="PARTIAL" if partial else "SUCCESS",
                publications_fetched=len(pubs_res.publications),
                publications_upserted=len(upserted_pubs),
                api_requests_made=total_requests,
                retries_attempted=total_retries,
                http_status=(author_res.http_status or 200) if partial else 200,
                rate_limit_limit=last_rl.limit if last_rl else None,
                rate_limit_remaining=last_rl.remaining if last_rl else None,
                rate_limit_reset_at=last_rl.reset_at if last_rl else None,
                error_code=(author_res.elsevier_error_code or "SCOPUS_ENTITLEMENT_RESTRICTED") if partial else None,
                error_message=prof.last_entitlement_note if partial else None,
                started_at=now,
                completed_at=datetime.now(timezone.utc),
            )
            db.add(sync_log)
            db.commit()
            return sync_log

        except ScopusRateLimitError as exc:
            prof.sync_status = ScopusSyncStatus.RATE_LIMITED.value
            prof.last_sync_error = exc.message
            prof.consecutive_failures = (prof.consecutive_failures or 0) + 1
            sync_log = AnveshanScopusSyncLog(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                scopus_author_id=author_id,
                trigger_type=trigger_type,
                triggered_by_user_id=actor_user_id,
                status="RATE_LIMITED",
                api_requests_made=total_requests,
                retries_attempted=total_retries,
                http_status=429,
                rate_limit_limit=exc.rate_limit_limit,
                rate_limit_remaining=exc.rate_limit_remaining,
                rate_limit_reset_at=exc.rate_limit_reset_at,
                error_code=exc.code,
                error_message=exc.message,
                started_at=now,
                completed_at=datetime.now(timezone.utc),
            )
            db.add(sync_log)
            db.commit()
            return sync_log

        except ScopusClientError as exc:
            # Preserve existing verified publications & last_successful_sync_at cleanly!
            prof.sync_status = ScopusSyncStatus.FAILED.value
            prof.last_sync_error = exc.message
            prof.consecutive_failures = (prof.consecutive_failures or 0) + 1
            sync_log = AnveshanScopusSyncLog(
                id=uuid.uuid4(),
                scopus_profile_id=prof.id,
                scopus_author_id=author_id,
                trigger_type=trigger_type,
                triggered_by_user_id=actor_user_id,
                status="FAILED",
                api_requests_made=total_requests,
                retries_attempted=total_retries,
                http_status=exc.http_status,
                error_code=exc.code,
                error_message=exc.message,
                started_at=now,
                completed_at=datetime.now(timezone.utc),
            )
            db.add(sync_log)
            db.commit()
            return sync_log

    @classmethod
    def _manual_refresh_target(
        cls,
        db: Session,
        target: _ScopusTarget,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScholarScopusDetailOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may trigger Scopus synchronization.")
        prof = cls._find_profile_for_target(db, target)
        if prof is None or prof.verification_status != ScopusVerificationStatus.VERIFIED.value:
            raise PhdValidationError("Researcher must have a Manager-verified Scopus Author ID before syncing.")
        cls.sync_profile_by_id(
            db,
            prof.id,
            trigger_type="MANUAL_REFRESH",
            actor_user_id=actor.user_id,
            client=client,
        )
        _audit(
            db,
            action="SCOPUS_MANUAL_REFRESH_TRIGGERED",
            entity_name="anveshan_scopus_profiles",
            entity_id=prof.id,
            actor_user_id=actor.user_id,
            details={
                "target_type": target.kind,
                "target_id": str(target.target_id),
                "scopus_author_id": prof.verified_scopus_id,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()
        return cls._target_scopus_detail(db, target)

    @classmethod
    def manual_refresh_scholar(
        cls,
        db: Session,
        scholar_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, scholar_id=scholar_id)
        return cls._manual_refresh_target(db, target, actor, audit_meta, client=client)

    @classmethod
    def manual_refresh_supervisor(
        cls,
        db: Session,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, supervisor_id=supervisor_id)
        return cls._manual_refresh_target(db, target, actor, audit_meta, client=client)

    @classmethod
    def run_due_weekly_syncs(
        cls,
        db: Session,
        *,
        client: Optional[ElsevierScopusClient] = None,
    ) -> Dict[str, Any]:
        sc_client = client or ElsevierScopusClient()
        if not sc_client.is_configured:
            return {"status": "SKIPPED", "reason": "ELSEVIER_API_KEY not configured", "processed": 0}

        now = datetime.now(timezone.utc)
        due_profiles: List[AnveshanScopusProfile] = []
        due_stmt = select(AnveshanScopusProfile).where(
            AnveshanScopusProfile.verification_status == ScopusVerificationStatus.VERIFIED.value,
            AnveshanScopusProfile.verified_scopus_id.is_not(None),
            or_(
                AnveshanScopusProfile.next_scheduled_sync_at.is_(None),
                AnveshanScopusProfile.next_scheduled_sync_at <= now,
            ),
        )
        for prof in db.scalars(due_stmt).all():
            if prof.verification_status != ScopusVerificationStatus.VERIFIED.value or not prof.verified_scopus_id:
                continue
            nxt = prof.next_scheduled_sync_at
            if nxt is not None and nxt.tzinfo is None:
                nxt = nxt.replace(tzinfo=timezone.utc)
            if nxt is None or nxt <= now:
                due_profiles.append(prof)

        processed = 0
        succeeded = 0
        failed = 0
        rate_limited = 0

        for prof in due_profiles:
            log = cls.sync_profile_by_id(
                db,
                prof.id,
                trigger_type="WEEKLY_SCHEDULED",
                client=sc_client,
                force=True,
            )
            processed += 1
            if log.status in {"SUCCESS", "PARTIAL"}:
                succeeded += 1
            elif log.status == "RATE_LIMITED":
                rate_limited += 1
                break
            else:
                failed += 1

        return {
            "status": "COMPLETED",
            "processed": processed,
            "succeeded": succeeded,
            "failed": failed,
            "rate_limited": rate_limited,
        }

    @staticmethod
    def _to_summary(prof: Optional[AnveshanScopusProfile]) -> ScholarScopusSummaryOut:
        if prof is None:
            return ScholarScopusSummaryOut()
        is_pub = (
            prof.verification_status == ScopusVerificationStatus.VERIFIED.value
            and bool(prof.verified_scopus_id)
            and (bool(prof.is_public_enabled) or getattr(prof, "supervisor_id", None) is not None)
            and bool(settings.SCOPUS_ALLOW_PUBLIC_DISPLAY)
        )
        return ScholarScopusSummaryOut(
            profile_id=prof.id,
            verification_status=prof.verification_status,
            candidate_submitted_scopus_id=prof.candidate_submitted_scopus_id,
            candidate_submitted_at=prof.candidate_submitted_at,
            pending_review_scopus_id=prof.pending_review_scopus_id,
            verified_scopus_id=prof.verified_scopus_id,
            verified_at=prof.verified_at,
            verification_notes=prof.verification_notes,
            possible_mismatch_warning=prof.possible_mismatch_warning,
            scopus_author_name=prof.scopus_author_name,
            scopus_affiliation_name=prof.scopus_affiliation_name,
            scopus_subject_areas=list(prof.scopus_subject_areas or []),
            scopus_profile_url=prof.scopus_profile_url,
            orcid=prof.orcid,
            total_publications=prof.total_publications,
            total_citations=prof.total_citations,
            h_index=prof.h_index,
            metrics_entitlement_status=prof.metrics_entitlement_status,
            citations_entitlement_status=prof.citations_entitlement_status,
            last_entitlement_note=prof.last_entitlement_note,
            sync_status=prof.sync_status,
            last_sync_attempt_at=prof.last_sync_attempt_at,
            last_successful_sync_at=prof.last_successful_sync_at,
            next_scheduled_sync_at=prof.next_scheduled_sync_at,
            last_sync_error=prof.last_sync_error,
            is_public_enabled=prof.is_public_enabled,
            is_public_visible=is_pub,
            data_source="SCOPUS",
            attribution=SCOPUS_ATTRIBUTION,
        )

    @classmethod
    def _get_profile_publications_and_trends(
        cls, db: Session, prof: AnveshanScopusProfile
    ) -> Tuple[List[ScopusPublicationOut], List[ScopusYearCountOut]]:
        links = [
            lnk
            for lnk in db.scalars(
                select(AnveshanScopusPublicationLink).where(
                    AnveshanScopusPublicationLink.scopus_profile_id == prof.id
                )
            ).all()
            if lnk.is_active
        ]
        pub_ids = {lnk.publication_id for lnk in links}
        pubs = [
            p
            for p in db.scalars(select(AnveshanScopusPublication)).all()
            if p.id in pub_ids
        ]
        pubs.sort(
            key=lambda p: (p.publication_year or 0, p.cited_by_count or 0, p.title.lower()),
            reverse=True,
        )
        pub_outs = [
            ScopusPublicationOut(
                id=p.id,
                scopus_eid=p.scopus_eid,
                scopus_pub_id=p.scopus_pub_id,
                doi=p.doi,
                title=p.title,
                source_title=p.source_title,
                issn=p.issn,
                publication_date=p.publication_date,
                publication_year=p.publication_year,
                document_type=p.document_type,
                cited_by_count=p.cited_by_count or 0,
                co_authors=list(p.co_authors_json or []),
                scopus_link_url=p.scopus_link_url,
                open_access_flag=p.open_access_flag,
                data_source=p.data_source or "SCOPUS",
            )
            for p in pubs
        ]

        yearly_pubs: Dict[int, int] = {}
        yearly_cites: Dict[int, int] = {}
        for p in pubs:
            if p.publication_year:
                yearly_pubs[p.publication_year] = yearly_pubs.get(p.publication_year, 0) + 1
                yearly_cites[p.publication_year] = yearly_cites.get(p.publication_year, 0) + int(p.cited_by_count or 0)

        # Overlay explicit Citation Overview yearly series when available
        c_by_yr = prof.citation_count_by_year or {}
        if isinstance(c_by_yr, dict):
            for yr_str, cnt in c_by_yr.items():
                if str(yr_str).isdigit():
                    yearly_cites[int(yr_str)] = int(cnt)

        all_years = sorted(set(yearly_pubs.keys()) | set(yearly_cites.keys()))
        trends = [
            ScopusYearCountOut(
                year=yr,
                publications=yearly_pubs.get(yr, 0),
                citations=yearly_cites.get(yr),
            )
            for yr in all_years
        ]
        return pub_outs, trends

    @classmethod
    def compute_researcher_publication_counts(
        cls,
        db: Session,
        *,
        scopus_prof: Optional[AnveshanScopusProfile],
        supervisor_id: Optional[uuid.UUID],
        scopus_permitted: bool = True,
    ) -> Tuple[Optional[int], int]:
        """
        Returns `(scopus_indexed_publications, total_all_publications)`:
        - `scopus_indexed_publications`: verified Scopus-indexed publication count only
          (never inflated by manual indexing labels).
        - `total_all_publications`: distinct Scopus-linked publications + distinct
          manually added non-Scopus publications (deduplicated by DOI, Scopus EID,
          and normalized title + year + author fallback).
        """
        sc_pubs: List[ScopusPublicationOut] = []
        scopus_indexed: Optional[int] = None
        if scopus_prof is not None and scopus_permitted:
            sc_pubs, _ = cls._get_profile_publications_and_trends(db, scopus_prof)
            if scopus_prof.total_publications is not None:
                scopus_indexed = int(scopus_prof.total_publications)
            elif sc_pubs:
                scopus_indexed = len(sc_pubs)

        distinct_manual: List[Any] = []
        if supervisor_id is not None:
            from app.modules.anveshan.profile_extended_models import (
                AnveshanSupervisorPublication,
            )

            manual_rows = list(
                db.scalars(
                    select(AnveshanSupervisorPublication).where(
                        AnveshanSupervisorPublication.supervisor_id == supervisor_id
                    )
                ).all()
            )
            for mp in manual_rows:
                mp_eid = extract_scopus_eid(mp.publication_url)
                is_dup = any(
                    publications_are_duplicate(
                        doi_a=mp.doi,
                        eid_a=mp_eid,
                        title_a=mp.title,
                        year_a=mp.publication_year,
                        authors_a=mp.authors,
                        doi_b=sp.doi,
                        eid_b=sp.scopus_eid,
                        title_b=sp.title,
                        year_b=sp.publication_year,
                        authors_b=sp.co_authors,
                    )
                    for sp in sc_pubs
                )
                if is_dup:
                    continue
                if any(
                    publications_are_duplicate(
                        doi_a=mp.doi,
                        eid_a=mp_eid,
                        title_a=mp.title,
                        year_a=mp.publication_year,
                        authors_a=mp.authors,
                        doi_b=prev.doi,
                        eid_b=extract_scopus_eid(prev.publication_url),
                        title_b=prev.title,
                        year_b=prev.publication_year,
                        authors_b=prev.authors,
                    )
                    for prev in distinct_manual
                ):
                    continue
                distinct_manual.append(mp)

        total_all = (scopus_indexed or 0) + len(distinct_manual)
        return scopus_indexed, total_all

    @classmethod
    def _get_annual_citation_trends(
        cls,
        db: Session,
        prof: AnveshanScopusProfile,
        *,
        expose_cites: bool,
    ) -> Tuple[List[ScopusYearCountOut], bool]:
        """
        Returns chronological yearly publication counts and true annual citation
        counts ONLY when Scopus Citation Overview (`citation_count_by_year`) is
        actually available and permitted. Never fabricates annual citations from
        cumulative totals or paper-level lifetime `cited_by_count`.
        """
        _, raw_trends = cls._get_profile_publications_and_trends(db, prof)
        c_by_yr = prof.citation_count_by_year or {}
        has_annual_cites = bool(
            expose_cites
            and prof.citations_entitlement_status == ScopusEntitlementStatus.AVAILABLE.value
            and isinstance(c_by_yr, dict)
            and any(str(k).isdigit() for k in c_by_yr.keys())
        )
        if not has_annual_cites:
            return [
                ScopusYearCountOut(year=t.year, publications=t.publications, citations=None)
                for t in raw_trends
            ], False

        annual_map = {int(str(k)): int(v) for k, v in c_by_yr.items() if str(k).isdigit()}
        pub_map = {t.year: t.publications for t in raw_trends}
        years = sorted(set(pub_map.keys()) | set(annual_map.keys()))
        return [
            ScopusYearCountOut(
                year=yr,
                publications=pub_map.get(yr, 0),
                citations=annual_map.get(yr),
            )
            for yr in years
        ], True

    @classmethod
    def _get_public_metric_snapshots(
        cls,
        db: Session,
        prof: AnveshanScopusProfile,
        *,
        expose_cites: bool,
    ) -> List[PublicScopusMetricSnapshotOut]:
        """Returns chronological cumulative metric snapshots for a verified Scopus profile."""
        rows = sorted(
            [
                s
                for s in db.scalars(
                    select(AnveshanScopusMetricSnapshot).where(
                        AnveshanScopusMetricSnapshot.scopus_profile_id == prof.id
                    )
                ).all()
                if s.snapshot_date is not None
            ],
            key=lambda s: (s.snapshot_date, s.created_at or datetime.min.replace(tzinfo=timezone.utc)),
        )
        # Deduplicate by snapshot_date keeping the latest snapshot per date
        by_date: Dict[date, AnveshanScopusMetricSnapshot] = {}
        for r in rows:
            by_date[r.snapshot_date] = r
        return [
            PublicScopusMetricSnapshotOut(
                snapshot_date=snap.snapshot_date,
                total_publications=snap.total_publications,
                total_citations=snap.total_citations if expose_cites else None,
                h_index=snap.h_index if expose_cites else None,
            )
            for snap in by_date.values()
        ]

    @classmethod
    def _target_scopus_detail(
        cls, db: Session, target: _ScopusTarget
    ) -> ScholarScopusDetailOut:
        prof = cls._find_profile_for_target(db, target)
        summary = cls._to_summary(prof)
        sup_id_str = str(target.supervisor_id or (prof.supervisor_id if prof and prof.supervisor_id else "") or "") or None
        shared_with_sup = bool(prof and prof.supervisor_id is not None)
        shared_with_sch = bool(prof and (prof.applicant_profile_id is not None or prof.phd_candidate_id is not None))

        if prof is None:
            return ScholarScopusDetailOut(
                **summary.model_dump(),
                scholar_id=str(target.target_id),
                scholar_name=target.display_name,
                target_type=target.kind,
                supervisor_id=sup_id_str,
                shared_with_supervisor=shared_with_sup,
                shared_with_scholar=shared_with_sch,
            )

        pubs, trends = cls._get_profile_publications_and_trends(db, prof)
        history = sorted(
            [
                h
                for h in db.scalars(
                    select(AnveshanScopusLinkHistory).where(
                        AnveshanScopusLinkHistory.scopus_profile_id == prof.id
                    )
                ).all()
            ],
            key=lambda h: h.created_at or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        snapshots = sorted(
            [
                s
                for s in db.scalars(
                    select(AnveshanScopusMetricSnapshot).where(
                        AnveshanScopusMetricSnapshot.scopus_profile_id == prof.id
                    )
                ).all()
            ],
            key=lambda s: (s.snapshot_date or date.min, s.created_at or datetime.min.replace(tzinfo=timezone.utc)),
            reverse=True,
        )
        logs = sorted(
            [
                l
                for l in db.scalars(
                    select(AnveshanScopusSyncLog).where(
                        AnveshanScopusSyncLog.scopus_profile_id == prof.id
                    )
                ).all()
            ],
            key=lambda l: l.started_at or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )[:15]

        return ScholarScopusDetailOut(
            **summary.model_dump(),
            scholar_id=str(target.target_id),
            scholar_name=target.display_name,
            target_type=target.kind,
            supervisor_id=sup_id_str,
            shared_with_supervisor=shared_with_sup,
            shared_with_scholar=shared_with_sch,
            publications=pubs,
            yearly_trends=trends,
            link_history=[ScopusLinkHistoryOut.model_validate(h) for h in history],
            metric_snapshots=[ScopusMetricSnapshotOut.model_validate(s) for s in snapshots],
            sync_logs=[ScopusSyncLogOut.model_validate(l) for l in logs],
        )

    @classmethod
    def get_scholar_scopus_detail(
        cls, db: Session, scholar_id: uuid.UUID
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, scholar_id=scholar_id)
        return cls._target_scopus_detail(db, target)

    @classmethod
    def get_supervisor_scopus_detail(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> ScholarScopusDetailOut:
        target = cls._resolve_target(db, supervisor_id=supervisor_id)
        return cls._target_scopus_detail(db, target)

    @staticmethod
    def _compute_h_index_distribution(
        profiles: List[AnveshanScopusProfile],
    ) -> List[ScopusHIndexBucketOut]:
        buckets = {
            "0-5": 0,
            "6-10": 0,
            "11-20": 0,
            "21+": 0,
            "Unavailable / Restricted": 0,
        }
        for p in profiles:
            if p.h_index is None:
                buckets["Unavailable / Restricted"] += 1
            elif p.h_index <= 5:
                buckets["0-5"] += 1
            elif p.h_index <= 10:
                buckets["6-10"] += 1
            elif p.h_index <= 20:
                buckets["11-20"] += 1
            else:
                buckets["21+"] += 1
        return [ScopusHIndexBucketOut(bucket=k, count=v) for k, v in buckets.items()]

    @classmethod
    def list_public_researchers(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        subject_name: Optional[str] = None,
        research_centre_id: Optional[uuid.UUID] = None,
    ) -> List[PublicResearcherSummaryOut]:
        if not settings.SCOPUS_ALLOW_PUBLIC_DISPLAY:
            return []

        profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        verified_by_key: Dict[str, AnveshanScopusProfile] = {}
        verified_by_sup: Dict[uuid.UUID, AnveshanScopusProfile] = {}
        for p in profiles:
            if p.verification_status == ScopusVerificationStatus.VERIFIED.value and p.verified_scopus_id:
                if p.is_public_enabled:
                    if p.applicant_profile_id:
                        verified_by_key[f"ap:{p.applicant_profile_id}"] = p
                    if p.phd_candidate_id:
                        verified_by_key[f"cand:{p.phd_candidate_id}"] = p
                    if p.user_id:
                        verified_by_key[f"u:{p.user_id}"] = p
                if p.supervisor_id:
                    verified_by_sup[p.supervisor_id] = p

        supervisors = {s.id: s for s in db.scalars(select(PhdSupervisor)).all()}
        centres = {c.id: c for c in db.scalars(select(PhdResearchCentre)).all()}
        subjects = {s.id: s for s in db.scalars(select(Subject)).all()}

        from app.modules.anveshan.models import AnveshanPublicProfile

        explicitly_hidden_sup_ids: Set[uuid.UUID] = set()
        explicitly_hidden_sch_keys: Set[uuid.UUID] = set()
        for pp in db.scalars(select(AnveshanPublicProfile)).all():
            if not pp.is_public_visible:
                if pp.target_type == "SUPERVISOR" and pp.supervisor_id:
                    explicitly_hidden_sup_ids.add(pp.supervisor_id)
                elif pp.target_type == "SCHOLAR":
                    if pp.applicant_profile_id:
                        explicitly_hidden_sch_keys.add(pp.applicant_profile_id)
                    if pp.phd_candidate_id:
                        explicitly_hidden_sch_keys.add(pp.phd_candidate_id)

        out: List[PublicResearcherSummaryOut] = []
        seen_profile_ids: Set[uuid.UUID] = set()
        expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)

        for b in AnveshanScholarService._build_universe(db):
            it = b.item
            if (
                (it.applicant_profile_id and it.applicant_profile_id in explicitly_hidden_sch_keys)
                or (it.phd_candidate_id and it.phd_candidate_id in explicitly_hidden_sch_keys)
            ):
                continue
            prof = (
                verified_by_key.get(f"ap:{it.applicant_profile_id}")
                or verified_by_key.get(f"cand:{it.phd_candidate_id}")
                or verified_by_key.get(f"u:{it.user_id}")
            )
            if prof is None:
                continue
            seen_profile_ids.add(prof.id)
            if research_centre_id is not None and it.research_centre_id != research_centre_id:
                continue
            if subject_name and subject_name.strip().lower() not in (it.subject_name or "").lower():
                continue
            if search and search.strip():
                q = search.strip().lower()
                hay = " ".join(
                    filter(
                        None,
                        [
                            it.scholar_name,
                            prof.verified_scopus_id,
                            it.subject_name,
                            it.department,
                            it.research_centre_name,
                            it.campus_or_college,
                            it.research_area,
                            " ".join(prof.scopus_subject_areas or []),
                        ],
                    )
                ).lower()
                if q not in hay:
                    continue

            shared_sup = supervisors.get(prof.supervisor_id) if prof.supervisor_id else None
            out.append(
                PublicResearcherSummaryOut(
                    scholar_id=it.scholar_id,
                    full_name=it.scholar_name,
                    directory_role="SCHOLAR_AND_SUPERVISOR" if shared_sup else "SCHOLAR",
                    supervisor_id=str(shared_sup.id) if shared_sup else None,
                    designation=shared_sup.designation if shared_sup else None,
                    department=it.department,
                    subject_name=it.subject_name,
                    research_centre_name=it.research_centre_name,
                    campus_or_college=it.campus_or_college,
                    research_area=it.research_area,
                    research_status=it.research_status,
                    supervisor_name=it.supervisor_name,
                    scopus_author_id=prof.verified_scopus_id or "",
                    scopus_profile_url=prof.scopus_profile_url,
                    orcid=prof.orcid,
                    total_publications=prof.total_publications,
                    total_citations=prof.total_citations if expose_cites else None,
                    h_index=prof.h_index if expose_cites else None,
                    last_successful_sync_at=prof.last_successful_sync_at,
                    data_source="SCOPUS",
                    attribution=SCOPUS_ATTRIBUTION,
                )
            )

        # Include verified Supervisors who are not already represented via a shared Scholar record
        for sup_id, prof in verified_by_sup.items():
            if prof.id in seen_profile_ids or sup_id in explicitly_hidden_sup_ids:
                continue
            sup = supervisors.get(sup_id)
            if sup is None:
                continue
            from app.modules.anveshan.services.public_repository_service import (
                AnveshanPublicRepositoryService,
            )

            if not AnveshanPublicRepositoryService.is_supervisor_publicly_active(db, sup):
                continue
            rc = centres.get(sup.research_centre_id) if sup.research_centre_id else None
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                batch_load_supervisor_subjects,
            )
            sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
            subj_label = ", ".join(s.name for s in sup_subjs) if sup_subjs else None
            rc_name = rc.name if rc else None
            if research_centre_id is not None and sup.research_centre_id != research_centre_id:
                continue
            if subject_name and not any(
                subject_name.strip().lower() in s.name.lower() for s in sup_subjs
            ):
                continue
            if search and search.strip():
                q = search.strip().lower()
                hay = " ".join(
                    filter(
                        None,
                        [
                            sup.full_name,
                            prof.verified_scopus_id,
                            subj_label,
                            rc_name,
                            sup.designation,
                            sup.campus_or_college,
                            " ".join(prof.scopus_subject_areas or []),
                        ],
                    )
                ).lower()
                if q not in hay:
                    continue

            out.append(
                PublicResearcherSummaryOut(
                    scholar_id=str(sup.id),
                    full_name=sup.full_name,
                    directory_role="SUPERVISOR",
                    supervisor_id=str(sup.id),
                    designation=sup.designation,
                    department=subj_label,
                    subject_name=subj_label,
                    research_centre_name=rc_name,
                    campus_or_college=sup.campus_or_college or (rc.city_or_campus if rc else None),
                    research_area=None,
                    research_status="SUPERVISOR",
                    supervisor_name=None,
                    scopus_author_id=prof.verified_scopus_id or "",
                    scopus_profile_url=prof.scopus_profile_url,
                    orcid=prof.orcid,
                    total_publications=prof.total_publications,
                    total_citations=prof.total_citations if expose_cites else None,
                    h_index=prof.h_index if expose_cites else None,
                    last_successful_sync_at=prof.last_successful_sync_at,
                    data_source="SCOPUS",
                    attribution=SCOPUS_ATTRIBUTION,
                )
            )
        return out

    @classmethod
    def get_public_researcher_profile(
        cls, db: Session, scholar_id: uuid.UUID
    ) -> PublicResearcherProfileOut:
        if not settings.SCOPUS_ALLOW_PUBLIC_DISPLAY:
            raise PhdNotFoundError("Public Scopus researcher profiles are currently disabled.")

        expose_cites = bool(settings.SCOPUS_PUBLIC_EXPOSE_CITATIONS)
        try:
            bundle = AnveshanScholarService._find_bundle(db, scholar_id)
        except PhdNotFoundError:
            sup = _get_row(db, PhdSupervisor, scholar_id)
            if sup is None:
                raise PhdNotFoundError("Verified public researcher profile not found.")
            sup_prof = cls._find_profile_for_target(
                db, cls._resolve_target(db, supervisor_id=sup.id)
            )
            from app.modules.anveshan.models import AnveshanPublicProfile

            sup_pub = next(
                (
                    pp
                    for pp in db.scalars(select(AnveshanPublicProfile)).all()
                    if pp.target_type in ("SUPERVISOR", "FACULTY_RESEARCHER")
                    and pp.supervisor_id == sup.id
                ),
                None,
            )
            from app.modules.anveshan.services.public_repository_service import (
                AnveshanPublicRepositoryService,
            )

            if (
                sup_prof is None
                or sup_prof.verification_status != ScopusVerificationStatus.VERIFIED.value
                or not sup_prof.verified_scopus_id
                or not AnveshanPublicRepositoryService.is_supervisor_publicly_active(db, sup)
                or (sup_pub is not None and not sup_pub.is_public_visible)
            ):
                raise PhdNotFoundError("Verified public researcher profile not found.")
            pubs, _ = cls._get_profile_publications_and_trends(db, sup_prof)
            scopus_indexed_count, total_all_count = cls.compute_researcher_publication_counts(
                db,
                scopus_prof=sup_prof,
                supervisor_id=sup.id,
                scopus_permitted=True,
            )
            trends, annual_cites_ok = cls._get_annual_citation_trends(db, sup_prof, expose_cites=expose_cites)
            snapshots = cls._get_public_metric_snapshots(db, sup_prof, expose_cites=expose_cites)
            rc = _get_row(db, PhdResearchCentre, sup.research_centre_id) if sup.research_centre_id else None
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                batch_load_supervisor_subjects,
            )
            sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
            subj_label = ", ".join(s.name for s in sup_subjs) if sup_subjs else None
            return PublicResearcherProfileOut(
                scholar_id=str(sup.id),
                full_name=sup.full_name,
                directory_role="SUPERVISOR",
                supervisor_id=str(sup.id),
                designation=sup.designation,
                department=subj_label,
                subject_name=subj_label,
                research_centre_name=rc.name if rc else None,
                campus_or_college=sup.campus_or_college or (rc.city_or_campus if rc else None),
                research_area=None,
                research_status="SUPERVISOR",
                supervisor_name=None,
                scopus_author_id=sup_prof.verified_scopus_id,
                scopus_profile_url=sup_prof.scopus_profile_url,
                orcid=sup_prof.orcid,
                total_publications=sup_prof.total_publications,
                scopus_indexed_publications=scopus_indexed_count,
                total_all_publications=total_all_count,
                total_citations=sup_prof.total_citations if expose_cites else None,
                h_index=sup_prof.h_index if expose_cites else None,
                last_successful_sync_at=sup_prof.last_successful_sync_at,
                data_source="SCOPUS",
                attribution=SCOPUS_ATTRIBUTION,
                scopus_subject_areas=list(sup_prof.scopus_subject_areas or []),
                scopus_affiliation_name=sup_prof.scopus_affiliation_name,
                metrics_entitlement_status=sup_prof.metrics_entitlement_status,
                citations_entitlement_status=sup_prof.citations_entitlement_status,
                annual_citations_available=annual_cites_ok,
                publications=pubs,
                yearly_trends=trends,
                metric_snapshots=snapshots,
                google_scholar_metrics=cls._get_public_google_scholar_metrics(db, sup.id),
            )

        prof = cls._find_profile_for_bundle(db, bundle)
        from app.modules.anveshan.models import AnveshanPublicProfile

        sch_pub = next(
            (
                pp
                for pp in db.scalars(select(AnveshanPublicProfile)).all()
                if pp.target_type == "SCHOLAR"
                and (
                    (bundle.item.applicant_profile_id and pp.applicant_profile_id == bundle.item.applicant_profile_id)
                    or (bundle.item.phd_candidate_id and pp.phd_candidate_id == bundle.item.phd_candidate_id)
                )
            ),
            None,
        )
        if (
            prof is None
            or prof.verification_status != ScopusVerificationStatus.VERIFIED.value
            or not prof.verified_scopus_id
            or not prof.is_public_enabled
            or (sch_pub is not None and not sch_pub.is_public_visible)
        ):
            raise PhdNotFoundError("Verified public researcher profile not found.")

        pubs, _ = cls._get_profile_publications_and_trends(db, prof)
        scopus_indexed_count, total_all_count = cls.compute_researcher_publication_counts(
            db,
            scopus_prof=prof,
            supervisor_id=prof.supervisor_id,
            scopus_permitted=True,
        )
        trends, annual_cites_ok = cls._get_annual_citation_trends(db, prof, expose_cites=expose_cites)
        snapshots = cls._get_public_metric_snapshots(db, prof, expose_cites=expose_cites)

        shared_sup = _get_row(db, PhdSupervisor, prof.supervisor_id) if prof.supervisor_id else None
        it = bundle.item
        return PublicResearcherProfileOut(
            scholar_id=it.scholar_id,
            full_name=it.scholar_name,
            directory_role="SCHOLAR_AND_SUPERVISOR" if shared_sup else "SCHOLAR",
            supervisor_id=str(shared_sup.id) if shared_sup else None,
            designation=shared_sup.designation if shared_sup else None,
            department=it.department,
            subject_name=it.subject_name,
            research_centre_name=it.research_centre_name,
            campus_or_college=it.campus_or_college,
            research_area=it.research_area,
            research_status=it.research_status,
            supervisor_name=it.supervisor_name,
            scopus_author_id=prof.verified_scopus_id,
            scopus_profile_url=prof.scopus_profile_url,
            orcid=prof.orcid,
            total_publications=prof.total_publications,
            scopus_indexed_publications=scopus_indexed_count,
            total_all_publications=total_all_count,
            total_citations=prof.total_citations if expose_cites else None,
            h_index=prof.h_index if expose_cites else None,
            last_successful_sync_at=prof.last_successful_sync_at,
            data_source="SCOPUS",
            attribution=SCOPUS_ATTRIBUTION,
            scopus_subject_areas=list(prof.scopus_subject_areas or []),
            scopus_affiliation_name=prof.scopus_affiliation_name,
            metrics_entitlement_status=prof.metrics_entitlement_status,
            citations_entitlement_status=prof.citations_entitlement_status,
            annual_citations_available=annual_cites_ok,
            publications=pubs,
            yearly_trends=trends,
            metric_snapshots=snapshots,
            google_scholar_metrics=(
                cls._get_public_google_scholar_metrics(db, shared_sup.id)
                if shared_sup
                else None
            ),
        )

    @classmethod
    def _get_public_google_scholar_metrics(cls, db: Session, supervisor_id: uuid.UUID):
        from app.modules.anveshan.services.public_repository_service import AnveshanPublicRepositoryService

        return AnveshanPublicRepositoryService._get_public_google_scholar_metrics(
            db, supervisor_id, is_identifiers_public=True
        )

    @classmethod
    def get_university_analytics(cls, db: Session) -> AnveshanScopusAnalyticsOut:
        bundles = AnveshanScholarService._build_universe(db)
        profiles = list(db.scalars(select(AnveshanScopusProfile)).all())
        all_pubs = {p.id: p for p in db.scalars(select(AnveshanScopusPublication)).all()}
        all_links = [
            lnk
            for lnk in db.scalars(select(AnveshanScopusPublicationLink)).all()
            if lnk.is_active
        ]
        supervisors = {s.id: s for s in db.scalars(select(PhdSupervisor)).all()}
        centres = {c.id: c for c in db.scalars(select(PhdResearchCentre)).all()}
        subjects = {s.id: s for s in db.scalars(select(Subject)).all()}

        pub_ids_by_profile: Dict[uuid.UUID, Set[uuid.UUID]] = {}
        for lnk in all_links:
            if lnk.publication_id in all_pubs:
                pub_ids_by_profile.setdefault(lnk.scopus_profile_id, set()).add(lnk.publication_id)

        profile_by_bundle: Dict[str, AnveshanScopusProfile] = {}
        for b in bundles:
            p = cls._find_profile_for_bundle(db, b)
            if p is not None:
                profile_by_bundle[b.item.scholar_id] = p

        verified_profiles = [
            p
            for p in profiles
            if p.verification_status == ScopusVerificationStatus.VERIFIED.value and p.verified_scopus_id
        ]
        shared_profiles_count = sum(
            1
            for p in verified_profiles
            if p.supervisor_id is not None and (p.applicant_profile_id is not None or p.phd_candidate_id is not None)
        )
        pending_count = sum(
            1
            for p in profiles
            if p.verification_status == ScopusVerificationStatus.PENDING_VERIFICATION.value
        )
        synced_count = sum(1 for p in verified_profiles if p.last_successful_sync_at is not None)

        # Deduplicate across all verified profiles globally by publication_id
        verified_profile_ids = {p.id for p in verified_profiles}
        univ_pub_ids: Set[uuid.UUID] = set()
        for pid in verified_profile_ids:
            univ_pub_ids |= pub_ids_by_profile.get(pid, set())

        univ_yearly_pubs: Dict[int, int] = {}
        univ_yearly_cites: Dict[int, int] = {}
        agg_citations = 0
        for pub_id in univ_pub_ids:
            pub = all_pubs[pub_id]
            cites = int(pub.cited_by_count or 0)
            agg_citations += cites
            if pub.publication_year:
                univ_yearly_pubs[pub.publication_year] = univ_yearly_pubs.get(pub.publication_year, 0) + 1
                univ_yearly_cites[pub.publication_year] = univ_yearly_cites.get(pub.publication_year, 0) + cites

        # If no detailed publications fetched yet, fall back gracefully on verified profile citation totals
        if not univ_pub_ids and verified_profiles:
            agg_citations = sum(int(p.total_citations or 0) for p in verified_profiles)

        last_univ_sync: Optional[datetime] = None
        for p in verified_profiles:
            if p.last_successful_sync_at is not None:
                if last_univ_sync is None or p.last_successful_sync_at > last_univ_sync:
                    last_univ_sync = p.last_successful_sync_at

        researcher_rows: List[ScopusResearcherMetricRowOut] = []
        sup_pub_sets: Dict[uuid.UUID, Set[uuid.UUID]] = {}
        sup_scholar_sets: Dict[uuid.UUID, Set[str]] = {}
        centre_pub_sets: Dict[uuid.UUID, Set[uuid.UUID]] = {}
        centre_scholar_sets: Dict[uuid.UUID, Set[str]] = {}
        seen_analytics_prof_ids: Set[uuid.UUID] = set()

        for b in bundles:
            it = b.item
            prof = profile_by_bundle.get(it.scholar_id)
            if prof is None or prof.verification_status != ScopusVerificationStatus.VERIFIED.value or not prof.verified_scopus_id:
                continue
            seen_analytics_prof_ids.add(prof.id)
            p_pubs = pub_ids_by_profile.get(prof.id, set())
            pub_count = len(p_pubs) if p_pubs else int(prof.total_publications or 0)
            cite_count = (
                sum(int(all_pubs[pid].cited_by_count or 0) for pid in p_pubs)
                if p_pubs
                else int(prof.total_citations or 0)
            )
            researcher_rows.append(
                ScopusResearcherMetricRowOut(
                    scholar_id=it.scholar_id,
                    scholar_name=it.scholar_name,
                    directory_role="SUPERVISOR_AND_RESEARCH_SCHOLAR" if prof.supervisor_id else "RESEARCH_SCHOLAR",
                    scopus_author_id=prof.verified_scopus_id,
                    subject_name=it.subject_name,
                    research_centre_name=it.research_centre_name,
                    supervisor_name=it.supervisor_name,
                    total_publications=pub_count,
                    total_citations=cite_count,
                    h_index=prof.h_index,
                    last_successful_sync_at=prof.last_successful_sync_at,
                )
            )
            if it.supervisor_id is not None:
                sup_scholar_sets.setdefault(it.supervisor_id, set()).add(it.scholar_id)
                sup_pub_sets.setdefault(it.supervisor_id, set()).update(p_pubs)
            if it.research_centre_id is not None:
                centre_scholar_sets.setdefault(it.research_centre_id, set()).add(it.scholar_id)
                centre_pub_sets.setdefault(it.research_centre_id, set()).update(p_pubs)

        # Include verified Supervisors without a duplicate Scholar entry
        for prof in verified_profiles:
            if prof.id in seen_analytics_prof_ids or prof.supervisor_id is None:
                continue
            sup = supervisors.get(prof.supervisor_id)
            if sup is None:
                continue
            seen_analytics_prof_ids.add(prof.id)
            p_pubs = pub_ids_by_profile.get(prof.id, set())
            pub_count = len(p_pubs) if p_pubs else int(prof.total_publications or 0)
            cite_count = (
                sum(int(all_pubs[pid].cited_by_count or 0) for pid in p_pubs)
                if p_pubs
                else int(prof.total_citations or 0)
            )
            rc = centres.get(sup.research_centre_id) if sup.research_centre_id else None
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                batch_load_supervisor_subjects,
            )
            sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
            subj_label = ", ".join(s.name for s in sup_subjs) if sup_subjs else None
            researcher_rows.append(
                ScopusResearcherMetricRowOut(
                    scholar_id=str(sup.id),
                    scholar_name=sup.full_name,
                    directory_role="SUPERVISOR",
                    scopus_author_id=prof.verified_scopus_id or "",
                    subject_name=subj_label,
                    research_centre_name=rc.name if rc else None,
                    supervisor_name=None,
                    total_publications=pub_count,
                    total_citations=cite_count,
                    h_index=prof.h_index,
                    last_successful_sync_at=prof.last_successful_sync_at,
                )
            )

        supervisor_rows: List[ScopusSupervisorOutputRowOut] = []
        for sup_id, scholar_set in sup_scholar_sets.items():
            sup = supervisors.get(sup_id)
            if sup is None:
                continue
            from app.modules.anveshan.services.public_repository_service import (
                AnveshanPublicRepositoryService,
            )

            if not AnveshanPublicRepositoryService.is_supervisor_publicly_active(db, sup):
                continue
            rc = centres.get(sup.research_centre_id) if sup.research_centre_id else None
            p_set = sup_pub_sets.get(sup_id, set())
            supervisor_rows.append(
                ScopusSupervisorOutputRowOut(
                    supervisor_id=sup_id,
                    supervisor_name=sup.full_name,
                    designation=sup.designation,
                    research_centre_name=rc.name if rc else None,
                    verified_scholars_count=len(scholar_set),
                    distinct_publications=len(p_set),
                    distinct_citations=sum(int(all_pubs[pid].cited_by_count or 0) for pid in p_set),
                )
            )

        centre_rows: List[ScopusCentreOutputRowOut] = []
        for rc_id, scholar_set in centre_scholar_sets.items():
            rc = centres.get(rc_id)
            if rc is None:
                continue
            p_set = centre_pub_sets.get(rc_id, set())
            centre_rows.append(
                ScopusCentreOutputRowOut(
                    research_centre_id=rc_id,
                    research_centre_name=rc.name,
                    centre_code=rc.centre_code,
                    campus_or_college=rc.city_or_campus,
                    verified_scholars_count=len(scholar_set),
                    distinct_publications=len(p_set),
                    distinct_citations=sum(int(all_pubs[pid].cited_by_count or 0) for pid in p_set),
                )
            )

        year_trends = [
            ScopusYearCountOut(
                year=yr,
                publications=univ_yearly_pubs.get(yr, 0),
                citations=univ_yearly_cites.get(yr, 0),
            )
            for yr in sorted(univ_yearly_pubs.keys())
        ]

        return AnveshanScopusAnalyticsOut(
            data_source="SCOPUS",
            attribution=SCOPUS_ATTRIBUTION,
            verified_researchers=len(verified_profiles),
            shared_profiles_count=shared_profiles_count,
            pending_verification_researchers=pending_count,
            synced_researchers=synced_count,
            unique_publications=len(univ_pub_ids),
            aggregate_citations=agg_citations,
            last_university_sync_at=last_univ_sync,
            year_trends=year_trends,
            h_index_distribution=cls._compute_h_index_distribution(verified_profiles),
            researcher_metrics=sorted(researcher_rows, key=lambda r: r.scholar_name.lower()),
            supervisor_outputs=sorted(supervisor_rows, key=lambda r: r.supervisor_name.lower()),
            centre_outputs=sorted(centre_rows, key=lambda r: r.research_centre_name.lower()),
        )
