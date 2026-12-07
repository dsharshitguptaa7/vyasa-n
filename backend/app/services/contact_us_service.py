import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timezone import to_ist
from app.models.contact_us import EnquiryStatus, WebsiteContact, WebsiteEnquiry
from app.schemas.contact_us import (
    WebsiteContactCreate,
    WebsiteContactUpdate,
    WebsiteEnquiryCreate,
)
from app.services.audit_service import CentralAuditService
from app.services.notifications.email_service import email_sender_service
from app.services.notifications.email_templates import (
    build_contact_enquiry_acknowledgement_email,
    build_contact_enquiry_admin_notification_email,
)

logger = logging.getLogger("vyasa.contact_us")

DUPLICATE_SUBMISSION_WINDOW_SECONDS = 60


def _resolve_admin_notification_recipients() -> List[str]:
    """Resolve administration notification email recipients from configuration."""
    raw = (settings.CONTACT_US_NOTIFICATION_EMAIL or "").strip()
    if not raw:
        raw = (settings.SUPPORT_CONTACT_EMAIL or "").strip()
    if not raw:
        return []
    return [addr.strip() for addr in raw.split(",") if addr.strip()]


def _format_ist_timestamp(dt: datetime) -> str:
    """Format a datetime in IST for human-readable institutional emails."""
    ist_dt = to_ist(dt)
    return ist_dt.strftime("%d %b %Y, %I:%M %p IST")


def dispatch_enquiry_emails(
    enquiry_id: UUID,
    visitor_name: str,
    visitor_email: str,
    enquiry_subject: str,
    enquiry_message: str,
    submitted_at: datetime,
) -> None:
    """
    Send Visitor Acknowledgement and Administration Notification emails via Brevo.
    Fail-open: exceptions are logged and never propagated to the caller or DB transaction.
    """
    submitted_at_display = _format_ist_timestamp(submitted_at)
    support_email = settings.SUPPORT_CONTACT_EMAIL or "grievance.support@csjmu.ac.in"

    # Email A: Visitor Acknowledgement
    try:
        ack_subject, ack_html, ack_text = build_contact_enquiry_acknowledgement_email(
            visitor_name=visitor_name,
            enquiry_subject=enquiry_subject,
            submitted_at_display=submitted_at_display,
            support_email=support_email,
        )
        ack_result = email_sender_service.send_email(
            to_email=visitor_email,
            subject=ack_subject,
            html_body=ack_html,
            text_body=ack_text,
            tags=["contact-us", "visitor-acknowledgement"],
        )
        if not ack_result.success:
            logger.error(
                "Contact Us visitor acknowledgement email failed for enquiry %s: %s",
                enquiry_id,
                ack_result.error_message,
            )
    except Exception:
        logger.exception(
            "Unexpected error dispatching visitor acknowledgement email for enquiry %s",
            enquiry_id,
        )

    # Email B: Administration Notification
    recipients = _resolve_admin_notification_recipients()
    if not recipients:
        logger.warning(
            "No administration recipient configured for Contact Us enquiry %s notification.",
            enquiry_id,
        )
        return

    portal_base = (settings.PORTAL_BASE_URL or "").strip().rstrip("/")
    admin_url = f"{portal_base}/admin/website/contact-us?tab=enquiries" if portal_base else None

    try:
        admin_subject, admin_html, admin_text = build_contact_enquiry_admin_notification_email(
            visitor_name=visitor_name,
            visitor_email=visitor_email,
            enquiry_subject=enquiry_subject,
            enquiry_message=enquiry_message,
            submitted_at_display=submitted_at_display,
            admin_url=admin_url,
            support_email=support_email,
        )
        for recipient in recipients:
            admin_result = email_sender_service.send_email(
                to_email=recipient,
                subject=admin_subject,
                html_body=admin_html,
                text_body=admin_text,
                tags=["contact-us", "admin-notification"],
            )
            if not admin_result.success:
                logger.error(
                    "Contact Us admin notification email failed for enquiry %s (recipient=%s): %s",
                    enquiry_id,
                    recipient,
                    admin_result.error_message,
                )
    except Exception:
        logger.exception(
            "Unexpected error dispatching admin notification email for enquiry %s",
            enquiry_id,
        )


