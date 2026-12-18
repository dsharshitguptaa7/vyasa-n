"""
FastAPI router for ANVESHAN (`/api/modules/anveshan/*`).

First operational pillar under Rig Veda (Research & Knowledge Creation):
- Supervisor Directory
- Research Centre Directory

Reuses existing canonical database models (`sama_phd_research_centres`, `sama_phd_supervisors`),
services (`PhdRegistryService`), and RBAC guards (`require_phd_all_actors`, `require_phd_manager`)
without duplicating tables, records, or access-control logic.
"""
from datetime import datetime, timezone
import math
from typing import List, Optional
import uuid

from fastapi import APIRouter, Cookie, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_optional_current_user, require_applicant_user
from app.core.config import settings
from app.models.user import User
from app.modules.anveshan.schemas import (
    AnveshanResearchCentreDetailOut,
    AnveshanResearchCentreOut,
    AnveshanSupervisorDetailOut,
    AnveshanSupervisorOut,
    AssignScholarSupervisorRequest,
    EndScholarSupervisionRequest,
    ResearcherProfileFullOut,
    ResearcherRepositoryAnalyticsOut,
    ResearchScholarCreateRequest,
    ResearchScholarDetailOut,
    ResearchScholarPaginatedOut,
    ResearchScholarUpdateRequest,
    SuperannuationOverrideRequest,
    UnifiedResearcherPaginatedOut,
)
from app.modules.anveshan.bulk_import_schemas import (
    BulkImportBatchDetailOut,
    BulkImportBatchListOut,
    BulkImportConfirmRequest,
    BulkImportExecutionOut,
    BulkImportPreviewOut,
)
from app.modules.anveshan.services.bulk_import import (
    AnveshanBulkImportService,
    generate_error_report_xlsx,
    generate_template_bytes,
)
from app.modules.anveshan.services.researcher_repository_service import AnveshanResearcherService
from app.modules.anveshan.scopus_schemas import (
    AnveshanScopusAnalyticsOut,
    ManagerScopusLinkRequest,
    ManagerScopusUnlinkRequest,
    ManagerScopusVerifyRequest,
    PublicResearcherProfileOut,
    PublicResearcherSummaryOut,
    ScholarScopusDetailOut,
    ScopusAuthorPreviewOut,
)
from app.modules.anveshan.public_schemas import (
    ManagerPublicSettingsOut,
    ManagerPublicSettingsUpdate,
    ManagerSupervisorGovernanceOut,
    PublicAnveshanRepositoryOut,
    PublicResearchCentreOut,
    PublicScholarCardOut,
    PublicScholarProfileOut,
    PublicSupervisorCardOut,
    PublicSupervisorProfileOut,
)
from app.modules.anveshan.dependencies import SupervisorActorContext, get_phd_supervisor
from app.modules.anveshan.document_models import (
    SupervisorDocumentKind,
    SupervisorDocumentReviewStatus,
)
from app.modules.anveshan.document_schemas import (
    ManagerDocumentReviewQueueItemOut,
    SupervisorCvCompletenessOut,
    SupervisorCvPublishGeneratedRequest,
    SupervisorCvVisibilityRequest,
    SupervisorDocumentApproveRequest,
    SupervisorDocumentOut,
    SupervisorDocumentReviewReasonRequest,
    SupervisorDocumentVersionOut,
    SupervisorPhotoVisibilityRequest,
)
from app.modules.anveshan.services.public_repository_service import AnveshanPublicRepositoryService
from app.modules.anveshan.services.scholar_service import AnveshanScholarService
from app.modules.anveshan.services.scholar_review_service import ScholarReviewService
from app.modules.sama_veda.phd.exceptions import PhdDomainError
from app.modules.anveshan.scholar_review_schemas import (
    ConnectionRequestCreateIn,
    ConnectionRequestDecisionIn,
    EligibleReviewScholarOut,
    PublicScholarReviewOut,
    PublicSupervisorConnectionStatusOut,
    ReviewConsentActionIn,
    ScholarConsentRequestOut,
    SupervisorConnectionRequestOut,
    SupervisorScholarReviewCreateIn,
    SupervisorScholarReviewOut,
    SupervisorScholarReviewUpdateIn,
)
from app.modules.anveshan.services.scopus_client import ElsevierScopusClient
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.anveshan.services.supervisor_access_service import SupervisorAccessService
from app.modules.anveshan.profile_key_schemas import (
    PublicProfileDirectUpdateRequest,
    PublicProfileEditStateOut,
    PublicProfileVerifyOut,
    PublicProfileVerifyRequest,
    SupervisorProfileKeyIssuedOut,
    SupervisorProfileKeyStatusOut,
)
from app.modules.anveshan.services.supervisor_profile_key_service import (
    EDIT_SESSION_COOKIE_NAME,
    ProfileVerificationRateLimitError,
    ProfileVerificationUnauthorizedError,
    SupervisorProfileKeyService,
)
from app.modules.anveshan.profile_extended_models import (
    AnveshanSupervisorAward,
    AnveshanSupervisorConsultancy,
    AnveshanSupervisorCopyright,
    AnveshanSupervisorFellowship,
    AnveshanSupervisorHistoricalScholar,
    AnveshanSupervisorMembership,
    AnveshanSupervisorPatent,
    AnveshanSupervisorProject,
    AnveshanSupervisorTalk,
)
from app.modules.anveshan.profile_extended_schemas import (
    EditorAchievementsUpdate,
    EditorBasicProfileUpdate,
    EditorCanonicalScholarSearchItemOut,
    EditorIdentifiersUpdate,
    EditorResearchAreasUpdate,
    GoogleScholarFetchPreviewOut,
    GoogleScholarFetchRequest,
    GoogleScholarMetricsOut,
    GoogleScholarSaveMetricsRequest,
    SupervisorAwardIn,
    SupervisorConsultancyIn,
    SupervisorCopyrightIn,
    SupervisorFellowshipIn,
    SupervisorFullEditorWorkspaceOut,
    SupervisorHistoricalScholarIn,
    SupervisorMembershipIn,
    SupervisorPatentIn,
    SupervisorProjectIn,
    SupervisorPublicationIn,
    SupervisorScholarCompletionUpdateIn,
    SupervisorScholarLinkIn,
    SupervisorTalkIn,
)
from app.modules.anveshan.services.supervisor_cv_generator import (
    SupervisorCvGeneratorService,
)
from app.modules.anveshan.services.google_scholar_service import (
    GoogleScholarMetricsService,
)
from app.modules.anveshan.services.supervisor_profile_extended_service import (
    SupervisorProfileExtendedService,
)
from app.modules.anveshan.services.supervisor_document_service import (
    PDF_MAX_BYTES,
    PHOTO_MAX_BYTES,
    SupervisorDocumentService,
    read_bounded_upload,
    validate_pdf_structure,
)
from app.modules.anveshan.supervisor_access_schemas import (
    SupervisorAccessActionReasonRequest,
    SupervisorAccessEnableRequest,
    SupervisorAccessStatusOut,
    SupervisorCredentialIssuanceOut,
    SupervisorSelfAccessStatusOut,
    SupervisorSelfProfileOut,
)
from app.modules.sama_veda.phd.dependencies import (
    PhdActorContext,
    get_request_audit_meta,
    require_phd_all_actors,
    require_phd_manager,
)
from app.modules.sama_veda.phd.schemas.common import PhdPaginatedResponse, PhdRoutingSubjectOut
from app.modules.sama_veda.phd.schemas.registry import (
    PhdResearchCentreCreate,
    PhdResearchCentreOut,
    PhdResearchCentreDeleteOut,
    PhdResearchCentreStatusUpdate,
    PhdResearchCentreUpdate,
    PhdSupervisorCreate,
    PhdSupervisorOut,
    PhdSupervisorUpdate,
)
from app.modules.sama_veda.phd.services.candidate_service import PhdRegistryService
from app.modules.sama_veda.phd.services.routing_adapter import PhdRoutingAdapter
from app.schemas.response import ApiResponse

router = APIRouter(
    prefix="/modules/anveshan",
    tags=["Rig Veda: SHODHSETU — Research & Knowledge Creation"],
)


def _paginated_envelope(items: list, total: int, page: int, page_size: int) -> PhdPaginatedResponse:
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0
    return PhdPaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/status", response_model=ApiResponse)
def get_anveshan_status():
    """Architectural status endpoint for ANVESHAN (Research & Knowledge Creation)."""
    return ApiResponse(
        success=True,
        message="SHODHSETU (Research & Knowledge Creation) pillar active.",
        data={
            "module_key": "anveshan",
            "veda_domain": "Research & Knowledge Creation",
            "status": "active",
            "sections": ["supervisors", "research-centres", "research-scholars"],
        },
    )


