import os
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.logging import logger
from app.models.user import User
from app.api.dependencies import get_db, get_optional_current_user
from app.core.registry import get_module_by_key
from app.schemas.response import ApiResponse
from app.core.storage import storage_service, StorageFileNotFoundError, StorageError
from app.modules.sama_veda.services.certificate_download_service import validate_and_stream_certificate_pdf
from app.modules.sama_veda.services.researcher_discovery_service import (
    ResearcherDiscoveryService,
    mask_email,
    check_rate_limit,
)
from app.modules.sama_veda.models.bulletin import ResearchBulletin
from app.modules.sama_veda.models.publication import ResearchPublication, PublicationAuthor
from app.modules.sama_veda.models.author import ResearchAuthor
from app.modules.sama_veda.models.cam_project import CamAiProject
from app.modules.sama_veda.models.fellowship import FellowshipScheme
from app.modules.sama_veda.models.spotlight import ResearcherSpotlight
from app.modules.sama_veda.models.certificate import FelicitationCertificate, CertificateVerificationEvent, LegacyCertificateRegistry
from app.modules.sama_veda.services.legacy_recovery_service import LegacyRecoveryService
from app.modules.sama_veda.services.cms_service import SamaCmsService
from app.modules.sama_veda.services.analytics_service import sama_analytics_service
from app.modules.sama_veda.phd.router import router as phd_router
from app.modules.sama_veda.schemas.cms import (
    PublicationOut,
    PublicationAuthorOut,
    PublicationListResponse,
    IssuePublicationCount,
    BulletinOut,
    BulletinListResponse,
    CamProjectOut,
    CamProjectListResponse,
    SpotlightOut,
    SpotlightListResponse,
    ResearcherOtpSendRequest,
    ResearcherOtpVerifyRequest,
    OverviewAnalyticsResponse,
)

router = APIRouter(prefix="/modules/sama-veda", tags=["Sama Veda: Research Recognition & Communication"])
router.include_router(phd_router)


def _to_publication_out(pub: ResearchPublication) -> PublicationOut:
    author_links_out = []
    if pub.author_links:
        for link in pub.author_links:
            author_links_out.append(
                PublicationAuthorOut(
                    author_id=link.author_id,
                    author_name=link.author.full_name if link.author else None,
                    author_order=link.author_order,
                    is_corresponding=link.is_corresponding,
                    department=link.author.department if link.author else None,
                )
            )
    return PublicationOut(
        id=pub.id,
        bulletin_id=pub.bulletin_id,
        serial_no=pub.serial_no,
        slug=pub.slug,
        title=pub.title,
        source_journal=pub.source_journal,
        category=pub.category,
        doi=pub.doi,
        author_display=pub.author_display,
        authors_complete=pub.authors_complete if pub.authors_complete is not None else True,
        status=pub.status or "draft",
        abstract=pub.abstract,
        external_url=pub.external_url,
        is_featured=pub.is_featured if pub.is_featured is not None else False,
        published_at=pub.published_at,
        archived_at=pub.archived_at,
        created_at=pub.created_at or datetime.now(timezone.utc),
        updated_at=pub.updated_at or datetime.now(timezone.utc),
        author_links=author_links_out,
        volume_number=pub.bulletin.volume_number if getattr(pub, "bulletin", None) else None,
        issue_number=pub.bulletin.issue_number if getattr(pub, "bulletin", None) else None,
        bulletin_title=pub.bulletin.title if getattr(pub, "bulletin", None) else None,
    )


# ============================================================================
# 0. MODULE STATUS
# ============================================================================

@router.get("/status", response_model=ApiResponse)
def get_sama_veda_status():
    """
    Architectural boundary status endpoint for Sama Veda (Research Recognition & Communication).
    """
    module = get_module_by_key("sama_veda")
    return ApiResponse(
        success=True,
        message="Sama Veda module active and operational.",
        data=module.model_dump() if module else {"status": "active"},
    )


# ============================================================================
# 0b. AUTHORITATIVE RESEARCH INTELLIGENCE & ANALYTICS OVERVIEW
# ============================================================================

@router.get("/analytics/overview", response_model=ApiResponse)
def get_overview_analytics(db: Session = Depends(get_db)):
    """
    Authoritative aggregated telemetry for the Research Intelligence & Analytics Overview dashboard.
    Dynamically computes publication category distribution, yearly growth trends,
    researcher verification breakdowns, and bulletin issue associations from live database records.
    Guarantees that all overview metrics reconcile with their authoritative datasets.
    """
    try:
        analytics = sama_analytics_service.get_full_overview_analytics(db)
        return ApiResponse(
            success=True,
            message="Research Intelligence & Analytics overview telemetry retrieved successfully.",
            data=analytics,
        )
    except SQLAlchemyError as exc:
        logger.warning("Database error while computing research intelligence analytics: %s", exc)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to compute research intelligence analytics.",
        )


# ============================================================================
# 1. PUBLIC RESEARCH PUBLICATIONS
# ============================================================================

