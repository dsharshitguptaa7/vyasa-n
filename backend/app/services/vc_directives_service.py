"""
VC Directives & Two-Way Executive Communications Service (Phase 2B).

GOVERNANCE INVARIANTS:
- Strictly independent of grievance/application ownership and routing.
- NEVER imports or invokes DynamicRoutingEngine or mutates case assignments.
- Only Vice Chancellor (`vice_chancellor`) can initiate and terminate conversations.
- Only conversation participants (`vc_user_id` or `participant_user_id`) may access
  messages, send replies (while non-terminated), or download private attachments.
- Super Admin cannot impersonate VC or authority inside directive conversations.
- Terminated conversations are permanently immutable and read-only; no deletions exist.
"""
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.storage import (
    DEFAULT_ALLOWED_MIME_TYPES,
    DEFAULT_MAX_UPLOAD_BYTES,
    StorageError,
    StorageFileNotFoundError,
    StorageInvalidFileTypeError,
    StoragePathTraversalError,
    StorageSizeLimitError,
    infer_mime_type,
    sanitize_filename,
    storage_service,
)
from app.core.timezone import now_ist
from app.models.role import Role
from app.models.user import User
from app.models.vc_directive import (
    VcDirectiveAttachment,
    VcDirectiveConversation,
    VcDirectiveDeliveryStatus,
    VcDirectiveMessage,
    VcDirectiveMessageType,
    VcDirectiveStatus,
)
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.schemas.notification import NotificationEventPayload
from app.schemas.vc_directive import (
    EligibleAuthorityItem,
    EligibleAuthorityListResponse,
    VcDirectiveAttachmentOut,
    VcDirectiveConversationDetail,
    VcDirectiveConversationListResponse,
    VcDirectiveConversationSummary,
    VcDirectiveCreatePayload,
    VcDirectiveMessageOut,
)
from app.services.audit_service import CentralAuditService
from app.services.notifications.engine import engine as notification_engine
from app.services.vc_directives_ws import vc_directives_ws_manager

logger = logging.getLogger("vyasa.vc.directives")

MAX_ATTACHMENTS_PER_MESSAGE = 5
ALLOWED_DIRECTIVE_EXTENSIONS: Set[str] = {
    ".pdf",
    ".docx",
    ".pptx",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".txt",
}
ALLOWED_DIRECTIVE_MIME_TYPES: Set[str] = set(DEFAULT_ALLOWED_MIME_TYPES)

ELIGIBLE_CROSS_PILLAR_ROLES: Set[str] = {
    "dean_rd",
    "registrar",
    "sama_content_admin",
    "sama_content_editor",
    "anudaan_admin",
    "anudaan_finance_officer",
    "anudaan_gallery_editor",
}

ELIGIBLE_PLATFORM_AUTHORITY_ROLES: Set[str] = {
    *ELIGIBLE_CROSS_PILLAR_ROLES,
    "dean",
    "associate_dean",
    "assistant_dean",
    "manager",
}

ROLE_PILLAR_MAP: Dict[str, Tuple[str, str]] = {
    "sama_content_admin": ("Sama Veda — SAMIKSHA", "Sama Veda Content Admin"),
    "sama_content_editor": ("Sama Veda — SAMIKSHA", "Sama Veda Content Editor"),
    "anudaan_admin": ("Yajur Veda — ANUDAAN", "ANUDAAN Administrator"),
    "anudaan_finance_officer": ("Yajur Veda — ANUDAAN", "ANUDAAN Finance Officer"),
    "anudaan_gallery_editor": ("Yajur Veda — ANUDAAN", "ANUDAAN Gallery Editor"),
    "dean": ("Institutional Governance", "Dean"),
    "dean_rd": ("Research & Development", "Dean – R&D"),
    "associate_dean": ("Atharva Veda — NIVARAN", "Associate Dean"),
    "assistant_dean": ("Atharva Veda — NIVARAN", "Assistant Dean"),
    "manager": ("Atharva Veda — NIVARAN", "Grievance Manager"),
    "registrar": ("University Administration", "Registrar"),
    "authority": ("Institutional Governance", "Institutional Authority"),
}

NIVARAN_ROLE_LABELS: Dict[str, str] = {
    "DEAN": "Dean",
    "ASSOCIATE_DEAN": "Associate Dean",
    "ASSISTANT_DEAN": "Assistant Dean",
    "MANAGER": "Grievance Manager",
    "GUEST_MEMBER": "Committee Guest Member",
}


def _user_full_name(user: User) -> str:
    first = (getattr(user, "first_name", "") or "").strip()
    last = (getattr(user, "last_name", "") or "").strip()
    if last == "-":
        last = ""
    full = f"{first} {last}".strip()
    return full or user.email


def _is_vc_user(user: User) -> bool:
    return any(r.name.lower() == "vice_chancellor" for r in (getattr(user, "roles", None) or []))


