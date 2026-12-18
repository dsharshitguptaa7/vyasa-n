"""
ANVESHAN Phase 2 Supervisor Photo, Academic CV & Document Vault Service.

Security invariants:
- Never trust client MIME type or filename extension alone.
- Bounded streaming read before storage (5 MB photo, 10 MB PDF).
- Photos decoded & re-encoded via Pillow to strip EXIF/GPS and block pixel bombs.
- PDFs checked for magic bytes + pure-Python structural markers (header, EOF, xref, catalog, no /Encrypt).
  NOTE: Structural validation is NOT malware scanning; documents remain private by default with
  X-Content-Type-Options: nosniff and Cache-Control: private, no-store on private downloads.
- Server-generated storage keys; never expose raw storage keys or unrestricted URLs.
- Row-level FOR UPDATE locking on PostgreSQL for version/review state transitions.
- Orphaned storage object cleanup if DB persistence fails.
"""
from datetime import datetime, timezone
import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.storage import (
    StorageError,
    StorageFileNotFoundError,
    StorageInvalidFileTypeError,
    sanitize_filename,
    storage_service,
    verify_magic_bytes,
)
from app.modules.anveshan.dependencies import SupervisorActorContext
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
    PII_VERIFIED_GENERATED_CV_MARKER,
    SupervisorDocumentKind,
    SupervisorDocumentReviewStatus,
    VALID_VAULT_CATEGORIES,
    is_cv_version_publicly_verified,
)
from app.modules.anveshan.document_schemas import (
    ManagerDocumentReviewQueueItemOut,
    SupervisorDocumentApproveRequest,
    SupervisorDocumentOut,
    SupervisorDocumentReviewReasonRequest,
    SupervisorDocumentVersionOut,
)
from app.modules.anveshan.models import AnveshanPublicProfile
from app.modules.sama_veda.phd.dependencies import PhdActorContext, RequestAuditMeta
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import (
    PhdConflictError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdValidationError,
)

SUPERVISOR_DOCUMENT_AUDIT_MODULE = "ANVESHAN_SUPERVISOR_DOCUMENTS"

PHOTO_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
PDF_MAX_BYTES = 10 * 1024 * 1024   # 10 MB
PHOTO_MAX_DIMENSION = 4096
PHOTO_MAX_PIXELS = 16_777_216

ALLOWED_PHOTO_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

_READ_CHUNK_BYTES = 64 * 1024


def _audit_service():
    from app.services.audit_service import CentralAuditService

    return CentralAuditService


def _supports_row_locking(db: Session) -> bool:
    bind = getattr(db, "bind", None)
    if bind is None and hasattr(db, "get_bind"):
        try:
            bind = db.get_bind()
        except Exception:
            bind = None
    return getattr(getattr(bind, "dialect", None), "name", "") == "postgresql"


async def read_bounded_upload(upload: UploadFile, max_bytes: int, label: str) -> bytes:
    """Read an UploadFile in bounded chunks, rejecting payloads exceeding max_bytes immediately."""
    chunks: List[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"{label} exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise PhdValidationError(f"{label} file is empty.")
    return data


def validate_and_reencode_photo(raw_bytes: bytes, filename: Optional[str]) -> Tuple[bytes, str, str]:
    """
    Validate JPEG/PNG/WebP by extension, magic bytes, and full Pillow decode,
    enforce dimension/pixel-bomb limits, and re-encode cleanly to strip EXIF/GPS metadata.
    Returns (sanitized_bytes, canonical_mime_type, canonical_ext).
    """
    if len(raw_bytes) > PHOTO_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Profile photograph exceeds maximum allowed size of 5 MB.",
        )

    ext = os.path.splitext((filename or "").strip())[1].lower()
    if ext and ext not in ALLOWED_PHOTO_EXTENSIONS:
        raise PhdValidationError("Only JPEG, PNG, and WebP photographs are permitted.")

    # Detect actual format via magic bytes
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        detected_mime = "image/jpeg"
        pil_format = "JPEG"
        out_ext = ".jpg"
    elif raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        detected_mime = "image/png"
        pil_format = "PNG"
        out_ext = ".png"
    elif len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
        detected_mime = "image/webp"
        pil_format = "WEBP"
        out_ext = ".webp"
    else:
        raise PhdValidationError(
            "Invalid photograph signature. Only genuine JPEG, PNG, and WebP images are permitted."
        )

    try:
        verify_magic_bytes(raw_bytes, detected_mime)
    except StorageInvalidFileTypeError as exc:
        raise PhdValidationError(str(exc)) from exc

    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = PHOTO_MAX_PIXELS
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img2:
            width, height = img2.size
            if width <= 0 or height <= 0 or width > PHOTO_MAX_DIMENSION or height > PHOTO_MAX_DIMENSION:
                raise PhdValidationError(
                    f"Image dimensions must not exceed {PHOTO_MAX_DIMENSION}x{PHOTO_MAX_DIMENSION} pixels."
                )
            if width * height > PHOTO_MAX_PIXELS:
                raise PhdValidationError("Image pixel count exceeds permitted safety limit.")

            transposed = ImageOps.exif_transpose(img2)
            out_buf = io.BytesIO()
            if pil_format == "JPEG":
                clean_img = transposed.convert("RGB")
                clean_img.save(out_buf, format="JPEG", quality=90, optimize=True)
            elif pil_format == "PNG":
                clean_img = transposed.convert("RGBA") if transposed.mode in ("RGBA", "LA", "P") else transposed.convert("RGB")
                clean_img.save(out_buf, format="PNG", optimize=True)
            else:
                clean_img = transposed.convert("RGBA") if transposed.mode in ("RGBA", "LA", "P") else transposed.convert("RGB")
                clean_img.save(out_buf, format="WEBP", quality=90)
            sanitized = out_buf.getvalue()
    except Image.DecompressionBombError as exc:
        raise PhdValidationError("Image exceeds pixel-bomb safety limits.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise PhdValidationError("Uploaded photograph is corrupt or unreadable.") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max

    return sanitized, detected_mime, out_ext


def validate_pdf_structure(raw_bytes: bytes, filename: Optional[str]) -> None:
    """
    Validate PDF size, extension, magic bytes, and structural markers.
    NOTE: Pure-Python structural check only; NOT a malware/antivirus scan.
    """
    if len(raw_bytes) > PDF_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PDF file exceeds maximum allowed size of 10 MB.",
        )

    ext = os.path.splitext((filename or "").strip())[1].lower()
    if ext and ext != ".pdf":
        raise PhdValidationError("Only PDF (.pdf) documents are permitted.")

    try:
        verify_magic_bytes(raw_bytes, "application/pdf")
    except StorageInvalidFileTypeError as exc:
        raise PhdValidationError(str(exc)) from exc

    if not re.match(rb"^%PDF-(1\.[0-7]|2\.0)", raw_bytes[:16]):
        raise PhdValidationError("Invalid or unsupported PDF header version.")

    if len(raw_bytes) < 64:
        raise PhdValidationError("Uploaded PDF appears truncated or empty.")

    tail = raw_bytes[-2048:]
    if b"%%EOF" not in tail:
        raise PhdValidationError("Invalid PDF structure: missing %%EOF trailer.")

    if b"startxref" not in tail and b"startxref" not in raw_bytes[-8192:]:
        raise PhdValidationError("Invalid PDF structure: missing startxref table pointer.")

    if b"xref" not in raw_bytes and b"/XRef" not in raw_bytes:
        raise PhdValidationError("Invalid PDF structure: missing cross-reference table.")

    if b"/Catalog" not in raw_bytes and b"/Root" not in raw_bytes:
        raise PhdValidationError("Invalid PDF structure: missing document catalog/root.")

    if b"/Encrypt" in raw_bytes:
        raise PhdValidationError("Password-protected or encrypted PDFs are not permitted.")


