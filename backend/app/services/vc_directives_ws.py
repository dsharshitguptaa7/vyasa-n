"""
VYASA VC Directives & Communications Real-Time WebSocket Manager (Phase 2B).

Reuses the proven CommitteeChatConnectionManager architecture:
- Short-lived single-use tickets (60s TTL, never exposing JWTs in WS query URLs).
- Isolated rooms keyed strictly by conversation_id.
- Per-connection sliding-window rate limiting.
- Resilient broadcasting with dead-connection pruning.
"""
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import secrets
import time
from typing import Dict, List, Optional, Set, Tuple
import uuid
from fastapi import WebSocket

logger = logging.getLogger("vyasa.vc.directives_ws")


@dataclass
class VcWsConnectionMeta:
    user_id: uuid.UUID
    role_label: str
    connected_at: float = field(default_factory=time.time)
    message_timestamps: List[float] = field(default_factory=list)


@dataclass
class VcWsTicket:
    user_id: uuid.UUID
    conversation_id: uuid.UUID
    expires_at: float


class VcDirectivesWsManager:
    """Manages active WebSocket connections for two-way VC directive conversations."""

    def __init__(self) -> None:
        self._rooms: Dict[uuid.UUID, Dict[WebSocket, VcWsConnectionMeta]] = {}
        self._tickets: Dict[str, VcWsTicket] = {}
        self._user_sockets: Dict[uuid.UUID, Set[WebSocket]] = {}
        self._user_tickets: Dict[str, Tuple[uuid.UUID, float]] = {}
        self._lock = asyncio.Lock()

    def create_user_ticket(
        self,
        user_id: uuid.UUID,
        ttl_seconds: int = 60,
    ) -> str:
        self._purge_expired_tickets()
        token = secrets.token_urlsafe(32)
        self._user_tickets[token] = (user_id, time.time() + ttl_seconds)
        return token

    def consume_user_ticket(self, token: str) -> Optional[uuid.UUID]:
        self._purge_expired_tickets()
        item = self._user_tickets.pop(token, None)
        if not item:
            return None
        user_id, expires_at = item
        if expires_at < time.time():
            return None
        return user_id

    async def connect_user(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        async with self._lock:
            if user_id not in self._user_sockets:
                self._user_sockets[user_id] = set()
            self._user_sockets[user_id].add(websocket)

    def disconnect_user(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        sockets = self._user_sockets.get(user_id)
        if sockets:
            sockets.discard(websocket)
            if not sockets:
                del self._user_sockets[user_id]

    async def broadcast_user_event(self, user_id: uuid.UUID, payload: dict) -> None:
        sockets = self._user_sockets.get(user_id)
        if not sockets:
            return
        dead: List[WebSocket] = []
        for conn in list(sockets):
            try:
                await conn.send_json(payload)
            except Exception as exc:
                logger.warning("[VcDirectivesWS] User badge push failed for %s: %s", user_id, exc)
                dead.append(conn)
        for conn in dead:
            self.disconnect_user(user_id, conn)

    def create_ticket(
        self,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        ttl_seconds: int = 60,
    ) -> str:
        self._purge_expired_tickets()
        token = secrets.token_urlsafe(32)
        self._tickets[token] = VcWsTicket(
            user_id=user_id,
            conversation_id=conversation_id,
            expires_at=time.time() + ttl_seconds,
        )
        return token

    def consume_ticket(
        self,
        token: str,
        conversation_id: uuid.UUID,
    ) -> Optional[uuid.UUID]:
        self._purge_expired_tickets()
        ticket = self._tickets.pop(token, None)
        if not ticket:
            return None
        if ticket.expires_at < time.time():
            return None
        if ticket.conversation_id != conversation_id:
            return None
        return ticket.user_id

    def _purge_expired_tickets(self) -> None:
        now = time.time()
        expired = [t for t, data in self._tickets.items() if data.expires_at < now]
        for t in expired:
            self._tickets.pop(t, None)
        expired_user = [t for t, (_, exp) in self._user_tickets.items() if exp < now]
        for t in expired_user:
            self._user_tickets.pop(t, None)

    async def connect(
        self,
        conversation_id: uuid.UUID,
        websocket: WebSocket,
        user_id: uuid.UUID,
        role_label: str,
    ) -> None:
        async with self._lock:
            if conversation_id not in self._rooms:
                self._rooms[conversation_id] = {}
            self._rooms[conversation_id][websocket] = VcWsConnectionMeta(
                user_id=user_id,
                role_label=role_label,
            )

    def disconnect(self, conversation_id: uuid.UUID, websocket: WebSocket) -> None:
        if conversation_id in self._rooms:
            self._rooms[conversation_id].pop(websocket, None)
            if not self._rooms[conversation_id]:
                del self._rooms[conversation_id]

    def has_active_user_in_room(
        self,
        conversation_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        room = self._rooms.get(conversation_id, {})
        return any(meta.user_id == user_id for meta in room.values())

    def is_rate_limited(
        self,
        conversation_id: uuid.UUID,
        websocket: WebSocket,
        max_messages: int = 10,
        window_seconds: float = 3.0,
    ) -> bool:
        meta = self._rooms.get(conversation_id, {}).get(websocket)
        if not meta:
            return False
        now = time.time()
        meta.message_timestamps = [t for t in meta.message_timestamps if now - t < window_seconds]
        if len(meta.message_timestamps) >= max_messages:
            return True
        meta.message_timestamps.append(now)
        return False

    async def broadcast(self, conversation_id: uuid.UUID, payload: dict) -> None:
        room = self._rooms.get(conversation_id)
        if not room:
            return
        dead: List[WebSocket] = []
        for conn in list(room.keys()):
            try:
                await conn.send_json(payload)
            except Exception as exc:
                logger.warning("[VcDirectivesWS] Send failed in room %s: %s", conversation_id, exc)
                dead.append(conn)
        for conn in dead:
            self.disconnect(conversation_id, conn)

    async def send_error(self, websocket: WebSocket, error_code: str, detail: str) -> None:
        try:
            await websocket.send_json({
                "type": "error",
                "error_code": error_code,
                "detail": detail,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
        except Exception:
            pass

    async def send_ack(
        self,
        websocket: WebSocket,
        message_id: str,
        client_msg_id: Optional[str] = None,
    ) -> None:
        try:
            frame = {
                "type": "message_ack",
                "message_id": message_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if client_msg_id:
                frame["client_msg_id"] = client_msg_id
            await websocket.send_json(frame)
        except Exception:
            pass


vc_directives_ws_manager = VcDirectivesWsManager()
