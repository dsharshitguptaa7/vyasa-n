from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import (
    PaginationQuery,
    get_db,
    get_pagination,
    require_super_admin_user,
)
from app.models.contact_us import EnquiryStatus
from app.models.user import User
from app.schemas.contact_us import (
    WebsiteContactCreate,
    WebsiteContactOut,
    WebsiteContactUpdate,
    WebsiteEnquiryListResponse,
    WebsiteEnquiryOut,
    WebsiteEnquiryStatusUpdate,
)
from app.schemas.response import ApiResponse
from app.services.contact_us_service import ContactUsService

contact_us_admin_router = APIRouter(
    prefix="/contact-us",
    tags=["Sadmin Website Management - Contact Us"],
)


# -----------------------------------------------------------------------------
# Official Contacts Management
# -----------------------------------------------------------------------------


@contact_us_admin_router.get("", response_model=ApiResponse[List[WebsiteContactOut]])
def list_admin_contacts(
    search: Optional[str] = Query(default=None, max_length=150),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Retrieve all configured official contacts (active and inactive) for Sadmin."""
    contacts = ContactUsService.list_admin_contacts(db, search=search)
    return ApiResponse(
        success=True,
        message="Official contacts retrieved successfully.",
        data=[WebsiteContactOut.model_validate(c) for c in contacts],
    )


@contact_us_admin_router.post(
    "",
    response_model=ApiResponse[WebsiteContactOut],
    status_code=status.HTTP_201_CREATED,
)
def create_admin_contact(
    payload: WebsiteContactCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Create a new official contact person."""
    contact = ContactUsService.create_contact(db, payload, actor_user_id=current_user.id)
    return ApiResponse(
        success=True,
        message="Official contact created successfully.",
        data=WebsiteContactOut.model_validate(contact),
    )


@contact_us_admin_router.patch("/{contact_id}", response_model=ApiResponse[WebsiteContactOut])
def update_admin_contact(
    contact_id: UUID,
    payload: WebsiteContactUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Update an existing official contact (details, active status, or display order)."""
    try:
        contact = ContactUsService.update_contact(
            db, contact_id, payload, actor_user_id=current_user.id
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ApiResponse(
        success=True,
        message="Official contact updated successfully.",
        data=WebsiteContactOut.model_validate(contact),
    )


@contact_us_admin_router.delete("/{contact_id}", response_model=ApiResponse[dict])
def delete_admin_contact(
    contact_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Delete an official contact."""
    try:
        ContactUsService.delete_contact(db, contact_id, actor_user_id=current_user.id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ApiResponse(
        success=True,
        message="Official contact deleted successfully.",
        data={"id": str(contact_id)},
    )


# -----------------------------------------------------------------------------
# Visitor Enquiries Management
# -----------------------------------------------------------------------------


@contact_us_admin_router.get(
    "/enquiries",
    response_model=ApiResponse[WebsiteEnquiryListResponse],
)
def list_admin_enquiries(
    pagination: PaginationQuery = Depends(get_pagination),
    search: Optional[str] = Query(default=None, max_length=200),
    status_filter: Optional[EnquiryStatus] = Query(default=None, alias="status"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Retrieve paginated visitor enquiries with search, status filter, and aggregate counts."""
    items, total, new_count = ContactUsService.list_enquiries(
        db=db,
        skip=pagination.skip,
        limit=pagination.limit,
        search=search,
        status_filter=status_filter,
        sort_order=sort_order,
    )
    return ApiResponse(
        success=True,
        message="Enquiries retrieved successfully.",
        data=WebsiteEnquiryListResponse(
            items=[WebsiteEnquiryOut.model_validate(item) for item in items],
            total=total,
            new_count=new_count,
            skip=pagination.skip,
            limit=pagination.limit,
        ),
    )


@contact_us_admin_router.get(
    "/enquiries/{enquiry_id}",
    response_model=ApiResponse[WebsiteEnquiryOut],
)
def get_admin_enquiry(
    enquiry_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Retrieve full details for a single visitor enquiry."""
    try:
        enquiry = ContactUsService.get_enquiry(db, enquiry_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ApiResponse(
        success=True,
        message="Enquiry details retrieved successfully.",
        data=WebsiteEnquiryOut.model_validate(enquiry),
    )


@contact_us_admin_router.patch(
    "/enquiries/{enquiry_id}",
    response_model=ApiResponse[WebsiteEnquiryOut],
)
def update_admin_enquiry_status(
    enquiry_id: UUID,
    payload: WebsiteEnquiryStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Update the status (NEW, IN_PROGRESS, RESOLVED) of a visitor enquiry."""
    try:
        enquiry = ContactUsService.update_enquiry_status(
            db=db,
            enquiry_id=enquiry_id,
            new_status=payload.status,
            actor_user_id=current_user.id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ApiResponse(
        success=True,
        message="Enquiry status updated successfully.",
        data=WebsiteEnquiryOut.model_validate(enquiry),
    )


@contact_us_admin_router.delete(
    "/enquiries/{enquiry_id}",
    response_model=ApiResponse[dict],
)
def delete_admin_enquiry(
    enquiry_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_super_admin_user),
):
    """Delete a visitor enquiry."""
    try:
        ContactUsService.delete_enquiry(db, enquiry_id, actor_user_id=current_user.id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ApiResponse(
        success=True,
        message="Enquiry deleted successfully.",
        data={"id": str(enquiry_id)},
    )
