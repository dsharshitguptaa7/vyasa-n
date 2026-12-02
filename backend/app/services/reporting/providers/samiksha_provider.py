"""
Sama Veda — SAMIKSHA Reporting Provider.
Computes verified research & publication analytics from actual `sama_veda` PostgreSQL models:
`ResearchAuthor`, `ResearchPublication`, `PublicationAuthor`, `ResearchBulletin`,
`FelicitationCertificate`, `CamAiProject`, and `FellowshipScheme`.

Enforces strict data-integrity rules:
- Distinguishes unique `ResearchAuthor` profiles from `PublicationAuthor` authorship links.
- Prevents double-counting co-authored publications across departments and scope totals.
- Uses `COALESCE(published_at, created_at)` in IST for period/year trends and discloses
  the absence of a native `publication_year` column.
- Distinguishes `DOI`-indexed publications from missing/unverified Scopus/WoS/citation fields;
  never fabricates citation counts, h-index, or faculty/scholar role breakdowns.
"""
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timezone import to_ist
from app.modules.sama_veda.models import (
    CamAiProject,
    FelicitationCertificate,
    FellowshipScheme,
    PublicationAuthor,
    ResearchAuthor,
    ResearchBulletin,
    ResearchPublication,
)
from app.modules.sama_veda.services.analytics_service import normalize_publication_category
from app.schemas.executive_report import (
    PillarComponentOption,
    PillarFilterDefinition,
    PillarFilterOptionItem,
    PillarReportTypeOption,
    PillarSectionOption,
)
from app.services.reporting.contracts import (
    BasePillarReportProvider,
    MetricDefinitionItem,
    PillarChartSeries,
    PillarChartSpec,
    PillarFindingItem,
    PillarKpiItem,
    PillarReportPayload,
    PillarTableSpec,
    ResolvedGenerationContext,
)
from app.services.reporting.time_utils import format_inr, in_period_utc


def _clean_department(dept: Optional[str]) -> str:
    val = (dept or "").strip()
    if not val:
        return "Unspecified Department"
    return val


def _is_external_affiliation(aff: Optional[str]) -> bool:
    if not aff or not aff.strip():
        return False
    low = aff.strip().lower()
    return ("csjmu" not in low) and ("chhatrapati shahu ji maharaj" not in low)


