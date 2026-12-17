"""
FastAPI router for SAMIKSHA Ph.D. Process Management (`/api/modules/sama-veda/phd/*`).
Exposes P2 Foundation endpoints: NIVARAN routing preview, Research Centres, Supervisors,
Candidate Dossiers (create/list/detail/stage-gated update), and Versioned Private Vault Documents.
"""
import math
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.modules.sama_veda.phd.dependencies import (
    PhdActorContext,
    get_phd_actor,
    get_request_audit_meta,
    require_phd_all_actors,
    require_phd_manager,
    require_phd_roles,
)
from app.modules.sama_veda.phd.models.enums import (
    PhdDocumentCategory,
    PhdStep1Status,
    PhdStep2Status,
    PhdWorkflowStage,
)
from app.modules.sama_veda.phd.schemas.candidate import (
    PhdCandidateCreate,
    PhdCandidateDetailOut,
    PhdCandidateSummaryOut,
    PhdCandidateUpdate,
    PhdStageHistoryOut,
)
from app.modules.sama_veda.phd.schemas.common import PhdPaginatedResponse, PhdRoutingSubjectOut
from app.modules.sama_veda.phd.schemas.document import PhdDocumentOut
from app.modules.sama_veda.phd.schemas.registry import (
    PhdResearchCentreCreate,
    PhdResearchCentreDetailOut,
    PhdResearchCentreOut,
    PhdResearchCentreDeleteOut,
    PhdResearchCentreStatusUpdate,
    PhdResearchCentreUpdate,
    PhdSupervisorCreate,
    PhdSupervisorOut,
    PhdSupervisorUpdate,
)
from app.modules.sama_veda.phd.schemas.tracking import (
    PhdCommitteeReviewCreate,
    PhdCommitteeReviewOut,
    PhdDeanRecordCreate,
    PhdDeanRecordOut,
    PhdExpertAssignmentCreate,
    PhdExpertReportUpdate,
    PhdExpertSlotOut,
    PhdInstructionCreate,
    PhdInstructionOut,
    PhdInstructionReplyCreate,
    PhdManagerNoteCreate,
    PhdManualStageUpdateCreate,
    PhdPendencyDashboardOut,
    PhdThesisDispatchCreate,
    PhdVcEofficeOutcomeUpdate,
    PhdVcEofficeRecordCreate,
    PhdVcEofficeRecordOut,
    PhdVivaRecordCreate,
    PhdVivaScheduleOut,
)
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdCandidateService,
    PhdRegistryService,
)
from app.modules.sama_veda.phd.services.document_service import PhdDocumentService
from app.modules.sama_veda.phd.services.pendency_service import PhdPendencyService
from app.modules.sama_veda.phd.services.routing_adapter import (
    PhdRoutingAdapter,
    PhdRoutingSnapshot,
)
from app.modules.sama_veda.phd.services.tracking_service import (
    DEFAULT_OVERDUE_THRESHOLD_DAYS,
    PhdExpertTrackingService,
    PhdInformationSharingService,
    PhdTimelineService,
    build_expert_slots_out,
    get_candidate_tracking_bundle,
)
from app.schemas.response import ApiResponse


