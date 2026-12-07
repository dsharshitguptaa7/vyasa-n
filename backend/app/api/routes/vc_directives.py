"""
VC Directives & Real-Time Two-Way Communications API Router (Phase 2B).

Endpoints:
- VC Command Endpoints (`/api/vc/directives/*`): strictly guarded by `require_vice_chancellor`.
- Shared Participant Endpoints (`/api/directives/*`): strictly participant-isolated (`vc_user_id` or `participant_user_id`).
- Real-Time WebSocket (`/api/directives/conversations/{conversation_id}/ws`): single-use ticket / subprotocol / cookie auth.
"""
from datetime import datetime, timezone
import logging
from typing import Any, List, Optional
import uuid
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import FileResponse
import jwt
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_db,
    is_token_version_valid,
    require_vice_chancellor,
)
from app.core.config import settings
from app.models.user import User
from app.models.vc_directive import VcDirectiveConversation
from app.schemas.response import ApiResponse
from app.schemas.vc_directive import (
    VcDirectiveCreatePayload,
    VcDirectiveMessageCreatePayload,
    VcDirectiveStatusUpdateRequest,
    VcDirectiveTerminateRequest,
    VcDirectiveUnreadCountResponse,
)
from app.services.vc_directives_service import VcDirectivesService
from app.services.vc_directives_ws import vc_directives_ws_manager

logger = logging.getLogger("vyasa.vc.directives_router")

router = APIRouter(tags=["VC Directives & Communications"])


def _extract_client_meta(request: Request):
    ip_address = None
    if request and request.client and request.client.host:
        ip_address = "127.0.0.1" if request.client.host == "testclient" else request.client.host
    user_agent = request.headers.get("user-agent", "")[:500] if request else None
    return ip_address, user_agent


async def _parse_create_request(
    request: Request,
) -> tuple[VcDirectiveCreatePayload, List[UploadFile]]:
    content_type = (request.headers.get("content-type") or "").lower()
    files: List[UploadFile] = []
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        raw_data = {
            "participant_user_id": form.get("participant_user_id"),
            "subject": form.get("subject"),
            "directive_category": form.get("directive_category") or "GENERAL_DIRECTIVE",
            "priority": form.get("priority") or "NORMAL",
            "initial_message": form.get("initial_message"),
        }
        for item in form.getlist("files"):
            if hasattr(item, "filename") and hasattr(item, "read"):
                files.append(item)  # type: ignore[arg-type]
    else:
        try:
            raw_data = await request.json()
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid request body.")

    try:
        payload = VcDirectiveCreatePayload.model_validate(raw_data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(e.get("msg", "Invalid field") for e in exc.errors()),
        )
    return payload, files


async def _parse_message_request(
    request: Request,
) -> tuple[str, List[UploadFile], Optional[str]]:
    content_type = (request.headers.get("content-type") or "").lower()
    files: List[UploadFile] = []
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        raw_data = {
            "message_text": form.get("message_text"),
        }
        client_msg_id = form.get("client_msg_id")
        for item in form.getlist("files"):
            if hasattr(item, "filename") and hasattr(item, "read"):
                files.append(item)  # type: ignore[arg-type]
    else:
        try:
            raw_data = await request.json()
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid request body.")
        client_msg_id = raw_data.get("client_msg_id") if isinstance(raw_data, dict) else None

    try:
        payload = VcDirectiveMessageCreatePayload.model_validate(raw_data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="; ".join(e.get("msg", "Invalid field") for e in exc.errors()),
        )
    return payload.message_text, files, str(client_msg_id) if client_msg_id else None


# ============================================================================
# 1. VC EXECUTIVE DIRECTIVE ENDPOINTS (Strictly Vice Chancellor Only)
# ============================================================================


@router.get("/vc/directives/authorities", response_model=ApiResponse)
def list_vc_eligible_authorities(
    search: Optional[str] = Query(None, description="Search by name, email, designation, or pillar"),
    pillar: Optional[str] = Query(None, description="Filter by pillar name"),
    role: Optional[str] = Query(None, description="Filter by authority role"),
    db: Session = Depends(get_db),
    vc_user: User = Depends(require_vice_chancellor),
):
    """Lists all eligible active institutional authorities across VYASAᴺ for VC communication."""
    result = VcDirectivesService.list_eligible_authorities(
        db=db,
        search=search,
        pillar=pillar,
        role=role,
    )
    return ApiResponse(
        success=True,
        message="Eligible institutional authorities retrieved successfully.",
        data=result.model_dump(),
    )