def _safe_delete_storage_key(storage_key: Optional[str]) -> None:
    if not storage_key:
        return
    try:
        storage_service.delete_file(storage_key)
    except Exception:
        pass


def _to_version_out(ver: AnveshanSupervisorDocumentVersion) -> SupervisorDocumentVersionOut:
    return SupervisorDocumentVersionOut(
        id=ver.id,
        document_id=ver.document_id,
        supervisor_id=ver.supervisor_id,
        version_number=ver.version_number,
        original_filename=ver.original_filename,
        detected_mime_type=ver.detected_mime_type,
        file_size_bytes=ver.file_size_bytes,
        sha256_checksum=ver.sha256_checksum,
        review_status=ver.review_status,
        submitted_at=ver.submitted_at,
        reviewed_by_user_id=ver.reviewed_by_user_id,
        reviewed_at=ver.reviewed_at,
        review_comment=ver.review_comment,
        is_archived=bool(ver.is_archived),
        archived_at=ver.archived_at,
        archived_by_user_id=ver.archived_by_user_id,
        archive_reason=ver.archive_reason,
        created_at=ver.created_at,
    )


class SupervisorDocumentService:
    """Service managing Phase 2 Supervisor Photos, Academic CVs, and Academic Document Vault."""

    @classmethod
    def _get_public_profile(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> Optional[AnveshanPublicProfile]:
        return db.scalar(
            select(AnveshanPublicProfile)
            .where(
                AnveshanPublicProfile.supervisor_id == supervisor_id,
                AnveshanPublicProfile.target_type.in_(("SUPERVISOR", "FACULTY_RESEARCHER")),
            )
            .limit(1)
        )

    @classmethod
    def _get_or_create_public_profile(
        cls, db: Session, sup: PhdSupervisor
    ) -> AnveshanPublicProfile:
        from app.modules.anveshan.services.public_repository_service import (
            AnveshanPublicRepositoryService,
        )

        return AnveshanPublicRepositoryService.ensure_supervisor_public_profile(db, sup)

    @classmethod
    def _serialize_document(
        cls,
        db: Session,
        doc: AnveshanSupervisorDocument,
        *,
        include_versions: bool = True,
    ) -> SupervisorDocumentOut:
        versions = [
            v
            for v in db.scalars(
                select(AnveshanSupervisorDocumentVersion)
                .where(
                    AnveshanSupervisorDocumentVersion.document_id == doc.id,
                    AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
                )
                .order_by(AnveshanSupervisorDocumentVersion.version_number.desc())
            ).all()
        ]
        ver_map = {v.id: v for v in versions}
        latest = ver_map.get(doc.latest_version_id) if doc.latest_version_id else (versions[0] if versions else None)
        approved = ver_map.get(doc.current_approved_version_id) if doc.current_approved_version_id else None
        if approved is not None and (approved.is_archived or approved.is_deleted):
            approved = None

        pub = cls._get_public_profile(db, doc.supervisor_id)
        is_prof_pub = bool(pub and pub.is_public_visible)
        is_photo_pub = bool(pub and pub.is_photo_public) if doc.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value else None
        if doc.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value:
            publicly_ok = bool(is_prof_pub and is_photo_pub and approved is not None)
        elif doc.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value:
            active_cv_ver = approved or latest
            publicly_ok = bool(is_prof_pub and active_cv_ver is not None)
        else:
            publicly_ok = False

        effective_public_opted_in = (
            True
            if doc.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value and (approved is not None or latest is not None)
            else bool(doc.is_public_opted_in)
        )

        return SupervisorDocumentOut(
            id=doc.id,
            supervisor_id=doc.supervisor_id,
            document_kind=doc.document_kind,
            category=doc.category,
            title=doc.title,
            description=doc.description,
            latest_version_id=doc.latest_version_id,
            current_approved_version_id=approved.id if approved else None,
            is_public_opted_in=effective_public_opted_in,
            public_opted_in_at=doc.public_opted_in_at,
            is_photo_public=is_photo_pub,
            is_public_profile_visible=is_prof_pub,
            is_publicly_accessible=publicly_ok,
            latest_version=_to_version_out(latest) if latest else None,
            current_approved_version=_to_version_out(approved) if approved else None,
            versions=[_to_version_out(v) for v in versions] if include_versions else [],
            created_at=doc.created_at,
            updated_at=doc.updated_at,
        )

    @classmethod
    def _save_private_file(
        cls,
        *,
        supervisor_id: uuid.UUID,
        kind_slug: str,
        filename: str,
        content_bytes: bytes,
        mime_type: str,
        max_bytes: int,
    ):
        safe_name = sanitize_filename(filename)[:64]
        subfolder = f"anveshan/sup/{supervisor_id.hex}/{kind_slug}"
        try:
            return storage_service.save_file(
                content=content_bytes,
                filename=safe_name,
                subfolder=subfolder,
                allowed_mime_types={mime_type},
                max_size_bytes=max_bytes,
                mime_type=mime_type,
            )
        except StorageError as exc:
            raise PhdValidationError(f"Secure storage failed: {exc}") from exc

    # -----------------------------------------------------------------------
    # P2-M2: Profile Photograph (Direct Public Update, Pillow EXIF-stripped)
    # -----------------------------------------------------------------------

    @classmethod
    def upload_profile_photo(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        raw_bytes: bytes,
        filename: Optional[str],
        audit_meta: RequestAuditMeta,
    ) -> SupervisorDocumentOut:
        sanitized_bytes, detected_mime, out_ext = validate_and_reencode_photo(raw_bytes, filename)
        sup = sup_actor.supervisor
        base_name = os.path.splitext(sanitize_filename(filename or "profile_photo"))[0]
        clean_filename = f"{base_name}{out_ext}"

        saved = cls._save_private_file(
            supervisor_id=sup.id,
            kind_slug="photo",
            filename=clean_filename,
            content_bytes=sanitized_bytes,
            mime_type=detected_mime,
            max_bytes=PHOTO_MAX_BYTES,
        )

        old_keys_to_cleanup: List[str] = []
        try:
            doc_stmt = select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
            if _supports_row_locking(db):
                doc_stmt = doc_stmt.with_for_update()
            doc = db.scalar(doc_stmt)

            now = datetime.now(timezone.utc)
            if doc is None:
                doc = AnveshanSupervisorDocument(
                    id=uuid.uuid4(),
                    supervisor_id=sup.id,
                    document_kind=SupervisorDocumentKind.PROFILE_PHOTO.value,
                    category=SupervisorDocumentKind.PROFILE_PHOTO.value,
                    title="Profile Photograph",
                    is_public_opted_in=True,
                    public_opted_in_at=now,
                    is_archived=False,
                )
                db.add(doc)
                db.flush()
                next_ver = 1
            else:
                existing_vers = list(
                    db.scalars(
                        select(AnveshanSupervisorDocumentVersion)
                        .where(AnveshanSupervisorDocumentVersion.document_id == doc.id)
                        .order_by(AnveshanSupervisorDocumentVersion.version_number.desc())
                    ).all()
                )
                next_ver = (existing_vers[0].version_number + 1) if existing_vers else 1
                for prev in existing_vers:
                    if not prev.is_deleted and prev.review_status == SupervisorDocumentReviewStatus.APPROVED.value:
                        prev.review_status = SupervisorDocumentReviewStatus.SUPERSEDED.value
                        db.add(prev)
                        old_keys_to_cleanup.append(prev.storage_key)

            ver = AnveshanSupervisorDocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                supervisor_id=sup.id,
                version_number=next_ver,
                storage_provider=saved.storage_provider,
                storage_key=saved.storage_key,
                original_filename=clean_filename,
                detected_mime_type=detected_mime,
                file_size_bytes=saved.file_size_bytes,
                sha256_checksum=saved.sha256_checksum,
                review_status=SupervisorDocumentReviewStatus.APPROVED.value,
                uploaded_by_user_id=sup_actor.user_id,
                submitted_at=now,
                reviewed_by_user_id=sup_actor.user_id,
                reviewed_at=now,
                review_comment="Direct Supervisor profile photograph update (D1 policy).",
            )
            db.add(ver)
            db.flush()

            doc.latest_version_id = ver.id
            doc.current_approved_version_id = ver.id
            doc.is_public_opted_in = True
            doc.public_opted_in_at = now
            db.add(doc)

            photo_url = f"/api/modules/anveshan/public/supervisors/{sup.id}/photo?v={ver.version_number}"
            sup.photo_url = photo_url
            db.add(sup)

            pub = cls._get_or_create_public_profile(db, sup)
            pub.public_photo_url = photo_url
            pub.is_photo_public = True
            db.add(pub)
            db.flush()

            _audit_service().log_event(
                db,
                action="SUPERVISOR_PHOTO_UPLOADED" if next_ver == 1 else "SUPERVISOR_PHOTO_REPLACED",
                module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
                entity_name="anveshan_supervisor_documents",
                entity_id=str(doc.id),
                actor_user_id=sup_actor.user_id,
                details={
                    "supervisor_id": str(sup.id),
                    "version_id": str(ver.id),
                    "version_number": next_ver,
                    "mime_type": detected_mime,
                    "file_size_bytes": saved.file_size_bytes,
                    "sha256_checksum": saved.sha256_checksum,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
                commit=False,
            )
            db.commit()
        except Exception:
            db.rollback()
            _safe_delete_storage_key(saved.storage_key)
            raise

        for old_key in old_keys_to_cleanup:
            _safe_delete_storage_key(old_key)

        return cls._serialize_document(db, doc)

    @classmethod
    def set_photo_visibility(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        is_photo_public: bool,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorDocumentOut:
        sup = sup_actor.supervisor
        pub = cls._get_or_create_public_profile(db, sup)
        prev = bool(pub.is_photo_public)
        pub.is_photo_public = bool(is_photo_public)
        db.add(pub)

        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None:
            raise PhdNotFoundError("No profile photograph has been uploaded yet.")

        doc.is_public_opted_in = bool(is_photo_public)
        doc.public_opted_in_at = datetime.now(timezone.utc)
        db.add(doc)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_PHOTO_VISIBILITY_CHANGED",
            module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
            entity_name="anveshan_supervisor_documents",
            entity_id=str(doc.id),
            actor_user_id=sup_actor.user_id,
            details={
                "supervisor_id": str(sup.id),
                "previous_is_photo_public": prev,
                "is_photo_public": bool(is_photo_public),
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls._serialize_document(db, doc)

    @classmethod
    def get_own_photo_metadata(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> Optional[SupervisorDocumentOut]:
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None:
            return None
        return cls._serialize_document(db, doc)

    @classmethod
    def get_own_photo_file(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> Tuple[bytes, str, str]:
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None or not doc.current_approved_version_id:
            raise PhdNotFoundError("Profile photograph not found.")
        ver = db.scalar(
            select(AnveshanSupervisorDocumentVersion).where(
                AnveshanSupervisorDocumentVersion.id == doc.current_approved_version_id,
                AnveshanSupervisorDocumentVersion.supervisor_id == sup_actor.supervisor_id,
                AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
            )
        )
        if ver is None:
            raise PhdNotFoundError("Profile photograph version not found.")
        return cls._read_storage_bytes(ver)

    @classmethod
    def get_public_photo_file(
        cls, db: Session, id_or_slug: str
    ) -> Tuple[bytes, str, str]:
        sup, pub = cls._resolve_public_supervisor(db, id_or_slug)
        if not pub.is_public_visible:
            raise PhdNotFoundError("Public profile photograph is not enabled.")

        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None or not doc.current_approved_version_id:
            raise PhdNotFoundError("Public profile photograph not found.")
        ver = db.scalar(
            select(AnveshanSupervisorDocumentVersion).where(
                AnveshanSupervisorDocumentVersion.id == doc.current_approved_version_id,
                AnveshanSupervisorDocumentVersion.supervisor_id == sup.id,
                AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
                AnveshanSupervisorDocumentVersion.is_archived.is_(False),
            )
        )
        if ver is None:
            raise PhdNotFoundError("Public profile photograph not found.")
        return cls._read_storage_bytes(ver)

    # -----------------------------------------------------------------------
    # P2-M3: Academic CV Versioning, Review & Dual-Gate Public Visibility
    # -----------------------------------------------------------------------

    @classmethod
    def upload_cv_version(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        raw_bytes: bytes,
        filename: Optional[str],
        notes: Optional[str],
        audit_meta: RequestAuditMeta,
        *,
        is_system_generated_pii_safe: bool = False,
    ) -> SupervisorDocumentOut:
        validate_pdf_structure(raw_bytes, filename)
        sup = sup_actor.supervisor
        clean_filename = sanitize_filename(filename or "academic_cv.pdf")
        if not clean_filename.lower().endswith(".pdf"):
            clean_filename = f"{clean_filename}.pdf"

        saved = cls._save_private_file(
            supervisor_id=sup.id,
            kind_slug="cv",
            filename=clean_filename,
            content_bytes=raw_bytes,
            mime_type="application/pdf",
            max_bytes=PDF_MAX_BYTES,
        )

        try:
            doc_stmt = select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
            if _supports_row_locking(db):
                doc_stmt = doc_stmt.with_for_update()
            doc = db.scalar(doc_stmt)

            now = datetime.now(timezone.utc)
            if doc is None:
                doc = AnveshanSupervisorDocument(
                    id=uuid.uuid4(),
                    supervisor_id=sup.id,
                    document_kind=SupervisorDocumentKind.ACADEMIC_CV.value,
                    category=SupervisorDocumentKind.ACADEMIC_CV.value,
                    title="Academic CV",
                    description=notes,
                    is_public_opted_in=bool(is_system_generated_pii_safe),
                    public_opted_in_at=now if is_system_generated_pii_safe else None,
                    is_archived=False,
                )
                db.add(doc)
                db.flush()
                next_ver = 1
            else:
                existing_vers = list(
                    db.scalars(
                        select(AnveshanSupervisorDocumentVersion)
                        .where(AnveshanSupervisorDocumentVersion.document_id == doc.id)
                        .order_by(AnveshanSupervisorDocumentVersion.version_number.desc())
                    ).all()
                )
                next_ver = (existing_vers[0].version_number + 1) if existing_vers else 1
                if is_system_generated_pii_safe:
                    for prev in existing_vers:
                        if not prev.is_deleted and prev.review_status == SupervisorDocumentReviewStatus.APPROVED.value:
                            prev.review_status = SupervisorDocumentReviewStatus.SUPERSEDED.value
                            db.add(prev)

            ver_comment = (
                f"{PII_VERIFIED_GENERATED_CV_MARKER} {notes or 'System-generated PII-safe Academic CV.'}"
                if is_system_generated_pii_safe
                else (notes or "Uploaded Academic CV (restricted pending PII verification).")
            )
            ver = AnveshanSupervisorDocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                supervisor_id=sup.id,
                version_number=next_ver,
                storage_provider=saved.storage_provider,
                storage_key=saved.storage_key,
                original_filename=clean_filename,
                detected_mime_type="application/pdf",
                file_size_bytes=saved.file_size_bytes,
                sha256_checksum=saved.sha256_checksum,
                review_status=(
                    SupervisorDocumentReviewStatus.APPROVED.value
                    if is_system_generated_pii_safe
                    else SupervisorDocumentReviewStatus.UPLOADED.value
                ),
                uploaded_by_user_id=sup_actor.user_id,
                submitted_at=now,
                reviewed_by_user_id=sup_actor.user_id if is_system_generated_pii_safe else None,
                reviewed_at=now if is_system_generated_pii_safe else None,
                review_comment=ver_comment,
            )
            db.add(ver)
            db.flush()

            doc.latest_version_id = ver.id
            if is_system_generated_pii_safe:
                doc.current_approved_version_id = ver.id
                doc.is_public_opted_in = True
                doc.public_opted_in_at = now
            db.add(doc)

            pub = cls._get_or_create_public_profile(db, sup)
            pub.is_public_visible = True
            db.add(pub)
            db.flush()

            _audit_service().log_event(
                db,
                action="SUPERVISOR_CV_UPLOADED",
                module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
                entity_name="anveshan_supervisor_document_versions",
                entity_id=str(ver.id),
                actor_user_id=sup_actor.user_id,
                details={
                    "supervisor_id": str(sup.id),
                    "document_id": str(doc.id),
                    "version_number": next_ver,
                    "file_size_bytes": saved.file_size_bytes,
                    "sha256_checksum": saved.sha256_checksum,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
                commit=False,
            )
            db.commit()
        except Exception:
            db.rollback()
            _safe_delete_storage_key(saved.storage_key)
            raise

        return cls._serialize_document(db, doc)

    @classmethod
    def get_own_cv(
        cls, db: Session, sup_actor: SupervisorActorContext
    ) -> Optional[SupervisorDocumentOut]:
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None:
            return None
        return cls._serialize_document(db, doc)

    @classmethod
    def submit_own_version(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        version_id: uuid.UUID,
        audit_meta: RequestAuditMeta,
        *,
        expected_kind: str,
        document_id: Optional[uuid.UUID] = None,
    ) -> SupervisorDocumentVersionOut:
        stmt = select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.id == version_id,
            AnveshanSupervisorDocumentVersion.supervisor_id == sup_actor.supervisor_id,
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
        if document_id is not None:
            stmt = stmt.where(AnveshanSupervisorDocumentVersion.document_id == document_id)
        if _supports_row_locking(db):
            stmt = stmt.with_for_update()

        ver = db.scalar(stmt)
        if ver is None:
            raise PhdNotFoundError("Document version not found.")

        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.id == ver.document_id,
                AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
                AnveshanSupervisorDocument.document_kind == expected_kind,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None:
            raise PhdNotFoundError("Document container not found.")

        if ver.review_status != SupervisorDocumentReviewStatus.UPLOADED.value:
            raise PhdValidationError(
                f"Only UPLOADED versions can be submitted for review (current status: {ver.review_status})."
            )

        ver.review_status = SupervisorDocumentReviewStatus.SUBMITTED.value
        ver.submitted_at = datetime.now(timezone.utc)
        db.add(ver)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_DOCUMENT_SUBMITTED",
            module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
            entity_name="anveshan_supervisor_document_versions",
            entity_id=str(ver.id),
            actor_user_id=sup_actor.user_id,
            details={
                "supervisor_id": str(sup_actor.supervisor_id),
                "document_id": str(doc.id),
                "document_kind": doc.document_kind,
                "category": doc.category,
                "version_number": ver.version_number,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return _to_version_out(ver)

    @classmethod
    def set_cv_public_visibility(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        is_public_opted_in: bool,
        audit_meta: RequestAuditMeta,
    ) -> SupervisorDocumentOut:
        if not is_public_opted_in:
            raise PhdValidationError(
                "Academic CV is always public and cannot be set to private."
            )
        doc_stmt = select(AnveshanSupervisorDocument).where(
            AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
            AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
            AnveshanSupervisorDocument.is_archived.is_(False),
        )
        if _supports_row_locking(db):
            doc_stmt = doc_stmt.with_for_update()
        doc = db.scalar(doc_stmt)
        if doc is None:
            raise PhdNotFoundError("No Academic CV has been uploaded yet.")

        prev = bool(doc.is_public_opted_in)
        doc.is_public_opted_in = True
        doc.public_opted_in_at = datetime.now(timezone.utc)
        db.add(doc)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_CV_VISIBILITY_CHANGED",
            module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
            entity_name="anveshan_supervisor_documents",
            entity_id=str(doc.id),
            actor_user_id=sup_actor.user_id,
            details={
                "supervisor_id": str(sup_actor.supervisor_id),
                "previous_is_public_opted_in": prev,
                "is_public_opted_in": bool(is_public_opted_in),
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls._serialize_document(db, doc)

    @classmethod
    def download_own_version(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        version_id: uuid.UUID,
        *,
        expected_kind: str,
        document_id: Optional[uuid.UUID] = None,
    ) -> Tuple[bytes, str, str]:
        stmt = select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.id == version_id,
            AnveshanSupervisorDocumentVersion.supervisor_id == sup_actor.supervisor_id,
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
        if document_id is not None:
            stmt = stmt.where(AnveshanSupervisorDocumentVersion.document_id == document_id)
        ver = db.scalar(stmt)
        if ver is None:
            raise PhdNotFoundError("Document version not found.")
        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.id == ver.document_id,
                AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
                AnveshanSupervisorDocument.document_kind == expected_kind,
            )
        )
        if doc is None:
            raise PhdNotFoundError("Document not found.")
        return cls._read_storage_bytes(ver)

    @classmethod
    def get_public_cv_file(cls, db: Session, id_or_slug: str) -> Tuple[bytes, str, str]:
        sup, pub = cls._resolve_public_supervisor(db, id_or_slug)
        if not pub.is_public_visible:
            raise PhdNotFoundError("Public Supervisor profile is not available.")

        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.supervisor_id == sup.id,
                AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value,
                AnveshanSupervisorDocument.is_archived.is_(False),
            )
        )
        if doc is None:
            raise PhdNotFoundError("Public Academic CV is not available.")

        target_ver_id = doc.current_approved_version_id or doc.latest_version_id
        if not target_ver_id:
            raise PhdNotFoundError("Public Academic CV is not available.")

        ver = db.scalar(
            select(AnveshanSupervisorDocumentVersion).where(
                AnveshanSupervisorDocumentVersion.id == target_ver_id,
                AnveshanSupervisorDocumentVersion.supervisor_id == sup.id,
                AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
                AnveshanSupervisorDocumentVersion.is_archived.is_(False),
            )
        )
        if not is_cv_version_publicly_verified(ver):
            raise PhdNotFoundError("Public Academic CV is not available.")
        return cls._read_storage_bytes(ver)

    # -----------------------------------------------------------------------
    # P2-M4: Academic Document Vault (Private Only, 7 Categories)
    # -----------------------------------------------------------------------

    @classmethod
    def create_vault_document(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        category: str,
        title: str,
        description: Optional[str],
        raw_bytes: bytes,
        filename: Optional[str],
        audit_meta: RequestAuditMeta,
    ) -> SupervisorDocumentOut:
        norm_cat = (category or "").strip().upper()
        if norm_cat not in VALID_VAULT_CATEGORIES:
            raise PhdValidationError(f"Unsupported vault document category '{category}'.")
        clean_title = (title or "").strip()
        if len(clean_title) < 2 or len(clean_title) > 200:
            raise PhdValidationError("Document title must be between 2 and 200 characters.")

        validate_pdf_structure(raw_bytes, filename)
        sup = sup_actor.supervisor
        clean_filename = sanitize_filename(filename or f"{norm_cat.lower()}.pdf")
        if not clean_filename.lower().endswith(".pdf"):
            clean_filename = f"{clean_filename}.pdf"

        saved = cls._save_private_file(
            supervisor_id=sup.id,
            kind_slug="vault",
            filename=clean_filename,
            content_bytes=raw_bytes,
            mime_type="application/pdf",
            max_bytes=PDF_MAX_BYTES,
        )

        try:
            doc = AnveshanSupervisorDocument(
                id=uuid.uuid4(),
                supervisor_id=sup.id,
                document_kind=SupervisorDocumentKind.VAULT_DOCUMENT.value,
                category=norm_cat,
                title=clean_title,
                description=(description or "").strip() or None,
                is_public_opted_in=False,
                is_archived=False,
            )
            db.add(doc)
            db.flush()

            ver = AnveshanSupervisorDocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                supervisor_id=sup.id,
                version_number=1,
                storage_provider=saved.storage_provider,
                storage_key=saved.storage_key,
                original_filename=clean_filename,
                detected_mime_type="application/pdf",
                file_size_bytes=saved.file_size_bytes,
                sha256_checksum=saved.sha256_checksum,
                review_status=SupervisorDocumentReviewStatus.UPLOADED.value,
                uploaded_by_user_id=sup_actor.user_id,
            )
            db.add(ver)
            db.flush()

            doc.latest_version_id = ver.id
            db.add(doc)
            db.flush()

            _audit_service().log_event(
                db,
                action="SUPERVISOR_VAULT_DOCUMENT_CREATED",
                module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
                entity_name="anveshan_supervisor_documents",
                entity_id=str(doc.id),
                actor_user_id=sup_actor.user_id,
                details={
                    "supervisor_id": str(sup.id),
                    "category": norm_cat,
                    "version_id": str(ver.id),
                    "file_size_bytes": saved.file_size_bytes,
                    "sha256_checksum": saved.sha256_checksum,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
                commit=False,
            )
            db.commit()
        except Exception:
            db.rollback()
            _safe_delete_storage_key(saved.storage_key)
            raise

        return cls._serialize_document(db, doc)

    @classmethod
    def list_own_vault_documents(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        category: Optional[str] = None,
    ) -> List[SupervisorDocumentOut]:
        stmt = select(AnveshanSupervisorDocument).where(
            AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
            AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.VAULT_DOCUMENT.value,
            AnveshanSupervisorDocument.is_archived.is_(False),
        )
        if category:
            norm_cat = category.strip().upper()
            if norm_cat not in VALID_VAULT_CATEGORIES:
                raise PhdValidationError(f"Unsupported vault category '{category}'.")
            stmt = stmt.where(AnveshanSupervisorDocument.category == norm_cat)
        docs = list(
            db.scalars(stmt.order_by(AnveshanSupervisorDocument.updated_at.desc())).all()
        )
        return [cls._serialize_document(db, d) for d in docs]

    @classmethod
    def upload_vault_replacement_version(
        cls,
        db: Session,
        sup_actor: SupervisorActorContext,
        document_id: uuid.UUID,
        raw_bytes: bytes,
        filename: Optional[str],
        notes: Optional[str],
        audit_meta: RequestAuditMeta,
    ) -> SupervisorDocumentOut:
        doc_stmt = select(AnveshanSupervisorDocument).where(
            AnveshanSupervisorDocument.id == document_id,
            AnveshanSupervisorDocument.supervisor_id == sup_actor.supervisor_id,
            AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.VAULT_DOCUMENT.value,
            AnveshanSupervisorDocument.is_archived.is_(False),
        )
        if _supports_row_locking(db):
            doc_stmt = doc_stmt.with_for_update()
        doc = db.scalar(doc_stmt)
        if doc is None:
            raise PhdNotFoundError("Vault document not found.")

        validate_pdf_structure(raw_bytes, filename)
        clean_filename = sanitize_filename(filename or f"{doc.category.lower()}.pdf")
        if not clean_filename.lower().endswith(".pdf"):
            clean_filename = f"{clean_filename}.pdf"

        saved = cls._save_private_file(
            supervisor_id=sup_actor.supervisor_id,
            kind_slug="vault",
            filename=clean_filename,
            content_bytes=raw_bytes,
            mime_type="application/pdf",
            max_bytes=PDF_MAX_BYTES,
        )

        try:
            latest = db.scalar(
                select(AnveshanSupervisorDocumentVersion)
                .where(AnveshanSupervisorDocumentVersion.document_id == doc.id)
                .order_by(AnveshanSupervisorDocumentVersion.version_number.desc())
                .limit(1)
            )
            next_ver = (latest.version_number + 1) if latest else 1

            ver = AnveshanSupervisorDocumentVersion(
                id=uuid.uuid4(),
                document_id=doc.id,
                supervisor_id=sup_actor.supervisor_id,
                version_number=next_ver,
                storage_provider=saved.storage_provider,
                storage_key=saved.storage_key,
                original_filename=clean_filename,
                detected_mime_type="application/pdf",
                file_size_bytes=saved.file_size_bytes,
                sha256_checksum=saved.sha256_checksum,
                review_status=SupervisorDocumentReviewStatus.UPLOADED.value,
                uploaded_by_user_id=sup_actor.user_id,
                review_comment=notes,
            )
            db.add(ver)
            db.flush()

            doc.latest_version_id = ver.id
            db.add(doc)
            db.flush()

            _audit_service().log_event(
                db,
                action="SUPERVISOR_VAULT_VERSION_UPLOADED",
                module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
                entity_name="anveshan_supervisor_document_versions",
                entity_id=str(ver.id),
                actor_user_id=sup_actor.user_id,
                details={
                    "supervisor_id": str(sup_actor.supervisor_id),
                    "document_id": str(doc.id),
                    "category": doc.category,
                    "version_number": next_ver,
                    "file_size_bytes": saved.file_size_bytes,
                    "sha256_checksum": saved.sha256_checksum,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
                commit=False,
            )
            db.commit()
        except Exception:
            db.rollback()
            _safe_delete_storage_key(saved.storage_key)
            raise

        return cls._serialize_document(db, doc)

    # -----------------------------------------------------------------------
    # Manager / Authority Review Queue, Decisions & Approved-Version Archival
    # -----------------------------------------------------------------------

    @classmethod
    def list_review_queue(
        cls,
        db: Session,
        *,
        review_status: Optional[str] = "SUBMITTED",
        document_kind: Optional[str] = None,
        category: Optional[str] = None,
        supervisor_id: Optional[uuid.UUID] = None,
    ) -> List[ManagerDocumentReviewQueueItemOut]:
        stmt = select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
        if review_status and review_status.upper() != "ALL":
            stmt = stmt.where(
                AnveshanSupervisorDocumentVersion.review_status == review_status.strip().upper()
            )
        if supervisor_id is not None:
            stmt = stmt.where(AnveshanSupervisorDocumentVersion.supervisor_id == supervisor_id)

        vers = list(
            db.scalars(
                stmt.order_by(
                    AnveshanSupervisorDocumentVersion.submitted_at.desc(),
                    AnveshanSupervisorDocumentVersion.created_at.desc(),
                )
            ).all()
        )
        if not vers:
            return []

        doc_ids = list({v.document_id for v in vers})
        sup_ids = list({v.supervisor_id for v in vers})
        docs = {
            d.id: d
            for d in db.scalars(
                select(AnveshanSupervisorDocument).where(AnveshanSupervisorDocument.id.in_(doc_ids))
            ).all()
        }
        sups = {
            s.id: s
            for s in db.scalars(
                select(PhdSupervisor).where(PhdSupervisor.id.in_(sup_ids))
            ).all()
        }

        out: List[ManagerDocumentReviewQueueItemOut] = []
        for v in vers:
            d = docs.get(v.document_id)
            s = sups.get(v.supervisor_id)
            if d is None or s is None:
                continue
            if d.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value:
                continue
            if document_kind and d.document_kind != document_kind.strip().upper():
                continue
            if category and d.category != category.strip().upper():
                continue
            out.append(
                ManagerDocumentReviewQueueItemOut(
                    version_id=v.id,
                    document_id=d.id,
                    supervisor_id=s.id,
                    supervisor_name=s.full_name,
                    employee_or_faculty_code=s.employee_or_faculty_code,
                    document_kind=d.document_kind,
                    category=d.category,
                    title=d.title,
                    version_number=v.version_number,
                    original_filename=v.original_filename,
                    detected_mime_type=v.detected_mime_type,
                    file_size_bytes=v.file_size_bytes,
                    review_status=v.review_status,
                    submitted_at=v.submitted_at,
                    reviewed_at=v.reviewed_at,
                    review_comment=v.review_comment,
                    is_archived=bool(v.is_archived),
                    archived_at=v.archived_at,
                    archive_reason=v.archive_reason,
                    created_at=v.created_at,
                )
            )
        return out

    @classmethod
    def manager_download_version(
        cls, db: Session, version_id: uuid.UUID
    ) -> Tuple[bytes, str, str]:
        ver = db.scalar(
            select(AnveshanSupervisorDocumentVersion).where(
                AnveshanSupervisorDocumentVersion.id == version_id,
                AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
            )
        )
        if ver is None:
            raise PhdNotFoundError("Document version not found.")
        return cls._read_storage_bytes(ver)

    @classmethod
    def manager_approve_version(
        cls,
        db: Session,
        version_id: uuid.UUID,
        payload: SupervisorDocumentApproveRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ManagerDocumentReviewQueueItemOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may approve Supervisor documents.")

        ver_stmt = select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.id == version_id,
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
        if _supports_row_locking(db):
            ver_stmt = ver_stmt.with_for_update()
        ver = db.scalar(ver_stmt)
        if ver is None:
            raise PhdNotFoundError("Document version not found.")

        doc_stmt = select(AnveshanSupervisorDocument).where(
            AnveshanSupervisorDocument.id == ver.document_id
        )
        if _supports_row_locking(db):
            doc_stmt = doc_stmt.with_for_update()
        doc = db.scalar(doc_stmt)
        if doc is None:
            raise PhdNotFoundError("Document container not found.")
        if doc.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value:
            raise PhdValidationError("Profile photographs are directly updated and do not use review approval.")
        if doc.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value:
            raise PhdValidationError("Academic CVs are self-published by the Supervisor and do not use review approval.")
        if ver.is_archived:
            raise PhdValidationError("Archived document versions cannot be approved.")
        if ver.review_status != SupervisorDocumentReviewStatus.SUBMITTED.value:
            raise PhdConflictError(
                f"Only SUBMITTED versions can be approved (current status: {ver.review_status}).",
                code="DOCUMENT_INVALID_REVIEW_STATE",
            )

        now = datetime.now(timezone.utc)
        if doc.current_approved_version_id and doc.current_approved_version_id != ver.id:
            prev_app = db.scalar(
                select(AnveshanSupervisorDocumentVersion).where(
                    AnveshanSupervisorDocumentVersion.id == doc.current_approved_version_id
                )
            )
            if prev_app is not None and not prev_app.is_archived:
                prev_app.review_status = SupervisorDocumentReviewStatus.SUPERSEDED.value
                db.add(prev_app)

        ver.review_status = SupervisorDocumentReviewStatus.APPROVED.value
        ver.reviewed_by_user_id = actor.user_id
        ver.reviewed_at = now
        if payload.comment:
            ver.review_comment = payload.comment
        db.add(ver)

        doc.current_approved_version_id = ver.id
        db.add(doc)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_DOCUMENT_APPROVED",
            module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
            entity_name="anveshan_supervisor_document_versions",
            entity_id=str(ver.id),
            actor_user_id=actor.user_id,
            details={
                "supervisor_id": str(doc.supervisor_id),
                "document_id": str(doc.id),
                "document_kind": doc.document_kind,
                "category": doc.category,
                "version_number": ver.version_number,
                "comment": payload.comment,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls._build_queue_item(db, ver, doc)

    @classmethod
    def manager_reject_or_request_corrections(
        cls,
        db: Session,
        version_id: uuid.UUID,
        payload: SupervisorDocumentReviewReasonRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
        *,
        target_status: str,
    ) -> ManagerDocumentReviewQueueItemOut:
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may review Supervisor documents.")

        ver_stmt = select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.id == version_id,
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
        if _supports_row_locking(db):
            ver_stmt = ver_stmt.with_for_update()
        ver = db.scalar(ver_stmt)
        if ver is None:
            raise PhdNotFoundError("Document version not found.")

        doc = db.scalar(
            select(AnveshanSupervisorDocument).where(
                AnveshanSupervisorDocument.id == ver.document_id
            )
        )
        if doc is None:
            raise PhdNotFoundError("Document container not found.")
        if doc.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value:
            raise PhdValidationError("Profile photographs are directly updated and do not use review decisions.")
        if doc.document_kind == SupervisorDocumentKind.ACADEMIC_CV.value:
            raise PhdValidationError("Academic CVs are self-published by the Supervisor and do not use review decisions.")
        if ver.review_status != SupervisorDocumentReviewStatus.SUBMITTED.value:
            raise PhdConflictError(
                f"Only SUBMITTED versions can be reviewed (current status: {ver.review_status}).",
                code="DOCUMENT_INVALID_REVIEW_STATE",
            )

        ver.review_status = target_status
        ver.reviewed_by_user_id = actor.user_id
        ver.reviewed_at = datetime.now(timezone.utc)
        ver.review_comment = payload.reason
        db.add(ver)
        db.flush()

        # Deliberately preserve doc.current_approved_version_id untouched!
        action = (
            "SUPERVISOR_DOCUMENT_REJECTED"
            if target_status == SupervisorDocumentReviewStatus.REJECTED.value
            else "SUPERVISOR_DOCUMENT_CORRECTIONS_REQUESTED"
        )
        _audit_service().log_event(
            db,
            action=action,
            module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
            entity_name="anveshan_supervisor_document_versions",
            entity_id=str(ver.id),
            actor_user_id=actor.user_id,
            details={
                "supervisor_id": str(doc.supervisor_id),
                "document_id": str(doc.id),
                "document_kind": doc.document_kind,
                "category": doc.category,
                "version_number": ver.version_number,
                "reason": payload.reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls._build_queue_item(db, ver, doc)

    @classmethod
    def manager_archive_approved_version(
        cls,
        db: Session,
        version_id: uuid.UUID,
        payload: SupervisorDocumentReviewReasonRequest,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> ManagerDocumentReviewQueueItemOut:
        """D5 policy: Only an authorized Manager may archive approved document versions."""
        if not actor.is_manager:
            raise PhdPermissionError("Only SHODHSETU Research Managers may archive approved document versions.")

        ver_stmt = select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.id == version_id,
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
        if _supports_row_locking(db):
            ver_stmt = ver_stmt.with_for_update()
        ver = db.scalar(ver_stmt)
        if ver is None:
            raise PhdNotFoundError("Document version not found.")

        doc_stmt = select(AnveshanSupervisorDocument).where(
            AnveshanSupervisorDocument.id == ver.document_id
        )
        if _supports_row_locking(db):
            doc_stmt = doc_stmt.with_for_update()
        doc = db.scalar(doc_stmt)
        if doc is None:
            raise PhdNotFoundError("Document container not found.")

        if ver.is_archived or ver.review_status == SupervisorDocumentReviewStatus.ARCHIVED.value:
            raise PhdValidationError("Document version is already archived.")
        if ver.review_status != SupervisorDocumentReviewStatus.APPROVED.value:
            raise PhdValidationError("Only APPROVED document versions can be archived by a Manager.")

        ver.is_archived = True
        ver.archived_at = datetime.now(timezone.utc)
        ver.archived_by_user_id = actor.user_id
        ver.archive_reason = payload.reason
        ver.review_status = SupervisorDocumentReviewStatus.ARCHIVED.value
        db.add(ver)

        if doc.current_approved_version_id == ver.id:
            doc.current_approved_version_id = None
            db.add(doc)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_DOCUMENT_ARCHIVED",
            module=SUPERVISOR_DOCUMENT_AUDIT_MODULE,
            entity_name="anveshan_supervisor_document_versions",
            entity_id=str(ver.id),
            actor_user_id=actor.user_id,
            details={
                "supervisor_id": str(doc.supervisor_id),
                "document_id": str(doc.id),
                "document_kind": doc.document_kind,
                "category": doc.category,
                "version_number": ver.version_number,
                "reason": payload.reason,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        return cls._build_queue_item(db, ver, doc)

    @classmethod
    def _build_queue_item(
        cls,
        db: Session,
        ver: AnveshanSupervisorDocumentVersion,
        doc: AnveshanSupervisorDocument,
    ) -> ManagerDocumentReviewQueueItemOut:
        sup = db.scalar(select(PhdSupervisor).where(PhdSupervisor.id == doc.supervisor_id))
        return ManagerDocumentReviewQueueItemOut(
            version_id=ver.id,
            document_id=doc.id,
            supervisor_id=doc.supervisor_id,
            supervisor_name=sup.full_name if sup else "Unknown Supervisor",
            employee_or_faculty_code=sup.employee_or_faculty_code if sup else None,
            document_kind=doc.document_kind,
            category=doc.category,
            title=doc.title,
            version_number=ver.version_number,
            original_filename=ver.original_filename,
            detected_mime_type=ver.detected_mime_type,
            file_size_bytes=ver.file_size_bytes,
            review_status=ver.review_status,
            submitted_at=ver.submitted_at,
            reviewed_at=ver.reviewed_at,
            review_comment=ver.review_comment,
            is_archived=bool(ver.is_archived),
            archived_at=ver.archived_at,
            archive_reason=ver.archive_reason,
            created_at=ver.created_at,
        )

    @classmethod
    def _resolve_public_supervisor(
        cls, db: Session, id_or_slug: str
    ) -> Tuple[PhdSupervisor, AnveshanPublicProfile]:
        raw = (id_or_slug or "").strip()
        pub: Optional[AnveshanPublicProfile] = None
        sup: Optional[PhdSupervisor] = None
        try:
            sup_uuid = uuid.UUID(raw)
            sup = db.scalar(
                select(PhdSupervisor).where(
                    PhdSupervisor.id == sup_uuid,
                    PhdSupervisor.is_active.is_(True),
                )
            )
            if sup is not None:
                pub = cls._get_public_profile(db, sup.id)
        except ValueError:
            pub = db.scalar(
                select(AnveshanPublicProfile)
                .where(
                    func.lower(AnveshanPublicProfile.public_slug) == raw.lower(),
                    AnveshanPublicProfile.target_type.in_(("SUPERVISOR", "FACULTY_RESEARCHER")),
                )
                .limit(1)
            )
            if pub is not None and pub.supervisor_id is not None:
                sup = db.scalar(
                    select(PhdSupervisor).where(
                        PhdSupervisor.id == pub.supervisor_id,
                        PhdSupervisor.is_active.is_(True),
                    )
                )

        if sup is None or pub is None:
            raise PhdNotFoundError("Public Supervisor profile not found.")
        from app.modules.anveshan.services.public_repository_service import (
            AnveshanPublicRepositoryService,
        )

        if not AnveshanPublicRepositoryService.is_supervisor_publicly_active(db, sup):
            raise PhdNotFoundError("Public Supervisor profile not found.")
        return sup, pub

    @classmethod
    def _read_storage_bytes(
        cls, ver: AnveshanSupervisorDocumentVersion
    ) -> Tuple[bytes, str, str]:
        try:
            content = storage_service.get_file_bytes(ver.storage_key)
        except StorageFileNotFoundError as exc:
            raise PhdNotFoundError("Stored document file could not be found.") from exc
        except StorageError as exc:
            raise PhdValidationError(f"Unable to retrieve stored file: {exc}") from exc
        return content, ver.detected_mime_type, ver.original_filename