class SamikshaReportProvider(BasePillarReportProvider):
    pillar_key = "sama_veda_samiksha"
    pillar_name = "Sama Veda — SAMIKSHA"
    sanskrit_name = "समीक्षा"
    short_code = "SMK"
    tagline = "Institutional Research Output, Bulletins, Authors & Recognition Analytics"
    domain_focus = "Researchers, unique author profiles, publications, journals, co-authorship, DOI coverage, CAM-AI grants, and felicitation certificates"
    supports_sections = True
    supports_date_filtering = True
    date_filter_basis = "Period & trend filtering uses `COALESCE(ResearchPublication.published_at, ResearchPublication.created_at)` in IST."
    display_order = 20

    def get_report_types(self) -> List[PillarReportTypeOption]:
        return [
            PillarReportTypeOption(
                key="RESEARCH_ECOSYSTEM",
                label="Complete SAMIKSHA Research & Publication Report",
                description="Comprehensive researcher, publication, journal, co-authorship, bulletin, CAM-AI grant, and certificate analytics.",
                requires_section=False,
            ),
            PillarReportTypeOption(
                key="SECTION",
                label="Individual Department, Bulletin, or Publication Category",
                description="Scoped research analytics for a specific department, bulletin volume/issue, or publication category.",
                requires_section=True,
            ),
        ]

    def get_section_types(self) -> List[PillarFilterOptionItem]:
        return [
            PillarFilterOptionItem(value="DEPARTMENT", label="Academic Department (Author Profile)"),
            PillarFilterOptionItem(value="BULLETIN", label="Research Bulletin Volume / Issue"),
            PillarFilterOptionItem(value="PUBLICATION_CATEGORY", label="Publication Category"),
        ]

    def list_sections(self, db: Session) -> List[PillarSectionOption]:
        authors = list(db.scalars(select(ResearchAuthor)).all())
        publications = list(db.scalars(select(ResearchPublication)).all())
        pub_authors = list(db.scalars(select(PublicationAuthor)).all())
        bulletins = list(
            db.scalars(
                select(ResearchBulletin).order_by(
                    ResearchBulletin.volume_number.desc(),
                    ResearchBulletin.issue_number.desc(),
                )
            ).all()
        )

        author_map = {a.id: a for a in authors}
        pub_map = {p.id: p for p in publications}

        # Unique publications per department (deduplicated via set of publication_ids)
        dept_pubs: Dict[str, Set[uuid.UUID]] = defaultdict(set)
        dept_active_pubs: Dict[str, Set[uuid.UUID]] = defaultdict(set)
        dept_authors: Dict[str, Set[uuid.UUID]] = defaultdict(set)
        for a in authors:
            dept = _clean_department(a.department)
            dept_authors[dept].add(a.id)
        for pa in pub_authors:
            author = author_map.get(pa.author_id)
            pub = pub_map.get(pa.publication_id)
            if not author or not pub:
                continue
            dept = _clean_department(author.department)
            dept_pubs[dept].add(pub.id)
            if pub.status == "published":
                dept_active_pubs[dept].add(pub.id)

        items: List[PillarSectionOption] = []
        for dept in sorted(dept_authors.keys()):
            items.append(
                PillarSectionOption(
                    id=dept,
                    section_type="DEPARTMENT",
                    section_type_label="Department",
                    name=dept,
                    code_or_number=f"{len(dept_authors[dept])} Profiles",
                    authority_name=None,
                    total_records=len(dept_pubs[dept]),
                    active_records=len(dept_active_pubs[dept]),
                    is_active=True,
                )
            )

        bul_pubs: Counter = Counter()
        bul_pub_active: Counter = Counter()
        for p in publications:
            bul_pubs[p.bulletin_id] += 1
            if p.status == "published":
                bul_pub_active[p.bulletin_id] += 1

        for b in bulletins:
            items.append(
                PillarSectionOption(
                    id=str(b.id),
                    section_type="BULLETIN",
                    section_type_label="Research Bulletin",
                    name=f"Vol. {b.volume_number}, Issue {b.issue_number} — {b.title}",
                    code_or_number=b.publication_period,
                    authority_name=None,
                    total_records=bul_pubs.get(b.id, 0),
                    active_records=bul_pub_active.get(b.id, 0),
                    is_active=bool(b.is_active),
                )
            )

        cat_tot: Counter = Counter()
        cat_act: Counter = Counter()
        for p in publications:
            c = normalize_publication_category(p.category)
            cat_tot[c] += 1
            if p.status == "published":
                cat_act[c] += 1

        for cat in sorted(cat_tot.keys()):
            items.append(
                PillarSectionOption(
                    id=cat,
                    section_type="PUBLICATION_CATEGORY",
                    section_type_label="Publication Category",
                    name=cat,
                    code_or_number="Category",
                    authority_name=None,
                    total_records=cat_tot[cat],
                    active_records=cat_act[cat],
                    is_active=True,
                )
            )
        return items

    def get_filters(self, db: Session) -> List[PillarFilterDefinition]:
        return [
            PillarFilterDefinition(
                key="publication_status",
                label="Publication Lifecycle Status",
                field_type="select",
                description="Filter publications by SAMIKSHA CMS lifecycle status.",
                default_value="published",
                options=[
                    PillarFilterOptionItem(value="published", label="Published Only (Default)"),
                    PillarFilterOptionItem(value="ALL", label="All Statuses (Draft, In Review, Published, Archived)"),
                    PillarFilterOptionItem(value="in_review", label="In Review"),
                    PillarFilterOptionItem(value="draft", label="Draft"),
                    PillarFilterOptionItem(value="archived", label="Archived"),
                ],
            ),
            PillarFilterDefinition(
                key="verified_researchers_only",
                label="Verified Researcher Profiles Only",
                field_type="boolean",
                description="Restrict researcher analytics & author-linked counts to `ResearchAuthor.is_verified = True`.",
                default_value=False,
            ),
            PillarFilterDefinition(
                key="doi_only",
                label="DOI-Recorded Publications Only",
                field_type="boolean",
                description="Include only publications that have a recorded DOI string.",
                default_value=False,
            ),
        ]

    def get_components(self) -> List[PillarComponentOption]:
        return [
            PillarComponentOption(
                key="executive_summary",
                label="Executive Summary & Research KPIs",
                description="Unique publications, unique researcher profiles, authorship links, DOI coverage, and grants",
                default_selected=True,
            ),
            PillarComponentOption(
                key="researcher_analytics",
                label="Researcher Profile & Department Distribution",
                description="Unique profiles, verified vs provisional breakdown, Scopus ID linkage, and department counts",
                default_selected=True,
            ),
            PillarComponentOption(
                key="publication_analytics",
                label="Publication Output, Journals & Temporal Trends",
                description="Unique publication totals, category split, journal output, and IST timeline trends",
                default_selected=True,
            ),
            PillarComponentOption(
                key="collaboration_indexing",
                label="Co-Authorship, DOI Coverage & Recognition",
                description="Co-authored paper ratios, corresponding authors, cross-department links, certificates, CAM-AI & fellowships",
                default_selected=True,
            ),
            PillarComponentOption(
                key="analytical_findings",
                label="Factual Analytical Findings",
                description="Objective findings backed by exact counts and deduplicated ratios",
                default_selected=True,
            ),
            PillarComponentOption(
                key="methodology",
                label="Methodology & Data Limitations",
                description="Strict provenance disclosures for indexing, citations, merge status, and timestamp proxy",
                default_selected=True,
            ),
        ]

    def get_known_limitations(self) -> List[str]:
        return [
            "Original journal `publication_year` is not stored as a column on `sama_research_publications`; period filtering and yearly/monthly trends use `COALESCE(published_at, created_at)` (platform timestamp in IST).",
            "Scopus-indexed boolean flags, Web of Science indexing flags, UGC-CARE listing, Impact Factor, Journal Quartile, and citation counts (`citation_count`, `h-index`) do NOT exist on `sama_research_publications` or `sama_research_authors`; only `doi` presence and `scopus_id` link rate are measurable.",
            "`sama_research_authors` has no `designation` or `scholar_category` (`Faculty` vs `PhD Scholar`) column; analytics report database verification status (`is_verified = True` vs `False`) instead of fabricating faculty/scholar counts.",
            "No automated author-profile merge history exists in `sama_veda`; author profile counts may include unmerged name variants lacking a shared `scopus_id` or `user_id`.",
            "Source journal names (`source_journal`) are unnormalized strings and may contain casing or abbreviation variants.",
        ]

    def resolve_and_validate_section(
        self,
        db: Session,
        section_type: Optional[str],
        section_id: Optional[str],
    ) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        if not section_type or not section_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="section_type and section_id are required for an Individual SAMIKSHA Section Report.",
            )
        st = section_type.strip().upper()
        sid = section_id.strip()

        if st == "BULLETIN":
            try:
                bid = uuid.UUID(sid)
            except ValueError:
                raise HTTPException(status_code=400, detail="BULLETIN section_id must be a valid UUID.")
            bul = db.get(ResearchBulletin, bid)
            if not bul:
                raise HTTPException(status_code=404, detail="Requested Research Bulletin does not exist.")
            return st, str(bul.id), f"Bulletin Vol. {bul.volume_number} Issue {bul.issue_number}: {bul.title}"

        if st == "DEPARTMENT":
            all_depts = {
                _clean_department(d)
                for d in db.scalars(select(ResearchAuthor.department)).all()
            }
            if sid not in all_depts:
                raise HTTPException(status_code=404, detail=f"Department '{sid}' not found in SAMIKSHA researcher profiles.")
            return st, sid, f"Department: {sid}"

        if st == "PUBLICATION_CATEGORY":
            cats = {
                normalize_publication_category(c)
                for c in db.scalars(select(ResearchPublication.category)).all()
            }
            norm_sid = normalize_publication_category(sid)
            if norm_sid not in cats and sid not in cats:
                raise HTTPException(status_code=404, detail=f"Publication category '{sid}' not found.")
            resolved_cat = norm_sid if norm_sid in cats else sid
            return st, resolved_cat, f"Category: {resolved_cat}"

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SAMIKSHA section_type must be 'DEPARTMENT', 'BULLETIN', or 'PUBLICATION_CATEGORY'.",
        )

    def validate_filters(
        self,
        db: Session,
        raw_filters: Dict[str, Any],
    ) -> Dict[str, Any]:
        pub_status = str(raw_filters.get("publication_status") or "published").strip()
        low = pub_status.lower()
        if low == "all":
            pub_status = "ALL"
        elif low in ("published", "in_review", "draft", "archived"):
            pub_status = low
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid publication_status filter: '{pub_status}'.",
            )
        return {
            "publication_status": pub_status,
            "verified_researchers_only": bool(raw_filters.get("verified_researchers_only", False)),
            "doi_only": bool(raw_filters.get("doi_only", False)),
        }

    def build_report_payload(
        self,
        db: Session,
        context: ResolvedGenerationContext,
    ) -> PillarReportPayload:
        all_authors = list(db.scalars(select(ResearchAuthor)).all())
        all_pubs = list(db.scalars(select(ResearchPublication)).all())
        all_links = list(db.scalars(select(PublicationAuthor)).all())
        all_bulletins = list(
            db.scalars(
                select(ResearchBulletin).order_by(
                    ResearchBulletin.volume_number.desc(),
                    ResearchBulletin.issue_number.desc(),
                )
            ).all()
        )
        all_certs = list(db.scalars(select(FelicitationCertificate)).all())
        cam_projects = list(db.scalars(select(CamAiProject)).all())
        fellowships = list(db.scalars(select(FellowshipScheme)).all())

        pub_status_filter = context.applied_filters.get("publication_status", "published")
        verified_only = bool(context.applied_filters.get("verified_researchers_only", False))
        doi_only = bool(context.applied_filters.get("doi_only", False))

        author_map = {a.id: a for a in all_authors}
        bulletin_map = {b.id: b for b in all_bulletins}
        links_by_pub: Dict[uuid.UUID, List[PublicationAuthor]] = defaultdict(list)
        links_by_author: Dict[uuid.UUID, List[PublicationAuthor]] = defaultdict(list)
        for lk in all_links:
            links_by_pub[lk.publication_id].append(lk)
            links_by_author[lk.author_id].append(lk)

        # Scope filtering
        def pub_matches_filters_and_section(p: ResearchPublication) -> bool:
            if pub_status_filter != "ALL" and p.status != pub_status_filter:
                return False
            if doi_only and not (p.doi and p.doi.strip()):
                return False
            if context.scope_type == "SECTION":
                if context.section_type == "BULLETIN" and str(p.bulletin_id) != context.section_id:
                    return False
                if (
                    context.section_type == "PUBLICATION_CATEGORY"
                    and normalize_publication_category(p.category) != context.section_id
                ):
                    return False
                if context.section_type == "DEPARTMENT":
                    linked_depts = {
                        _clean_department(author_map[lk.author_id].department)
                        for lk in links_by_pub.get(p.id, [])
                        if lk.author_id in author_map
                        and (not verified_only or author_map[lk.author_id].is_verified)
                    }
                    if context.section_id not in linked_depts:
                        return False
            return True

        scoped_pubs = [p for p in all_pubs if pub_matches_filters_and_section(p)]
        scoped_pub_ids = {p.id for p in scoped_pubs}

        def pub_timestamp(p: ResearchPublication):
            return p.published_at or p.created_at

        period_pubs = [
            p
            for p in scoped_pubs
            if in_period_utc(pub_timestamp(p), context.period_start_utc, context.period_end_utc)
        ]
        period_pub_ids = {p.id for p in period_pubs}

        # Researcher scope (for PILLAR: all authors matching verified_only; for SECTION: authors linked to scoped section or department)
        def author_matches_scope(a: ResearchAuthor) -> bool:
            if verified_only and not a.is_verified:
                return False
            if context.scope_type == "SECTION":
                if context.section_type == "DEPARTMENT":
                    return _clean_department(a.department) == context.section_id
                return any(lk.publication_id in scoped_pub_ids for lk in links_by_author.get(a.id, []))
            return True

        scoped_authors = [a for a in all_authors if author_matches_scope(a)]
        scoped_author_ids = {a.id for a in scoped_authors}

        # Authorship links constrained to scoped_pubs + scoped_authors
        scoped_links = [
            lk
            for lk in all_links
            if lk.publication_id in period_pub_ids and lk.author_id in scoped_author_ids
        ]

        # Unique vs cumulative metrics
        verified_authors_count = sum(1 for a in scoped_authors if a.is_verified)
        provisional_authors_count = len(scoped_authors) - verified_authors_count
        scopus_id_count = sum(1 for a in scoped_authors if a.scopus_id and a.scopus_id.strip())
        linked_user_count = sum(1 for a in scoped_authors if a.user_id is not None)
        external_affil_count = sum(
            1 for a in scoped_authors if _is_external_affiliation(a.institutional_affiliation)
        )

        # Publication DOI deduplication & completeness checks
        doi_pubs = [p for p in period_pubs if p.doi and p.doi.strip()]
        normalized_dois = [p.doi.strip().lower() for p in doi_pubs]
        unique_doi_count = len(set(normalized_dois))
        duplicate_doi_extra = len(normalized_dois) - unique_doi_count
        no_doi_count = len(period_pubs) - len(doi_pubs)
        incomplete_author_flag_count = sum(1 for p in period_pubs if not p.authors_complete)

        # Co-authorship & collaboration analytics (on period publications)
        coauthored_pubs = 0
        cross_dept_pubs = 0
        ext_collab_pubs = 0
        corresponding_links = 0
        for p in period_pubs:
            p_links = [lk for lk in links_by_pub.get(p.id, []) if lk.author_id in author_map]
            if len(p_links) >= 2:
                coauthored_pubs += 1
            depts = {
                _clean_department(author_map[lk.author_id].department)
                for lk in p_links
                if author_map[lk.author_id].department
            }
            if len(depts) >= 2:
                cross_dept_pubs += 1
            if any(_is_external_affiliation(author_map[lk.author_id].institutional_affiliation) for lk in p_links):
                ext_collab_pubs += 1
            corresponding_links += sum(1 for lk in p_links if lk.is_corresponding)

        # Department-wise distribution (unique publication_id sets per department!)
        dept_authors_map: Dict[str, Set[uuid.UUID]] = defaultdict(set)
        dept_verified_map: Dict[str, Set[uuid.UUID]] = defaultdict(set)
        dept_pubs_period: Dict[str, Set[uuid.UUID]] = defaultdict(set)
        dept_pubs_cumul: Dict[str, Set[uuid.UUID]] = defaultdict(set)

        for a in scoped_authors:
            d = _clean_department(a.department)
            dept_authors_map[d].add(a.id)
            if a.is_verified:
                dept_verified_map[d].add(a.id)
        for lk in all_links:
            if lk.author_id not in scoped_author_ids or lk.publication_id not in scoped_pub_ids:
                continue
            d = _clean_department(author_map[lk.author_id].department)
            dept_pubs_cumul[d].add(lk.publication_id)
            if lk.publication_id in period_pub_ids:
                dept_pubs_period[d].add(lk.publication_id)

        all_dept_keys = sorted(
            set(dept_authors_map.keys()) | set(dept_pubs_cumul.keys()),
            key=lambda d: (len(dept_pubs_period.get(d, set())), len(dept_authors_map.get(d, set()))),
            reverse=True,
        )

        # Journal distribution
        journal_period_counts: Counter = Counter()
        for p in period_pubs:
            j = (p.source_journal or "").strip() or "Unspecified Journal"
            journal_period_counts[j] += 1

        # Category distribution
        cat_period_counts: Counter = Counter()
        for p in period_pubs:
            cat_period_counts[normalize_publication_category(p.category)] += 1

        # Year/month trend based strictly on COALESCE(published_at, created_at) IST
        year_counts: Counter = Counter()
        for p in scoped_pubs:
            ts = pub_timestamp(p)
            if ts:
                yr = to_ist(ts).year
                year_counts[str(yr)] += 1

        # Top researchers by unique period publications (keeping unmerged profile caveat explicit)
        auth_period_pubs: Dict[uuid.UUID, Set[uuid.UUID]] = defaultdict(set)
        auth_corr_pubs: Dict[uuid.UUID, Set[uuid.UUID]] = defaultdict(set)
        for lk in scoped_links:
            auth_period_pubs[lk.author_id].add(lk.publication_id)
            if lk.is_corresponding:
                auth_corr_pubs[lk.author_id].add(lk.publication_id)

        researcher_rows = sorted(
            scoped_authors,
            key=lambda a: (len(auth_period_pubs.get(a.id, set())), len(links_by_author.get(a.id, [])), a.full_name),
            reverse=True,
        )[:25]

        # CAM-AI Projects, Fellowships & Certificates
        scoped_certs = [
            c
            for c in all_certs
            if (context.scope_type != "SECTION")
            or (c.publication_id and c.publication_id in scoped_pub_ids)
            or (c.author_id and c.author_id in scoped_author_ids)
            or (context.section_type == "BULLETIN" and str(c.bulletin_id) == context.section_id)
        ]
        cert_issued = sum(1 for c in scoped_certs if c.status == "ISSUED" and not c.is_revoked)
        cert_revoked = sum(1 for c in scoped_certs if c.is_revoked or c.status == "REVOKED")
        cert_pending = sum(
            1
            for c in scoped_certs
            if c.status in ("DRAFT", "SUBMITTED", "PENDING_DEAN_APPROVAL", "PENDING_VC_APPROVAL", "APPROVED", "SCHEDULED")
        )

        total_cam_inr = sum(float(p.funding_amount_inr or 0) for p in cam_projects)
        total_fellows = sum(int(f.active_scholars_count or 0) for f in fellowships)

        doi_pct = round((len(doi_pubs) / len(period_pubs)) * 100, 1) if period_pubs else None
        coauthor_pct = round((coauthored_pubs / len(period_pubs)) * 100, 1) if period_pubs else None

        kpis = [
            PillarKpiItem(
                key="period_publications",
                label="Unique Publications (Period)",
                value=str(len(period_pubs)),
                subtext=f"Cumulative in scope: {len(scoped_pubs)}",
                tone="navy",
            ),
            PillarKpiItem(
                key="unique_researchers",
                label="Unique Researcher Profiles",
                value=str(len(scoped_authors)),
                subtext=f"Verified: {verified_authors_count} | Provisional: {provisional_authors_count}",
                tone="teal",
            ),
            PillarKpiItem(
                key="authorship_links",
                label="Authorship Links (Period)",
                value=str(len(scoped_links)),
                subtext=f"Co-authored pubs: {coauthored_pubs} ({coauthor_pct if coauthor_pct is not None else 'N/A'}%)",
                tone="navy",
            ),
            PillarKpiItem(
                key="doi_coverage",
                label="DOI-Recorded Publications",
                value=f"{len(doi_pubs)} ({doi_pct if doi_pct is not None else 'N/A'}%)",
                subtext=f"Scopus-ID author profiles: {scopus_id_count}/{len(scoped_authors)}",
                tone="teal",
            ),
            PillarKpiItem(
                key="certificates_issued",
                label="Felicitation Certificates",
                value=str(cert_issued),
                subtext=f"Pending: {cert_pending} | Revoked: {cert_revoked}",
                tone="neutral",
            ),
            PillarKpiItem(
                key="cam_grants_and_fellows",
                label="CAM-AI Projects / Fellows",
                value=f"{len(cam_projects)} / {total_fellows}",
                subtext=f"CAM-AI Grants: {format_inr(total_cam_inr)}",
                tone="amber",
            ),
        ]

        charts: List[PillarChartSpec] = []
        top_depts = [d for d in all_dept_keys if len(dept_pubs_period.get(d, set())) > 0 or len(dept_authors_map.get(d, set())) > 0][:12]
        charts.append(
            PillarChartSpec(
                chart_id="samiksha_dept_output",
                component_key="researcher_analytics",
                title="Department-wise Unique Publications vs. Researcher Profiles",
                subtitle="Deduplicated unique publication IDs per department alongside unique `ResearchAuthor` profiles.",
                chart_type="horizontal_bar",
                categories=[d[:28] for d in top_depts],
                series=[
                    PillarChartSeries(
                        name="Unique Pubs (Period)",
                        values=[float(len(dept_pubs_period.get(d, set()))) for d in top_depts],
                        color_hex="#0F2B48",
                    ),
                    PillarChartSeries(
                        name="Researcher Profiles",
                        values=[float(len(dept_authors_map.get(d, set()))) for d in top_depts],
                        color_hex="#0F766E",
                    ),
                ],
                empty_message="No department researcher or publication records available.",
            )
        )

        charts.append(
            PillarChartSpec(
                chart_id="samiksha_category_split",
                component_key="publication_analytics",
                title="Publication Output by Document Category (Period)",
                subtitle="Exact unique publication counts grouped by normalized category.",
                chart_type="horizontal_bar",
                categories=list(cat_period_counts.keys()),
                series=[
                    PillarChartSeries(
                        name="Publications",
                        values=[float(v) for v in cat_period_counts.values()],
                        color_hex="#5B1021",
                    )
                ],
                empty_message="No publications recorded in this period.",
            )
        )

        sorted_years = sorted(year_counts.keys())
        charts.append(
            PillarChartSpec(
                chart_id="samiksha_yearly_trend",
                component_key="publication_analytics",
                title="Portal Publication Timeline (by IST Year of `published_at`/`created_at`)",
                subtitle="Reflects platform ingestion/publication timestamp because journal `publication_year` is not stored.",
                chart_type="vertical_bar",
                categories=sorted_years,
                series=[
                    PillarChartSeries(
                        name="Unique Publications",
                        values=[float(year_counts[y]) for y in sorted_years],
                        color_hex="#0F766E",
                    )
                ],
                empty_message="No dated publications available in scope.",
            )
        )

        top_journals = journal_period_counts.most_common(10)
        charts.append(
            PillarChartSpec(
                chart_id="samiksha_top_journals",
                component_key="publication_analytics",
                title="Top 10 Source Journals by Unique Publication Count (Period)",
                subtitle="Exact string grouping on `ResearchPublication.source_journal`.",
                chart_type="horizontal_bar",
                categories=[j[:34] for j, _ in top_journals],
                series=[
                    PillarChartSeries(
                        name="Publications",
                        values=[float(c) for _, c in top_journals],
                        color_hex="#B45309",
                    )
                ],
                empty_message="No source journal records available for this period.",
            )
        )

        tables: List[PillarTableSpec] = [
            PillarTableSpec(
                table_id="samiksha_dept_table",
                component_key="researcher_analytics",
                title="Table 1: Department-wise Researcher Profiles & Deduplicated Publication Output",
                subtitle="Co-authored papers spanning multiple authors in the same department are counted ONCE per department.",
                headers=[
                    "Department",
                    "Unique Profiles",
                    "Verified",
                    "Period Unique Pubs",
                    "Cumulative Pubs",
                ],
                rows=[
                    [
                        d,
                        str(len(dept_authors_map.get(d, set()))),
                        str(len(dept_verified_map.get(d, set()))),
                        str(len(dept_pubs_period.get(d, set()))),
                        str(len(dept_pubs_cumul.get(d, set()))),
                    ]
                    for d in all_dept_keys[:30]
                ],
                col_width_fractions=[0.42, 0.14, 0.13, 0.16, 0.15],
                right_align_cols=(1, 2, 3, 4),
                empty_message="No department breakdown records available.",
            ),
            PillarTableSpec(
                table_id="samiksha_category_table",
                component_key="publication_analytics",
                title="Table 2: Publication Category Distribution (Period)",
                subtitle="Normalized category counts across unique period publications.",
                headers=["Category", "Unique Publications", "Share (%)"],
                rows=[
                    [
                        cat,
                        str(cnt),
                        f"{round((cnt / len(period_pubs)) * 100, 1)}%" if period_pubs else "0.0%",
                    ]
                    for cat, cnt in cat_period_counts.most_common()
                ],
                col_width_fractions=[0.54, 0.23, 0.23],
                right_align_cols=(1, 2),
                empty_message="No publications matched the active period and filters.",
            ),
            PillarTableSpec(
                table_id="samiksha_journal_table",
                component_key="publication_analytics",
                title="Table 3: Top Source Journals (Period)",
                subtitle="Top 20 journals grouped strictly by `ResearchPublication.source_journal`.",
                headers=["Source Journal", "Unique Publications"],
                rows=[[j, str(c)] for j, c in journal_period_counts.most_common(20)],
                col_width_fractions=[0.78, 0.22],
                right_align_cols=(1,),
                empty_message="No journal publications recorded in this period.",
            ),
            PillarTableSpec(
                table_id="samiksha_researcher_table",
                component_key="researcher_analytics",
                title="Table 4: Researcher Profile Activity Ledger (Top 25 by Linked Period Output)",
                subtitle="Reports database-linked profile metrics without misleading rankings across unmerged author profiles.",
                headers=[
                    "Researcher Name",
                    "Department",
                    "Verification",
                    "Scopus ID",
                    "Period Pubs",
                    "Corresponding",
                ],
                rows=[
                    [
                        a.full_name,
                        _clean_department(a.department),
                        "Verified" if a.is_verified else "Provisional",
                        "Linked" if (a.scopus_id and a.scopus_id.strip()) else "Missing",
                        str(len(auth_period_pubs.get(a.id, set()))),
                        str(len(auth_corr_pubs.get(a.id, set()))),
                    ]
                    for a in researcher_rows
                ],
                col_width_fractions=[0.24, 0.24, 0.13, 0.13, 0.13, 0.13],
                right_align_cols=(4, 5),
                center_align_cols=(2, 3),
                empty_message="No researcher profiles matched the selected scope.",
            ),
            PillarTableSpec(
                table_id="samiksha_collaboration_table",
                component_key="collaboration_indexing",
                title="Table 5: Co-Authorship, Indexing Availability & Institutional Recognition",
                subtitle="Explicitly distinguishes database-recorded signals from schema-unavailable metrics.",
                headers=["Dimension / Metric", "Measured Value", "Notes / Data Basis"],
                rows=[
                    ["Unique Publications (Period)", str(len(period_pubs)), "Deduplicated by `ResearchPublication.id`"],
                    ["Unique Authorship Links", str(len(scoped_links)), "`PublicationAuthor` association rows"],
                    ["Co-Authored Publications (>=2 linked authors)", str(coauthored_pubs), f"{coauthor_pct if coauthor_pct is not None else 'N/A'}% of period publications"],
                    ["Cross-Department Collaborations", str(cross_dept_pubs), "Publications linking >=2 distinct non-empty departments"],
                    ["External Institutional Affiliations (Authors)", str(external_affil_count), f"{ext_collab_pubs} period pubs linked to external author profiles"],
                    ["DOI-Recorded Publications", str(len(doi_pubs)), f"{no_doi_count} without DOI; {duplicate_doi_extra} duplicate normalized DOI strings"],
                    ["Scopus / WoS Boolean Flags & Citations", "Unavailable", "Not stored in `sama_research_publications` schema"],
                    ["Felicitation Certificates (Issued / Pending / Revoked)", f"{cert_issued} / {cert_pending} / {cert_revoked}", f"Total scoped certificates: {len(scoped_certs)}"],
                    ["CAM-AI Funded Projects", f"{len(cam_projects)} ({format_inr(total_cam_inr)})", "Institution-wide CAM-AI project grant ledger"],
                    ["Active Fellowship Scholars", str(total_fellows), f"Across {len(fellowships)} fellowship schemes"],
                ],
                col_width_fractions=[0.38, 0.22, 0.40],
                empty_message="No data.",
            ),
        ]

        findings: List[PillarFindingItem] = []
        if period_pubs:
            top_cat, top_cat_cnt = cat_period_counts.most_common(1)[0]
            findings.append(
                PillarFindingItem(
                    category="Publication Output Mix",
                    statement=f"`{top_cat}` is the largest publication category in {context.period_display}, representing {top_cat_cnt} of {len(period_pubs)} unique publications ({round(top_cat_cnt / len(period_pubs) * 100, 1)}%).",
                    evidence="Computed from deduplicated `sama_research_publications.id` rows.",
                )
            )
            findings.append(
                PillarFindingItem(
                    category="DOI & Metadata Completeness",
                    statement=f"{len(doi_pubs)} of {len(period_pubs)} publications ({doi_pct}%) carry a DOI string ({no_doi_count} without DOI; {incomplete_author_flag_count} marked `authors_complete = False`).",
                    evidence="Verified directly on `ResearchPublication.doi` and `authors_complete`.",
                )
            )
            if duplicate_doi_extra > 0:
                findings.append(
                    PillarFindingItem(
                        category="DOI Duplication Notice",
                        statement=f"Detected {duplicate_doi_extra} duplicate normalized DOI strings across {len(doi_pubs)} DOI-recorded rows; total count retains unique `ResearchPublication.id` rows and discloses the overlap.",
                        evidence="Normalized case-insensitive check on `ResearchPublication.doi`.",
                    )
                )
        else:
            findings.append(
                PillarFindingItem(
                    category="Period Activity",
                    statement="Zero SAMIKSHA publications matched the selected reporting window and active filters.",
                    evidence="Verified 0 matching rows after `published_at`/`created_at` and scope filtering.",
                )
            )

        if all_dept_keys:
            top_dept = max(all_dept_keys, key=lambda d: len(dept_pubs_period.get(d, set())))
            if len(dept_pubs_period.get(top_dept, set())) > 0:
                findings.append(
                    PillarFindingItem(
                        category="Departmental Output",
                        statement=f"Department `{top_dept}` recorded the highest deduplicated publication output in period with {len(dept_pubs_period[top_dept])} unique publications across {len(dept_authors_map[top_dept])} author profiles.",
                        evidence="Set-deduplicated via `sama_publication_authors` joined to `sama_research_authors`.",
                    )
                )

        findings.append(
            PillarFindingItem(
                category="Profile Verification Gap",
                statement=f"{verified_authors_count} of {len(scoped_authors)} researcher profiles are verified (`is_verified = True`), and {scopus_id_count} carry a Scopus Author ID.",
                evidence="Verified directly from `sama_research_authors`.",
            )
        )

        metric_defs = [
            MetricDefinitionItem(
                metric="Unique Publications vs. Authorship Links",
                definition="Unique publications count distinct `ResearchPublication.id` values (including per department via `set[UUID]`); authorship links count `PublicationAuthor` M:N association records.",
            ),
            MetricDefinitionItem(
                metric="DOI-Recorded Publications",
                definition="Publications with a non-empty `ResearchPublication.doi`. Does NOT equate to Scopus/WoS indexing or external citation count.",
            ),
            MetricDefinitionItem(
                metric="Period & Year Attribution",
                definition="Anchored to IST conversion of `COALESCE(ResearchPublication.published_at, ResearchPublication.created_at)`.",
            ),
        ]

        overview = (
            f"Across SAMIKSHA for {context.period_display}, {len(period_pubs)} unique publications "
            f"(out of {len(scoped_pubs)} cumulative in scope) and {len(scoped_links)} authorship links were recorded "
            f"across {len(scoped_authors)} unique researcher profiles ({verified_authors_count} verified). "
            f"DOI coverage stands at {len(doi_pubs)}/{len(period_pubs)} publications; CSJMU also tracks "
            f"{len(cam_projects)} CAM-AI grants totaling {format_inr(total_cam_inr)} and {total_fellows} active fellowship scholars."
        )

        return PillarReportPayload(
            pillar_key=self.pillar_key,
            pillar_name=self.pillar_name,
            short_code=self.short_code,
            scope_type=context.scope_type,
            report_type=context.report_type,
            section_type=context.section_type,
            section_id=context.section_id,
            section_name=context.section_name,
            period_preset=context.period_preset,
            period_start_utc=context.period_start_utc,
            period_end_utc=context.period_end_utc,
            period_display=context.period_display,
            applied_filters=context.applied_filters,
            selected_components=context.selected_components,
            title=context.title,
            as_of_utc=context.as_of_utc,
            executive_overview=overview,
            kpis=kpis,
            charts=charts,
            tables=tables,
            findings=findings,
            metric_definitions=metric_defs,
            data_limitations=self.get_known_limitations(),
            snapshot_metrics={
                "pillar_key": self.pillar_key,
                "period_publications": len(period_pubs),
                "cumulative_publications": len(scoped_pubs),
                "unique_researcher_profiles": len(scoped_authors),
                "verified_profiles": verified_authors_count,
                "provisional_profiles": provisional_authors_count,
                "scopus_id_profiles": scopus_id_count,
                "authorship_links": len(scoped_links),
                "coauthored_publications": coauthored_pubs,
                "cross_department_collaborations": cross_dept_pubs,
                "doi_recorded_publications": len(doi_pubs),
                "duplicate_doi_extra": duplicate_doi_extra,
                "certificates_issued": cert_issued,
                "cam_projects_count": len(cam_projects),
                "cam_projects_total_inr": round(total_cam_inr, 2),
                "active_fellows_count": total_fellows,
                "linked_user_accounts": linked_user_count,
                "external_author_profiles": external_affil_count,
            },
        )