router = APIRouter(
    prefix="/phd",
    tags=["Samiksha - Ph.D. Process Management"],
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


def _to_routing_out(snap: Optional[PhdRoutingSnapshot]) -> Optional[PhdRoutingSubjectOut]:
    if snap is None:
        return None
    return PhdRoutingSubjectOut.model_validate(snap)


def _to_candidate_summary(cand, routing: Optional[PhdRoutingSnapshot]) -> PhdCandidateSummaryOut:
    data = PhdCandidateSummaryOut.model_validate(cand)
    data.live_routing = _to_routing_out(routing)
    return data


def _to_candidate_detail(
    cand,
    routing: Optional[PhdRoutingSnapshot],
    bundle: Optional[Dict[str, Any]] = None,
) -> PhdCandidateDetailOut:
    tracking = bundle or {}
    return PhdCandidateDetailOut(
        id=cand.id,
        case_code=cand.case_code,
        registration_number=cand.registration_number,
        enrollment_number=cand.enrollment_number,
        candidate_name=cand.candidate_name,
        candidate_email=cand.candidate_email,
        candidate_phone=cand.candidate_phone,
        subject_id=cand.subject_id,
        subject_name_snapshot=cand.subject_name_snapshot,
        subject_cluster_id_snapshot=cand.subject_cluster_id_snapshot,
        research_centre_id=cand.research_centre_id,
        research_centre_name_snapshot=cand.research_centre_name_snapshot,
        supervisor_id=cand.supervisor_id,
        supervisor_name_snapshot=cand.supervisor_name_snapshot,
        supervisor_email_snapshot=cand.supervisor_email_snapshot,
        supervisor_designation_snapshot=cand.supervisor_designation_snapshot,
        co_supervisor_name=cand.co_supervisor_name,
        admission_batch=cand.admission_batch,
        admission_date=cand.admission_date,
        research_mode=cand.research_mode,
        thesis_title=cand.thesis_title,
        workflow_stage=cand.workflow_stage,
        step1_status=cand.step1_status,
        step2_status=cand.step2_status,
        thesis_sent_date=cand.thesis_sent_date,
        is_cancelled=cand.is_cancelled,
        version=cand.version,
        created_at=cand.created_at,
        updated_at=cand.updated_at,
        live_routing=_to_routing_out(routing),
        thesis_dispatch_reference=cand.thesis_dispatch_reference,
        thesis_dispatch_remarks=cand.thesis_dispatch_remarks,
        thesis_dispatch_document_id=cand.thesis_dispatch_document_id,
        cancelled_at=cand.cancelled_at,
        cancellation_reason=cand.cancellation_reason,
        closed_at=cand.closed_at,
        created_by_user_id=cand.created_by_user_id,
        updated_by_user_id=cand.updated_by_user_id,
        stage_history=[PhdStageHistoryOut.model_validate(h) for h in (cand.stage_history or [])],
        documents=[PhdDocumentOut.model_validate(d) for d in (cand.documents or [])],
        committee_reviews=[
            PhdCommitteeReviewOut.model_validate(r)
            for r in tracking.get("committee_reviews", [])
        ],
        dean_records=[
            PhdDeanRecordOut.model_validate(r) for r in tracking.get("dean_records", [])
        ],
        vc_eoffice_records=[
            PhdVcEofficeRecordOut.model_validate(r)
            for r in tracking.get("vc_eoffice_records", [])
        ],
        expert_slots=tracking.get("expert_slots", []),
        viva_schedules=[
            PhdVivaScheduleOut.model_validate(v) for v in tracking.get("viva_schedules", [])
        ],
        instructions=[
            PhdInstructionOut.model_validate(i) for i in tracking.get("instructions", [])
        ],
    )


# ============================================================================
# 1. LIVE SUBJECT -> CLUSTER -> ASSISTANT DEAN ROUTING (REUSES NIVARAN)
# ============================================================================


@router.get("/routing/subjects", response_model=ApiResponse[List[PhdRoutingSubjectOut]])
def list_phd_routing_subjects(
    active_only: bool = Query(True),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Lists canonical VYASA NIVARAN subjects along with live cluster & Assistant Dean routing status."""
    items = [
        PhdRoutingSubjectOut.model_validate(s)
        for s in PhdRoutingAdapter.list_subjects_with_routing(db, active_only=active_only, actor=actor)
    ]
    return ApiResponse(
        success=True,
        message="Ph.D. subject routing matrix retrieved successfully.",
        data=items,
    )


@router.get("/routing/subjects/{subject_id}", response_model=ApiResponse[PhdRoutingSubjectOut])
def resolve_phd_subject_routing(
    subject_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    """Resolves live NIVARAN routing chain for a single Subject UUID."""
    snap = PhdRoutingAdapter.resolve_subject_routing(db, subject_id)
    if actor.is_assistant_dean and (
        snap.cluster_id is None or snap.cluster_id not in actor.assigned_cluster_ids
    ):
        # Enforce Assistant Dean cluster isolation consistently on routing inspection
        from app.modules.sama_veda.phd.exceptions import PhdPermissionError

        raise PhdPermissionError(
            "Subject belongs to a cluster outside your Assistant Dean jurisdiction."
        )
    return ApiResponse(
        success=True,
        message="Subject routing status resolved successfully.",
        data=PhdRoutingSubjectOut.model_validate(snap),
    )


# ============================================================================
# 2. INTERNAL MASTER REGISTRIES: RESEARCH CENTRES & SUPERVISORS
# ============================================================================


@router.get("/research-centres", response_model=ApiResponse[PhdPaginatedResponse[PhdResearchCentreOut]])
def list_research_centres(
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
    out = PhdRegistryService.serialize_research_centres(db, items)
    return ApiResponse(
        success=True,
        message="Research centres retrieved successfully.",
        data=_paginated_envelope(out, total, page, page_size),
    )


@router.get("/research-centres/{centre_id}", response_model=ApiResponse[PhdResearchCentreDetailOut])
def get_research_centre_detail(
    centre_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    detail = PhdRegistryService.get_research_centre_detail(db, centre_id)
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
def create_research_centre(
    payload: PhdResearchCentreCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    rc = PhdRegistryService.create_research_centre(db, payload, actor, get_request_audit_meta(request))
    return ApiResponse(
        success=True,
        message="Research centre registered successfully.",
        data=PhdRegistryService.serialize_research_centres(db, [rc])[0],
    )


@router.patch("/research-centres/{centre_id}", response_model=ApiResponse[PhdResearchCentreOut])
def update_research_centre(
    centre_id: uuid.UUID,
    payload: PhdResearchCentreUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    rc = PhdRegistryService.update_research_centre(
        db, centre_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Research centre updated successfully.",
        data=PhdRegistryService.serialize_research_centres(db, [rc])[0],
    )


@router.patch("/research-centres/{centre_id}/status", response_model=ApiResponse[PhdResearchCentreOut])
def set_research_centre_status(
    centre_id: uuid.UUID,
    payload: PhdResearchCentreStatusUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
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
def delete_research_centre(
    centre_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    result = PhdRegistryService.delete_research_centre(
        db, centre_id, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message=result["message"],
        data=PhdResearchCentreDeleteOut(**result),
    )


@router.get("/supervisors", response_model=ApiResponse[PhdPaginatedResponse[PhdSupervisorOut]])
def list_supervisors(
    active_only: bool = Query(True),
    subject_id: Optional[uuid.UUID] = Query(None),
    research_centre_id: Optional[uuid.UUID] = Query(None),
    campus: Optional[str] = Query(None, max_length=120),
    search: Optional[str] = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    items, total = PhdRegistryService.list_supervisors(
        db,
        active_only=active_only,
        subject_id=subject_id,
        research_centre_id=research_centre_id,
        campus=campus,
        search=search,
        page=page,
        page_size=page_size,
    )
    out = PhdRegistryService.serialize_supervisors(db, items)
    return ApiResponse(
        success=True,
        message="Supervisors retrieved successfully.",
        data=_paginated_envelope(out, total, page, page_size),
    )


@router.get("/supervisors/{supervisor_id}", response_model=ApiResponse[PhdSupervisorOut])
def get_supervisor_detail(
    supervisor_id: uuid.UUID,
    actor: PhdActorContext = Depends(require_phd_all_actors),
    db: Session = Depends(get_db),
):
    detail = PhdRegistryService.get_supervisor_detail(db, supervisor_id)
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
def create_supervisor(
    payload: PhdSupervisorCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    sup = PhdRegistryService.create_supervisor(db, payload, actor, get_request_audit_meta(request))
    return ApiResponse(
        success=True,
        message="Supervisor registered successfully.",
        data=PhdRegistryService.serialize_supervisors(db, [sup])[0],
    )


@router.patch("/supervisors/{supervisor_id}", response_model=ApiResponse[PhdSupervisorOut])
def update_supervisor(
    supervisor_id: uuid.UUID,
    payload: PhdSupervisorUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    sup = PhdRegistryService.update_supervisor(
        db, supervisor_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Supervisor updated successfully.",
        data=PhdRegistryService.serialize_supervisors(db, [sup])[0],
    )


# ============================================================================
# 3. INTERNAL PH.D. CANDIDATE DOSSIERS
# ============================================================================


@router.get("/candidates", response_model=ApiResponse[PhdPaginatedResponse[PhdCandidateSummaryOut]])
def list_candidates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=120),
    workflow_stage: Optional[PhdWorkflowStage] = Query(None),
    step1_status: Optional[PhdStep1Status] = Query(None),
    step2_status: Optional[PhdStep2Status] = Query(None),
    subject_id: Optional[uuid.UUID] = Query(None),
    cluster_id: Optional[uuid.UUID] = Query(None),
    admission_batch: Optional[str] = Query(None, max_length=60),
    actor: PhdActorContext = Depends(get_phd_actor),
    db: Session = Depends(get_db),
):
    rows, total = PhdCandidateService.list_candidates(
        db,
        actor,
        page=page,
        page_size=page_size,
        search=search,
        workflow_stage=workflow_stage,
        step1_status=step1_status,
        step2_status=step2_status,
        subject_id=subject_id,
        cluster_id=cluster_id,
        admission_batch=admission_batch,
    )
    out = [_to_candidate_summary(cand, routing) for cand, routing in rows]
    return ApiResponse(
        success=True,
        message="Ph.D. candidate dossiers retrieved successfully.",
        data=_paginated_envelope(out, total, page, page_size),
    )


@router.post(
    "/candidates",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdCandidateDetailOut],
)
def create_candidate(
    payload: PhdCandidateCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    cand, routing = PhdCandidateService.create_candidate(
        db, payload, actor, get_request_audit_meta(request)
    )
    detailed = PhdCandidateService.reload_relations_for_response(db, cand)
    bundle = get_candidate_tracking_bundle(db, detailed)
    return ApiResponse(
        success=True,
        message="Ph.D. candidate dossier registered in QC_DRAFT.",
        data=_to_candidate_detail(detailed, routing, bundle),
    )


@router.get("/candidates/{candidate_id}", response_model=ApiResponse[PhdCandidateDetailOut])
def get_candidate_detail(
    candidate_id: uuid.UUID,
    actor: PhdActorContext = Depends(get_phd_actor),
    db: Session = Depends(get_db),
):
    cand, routing = PhdCandidateService.get_candidate_detail(db, candidate_id, actor)
    bundle = get_candidate_tracking_bundle(db, cand)
    return ApiResponse(
        success=True,
        message="Ph.D. candidate dossier retrieved successfully.",
        data=_to_candidate_detail(cand, routing, bundle),
    )


@router.patch("/candidates/{candidate_id}", response_model=ApiResponse[PhdCandidateDetailOut])
def update_candidate_metadata(
    candidate_id: uuid.UUID,
    payload: PhdCandidateUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    cand, routing = PhdCandidateService.update_candidate_metadata(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    detailed = PhdCandidateService.reload_relations_for_response(db, cand)
    bundle = get_candidate_tracking_bundle(db, detailed)
    return ApiResponse(
        success=True,
        message="Ph.D. candidate metadata updated successfully.",
        data=_to_candidate_detail(detailed, routing, bundle),
    )


# ============================================================================
# 4. VERSIONED PRIVATE VAULT DOCUMENTS
# ============================================================================


@router.get("/candidates/{candidate_id}/documents", response_model=ApiResponse[List[PhdDocumentOut]])
def list_candidate_documents(
    candidate_id: uuid.UUID,
    category: Optional[PhdDocumentCategory] = Query(None),
    current_only: bool = Query(False),
    actor: PhdActorContext = Depends(get_phd_actor),
    db: Session = Depends(get_db),
):
    docs = PhdDocumentService.list_documents(
        db,
        candidate_id=candidate_id,
        actor=actor,
        category=category,
        current_only=current_only,
    )
    return ApiResponse(
        success=True,
        message="Candidate vault documents retrieved successfully.",
        data=[PhdDocumentOut.model_validate(d) for d in docs],
    )


@router.post(
    "/candidates/{candidate_id}/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdDocumentOut],
)
def upload_candidate_document(
    candidate_id: uuid.UUID,
    request: Request,
    category: PhdDocumentCategory = Form(...),
    document_group_key: str = Form(..., min_length=2, max_length=120),
    title: str = Form(..., min_length=2, max_length=255),
    file: UploadFile = File(...),
    actor: PhdActorContext = Depends(require_phd_roles("MANAGER", "ASSISTANT_DEAN", "DEAN")),
    db: Session = Depends(get_db),
):
    doc = PhdDocumentService.upload_document(
        db,
        candidate_id=candidate_id,
        category=category,
        document_group_key=document_group_key,
        title=title,
        upload_file=file,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    return ApiResponse(
        success=True,
        message="Document uploaded and versioned securely.",
        data=PhdDocumentOut.model_validate(doc),
    )


@router.get("/candidates/{candidate_id}/documents/{document_id}/download")
def download_candidate_document(
    candidate_id: uuid.UUID,
    document_id: uuid.UUID,
    request: Request,
    actor: PhdActorContext = Depends(get_phd_actor),
    db: Session = Depends(get_db),
):
    payload = PhdDocumentService.prepare_document_download(
        db,
        candidate_id=candidate_id,
        document_id=document_id,
        actor=actor,
        audit_meta=get_request_audit_meta(request),
    )
    headers = {
        "Content-Disposition": f'attachment; filename="{payload.safe_download_filename}"',
        "X-Content-Type-Options": "nosniff",
    }
    if payload.file_path is not None:
        return FileResponse(
            path=str(payload.file_path),
            media_type=payload.document.mime_type,
            filename=payload.safe_download_filename,
            headers=headers,
        )
    return Response(
        content=payload.content_bytes or b"",
        media_type=payload.document.mime_type,
        headers=headers,
    )


# ============================================================================
# 5. MANUAL PROCESS TIMELINE & EXTERNAL MILESTONE RECORDING
# ============================================================================


@router.post(
    "/candidates/{candidate_id}/timeline/events",
    response_model=ApiResponse[PhdCandidateDetailOut],
)
def record_manual_stage_update(
    candidate_id: uuid.UUID,
    payload: PhdManualStageUpdateCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    cand = PhdTimelineService.record_manual_stage_update(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    detailed = PhdCandidateService.reload_relations_for_response(db, cand)
    routing = PhdRoutingAdapter.resolve_subject_routing(db, detailed.subject_id)
    bundle = get_candidate_tracking_bundle(db, detailed)
    return ApiResponse(
        success=True,
        message=f"Process stage updated to {detailed.workflow_stage}.",
        data=_to_candidate_detail(detailed, routing, bundle),
    )


@router.post(
    "/candidates/{candidate_id}/timeline/committee-reviews",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdCommitteeReviewOut],
)
def record_committee_review(
    candidate_id: uuid.UUID,
    payload: PhdCommitteeReviewCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    review = PhdTimelineService.record_committee_review(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="RAC/Committee evaluation record logged.",
        data=PhdCommitteeReviewOut.model_validate(review),
    )


@router.post(
    "/candidates/{candidate_id}/timeline/dean-records",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdDeanRecordOut],
)
def record_dean_scrutiny(
    candidate_id: uuid.UUID,
    payload: PhdDeanRecordCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_roles("MANAGER", "DEAN")),
    db: Session = Depends(get_db),
):
    rec = PhdTimelineService.record_dean_scrutiny(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Dean scrutiny record saved.",
        data=PhdDeanRecordOut.model_validate(rec),
    )


@router.post(
    "/candidates/{candidate_id}/timeline/vc-eoffice",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdVcEofficeRecordOut],
)
def record_vc_eoffice(
    candidate_id: uuid.UUID,
    payload: PhdVcEofficeRecordCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_roles("MANAGER", "DEAN")),
    db: Session = Depends(get_db),
):
    rec = PhdTimelineService.record_vc_eoffice(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="VC e-Office round recorded.",
        data=PhdVcEofficeRecordOut.model_validate(rec),
    )


@router.patch(
    "/candidates/{candidate_id}/timeline/vc-eoffice/{round_id}",
    response_model=ApiResponse[PhdVcEofficeRecordOut],
)
def update_vc_eoffice_outcome(
    candidate_id: uuid.UUID,
    round_id: uuid.UUID,
    payload: PhdVcEofficeOutcomeUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_roles("MANAGER", "DEAN")),
    db: Session = Depends(get_db),
):
    rec = PhdTimelineService.update_vc_eoffice_outcome(
        db, candidate_id, round_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="VC e-Office outcome updated.",
        data=PhdVcEofficeRecordOut.model_validate(rec),
    )


# ============================================================================
# 6. THESIS DISPATCH, 3-EXPERT EVALUATION TRACKING & VIVA RECORDING
# ============================================================================


@router.post(
    "/candidates/{candidate_id}/dispatch",
    response_model=ApiResponse[PhdCandidateDetailOut],
)
def record_thesis_dispatch(
    candidate_id: uuid.UUID,
    payload: PhdThesisDispatchCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    cand = PhdExpertTrackingService.record_thesis_dispatch(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    detailed = PhdCandidateService.reload_relations_for_response(db, cand)
    routing = PhdRoutingAdapter.resolve_subject_routing(db, detailed.subject_id)
    bundle = get_candidate_tracking_bundle(db, detailed)
    return ApiResponse(
        success=True,
        message="Thesis dispatch details recorded.",
        data=_to_candidate_detail(detailed, routing, bundle),
    )


@router.post(
    "/candidates/{candidate_id}/experts",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[List[PhdExpertSlotOut]],
)
def assign_or_replace_expert(
    candidate_id: uuid.UUID,
    payload: PhdExpertAssignmentCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    PhdExpertTrackingService.assign_or_replace_expert(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    slots = build_expert_slots_out(db, candidate_id)
    return ApiResponse(
        success=True,
        message=f"External expert slot {payload.slot_number} recorded.",
        data=slots,
    )


@router.patch(
    "/candidates/{candidate_id}/experts/{assignment_id}/report",
    response_model=ApiResponse[List[PhdExpertSlotOut]],
)
def update_expert_report(
    candidate_id: uuid.UUID,
    assignment_id: uuid.UUID,
    payload: PhdExpertReportUpdate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    PhdExpertTrackingService.update_expert_report(
        db, candidate_id, assignment_id, payload, actor, get_request_audit_meta(request)
    )
    slots = build_expert_slots_out(db, candidate_id)
    return ApiResponse(
        success=True,
        message="Expert evaluation report status updated.",
        data=slots,
    )


@router.post(
    "/candidates/{candidate_id}/viva",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdVivaScheduleOut],
)
def record_viva_schedule(
    candidate_id: uuid.UUID,
    payload: PhdVivaRecordCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    viva = PhdExpertTrackingService.record_viva(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="VIVA examination schedule recorded.",
        data=PhdVivaScheduleOut.model_validate(viva),
    )


# ============================================================================
# 7. AUTHORITY INFORMATION SHARING (INSTRUCTIONS & MANAGER NOTES)
# ============================================================================


@router.post(
    "/candidates/{candidate_id}/instructions",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdInstructionOut],
)
def issue_authority_instruction(
    candidate_id: uuid.UUID,
    payload: PhdInstructionCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_roles("DEAN")),
    db: Session = Depends(get_db),
):
    directive = PhdInformationSharingService.issue_instruction(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Dean instruction recorded on candidate dossier.",
        data=PhdInstructionOut.model_validate(directive),
    )


@router.post(
    "/instructions/{instruction_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdInstructionOut],
)
def reply_to_authority_instruction(
    instruction_id: uuid.UUID,
    payload: PhdInstructionReplyCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_roles("DEAN", "ASSISTANT_DEAN")),
    db: Session = Depends(get_db),
):
    directive = PhdInformationSharingService.add_instruction_reply(
        db, instruction_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Instruction response recorded.",
        data=PhdInstructionOut.model_validate(directive),
    )


@router.post(
    "/candidates/{candidate_id}/notes",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[PhdStageHistoryOut],
)
def record_manager_note(
    candidate_id: uuid.UUID,
    payload: PhdManagerNoteCreate,
    request: Request,
    actor: PhdActorContext = Depends(require_phd_manager),
    db: Session = Depends(get_db),
):
    entry = PhdInformationSharingService.record_manager_note(
        db, candidate_id, payload, actor, get_request_audit_meta(request)
    )
    return ApiResponse(
        success=True,
        message="Process note added to dossier timeline.",
        data=PhdStageHistoryOut.model_validate(entry),
    )


# ============================================================================
# 8. PENDENCY DASHBOARD TELEMETRY
# ============================================================================


@router.get("/dashboard/pendency", response_model=ApiResponse[PhdPendencyDashboardOut])
def get_pendency_dashboard(
    overdue_threshold_days: int = Query(DEFAULT_OVERDUE_THRESHOLD_DAYS, ge=1, le=365),
    actor: PhdActorContext = Depends(get_phd_actor),
    db: Session = Depends(get_db),
):
    dashboard = PhdPendencyService.get_pendency_dashboard(
        db, actor, overdue_threshold_days=overdue_threshold_days
    )
    return ApiResponse(
        success=True,
        message="Ph.D. process pendency telemetry retrieved.",
        data=dashboard,
    )