class ContactUsService:
    """Service layer for public Contact Us and Sadmin Website Contact/Enquiry management."""

    @staticmethod
    def list_public_contacts(db: Session) -> List[WebsiteContact]:
        stmt = (
            select(WebsiteContact)
            .where(WebsiteContact.is_active.is_(True))
            .order_by(WebsiteContact.display_order.asc(), WebsiteContact.created_at.asc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def list_admin_contacts(
        db: Session,
        search: Optional[str] = None,
    ) -> List[WebsiteContact]:
        stmt = select(WebsiteContact)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    WebsiteContact.name.ilike(pattern),
                    WebsiteContact.designation.ilike(pattern),
                    WebsiteContact.email.ilike(pattern),
                )
            )
        stmt = stmt.order_by(WebsiteContact.display_order.asc(), WebsiteContact.created_at.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def create_contact(
        db: Session,
        payload: WebsiteContactCreate,
        actor_user_id: Optional[UUID] = None,
    ) -> WebsiteContact:
        contact = WebsiteContact(
            name=payload.name,
            designation=payload.designation,
            email=str(payload.email),
            is_active=payload.is_active,
            display_order=payload.display_order,
        )
        db.add(contact)
        db.flush()

        CentralAuditService.log(
            db=db,
            module="website_management",
            action="contact_us.contact.created",
            entity_name="WebsiteContact",
            entity_id=str(contact.id),
            actor_user_id=actor_user_id,
            details={"name": contact.name, "email": contact.email, "is_active": contact.is_active},
            fail_silent=True,
        )
        db.commit()
        db.refresh(contact)
        return contact

    @staticmethod
    def update_contact(
        db: Session,
        contact_id: UUID,
        payload: WebsiteContactUpdate,
        actor_user_id: Optional[UUID] = None,
    ) -> WebsiteContact:
        contact = db.get(WebsiteContact, contact_id)
        if not contact:
            raise KeyError("Official contact not found.")

        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(contact, field, value)

        db.flush()
        CentralAuditService.log(
            db=db,
            module="website_management",
            action="contact_us.contact.updated",
            entity_name="WebsiteContact",
            entity_id=str(contact.id),
            actor_user_id=actor_user_id,
            details={"updated_fields": sorted(updates.keys())},
            fail_silent=True,
        )
        db.commit()
        db.refresh(contact)
        return contact

    @staticmethod
    def delete_contact(
        db: Session,
        contact_id: UUID,
        actor_user_id: Optional[UUID] = None,
    ) -> None:
        contact = db.get(WebsiteContact, contact_id)
        if not contact:
            raise KeyError("Official contact not found.")

        deleted_name = contact.name
        deleted_email = contact.email
        db.delete(contact)
        CentralAuditService.log(
            db=db,
            module="website_management",
            action="contact_us.contact.deleted",
            entity_name="WebsiteContact",
            entity_id=str(contact_id),
            actor_user_id=actor_user_id,
            details={"name": deleted_name, "email": deleted_email},
            fail_silent=True,
        )
        db.commit()

    @staticmethod
    def submit_enquiry(
        db: Session,
        payload: WebsiteEnquiryCreate,
    ) -> Tuple[WebsiteEnquiry, bool]:
        """
        Persist a public visitor enquiry with short-window deduplication.
        Returns (enquiry, is_new_record). Duplicate rapid submissions return the
        existing record without triggering duplicate email notifications.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=DUPLICATE_SUBMISSION_WINDOW_SECONDS)
        existing_stmt = (
            select(WebsiteEnquiry)
            .where(
                WebsiteEnquiry.email == str(payload.email),
                WebsiteEnquiry.subject == payload.subject,
                WebsiteEnquiry.message == payload.message,
                WebsiteEnquiry.created_at >= cutoff,
            )
            .order_by(WebsiteEnquiry.created_at.desc())
            .limit(1)
        )
        existing = db.scalars(existing_stmt).first()
        if existing is not None:
            return existing, False

        enquiry = WebsiteEnquiry(
            name=payload.name,
            email=str(payload.email),
            subject=payload.subject,
            message=payload.message,
            status=EnquiryStatus.NEW.value,
        )
        db.add(enquiry)
        db.commit()
        db.refresh(enquiry)
        return enquiry, True

    @staticmethod
    def list_enquiries(
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: Optional[str] = None,
        status_filter: Optional[EnquiryStatus] = None,
        sort_order: str = "desc",
    ) -> Tuple[List[WebsiteEnquiry], int, int]:
        base_stmt = select(WebsiteEnquiry)

        if status_filter is not None:
            base_stmt = base_stmt.where(WebsiteEnquiry.status == status_filter.value)

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            base_stmt = base_stmt.where(
                or_(
                    WebsiteEnquiry.name.ilike(pattern),
                    WebsiteEnquiry.email.ilike(pattern),
                    WebsiteEnquiry.subject.ilike(pattern),
                )
            )

        total = db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0
        new_count = (
            db.scalar(
                select(func.count(WebsiteEnquiry.id)).where(
                    WebsiteEnquiry.status == EnquiryStatus.NEW.value
                )
            )
            or 0
        )

        order_col = (
            WebsiteEnquiry.created_at.asc()
            if sort_order == "asc"
            else WebsiteEnquiry.created_at.desc()
        )
        items_stmt = base_stmt.order_by(order_col).offset(skip).limit(limit)
        items = list(db.scalars(items_stmt).all())
        return items, total, new_count

    @staticmethod
    def get_enquiry(db: Session, enquiry_id: UUID) -> WebsiteEnquiry:
        enquiry = db.get(WebsiteEnquiry, enquiry_id)
        if not enquiry:
            raise KeyError("Enquiry not found.")
        return enquiry

    @staticmethod
    def update_enquiry_status(
        db: Session,
        enquiry_id: UUID,
        new_status: EnquiryStatus,
        actor_user_id: Optional[UUID] = None,
    ) -> WebsiteEnquiry:
        enquiry = db.get(WebsiteEnquiry, enquiry_id)
        if not enquiry:
            raise KeyError("Enquiry not found.")

        old_status = enquiry.status
        enquiry.status = new_status.value
        db.flush()

        CentralAuditService.log(
            db=db,
            module="website_management",
            action="contact_us.enquiry.status_updated",
            entity_name="WebsiteEnquiry",
            entity_id=str(enquiry.id),
            actor_user_id=actor_user_id,
            details={"old_status": old_status, "new_status": new_status.value},
            fail_silent=True,
        )
        db.commit()
        db.refresh(enquiry)
        return enquiry

    @staticmethod
    def delete_enquiry(
        db: Session,
        enquiry_id: UUID,
        actor_user_id: Optional[UUID] = None,
    ) -> None:
        enquiry = db.get(WebsiteEnquiry, enquiry_id)
        if not enquiry:
            raise KeyError("Enquiry not found.")

        db.delete(enquiry)
        CentralAuditService.log(
            db=db,
            module="website_management",
            action="contact_us.enquiry.deleted",
            entity_name="WebsiteEnquiry",
            entity_id=str(enquiry_id),
            actor_user_id=actor_user_id,
            details={"email": enquiry.email, "subject": enquiry.subject},
            fail_silent=True,
        )
        db.commit()
