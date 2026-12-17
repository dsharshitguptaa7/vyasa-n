import app.models  # Guarantees Base model registry initializes cleanly before router
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload
from app.api.dependencies import get_db, require_super_admin_user
from app.core.registry import get_all_registered_modules
from app.core.security import (
    hash_password,
    mask_email,
    validate_password_strength,
    verify_password,
)
from app.models.audit import AuditLog
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.schemas.response import ApiResponse
from app.schemas.user import SAdminPasswordResetRequest

router = APIRouter(prefix="/admin", tags=["Institutional Administration Console"])


@router.get("/status", response_model=ApiResponse)
def get_admin_system_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """
    Returns platform-wide governance metrics for authenticated institutional administrators.
    """
    total_users = db.scalar(select(func.count(User.id))) or 0
    total_roles = db.scalar(select(func.count(Role.id))) or 0
    total_permissions = db.scalar(select(func.count(Permission.id))) or 0
    modules = get_all_registered_modules()

    from app.modules.atharva_veda.nivaran.services.applicant_directory_service import (
        ApplicantDirectoryService,
    )
    registered_applicants = ApplicantDirectoryService.count_registered_applicants(db)

    return ApiResponse(
        success=True,
        message="Institutional administration metrics retrieved successfully.",
        data={
            "total_users": total_users,
            "total_roles": total_roles,
            "total_permissions": total_permissions,
            "total_modules": len(modules),
            "registered_applicants": registered_applicants,
            "admin_user": current_user.email,
        },
    )


@router.get("/modules", response_model=ApiResponse)
def list_admin_modules(
    current_user: User = Depends(require_super_admin_user),
):
    """
    Lists all foundational Veda governance modules with current deployment and availability status.
    """
    modules = get_all_registered_modules()
    return ApiResponse(
        success=True,
        message="Veda governance module registry retrieved.",
        data={"modules": [m.model_dump() for m in modules]},
    )


@router.post("/sadmin/reset-password", response_model=ApiResponse)
def reset_sadmin_password(
    payload: SAdminPasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """
    Controlled password reset for the single authenticated Super Admin account.
    Requires explicit target identification, confirmation, current password verification,
    and institutional password strength compliance.
    """
    if not payload.confirm_reset:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation (confirm_reset=true) is required.",
        )

    normalized_target = payload.target_email.strip().lower()
    normalized_confirm = payload.confirm_target_email.strip().lower()
    if normalized_target != normalized_confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target account identifier and confirmation do not match.",
        )

    if normalized_target != current_user.email.strip().lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Target account does not match the authenticated Super Admin account.",
        )

    if payload.new_password != payload.confirm_new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation password do not match.",
        )

    strength_ok, strength_msg = validate_password_strength(payload.new_password)
    if not strength_ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=strength_msg,
        )

    # Verify exactly one active, non-deleted Super Admin account exists in the database
    sadmin_stmt = (
        select(User)
        .options(joinedload(User.roles))
        .join(User.roles)
        .where(
            func.lower(Role.name) == "super_admin",
            User.is_active.is_(True),
            User.is_deleted.is_(False),
        )
    )
    matched_sadmins = db.execute(sadmin_stmt).unique().scalars().all()
    if len(matched_sadmins) != 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Expected exactly one active Super Admin account; aborting without changes.",
        )

    target_user = matched_sadmins[0]
    if target_user.id != current_user.id or target_user.email.strip().lower() != normalized_target:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Target account verification failed.",
        )

    if not target_user.password_hash or not verify_password(payload.current_password, target_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password verification failed.",
        )

    if verify_password(payload.new_password, target_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from the current password.",
        )

    # Update only password hash and session revocation version
    target_user.password_hash = hash_password(payload.new_password)
    if not verify_password(payload.new_password, target_user.password_hash):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Updated password failed verification check.",
        )

    current_tv = getattr(target_user, "token_version", None)
    target_user.token_version = (current_tv if isinstance(current_tv, int) else 1) + 1

    client_ip = request.client.host if request and request.client else None
    if client_ip == "testclient":
        client_ip = "127.0.0.1"
    user_agent = request.headers.get("user-agent", "")[:500] if request else None

    db.add(
        AuditLog(
            user_id=target_user.id,
            module="governance_identity",
            action="RESET_SUPER_ADMIN_PASSWORD",
            entity_name="User",
            entity_id=str(target_user.id),
            details={
                "email": mask_email(target_user.email),
                "role": "super_admin",
                "token_version": target_user.token_version,
                "reset_by": "ADMIN_API_SADMIN_RESET_PASSWORD",
            },
            ip_address=client_ip,
            user_agent=user_agent,
        )
    )
    db.commit()

    return ApiResponse(
        success=True,
        message="Super Admin password reset successfully. Prior sessions have been invalidated.",
        data={
            "user_id": str(target_user.id),
            "account": mask_email(target_user.email),
            "roles": [r.name for r in target_user.roles],
            "token_version": target_user.token_version,
        },
    )


# Mount Atharva Veda / NIVARAN Configuration Subsystem
from app.admin.atharva_admin_router import atharva_admin_router, list_audit_logs
router.include_router(atharva_admin_router)

# Mount Sama Veda / Research Recognition & Content Management Subsystem
from app.admin.sama_admin_router import sama_admin_router
router.include_router(sama_admin_router)

# Mount Yajur Veda / ANUDAAN Administration & Showcase Subsystem
from app.admin.anudaan_admin_router import anudaan_admin_router
router.include_router(anudaan_admin_router)

# Mount AI Knowledge Centre Subsystem (/admin/knowledge-centre)
from app.modules.knowledge_centre.router import router as knowledge_centre_admin_router
router.include_router(knowledge_centre_admin_router, prefix="/knowledge-centre")

# Mount Vice Chancellor Account Governance Subsystem (/admin/vc)
from app.admin.vc_admin_router import vc_admin_router
router.include_router(vc_admin_router)

# Mount Website Management - Contact Us Subsystem (/admin/contact-us)
from app.admin.contact_us_admin_router import contact_us_admin_router
router.include_router(contact_us_admin_router)

# Top-level platform audit logs route alias
router.add_api_route(
    "/audit-logs",
    list_audit_logs,
    methods=["GET"],
    response_model=ApiResponse,
    summary="Platform-wide Audit Log Explorer",
)