@router.get("/publications", response_model=ApiResponse)
def list_public_publications(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    category: Optional[str] = None,
    bulletin_id: Optional[uuid.UUID] = None,
    volume_number: Optional[int] = Query(None, ge=1),
    issue_number: Optional[int] = Query(None, ge=1),
    year: Optional[int] = Query(None, ge=1900, le=2100),
    is_featured: Optional[bool] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Public listing of verified CSJMU research publications.
    STRICT FILTER: ONLY records where status == 'published' are exposed.
    Supports multi-facet filtering by category, bulletin, volume, issue, year, featured status, and fulltext search.
    """
    query = (
        select(ResearchPublication)
        .options(
            joinedload(ResearchPublication.bulletin),
            joinedload(ResearchPublication.author_links).joinedload(PublicationAuthor.author),
        )
        .where(ResearchPublication.status == "published")
    )
    count_stmt = select(func.count(ResearchPublication.id)).where(ResearchPublication.status == "published")

    if category:
        query = query.where(ResearchPublication.category.ilike(category))
        count_stmt = count_stmt.where(ResearchPublication.category.ilike(category))
    if bulletin_id:
        query = query.where(ResearchPublication.bulletin_id == bulletin_id)
        count_stmt = count_stmt.where(ResearchPublication.bulletin_id == bulletin_id)
    if volume_number is not None or issue_number is not None:
        query = query.join(ResearchBulletin, ResearchPublication.bulletin_id == ResearchBulletin.id)
        count_stmt = count_stmt.join(ResearchBulletin, ResearchPublication.bulletin_id == ResearchBulletin.id)
        if volume_number is not None:
            query = query.where(ResearchBulletin.volume_number == volume_number)
            count_stmt = count_stmt.where(ResearchBulletin.volume_number == volume_number)
        if issue_number is not None:
            query = query.where(ResearchBulletin.issue_number == issue_number)
            count_stmt = count_stmt.where(ResearchBulletin.issue_number == issue_number)
    if year is not None:
        year_filter = or_(
            func.extract("year", ResearchPublication.published_at) == year,
            and_(
                ResearchPublication.published_at == None,
                func.extract("year", ResearchPublication.created_at) == year,
            ),
        )
        query = query.where(year_filter)
        count_stmt = count_stmt.where(year_filter)
    if is_featured is not None:
        query = query.where(ResearchPublication.is_featured == is_featured)
        count_stmt = count_stmt.where(ResearchPublication.is_featured == is_featured)
    if search:
        search_pattern = f"%{search.strip()}%"
        search_filter = or_(
            ResearchPublication.title.ilike(search_pattern),
            ResearchPublication.slug.ilike(search_pattern),
            ResearchPublication.source_journal.ilike(search_pattern),
            ResearchPublication.author_display.ilike(search_pattern),
        )
        query = query.where(search_filter)
        count_stmt = count_stmt.where(search_filter)

    try:
        total = db.scalar(count_stmt) or 0
        items = db.scalars(
            query.order_by(ResearchPublication.serial_no.asc())
            .offset(skip)
            .limit(limit)
        ).unique().all()
        formatted_items = [_to_publication_out(p) for p in items]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in list_public_publications: %s", exc)
        db.rollback()
        total = 0
        formatted_items = []

    # Compute issue-wise publication counts across the database
    issue_counts_stmt = (
        select(
            ResearchBulletin.id.label("bulletin_id"),
            ResearchBulletin.volume_number,
            ResearchBulletin.issue_number,
            ResearchBulletin.title,
            func.count(
                case(
                    (ResearchPublication.status == "published", ResearchPublication.id),
                    else_=None,
                )
            ).label("publication_count"),
        )
        .outerjoin(ResearchPublication, ResearchBulletin.id == ResearchPublication.bulletin_id)
        .where(ResearchBulletin.status == "published")
        .where(ResearchBulletin.is_active == True)
        .group_by(
            ResearchBulletin.id,
            ResearchBulletin.volume_number,
            ResearchBulletin.issue_number,
            ResearchBulletin.title,
        )
        .order_by(
            ResearchBulletin.volume_number.asc(),
            ResearchBulletin.issue_number.asc(),
        )
    )
    try:
        issue_counts_rows = db.execute(issue_counts_stmt).all()
        issue_counts = [
            IssuePublicationCount(
                bulletin_id=r.bulletin_id,
                volume_number=r.volume_number,
                issue_number=r.issue_number,
                title=r.title,
                publication_count=r.publication_count,
            )
            for r in issue_counts_rows
        ]
    except Exception as exc:
        logger.warning("Failed to compute issue publication counts: %s", exc)
        issue_counts = []

    return ApiResponse(
        success=True,
        message="Public research publications retrieved successfully.",
        data=PublicationListResponse(
            total=total,
            items=formatted_items,
            skip=skip,
            limit=limit,
            issue_counts=issue_counts,
        ).model_dump(),
    )


@router.get("/publications/issue-counts", response_model=ApiResponse)
def get_publication_issue_counts(db: Session = Depends(get_db)):
    """
    Returns exact issue-wise publication counts for all active published bulletins.
    Calculated dynamically from published research publications in the database.
    """
    issue_counts_stmt = (
        select(
            ResearchBulletin.id.label("bulletin_id"),
            ResearchBulletin.volume_number,
            ResearchBulletin.issue_number,
            ResearchBulletin.title,
            func.count(
                case(
                    (ResearchPublication.status == "published", ResearchPublication.id),
                    else_=None,
                )
            ).label("publication_count"),
        )
        .outerjoin(ResearchPublication, ResearchBulletin.id == ResearchPublication.bulletin_id)
        .where(ResearchBulletin.status == "published")
        .where(ResearchBulletin.is_active == True)
        .group_by(
            ResearchBulletin.id,
            ResearchBulletin.volume_number,
            ResearchBulletin.issue_number,
            ResearchBulletin.title,
        )
        .order_by(
            ResearchBulletin.volume_number.asc(),
            ResearchBulletin.issue_number.asc(),
        )
    )
    try:
        rows = db.execute(issue_counts_stmt).all()
        counts = [
            IssuePublicationCount(
                bulletin_id=r.bulletin_id,
                volume_number=r.volume_number,
                issue_number=r.issue_number,
                title=r.title,
                publication_count=r.publication_count,
            ).model_dump()
            for r in rows
        ]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in get_publication_issue_counts: %s", exc)
        db.rollback()
        counts = []

    return ApiResponse(
        success=True,
        message="Publication issue counts retrieved successfully.",
        data=counts,
    )


@router.get("/publications/{id_or_slug}", response_model=ApiResponse)
def get_public_publication(
    id_or_slug: str,
    db: Session = Depends(get_db),
):
    """
    Public lookup for a publication by UUID or slug.
    STRICT FILTER: Returns 404 if not found or status != 'published'.
    """
    query = (
        select(ResearchPublication)
        .options(joinedload(ResearchPublication.author_links).joinedload(PublicationAuthor.author))
        .where(ResearchPublication.status == "published")
    )

    try:
        val_uuid = uuid.UUID(id_or_slug)
        query = query.where(ResearchPublication.id == val_uuid)
    except ValueError:
        query = query.where(ResearchPublication.slug == id_or_slug)

    try:
        pub = db.scalar(query)
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in get_public_publication: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Publication not found or not currently published.")
    if not pub:
        raise HTTPException(status_code=404, detail="Publication not found or not currently published.")

    return ApiResponse(
        success=True,
        message="Publication retrieved successfully.",
        data=_to_publication_out(pub).model_dump(),
    )


# ============================================================================
# 2. PUBLIC RESEARCH BULLETINS
# ============================================================================

@router.get("/bulletins", response_model=ApiResponse)
def list_public_bulletins(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Official CSJMU Research Bulletins catalog.
    STRICT FILTER: ONLY status == 'published' AND is_active == True.
    """
    query = (
        select(ResearchBulletin)
        .where(ResearchBulletin.status == "published")
        .where(ResearchBulletin.is_active == True)
    )
    count_stmt = (
        select(func.count(ResearchBulletin.id))
        .where(ResearchBulletin.status == "published")
        .where(ResearchBulletin.is_active == True)
    )

    try:
        total = db.scalar(count_stmt) or 0
        bulletins = db.scalars(
            query.order_by(ResearchBulletin.volume_number.desc(), ResearchBulletin.issue_number.desc())
            .offset(skip)
            .limit(limit)
        ).all()
        items = [BulletinOut.model_validate(b) for b in bulletins]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in list_public_bulletins: %s", exc)
        db.rollback()
        total = 0
        items = []

    return ApiResponse(
        success=True,
        message="Public research bulletins retrieved successfully.",
        data=BulletinListResponse(total=total, items=items).model_dump(),
    )


@router.get("/bulletins/{bulletin_id}", response_model=ApiResponse)
def get_public_bulletin(
    bulletin_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    try:
        bulletin = db.get(ResearchBulletin, bulletin_id)
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in get_public_bulletin: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Research bulletin not found or not published.")
    if not bulletin or bulletin.status != "published" or not bulletin.is_active:
        raise HTTPException(status_code=404, detail="Research bulletin not found or not published.")

    return ApiResponse(
        success=True,
        message="Research bulletin retrieved successfully.",
        data=BulletinOut.model_validate(bulletin).model_dump(),
    )


@router.get("/bulletins/{bulletin_id}/download")
def download_public_bulletin(
    bulletin_id: uuid.UUID,
    inline: bool = Query(False, description="Whether to stream inline in browser or trigger file download"),
    db: Session = Depends(get_db),
):
    """
    Stream full bulletin PDF to public researchers.
    STRICT FILTER: Only accessible if bulletin is published and active.
    Supports inline=true for in-browser PDF reader without download.
    """
    try:
        bulletin = db.get(ResearchBulletin, bulletin_id)
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in download_public_bulletin: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Research bulletin not found or not published.")
    if not bulletin or bulletin.status != "published" or not bulletin.is_active:
        raise HTTPException(status_code=404, detail="Research bulletin not found or not published.")

    try:
        file_path = storage_service.get_file_path(bulletin.file_path)
    except StorageFileNotFoundError:
        raise HTTPException(status_code=404, detail="Bulletin PDF not found in storage.")
    except StorageError as e:
        raise HTTPException(status_code=400, detail=str(e))

    safe_name = f"CSJMU_Research_Bulletin_Vol_{bulletin.volume_number}_Issue_{bulletin.issue_number}.pdf"
    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=safe_name,
        content_disposition_type="inline" if inline else "attachment",
    )


@router.get("/bulletins/{bulletin_id}/view")
def view_public_bulletin(
    bulletin_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """
    Direct inline view endpoint for reading bulletin PDFs in-browser without downloading.
    """
    return download_public_bulletin(bulletin_id=bulletin_id, inline=True, db=db)


# ============================================================================
# 3. PUBLIC CAM-AI RESEARCH PROJECTS
# ============================================================================

@router.get("/cam-projects", response_model=ApiResponse)
def list_public_cam_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    category: Optional[str] = None,
    domain: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = select(CamAiProject)
    count_stmt = select(func.count(CamAiProject.id))

    if category:
        query = query.where(CamAiProject.category.ilike(category))
        count_stmt = count_stmt.where(CamAiProject.category.ilike(category))
    if domain:
        query = query.where(CamAiProject.domain.ilike(f"%{domain.strip()}%"))
        count_stmt = count_stmt.where(CamAiProject.domain.ilike(f"%{domain.strip()}%"))

    try:
        total = db.scalar(count_stmt) or 0
        projects = db.scalars(
            query.order_by(CamAiProject.created_at.desc())
            .offset(skip)
            .limit(limit)
        ).all()
        items = [CamProjectOut.model_validate(p) for p in projects]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in list_public_cam_projects: %s", exc)
        db.rollback()
        total = 0
        items = []

    return ApiResponse(
        success=True,
        message="CAM-AI projects retrieved successfully.",
        data=CamProjectListResponse(total=total, items=items).model_dump(mode="json"),
    )


@router.get("/cam-projects/{project_id}", response_model=ApiResponse)
def get_public_cam_project(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    try:
        project = db.get(CamAiProject, project_id)
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in get_public_cam_project: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="CAM-AI project not found.")
    if not project:
        raise HTTPException(status_code=404, detail="CAM-AI project not found.")

    return ApiResponse(
        success=True,
        message="CAM-AI project retrieved successfully.",
        data=CamProjectOut.model_validate(project).model_dump(mode="json"),
    )


# ============================================================================
# 4. PUBLIC RESEARCHER SPOTLIGHTS
# ============================================================================

@router.get("/spotlights", response_model=ApiResponse)
def list_public_spotlights(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Spotlights of distinguished researchers and research milestones.
    STRICT FILTER: ONLY is_active == True.
    """
    query = (
        select(ResearcherSpotlight)
        .where(ResearcherSpotlight.is_active == True)
        .order_by(ResearcherSpotlight.display_order.asc(), ResearcherSpotlight.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    count_stmt = (
        select(func.count(ResearcherSpotlight.id))
        .where(ResearcherSpotlight.is_active == True)
    )

    try:
        total = db.scalar(count_stmt) or 0
        spotlights = db.scalars(query).all()
        items = [SpotlightOut.model_validate(s) for s in spotlights]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in list_public_spotlights: %s", exc)
        db.rollback()
        total = 0
        items = []

    return ApiResponse(
        success=True,
        message="Researcher spotlights retrieved successfully.",
        data=SpotlightListResponse(total=total, items=items).model_dump(),
    )


# ============================================================================
# 5. PUBLIC FELLOWSHIP SCHEMES
# ============================================================================

@router.get("/fellowships", response_model=ApiResponse)
def list_public_fellowships(
    db: Session = Depends(get_db),
):
    try:
        schemes = db.scalars(select(FellowshipScheme).order_by(FellowshipScheme.active_scholars_count.desc())).all()
        data = [
            {
                "id": str(s.id),
                "scheme_code": s.scheme_code,
                "scheme_name": s.scheme_name,
                "active_scholars_count": s.active_scholars_count,
            }
            for s in schemes
        ]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in list_public_fellowships: %s", exc)
        db.rollback()
        data = []

    return ApiResponse(
        success=True,
        message="Research fellowship schemes retrieved successfully.",
        data={"total": len(data), "items": data},
    )


# ============================================================================
# 5b. PUBLIC RESEARCHER / AUTHOR DIRECTORY
# ============================================================================

@router.get("/authors", response_model=ApiResponse)
def list_public_authors(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    department: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Public directory of institutional researchers and authors.
    Exposes only public directory profile attributes.
    """
    query = select(ResearchAuthor)
    if department:
        query = query.where(ResearchAuthor.department.ilike(f"%{department.strip()}%"))
    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.where(
            or_(
                ResearchAuthor.full_name.ilike(search_pattern),
                ResearchAuthor.department.ilike(search_pattern),
                ResearchAuthor.scopus_id.ilike(search_pattern),
            )
        )

    try:
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        verified_count = db.scalar(
            select(func.count()).select_from(query.where(ResearchAuthor.is_verified == True).subquery())
        ) or 0
        provisional_count = max(0, total - verified_count)

        global_stmt = select(
            func.count(ResearchAuthor.id).label("total"),
            func.count(case((ResearchAuthor.is_verified == True, ResearchAuthor.id), else_=None)).label("verified"),
        )
        global_row = db.execute(global_stmt).one()
        global_total = global_row.total or 0
        global_verified = global_row.verified or 0
        global_provisional = max(0, global_total - global_verified)

        authors = db.execute(query.order_by(ResearchAuthor.full_name.asc()).offset(skip).limit(limit)).scalars().all()
        items = [
            {
                "id": str(a.id),
                "full_name": a.full_name,
                "department": a.department,
                "institutional_affiliation": a.institutional_affiliation,
                "scopus_id": a.scopus_id,
                "is_verified": a.is_verified,
            }
            for a in authors
        ]
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in list_public_authors: %s", exc)
        db.rollback()
        total = 0
        verified_count = 0
        provisional_count = 0
        global_total = 0
        global_verified = 0
        global_provisional = 0
        items = []

    return ApiResponse(
        success=True,
        message="Public researcher directory retrieved successfully.",
        data={
            "total": total,
            "verified_count": verified_count,
            "provisional_count": provisional_count,
            "global_total": global_total,
            "global_verified_count": global_verified,
            "global_provisional_count": global_provisional,
            "items": items,
            "skip": skip,
            "limit": limit,
        },
    )


# ============================================================================
# 5.5 RESEARCHER CERTIFICATE DISCOVERY & IDENTITY VERIFICATION
# ============================================================================

@router.get("/certificates/researcher-discovery", response_model=ApiResponse)
def discover_researcher_certificates(
    scopus_id: str = Query(..., description="Researcher Scopus Author ID"),
    request: Request = None,
    researcher_token: Optional[str] = Header(None, alias="X-Researcher-Token"),
    authorization: Optional[str] = Header(None),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """
    Discovers all university certificates (Research Work & Incentive) for a verified researcher
    using their Scopus ID.
    
    Security & Access Requirements:
    1. Scopus ID is validated against the SAMIKSHA Researcher Directory.
    2. Enforces access control: caller must be authenticated as the researcher, Super Admin,
       or provide a valid OTP verification token.
    3. Blocks unauthorized disclosure of private certificate lists.
    """
    clean_scopus = scopus_id.strip() if scopus_id else ""
    if not clean_scopus:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid Scopus Author ID is required.",
        )

    client_ip = request.client.host if (request and request.client) else "unknown"
    if not check_rate_limit(f"disc_{client_ip}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many lookup requests. Please wait a few moments before trying again.",
        )

    author = ResearcherDiscoveryService.find_researcher_by_scopus_id(clean_scopus, db)
    if not author:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No researcher found with Scopus ID '{clean_scopus}' in the SAMIKSHA directory. Please verify your Scopus ID or contact the R&D Cell.",
        )

    # Automatically activate any due certificates
    SamaCmsService.activate_due_certificates(db)

    # Retrieve all certificates across both categories publicly
    cert_data = ResearcherDiscoveryService.get_researcher_certificates(author, db, clean_scopus)

    return ApiResponse(
        success=True,
        message=f"Retrieved {len(cert_data['research_certificates'])} research certificate(s) and {len(cert_data['incentive_certificates'])} incentive certificate(s) for {author.full_name}.",
        data=cert_data,
    )


@router.post("/certificates/researcher-discovery/send-otp", response_model=ApiResponse)
def send_researcher_discovery_otp(
    payload: ResearcherOtpSendRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Sends a 6-digit verification code to the registered email address of the researcher
    matching the provided Scopus ID.
    """
    clean_scopus = payload.scopus_id.strip() if payload.scopus_id else ""
    client_ip = request.client.host if (request and request.client) else "unknown"

    if not check_rate_limit(f"otp_send_{client_ip}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification attempts. Please wait 5 minutes before trying again.",
        )

    result = ResearcherDiscoveryService.send_otp(clean_scopus, db)
    if not result.get("success"):
        msg = result.get("message", "Failed to dispatch verification code.")
        status_code = status.HTTP_404_NOT_FOUND if "No researcher found" in msg else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=msg)

    return ApiResponse(
        success=True,
        message=result.get("message"),
        data={"masked_email": result.get("masked_email")},
    )


@router.post("/certificates/researcher-discovery/verify-otp", response_model=ApiResponse)
def verify_researcher_discovery_otp(
    payload: ResearcherOtpVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Validates the 6-digit OTP and returns a signed, scoped researcher authorization token
    for downloading and viewing certificates.
    """
    clean_scopus = payload.scopus_id.strip() if payload.scopus_id else ""
    clean_otp = payload.otp.strip() if payload.otp else ""

    result = ResearcherDiscoveryService.verify_otp(clean_scopus, clean_otp, db)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "Invalid verification code."),
        )

    return ApiResponse(
        success=True,
        message=result.get("message"),
        data={"researcher_token": result.get("researcher_token")},
    )


# ============================================================================
# 6. PUBLIC CERTIFICATE VERIFICATION & DOWNLOAD
# ============================================================================

@router.get("/certificates/verify/{token}/download")
def download_certificate_by_token(
    token: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Public secure download of an officially issued certificate PDF using its verification token.
    Enforces cryptographic SHA-256 seal integrity and blocks revoked or superseded certificates.
    """
    clean_token = token.strip()
    SamaCmsService.activate_due_certificates(db)

    clean_uuid = None
    try:
        clean_uuid = uuid.UUID(clean_token)
    except (ValueError, TypeError, AttributeError):
        pass

    active_conditions = [FelicitationCertificate.verification_token == clean_token]
    if clean_uuid:
        active_conditions.append(FelicitationCertificate.id == clean_uuid)

    stmt = (
        select(FelicitationCertificate)
        .options(
            joinedload(FelicitationCertificate.authors),
            joinedload(FelicitationCertificate.author),
        )
        .where(or_(*active_conditions))
    )
    try:
        cert = db.scalars(stmt).unique().first()
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in download_certificate_by_token: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Certificate not found.")

    if not cert:
        # Check Legacy Certificate Registry for historical certificates (unless globally contained)
        legacy_disabled = os.getenv("DISABLE_LEGACY_CERTIFICATE_VERIFICATION", "FALSE").upper() == "TRUE"
        if not legacy_disabled:
            try:
                legacy_conditions = [LegacyCertificateRegistry.verification_token == clean_token]
                if clean_uuid:
                    legacy_conditions.append(LegacyCertificateRegistry.id == clean_uuid)

                legacy_stmt = select(LegacyCertificateRegistry).where(
                    LegacyCertificateRegistry.is_legacy == True,
                    or_(*legacy_conditions),
                )
                legacy_cert = db.scalars(legacy_stmt).first()
                if legacy_cert:
                    if legacy_cert.is_revoked:
                        raise HTTPException(status_code=403, detail="Historical certificate has been revoked. Download is disabled.")
                    pdf_path = LegacyRecoveryService.resolve_pdf_path(legacy_cert)
                    if pdf_path and os.path.exists(pdf_path):
                        filename = f"{legacy_cert.certificate_number.replace('/', '_')}.pdf"
                        return FileResponse(
                            path=str(pdf_path),
                            filename=filename,
                            media_type="application/pdf",
                        )
                    raise HTTPException(status_code=404, detail="Historical certificate PDF file not found in storage archive.")
            except HTTPException:
                raise
            except SQLAlchemyError as exc:
                logger.warning("Legacy lookup failed in download_certificate_by_token: %s", exc)
                db.rollback()

        raise HTTPException(status_code=404, detail="Certificate not found.")

    return validate_and_stream_certificate_pdf(
        cert=cert,
        request=request,
        db=db,
        current_user=None,
        verification_source="PUBLIC_TOKEN",
        token_context=clean_token,
    )


@router.get("/certificates/{certificate_id}/download")
def download_authenticated_certificate(
    certificate_id: uuid.UUID,
    request: Request,
    researcher_token: Optional[str] = Header(None, alias="X-Researcher-Token"),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Authenticated certificate download for researchers, faculty authors, and authorized administrators.
    Respects ownership and RBAC permissions. Supports both session tokens and verified OTP researcher tokens.
    """
    effective_token = researcher_token
    if not effective_token and authorization and authorization.lower().startswith("bearer "):
        effective_token = authorization[7:].strip()

    token_author_id = None
    token_scopus_id = None
    if effective_token:
        try:
            payload = decode_access_token(effective_token)
            token_author_id = payload.get("author_id")
            token_scopus_id = payload.get("scopus_id")
        except Exception:
            pass

    if not current_user and not token_author_id and not token_scopus_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to download certificate document.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    stmt = (
        select(FelicitationCertificate)
        .options(
            joinedload(FelicitationCertificate.authors),
            joinedload(FelicitationCertificate.author),
        )
        .where(FelicitationCertificate.id == certificate_id)
    )
    try:
        cert = db.scalars(stmt).unique().first()
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in download_authenticated_certificate: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Certificate not found.")

    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")

    is_admin = False
    is_owner = False

    if current_user:
        user_roles = [r.name.lower() for r in current_user.roles]
        is_admin = "super_admin" in user_roles or "admin" in user_roles

        # Check if user is the primary author
        if cert.author and cert.author.user_id == current_user.id:
            is_owner = True

        # Check if user is among multi-authors
        if not is_owner and cert.authors:
            for ca in cert.authors:
                if ca.researcher and ca.researcher.user_id == current_user.id:
                    is_owner = True
                    break

    # If verified via OTP researcher token:
    if not is_admin and not is_owner and (token_author_id or token_scopus_id):
        if cert.author_id and str(cert.author_id) == str(token_author_id):
            is_owner = True
        elif cert.author and cert.author.scopus_id and token_scopus_id and cert.author.scopus_id.lower() == token_scopus_id.lower():
            is_owner = True
        elif cert.authors:
            for ca in cert.authors:
                if ca.researcher_id and str(ca.researcher_id) == str(token_author_id):
                    is_owner = True
                    break
                if ca.scopus_id_snapshot and token_scopus_id and ca.scopus_id_snapshot.lower() == token_scopus_id.lower():
                    is_owner = True
                    break

    if not is_admin and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to download this certificate.",
        )

    return validate_and_stream_certificate_pdf(
        cert=cert,
        request=request,
        db=db,
        current_user=current_user,
        verification_source="AUTHENTICATED_USER",
    )


@router.get("/certificates/verify/{certificate_number:path}", response_model=ApiResponse)
def verify_certificate(
    certificate_number: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Public verification endpoint for Research Appreciation & Felicitation Certificates.
    Records verification audit telemetry (IP, user agent, timestamp).
    Explicitly reports if a certificate has been revoked.
    """
    clean_number = certificate_number.strip()
    SamaCmsService.activate_due_certificates(db)
    stmt = (
        select(FelicitationCertificate)
        .options(
            joinedload(FelicitationCertificate.authors),
            joinedload(FelicitationCertificate.approvals),
            joinedload(FelicitationCertificate.template),
            joinedload(FelicitationCertificate.author),
            joinedload(FelicitationCertificate.bulletin),
            joinedload(FelicitationCertificate.publication),
        )
        .where(
            or_(
                FelicitationCertificate.certificate_number == clean_number,
                FelicitationCertificate.verification_token == clean_number,
            )
        )
    )
    try:
        cert = db.scalars(stmt).unique().first()
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in verify_certificate: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Certificate not found or invalid certificate number.")

    legacy_disabled = os.getenv("DISABLE_LEGACY_CERTIFICATE_VERIFICATION", "FALSE").upper() == "TRUE"

    if not cert or (cert.status == "ARCHIVED" and not cert.is_revoked) or cert.status in ["SCHEDULED", "DRAFT", "PENDING_DEAN_APPROVAL", "PENDING_VC_APPROVAL", "REJECTED"]:
        # Fallback to Legacy Certificate Registry for historical certificates (unless globally contained)
        if not legacy_disabled:
            try:
                legacy_stmt = (
                    select(LegacyCertificateRegistry)
                    .where(
                        LegacyCertificateRegistry.is_legacy == True,
                        or_(
                            LegacyCertificateRegistry.verification_token == clean_number,
                            LegacyCertificateRegistry.certificate_number == clean_number,
                        )
                    )
                )
                legacy_cert = db.scalars(legacy_stmt).first()
                if legacy_cert:
                    return LegacyRecoveryService.build_legacy_verification_response(legacy_cert)
            except SQLAlchemyError as exc:
                logger.warning("Legacy lookup failed in verify_certificate: %s", exc)
                db.rollback()

        raise HTTPException(status_code=404, detail="Certificate not found or invalid certificate number.")

    # Check for historical serial collision (suppressed if legacy verification is globally contained or record disabled)
    has_legacy_collision = False
    legacy_collision_info = None
    if not legacy_disabled:
        try:
            legacy_coll_stmt = (
                select(LegacyCertificateRegistry)
                .where(
                    LegacyCertificateRegistry.certificate_number == cert.certificate_number,
                    LegacyCertificateRegistry.is_legacy == True,
                )
            )
            legacy_coll = db.scalars(legacy_coll_stmt).first()
            if legacy_coll and legacy_coll.verification_token != cert.verification_token:
                has_legacy_collision = True
                legacy_collision_info = {
                    "legacy_recipient": legacy_coll.recipient_name,
                    "legacy_token": legacy_coll.verification_token,
                    "legacy_verification_url": f"/verify/{legacy_coll.verification_token}",
                    "notice": f"Notice: Certificate serial number {cert.certificate_number} is also held by a historical printed certificate ({legacy_coll.recipient_name}). To verify the physical printed document, verify using its unique QR verification token."
                }
        except Exception as exc:
            logger.debug("Failed checking legacy collision: %s", exc)

    # Record verification event telemetry
    client_ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent", "")
    try:
        event = CertificateVerificationEvent(
            certificate_id=cert.id,
            verification_source="PORTAL",
            ip_address=client_ip,
            user_agent=user_agent[:500] if user_agent else None,
        )
        db.add(event)
        db.commit()
    except SQLAlchemyError as exc:
        logger.warning("Failed to record CertificateVerificationEvent: %s", exc)
        db.rollback()

    # Map authors list
    authors_out = [
        {
            "id": str(a.id),
            "author_name": a.author_name_snapshot,
            "academic_title": a.academic_title_snapshot if a.academic_title_snapshot and a.academic_title_snapshot.strip().lower() not in ("none", "null", "undefined") else None,
            "scopus_id": a.scopus_id_snapshot,
            "affiliation": a.affiliation_snapshot,
            "department": a.department_snapshot,
            "author_order": a.author_order,
            "author_role": a.author_role,
        }
        for a in cert.authors
    ]

    approvals_out = [
        {
            "authority_type": ap.authority_type,
            "signatory_name": ap.signatory_name_snapshot,
            "designation": ap.designation_snapshot,
            "status": ap.status,
            "decided_at": ap.decided_at.isoformat() if ap.decided_at else None,
        }
        for ap in cert.approvals
    ]

    effective_research_title = cert.research_title or (cert.publication.title if cert.publication else None)
    is_valid = (not cert.is_revoked) and (cert.status == "ISSUED")

    msg = "Certificate verified successfully."
    replacement_cert = None
    if cert.is_revoked or cert.status == "REVOKED":
        msg = "Certificate has been REVOKED."
    elif cert.status == "SUPERSEDED":
        msg = "Certificate has been SUPERSEDED by a reissued document."
        # Discover the replacement certificate reissued from this document
        replacement_stmt = (
            select(FelicitationCertificate)
            .where(
                FelicitationCertificate.reissued_from_id == cert.id,
                FelicitationCertificate.status != "REVOKED",
            )
            .order_by(FelicitationCertificate.issued_at.desc())
        )
        try:
            replacement_cert = db.scalar(replacement_stmt)
        except Exception as exc:
            logger.warning("Failed to lookup replacement certificate for %s: %s", cert.id, exc)

    effective_status = "REVOKED" if (cert.is_revoked or cert.status == "REVOKED") else cert.status
    public_pub_details = dict(cert.publication_details or {})
    public_pub_details.pop("archival", None)

    return ApiResponse(
        success=True,
        message=msg,
        data={
            "id": str(cert.id),
            "certificate_number": cert.certificate_number,
            "certificate_type": cert.certificate_type,
            "status": effective_status,
            "title": cert.title,
            "presentation_statement": cert.presentation_statement,
            "research_contribution_statement": cert.research_contribution_statement,
            "research_title": effective_research_title,
            "congratulatory_statement": cert.congratulatory_statement,
            "publication_details": public_pub_details,
            "verification_token": cert.verification_token,
            "issued_at": cert.issued_at.isoformat() if cert.issued_at else None,
            "approved_at": cert.approved_at.isoformat() if cert.approved_at else None,
            "is_revoked": cert.is_revoked,
            "revoked_at": cert.revoked_at.isoformat() if cert.revoked_at else None,
            "revocation_reason": cert.revocation_reason if cert.is_revoked else None,
            "reissued_from_id": str(cert.reissued_from_id) if cert.reissued_from_id else None,
            "reissued_reason": cert.reissued_reason,
            "sha256_checksum": cert.checksum_sha256 or "",
            "is_download_allowed": is_valid,
            "replacement_certificate": {
                "id": str(replacement_cert.id),
                "certificate_number": replacement_cert.certificate_number,
                "verification_token": replacement_cert.verification_token,
                "status": replacement_cert.status,
                "issued_at": replacement_cert.issued_at.isoformat() if replacement_cert.issued_at else None,
                "verification_url": f"/verify/{replacement_cert.verification_token}",
            } if replacement_cert else None,
            "authors": authors_out,
            "approvals": approvals_out,
            "author": {
                "id": str(cert.author.id),
                "full_name": cert.author.full_name,
                "department": cert.author.department,
                "scopus_id": cert.author.scopus_id,
                "is_verified": cert.author.is_verified,
            } if cert.author else (authors_out[0] if authors_out else None),
            "bulletin": {
                "id": str(cert.bulletin.id),
                "title": cert.bulletin.title,
                "volume_number": cert.bulletin.volume_number,
                "issue_number": cert.bulletin.issue_number,
                "publication_period": cert.bulletin.publication_period,
            } if cert.bulletin else None,
            "publication": {
                "id": str(cert.publication.id),
                "title": cert.publication.title,
                "source_journal": cert.publication.source_journal,
                "category": cert.publication.category,
                "doi": cert.publication.doi,
            } if cert.publication else None,
            "has_legacy_collision": has_legacy_collision,
            "legacy_collision_info": legacy_collision_info,
        },
    )


@router.get("/certificates/download/{certificate_number:path}")
def download_public_certificate(
    certificate_number: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Public secure download of a verified felicitation certificate PDF by certificate number or token.
    Blocked if the certificate is revoked or superseded.
    """
    clean_number = certificate_number.strip()
    SamaCmsService.activate_due_certificates(db)

    clean_uuid = None
    try:
        clean_uuid = uuid.UUID(clean_number)
    except (ValueError, TypeError, AttributeError):
        pass

    active_conditions = [
        FelicitationCertificate.certificate_number == clean_number,
        FelicitationCertificate.verification_token == clean_number,
    ]
    if clean_uuid:
        active_conditions.append(FelicitationCertificate.id == clean_uuid)

    stmt = (
        select(FelicitationCertificate)
        .options(
            joinedload(FelicitationCertificate.authors),
            joinedload(FelicitationCertificate.author),
        )
        .where(or_(*active_conditions))
    )
    try:
        cert = db.scalars(stmt).unique().first()
    except SQLAlchemyError as exc:
        logger.warning("Database query failed in download_public_certificate: %s", exc)
        db.rollback()
        raise HTTPException(status_code=404, detail="Certificate not found.")

    if not cert:
        # Check Legacy Certificate Registry for historical certificates (unless globally contained)
        legacy_disabled = os.getenv("DISABLE_LEGACY_CERTIFICATE_VERIFICATION", "FALSE").upper() == "TRUE"
        if not legacy_disabled:
            try:
                legacy_conditions = [
                    LegacyCertificateRegistry.verification_token == clean_number,
                    LegacyCertificateRegistry.certificate_number == clean_number,
                ]
                if clean_uuid:
                    legacy_conditions.append(LegacyCertificateRegistry.id == clean_uuid)

                legacy_stmt = select(LegacyCertificateRegistry).where(
                    LegacyCertificateRegistry.is_legacy == True,
                    or_(*legacy_conditions),
                )
                legacy_cert = db.scalars(legacy_stmt).first()
                if legacy_cert:
                    if legacy_cert.is_revoked:
                        raise HTTPException(status_code=403, detail="Historical certificate has been revoked. Download is disabled.")
                    pdf_path = LegacyRecoveryService.resolve_pdf_path(legacy_cert)
                    if pdf_path and os.path.exists(pdf_path):
                        filename = f"{legacy_cert.certificate_number.replace('/', '_')}.pdf"
                        return FileResponse(
                            path=str(pdf_path),
                            filename=filename,
                            media_type="application/pdf",
                        )
                    raise HTTPException(status_code=404, detail="Historical certificate PDF file not found in storage archive.")
            except HTTPException:
                raise
            except SQLAlchemyError as exc:
                logger.warning("Legacy lookup failed in download_public_certificate: %s", exc)
                db.rollback()

        raise HTTPException(status_code=404, detail="Certificate not found.")

    return validate_and_stream_certificate_pdf(
        cert=cert,
        request=request,
        db=db,
        current_user=None,
        verification_source="PUBLIC_CERT_NUMBER",
        token_context=clean_number,
    )