def _resolve_authority_metadata(
    user: User,
    nivaran_auth: Optional[NivaranAuthority],
) -> Optional[EligibleAuthorityItem]:
    """
    Resolves whether a user is an eligible active institutional authority.
    Reuses the canonical NivaranAuthority source (matching Super Admin Authority Management)
    for NIVARAN authorities, plus explicit cross-pillar domain roles (SAMA, ANUDAAN, Registrar).
    Strictly excludes applicants, Super Admins, Administrators, Vice Chancellors, deactivated
    authorities, bare generic 'authority' accounts without an active appointment, and inactive/deleted users.
    """
    if not user or not user.is_active or getattr(user, "is_deleted", False):
        return None

    role_names = {r.name.lower() for r in (getattr(user, "roles", None) or [])}
    if {"super_admin", "vice_chancellor", "administrator"} & role_names:
        return None

    if nivaran_auth and nivaran_auth.is_active:
        role_val = nivaran_auth.role.value if hasattr(nivaran_auth.role, "value") else str(nivaran_auth.role)
        return EligibleAuthorityItem(
            user_id=user.id,
            authority_id=nivaran_auth.id,
            name=nivaran_auth.name_snapshot or _user_full_name(user),
            email=nivaran_auth.email_snapshot or user.email,
            role=role_val,
            role_label=NIVARAN_ROLE_LABELS.get(role_val.upper(), role_val.replace("_", " ").title()),
            designation=nivaran_auth.designation,
            department=nivaran_auth.department,
            pillar="Atharva Veda — NIVARAN",
            is_active=True,
        )

    # If a NivaranAuthority appointment exists and was deactivated in Super Admin,
    # do not leak the account back via NIVARAN fallback roles; only allow distinct cross-pillar roles.
    candidate_roles = (
        ELIGIBLE_CROSS_PILLAR_ROLES
        if (nivaran_auth is not None and not nivaran_auth.is_active)
        else ELIGIBLE_PLATFORM_AUTHORITY_ROLES
    )
    matching_roles = [r for r in candidate_roles if r in role_names]
    if not matching_roles:
        return None

    # Prefer specific domain role order
    priority_order = [
        "dean_rd",
        "dean",
        "registrar",
        "sama_content_admin",
        "sama_content_editor",
        "anudaan_admin",
        "anudaan_finance_officer",
        "anudaan_gallery_editor",
        "associate_dean",
        "assistant_dean",
        "manager",
    ]
    selected_role = next((r for r in priority_order if r in matching_roles), matching_roles[0])
    pillar_name, role_label = ROLE_PILLAR_MAP.get(
        selected_role, ("Institutional Governance", selected_role.replace("_", " ").title())
    )

    return EligibleAuthorityItem(
        user_id=user.id,
        authority_id=None,
        name=_user_full_name(user),
        email=user.email,
        role=selected_role.upper(),
        role_label=role_label,
        designation=role_label,
        department=None,
        pillar=pillar_name,
        is_active=True,
    )


def _to_attachment_out(att: VcDirectiveAttachment) -> VcDirectiveAttachmentOut:
    return VcDirectiveAttachmentOut(
        id=att.id,
        conversation_id=att.conversation_id,
        message_id=att.message_id,
        uploaded_by_user_id=att.uploaded_by_user_id,
        original_filename=att.original_filename,
        mime_type=att.mime_type,
        file_size_bytes=att.file_size_bytes,
        content_hash=att.content_hash,
        created_at=att.created_at,
    )


def _to_message_out(
    msg: VcDirectiveMessage,
    attachments: Optional[List[VcDirectiveAttachment]] = None,
) -> VcDirectiveMessageOut:
    att_list = attachments if attachments is not None else list(getattr(msg, "attachments", []) or [])
    return VcDirectiveMessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        sender_user_id=msg.sender_user_id,
        sender_role_label=msg.sender_role_label,
        sender_name_snapshot=msg.sender_name_snapshot,
        message_text=msg.message_text,
        message_type=msg.message_type,
        delivery_status=msg.delivery_status,
        delivered_at=msg.delivered_at,
        read_at=msg.read_at,
        created_at=msg.created_at,
        attachments=[_to_attachment_out(a) for a in att_list],
    )


def _to_conversation_summary(
    conv: VcDirectiveConversation,
    viewer_user_id: uuid.UUID,
    vc_name: str,
) -> VcDirectiveConversationSummary:
    msgs = list(getattr(conv, "messages", []) or [])
    unread_count = sum(
        1
        for m in msgs
        if m.sender_user_id != viewer_user_id
        and m.delivery_status != VcDirectiveDeliveryStatus.READ.value
        and m.message_type != VcDirectiveMessageType.SYSTEM_TERMINATION.value
    )
    last_preview = msgs[-1].message_text[:140] if msgs else None

    return VcDirectiveConversationSummary(
        id=conv.id,
        directive_code=conv.directive_code,
        vc_user_id=conv.vc_user_id,
        vc_name=vc_name,
        participant_user_id=conv.participant_user_id,
        participant_authority_id=conv.participant_authority_id,
        participant_role_snapshot=conv.participant_role_snapshot,
        participant_name_snapshot=conv.participant_name_snapshot,
        participant_designation_snapshot=conv.participant_designation_snapshot,
        participant_pillar_snapshot=conv.participant_pillar_snapshot,
        subject=conv.subject,
        directive_category=conv.directive_category,
        priority=conv.priority,
        status=conv.status,
        is_terminated=conv.is_terminated,
        terminated_at=conv.terminated_at,
        termination_reason=conv.termination_reason,
        last_message_at=conv.last_message_at,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        unread_count=unread_count,
        last_message_preview=last_preview,
    )


