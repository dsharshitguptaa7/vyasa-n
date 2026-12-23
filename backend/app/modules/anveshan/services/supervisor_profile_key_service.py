"""
ANVESHAN Supervisor Profile Secret Key, Public Identity Verification,
Limited Editing Session, and Direct 7-Field Profile Update Service.

Security invariants:
- 8-char alphanumeric Secret Keys (A-Z, a-z, 0-9) generated via `secrets.choice`.
- Stored strictly as salted HMAC-SHA256 using `settings.SECRET_KEY` (never plaintext).
- Never logged in audit logs, application logs, or error messages.
- Purpose-scoped JWT (`iss="vyasa-anveshan-profile-edit"`) stored in an
  HttpOnly cookie + double-submit CSRF header (`X-Anveshan-Edit-Csrf`), bound to
  `supervisor_id`, `key_version`, and `active_session_jti`, valid until explicit
  logout or Manager revocation/regeneration.
- Rate limiting & temporary lockout on repeated failed verification attempts.
- Manager-only key management (`require_phd_manager` excludes `super_admin`).
"""
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import string
import threading
from typing import Deque, Dict, List, Optional, Tuple
import uuid

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.atharva_veda.nivaran.models.taxonomy import Subject
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.anveshan.profile_key_models import AnveshanSupervisorProfileKey
from app.modules.anveshan.profile_key_schemas import (
    PublicProfileDirectUpdateRequest,
    PublicProfileEditStateOut,
    PublicProfileOptionItemOut,
    SupervisorProfileKeyIssuedOut,
    SupervisorProfileKeyStatusOut,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
    build_public_slug,
)
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.exceptions import (
    PhdConflictError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdValidationError,
)
from app.modules.sama_veda.phd.models.registry import PhdResearchCentre, PhdSupervisor

SECRET_KEY_ALPHABET = string.ascii_uppercase + string.ascii_lowercase + string.digits
SECRET_KEY_LENGTH = 8
EDIT_SESSION_COOKIE_NAME = "anveshan_sup_edit_session"
EDIT_SESSION_ISSUER = "vyasa-anveshan-profile-edit"
EDIT_SESSION_PURPOSE = "anveshan_supervisor_profile_edit"

MAX_FAILED_VERIFICATIONS = 5
VERIFICATION_WINDOW_MINUTES = 15
LOCKOUT_DURATION_MINUTES = 15
ORIGIN_MAX_ATTEMPTS_PER_WINDOW = 20
ORIGIN_TARGET_MAX_FAILURES = 10


