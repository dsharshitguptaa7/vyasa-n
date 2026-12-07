import app.models  # Guarantees Base model registry initializes cleanly before router
from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.api.dependencies import get_db, require_super_admin_user
from app.core.registry import get_all_registered_modules
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.schemas.response import ApiResponse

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
