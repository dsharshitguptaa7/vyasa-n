"""
Super Admin Vice Chancellor (VC) Account Governance Router.
Mounted at `/api/admin/vc` via `app.admin.router`.
All operations strictly require `require_super_admin_user`.
"""
import uuid
from typing import Optional
from fastapi import APIRouter, Body, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, require_super_admin_user
from app.models.user import User
from app.schemas.response import ApiResponse
from app.schemas.vc_admin import (
    VcAccountCreateRequest,
    VcAccountResetCredentialsRequest,
    VcAccountStatusActionRequest,
)
from app.services.vc_admin_service import VcAdminService

vc_admin_router = APIRouter(prefix="/vc", tags=["Vice Chancellor Account Governance"])


def _extract_client_meta(request: Request):
    ip_address = None
    if request and request.client and request.client.host:
        ip_address = "127.0.0.1" if request.client.host == "testclient" else request.client.host
    user_agent = request.headers.get("user-agent", "")[:500] if request else None
    return ip_address, user_agent


@vc_admin_router.get("/accounts", response_model=ApiResponse)
def list_vc_accounts(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_super_admin_user),
):
    """List Vice Chancellor accounts (credentials/hashes are never exposed)."""
    result = VcAdminService.list_vc_accounts(db)
    return ApiResponse(
        success=True,
        message="Vice Chancellor accounts retrieved successfully.",
        data=result.model_dump(),
    )


@vc_admin_router.post("/accounts", response_model=ApiResponse, status_code=status.HTTP_201_CREATED)
def create_vc_account(
    payload: VcAccountCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_super_admin_user),
):
    """Create a Vice Chancellor account exclusively via Super Admin."""
    ip_address, user_agent = _extract_client_meta(request)
    provisioned = VcAdminService.create_vc_account(
        db=db,
        payload=payload,
        actor_user=admin_user,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ApiResponse(
        success=True,
        message=f"Vice Chancellor account '{provisioned.account.login_id}' created successfully.",
        data=provisioned.model_dump(),
    )


@vc_admin_router.patch("/accounts/{user_id}/disable", response_model=ApiResponse)
def disable_vc_account(
    user_id: uuid.UUID,
    request: Request,
    payload: Optional[VcAccountStatusActionRequest] = Body(default=None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_super_admin_user),
):
    """Disable a Vice Chancellor account and immediately invalidate active sessions."""
    ip_address, user_agent = _extract_client_meta(request)
    updated = VcAdminService.disable_vc_account(
        db=db,
        user_id=user_id,
        actor_user=admin_user,
        reason=payload.reason if payload else None,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ApiResponse(
        success=True,
        message=f"Vice Chancellor account '{updated.login_id or updated.email}' has been disabled and all active sessions invalidated.",
        data=updated.model_dump(),
    )


@vc_admin_router.patch("/accounts/{user_id}/reactivate", response_model=ApiResponse)
def reactivate_vc_account(
    user_id: uuid.UUID,
    request: Request,
    payload: Optional[VcAccountStatusActionRequest] = Body(default=None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_super_admin_user),
):
    """Reactivate a previously disabled Vice Chancellor account."""
    ip_address, user_agent = _extract_client_meta(request)
    updated = VcAdminService.reactivate_vc_account(
        db=db,
        user_id=user_id,
        actor_user=admin_user,
        reason=payload.reason if payload else None,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ApiResponse(
        success=True,
        message=f"Vice Chancellor account '{updated.login_id or updated.email}' has been reactivated.",
        data=updated.model_dump(),
    )


@vc_admin_router.post("/accounts/{user_id}/reset-credentials", response_model=ApiResponse)
def reset_vc_credentials(
    user_id: uuid.UUID,
    request: Request,
    payload: Optional[VcAccountResetCredentialsRequest] = Body(default=None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_super_admin_user),
):
    """Reset VC credentials (password and optional Login ID) and immediately invalidate active sessions."""
    ip_address, user_agent = _extract_client_meta(request)
    effective_payload = payload or VcAccountResetCredentialsRequest()
    result = VcAdminService.reset_vc_credentials(
        db=db,
        user_id=user_id,
        payload=effective_payload,
        actor_user=admin_user,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ApiResponse(
        success=True,
        message="Vice Chancellor credentials reset successfully. All prior sessions have been invalidated.",
        data=result.model_dump(),
    )