@router.post("/vc/directives/conversations", response_model=ApiResponse, status_code=status.HTTP_201_CREATED)
async def create_vc_directive_conversation(
    request: Request,
    db: Session = Depends(get_db),
    vc_user: User = Depends(require_vice_chancellor),
):
    """Initiates a new formal VC directive conversation (with optional attachments)."""
    payload, files = await _parse_create_request(request)
    ip_address, user_agent = _extract_client_meta(request)
    detail = await VcDirectivesService.create_conversation(
        db=db,
        vc_user=vc_user,
        payload=payload,
        files=files,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ApiResponse(
        success=True,
        message=f"Directive '{detail.directive_code}' initiated successfully.",
        data=detail.model_dump(),
    )


@router.get("/vc/directives/conversations", response_model=ApiResponse)
def list_vc_directive_conversations(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    vc_user: User = Depends(require_vice_chancellor),
):
    """Lists all directive conversations initiated by the Vice Chancellor."""
    result = VcDirectivesService.list_conversations(
        db=db,
        viewer=vc_user,
        for_vc=True,
        status_filter=status_filter,
        priority_filter=priority,
        search=search,
    )
    return ApiResponse(
        success=True,
        message="VC directive conversations retrieved successfully.",
        data=result.model_dump(),
    )


@router.get("/vc/directives/conversations/{conversation_id}", response_model=ApiResponse)
async def get_vc_directive_conversation_detail(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    vc_user: User = Depends(require_vice_chancellor),
):
    """Fetches complete message & attachment history for a VC directive conversation."""
    detail = await VcDirectivesService.get_conversation_detail(
        db=db,
        conversation_id=conversation_id,
        viewer=vc_user,
    )
    return ApiResponse(
        success=True,
        message="Directive conversation retrieved successfully.",
        data=detail.model_dump(),
    )


@router.post("/vc/directives/conversations/{conversation_id}/messages", response_model=ApiResponse, status_code=status.HTTP_201_CREATED)
async def post_vc_directive_message(
    conversation_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    vc_user: User = Depends(require_vice_chancellor),
):
    """Sends a VC message (with optional attachments) in an active directive conversation."""
    message_text, files, client_msg_id = await _parse_message_request(request)
    msg_out = await VcDirectivesService.post_message(
        db=db,
        conversation_id=conversation_id,
        sender=vc_user,
        message_text=message_text,
        files=files,
        client_msg_id=client_msg_id,
    )
    return ApiResponse(
        success=True,
        message="Message sent successfully.",
        data=msg_out.model_dump(),
    )


@router.post("/vc/directives/conversations/{conversation_id}/terminate", response_model=ApiResponse)
async def terminate_vc_directive_conversation(
    conversation_id: uuid.UUID,
    request: Request,
    payload: Optional[VcDirectiveTerminateRequest] = None,
    db: Session = Depends(get_db),
    vc_user: User = Depends(require_vice_chancellor),
):
    """Terminates a directive conversation, locking it permanently into read-only archival mode."""
    ip_address, user_agent = _extract_client_meta(request)
    summary = await VcDirectivesService.terminate_conversation(
        db=db,
        conversation_id=conversation_id,
        vc_user=vc_user,
        reason=payload.reason if payload else None,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return ApiResponse(
        success=True,
        message="Directive conversation terminated and locked in read-only archival mode.",
        data=summary.model_dump(),
    )


# ============================================================================
# 2. AUTHORITY & PARTICIPANT DIRECTIVE INBOX ENDPOINTS
# ============================================================================


@router.get("/directives/unread-count", response_model=ApiResponse)
@router.get("/vc/directives/unread-count", response_model=ApiResponse)
def get_directives_unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns role-specific unread VC directives message count strictly for the signed-in user."""
    meta = VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    count = VcDirectivesService.get_unread_count(db, current_user)
    payload = VcDirectiveUnreadCountResponse(unread_count=count, role=meta.role)
    return ApiResponse(
        success=True,
        message="VC directives unread count retrieved successfully.",
        data=payload.model_dump(),
    )


@router.post("/directives/unread-ws-ticket", response_model=ApiResponse)
def issue_directives_unread_ws_ticket(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Issues a short-lived single-use WebSocket ticket for real-time sidebar unread count updates."""
    VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    ticket = vc_directives_ws_manager.create_user_ticket(
        user_id=current_user.id,
        ttl_seconds=60,
    )
    return ApiResponse(
        success=True,
        message="Unread badge WebSocket ticket issued.",
        data={"ticket": ticket, "expires_in_seconds": 60},
    )


@router.get("/directives/conversations", response_model=ApiResponse)
def list_participant_directive_conversations(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lists VC directive conversations addressed to the authenticated institutional authority."""
    VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    is_vc = any(r.name.lower() == "vice_chancellor" for r in (current_user.roles or []))
    result = VcDirectivesService.list_conversations(
        db=db,
        viewer=current_user,
        for_vc=is_vc,
        status_filter=status_filter,
        priority_filter=priority,
        search=search,
    )
    return ApiResponse(
        success=True,
        message="Directive inbox retrieved successfully.",
        data=result.model_dump(),
    )


@router.get("/directives/conversations/{conversation_id}", response_model=ApiResponse)
async def get_participant_directive_conversation(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieves full conversation thread for an authorized participant and records read receipts."""
    VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    detail = await VcDirectivesService.get_conversation_detail(
        db=db,
        conversation_id=conversation_id,
        viewer=current_user,
    )
    return ApiResponse(
        success=True,
        message="Directive conversation retrieved successfully.",
        data=detail.model_dump(),
    )


@router.post("/directives/conversations/{conversation_id}/messages", response_model=ApiResponse, status_code=status.HTTP_201_CREATED)
async def post_participant_directive_message(
    conversation_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Posts a reply (with optional attachments) from a conversation participant while active."""
    VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    message_text, files, client_msg_id = await _parse_message_request(request)
    msg_out = await VcDirectivesService.post_message(
        db=db,
        conversation_id=conversation_id,
        sender=current_user,
        message_text=message_text,
        files=files,
        client_msg_id=client_msg_id,
    )
    return ApiResponse(
        success=True,
        message="Reply sent successfully.",
        data=msg_out.model_dump(),
    )


@router.patch("/directives/conversations/{conversation_id}/status", response_model=ApiResponse)
@router.patch("/directives/conversations/{conversation_id}/acknowledge", response_model=ApiResponse)
async def update_authority_directive_status(
    conversation_id: uuid.UUID,
    payload: VcDirectiveStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Allows the designated recipient authority to mark a directive ACKNOWLEDGED or ACTION_IN_PROGRESS."""
    VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    summary = await VcDirectivesService.update_authority_status(
        db=db,
        conversation_id=conversation_id,
        authority_user=current_user,
        new_status=payload.status,
        note=payload.note,
    )
    return ApiResponse(
        success=True,
        message=f"Directive marked as {summary.status}.",
        data=summary.model_dump(),
    )


@router.get("/directives/attachments/{attachment_id}/download")
@router.get("/vc/directives/attachments/{attachment_id}/download")
def download_directive_attachment(
    attachment_id: uuid.UUID,
    inline: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Authenticated attachment download enforcing strict conversation participant membership."""
    file_path, original_filename, mime_type = VcDirectivesService.get_attachment_for_download(
        db=db,
        attachment_id=attachment_id,
        caller=current_user,
    )
    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=original_filename,
        headers={
            "Content-Disposition": f'{disposition}; filename="{original_filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/directives/conversations/{conversation_id}/ws-ticket", response_model=ApiResponse)
@router.post("/vc/directives/conversations/{conversation_id}/ws-ticket", response_model=ApiResponse)
def issue_directive_ws_ticket(
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Issues a short-lived (60s) single-use WebSocket ticket for a verified conversation participant."""
    VcDirectivesService.ensure_eligible_authority_caller(db, current_user)
    conv = db.scalar(
        select(VcDirectiveConversation).where(VcDirectiveConversation.id == conversation_id)
    )
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Directive conversation not found.",
        )
    VcDirectivesService.assert_participant_access(conv, current_user)

    ticket = vc_directives_ws_manager.create_ticket(
        user_id=current_user.id,
        conversation_id=conv.id,
        ttl_seconds=60,
    )
    return ApiResponse(
        success=True,
        message="WebSocket connection ticket issued.",
        data={
            "ticket": ticket,
            "expires_in_seconds": 60,
            "conversation_id": str(conv.id),
        },
    )


# ============================================================================
# 3. REAL-TIME WEB SOCKET ENDPOINT
# ============================================================================


def _lookup_active_ws_user(db: Session, user_id: uuid.UUID) -> Optional[User]:
    return db.scalar(
        select(User).where(
            User.id == user_id,
            User.is_active.is_(True),
            User.is_deleted.is_(False),
        )
    )


async def _authenticate_directive_ws_user(
    websocket: WebSocket,
    db: Session,
    conversation_id: Optional[uuid.UUID] = None,
) -> tuple[Optional[User], Optional[str]]:
    """Shared ticket / Sec-WebSocket-Protocol / cookie authentication for VC Directives WS endpoints."""
    authenticated_user: Optional[User] = None
    subprotocol_selected: Optional[str] = None

    def _consume(ticket_val: str) -> Optional[uuid.UUID]:
        if conversation_id is not None:
            return vc_directives_ws_manager.consume_ticket(ticket_val, conversation_id)
        return vc_directives_ws_manager.consume_user_ticket(ticket_val)

    # 1. Single-use ticket in query param (never a JWT)
    ticket = websocket.query_params.get("ticket")
    if ticket:
        t_user_id = _consume(ticket)
        if t_user_id:
            authenticated_user = _lookup_active_ws_user(db, t_user_id)

    # 2. Sec-WebSocket-Protocol fallback
    if not authenticated_user:
        subprotocols_raw = websocket.headers.get("sec-websocket-protocol", "")
        if subprotocols_raw:
            for item in [s.strip() for s in subprotocols_raw.split(",")]:
                candidate_token = None
                if item.startswith("vyasa-ticket."):
                    cand_ticket = item.split("vyasa-ticket.", 1)[1].strip()
                    t_user_id = _consume(cand_ticket)
                    if t_user_id:
                        u = _lookup_active_ws_user(db, t_user_id)
                        if u:
                            authenticated_user = u
                            subprotocol_selected = item
                            break
                elif item.startswith("bearer."):
                    candidate_token = item.split("bearer.", 1)[1].strip()
                elif item.startswith("vyasa-auth."):
                    candidate_token = item.split("vyasa-auth.", 1)[1].strip()

                if candidate_token:
                    try:
                        payload = jwt.decode(
                            candidate_token,
                            settings.SECRET_KEY,
                            algorithms=[settings.ALGORITHM],
                            issuer=settings.SERVICE_NAME,
                        )
                        user_id_str = payload.get("sub")
                        if user_id_str:
                            u = _lookup_active_ws_user(db, uuid.UUID(user_id_str))
                            if u and is_token_version_valid(payload, u):
                                authenticated_user = u
                                subprotocol_selected = item
                                break
                    except Exception:
                        pass

    # 3. Cookie fallback
    if not authenticated_user:
        cookie_token = websocket.cookies.get("access_token") or websocket.cookies.get("token")
        if cookie_token:
            try:
                payload = jwt.decode(
                    cookie_token,
                    settings.SECRET_KEY,
                    algorithms=[settings.ALGORITHM],
                    issuer=settings.SERVICE_NAME,
                )
                user_id_str = payload.get("sub")
                if user_id_str:
                    u = _lookup_active_ws_user(db, uuid.UUID(user_id_str))
                    if u and is_token_version_valid(payload, u):
                        authenticated_user = u
            except Exception:
                pass

    return authenticated_user, subprotocol_selected


@router.websocket("/directives/ws")
async def vc_directive_user_unread_websocket(
    websocket: WebSocket,
    db: Session = Depends(get_db),
):
    """
    Real-time user-scoped WebSocket pushing live `unread_count_updated` events
    to the sidebar badge without exposing unread counts to other users.
    """
    authenticated_user, subprotocol_selected = await _authenticate_directive_ws_user(
        websocket=websocket,
        db=db,
        conversation_id=None,
    )
    if not authenticated_user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        VcDirectivesService.ensure_eligible_authority_caller(db, authenticated_user)
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    if subprotocol_selected:
        await websocket.accept(subprotocol=subprotocol_selected)
    else:
        await websocket.accept()

    await vc_directives_ws_manager.connect_user(authenticated_user.id, websocket)
    try:
        initial_count = VcDirectivesService.get_unread_count(db, authenticated_user)
        await websocket.send_json({
            "type": "unread_count_updated",
            "unread_count": initial_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict):
                continue
            action = data.get("action") or data.get("type")
            if action == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
            elif action == "refresh":
                refreshed = VcDirectivesService.get_unread_count(db, authenticated_user)
                await websocket.send_json({
                    "type": "unread_count_updated",
                    "unread_count": refreshed,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
    except WebSocketDisconnect:
        vc_directives_ws_manager.disconnect_user(authenticated_user.id, websocket)
    except Exception as exc:
        logger.warning("[VcDirectivesWS] User badge socket error: %s", exc)
        vc_directives_ws_manager.disconnect_user(authenticated_user.id, websocket)


@router.websocket("/directives/conversations/{conversation_id}/ws")
async def vc_directive_websocket(
    websocket: WebSocket,
    conversation_id: uuid.UUID,
    db: Session = Depends(get_db),
):
    """
    Real-time two-way WebSocket for VC directive conversations.
    - Authenticates via single-use ticket (?ticket= or vyasa-ticket.<ticket>),
      Sec-WebSocket-Protocol (bearer.<jwt> / vyasa-auth.<jwt>), or cookie.
    - Never accepts raw JWT in query string.
    - Enforces token_version, active non-deleted status, and strict participant isolation.
    - Persists every message to PostgreSQL before broadcasting.
    """
    authenticated_user, subprotocol_selected = await _authenticate_directive_ws_user(
        websocket=websocket,
        db=db,
        conversation_id=conversation_id,
    )

    if not authenticated_user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    conv = db.scalar(
        select(VcDirectiveConversation).where(VcDirectiveConversation.id == conversation_id)
    )
    if not conv:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        VcDirectivesService.assert_participant_access(conv, authenticated_user)
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    if subprotocol_selected:
        await websocket.accept(subprotocol=subprotocol_selected)
    else:
        await websocket.accept()

    role_label = "VICE_CHANCELLOR" if authenticated_user.id == conv.vc_user_id else conv.participant_role_snapshot
    await vc_directives_ws_manager.connect(
        conversation_id=conv.id,
        websocket=websocket,
        user_id=authenticated_user.id,
        role_label=role_label,
    )

    # Deliver any pending messages & acknowledge connection
    await VcDirectivesService.mark_pending_delivered(db, conv.id, authenticated_user)
    try:
        await websocket.send_json({
            "type": "connection_established",
            "conversation_id": str(conv.id),
            "user_id": str(authenticated_user.id),
            "role_label": role_label,
            "is_terminated": conv.is_terminated,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        pass

    try:
        while True:
            data = await websocket.receive_json()
            if not isinstance(data, dict):
                await vc_directives_ws_manager.send_error(websocket, "MALFORMED_PAYLOAD", "Payload must be a JSON object.")
                continue

            action = data.get("action") or data.get("type")

            if action == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
                continue

            if action == "mark_read":
                await VcDirectivesService.mark_messages_read(db, conv.id, authenticated_user)
                continue

            if vc_directives_ws_manager.is_rate_limited(conv.id, websocket, max_messages=10, window_seconds=3.0):
                await vc_directives_ws_manager.send_error(
                    websocket,
                    "RATE_LIMITED",
                    "Message rate limit exceeded. Please wait a moment.",
                )
                continue

            if action in ("send_message", "message", "chat_message") or "message_text" in data:
                raw_text = data.get("message_text")
                client_msg_id = data.get("client_msg_id")

                if not raw_text or not isinstance(raw_text, str) or not raw_text.strip():
                    await vc_directives_ws_manager.send_error(websocket, "VALIDATION_ERROR", "Message text cannot be empty.")
                    continue

                try:
                    msg_out = await VcDirectivesService.post_message(
                        db=db,
                        conversation_id=conv.id,
                        sender=authenticated_user,
                        message_text=raw_text,
                        files=None,
                        client_msg_id=str(client_msg_id) if client_msg_id else None,
                    )
                    await vc_directives_ws_manager.send_ack(
                        websocket=websocket,
                        message_id=str(msg_out.id),
                        client_msg_id=str(client_msg_id) if client_msg_id else None,
                    )
                except HTTPException as exc:
                    err_code = "CONVERSATION_TERMINATED" if exc.status_code == status.HTTP_409_CONFLICT else "FORBIDDEN"
                    await vc_directives_ws_manager.send_error(websocket, err_code, str(exc.detail))
                except Exception as exc:
                    logger.error("[VcDirectivesWS] Persistence error: %s", exc, exc_info=True)
                    await vc_directives_ws_manager.send_error(
                        websocket,
                        "PERSISTENCE_FAILED",
                        "Failed to persist message. Message was not broadcast.",
                    )
            else:
                await vc_directives_ws_manager.send_error(
                    websocket,
                    "UNSUPPORTED_ACTION",
                    f"Action '{action}' is not supported.",
                )
    except WebSocketDisconnect:
        vc_directives_ws_manager.disconnect(conv.id, websocket)
    except Exception as exc:
        logger.warning("[VcDirectivesWS] Unexpected socket error: %s", exc)
        vc_directives_ws_manager.disconnect(conv.id, websocket)