@router.get("/routing/subjects", response_model=ApiResponse[List[PhdRoutingSubjectOut]])
def list_anveshan_subjects(
    active_only: bool = Query(True),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Lists canonical VYASA subjects for Supervisor Directory filtering and assignment."""
    items = [
        PhdRoutingSubjectOut.model_validate(s)
        for s in PhdRoutingAdapter.list_subjects_with_routing(db, active_only=active_only, actor=actor)
    ]
    return ApiResponse(
        success=True,
        message="Subjects retrieved successfully.",
        data=items,
    )


@router.get("/research-centres", response_model=ApiResponse[PhdPaginatedResponse[AnveshanResearchCentreOut]])
def list_anveshan_research_centres(
    active_only: bool = Query(True),
    search: Optional[str] = Query(None, max_length=120),
    centre_type: Optional[str] = Query(None, max_length=40),
    campus: Optional[str] = Query(None, max_length=120),
    without_supervisors_only: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Lists Research Centres in the central ANVESHAN Research Centre Directory with scholar metrics."""
    items, total = PhdRegistryService.list_research_centres(
        db,
        active_only=active_only,
        search=search,
        centre_type=centre_type,
        campus=campus,
        without_supervisors_only=without_supervisors_only,
        page=page,
        page_size=page_size,
    )
    out = AnveshanScholarService.enrich_research_centres(db, items)
    return ApiResponse(
        success=True,
        message="Research centres retrieved successfully.",
        data=_paginated_envelope(out, total, page, page_size),
    )


@router.get("/research-centres/{centre_id}", response_model=ApiResponse[AnveshanResearchCentreDetailOut])
def get_anveshan_research_centre_detail(
    centre_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves full Research Centre profile with linked supervisors, scholar counts, and scholars."""
    detail = AnveshanScholarService.get_enriched_research_centre_detail(db, centre_id)
    return ApiResponse(
        success=True,
        message="Research centre profile retrieved successfully.",
        data=detail,
    )


@router.post(
    "/research-centres",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdResearchCentreOut],
)
def create_anveshan_research_centre(
    payload: PhdResearchCentreCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Registers a new Research Centre in the central ANVESHAN directory (Manager only)."""
    rc = PhdRegistryService.create_research_centre(db, payload, actor, get_request_audit_meta(request))
    return ApiResponse(
        success=True,
        message="Research centre registered successfully.",
        data=PhdRegistryService.serialize_research_centres(db, [rc])[0],
    )


@router.patch("/research-centres/{centre_id}", response_model=ApiResponse[PhdResearchCentreOut])
def update_anveshan_research_centre(
    centre_id: uuid.UUID,
    payload: PhdResearchCentreUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Updates an existing Research Centre in the central ANVESHAN directory (Manager only)."""
    rc = PhdRegistryService.update_research_centre(
        db, centre_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Research centre updated successfully.",
        data=PhdRegistryService.serialize_research_centres(db, [rc])[0],
    )


@router.patch("/research-centres/{centre_id}/status", response_model=ApiResponse[PhdResearchCentreOut])
def set_anveshan_research_centre_status(
    centre_id: uuid.UUID,
    payload: PhdResearchCentreStatusUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Activates or deactivates a Research Centre in the central ANVESHAN directory (Manager only)."""
    rc = PhdRegistryService.set_research_centre_status(
        db, centre_id, payload.is_active, actor, get_request_audit_meta(request)
    )
    action_label = "activated" if rc.is_active else "deactivated"
    return ApiResponse(
        success=True,
        message=f"Research centre {action_label} successfully.",
        data=PhdRegistryService.serialize_research_centres(db, [rc])[0],
    )


@router.delete("/research-centres/{centre_id}", response_model=ApiResponse[PhdResearchCentreDeleteOut])
def delete_anveshan_research_centre(
    centre_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Permanently deletes an unreferenced Research Centre (Manager only)."""
    result = PhdRegistryService.delete_research_centre(
        db, centre_id, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message=result["message"],
        data=PhdResearchCentreDeleteOut(**result),
    )


@router.get("/supervisors", response_model=ApiResponse[PhdPaginatedResponse[AnveshanSupervisorOut]])
def list_anveshan_supervisors(
    active_only: bool = Query(True),
    include_faculty_researchers: bool = Query(False),
    subject_id: Optional[uuid.UUID] = Query(None),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    campus: Optional[str] = Query(None, max_length=120),
    search: Optional[str] = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Lists Ph.D. Supervisors in the central ANVESHAN Supervisor Directory with scholar counts."""
    items, total = PhdRegistryService.list_supervisors(
        db,
        active_only=active_only,
        faculty_category="ALL" if include_faculty_researchers else "SUPERVISOR",
        subject_id=subject_id,
        research_centre_id=research_centre_id,
        campus=campus,
        search=search,
        page=page,
        page_size=page_size,
    )
    out = AnveshanScholarService.enrich_supervisors(db, items)
    return ApiResponse(
        success=True,
        message="Supervisors retrieved successfully.",
        data=_paginated_envelope(out, total, page, page_size),
    )


@router.get("/supervisors/{supervisor_id}", response_model=ApiResponse[AnveshanSupervisorDetailOut])
def get_anveshan_supervisor_detail(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves full Supervisor profile with current, previous, and completed scholars."""
    detail = AnveshanScholarService.get_enriched_supervisor_detail(db, supervisor_id)
    return ApiResponse(
        success=True,
        message="Supervisor profile retrieved successfully.",
        data=detail,
    )


@router.post(
    "/supervisors",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdSupervisorOut],
)
def create_anveshan_supervisor(
    payload: PhdSupervisorCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Registers a new Supervisor in the central ANVESHAN directory (Manager only)."""
    sup = PhdRegistryService.create_supervisor(db, payload, actor, get_request_audit_meta(request))
    return ApiResponse(
        success=True,
        message="Supervisor registered successfully.",
        data=PhdRegistryService.serialize_supervisors(db, [sup])[0],
    )


@router.patch("/supervisors/{supervisor_id}", response_model=ApiResponse[PhdSupervisorOut])
def update_anveshan_supervisor(
    supervisor_id: uuid.UUID,
    payload: PhdSupervisorUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Updates an existing Supervisor in the central ANVESHAN directory (Manager only)."""
    sup = PhdRegistryService.update_supervisor(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor updated successfully.",
        data=PhdRegistryService.serialize_supervisors(db, [sup])[0],
    )


# ---------------------------------------------------------------------------
# Research Scholars Directory Endpoints (Unified Applicant & Ph.D. Scholars)
# ---------------------------------------------------------------------------


@router.get("/scholars", response_model=ApiResponse[ResearchScholarPaginatedOut])
def list_anveshan_research_scholars(
    search: Optional[str] = Query(
        None,
        max_length=150,
        description="Search by scholar name, registration number, roll number, email, contact, supervisor, or research area",
    ),
    subject_id: Optional[uuid.UUID] = Query(None),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    campus: Optional[str] = Query(None, max_length=150),
    supervisor_id: Optional[uuid.UUID] = Query(None),
    research_status: Optional[str] = Query(None, max_length=40),
    registration_year: Optional[int] = Query(None, ge=1950, le=2100),
    include_incomplete: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """
    Lists unified Research Scholars in ANVESHAN for authorized institutional authorities.
    Integrates portal scholar profiles with Ph.D. Process Tracking, Supervisors, and Research Centres.
    """
    payload = AnveshanScholarService.list_scholars(
        db,
        search=search,
        subject_id=subject_id,
        research_centre_id=research_centre_id,
        campus=campus,
        supervisor_id=supervisor_id,
        research_status=research_status,
        registration_year=registration_year,
        include_incomplete=include_incomplete,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Research scholars directory retrieved successfully.",
        data=ResearchScholarPaginatedOut(**payload),
    )


@router.get("/scholars/{scholar_id}", response_model=ApiResponse[ResearchScholarDetailOut])
def get_anveshan_research_scholar_detail(
    scholar_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves full Research Scholar academic profile and supervision history."""
    detail = AnveshanScholarService.get_scholar_detail(db, scholar_id)
    return ApiResponse(
        success=True,
        message="Research scholar profile retrieved successfully.",
        data=detail,
    )


@router.post(
    "/scholars",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[ResearchScholarDetailOut],
)
def create_anveshan_research_scholar(
    payload: ResearchScholarCreateRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manually registers a Research Scholar without merging into any Faculty identity (Manager only)."""
    detail = AnveshanScholarService.create_scholar(
        db, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Research scholar registered successfully.",
        data=detail,
    )


@router.patch("/scholars/{scholar_id}", response_model=ApiResponse[ResearchScholarDetailOut])
def update_anveshan_research_scholar(
    scholar_id: uuid.UUID,
    payload: ResearchScholarUpdateRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Updates Research Scholar academic details and status (ANVESHAN Manager only)."""
    detail = AnveshanScholarService.update_scholar(
        db, scholar_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Research scholar details updated successfully.",
        data=detail,
    )


@router.post("/scholars/{scholar_id}/assign-supervisor", response_model=ApiResponse[ResearchScholarDetailOut])
def assign_anveshan_scholar_supervisor(
    scholar_id: uuid.UUID,
    payload: AssignScholarSupervisorRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """
    Assigns or reassigns a Research Supervisor while preserving full historical
    supervision records (ANVESHAN Manager only).
    """
    detail = AnveshanScholarService.assign_supervisor(
        db, scholar_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Research supervisor assignment updated successfully.",
        data=detail,
    )


@router.post("/scholars/{scholar_id}/end-supervision", response_model=ApiResponse[ResearchScholarDetailOut])
def end_anveshan_scholar_supervision(
    scholar_id: uuid.UUID,
    payload: EndScholarSupervisionRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """
    Ends active supervision while preserving full history and recalculating
    the Supervisor / Faculty Researcher category automatically (Manager only).
    """
    detail = AnveshanScholarService.end_supervision(
        db, scholar_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervision ended and historical record preserved.",
        data=detail,
    )


# ---------------------------------------------------------------------------
# Centralized Researcher Repository & Superannuation Governance Endpoints
# ---------------------------------------------------------------------------


@router.get("/researchers", response_model=ApiResponse[UnifiedResearcherPaginatedOut])
def list_anveshan_researchers(
    category: Optional[str] = Query(None, description="ALL, SCHOLAR, SUPERVISOR, or FACULTY_RESEARCHER"),
    search: Optional[str] = Query(None, max_length=150),
    department: Optional[str] = Query(None, max_length=150),
    designation: Optional[str] = Query(None, max_length=120),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    research_area: Optional[str] = Query(None, max_length=200),
    scopus_status: Optional[str] = Query(None, max_length=40),
    visibility: Optional[str] = Query(None, max_length=32),
    active_only: Optional[bool] = Query(None),
    include_incomplete: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Unified searchable Researcher Repository across Scholars, Supervisors, and Faculty Researchers."""
    result = AnveshanResearcherService.list_researchers(
        db,
        category=category,
        search=search,
        department=department,
        designation=designation,
        research_centre_id=research_centre_id,
        research_area=research_area,
        scopus_status=scopus_status,
        visibility=visibility,
        active_only=active_only,
        include_incomplete=include_incomplete,
        include_governance_metadata=actor.is_manager,
        page=page,
        page_size=page_size,
    )
    return ApiResponse(
        success=True,
        message="Researcher repository retrieved successfully.",
        data=UnifiedResearcherPaginatedOut(**result),
    )


@router.get("/researchers/analytics", response_model=ApiResponse[ResearcherRepositoryAnalyticsOut])
def get_anveshan_researcher_analytics(
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Repository analytics with category counts and deduplicated publications/citations."""
    analytics = AnveshanResearcherService.get_repository_analytics(db)
    return ApiResponse(
        success=True,
        message="Researcher repository analytics retrieved successfully.",
        data=analytics,
    )


@router.get(
    "/researchers/{category}/{entity_id}",
    response_model=ApiResponse[ResearcherProfileFullOut],
)
def get_anveshan_researcher_profile(
    category: str,
    entity_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Full 9-section institutional Researcher Profile across all three categories."""
    profile = AnveshanResearcherService.get_researcher_full_profile(
        db, category=category, entity_id=entity_id
    )
    return ApiResponse(
        success=True,
        message="Researcher full profile retrieved successfully.",
        data=profile,
    )


@router.post(
    "/researchers/faculty",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdSupervisorOut],
)
def create_anveshan_faculty_researcher(
    payload: PhdSupervisorCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Registers a Supervisor or Faculty Researcher in the centralized repository (Manager only)."""
    sup = PhdRegistryService.create_supervisor(db, payload, actor, get_request_audit_meta(request))
    return ApiResponse(
        success=True,
        message="Faculty researcher registered successfully.",
        data=PhdRegistryService.serialize_supervisors(db, [sup])[0],
    )


@router.post(
    "/researchers/faculty/{supervisor_id}/superannuation-override",
    response_model=ApiResponse[ResearcherProfileFullOut],
)
def override_anveshan_faculty_superannuation(
    supervisor_id: uuid.UUID,
    payload: SuperannuationOverrideRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Applies a Manager superannuation date override with mandatory reason and audit history."""
    profile = AnveshanResearcherService.override_faculty_superannuation(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Superannuation override saved with audit trail.",
        data=profile,
    )


@router.post(
    "/researchers/faculty/{supervisor_id}/superannuation-clear-override",
    response_model=ApiResponse[ResearcherProfileFullOut],
)
def clear_anveshan_faculty_superannuation_override(
    supervisor_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Clears a manual superannuation override and restores the 62-year DOB calculation."""
    profile = AnveshanResearcherService.clear_faculty_superannuation_override(
        db, supervisor_id, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Manual superannuation override cleared.",
        data=profile,
    )


# ---------------------------------------------------------------------------
# ANVESHAN Scopus Integration & Analytics Endpoints (Authorized Internal)
# ---------------------------------------------------------------------------


@router.get("/scopus/lookup", response_model=ApiResponse[ScopusAuthorPreviewOut])
def lookup_anveshan_scopus_author(
    scopus_author_id: str = Query(..., min_length=8, max_length=20),
    scholar_id: Optional[uuid.UUID] = Query(None),
    supervisor_id: Optional[uuid.UUID] = Query(None),
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Validates and previews a Scopus Author profile + conflict/mismatch checks (Manager only)."""
    preview = AnveshanScopusService.lookup_author_preview(
        db, scopus_author_id, scholar_id=scholar_id, supervisor_id=supervisor_id
    )
    return ApiResponse(
        success=True,
        message="Scopus author lookup completed.",
        data=preview,
    )


@router.get("/scholars/{scholar_id}/scopus", response_model=ApiResponse[ScholarScopusDetailOut])
def get_anveshan_scholar_scopus_detail(
    scholar_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves stored Scopus link, publications, yearly trends, snapshots, and sync history."""
    detail = AnveshanScopusService.get_scholar_scopus_detail(db, scholar_id)
    return ApiResponse(
        success=True,
        message="Scholar Scopus profile retrieved successfully.",
        data=detail,
    )


@router.post("/scholars/{scholar_id}/scopus/link", response_model=ApiResponse[ScholarScopusDetailOut])
def link_anveshan_scholar_scopus_id(
    scholar_id: uuid.UUID,
    payload: ManagerScopusLinkRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Links, verifies, or reassigns a Scopus Author ID for a Research Scholar (Manager only)."""
    detail = AnveshanScopusService.manager_link_or_reassign_scopus_id(
        db, scholar_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Scopus Author ID updated successfully.",
        data=detail,
    )


@router.post("/scholars/{scholar_id}/scopus/verify", response_model=ApiResponse[ScholarScopusDetailOut])
def verify_anveshan_scholar_scopus_id(
    scholar_id: uuid.UUID,
    payload: ManagerScopusVerifyRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Approves or rejects a pending/candidate-submitted Scopus Author ID (Manager only)."""
    detail = AnveshanScopusService.manager_verify_pending(
        db, scholar_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Scopus Author ID verification decision recorded.",
        data=detail,
    )


@router.post("/scholars/{scholar_id}/scopus/unlink", response_model=ApiResponse[ScholarScopusDetailOut])
def unlink_anveshan_scholar_scopus_id(
    scholar_id: uuid.UUID,
    payload: ManagerScopusUnlinkRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Unlinks a Scopus Author ID while preserving historical link and sync logs (Manager only)."""
    detail = AnveshanScopusService.manager_unlink_scopus_id(
        db, scholar_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Scopus Author ID unlinked successfully.",
        data=detail,
    )


@router.post("/scholars/{scholar_id}/scopus/sync", response_model=ApiResponse[ScholarScopusDetailOut])
def manual_refresh_anveshan_scholar_scopus(
    scholar_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Rate-limited manual Scopus synchronization for a verified scholar (Manager only)."""
    detail = AnveshanScopusService.manual_refresh_scholar(
        db, scholar_id, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Scopus synchronization completed.",
        data=detail,
    )


@router.get("/supervisors/{supervisor_id}/scopus", response_model=ApiResponse[ScholarScopusDetailOut])
def get_anveshan_supervisor_scopus_detail(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves stored Scopus link, publications, yearly trends, snapshots, and sync history for a Supervisor."""
    detail = AnveshanScopusService.get_supervisor_scopus_detail(db, supervisor_id)
    return ApiResponse(
        success=True,
        message="Supervisor Scopus profile retrieved successfully.",
        data=detail,
    )


@router.post("/supervisors/{supervisor_id}/scopus/link", response_model=ApiResponse[ScholarScopusDetailOut])
def link_anveshan_supervisor_scopus_id(
    supervisor_id: uuid.UUID,
    payload: ManagerScopusLinkRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Links, verifies, or reassigns a Scopus Author ID for a Supervisor (Manager only)."""
    detail = AnveshanScopusService.manager_link_supervisor_scopus_id(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor Scopus Author ID updated successfully.",
        data=detail,
    )


@router.post("/supervisors/{supervisor_id}/scopus/verify", response_model=ApiResponse[ScholarScopusDetailOut])
def verify_anveshan_supervisor_scopus_id(
    supervisor_id: uuid.UUID,
    payload: ManagerScopusVerifyRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Approves or rejects a pending Scopus Author ID for a Supervisor (Manager only)."""
    detail = AnveshanScopusService.manager_verify_supervisor_pending(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor Scopus Author ID verification decision recorded.",
        data=detail,
    )


@router.post("/supervisors/{supervisor_id}/scopus/unlink", response_model=ApiResponse[ScholarScopusDetailOut])
def unlink_anveshan_supervisor_scopus_id(
    supervisor_id: uuid.UUID,
    payload: ManagerScopusUnlinkRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Unlinks a Supervisor Scopus Author ID while preserving historical link and sync logs (Manager only)."""
    detail = AnveshanScopusService.manager_unlink_supervisor_scopus_id(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor Scopus Author ID unlinked successfully.",
        data=detail,
    )


@router.post("/supervisors/{supervisor_id}/scopus/sync", response_model=ApiResponse[ScholarScopusDetailOut])
def manual_refresh_anveshan_supervisor_scopus(
    supervisor_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Rate-limited manual Scopus synchronization for a verified Supervisor (Manager only)."""
    detail = AnveshanScopusService.manual_refresh_supervisor(
        db, supervisor_id, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor Scopus synchronization completed.",
        data=detail,
    )


@router.get("/scopus/analytics", response_model=ApiResponse[AnveshanScopusAnalyticsOut])
def get_anveshan_scopus_analytics(
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """University-wide, researcher-wise, supervisor-wise, and research-centre-wise Scopus analytics."""
    analytics = AnveshanScopusService.get_university_analytics(db)
    return ApiResponse(
        success=True,
        message="SHODHSETU Scopus research analytics retrieved successfully.",
        data=analytics,
    )


@router.get("/scopus/entitlements", response_model=ApiResponse)
def get_anveshan_scopus_entitlements(
    probe_author_id: Optional[str] = Query(None, min_length=8, max_length=20),
    actor: PhdActorContext = Depends(require_phd_manager),
):
    """Checks configured Elsevier credentials and probes endpoint/view entitlements (Manager only)."""
    result = ElsevierScopusClient().check_entitlements(probe_author_id=probe_author_id)
    return ApiResponse(
        success=True,
        message="Scopus API entitlement check completed.",
        data=result,
    )


@router.post("/scopus/sync-weekly", response_model=ApiResponse)
def trigger_anveshan_weekly_scopus_sync(
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Runs weekly scheduled Scopus refresh for all verified scholars currently due (Manager only)."""
    summary = AnveshanScopusService.run_due_weekly_syncs(db)
    return ApiResponse(
        success=True,
        message="Weekly Scopus synchronization sweep finished.",
        data=summary,
    )


# ---------------------------------------------------------------------------
# Public ANVESHAN Verified Researcher Profiles (Privacy-Safe, No Auth Required)
# ---------------------------------------------------------------------------


@router.get("/public/researchers", response_model=ApiResponse[List[PublicResearcherSummaryOut]])
def list_public_anveshan_researchers(
    search: Optional[str] = Query(None, max_length=120),
    subject: Optional[str] = Query(None, max_length=120),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Public directory of Manager-verified ANVESHAN research scholars with Scopus metrics.
    Strictly excludes personal contact details, DOB, roll numbers, and internal tracking data.
    """
    items = AnveshanScopusService.list_public_researchers(
        db,
        search=search,
        subject_name=subject,
        research_centre_id=research_centre_id,
    )
    return ApiResponse(
        success=True,
        message="Public SHODHSETU researcher profiles retrieved successfully.",
        data=items,
    )


@router.get("/public/researchers/{scholar_id}", response_model=ApiResponse[PublicResearcherProfileOut])
def get_public_anveshan_researcher_profile(
    scholar_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """Public verified ANVESHAN researcher profile with Scopus attribution and bibliographic list."""
    profile = AnveshanScopusService.get_public_researcher_profile(db, scholar_id)
    return ApiResponse(
        success=True,
        message="Public SHODHSETU researcher profile retrieved successfully.",
        data=profile,
    )


# ---------------------------------------------------------------------------
# ANVESHAN Public Visibility Manager Controls & Public Repository Directories
# ---------------------------------------------------------------------------


@router.get(
    "/supervisors/{supervisor_id}/public-governance",
    response_model=ApiResponse[ManagerSupervisorGovernanceOut],
)
def get_anveshan_supervisor_public_governance(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Retrieves section-wise public profile governance summary and live public preview (Manager only)."""
    gov = AnveshanPublicRepositoryService.get_manager_supervisor_governance(
        db, supervisor_id=supervisor_id, actor=actor
    )
    return ApiResponse(
        success=True,
        message="Supervisor public governance summary retrieved.",
        data=gov,
    )


@router.get(
    "/supervisors/{supervisor_id}/public-settings",
    response_model=ApiResponse[ManagerPublicSettingsOut],
)
def get_anveshan_supervisor_public_settings(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves Manager public visibility settings & approved showcase fields for a Supervisor."""
    settings_out = AnveshanPublicRepositoryService.get_manager_public_settings(
        db, target_type="SUPERVISOR", target_id=supervisor_id
    )
    return ApiResponse(
        success=True,
        message="Supervisor public visibility settings retrieved.",
        data=settings_out,
    )


@router.patch(
    "/supervisors/{supervisor_id}/public-settings",
    response_model=ApiResponse[ManagerPublicSettingsOut],
)
def update_anveshan_supervisor_public_settings(
    supervisor_id: uuid.UUID,
    payload: ManagerPublicSettingsUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Controls public visibility and approved public fields for a Supervisor (Manager only)."""
    settings_out = AnveshanPublicRepositoryService.update_manager_public_settings(
        db,
        target_type="SUPERVISOR",
        target_id=supervisor_id,
        payload=payload,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Supervisor public profile settings updated successfully.",
        data=settings_out,
    )


@router.get(
    "/scholars/{scholar_id}/public-settings",
    response_model=ApiResponse[ManagerPublicSettingsOut],
)
def get_anveshan_scholar_public_settings(
    scholar_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves Manager public visibility settings & approved showcase fields for a Research Scholar."""
    settings_out = AnveshanPublicRepositoryService.get_manager_public_settings(
        db, target_type="SCHOLAR", target_id=scholar_id
    )
    return ApiResponse(
        success=True,
        message="Scholar public visibility settings retrieved.",
        data=settings_out,
    )


@router.patch(
    "/scholars/{scholar_id}/public-settings",
    response_model=ApiResponse[ManagerPublicSettingsOut],
)
def update_anveshan_scholar_public_settings(
    scholar_id: uuid.UUID,
    payload: ManagerPublicSettingsUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Controls public visibility and approved public fields for a Research Scholar (Manager only)."""
    settings_out = AnveshanPublicRepositoryService.update_manager_public_settings(
        db,
        target_type="SCHOLAR",
        target_id=scholar_id,
        payload=payload,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Scholar public profile settings updated successfully.",
        data=settings_out,
    )


@router.get("/public/repository", response_model=ApiResponse[PublicAnveshanRepositoryOut])
def get_public_anveshan_repository(
    search: Optional[str] = Query(None, max_length=120),
    subject: Optional[str] = Query(None, max_length=120),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    campus: Optional[str] = Query(None, max_length=120),
    year: Optional[int] = Query(None, ge=1990, le=2100),
    scopus_verified_only: bool = Query(False),
    db: Session = Depends(get_db),
):
    """
    Public ANVESHAN Repository landing payload with overview, public supervisors, public scholars,
    active research centres, published publications, verified Scopus profiles, and highlights.
    """
    repo = AnveshanPublicRepositoryService.get_public_repository(
        db,
        search=search,
        subject=subject,
        research_centre_id=research_centre_id,
        campus=campus,
        year=year,
        scopus_verified_only=scopus_verified_only,
    )
    return ApiResponse(
        success=True,
        message="SHODHSETU Public Repository retrieved successfully.",
        data=repo,
    )


@router.get("/public/centres", response_model=ApiResponse[List[PublicResearchCentreOut]])
def list_public_anveshan_centres(db: Session = Depends(get_db)):
    """Public directory of active Research Centres."""
    centres = AnveshanPublicRepositoryService.list_public_centres(db)
    return ApiResponse(
        success=True,
        message="Public Research Centres retrieved successfully.",
        data=centres,
    )


@router.get("/public/supervisors", response_model=ApiResponse[List[PublicSupervisorCardOut]])
def list_public_anveshan_supervisors(
    search: Optional[str] = Query(None, max_length=120),
    subject: Optional[str] = Query(None, max_length=120),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    campus: Optional[str] = Query(None, max_length=120),
    scopus_verified_only: bool = Query(False),
    db: Session = Depends(get_db),
):
    """
    Public Supervisor Directory exposing only Manager-approved public supervisor profiles.
    Never exposes mobile numbers, personal email addresses, DOB, superannuation, or internal notes.
    """
    items = AnveshanPublicRepositoryService.list_public_supervisors(
        db,
        search=search,
        subject=subject,
        research_centre_id=research_centre_id,
        campus=campus,
        scopus_verified_only=scopus_verified_only,
    )
    return ApiResponse(
        success=True,
        message="Public Supervisor Directory retrieved successfully.",
        data=items,
    )


@router.get("/public/faculty-researchers", response_model=ApiResponse[List[PublicSupervisorCardOut]])
def list_public_anveshan_faculty_researchers(
    search: Optional[str] = Query(None, max_length=120),
    subject: Optional[str] = Query(None, max_length=120),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    campus: Optional[str] = Query(None, max_length=120),
    scopus_verified_only: bool = Query(False),
    db: Session = Depends(get_db),
):
    """Public Faculty Researchers Directory exposing only Manager-approved public profiles."""
    items = AnveshanPublicRepositoryService.list_public_faculty_researchers(
        db,
        search=search,
        subject=subject,
        research_centre_id=research_centre_id,
        campus=campus,
        scopus_verified_only=scopus_verified_only,
    )
    return ApiResponse(
        success=True,
        message="Public Faculty Researchers Directory retrieved successfully.",
        data=items,
    )


@router.get(
    "/public/faculty-researchers/{id_or_slug}",
    response_model=ApiResponse[PublicSupervisorProfileOut],
)
def get_public_anveshan_faculty_researcher_profile(
    id_or_slug: str,
    db: Session = Depends(get_db),
):
    """Public individual Faculty Researcher profile resolved by UUID or SEO-friendly slug."""
    profile = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, id_or_slug)
    return ApiResponse(
        success=True,
        message="Public faculty researcher profile retrieved successfully.",
        data=profile,
    )


@router.get(
    "/public/supervisors/{id_or_slug}",
    response_model=ApiResponse[PublicSupervisorProfileOut],
)
def get_public_anveshan_supervisor_profile(
    id_or_slug: str,
    db: Session = Depends(get_db),
):
    """Public individual Supervisor profile resolved by UUID or SEO-friendly slug."""
    profile = AnveshanPublicRepositoryService.get_public_supervisor_profile(db, id_or_slug)
    return ApiResponse(
        success=True,
        message="Public supervisor profile retrieved successfully.",
        data=profile,
    )


@router.get("/public/scholars", response_model=ApiResponse[List[PublicScholarCardOut]])
def list_public_anveshan_scholars(
    search: Optional[str] = Query(None, max_length=120),
    subject: Optional[str] = Query(None, max_length=120),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    research_status: Optional[str] = Query(None, max_length=40),
    year: Optional[int] = Query(None, ge=1990, le=2100),
    scopus_verified_only: bool = Query(False),
    db: Session = Depends(get_db),
):
    """
    Public Research Scholars Directory exposing only Manager-approved public scholar profiles.
    Strictly strips personal contact details, DOB, roll/registration numbers, and unverified Scopus IDs.
    """
    items = AnveshanPublicRepositoryService.list_public_scholars(
        db,
        search=search,
        subject=subject,
        research_centre_id=research_centre_id,
        research_status=research_status,
        year=year,
        scopus_verified_only=scopus_verified_only,
    )
    return ApiResponse(
        success=True,
        message="Public Research Scholars Directory retrieved successfully.",
        data=items,
    )


@router.get(
    "/public/scholars/{id_or_slug}",
    response_model=ApiResponse[PublicScholarProfileOut],
)
def get_public_anveshan_scholar_profile(
    id_or_slug: str,
    db: Session = Depends(get_db),
):
    """Public individual Research Scholar profile resolved by UUID or SEO-friendly slug."""
    profile = AnveshanPublicRepositoryService.get_public_scholar_profile(db, id_or_slug)
    return ApiResponse(
        success=True,
        message="Public research scholar profile retrieved successfully.",
        data=profile,
    )


# ---------------------------------------------------------------------------
# Phase 1: Supervisor Self-Service Account Activation & Scoped Portal APIs
# ---------------------------------------------------------------------------


@router.get(
    "/supervisors/{supervisor_id}/self-service",
    response_model=ApiResponse[SupervisorAccessStatusOut],
)
def get_supervisor_self_service_status(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Retrieves self-service account provisioning status and activity for a Supervisor."""
    data = SupervisorAccessService.get_access_status(db, supervisor_id)
    return ApiResponse(
        success=True,
        message="Supervisor self-service status retrieved successfully.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/self-service/enable",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorCredentialIssuanceOut],
)
def enable_supervisor_self_service_access(
    supervisor_id: uuid.UUID,
    payload: SupervisorAccessEnableRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only activation creating a scoped supervisor User and one-time credential."""
    data = SupervisorAccessService.enable_self_service_access(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor self-service access enabled. Share the one-time credential securely.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/self-service/reissue",
    response_model=ApiResponse[SupervisorCredentialIssuanceOut],
)
def reissue_supervisor_self_service_credential(
    supervisor_id: uuid.UUID,
    payload: SupervisorAccessActionReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only one-time credential reissue with immediate token_version revocation."""
    data = SupervisorAccessService.reissue_credential(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="New one-time activation credential issued and prior sessions revoked.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/self-service/suspend",
    response_model=ApiResponse[SupervisorAccessStatusOut],
)
def suspend_supervisor_self_service_access(
    supervisor_id: uuid.UUID,
    payload: SupervisorAccessActionReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only suspension of Supervisor self-service access with immediate session revocation."""
    data = SupervisorAccessService.suspend_access(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor self-service access suspended.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/self-service/restore",
    response_model=ApiResponse[SupervisorAccessStatusOut],
)
def restore_supervisor_self_service_access(
    supervisor_id: uuid.UUID,
    payload: SupervisorAccessActionReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only restoration of suspended Supervisor self-service access."""
    data = SupervisorAccessService.restore_access(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor self-service access restored.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/self-service/revoke",
    response_model=ApiResponse[SupervisorAccessStatusOut],
)
def revoke_supervisor_self_service_access(
    supervisor_id: uuid.UUID,
    payload: SupervisorAccessActionReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only permanent revocation of linked self-service User while preserving PhdSupervisor."""
    data = SupervisorAccessService.revoke_access(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor self-service access revoked; underlying faculty profile preserved.",
        data=data,
    )


@router.get(
    "/supervisor/me",
    response_model=ApiResponse[SupervisorSelfProfileOut],
)
def get_authenticated_supervisor_profile(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Authenticated Supervisor self-service profile resolved strictly via PhdSupervisor.user_id."""
    data = SupervisorAccessService.get_self_profile(db, sup_actor)
    return ApiResponse(
        success=True,
        message="Supervisor profile retrieved successfully.",
        data=data,
    )


@router.get(
    "/supervisor/me/access-status",
    response_model=ApiResponse[SupervisorSelfAccessStatusOut],
)
def get_authenticated_supervisor_access_status(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Authenticated Supervisor account and access status."""
    data = SupervisorAccessService.get_self_access_status(db, sup_actor)
    return ApiResponse(
        success=True,
        message="Supervisor access status retrieved successfully.",
        data=data,
    )


# ---------------------------------------------------------------------------
# Phase 2: Supervisor Photo, Academic CV & Academic Document Vault APIs
# ---------------------------------------------------------------------------


def _build_document_stream_response(
    content: bytes,
    mime_type: str,
    filename: str,
    *,
    attachment: bool,
    private_cache: bool,
) -> Response:
    safe_disp_name = filename.replace('"', "")
    disposition = f'attachment; filename="{safe_disp_name}"' if attachment else f'inline; filename="{safe_disp_name}"'
    headers = {
        "Content-Disposition": disposition,
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store" if private_cache else "no-store",
    }
    return Response(content=content, media_type=mime_type, headers=headers)


@router.post(
    "/supervisor/me/photo",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorDocumentOut],
)
async def upload_supervisor_profile_photo(
    request: Request,
    file: UploadFile = File(...),
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Supervisor uploads or replaces their profile photograph (JPEG/PNG/WebP <= 5 MB, Pillow EXIF-stripped)."""
    raw = await read_bounded_upload(file, PHOTO_MAX_BYTES, "Profile photograph")
    data = SupervisorDocumentService.upload_profile_photo(
        db, sup_actor, raw, file.filename, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Profile photograph uploaded successfully.",
        data=data,
    )


@router.get(
    "/supervisor/me/photo/status",
    response_model=ApiResponse[Optional[SupervisorDocumentOut]],
)
def get_authenticated_supervisor_photo_status(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Retrieves metadata and visibility state of the authenticated Supervisor's profile photograph."""
    data = SupervisorDocumentService.get_own_photo_metadata(db, sup_actor)
    return ApiResponse(
        success=True,
        message="Profile photograph status retrieved successfully.",
        data=data,
    )


@router.get("/supervisor/me/photo")
def get_authenticated_supervisor_photo(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Backend-proxied private preview of the authenticated Supervisor's own profile photograph."""
    content, mime_type, filename = SupervisorDocumentService.get_own_photo_file(db, sup_actor)
    return _build_document_stream_response(
        content, mime_type, filename, attachment=False, private_cache=True
    )


@router.patch(
    "/supervisor/me/photo/visibility",
    response_model=ApiResponse[SupervisorDocumentOut],
)
def update_supervisor_photo_visibility(
    payload: SupervisorPhotoVisibilityRequest,
    request: Request,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Supervisor-controlled public visibility toggle for their profile photograph (D1 policy)."""
    data = SupervisorDocumentService.set_photo_visibility(
        db, sup_actor, payload.is_photo_public, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Profile photograph visibility updated.",
        data=data,
    )


@router.get("/public/supervisors/{id_or_slug}/photo")
def get_public_supervisor_photo(
    id_or_slug: str,
    db: Session = Depends(get_db),
):
    """Public backend-proxied photograph stream requiring is_public_visible AND is_photo_public."""
    content, mime_type, filename = SupervisorDocumentService.get_public_photo_file(db, id_or_slug)
    return _build_document_stream_response(
        content, mime_type, filename, attachment=False, private_cache=False
    )


@router.post(
    "/supervisor/me/cv",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorDocumentOut],
)
async def upload_supervisor_cv_version(
    request: Request,
    file: UploadFile = File(...),
    notes: Optional[str] = Form(default=None),
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Uploads or replaces the Academic CV (PDF-only <= 10 MB, automatically published)."""
    raw = await read_bounded_upload(file, PDF_MAX_BYTES, "Academic CV")
    data = SupervisorDocumentService.upload_cv_version(
        db, sup_actor, raw, file.filename, notes, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Academic CV uploaded and published.",
        data=data,
    )


@router.get(
    "/supervisor/me/cv",
    response_model=ApiResponse[Optional[SupervisorDocumentOut]],
)
def get_authenticated_supervisor_cv(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Retrieves the authenticated Supervisor's Academic CV metadata and version history."""
    data = SupervisorDocumentService.get_own_cv(db, sup_actor)
    return ApiResponse(
        success=True,
        message="Academic CV details retrieved successfully.",
        data=data,
    )


@router.get(
    "/supervisor/me/cv/completeness",
    response_model=ApiResponse[SupervisorCvCompletenessOut],
)
def get_authenticated_supervisor_cv_completeness(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Calculates Academic CV data completeness and missing-field guidance for the Supervisor."""
    data = SupervisorCvGeneratorService.get_completeness_summary(
        db, supervisor=sup_actor.supervisor
    )
    return ApiResponse(
        success=True,
        message="Academic CV completeness summary computed successfully.",
        data=data,
    )


@router.get("/supervisor/me/cv/generated-preview")
def preview_authenticated_supervisor_generated_cv(
    download: bool = Query(default=False),
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Generates and streams a draft Academic CV PDF for the authenticated Supervisor (never auto-published)."""
    sup = sup_actor.supervisor
    pdf_bytes = SupervisorCvGeneratorService.generate_cv_pdf_bytes(
        db,
        supervisor=sup,
        include_private_contact=False,
        include_photo=True,
    )
    validate_pdf_structure(pdf_bytes, f"{sup.id}-academic-cv.pdf")
    disp = "attachment" if download else "inline"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disp}; filename="{sup.id}-academic-cv.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/supervisor/me/cv/publish-generated",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorDocumentOut],
)
def publish_authenticated_supervisor_generated_cv(
    request: Request,
    payload: Optional[SupervisorCvPublishGeneratedRequest] = None,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Generates the latest Academic CV PDF, validates it, uploads to Spaces, and publishes it as current CV."""
    sup = sup_actor.supervisor
    pdf_bytes = SupervisorCvGeneratorService.generate_cv_pdf_bytes(
        db,
        supervisor=sup,
        include_private_contact=False,
        include_photo=True,
    )
    validate_pdf_structure(pdf_bytes, "generated-academic-cv.pdf")
    gen_date_label = datetime.now(timezone.utc).strftime("%d %b %Y")
    notes = (payload.notes if payload else None) or f"AI-generated Academic CV ({gen_date_label})"
    filename = f"{sup.full_name or 'academic'}-academic-cv.pdf"
    data = SupervisorDocumentService.upload_cv_version(
        db,
        sup_actor,
        pdf_bytes,
        filename,
        notes,
        get_request_audit_meta(request),
        is_system_generated_pii_safe=True,
    )
    return ApiResponse(
        success=True,
        message="Generated Academic CV published as your current public CV.",
        data=data,
    )


@router.post(
    "/supervisor/me/cv/versions/{version_id}/submit",
    response_model=ApiResponse[SupervisorDocumentVersionOut],
)
def submit_supervisor_cv_version(
    version_id: uuid.UUID,
    request: Request,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Submits an uploaded Academic CV version for Manager review."""
    data = SupervisorDocumentService.submit_own_version(
        db,
        sup_actor,
        version_id,
        get_request_audit_meta(request),
        expected_kind=SupervisorDocumentKind.ACADEMIC_CV.value,
    )
    return ApiResponse(
        success=True,
        message="Academic CV version submitted for Manager review.",
        data=data,
    )


@router.patch(
    "/supervisor/me/cv/visibility",
    response_model=ApiResponse[SupervisorDocumentOut],
)
def update_supervisor_cv_visibility(
    payload: SupervisorCvVisibilityRequest,
    request: Request,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Supervisor opt-in/opt-out for public Academic CV visibility (requires Manager approval too)."""
    data = SupervisorDocumentService.set_cv_public_visibility(
        db, sup_actor, payload.is_public_opted_in, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Academic CV public visibility updated.",
        data=data,
    )


@router.get("/supervisor/me/cv/versions/{version_id}/download")
def download_own_supervisor_cv_version(
    version_id: uuid.UUID,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Private authenticated download of the Supervisor's own Academic CV version."""
    content, mime_type, filename = SupervisorDocumentService.download_own_version(
        db,
        sup_actor,
        version_id,
        expected_kind=SupervisorDocumentKind.ACADEMIC_CV.value,
    )
    return _build_document_stream_response(
        content, mime_type, filename, attachment=True, private_cache=True
    )


@router.get("/public/supervisors/{id_or_slug}/cv")
def download_public_supervisor_cv(
    id_or_slug: str,
    request: Request,
    download: bool = False,
    db: Session = Depends(get_db),
):
    """Public CV stream/download supporting inline PDF viewing and byte-range requests."""
    content, mime_type, filename = SupervisorDocumentService.get_public_cv_file(db, id_or_slug)
    total_len = len(content)
    safe_disp_name = filename.replace('"', "")
    disposition = f'attachment; filename="{safe_disp_name}"' if download else f'inline; filename="{safe_disp_name}"'
    base_headers = {
        "Content-Disposition": disposition,
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
        "Accept-Ranges": "bytes",
    }

    range_header = request.headers.get("range")
    if range_header and range_header.startswith("bytes=") and total_len > 0:
        spec = range_header[6:].split(",")[0].strip()
        if "-" in spec:
            start_str, end_str = spec.split("-", 1)
            try:
                start = int(start_str) if start_str else 0
                end = int(end_str) if end_str else total_len - 1
                if 0 <= start <= end < total_len:
                    chunk = content[start : end + 1]
                    return Response(
                        content=chunk,
                        status_code=status.HTTP_206_PARTIAL_CONTENT,
                        media_type=mime_type,
                        headers={
                            **base_headers,
                            "Content-Range": f"bytes {start}-{end}/{total_len}",
                            "Content-Length": str(len(chunk)),
                        },
                    )
            except ValueError:
                pass

    return Response(
        content=content,
        media_type=mime_type,
        headers={**base_headers, "Content-Length": str(total_len)},
    )


@router.post(
    "/supervisor/me/vault/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorDocumentOut],
)
async def create_supervisor_vault_document(
    request: Request,
    category: str = Form(...),
    title: str = Form(...),
    description: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Creates a categorized private Academic Document Vault item (PDF-only <= 10 MB)."""
    raw = await read_bounded_upload(file, PDF_MAX_BYTES, "Vault document")
    data = SupervisorDocumentService.create_vault_document(
        db,
        sup_actor,
        category,
        title,
        description,
        raw,
        file.filename,
        get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Vault document uploaded successfully.",
        data=data,
    )


@router.get(
    "/supervisor/me/vault/documents",
    response_model=ApiResponse[List[SupervisorDocumentOut]],
)
def list_supervisor_vault_documents(
    category: Optional[str] = Query(default=None),
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Lists the authenticated Supervisor's private Academic Document Vault items."""
    data = SupervisorDocumentService.list_own_vault_documents(db, sup_actor, category=category)
    return ApiResponse(
        success=True,
        message="Vault documents retrieved successfully.",
        data=data,
    )


@router.post(
    "/supervisor/me/vault/documents/{document_id}/versions",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorDocumentOut],
)
async def upload_supervisor_vault_document_version(
    document_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    notes: Optional[str] = Form(default=None),
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Uploads a replacement version for an owned Vault document without overwriting approved versions."""
    raw = await read_bounded_upload(file, PDF_MAX_BYTES, "Vault document")
    data = SupervisorDocumentService.upload_vault_replacement_version(
        db,
        sup_actor,
        document_id,
        raw,
        file.filename,
        notes,
        get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Vault document replacement version uploaded.",
        data=data,
    )


@router.post(
    "/supervisor/me/vault/documents/{document_id}/versions/{version_id}/submit",
    response_model=ApiResponse[SupervisorDocumentVersionOut],
)
def submit_supervisor_vault_document_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    request: Request,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Submits an uploaded Vault document version for Manager review."""
    data = SupervisorDocumentService.submit_own_version(
        db,
        sup_actor,
        version_id,
        get_request_audit_meta(request),
        expected_kind=SupervisorDocumentKind.VAULT_DOCUMENT.value,
        document_id=document_id,
    )
    return ApiResponse(
        success=True,
        message="Vault document version submitted for Manager review.",
        data=data,
    )


@router.get("/supervisor/me/vault/documents/{document_id}/versions/{version_id}/download")
def download_own_supervisor_vault_document_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Private authenticated download of an owned Vault document version."""
    content, mime_type, filename = SupervisorDocumentService.download_own_version(
        db,
        sup_actor,
        version_id,
        expected_kind=SupervisorDocumentKind.VAULT_DOCUMENT.value,
        document_id=document_id,
    )
    return _build_document_stream_response(
        content, mime_type, filename, attachment=True, private_cache=True
    )


@router.get(
    "/documents/review-queue",
    response_model=ApiResponse[List[ManagerDocumentReviewQueueItemOut]],
)
def list_supervisor_document_review_queue(
    review_status: Optional[str] = Query(default="SUBMITTED"),
    document_kind: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    supervisor_id: Optional[uuid.UUID] = Query(default=None),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Lists Supervisor CV and Vault document versions for institutional review."""
    data = SupervisorDocumentService.list_review_queue(
        db,
        review_status=review_status,
        document_kind=document_kind,
        category=category,
        supervisor_id=supervisor_id,
    )
    return ApiResponse(
        success=True,
        message="Supervisor document review queue retrieved successfully.",
        data=data,
    )


@router.get("/documents/versions/{version_id}/download")
def manager_download_supervisor_document_version(
    version_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Authorized Manager/Authority download of a Supervisor document version for review."""
    content, mime_type, filename = SupervisorDocumentService.manager_download_version(
        db, version_id
    )
    return _build_document_stream_response(
        content, mime_type, filename, attachment=True, private_cache=True
    )


@router.post(
    "/documents/versions/{version_id}/approve",
    response_model=ApiResponse[ManagerDocumentReviewQueueItemOut],
)
def manager_approve_supervisor_document_version(
    version_id: uuid.UUID,
    payload: SupervisorDocumentApproveRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only approval of a submitted Supervisor CV or Vault document version."""
    data = SupervisorDocumentService.manager_approve_version(
        db, version_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Document version approved.",
        data=data,
    )


@router.post(
    "/documents/versions/{version_id}/reject",
    response_model=ApiResponse[ManagerDocumentReviewQueueItemOut],
)
def manager_reject_supervisor_document_version(
    version_id: uuid.UUID,
    payload: SupervisorDocumentReviewReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only rejection with mandatory reason (preserves any previously approved version)."""
    data = SupervisorDocumentService.manager_reject_or_request_corrections(
        db,
        version_id,
        payload,
        actor,
        get_request_audit_meta(request),
        target_status=SupervisorDocumentReviewStatus.REJECTED.value,
    )
    return ApiResponse(
        success=True,
        message="Document version rejected.",
        data=data,
    )


@router.post(
    "/documents/versions/{version_id}/request-corrections",
    response_model=ApiResponse[ManagerDocumentReviewQueueItemOut],
)
def manager_request_corrections_supervisor_document_version(
    version_id: uuid.UUID,
    payload: SupervisorDocumentReviewReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only correction request with mandatory reason (preserves any previously approved version)."""
    data = SupervisorDocumentService.manager_reject_or_request_corrections(
        db,
        version_id,
        payload,
        actor,
        get_request_audit_meta(request),
        target_status=SupervisorDocumentReviewStatus.CORRECTIONS_REQUESTED.value,
    )
    return ApiResponse(
        success=True,
        message="Corrections requested for document version.",
        data=data,
    )


@router.post(
    "/documents/versions/{version_id}/archive",
    response_model=ApiResponse[ManagerDocumentReviewQueueItemOut],
)
def manager_archive_approved_supervisor_document_version(
    version_id: uuid.UUID,
    payload: SupervisorDocumentReviewReasonRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only archival of an approved document version (D5 policy)."""
    data = SupervisorDocumentService.manager_archive_approved_version(
        db, version_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Approved document version archived.",
        data=data,
    )


# ---------------------------------------------------------------------------
# Supervisor Profile Secret Key Management (Manager-Only) & Direct Public Edit
# ---------------------------------------------------------------------------


@router.get(
    "/supervisors/{supervisor_id}/profile-key",
    response_model=ApiResponse[SupervisorProfileKeyStatusOut],
)
def get_supervisor_profile_key_status(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only view of whether a Supervisor Profile Secret Key is configured."""
    data = SupervisorProfileKeyService.get_key_status(
        db, supervisor_id=supervisor_id, actor=actor
    )
    return ApiResponse(
        success=True,
        message="Supervisor profile key status retrieved.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/profile-key/generate",
    response_model=ApiResponse[SupervisorProfileKeyIssuedOut],
    status_code=status.HTTP_201_CREATED,
)
def generate_supervisor_profile_key(
    supervisor_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only generation of a one-time 8-char alphanumeric Secret Key."""
    data = SupervisorProfileKeyService.generate_key(
        db,
        supervisor_id=supervisor_id,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Supervisor profile Secret Key generated.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/profile-key/regenerate",
    response_model=ApiResponse[SupervisorProfileKeyIssuedOut],
)
def regenerate_supervisor_profile_key(
    supervisor_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only regeneration of a Secret Key, immediately invalidating prior keys & sessions."""
    data = SupervisorProfileKeyService.regenerate_key(
        db,
        supervisor_id=supervisor_id,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Supervisor profile Secret Key regenerated.",
        data=data,
    )


@router.post(
    "/supervisors/{supervisor_id}/profile-key/revoke",
    response_model=ApiResponse[SupervisorProfileKeyStatusOut],
)
def revoke_supervisor_profile_key(
    supervisor_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Manager-only revocation of a Supervisor Profile Secret Key."""
    data = SupervisorProfileKeyService.revoke_key(
        db,
        supervisor_id=supervisor_id,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Supervisor profile Secret Key revoked.",
        data=data,
    )


@router.post(
    "/public/supervisors/{id_or_slug}/verify-profile-key",
    response_model=ApiResponse[PublicProfileVerifyOut],
)
def verify_public_supervisor_profile_key(
    id_or_slug: str,
    payload: PublicProfileVerifyRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Verify Supervisor Employee ID + 8-char Secret Key and issue a limited editing session."""
    try:
        session_token, csrf_token, expires_at, edit_state = (
            SupervisorProfileKeyService.verify_public_profile_credentials(
                db,
                id_or_slug=id_or_slug,
                employee_id=payload.employee_id,
                secret_key=payload.secret_key,
                audit_meta=get_request_audit_meta(request),
            )
        )
    except ProfileVerificationRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=exc.message
        ) from exc
    except ProfileVerificationUnauthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=exc.message
        ) from exc

    is_prod = (settings.NODE_ENV or "development").strip().lower() in ("production", "prod")
    response.set_cookie(
        key=EDIT_SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        path="/api/modules/anveshan/public/profile-editor",
    )
    return ApiResponse(
        success=True,
        message="Identity verified. Profile editing session started.",
        data=PublicProfileVerifyOut(
            verified=True,
            csrf_token=csrf_token,
            expires_at=expires_at,
            edit_state=edit_state,
        ),
    )


@router.get(
    "/public/profile-editor/session",
    response_model=ApiResponse[PublicProfileEditStateOut],
)
def get_public_profile_editor_session(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Retrieve current 7-field edit state for an active limited editing session."""
    try:
        data = SupervisorProfileKeyService.get_edit_state(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
        )
    except ProfileVerificationUnauthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=exc.message
        ) from exc
    return ApiResponse(
        success=True,
        message="Profile editing session active.",
        data=data,
    )


@router.patch(
    "/public/profile-editor/profile",
    response_model=ApiResponse[PublicProfileEditStateOut],
)
def update_public_supervisor_profile_direct(
    payload: PublicProfileDirectUpdateRequest,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Directly update the 7 approved academic profile fields within a verified limited session."""
    try:
        data = SupervisorProfileKeyService.update_direct_profile(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    except ProfileVerificationUnauthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=exc.message
        ) from exc
    return ApiResponse(
        success=True,
        message="Academic profile updated successfully.",
        data=data,
    )


@router.post(
    "/public/profile-editor/logout",
    response_model=ApiResponse[dict],
)
def logout_public_profile_editor_session(
    response: Response,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """End and revoke the active limited profile editing session."""
    try:
        SupervisorProfileKeyService.logout_edit_session(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
        )
    except ProfileVerificationUnauthorizedError:
        pass
    is_prod = (settings.NODE_ENV or "development").strip().lower() in ("production", "prod")
    response.delete_cookie(
        key=EDIT_SESSION_COOKIE_NAME,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        path="/api/modules/anveshan/public/profile-editor",
    )
    return ApiResponse(
        success=True,
        message="Profile editing session closed.",
        data={"closed": True},
    )


# ---------------------------------------------------------------------------
# 9-Section Supervisor Profile Editor (Limited Editing Session Scoped)
# ---------------------------------------------------------------------------


def _run_editor_call(fn):
    try:
        return fn()
    except ProfileVerificationUnauthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=exc.message
        ) from exc


@router.get(
    "/public/profile-editor/workspace",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def get_public_profile_editor_workspace(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Retrieve complete 9-section profile editor workspace for verified Supervisor session."""
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.get_workspace(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf
        )
    )
    return ApiResponse(success=True, message="Editor workspace loaded.", data=data)


@router.patch(
    "/public/profile-editor/basic",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def update_editor_basic_profile(
    payload: EditorBasicProfileUpdate,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.update_basic_profile(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Basic profile updated.", data=data)


@router.patch(
    "/public/profile-editor/research-areas",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def update_editor_research_areas(
    payload: EditorResearchAreasUpdate,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.update_research_areas(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Research areas updated.", data=data)


@router.patch(
    "/public/profile-editor/identifiers",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def update_editor_identifiers(
    payload: EditorIdentifiersUpdate,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.update_identifiers(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Researcher identifiers updated.", data=data)


@router.patch(
    "/public/profile-editor/achievements",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def update_editor_achievements(
    payload: EditorAchievementsUpdate,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.update_achievements(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Achievements updated.", data=data)


@router.post(
    "/public/profile-editor/photo",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
async def upload_editor_photo(
    request: Request,
    file: UploadFile = File(...),
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    raw = await read_bounded_upload(file, PHOTO_MAX_BYTES, "Profile photograph")
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.upload_editor_photo(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            raw_bytes=raw,
            filename=file.filename,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Profile photograph uploaded.", data=data)


@router.get("/public/profile-editor/photo")
def get_editor_photo(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    content, mime_type, filename = _run_editor_call(
        lambda: SupervisorProfileExtendedService.get_editor_photo_bytes(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf
        )
    )
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="{filename}"',
        },
    )


@router.patch(
    "/public/profile-editor/photo/visibility",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def set_editor_photo_visibility(
    payload: SupervisorPhotoVisibilityRequest,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.set_editor_photo_visibility(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            is_photo_public=payload.is_photo_public,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(
        success=True,
        message=(
            "Profile photograph is now visible on your public profile."
            if payload.is_photo_public
            else "Profile photograph is now hidden from your public profile."
        ),
        data=data,
    )


@router.post(
    "/public/profile-editor/cv",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
async def upload_editor_cv(
    request: Request,
    file: UploadFile = File(...),
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    raw = await read_bounded_upload(file, PDF_MAX_BYTES, "Academic CV")
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.upload_editor_cv(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            raw_bytes=raw,
            filename=file.filename,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Academic CV uploaded and published.", data=data)


@router.get("/public/profile-editor/cv")
def get_editor_cv(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    content, mime_type, filename = _run_editor_call(
        lambda: SupervisorProfileExtendedService.get_editor_cv_bytes(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf
        )
    )
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="{filename}"',
        },
    )


@router.patch(
    "/public/profile-editor/cv/visibility",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def set_editor_cv_visibility(
    payload: SupervisorCvVisibilityRequest,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.set_editor_cv_visibility(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            is_public_opted_in=payload.is_public_opted_in,
            audit_meta=get_request_audit_meta(request),
        )
    )
    msg = (
        "Public Academic CV display requested and submitted for Manager approval."
        if payload.is_public_opted_in
        else "Academic CV set to private only."
    )
    return ApiResponse(success=True, message=msg, data=data)


# Publications (with Scopus/manual deduplication)
@router.post("/public/profile-editor/publications", response_model=ApiResponse[SupervisorFullEditorWorkspaceOut])
def create_editor_publication(
    payload: SupervisorPublicationIn,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.create_publication(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf,
            payload=payload, audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Publication added.", data=data)


@router.patch("/public/profile-editor/publications/{record_id}", response_model=ApiResponse[SupervisorFullEditorWorkspaceOut])
def update_editor_publication(
    record_id: uuid.UUID,
    payload: SupervisorPublicationIn,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.update_publication(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf,
            record_id=record_id, payload=payload, audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Publication updated.", data=data)


@router.delete("/public/profile-editor/publications/{record_id}", response_model=ApiResponse[SupervisorFullEditorWorkspaceOut])
def delete_editor_publication(
    record_id: uuid.UUID,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.delete_publication(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf,
            record_id=record_id, audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Publication removed.", data=data)


# Projects, Patents, Copyrights, Consultancies, Historical Scholars, Awards, Fellowships, Memberships
def _register_owned_crud(path_slug: str, model_cls, in_schema, label: str, action_prefix: str):
    @router.post(f"/public/profile-editor/{path_slug}", response_model=ApiResponse[SupervisorFullEditorWorkspaceOut])
    def _create(
        payload: in_schema,  # type: ignore[valid-type]
        request: Request,
        edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
        x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
        db: Session = Depends(get_db),
    ):
        data = _run_editor_call(
            lambda: SupervisorProfileExtendedService._create_owned(
                db, model_cls=model_cls, action=f"{action_prefix}_CREATED",
                session_token=edit_session, csrf_header=x_anveshan_edit_csrf,
                data=payload.model_dump(), audit_meta=get_request_audit_meta(request),
            )
        )
        return ApiResponse(success=True, message=f"{label} added.", data=data)

    @router.patch(f"/public/profile-editor/{path_slug}/{{record_id}}", response_model=ApiResponse[SupervisorFullEditorWorkspaceOut])
    def _update(
        record_id: uuid.UUID,
        payload: in_schema,  # type: ignore[valid-type]
        request: Request,
        edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
        x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
        db: Session = Depends(get_db),
    ):
        data = _run_editor_call(
            lambda: SupervisorProfileExtendedService._update_owned(
                db, model_cls=model_cls, label=label, action=f"{action_prefix}_UPDATED",
                session_token=edit_session, csrf_header=x_anveshan_edit_csrf,
                record_id=record_id, data=payload.model_dump(), audit_meta=get_request_audit_meta(request),
            )
        )
        return ApiResponse(success=True, message=f"{label} updated.", data=data)

    @router.delete(f"/public/profile-editor/{path_slug}/{{record_id}}", response_model=ApiResponse[SupervisorFullEditorWorkspaceOut])
    def _delete(
        record_id: uuid.UUID,
        request: Request,
        edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
        x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
        db: Session = Depends(get_db),
    ):
        data = _run_editor_call(
            lambda: SupervisorProfileExtendedService._delete_owned(
                db, model_cls=model_cls, label=label, action=f"{action_prefix}_DELETED",
                session_token=edit_session, csrf_header=x_anveshan_edit_csrf,
                record_id=record_id, audit_meta=get_request_audit_meta(request),
            )
        )
        return ApiResponse(success=True, message=f"{label} removed.", data=data)


_register_owned_crud("projects", AnveshanSupervisorProject, SupervisorProjectIn, "Research project", "ANVESHAN_SUPERVISOR_PROJECT")
_register_owned_crud("patents", AnveshanSupervisorPatent, SupervisorPatentIn, "Patent", "ANVESHAN_SUPERVISOR_PATENT")
_register_owned_crud("copyrights", AnveshanSupervisorCopyright, SupervisorCopyrightIn, "Copyright", "ANVESHAN_SUPERVISOR_COPYRIGHT")
_register_owned_crud("consultancies", AnveshanSupervisorConsultancy, SupervisorConsultancyIn, "Consultancy", "ANVESHAN_SUPERVISOR_CONSULTANCY")
_register_owned_crud("historical-scholars", AnveshanSupervisorHistoricalScholar, SupervisorHistoricalScholarIn, "Historical scholar", "ANVESHAN_SUPERVISOR_HIST_SCHOLAR")
_register_owned_crud("awards", AnveshanSupervisorAward, SupervisorAwardIn, "Award", "ANVESHAN_SUPERVISOR_AWARD")
_register_owned_crud("fellowships", AnveshanSupervisorFellowship, SupervisorFellowshipIn, "Fellowship", "ANVESHAN_SUPERVISOR_FELLOWSHIP")
_register_owned_crud("memberships", AnveshanSupervisorMembership, SupervisorMembershipIn, "Membership", "ANVESHAN_SUPERVISOR_MEMBERSHIP")
_register_owned_crud("talks", AnveshanSupervisorTalk, SupervisorTalkIn, "Invited talk / lecture", "ANVESHAN_SUPERVISOR_TALK")


@router.get(
    "/public/profile-editor/scholars/search",
    response_model=ApiResponse[List[EditorCanonicalScholarSearchItemOut]],
)
def search_public_profile_editor_canonical_scholars(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=20, ge=1, le=50),
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Search canonical ANVESHAN Research Scholars by name or registration number for linking."""
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.search_canonical_scholars(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            q=q,
            limit=limit,
        )
    )
    return ApiResponse(success=True, message="Research scholars retrieved.", data=data)


@router.post(
    "/public/profile-editor/scholar-links",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def link_public_profile_editor_canonical_scholar(
    payload: SupervisorScholarLinkIn,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Link an existing canonical ANVESHAN Research Scholar under SUPERVISOR or CO_SUPERVISOR role."""
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.link_canonical_scholar(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Research scholar linked.", data=data)


@router.patch(
    "/public/profile-editor/scholar-links/{supervision_id}",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def update_public_profile_editor_canonical_scholar_completion(
    supervision_id: uuid.UUID,
    payload: SupervisorScholarCompletionUpdateIn,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Updates Ph.D. completion status (Ongoing / Complete) and optional completion year on a canonical supervision link."""
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.update_canonical_scholar_completion(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            supervision_id=supervision_id,
            payload=payload,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Scholar completion status updated.", data=data)


@router.get("/public/profile-editor/generated-cv")
def download_public_profile_editor_generated_cv(
    download: bool = Query(default=False),
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Generates and streams an Academic CV PDF from the Supervisor's latest canonical profile data."""
    sup, _, _ = _run_editor_call(
        lambda: SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=edit_session, csrf_header=None, require_csrf=False
        )
    )
    pdf_bytes = _run_editor_call(
        lambda: SupervisorCvGeneratorService.generate_cv_pdf_bytes(
            db, supervisor=sup, include_private_contact=False, include_photo=True
        )
    )
    validate_pdf_structure(pdf_bytes, f"{sup.id}-generated-cv.pdf")
    disp = "attachment" if download else "inline"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disp}; filename="{sup.id}-generated-cv.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get(
    "/public/profile-editor/cv-completeness",
    response_model=ApiResponse[SupervisorCvCompletenessOut],
)
def get_public_profile_editor_cv_completeness(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Calculates Academic CV data completeness for the Secret Key Editor session."""
    sup, _, _ = _run_editor_call(
        lambda: SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=edit_session, csrf_header=None, require_csrf=False
        )
    )
    data = _run_editor_call(
        lambda: SupervisorCvGeneratorService.get_completeness_summary(db, supervisor=sup)
    )
    return ApiResponse(
        success=True,
        message="Academic CV completeness summary computed successfully.",
        data=data,
    )


@router.post(
    "/public/profile-editor/publish-generated-cv",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def publish_public_profile_editor_generated_cv(
    request: Request,
    payload: Optional[SupervisorCvPublishGeneratedRequest] = None,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Generates and publishes the latest Academic CV PDF from the Secret Key Editor session."""
    sup, _, _ = _run_editor_call(
        lambda: SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
        )
    )
    pdf_bytes = _run_editor_call(
        lambda: SupervisorCvGeneratorService.generate_cv_pdf_bytes(
            db, supervisor=sup, include_private_contact=False, include_photo=True
        )
    )
    validate_pdf_structure(pdf_bytes, "generated-academic-cv.pdf")
    filename = f"{sup.full_name or 'academic'}-academic-cv.pdf"
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.upload_editor_cv(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            raw_bytes=pdf_bytes,
            filename=filename,
            audit_meta=get_request_audit_meta(request),
            is_system_generated_pii_safe=True,
        )
    )
    return ApiResponse(
        success=True,
        message="Generated Academic CV published as your current public CV.",
        data=data,
    )


@router.post(
    "/public/profile-editor/google-scholar/fetch",
    response_model=ApiResponse[GoogleScholarFetchPreviewOut],
)
def fetch_editor_google_scholar_metrics(
    payload: GoogleScholarFetchRequest,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Attempts permitted Google Scholar metric retrieval for the verified Secret Key Editor session."""
    sup, _, _ = _run_editor_call(
        lambda: SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
        )
    )
    data = _run_editor_call(
        lambda: GoogleScholarMetricsService.fetch_metrics_preview(
            db, supervisor=sup, google_scholar_url=payload.google_scholar_url
        )
    )
    return ApiResponse(success=True, message=data.message, data=data)


@router.post(
    "/public/profile-editor/google-scholar/save",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def save_editor_google_scholar_metrics(
    payload: GoogleScholarSaveMetricsRequest,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Saves a confirmed Google Scholar metric snapshot for the verified Supervisor (no Manager approval)."""
    sup, _, exp_dt = _run_editor_call(
        lambda: SupervisorProfileKeyService.authenticate_edit_session(
            db, session_token=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
        )
    )
    _run_editor_call(
        lambda: GoogleScholarMetricsService.save_metrics_snapshot(
            db,
            supervisor=sup,
            payload=payload,
            actor_user_id=None,
            audit_meta=get_request_audit_meta(request),
        )
    )
    ws = _run_editor_call(
        lambda: SupervisorProfileExtendedService._build_workspace(
            db, sup=sup, session_expires_at=exp_dt
        )
    )
    return ApiResponse(
        success=True,
        message="Google Scholar metrics snapshot saved.",
        data=ws,
    )


@router.post(
    "/supervisor/me/google-scholar/fetch",
    response_model=ApiResponse[GoogleScholarFetchPreviewOut],
)
def fetch_authenticated_supervisor_google_scholar_metrics(
    payload: GoogleScholarFetchRequest,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Attempts permitted Google Scholar metric retrieval for the authenticated Supervisor."""
    data = GoogleScholarMetricsService.fetch_metrics_preview(
        db, supervisor=sup_actor.supervisor, google_scholar_url=payload.google_scholar_url
    )
    return ApiResponse(success=True, message=data.message, data=data)


@router.post(
    "/supervisor/me/google-scholar/save",
    response_model=ApiResponse[GoogleScholarMetricsOut],
)
def save_authenticated_supervisor_google_scholar_metrics(
    payload: GoogleScholarSaveMetricsRequest,
    request: Request,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Saves a confirmed Google Scholar metric snapshot for the authenticated Supervisor."""
    data = GoogleScholarMetricsService.save_metrics_snapshot(
        db,
        supervisor=sup_actor.supervisor,
        payload=payload,
        actor_user_id=sup_actor.user_id,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(success=True, message="Google Scholar metrics snapshot saved.", data=data)


@router.get(
    "/supervisor/me/google-scholar/metrics",
    response_model=ApiResponse[Optional[GoogleScholarMetricsOut]],
)
def get_authenticated_supervisor_google_scholar_metrics(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Returns the latest successful Google Scholar metric snapshot for the authenticated Supervisor."""
    data = GoogleScholarMetricsService.get_latest_successful_snapshot(
        db, sup_actor.supervisor_id
    )
    return ApiResponse(
        success=True,
        message="Google Scholar metrics retrieved successfully.",
        data=data,
    )


@router.get("/public/supervisors/{supervisor_id_or_slug}/generated-cv")
def download_public_supervisor_generated_cv(
    supervisor_id_or_slug: str,
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """Publicly generates and streams an Academic CV PDF from the Supervisor's latest public canonical data."""
    try:
        pub_prof = AnveshanPublicRepositoryService.get_public_supervisor_profile(
            db, supervisor_id_or_slug
        )
        from sqlalchemy import select
        from app.modules.sama_veda.phd.models.registry import PhdSupervisor

        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == uuid.UUID(pub_prof.id)))
        if sup is None:
            raise PhdNotFoundError("Public supervisor profile not found.")
        pdf_bytes = SupervisorCvGeneratorService.generate_cv_pdf_bytes(
            db, supervisor=sup, include_private_contact=False
        )
        disp = "attachment" if download else "inline"
        slug = pub_prof.slug or pub_prof.id
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'{disp}; filename="{slug}-academic-cv.pdf"',
                "Cache-Control": "public, max-age=300",
            },
        )
    except PhdNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete(
    "/public/profile-editor/scholar-links/{supervision_id}",
    response_model=ApiResponse[SupervisorFullEditorWorkspaceOut],
)
def unlink_public_profile_editor_canonical_scholar(
    supervision_id: uuid.UUID,
    request: Request,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Soft-unlink an active canonical supervision relationship (is_current=False; history preserved)."""
    data = _run_editor_call(
        lambda: SupervisorProfileExtendedService.unlink_canonical_scholar(
            db,
            session_token=edit_session,
            csrf_header=x_anveshan_edit_csrf,
            supervision_id=supervision_id,
            audit_meta=get_request_audit_meta(request),
        )
    )
    return ApiResponse(success=True, message="Research scholar unlinked.", data=data)


# ---------------------------------------------------------------------------
# Stage B: Scholar Reviews, Consent & Connection Requests
# ---------------------------------------------------------------------------


@router.get(
    "/supervisor/me/scholar-reviews/eligible-scholars",
    response_model=ApiResponse[List[EligibleReviewScholarOut]],
)
def list_eligible_review_scholars(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """List verified supervised scholars eligible for Scholar Review attribution."""
    data = ScholarReviewService.list_eligible_scholars(db, sup_actor)
    return ApiResponse(success=True, message="Eligible scholars retrieved.", data=data)


@router.get(
    "/supervisor/me/scholar-reviews",
    response_model=ApiResponse[List[SupervisorScholarReviewOut]],
)
def list_supervisor_scholar_reviews(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """List all scholar reviews owned by the authenticated supervisor."""
    data = ScholarReviewService.list_supervisor_reviews(db, sup_actor)
    return ApiResponse(success=True, message="Scholar reviews retrieved.", data=data)


@router.post(
    "/supervisor/me/scholar-reviews",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def create_supervisor_scholar_review(
    payload: SupervisorScholarReviewCreateIn,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Create a written scholar review or YouTube video testimonial in DRAFT state."""
    try:
        data = ScholarReviewService.create_review(db, sup_actor, payload)
        return ApiResponse(success=True, message="Scholar review created.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.patch(
    "/supervisor/me/scholar-reviews/{review_id}",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def update_supervisor_scholar_review(
    review_id: uuid.UUID,
    payload: SupervisorScholarReviewUpdateIn,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Update a supervisor-owned scholar review."""
    try:
        data = ScholarReviewService.update_review(db, sup_actor, review_id, payload)
        return ApiResponse(success=True, message="Scholar review updated.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.delete(
    "/supervisor/me/scholar-reviews/{review_id}",
    response_model=ApiResponse[Optional[dict]],
)
def delete_supervisor_scholar_review(
    review_id: uuid.UUID,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Delete a supervisor-owned scholar review."""
    try:
        ScholarReviewService.delete_review(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Scholar review deleted.", data=None)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/supervisor/me/scholar-reviews/{review_id}/request-consent",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def request_scholar_review_consent(
    review_id: uuid.UUID,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Request explicit scholar consent for a verified associated scholar review."""
    try:
        data = ScholarReviewService.request_consent(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Consent request sent to scholar.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/supervisor/me/scholar-reviews/{review_id}/publish",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def publish_supervisor_scholar_review(
    review_id: uuid.UUID,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Publish a scholar review (blocked unless scholar consent is APPROVED)."""
    try:
        data = ScholarReviewService.publish_review(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Scholar review published.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/supervisor/me/scholar-reviews/{review_id}/unpublish",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def unpublish_supervisor_scholar_review(
    review_id: uuid.UUID,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Unpublish a scholar review from public visibility."""
    try:
        data = ScholarReviewService.unpublish_review(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Scholar review unpublished.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


# ===========================================================================
# SHODHSETU Bulk Entry & Import Pipeline (Manager-only)
# ===========================================================================


@router.get("/bulk-import/templates/{entity_type}")
def download_bulk_import_template(
    entity_type: str,
    format: str = Query("xlsx", description="Template format: xlsx or json"),
    actor: PhdActorContext = Depends(require_phd_manager),
):
    """Download an entity-specific Excel (.xlsx) template or JSON (.json) sample."""
    _ = actor
    try:
        raw, filename, media_type = generate_template_bytes(
            entity_type.strip().upper(), format
        )
        return Response(
            content=raw,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/bulk-import/preview",
    response_model=ApiResponse[BulkImportPreviewOut],
)
async def preview_bulk_import(
    request: Request,
    entity_type: str = Form(...),
    file: UploadFile = File(...),
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Upload Excel (.xlsx) or JSON (.json) file, validate rows, and persist preview batch."""
    try:
        content = await file.read()
        data = AnveshanBulkImportService.preview_import(
            db,
            entity_type=entity_type,
            filename=file.filename or "upload",
            content_bytes=content,
            content_type=file.content_type,
            actor=actor,
            audit_meta=get_request_audit_meta(request),
        )
        return ApiResponse(
            success=True,
            message="Bulk import preview generated successfully.",
            data=data,
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/bulk-import/batches/{batch_id}/confirm",
    response_model=ApiResponse[BulkImportExecutionOut],
)
def confirm_bulk_import(
    batch_id: uuid.UUID,
    payload: BulkImportConfirmRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Confirm and execute a previewed bulk import batch inside safe row transactions."""
    try:
        data = AnveshanBulkImportService.confirm_import(
            db,
            batch_id=batch_id,
            approve_warnings=payload.approve_warnings,
            actor=actor,
            audit_meta=get_request_audit_meta(request),
        )
        return ApiResponse(
            success=True,
            message="Bulk import executed.",
            data=data,
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/bulk-import/batches",
    response_model=ApiResponse[BulkImportBatchListOut],
)
def list_bulk_import_batches(
    entity_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """List SHODHSETU bulk import batch history."""
    _ = actor
    data = AnveshanBulkImportService.list_batches(
        db, entity_type=entity_type, page=page, page_size=page_size
    )
    return ApiResponse(
        success=True,
        message="Bulk import history retrieved successfully.",
        data=BulkImportBatchListOut(**data),
    )


@router.get(
    "/bulk-import/batches/{batch_id}",
    response_model=ApiResponse[BulkImportBatchDetailOut],
)
def get_bulk_import_batch_detail(
    batch_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Retrieve row-level details for a bulk import batch."""
    _ = actor
    try:
        data = AnveshanBulkImportService.get_batch_detail(db, batch_id)
        return ApiResponse(
            success=True,
            message="Bulk import batch details retrieved.",
            data=data,
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/bulk-import/batches/{batch_id}/error-report")
def download_bulk_import_error_report(
    batch_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Download Excel (.xlsx) validation and execution report for a batch."""
    _ = actor
    try:
        batch = AnveshanBulkImportService.get_batch_model(db, batch_id)
        raw, filename = generate_error_report_xlsx(batch)
        return Response(
            content=raw,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/scholar/review-consents",
    response_model=ApiResponse[List[ScholarConsentRequestOut]],
)
def list_scholar_review_consents(
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """List pending and historical scholar review consent requests for the authenticated scholar."""
    data = ScholarReviewService.list_scholar_consents(db, current_user)
    return ApiResponse(success=True, message="Scholar consent requests retrieved.", data=data)


@router.post(
    "/scholar/review-consents/{review_id}/approve",
    response_model=ApiResponse[ScholarConsentRequestOut],
)
def approve_scholar_review_consent(
    review_id: uuid.UUID,
    payload: Optional[ReviewConsentActionIn] = None,
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """Scholar approves consent for a review attributing them."""
    try:
        data = ScholarReviewService.respond_to_consent(
            db, current_user, review_id, "APPROVE", payload
        )
        return ApiResponse(success=True, message="Consent approved.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/scholar/review-consents/{review_id}/decline",
    response_model=ApiResponse[ScholarConsentRequestOut],
)
def decline_scholar_review_consent(
    review_id: uuid.UUID,
    payload: Optional[ReviewConsentActionIn] = None,
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """Scholar declines consent for a review attributing them."""
    try:
        data = ScholarReviewService.respond_to_consent(
            db, current_user, review_id, "DECLINE", payload
        )
        return ApiResponse(success=True, message="Consent declined.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/scholar/review-consents/{review_id}/withdraw",
    response_model=ApiResponse[ScholarConsentRequestOut],
)
def withdraw_scholar_review_consent(
    review_id: uuid.UUID,
    payload: Optional[ReviewConsentActionIn] = None,
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """Scholar withdraws previously granted consent and removes public visibility."""
    try:
        data = ScholarReviewService.respond_to_consent(
            db, current_user, review_id, "WITHDRAW", payload
        )
        return ApiResponse(success=True, message="Consent withdrawn.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/public/supervisors/{id_or_slug}/reviews",
    response_model=ApiResponse[List[PublicScholarReviewOut]],
)
def list_public_supervisor_reviews(
    id_or_slug: str,
    db: Session = Depends(get_db),
):
    """Public read-only endpoint returning only published and scholar-consented reviews."""
    try:
        data = ScholarReviewService.list_public_supervisor_reviews(db, id_or_slug)
        return ApiResponse(success=True, message="Public scholar reviews retrieved.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/public/supervisors/{id_or_slug}/connection-status",
    response_model=ApiResponse[PublicSupervisorConnectionStatusOut],
)
def get_public_supervisor_connection_status(
    id_or_slug: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    """Check connection status between the current authenticated scholar and a public supervisor."""
    try:
        data = ScholarReviewService.get_public_connection_status(db, id_or_slug, current_user)
        return ApiResponse(success=True, message="Connection status retrieved.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/public/supervisors/{id_or_slug}/connect",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorConnectionRequestOut],
)
def create_supervisor_connection_request(
    id_or_slug: str,
    payload: ConnectionRequestCreateIn,
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """Authenticated scholar initiates a connection request with a public supervisor."""
    try:
        data = ScholarReviewService.create_connection_request(db, id_or_slug, current_user, payload)
        return ApiResponse(success=True, message="Connection request sent.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/scholar/connection-requests",
    response_model=ApiResponse[List[SupervisorConnectionRequestOut]],
)
def list_applicant_connection_requests(
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """List outgoing connection requests for the authenticated scholar."""
    data = ScholarReviewService.list_applicant_connection_requests(db, current_user)
    return ApiResponse(success=True, message="Connection requests retrieved.", data=data)


@router.get(
    "/supervisor/me/connection-requests",
    response_model=ApiResponse[List[SupervisorConnectionRequestOut]],
)
def list_supervisor_connection_requests(
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """List incoming scholar connection requests for the authenticated supervisor."""
    data = ScholarReviewService.list_supervisor_connection_requests(db, sup_actor)
    return ApiResponse(success=True, message="Incoming connection requests retrieved.", data=data)


@router.post(
    "/supervisor/me/connection-requests/{request_id}/accept",
    response_model=ApiResponse[SupervisorConnectionRequestOut],
)
def accept_supervisor_connection_request(
    request_id: uuid.UUID,
    payload: Optional[ConnectionRequestDecisionIn] = None,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Authenticated supervisor accepts an incoming connection request."""
    try:
        data = ScholarReviewService.respond_to_connection_request(
            db, sup_actor, request_id, "ACCEPTED", payload
        )
        return ApiResponse(success=True, message="Connection request accepted.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/supervisor/me/connection-requests/{request_id}/decline",
    response_model=ApiResponse[SupervisorConnectionRequestOut],
)
def decline_supervisor_connection_request(
    request_id: uuid.UUID,
    payload: Optional[ConnectionRequestDecisionIn] = None,
    sup_actor: SupervisorActorContext = Depends(get_phd_supervisor),
    db: Session = Depends(get_db),
):
    """Authenticated supervisor declines an incoming connection request."""
    try:
        data = ScholarReviewService.respond_to_connection_request(
            db, sup_actor, request_id, "DECLINED", payload
        )
        return ApiResponse(success=True, message="Connection request declined.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Profile-Editor Scoped Scholar Reviews (edit_session cookie + CSRF)
# ---------------------------------------------------------------------------


def _resolve_editor_supervisor_actor(
    db: Session,
    *,
    edit_session: Optional[str],
    csrf_header: Optional[str],
    require_csrf: bool,
) -> SupervisorActorContext:
    sup, _, _ = _run_editor_call(
        lambda: SupervisorProfileKeyService.authenticate_edit_session(
            db,
            session_token=edit_session,
            csrf_header=csrf_header,
            require_csrf=require_csrf,
        )
    )
    return SupervisorActorContext(
        user=None,  # type: ignore[arg-type]
        user_id=sup.user_id,  # type: ignore[arg-type]
        supervisor=sup,
        supervisor_id=sup.id,
        employee_code=(sup.employee_or_faculty_code or "").strip(),
        display_name=sup.full_name,
    )


@router.get(
    "/public/profile-editor/scholar-reviews/eligible-scholars",
    response_model=ApiResponse[List[EligibleReviewScholarOut]],
)
def list_editor_eligible_review_scholars(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """List verified supervised scholars eligible for Scholar Review attribution inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=False
    )
    data = ScholarReviewService.list_eligible_scholars(db, sup_actor)
    return ApiResponse(success=True, message="Eligible scholars retrieved.", data=data)


@router.get(
    "/public/profile-editor/scholar-reviews",
    response_model=ApiResponse[List[SupervisorScholarReviewOut]],
)
def list_editor_scholar_reviews(
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """List scholar reviews owned by the supervisor in the verified profile-editing session."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=False
    )
    data = ScholarReviewService.list_supervisor_reviews(db, sup_actor)
    return ApiResponse(success=True, message="Scholar reviews retrieved.", data=data)


@router.post(
    "/public/profile-editor/scholar-reviews",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def create_editor_scholar_review(
    payload: SupervisorScholarReviewCreateIn,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Create a written scholar review or YouTube video testimonial inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
    )
    try:
        data = ScholarReviewService.create_review(db, sup_actor, payload)
        return ApiResponse(success=True, message="Scholar review created.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.patch(
    "/public/profile-editor/scholar-reviews/{review_id}",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def update_editor_scholar_review(
    review_id: uuid.UUID,
    payload: SupervisorScholarReviewUpdateIn,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Update an owned scholar review inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
    )
    try:
        data = ScholarReviewService.update_review(db, sup_actor, review_id, payload)
        return ApiResponse(success=True, message="Scholar review updated.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.delete(
    "/public/profile-editor/scholar-reviews/{review_id}",
    response_model=ApiResponse[Optional[dict]],
)
def delete_editor_scholar_review(
    review_id: uuid.UUID,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Delete an owned scholar review inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
    )
    try:
        ScholarReviewService.delete_review(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Scholar review deleted.", data=None)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/public/profile-editor/scholar-reviews/{review_id}/request-consent",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def request_editor_scholar_review_consent(
    review_id: uuid.UUID,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Request scholar consent for an owned review inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
    )
    try:
        data = ScholarReviewService.request_consent(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Consent request sent to scholar.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/public/profile-editor/scholar-reviews/{review_id}/publish",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def publish_editor_scholar_review(
    review_id: uuid.UUID,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Publish a scholar-approved review inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
    )
    try:
        data = ScholarReviewService.publish_review(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Scholar review published.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/public/profile-editor/scholar-reviews/{review_id}/unpublish",
    response_model=ApiResponse[SupervisorScholarReviewOut],
)
def unpublish_editor_scholar_review(
    review_id: uuid.UUID,
    edit_session: Optional[str] = Cookie(default=None, alias=EDIT_SESSION_COOKIE_NAME),
    x_anveshan_edit_csrf: Optional[str] = Header(default=None, alias="X-Anveshan-Edit-Csrf"),
    db: Session = Depends(get_db),
):
    """Unpublish a scholar review inside Update Profile."""
    sup_actor = _resolve_editor_supervisor_actor(
        db, edit_session=edit_session, csrf_header=x_anveshan_edit_csrf, require_csrf=True
    )
    try:
        data = ScholarReviewService.unpublish_review(db, sup_actor, review_id)
        return ApiResponse(success=True, message="Scholar review unpublished.", data=data)
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


# ===========================================================================
# SHODHSETU Bulk Entry & Import Pipeline (Manager-only)
# ===========================================================================


@router.get("/bulk-import/templates/{entity_type}")
def download_bulk_import_template(
    entity_type: str,
    format: str = Query("xlsx", description="Template format: xlsx or json"),
    actor: PhdActorContext = Depends(require_phd_manager),
):
    """Download an entity-specific Excel (.xlsx) template or JSON (.json) sample."""
    _ = actor
    try:
        raw, filename, media_type = generate_template_bytes(
            entity_type.strip().upper(), format
        )
        return Response(
            content=raw,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/bulk-import/preview",
    response_model=ApiResponse[BulkImportPreviewOut],
)
async def preview_bulk_import(
    request: Request,
    entity_type: str = Form(...),
    file: UploadFile = File(...),
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Upload Excel (.xlsx) or JSON (.json) file, validate rows, and persist preview batch."""
    try:
        content = await file.read()
        data = AnveshanBulkImportService.preview_import(
            db,
            entity_type=entity_type,
            filename=file.filename or "upload",
            content_bytes=content,
            content_type=file.content_type,
            actor=actor,
            audit_meta=get_request_audit_meta(request),
        )
        return ApiResponse(
            success=True,
            message="Bulk import preview generated successfully.",
            data=data,
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/bulk-import/batches/{batch_id}/confirm",
    response_model=ApiResponse[BulkImportExecutionOut],
)
def confirm_bulk_import(
    batch_id: uuid.UUID,
    payload: BulkImportConfirmRequest,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Confirm and execute a previewed bulk import batch inside safe row transactions."""
    try:
        data = AnveshanBulkImportService.confirm_import(
            db,
            batch_id=batch_id,
            approve_warnings=payload.approve_warnings,
            actor=actor,
            audit_meta=get_request_audit_meta(request),
        )
        return ApiResponse(
            success=True,
            message="Bulk import executed.",
            data=data,
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/bulk-import/batches",
    response_model=ApiResponse[BulkImportBatchListOut],
)
def list_bulk_import_batches(
    entity_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """List SHODHSETU bulk import batch history."""
    _ = actor
    data = AnveshanBulkImportService.list_batches(
        db, entity_type=entity_type, page=page, page_size=page_size
    )
    return ApiResponse(
        success=True,
        message="Bulk import history retrieved successfully.",
        data=BulkImportBatchListOut(**data),
    )


@router.get(
    "/bulk-import/batches/{batch_id}",
    response_model=ApiResponse[BulkImportBatchDetailOut],
)
def get_bulk_import_batch_detail(
    batch_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Retrieve row-level details for a bulk import batch."""
    _ = actor
    try:
        data = AnveshanBulkImportService.get_batch_detail(db, batch_id)
        return ApiResponse(
            success=True,
            message="Bulk import batch details retrieved.",
            data=data,
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/bulk-import/batches/{batch_id}/error-report")
def download_bulk_import_error_report(
    batch_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    """Download Excel (.xlsx) validation and execution report for a batch."""
    _ = actor
    try:
        batch = AnveshanBulkImportService.get_batch_model(db, batch_id)
        raw, filename = generate_error_report_xlsx(batch)
        return Response(
            content=raw,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except PhdDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