def _dispatch_directive_notification(
    db: Session,
    *,
    event_type: str,
    recipient_user_id: uuid.UUID,
    conv: VcDirectiveConversation,
    sender_name: str,
    priority: str = "HIGH",
    action_required: bool = False,
    status_label: Optional[str] = None,
    unique_ref: Optional[str] = None,
) -> None:
    try:
        notification_engine.process_event(
            db,
            NotificationEventPayload(
                event_id=f"{event_type}:{conv.id}:{unique_ref or uuid.uuid4().hex[:8]}",
                source_pillar="VC_DIRECTIVES",
                event_type=event_type,
                entity_type="vc_directive_conversation",
                entity_id=str(conv.id),
                priority=priority,
                action_required=action_required,
                recipient_user_ids=[recipient_user_id],
                metadata={
                    "conversation_id": str(conv.id),
                    "directive_code": conv.directive_code,
                    "subject": conv.subject,
                    "priority": conv.priority,
                    "sender_name": sender_name,
                    "status_label": status_label or conv.status,
                },
            ),
        )
    except Exception as exc:
        logger.warning(
            "[VcDirectives] Notification dispatch failed for %s on %s: %s",
            event_type,
            conv.id,
            exc,
        )


def _generate_directive_code(db: Session) -> str:
    year = now_ist().year
    prefix = f"VC/DIR/{year}/"
    latest = db.scalar(
        select(VcDirectiveConversation.directive_code)
        .where(VcDirectiveConversation.directive_code.like(f"{prefix}%"))
        .order_by(VcDirectiveConversation.directive_code.desc())
    )
    if latest:
        try:
            seq = int(latest.split("/")[-1]) + 1
        except Exception:
            seq = 1
    else:
        cnt = db.scalar(
            select(func.count(VcDirectiveConversation.id)).where(
                VcDirectiveConversation.directive_code.like(f"{prefix}%")
            )
        ) or 0
        seq = cnt + 1
    return f"{prefix}{seq:06d}"


async def _validate_and_store_attachments(
    *,
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    uploader_user_id: uuid.UUID,
    files: List[UploadFile],
) -> Tuple[List[VcDirectiveAttachment], List[str]]:
    if not files:
        return [], []
    if len(files) > MAX_ATTACHMENTS_PER_MESSAGE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"At most {MAX_ATTACHMENTS_PER_MESSAGE} attachments may be uploaded per message.",
        )

    attachments: List[VcDirectiveAttachment] = []
    saved_keys: List[str] = []

    try:
        for upload in files:
            raw_filename = upload.filename or "attachment"
            safe_name = sanitize_filename(raw_filename)
            ext = Path(safe_name).suffix.lower()
            if ext not in ALLOWED_DIRECTIVE_EXTENSIONS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported attachment extension '{ext or 'none'}'. Permitted: PDF, DOCX, PPTX, PNG, JPEG, WEBP, TXT.",
                )

            content = await upload.read()
            if not content:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Attachment '{safe_name}' is empty (0 bytes).",
                )
            if len(content) > DEFAULT_MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"Attachment '{safe_name}' exceeds maximum size of 25 MB.",
                )

            effective_mime = infer_mime_type(
                content=content,
                filename=safe_name,
                declared_mime_type=upload.content_type,
            )
            if effective_mime not in ALLOWED_DIRECTIVE_MIME_TYPES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported file MIME type '{effective_mime}'.",
                )

            res = storage_service.save_file(
                content=content,
                filename=safe_name,
                subfolder=f"vc-directives/{conversation_id}",
                content_type=effective_mime,
                max_size_bytes=DEFAULT_MAX_UPLOAD_BYTES,
                allowed_mime_types=ALLOWED_DIRECTIVE_MIME_TYPES,
            )
            saved_keys.append(res.storage_key)

            attachments.append(
                VcDirectiveAttachment(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    message_id=message_id,
                    uploaded_by_user_id=uploader_user_id,
                    original_filename=safe_name,
                    storage_key=res.storage_key,
                    mime_type=res.mime_type,
                    file_size_bytes=res.file_size_bytes,
                    content_hash=res.checksum_sha256,
                )
            )
    except HTTPException:
        for k in saved_keys:
            try:
                storage_service.delete_file(k)
            except Exception:
                pass
        raise
    except (StorageInvalidFileTypeError, StorageSizeLimitError, StoragePathTraversalError, StorageError) as exc:
        for k in saved_keys:
            try:
                storage_service.delete_file(k)
            except Exception:
                pass
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception:
        for k in saved_keys:
            try:
                storage_service.delete_file(k)
            except Exception:
                pass
        raise

    return attachments, saved_keys


