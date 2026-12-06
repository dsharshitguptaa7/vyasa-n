from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_applicant_user
from app.models.applicant_profile import ApplicantProfile
from app.models.user import User
from app.modules.anveshan.scopus_models import AnveshanScopusProfile
from app.modules.anveshan.scopus_schemas import (
    CandidateScopusSubmitRequest,
    ScholarScopusDetailOut,
    ScholarScopusSummaryOut,
)
from app.modules.anveshan.services.scopus_service import AnveshanScopusService
from app.modules.sama_veda.phd.exceptions import PhdDomainError
from app.schemas.applicant import ApplicantProfileResponse
from app.schemas.response import ApiResponse

router = APIRouter(prefix="/applicant", tags=["Applicant Operations"])


@router.get("/profile", response_model=ApplicantProfileResponse)
def get_applicant_profile(
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
) -> ApplicantProfileResponse:
    """
    Retrieve authenticated applicant's profile and academic assignment details.
    Guarded by authentication and generic 'applicant' platform role.
    Strictly scoped to the calling user's identity.
    """
    stmt = select(ApplicantProfile).where(ApplicantProfile.user_id == current_user.id)
    profile = db.execute(stmt).scalar_one_or_none()
    scopus_prof = db.execute(
        select(AnveshanScopusProfile).where(AnveshanScopusProfile.user_id == current_user.id)
    ).scalar_one_or_none()
    scopus_summary = AnveshanScopusService._to_summary(scopus_prof) if scopus_prof else None

    role_names = [r.name for r in current_user.roles]

    return ApplicantProfileResponse(
        id=profile.id if profile else current_user.id,
        user_id=current_user.id,
        email=current_user.email,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        full_name=f"{current_user.first_name} {current_user.last_name}".strip(),
        phone=current_user.phone,
        roles=role_names,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        phd_registration_number=profile.phd_registration_number if profile else None,
        university_roll_number=profile.university_roll_number if profile else None,
        department=profile.department if profile else None,
        subject_id=profile.subject_id if profile else None,
        subject_name=profile.subject_name if profile else None,
        scopus_author_id=(
            scopus_summary.verified_scopus_id
            or scopus_summary.pending_review_scopus_id
            or scopus_summary.candidate_submitted_scopus_id
            if scopus_summary
            else None
        ),
        scopus_verification_status=scopus_summary.verification_status if scopus_summary else "UNLINKED",
        scopus_summary=scopus_summary.model_dump() if scopus_summary else None,
        created_at=profile.created_at if profile else current_user.created_at,
    )


@router.get("/scopus-profile", response_model=ApiResponse[ScholarScopusDetailOut])
def get_my_scopus_profile(
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """Retrieves the authenticated scholar's stored Scopus link status and synced publications."""
    detail = AnveshanScopusService.get_scholar_scopus_detail(db, current_user.id)
    return ApiResponse(
        success=True,
        message="Scholar Scopus profile retrieved successfully.",
        data=detail,
    )


@router.post("/scopus-id", response_model=ApiResponse[ScholarScopusSummaryOut])
def submit_my_scopus_author_id(
    payload: CandidateScopusSubmitRequest,
    current_user: User = Depends(require_applicant_user),
    db: Session = Depends(get_db),
):
    """
    Allows an authenticated scholar/applicant to submit or request an update to their
    optional Scopus Author ID. Mandatory Manager verification is required before public display,
    and candidate submissions never overwrite an already-verified Scopus Author ID.
    """
    try:
        summary = AnveshanScopusService.candidate_submit_scopus_id(db, current_user, payload)
    except PhdDomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.message,
        ) from exc
    return ApiResponse(
        success=True,
        message="Scopus Author ID submitted for Manager verification.",
        data=summary,
    )