class ProfileVerificationRateLimitError(Exception):
    """Raised when verification attempts exceed rate limit or trigger lockout (HTTP 429)."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ProfileVerificationUnauthorizedError(Exception):
    """Raised when credentials or limited editing session are invalid/expired (HTTP 401)."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class _SlidingWindowThrottle:
    """Thread-safe in-memory sliding-window throttle for origin IP controls."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: Dict[str, Deque[datetime]] = defaultdict(deque)

    def _prune(self, dq: Deque[datetime], cutoff: datetime) -> None:
        while dq and dq[0] < cutoff:
            dq.popleft()

    def check_and_record(
        self, bucket: str, *, max_events: int, window_minutes: int, now: datetime
    ) -> bool:
        cutoff = now - timedelta(minutes=window_minutes)
        with self._lock:
            dq = self._events[bucket]
            self._prune(dq, cutoff)
            if len(dq) >= max_events:
                return False
            dq.append(now)
            return True

    def count(self, bucket: str, *, window_minutes: int, now: datetime) -> int:
        cutoff = now - timedelta(minutes=window_minutes)
        with self._lock:
            dq = self._events[bucket]
            self._prune(dq, cutoff)
            return len(dq)

    def record(self, bucket: str, *, now: datetime) -> None:
        with self._lock:
            self._events[bucket].append(now)

    def clear_prefix(self, prefix: str) -> None:
        with self._lock:
            keys = [k for k in self._events if k.startswith(prefix)]
            for k in keys:
                del self._events[k]

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


_origin_throttle = _SlidingWindowThrottle()


def reset_profile_verification_throttle_for_tests() -> None:
    """Reset in-memory origin throttle buckets between automated tests."""
    _origin_throttle.reset()


def generate_profile_secret_key() -> str:
    """Generate an 8-character cryptographically random alphanumeric key (A-Z, a-z, 0-9)."""
    return "".join(secrets.choice(SECRET_KEY_ALPHABET) for _ in range(SECRET_KEY_LENGTH))


def hash_profile_secret_key(
    raw_key: str,
    supervisor_id: uuid.UUID,
    salt: Optional[str] = None,
) -> str:
    """Compute salted keyed HMAC-SHA256 digest using server-side SECRET_KEY."""
    used_salt = salt or secrets.token_hex(16)
    msg = f"anveshan-sup-profile-key:{supervisor_id}:{used_salt}:{raw_key}".encode("utf-8")
    digest = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        msg,
        hashlib.sha256,
    ).hexdigest()
    return f"hmac_sha256${used_salt}${digest}"


def verify_profile_secret_key(
    raw_key: str,
    stored_hash: Optional[str],
    supervisor_id: uuid.UUID,
) -> bool:
    """Constant-time verification of a Secret Key against stored HMAC-SHA256 hash."""
    if not stored_hash or not raw_key:
        return False
    try:
        parts = stored_hash.split("$")
        if len(parts) != 3 or parts[0] != "hmac_sha256":
            return False
        salt, expected_digest = parts[1], parts[2]
        recomputed = hash_profile_secret_key(raw_key, supervisor_id, salt=salt)
        recomputed_digest = recomputed.split("$")[2]
        return hmac.compare_digest(recomputed_digest, expected_digest)
    except Exception:
        return False


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _create_edit_session_token(
    *,
    supervisor_id: uuid.UUID,
    key_version: int,
    jti: str,
    csrf_token: str,
    now: datetime,
) -> str:
    payload = {
        "iss": EDIT_SESSION_ISSUER,
        "purpose": EDIT_SESSION_PURPOSE,
        "sup_id": str(supervisor_id),
        "kv": int(key_version),
        "jti": jti,
        "csrf": csrf_token,
        "iat": now,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _decode_edit_session_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            issuer=EDIT_SESSION_ISSUER,
        )
        if payload.get("purpose") != EDIT_SESSION_PURPOSE:
            return None
        return payload
    except jwt.PyJWTError:
        return None


def _audit_profile_key_event(
    db: Session,
    *,
    action: str,
    actor_user_id: Optional[uuid.UUID],
    entity_id: uuid.UUID,
    audit_meta: RequestAuditMeta,
    details: dict,
) -> None:
    from app.core.audit import CentralAuditService

    CentralAuditService.log(
        db,
        module="anveshan",
        action=action,
        entity_name="PhdSupervisor",
        entity_id=entity_id,
        actor_user_id=actor_user_id,
        ip_address=audit_meta.ip_address,
        user_agent=audit_meta.user_agent,
        details=details,
    )


class SupervisorProfileKeyService:
    """Manages Supervisor Profile Secret Keys, public verification, and 7-field updates."""

    @staticmethod
    def _get_supervisor_or_404(db: Session, supervisor_id: uuid.UUID) -> PhdSupervisor:
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == supervisor_id))
        if not sup:
            raise PhdNotFoundError("Supervisor record not found.")
        return sup

    @staticmethod
    def _build_status_out(
        sup: PhdSupervisor,
        row: Optional[AnveshanSupervisorProfileKey],
        now: Optional[datetime] = None,
    ) -> SupervisorProfileKeyStatusOut:
        ref_now = now or datetime.now(timezone.utc)
        locked_until = _ensure_utc(row.locked_until) if row else None
        is_locked = bool(locked_until and locked_until > ref_now)
        return SupervisorProfileKeyStatusOut(
            supervisor_id=sup.id,
            full_name=sup.full_name,
            employee_or_faculty_code=sup.employee_or_faculty_code,
            is_configured=bool(row and row.is_active and row.key_hash),
            key_version=row.key_version if row else 0,
            issued_at=row.issued_at if row else None,
            revoked_at=row.revoked_at if row else None,
            last_verified_at=row.last_verified_at if row else None,
            is_locked=is_locked,
            locked_until=locked_until if is_locked else None,
        )

    @classmethod
    def get_key_status(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
    ) -> SupervisorProfileKeyStatusOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may inspect Supervisor Secret Key status."
            )
        sup = cls._get_supervisor_or_404(db, supervisor_id)
        row = db.scalar(
            select(AnveshanSupervisorProfileKey).where(
                AnveshanSupervisorProfileKey.supervisor_id == supervisor_id
            )
        )
        return cls._build_status_out(sup, row)

    @classmethod
    def generate_key(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorProfileKeyIssuedOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may generate Supervisor Secret Keys."
            )
        sup = db.scalar(
            select(PhdSupervisor)
            .where(PhdSupervisor.id == supervisor_id)
            .with_for_update()
        )
        if not sup:
            raise PhdNotFoundError("Supervisor record not found.")
        if not sup.is_active:
            raise PhdValidationError(
                "Cannot generate a Secret Key for an inactive Supervisor record."
            )
        if not (sup.employee_or_faculty_code and sup.employee_or_faculty_code.strip()):
            raise PhdValidationError(
                "Supervisor must have an institutional Employee ID before generating a Secret Key."
            )

        row = db.scalar(
            select(AnveshanSupervisorProfileKey)
            .where(AnveshanSupervisorProfileKey.supervisor_id == supervisor_id)
            .with_for_update()
        )
        if row and row.is_active and row.key_hash:
            raise PhdConflictError(
                "An active Secret Key is already configured for this Supervisor. Use Regenerate to replace it."
            )

        now = datetime.now(timezone.utc)
        raw_key = generate_profile_secret_key()
        hashed = hash_profile_secret_key(raw_key, supervisor_id)

        if not row:
            row = AnveshanSupervisorProfileKey(
                supervisor_id=supervisor_id,
                key_hash=hashed,
                is_active=True,
                key_version=1,
                issued_by_user_id=actor.user_id,
                issued_at=now,
            )
            db.add(row)
        else:
            row.key_hash = hashed
            row.is_active = True
            row.key_version = int(row.key_version or 0) + 1
            row.active_session_jti = None
            row.active_session_expires_at = None
            row.issued_by_user_id = actor.user_id
            row.issued_at = now
            row.revoked_by_user_id = None
            row.revoked_at = None
            row.failed_attempts = 0
            row.first_failed_at = None
            row.locked_until = None

        db.flush()
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PROFILE_KEY_GENERATED",
            actor_user_id=actor.user_id,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "key_version": row.key_version,
            },
        )
        db.commit()
        db.refresh(row)
        return SupervisorProfileKeyIssuedOut(
            status=cls._build_status_out(sup, row, now=now),
            secret_key=raw_key,
        )

    @classmethod
    def regenerate_key(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorProfileKeyIssuedOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may regenerate Supervisor Secret Keys."
            )
        sup = db.scalar(
            select(PhdSupervisor)
            .where(PhdSupervisor.id == supervisor_id)
            .with_for_update()
        )
        if not sup:
            raise PhdNotFoundError("Supervisor record not found.")
        if not sup.is_active:
            raise PhdValidationError(
                "Cannot regenerate a Secret Key for an inactive Supervisor record."
            )
        if not (sup.employee_or_faculty_code and sup.employee_or_faculty_code.strip()):
            raise PhdValidationError(
                "Supervisor must have an institutional Employee ID before generating a Secret Key."
            )

        now = datetime.now(timezone.utc)
        raw_key = generate_profile_secret_key()
        hashed = hash_profile_secret_key(raw_key, supervisor_id)

        row = db.scalar(
            select(AnveshanSupervisorProfileKey)
            .where(AnveshanSupervisorProfileKey.supervisor_id == supervisor_id)
            .with_for_update()
        )
        if not row:
            row = AnveshanSupervisorProfileKey(
                supervisor_id=supervisor_id,
                key_hash=hashed,
                is_active=True,
                key_version=1,
                issued_by_user_id=actor.user_id,
                issued_at=now,
            )
            db.add(row)
        else:
            row.key_hash = hashed
            row.is_active = True
            row.key_version = int(row.key_version or 0) + 1
            row.active_session_jti = None
            row.active_session_expires_at = None
            row.issued_by_user_id = actor.user_id
            row.issued_at = now
            row.revoked_by_user_id = None
            row.revoked_at = None
            row.failed_attempts = 0
            row.first_failed_at = None
            row.locked_until = None

        db.flush()
        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PROFILE_KEY_REGENERATED",
            actor_user_id=actor.user_id,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "key_version": row.key_version,
            },
        )
        db.commit()
        db.refresh(row)
        return SupervisorProfileKeyIssuedOut(
            status=cls._build_status_out(sup, row, now=now),
            secret_key=raw_key,
        )

    @classmethod
    def revoke_key(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorProfileKeyStatusOut:
        if not actor.is_manager:
            raise PhdPermissionError(
                "Only SHODHSETU Research Managers may revoke Supervisor Secret Keys."
            )
        sup = cls._get_supervisor_or_404(db, supervisor_id)
        row = db.scalar(
            select(AnveshanSupervisorProfileKey)
            .where(AnveshanSupervisorProfileKey.supervisor_id == supervisor_id)
            .with_for_update()
        )
        if not row or not row.is_active:
            raise PhdConflictError("No active Secret Key is configured for this Supervisor.")

        now = datetime.now(timezone.utc)
        row.key_hash = None
        row.is_active = False
        row.key_version = int(row.key_version or 0) + 1
        row.active_session_jti = None
        row.active_session_expires_at = None
        row.revoked_by_user_id = actor.user_id
        row.revoked_at = now

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PROFILE_KEY_REVOKED",
            actor_user_id=actor.user_id,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "key_version": row.key_version,
            },
        )
        db.commit()
        db.refresh(row)
        return cls._build_status_out(sup, row, now=now)

    @staticmethod
    def _resolve_public_supervisor_by_id_or_slug(
        db: Session, id_or_slug: str
    ) -> PhdSupervisor:
        target = id_or_slug.strip()
        parsed_uuid: Optional[uuid.UUID] = None
        try:
            parsed_uuid = uuid.UUID(target)
        except ValueError:
            parsed_uuid = None

        pub_rows = db.scalars(
            select(AnveshanPublicProfile).where(
                AnveshanPublicProfile.target_type.in_(["SUPERVISOR", "FACULTY_RESEARCHER"]),
                AnveshanPublicProfile.is_public_visible.is_(True),
            )
        ).all()
        sup_by_id = {
            s.id: s
            for s in db.scalars(select(PhdSupervisor)).all()
        }

        for pub in pub_rows:
            if not pub.supervisor_id:
                continue
            sup = sup_by_id.get(pub.supervisor_id)
            if not sup:
                continue
            from app.modules.anveshan.services.public_repository_service import (
                AnveshanPublicRepositoryService,
            )

            if not AnveshanPublicRepositoryService.is_supervisor_publicly_active(db, sup):
                continue
            slug = pub.public_slug or build_public_slug(sup.full_name, sup.id)
            if (parsed_uuid and sup.id == parsed_uuid) or slug == target:
                return sup
        raise PhdNotFoundError("Public supervisor profile not found.")

    @classmethod
    def verify_public_profile_credentials(
        cls,
        db: Session,
        *,
        id_or_slug: str,
        employee_id: str,
        secret_key: str,
        audit_meta: RequestAuditMeta,
    ) -> Tuple[str, str, Optional[datetime], PublicProfileEditStateOut]:
        now = datetime.now(timezone.utc)
        origin_ip = (audit_meta.ip_address or "unknown").strip() or "unknown"

        # 1. Origin-level request rate limit
        if not _origin_throttle.check_and_record(
            f"ip:{origin_ip}",
            max_events=ORIGIN_MAX_ATTEMPTS_PER_WINDOW,
            window_minutes=VERIFICATION_WINDOW_MINUTES,
            now=now,
        ):
            raise ProfileVerificationRateLimitError(
                "Too many verification attempts from this network origin. Please try again later."
            )

        sup = cls._resolve_public_supervisor_by_id_or_slug(db, id_or_slug)

        # 2. Origin+Target failure throttle
        target_fail_bucket = f"ip_sup:{origin_ip}:{sup.id}"
        if (
            _origin_throttle.count(
                target_fail_bucket, window_minutes=VERIFICATION_WINDOW_MINUTES, now=now
            )
            >= ORIGIN_TARGET_MAX_FAILURES
        ):
            raise ProfileVerificationRateLimitError(
                "Too many failed verification attempts for this profile. Please wait before trying again."
            )

        if not sup.is_active:
            raise ProfileVerificationUnauthorizedError(
                "This Supervisor profile is not active for self-service updates."
            )

        key_row = db.scalar(
            select(AnveshanSupervisorProfileKey)
            .where(AnveshanSupervisorProfileKey.supervisor_id == sup.id)
            .with_for_update()
        )
        if not key_row or not key_row.is_active or not key_row.key_hash:
            _origin_throttle.record(target_fail_bucket, now=now)
            raise ProfileVerificationUnauthorizedError(
                "Invalid Employee ID or Secret Key."
            )

        locked_until = _ensure_utc(key_row.locked_until)
        if locked_until and locked_until > now:
            raise ProfileVerificationRateLimitError(
                "Verification is temporarily locked due to repeated failed attempts. Please try again later."
            )

        emp_expected = (sup.employee_or_faculty_code or "").strip().lower()
        emp_provided = employee_id.strip().lower()
        emp_match = bool(emp_expected) and hmac.compare_digest(
            emp_expected.encode("utf-8"), emp_provided.encode("utf-8")
        )
        key_match = verify_profile_secret_key(secret_key.strip(), key_row.key_hash, sup.id)

        if not (emp_match and key_match):
            _origin_throttle.record(target_fail_bucket, now=now)
            first_failed = _ensure_utc(key_row.first_failed_at)
            if (
                first_failed is None
                or (now - first_failed) > timedelta(minutes=VERIFICATION_WINDOW_MINUTES)
            ):
                key_row.failed_attempts = 1
                key_row.first_failed_at = now
            else:
                key_row.failed_attempts = int(key_row.failed_attempts or 0) + 1

            locked_now = False
            if key_row.failed_attempts >= MAX_FAILED_VERIFICATIONS:
                key_row.locked_until = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
                locked_now = True

            _audit_profile_key_event(
                db,
                action="ANVESHAN_SUPERVISOR_PROFILE_KEY_VERIFY_FAILED",
                actor_user_id=None,
                entity_id=sup.id,
                audit_meta=audit_meta,
                details={
                    "supervisor_id": str(sup.id),
                    "failed_attempts": key_row.failed_attempts,
                    "locked": locked_now,
                },
            )
            db.commit()
            if locked_now:
                raise ProfileVerificationRateLimitError(
                    "Verification is temporarily locked due to repeated failed attempts. Please try again later."
                )
            raise ProfileVerificationUnauthorizedError("Invalid Employee ID or Secret Key.")

        # Success: reset lockout counters & mint purpose-specific session (valid until logout or key revocation/regeneration)
        jti = uuid.uuid4().hex
        csrf_token = secrets.token_urlsafe(24)
        session_token = _create_edit_session_token(
            supervisor_id=sup.id,
            key_version=key_row.key_version,
            jti=jti,
            csrf_token=csrf_token,
            now=now,
        )

        key_row.failed_attempts = 0
        key_row.first_failed_at = None
        key_row.locked_until = None
        key_row.last_verified_at = now
        key_row.active_session_jti = jti
        key_row.active_session_expires_at = None
        _origin_throttle.clear_prefix(f"ip_sup:{origin_ip}:{sup.id}")

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PROFILE_KEY_VERIFIED",
            actor_user_id=None,
            entity_id=sup.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(sup.id),
                "key_version": key_row.key_version,
            },
        )
        db.commit()

        edit_state = cls._build_edit_state(db, sup=sup, session_expires_at=None)
        return session_token, csrf_token, None, edit_state

    @classmethod
    def authenticate_edit_session(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str] = None,
        require_csrf: bool = True,
    ) -> Tuple[PhdSupervisor, AnveshanSupervisorProfileKey, Optional[datetime]]:
        if not session_token:
            raise ProfileVerificationUnauthorizedError(
                "Profile editing session missing or expired. Please verify your credentials again."
            )
        payload = _decode_edit_session_token(session_token)
        if not payload:
            raise ProfileVerificationUnauthorizedError(
                "Profile editing session is invalid or expired. Please verify your credentials again."
            )

        if require_csrf:
            expected_csrf = str(payload.get("csrf") or "")
            provided_csrf = (csrf_header or "").strip()
            if not expected_csrf or not provided_csrf or not hmac.compare_digest(
                expected_csrf.encode("utf-8"), provided_csrf.encode("utf-8")
            ):
                raise ProfileVerificationUnauthorizedError(
                    "Invalid or missing CSRF verification token for profile editing session."
                )

        try:
            sup_id = uuid.UUID(str(payload.get("sup_id")))
        except ValueError as exc:
            raise ProfileVerificationUnauthorizedError("Invalid editing session subject.") from exc

        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == sup_id))
        if not sup or not sup.is_active:
            raise ProfileVerificationUnauthorizedError(
                "Supervisor account is inactive or unavailable."
            )

        key_row = db.scalar(
            select(AnveshanSupervisorProfileKey).where(
                AnveshanSupervisorProfileKey.supervisor_id == sup.id
            )
        )
        if not key_row or not key_row.is_active or not key_row.key_hash:
            raise ProfileVerificationUnauthorizedError(
                "Secret Key has been revoked. Please contact a SHODHSETU Manager."
            )
        if int(payload.get("kv", -1)) != int(key_row.key_version):
            raise ProfileVerificationUnauthorizedError(
                "Editing session invalidated because the Secret Key was updated or revoked."
            )
        if not key_row.active_session_jti or payload.get("jti") != key_row.active_session_jti:
            raise ProfileVerificationUnauthorizedError(
                "Editing session has been superseded or closed. Please verify again."
            )

        return sup, key_row, None

    @classmethod
    def _build_edit_state(
        cls,
        db: Session,
        *,
        sup: PhdSupervisor,
        session_expires_at: Optional[datetime] = None,
    ) -> PublicProfileEditStateOut:
        pub = db.scalar(
            select(AnveshanPublicProfile).where(
                AnveshanPublicProfile.supervisor_id == sup.id
            )
        )
        from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
            batch_load_supervisor_subjects,
        )

        sup_subjs = batch_load_supervisor_subjects(db, [sup]).get(sup.id, [])
        primary_subj = next((s for s in sup_subjs if s.id == sup.subject_id), None)
        rc = (
            db.scalar(select(PhdResearchCentre).where(PhdResearchCentre.id == sup.research_centre_id))
            if sup.research_centre_id
            else None
        )
        active_subjects = db.scalars(
            select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.name.asc())
        ).all()
        active_centres = db.scalars(
            select(PhdResearchCentre)
            .where(PhdResearchCentre.is_active.is_(True))
            .order_by(PhdResearchCentre.name.asc())
        ).all()

        return PublicProfileEditStateOut(
            supervisor_id=sup.id,
            full_name=sup.full_name,
            designation=sup.designation,
            session_expires_at=session_expires_at,
            academic_qualifications=(
                sup.academic_qualifications
                if sup.academic_qualifications is not None
                else (pub.academic_qualifications if pub else None)
            ),
            research_expertise=(
                sup.research_expertise
                if sup.research_expertise is not None
                else (pub.research_expertise if pub else None)
            ),
            research_interests=(
                sup.research_interests
                if sup.research_interests is not None
                else (pub.research_interests if pub else None)
            ),
            public_bio=pub.public_bio if pub else None,
            research_achievements=pub.research_achievements if pub else None,
            subject_id=sup.subject_id,
            subject_name=primary_subj.name if primary_subj else None,
            subject_ids=[s.id for s in sup_subjs],
            subject_names=[s.name for s in sup_subjs],
            research_centre_id=sup.research_centre_id,
            research_centre_name=rc.name if rc else None,
            subjects=[
                PublicProfileOptionItemOut(id=s.id, name=s.name, code=s.code)
                for s in active_subjects
            ],
            research_centres=[
                PublicProfileOptionItemOut(
                    id=c.id,
                    name=c.name,
                    code=c.centre_code,
                    city_or_campus=c.city_or_campus,
                )
                for c in active_centres
            ],
        )

    @classmethod
    def get_edit_state(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
    ) -> PublicProfileEditStateOut:
        sup, _, exp_dt = cls.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        return cls._build_edit_state(db, sup=sup, session_expires_at=exp_dt)

    @classmethod
    def update_direct_profile(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
        payload: PublicProfileDirectUpdateRequest,
        audit_meta: RequestAuditMeta,
    ) -> PublicProfileEditStateOut:
        sup, _, exp_dt = cls.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )

        # Re-lock Supervisor row inside transaction for atomic update
        locked_sup = db.scalar(
            select(PhdSupervisor)
            .where(PhdSupervisor.id == sup.id)
            .with_for_update()
        )
        if not locked_sup or not locked_sup.is_active:
            raise ProfileVerificationUnauthorizedError(
                "Supervisor account is inactive or unavailable."
            )

        fields = payload.model_fields_set
        changed_fields: List[str] = []

        # Validate all foreign keys BEFORE mutating any model attributes
        if "research_centre_id" in fields and payload.research_centre_id is not None:
            rc = db.scalar(
                select(PhdResearchCentre).where(
                    PhdResearchCentre.id == payload.research_centre_id
                )
            )
            if not rc or not rc.is_active:
                raise PhdValidationError(
                    "Selected Research Centre does not exist or is inactive."
                )

        pub, _ = AnveshanPublicRepositoryService._get_or_create_public_row(
            db,
            target_type=(locked_sup.faculty_category or "SUPERVISOR"),
            target_id=locked_sup.id,
        )
        pub.is_public_visible = True
        pub.is_qualifications_public = True
        pub.is_interests_public = True
        pub.is_achievements_public = True

        if "academic_qualifications" in fields:
            locked_sup.academic_qualifications = payload.academic_qualifications
            pub.academic_qualifications = payload.academic_qualifications
            changed_fields.append("academic_qualifications")

        if "research_expertise" in fields:
            locked_sup.research_expertise = payload.research_expertise
            pub.research_expertise = payload.research_expertise
            changed_fields.append("research_expertise")

        if "research_interests" in fields:
            locked_sup.research_interests = payload.research_interests
            pub.research_interests = payload.research_interests
            changed_fields.append("research_interests")

        if "public_bio" in fields:
            pub.public_bio = payload.public_bio
            changed_fields.append("public_bio")

        if "research_achievements" in fields:
            pub.research_achievements = payload.research_achievements
            changed_fields.append("research_achievements")

        if "subject_id" in fields or "subject_ids" in fields:
            from app.modules.sama_veda.phd.services.supervisor_subject_helper import (
                sync_supervisor_subjects,
            )

            sync_supervisor_subjects(
                db,
                locked_sup,
                subject_id_provided=("subject_id" in fields),
                subject_id_val=payload.subject_id,
                subject_ids_provided=("subject_ids" in fields),
                subject_ids_val=payload.subject_ids,
                actor_user_id=None,
            )
            if "subject_id" in fields:
                changed_fields.append("subject_id")
            if "subject_ids" in fields:
                changed_fields.append("subject_ids")

        if "research_centre_id" in fields:
            locked_sup.research_centre_id = payload.research_centre_id
            changed_fields.append("research_centre_id")

        _audit_profile_key_event(
            db,
            action="ANVESHAN_SUPERVISOR_PUBLIC_PROFILE_DIRECT_UPDATED",
            actor_user_id=None,
            entity_id=locked_sup.id,
            audit_meta=audit_meta,
            details={
                "supervisor_id": str(locked_sup.id),
                "changed_fields": changed_fields,
            },
        )
        db.commit()
        db.refresh(locked_sup)
        return cls._build_edit_state(db, sup=locked_sup, session_expires_at=exp_dt)

    @classmethod
    def logout_edit_session(
        cls,
        db: Session,
        *,
        session_token: Optional[str],
        csrf_header: Optional[str],
    ) -> None:
        sup, key_row, _ = cls.authenticate_edit_session(
            db, session_token=session_token, csrf_header=csrf_header
        )
        locked_key = db.scalar(
            select(AnveshanSupervisorProfileKey)
            .where(AnveshanSupervisorProfileKey.id == key_row.id)
            .with_for_update()
        )
        if locked_key:
            locked_key.active_session_jti = None
            locked_key.active_session_expires_at = None
            db.commit()
