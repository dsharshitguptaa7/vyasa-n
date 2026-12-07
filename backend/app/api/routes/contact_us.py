from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.config import settings
from app.modules.phd_rag.rate_limiter import (
    InMemorySlidingWindowRateLimiter,
    resolve_client_ip,
)
from app.schemas.contact_us import (
    PublicWebsiteContactOut,
    PublicWebsiteEnquiryReceipt,
    WebsiteEnquiryCreate,
)
from app.schemas.response import ApiResponse
from app.services.contact_us_service import ContactUsService, dispatch_enquiry_emails

router = APIRouter(prefix="/public/contact-us", tags=["Public Contact Us"])

contact_us_rate_limiter = InMemorySlidingWindowRateLimiter()


def check_contact_us_rate_limit(request: Request) -> None:
    """Enforce per-IP sliding-window rate limiting on public enquiry submissions."""
    client_ip = resolve_client_ip(request)
    allowed, retry_after = contact_us_rate_limiter.is_allowed(
        key=f"contact_enquiry:{client_ip}",
        limit=settings.CONTACT_US_RATE_LIMIT_PER_MINUTE,
        window=settings.CONTACT_US_RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many enquiry submissions. Please wait a moment before trying again.",
            headers={"Retry-After": str(retry_after)},
        )


@router.get("", response_model=ApiResponse[List[PublicWebsiteContactOut]])
def get_public_contacts(db: Session = Depends(get_db)):
    """
    Retrieve active official VYASAᴺ contact persons ordered by configured display order.
    Publicly accessible without authentication.
    """
    contacts = ContactUsService.list_public_contacts(db)
    data = [PublicWebsiteContactOut.model_validate(c) for c in contacts]
    return ApiResponse(
        success=True,
        message="Official contacts retrieved successfully.",
        data=data,
    )


@router.post(
    "/enquiries",
    response_model=ApiResponse[PublicWebsiteEnquiryReceipt],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(check_contact_us_rate_limit)],
)
def submit_public_enquiry(
    payload: WebsiteEnquiryCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Submit a visitor enquiry from the public Contact Us page.
    Protected by rate limiting, server-side validation, honeypot check, and short-window deduplication.
    """
    if payload.website and payload.website.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid enquiry submission.",
        )

    enquiry, is_new = ContactUsService.submit_enquiry(db, payload)

    if is_new:
        background_tasks.add_task(
            dispatch_enquiry_emails,
            enquiry_id=enquiry.id,
            visitor_name=enquiry.name,
            visitor_email=enquiry.email,
            enquiry_subject=enquiry.subject,
            enquiry_message=enquiry.message,
            submitted_at=enquiry.created_at,
        )

    receipt = PublicWebsiteEnquiryReceipt(
        id=enquiry.id,
        subject=enquiry.subject,
        submitted_at=enquiry.created_at,
    )
    return ApiResponse(
        success=True,
        message="Your enquiry has been submitted successfully. Thank you for contacting VYASAᴺ.",
        data=receipt,
    )