class VcDirectivesService:
    @staticmethod
    def get_unread_count(db: Session, viewer: User) -> int:
        """
        Executes a single indexed database COUNT query for unread directive messages
        addressed strictly to the signed-in VC or institutional authority.
        """
        is_vc = _is_vc_user(viewer)
        conv_owner_cond = (
            VcDirectiveConversation.vc_user_id == viewer.id
            if is_vc
            else VcDirectiveConversation.participant_user_id == viewer.id
        )
        stmt = (
            select(func.count(VcDirectiveMessage.id))
            .select_from(VcDirectiveMessage)
            .join(
                VcDirectiveConversation,
                VcDirectiveConversation.id == VcDirectiveMessage.conversation_id,
            )
            .where(
                conv_owner_cond,
                VcDirectiveMessage.sender_user_id != viewer.id,
                VcDirectiveMessage.delivery_status != VcDirectiveDeliveryStatus.READ.value,
                VcDirectiveMessage.read_at.is_(None),
                VcDirectiveMessage.message_type != VcDirectiveMessageType.SYSTEM_TERMINATION.value,
            )
        )
        return int(db.scalar(stmt) or 0)

    @staticmethod
    async def _broadcast_unread_count(
        db: Session,
        target_user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        target_user: Optional[User] = None,
    ) -> None:
        user_obj = target_user
        if user_obj is None:
            user_obj = db.scalar(
                select(User)
                .options(joinedload(User.roles))
                .where(User.id == target_user_id, User.is_active.is_(True), User.is_deleted.is_(False))
            )
        if not user_obj:
            return
        count = VcDirectivesService.get_unread_count(db, user_obj)
        await vc_directives_ws_manager.broadcast_user_event(
            target_user_id,
            {
                "type": "unread_count_updated",
                "unread_count": count,
                "conversation_id": str(conversation_id),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    @staticmethod
    def ensure_eligible_authority_caller(db: Session, user: User) -> EligibleAuthorityItem:
        """Verifies caller is an eligible active authority (or VC) for inbox access."""
        if _is_vc_user(user):
            return EligibleAuthorityItem(
                user_id=user.id,
                authority_id=None,
                name=_user_full_name(user),
                email=user.email,
                role="VICE_CHANCELLOR",
                role_label="Vice Chancellor",
                designation="Vice Chancellor",
                department="Office of the Vice Chancellor",
                pillar="Executive Command Centre",
                is_active=True,
            )

        nivaran_auths = db.scalars(
            select(NivaranAuthority).where(NivaranAuthority.vyasa_user_id == user.id)
        ).all()
        nivaran_auth = next(
            (a for a in nivaran_auths if a.is_active),
            nivaran_auths[0] if nivaran_auths else None,
        )
        eligible = _resolve_authority_metadata(user, nivaran_auth)
        if not eligible:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access restricted to eligible active institutional authorities.",
            )
        return eligible

    @staticmethod
    def list_eligible_authorities(
        db: Session,
        search: Optional[str] = None,
        pillar: Optional[str] = None,
        role: Optional[str] = None,
    ) -> EligibleAuthorityListResponse:
        users = (
            db.execute(
                select(User)
                .options(joinedload(User.roles))
                .where(User.is_active.is_(True), User.is_deleted.is_(False))
            )
            .unique()
            .scalars()
            .all()
        )
        all_auths = db.scalars(select(NivaranAuthority)).all()
        auth_by_uid: Dict[uuid.UUID, NivaranAuthority] = {}
        for auth in all_auths:
            existing = auth_by_uid.get(auth.vyasa_user_id)
            if existing is None or (not existing.is_active and auth.is_active):
                auth_by_uid[auth.vyasa_user_id] = auth

        items: List[EligibleAuthorityItem] = []
        seen_user_ids: Set[uuid.UUID] = set()
        for u in users:
            if u.id in seen_user_ids:
                continue
            item = _resolve_authority_metadata(u, auth_by_uid.get(u.id))
            if not item:
                continue
            if pillar and pillar.strip().lower() != "all":
                if pillar.strip().lower() not in item.pillar.lower():
                    continue
            if role and role.strip().lower() != "all":
                if role.strip().lower() != item.role.lower():
                    continue
            if search and search.strip():
                q = search.strip().lower()
                haystack = " ".join([
                    item.name,
                    item.email,
                    item.role,
                    item.role_label,
                    item.designation or "",
                    item.department or "",
                    item.pillar,
                ]).lower()
                if q not in haystack:
                    continue
            seen_user_ids.add(u.id)
            items.append(item)

        items.sort(key=lambda x: (x.name.lower(), str(x.user_id)))
        return EligibleAuthorityListResponse(count=len(items), authorities=items)

    @staticmethod
    def assert_participant_access(
        conv: VcDirectiveConversation,
        user: User,
    ) -> None:
        """Strictly enforces that ONLY the VC creator and target authority participant can access."""
        if user.id not in (conv.vc_user_id, conv.participant_user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Only direct participants of this VC directive conversation may access it.",
            )

    @staticmethod
    async def create_conversation(
        db: Session,
        vc_user: User,
        payload: VcDirectiveCreatePayload,
        files: Optional[List[UploadFile]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> VcDirectiveConversationDetail:
        target_user = (
            db.execute(
                select(User)
                .options(joinedload(User.roles))
                .where(
                    User.id == payload.participant_user_id,
                    User.is_active.is_(True),
                    User.is_deleted.is_(False),
                )
            )
            .unique()
            .scalar_one_or_none()
        )
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected institutional authority account was not found or is inactive.",
            )

        nivaran_auths = db.scalars(
            select(NivaranAuthority).where(NivaranAuthority.vyasa_user_id == target_user.id)
        ).all()
        nivaran_auth = next(
            (a for a in nivaran_auths if a.is_active),
            nivaran_auths[0] if nivaran_auths else None,
        )
        recipient_meta = _resolve_authority_metadata(target_user, nivaran_auth)
        if not recipient_meta:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Target user is not an eligible active institutional authority.",
            )

        now = datetime.now(timezone.utc)
        conv_id = uuid.uuid4()
        msg_id = uuid.uuid4()
        directive_code = _generate_directive_code(db)
        vc_name = _user_full_name(vc_user)

        conv = VcDirectiveConversation(
            id=conv_id,
            directive_code=directive_code,
            vc_user_id=vc_user.id,
            participant_user_id=target_user.id,
            participant_authority_id=recipient_meta.authority_id,
            participant_role_snapshot=recipient_meta.role,
            participant_name_snapshot=recipient_meta.name,
            participant_designation_snapshot=recipient_meta.designation,
            participant_pillar_snapshot=recipient_meta.pillar,
            subject=payload.subject,
            directive_category=payload.directive_category,
            priority=payload.priority,
            status=VcDirectiveStatus.ACTIVE.value,
            is_terminated=False,
            last_message_at=now,
        )

        msg = VcDirectiveMessage(
            id=msg_id,
            conversation_id=conv_id,
            sender_user_id=vc_user.id,
            sender_role_label="VICE_CHANCELLOR",
            sender_name_snapshot=vc_name,
            message_text=payload.initial_message,
            message_type=VcDirectiveMessageType.DIRECTIVE.value,
            delivery_status=VcDirectiveDeliveryStatus.SENT.value,
            created_at=now,
        )

        attachments, saved_keys = await _validate_and_store_attachments(
            conversation_id=conv_id,
            message_id=msg_id,
            uploader_user_id=vc_user.id,
            files=files or [],
        )

        try:
            db.add(conv)
            db.flush()
            db.add(msg)
            for att in attachments:
                db.add(att)

            CentralAuditService.log(
                db=db,
                actor_user_id=vc_user.id,
                module="vc_directives",
                action="vc_directive.created",
                entity_name="VcDirectiveConversation",
                entity_id=str(conv.id),
                details={
                    "directive_code": conv.directive_code,
                    "participant_user_id": str(target_user.id),
                    "participant_role": recipient_meta.role,
                    "priority": conv.priority,
                    "directive_category": conv.directive_category,
                    "attachments_count": len(attachments),
                },
                ip_address=ip_address,
                user_agent=user_agent,
            )
            db.commit()
        except Exception:
            db.rollback()
            for k in saved_keys:
                try:
                    storage_service.delete_file(k)
                except Exception:
                    pass
            raise

        db.refresh(conv)
        db.refresh(msg)

        notif_priority = "CRITICAL" if conv.priority == "URGENT" else ("HIGH" if conv.priority == "HIGH" else "HIGH")
        _dispatch_directive_notification(
            db,
            event_type="vc_directive.created",
            recipient_user_id=target_user.id,
            conv=conv,
            sender_name=vc_name,
            priority=notif_priority,
            action_required=True,
            unique_ref=str(msg.id),
        )

        await VcDirectivesService._broadcast_unread_count(
            db=db,
            target_user_id=target_user.id,
            conversation_id=conv.id,
            target_user=target_user,
        )

        summary = _to_conversation_summary(conv, vc_user.id, vc_name)
        return VcDirectiveConversationDetail(
            **summary.model_dump(),
            messages=[_to_message_out(msg, attachments)],
        )

    @staticmethod
    def list_conversations(
        db: Session,
        viewer: User,
        *,
        for_vc: bool,
        status_filter: Optional[str] = None,
        priority_filter: Optional[str] = None,
        search: Optional[str] = None,
    ) -> VcDirectiveConversationListResponse:
        stmt = select(VcDirectiveConversation).options(
            joinedload(VcDirectiveConversation.messages),
            joinedload(VcDirectiveConversation.vc_user),
        )
        if for_vc:
            stmt = stmt.where(VcDirectiveConversation.vc_user_id == viewer.id)
        else:
            stmt = stmt.where(VcDirectiveConversation.participant_user_id == viewer.id)

        if status_filter and status_filter.strip().upper() != "ALL":
            stmt = stmt.where(VcDirectiveConversation.status == status_filter.strip().upper())
        if priority_filter and priority_filter.strip().upper() != "ALL":
            stmt = stmt.where(VcDirectiveConversation.priority == priority_filter.strip().upper())
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    VcDirectiveConversation.subject.ilike(pattern),
                    VcDirectiveConversation.directive_code.ilike(pattern),
                    VcDirectiveConversation.participant_name_snapshot.ilike(pattern),
                    VcDirectiveConversation.participant_role_snapshot.ilike(pattern),
                    VcDirectiveConversation.participant_pillar_snapshot.ilike(pattern),
                )
            )

        stmt = stmt.order_by(
            VcDirectiveConversation.last_message_at.desc().nullslast(),
            VcDirectiveConversation.created_at.desc(),
        )
        rows = db.execute(stmt).unique().scalars().all()
        summaries = [
            _to_conversation_summary(
                c,
                viewer.id,
                _user_full_name(c.vc_user) if getattr(c, "vc_user", None) else "Vice Chancellor",
            )
            for c in rows
        ]
        return VcDirectiveConversationListResponse(count=len(summaries), conversations=summaries)

    @staticmethod
    async def get_conversation_detail(
        db: Session,
        conversation_id: uuid.UUID,
        viewer: User,
    ) -> VcDirectiveConversationDetail:
        stmt = (
            select(VcDirectiveConversation)
            .options(
                joinedload(VcDirectiveConversation.messages).joinedload(VcDirectiveMessage.attachments),
                joinedload(VcDirectiveConversation.vc_user),
            )
            .where(VcDirectiveConversation.id == conversation_id)
        )
        conv = db.execute(stmt).unique().scalar_one_or_none()
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Directive conversation not found.",
            )

        VcDirectivesService.assert_participant_access(conv, viewer)

        # Mark incoming messages from peer as READ and broadcast live read receipt
        now = datetime.now(timezone.utc)
        read_ids: List[str] = []
        for msg in conv.messages:
            if (
                msg.sender_user_id != viewer.id
                and msg.delivery_status != VcDirectiveDeliveryStatus.READ.value
                and msg.message_type != VcDirectiveMessageType.SYSTEM_TERMINATION.value
            ):
                msg.delivery_status = VcDirectiveDeliveryStatus.READ.value
                if not msg.delivered_at:
                    msg.delivered_at = now
                msg.read_at = now
                read_ids.append(str(msg.id))

        if read_ids:
            db.commit()
            await vc_directives_ws_manager.broadcast(
                conv.id,
                {
                    "type": "read_receipt",
                    "conversation_id": str(conv.id),
                    "reader_user_id": str(viewer.id),
                    "message_ids": read_ids,
                    "read_at": now.isoformat(),
                },
            )
            await VcDirectivesService._broadcast_unread_count(
                db=db,
                target_user_id=viewer.id,
                conversation_id=conv.id,
                target_user=viewer,
            )

        vc_name = _user_full_name(conv.vc_user) if getattr(conv, "vc_user", None) else "Vice Chancellor"
        summary = _to_conversation_summary(conv, viewer.id, vc_name)
        messages_out = [_to_message_out(m) for m in conv.messages]

        return VcDirectiveConversationDetail(**summary.model_dump(), messages=messages_out)

    @staticmethod
    async def post_message(
        db: Session,
        conversation_id: uuid.UUID,
        sender: User,
        message_text: str,
        files: Optional[List[UploadFile]] = None,
        client_msg_id: Optional[str] = None,
    ) -> VcDirectiveMessageOut:
        conv = db.scalar(
            select(VcDirectiveConversation).where(VcDirectiveConversation.id == conversation_id)
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Directive conversation not found.",
            )

        VcDirectivesService.assert_participant_access(conv, sender)

        if conv.is_terminated or conv.status == VcDirectiveStatus.TERMINATED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This directive conversation has been terminated by the Vice Chancellor and is permanently read-only.",
            )

        clean_text = (message_text or "").strip()
        if not clean_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message text cannot be empty.",
            )
        if len(clean_text) > 5000:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Message text cannot exceed 5,000 characters.",
            )

        is_vc = sender.id == conv.vc_user_id
        recipient_user_id = conv.participant_user_id if is_vc else conv.vc_user_id
        sender_name = _user_full_name(sender)
        sender_role_label = "VICE_CHANCELLOR" if is_vc else conv.participant_role_snapshot

        now = datetime.now(timezone.utc)
        peer_online = vc_directives_ws_manager.has_active_user_in_room(conv.id, recipient_user_id)
        initial_delivery = (
            VcDirectiveDeliveryStatus.DELIVERED.value
            if peer_online
            else VcDirectiveDeliveryStatus.SENT.value
        )

        msg_id = uuid.uuid4()
        msg = VcDirectiveMessage(
            id=msg_id,
            conversation_id=conv.id,
            sender_user_id=sender.id,
            sender_role_label=sender_role_label,
            sender_name_snapshot=sender_name,
            message_text=clean_text,
            message_type=VcDirectiveMessageType.MESSAGE.value,
            delivery_status=initial_delivery,
            delivered_at=now if peer_online else None,
            created_at=now,
        )

        attachments, saved_keys = await _validate_and_store_attachments(
            conversation_id=conv.id,
            message_id=msg_id,
            uploader_user_id=sender.id,
            files=files or [],
        )

        try:
            db.add(msg)
            for att in attachments:
                db.add(att)
            conv.last_message_at = now
            db.add(conv)
            db.commit()
        except Exception:
            db.rollback()
            for k in saved_keys:
                try:
                    storage_service.delete_file(k)
                except Exception:
                    pass
            raise

        db.refresh(msg)
        msg_out = _to_message_out(msg, attachments)

        broadcast_frame = {
            "type": "directive_message",
            "payload": msg_out.model_dump(mode="json"),
        }
        if client_msg_id:
            broadcast_frame["client_msg_id"] = client_msg_id
        await vc_directives_ws_manager.broadcast(conv.id, broadcast_frame)

        _dispatch_directive_notification(
            db,
            event_type="vc_directive.message_sent" if is_vc else "vc_directive.authority_replied",
            recipient_user_id=recipient_user_id,
            conv=conv,
            sender_name=sender_name,
            priority="HIGH" if is_vc else "MEDIUM",
            action_required=is_vc,
            unique_ref=str(msg.id),
        )

        await VcDirectivesService._broadcast_unread_count(
            db=db,
            target_user_id=recipient_user_id,
            conversation_id=conv.id,
        )

        return msg_out

    @staticmethod
    async def mark_messages_read(
        db: Session,
        conversation_id: uuid.UUID,
        reader: User,
    ) -> List[str]:
        conv = db.scalar(
            select(VcDirectiveConversation).where(VcDirectiveConversation.id == conversation_id)
        )
        if not conv:
            return []
        VcDirectivesService.assert_participant_access(conv, reader)

        unread_msgs = db.scalars(
            select(VcDirectiveMessage).where(
                VcDirectiveMessage.conversation_id == conv.id,
                VcDirectiveMessage.sender_user_id != reader.id,
                VcDirectiveMessage.delivery_status != VcDirectiveDeliveryStatus.READ.value,
                VcDirectiveMessage.message_type != VcDirectiveMessageType.SYSTEM_TERMINATION.value,
            )
        ).all()
        if not unread_msgs:
            return []

        now = datetime.now(timezone.utc)
        read_ids: List[str] = []
        for m in unread_msgs:
            m.delivery_status = VcDirectiveDeliveryStatus.READ.value
            if not m.delivered_at:
                m.delivered_at = now
            m.read_at = now
            read_ids.append(str(m.id))

        db.commit()
        await vc_directives_ws_manager.broadcast(
            conv.id,
            {
                "type": "read_receipt",
                "conversation_id": str(conv.id),
                "reader_user_id": str(reader.id),
                "message_ids": read_ids,
                "read_at": now.isoformat(),
            },
        )
        await VcDirectivesService._broadcast_unread_count(
            db=db,
            target_user_id=reader.id,
            conversation_id=conv.id,
            target_user=reader,
        )
        return read_ids

    @staticmethod
    async def mark_pending_delivered(
        db: Session,
        conversation_id: uuid.UUID,
        recipient: User,
    ) -> List[str]:
        sent_msgs = db.scalars(
            select(VcDirectiveMessage).where(
                VcDirectiveMessage.conversation_id == conversation_id,
                VcDirectiveMessage.sender_user_id != recipient.id,
                VcDirectiveMessage.delivery_status == VcDirectiveDeliveryStatus.SENT.value,
            )
        ).all()
        if not sent_msgs:
            return []
        now = datetime.now(timezone.utc)
        delivered_ids = []
        for m in sent_msgs:
            m.delivery_status = VcDirectiveDeliveryStatus.DELIVERED.value
            m.delivered_at = now
            delivered_ids.append(str(m.id))
        db.commit()
        await vc_directives_ws_manager.broadcast(
            conversation_id,
            {
                "type": "delivery_receipt",
                "conversation_id": str(conversation_id),
                "recipient_user_id": str(recipient.id),
                "message_ids": delivered_ids,
                "delivered_at": now.isoformat(),
            },
        )
        return delivered_ids

    @staticmethod
    async def update_authority_status(
        db: Session,
        conversation_id: uuid.UUID,
        authority_user: User,
        new_status: str,
        note: Optional[str] = None,
    ) -> VcDirectiveConversationSummary:
        stmt = (
            select(VcDirectiveConversation)
            .options(
                joinedload(VcDirectiveConversation.messages),
                joinedload(VcDirectiveConversation.vc_user),
            )
            .where(VcDirectiveConversation.id == conversation_id)
        )
        conv = db.execute(stmt).unique().scalar_one_or_none()
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Directive conversation not found.",
            )

        if authority_user.id != conv.participant_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the designated recipient authority may acknowledge or update directive action status.",
            )

        if conv.is_terminated or conv.status == VcDirectiveStatus.TERMINATED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot update status on a terminated directive conversation.",
            )

        now = datetime.now(timezone.utc)
        actor_name = _user_full_name(authority_user)
        status_label = "Action In Progress" if new_status == VcDirectiveStatus.ACTION_IN_PROGRESS.value else "Acknowledged"
        update_text = f"{actor_name} marked directive as {status_label}."
        if note and note.strip():
            update_text = f"{update_text} Note: {note.strip()}"

        status_msg = VcDirectiveMessage(
            id=uuid.uuid4(),
            conversation_id=conv.id,
            sender_user_id=authority_user.id,
            sender_role_label=conv.participant_role_snapshot,
            sender_name_snapshot=actor_name,
            message_text=update_text,
            message_type=VcDirectiveMessageType.STATUS_UPDATE.value,
            delivery_status=VcDirectiveDeliveryStatus.SENT.value,
            created_at=now,
        )

        conv.status = new_status
        conv.last_message_at = now
        db.add(status_msg)
        db.add(conv)
        CentralAuditService.log(
            db=db,
            actor_user_id=authority_user.id,
            module="vc_directives",
            action=f"vc_directive.status_{new_status.lower()}",
            entity_name="VcDirectiveConversation",
            entity_id=str(conv.id),
            details={"directive_code": conv.directive_code, "status": new_status},
        )
        db.commit()
        db.refresh(conv)
        db.refresh(status_msg)

        msg_out = _to_message_out(status_msg, [])
        await vc_directives_ws_manager.broadcast(
            conv.id,
            {
                "type": "directive_status_updated",
                "conversation_id": str(conv.id),
                "status": conv.status,
                "message": msg_out.model_dump(mode="json"),
            },
        )

        _dispatch_directive_notification(
            db,
            event_type="vc_directive.acknowledged",
            recipient_user_id=conv.vc_user_id,
            conv=conv,
            sender_name=actor_name,
            priority="MEDIUM",
            action_required=False,
            status_label=status_label,
            unique_ref=str(status_msg.id),
        )

        await VcDirectivesService._broadcast_unread_count(
            db=db,
            target_user_id=conv.vc_user_id,
            conversation_id=conv.id,
        )

        vc_name = _user_full_name(conv.vc_user) if getattr(conv, "vc_user", None) else "Vice Chancellor"
        return _to_conversation_summary(conv, authority_user.id, vc_name)

    @staticmethod
    async def terminate_conversation(
        db: Session,
        conversation_id: uuid.UUID,
        vc_user: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> VcDirectiveConversationSummary:
        stmt = (
            select(VcDirectiveConversation)
            .options(
                joinedload(VcDirectiveConversation.messages),
                joinedload(VcDirectiveConversation.vc_user),
            )
            .where(VcDirectiveConversation.id == conversation_id)
        )
        conv = db.execute(stmt).unique().scalar_one_or_none()
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Directive conversation not found.",
            )

        if conv.vc_user_id != vc_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the initiating Vice Chancellor may terminate this directive conversation.",
            )

        if conv.is_terminated or conv.status == VcDirectiveStatus.TERMINATED.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conversation is already terminated.",
            )

        now = datetime.now(timezone.utc)
        vc_name = _user_full_name(vc_user)
        term_text = f"Conversation terminated by {vc_name} (Vice Chancellor). Historical records remain preserved in read-only mode."
        if reason:
            term_text = f"{term_text} Reason: {reason}"

        term_msg = VcDirectiveMessage(
            id=uuid.uuid4(),
            conversation_id=conv.id,
            sender_user_id=vc_user.id,
            sender_role_label="VICE_CHANCELLOR",
            sender_name_snapshot=vc_name,
            message_text=term_text,
            message_type=VcDirectiveMessageType.SYSTEM_TERMINATION.value,
            delivery_status=VcDirectiveDeliveryStatus.DELIVERED.value,
            delivered_at=now,
            created_at=now,
        )

        conv.status = VcDirectiveStatus.TERMINATED.value
        conv.is_terminated = True
        conv.terminated_at = now
        conv.terminated_by_user_id = vc_user.id
        conv.termination_reason = reason
        conv.last_message_at = now

        db.add(term_msg)
        db.add(conv)
        CentralAuditService.log(
            db=db,
            actor_user_id=vc_user.id,
            module="vc_directives",
            action="vc_directive.terminated",
            entity_name="VcDirectiveConversation",
            entity_id=str(conv.id),
            details={
                "directive_code": conv.directive_code,
                "reason": reason,
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        db.refresh(conv)
        db.refresh(term_msg)

        msg_out = _to_message_out(term_msg, [])
        await vc_directives_ws_manager.broadcast(
            conv.id,
            {
                "type": "conversation_terminated",
                "conversation_id": str(conv.id),
                "status": VcDirectiveStatus.TERMINATED.value,
                "is_terminated": True,
                "terminated_at": now.isoformat(),
                "termination_reason": reason,
                "system_message": msg_out.model_dump(mode="json"),
            },
        )

        _dispatch_directive_notification(
            db,
            event_type="vc_directive.terminated",
            recipient_user_id=conv.participant_user_id,
            conv=conv,
            sender_name=vc_name,
            priority="HIGH",
            action_required=False,
            unique_ref=str(term_msg.id),
        )

        return _to_conversation_summary(conv, vc_user.id, vc_name)

    @staticmethod
    def get_attachment_for_download(
        db: Session,
        attachment_id: uuid.UUID,
        caller: User,
    ) -> Tuple[Path, str, str]:
        att = db.scalar(
            select(VcDirectiveAttachment).where(VcDirectiveAttachment.id == attachment_id)
        )
        if not att:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment not found.",
            )

        conv = db.scalar(
            select(VcDirectiveConversation).where(VcDirectiveConversation.id == att.conversation_id)
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Directive conversation not found.",
            )

        VcDirectivesService.assert_participant_access(conv, caller)

        expected_prefix = f"vc-directives/{conv.id}/"
        if not att.storage_key.startswith(expected_prefix):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid attachment storage path.",
            )

        try:
            file_path = storage_service.get_file_path(att.storage_key)
        except (StorageFileNotFoundError, StoragePathTraversalError):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attachment file is unavailable in storage.",
            )

        return file_path, att.original_filename, att.mime_type
