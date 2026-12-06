"""
Private Ph.D. document vault service integrating with VYASA's centralized storage_service.
Implements single-current group versioning, magic-byte validation, size bounds,
cluster-scoped download authorization, atomic compensating rollback, and audit trails.
"""
from dataclasses import dataclass
from pathlib import Path
import re
from typing import List, Optional
import uuid

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.storage import (
    StorageError,
    StorageFileNotFoundError,
    StorageInvalidFileTypeError,
    StorageSizeLimitError,
    sanitize_filename,
    storage_service,
)
from app.modules.sama_veda.phd.dependencies import (
    PhdActorContext,
    RequestAuditMeta,
    assert_candidate_scope,
)
from app.modules.sama_veda.phd.exceptions import (
    PhdDomainError,
    PhdNotFoundError,
    PhdPermissionError,
    PhdStageGuardError,
    PhdStorageValidationError,
    PhdValidationError,
)
from app.modules.sama_veda.phd.models.candidate import (
    PhdCandidate,
    PhdCandidateDocument,
    PhdCandidateStageHistory,
)
from app.modules.sama_veda.phd.models.enums import (
    PhdDocumentCategory,
    PhdStageEventCategory,
    PhdStepDomain,
    PhdWorkflowStage,
)


def _log_doc_audit(db: Session, **kwargs) -> None:
    from app.services.audit_service import CentralAuditService

    CentralAuditService.log(db, commit=False, **kwargs)


PHD_ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
PHD_MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 MB institutional cap

UPLOAD_BLOCKED_STAGES = {
    PhdWorkflowStage.CANCELLED.value,
}

CLOSED_ALLOWED_CATEGORIES = {
    PhdDocumentCategory.DIRECTIVE_ATTACHMENT.value,
    PhdDocumentCategory.REPLACED_EXPERT_LATE_REPORT.value,
    PhdDocumentCategory.VIVA_SUPPORTING.value,
    PhdDocumentCategory.EXPERT_REPORT.value,
    PhdDocumentCategory.OTHER.value,
}

MANAGER_UPLOAD_CATEGORIES = {
    PhdDocumentCategory.QUALITY_CHECK_DOSSIER.value,
    PhdDocumentCategory.COMMITTEE_REVIEW_MINUTES.value,
    PhdDocumentCategory.PLAGIARISM_REPORT.value,
    PhdDocumentCategory.DEAN_SUPPORTING.value,
    PhdDocumentCategory.VC_EOFFICE_PROOF.value,
    PhdDocumentCategory.THESIS_DISPATCH_PROOF.value,
    PhdDocumentCategory.EXPERT_DISPATCH_PROOF.value,
    PhdDocumentCategory.EXPERT_REPORT.value,
    PhdDocumentCategory.REPLACED_EXPERT_LATE_REPORT.value,
    PhdDocumentCategory.VIVA_SUPPORTING.value,
    PhdDocumentCategory.OTHER.value,
}
DEAN_UPLOAD_CATEGORIES = {
    PhdDocumentCategory.VC_EOFFICE_PROOF.value,
    PhdDocumentCategory.DEAN_SUPPORTING.value,
    PhdDocumentCategory.DIRECTIVE_ATTACHMENT.value,
    PhdDocumentCategory.OTHER.value,
}
ASSISTANT_DEAN_UPLOAD_CATEGORIES = {
    PhdDocumentCategory.DIRECTIVE_ATTACHMENT.value,
    PhdDocumentCategory.OTHER.value,
}


@dataclass(frozen=True)
class PhdDownloadPayload:
    document: PhdCandidateDocument
    file_path: Optional[Path]
    content_bytes: Optional[bytes]
    safe_download_filename: str


def _normalize_group_key(raw_key: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", (raw_key or "").strip()).strip("_")
    if len(cleaned) < 2 or len(cleaned) > 120:
        raise PhdValidationError(
            "document_group_key must be 2-120 alphanumeric, underscore, dot, or hyphen characters."
        )
    return cleaned.upper()


class PhdDocumentService:
    """Service managing versioned private vault uploads, listing, and authorized downloads."""

    @staticmethod
    def upload_document(
        db: Session,
        *,
        candidate_id: uuid.UUID,
        category: PhdDocumentCategory,
        document_group_key: str,
        title: str,
        upload_file: UploadFile,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdCandidateDocument:
        if actor.is_manager:
            if category.value not in MANAGER_UPLOAD_CATEGORIES:
                raise PhdPermissionError(
                    f"Ph.D. Managers cannot upload documents of category '{category.value}'."
                )
        elif actor.is_dean:
            if category.value not in DEAN_UPLOAD_CATEGORIES:
                raise PhdPermissionError(
                    f"Deans can only upload VC_EOFFICE_PROOF, DEAN_SUPPORTING, DIRECTIVE_ATTACHMENT, or OTHER (got '{category.value}')."
                )
        elif actor.is_assistant_dean:
            if category.value not in ASSISTANT_DEAN_UPLOAD_CATEGORIES:
                raise PhdPermissionError(
                    f"Assistant Deans can only upload DIRECTIVE_ATTACHMENT or OTHER within their assigned cluster (got '{category.value}')."
                )
        else:
            raise PhdPermissionError(
                f"Role '{actor.actor_role}' is not permitted to upload Ph.D. vault documents."
            )

        clean_title = (title or "").strip()
        if len(clean_title) < 2 or len(clean_title) > 255:
            raise PhdValidationError("Document title must be 2 to 255 non-whitespace characters.")

        group_key = _normalize_group_key(document_group_key)

        candidate = db.scalar(select(PhdCandidate).where(PhdCandidate.id == candidate_id))
        if candidate is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        assert_candidate_scope(actor, candidate, db)

        if candidate.workflow_stage in UPLOAD_BLOCKED_STAGES:
            raise PhdStageGuardError(
                f"Documents cannot be uploaded to a '{candidate.workflow_stage}' candidate record."
            )
        if candidate.workflow_stage == PhdWorkflowStage.CLOSED.value and category.value not in CLOSED_ALLOWED_CATEGORIES:
            raise PhdStageGuardError(
                f"Only late reports, VIVA supporting files, instruction attachments, or OTHER notes can be uploaded after CLOSED (got '{category.value}')."
            )

        # Persist binary into isolated private vault namespace via centralized storage_service
        try:
            stored = storage_service.save_file(
                file=upload_file,
                filename=upload_file.filename or "document.bin",
                subfolder=f"private/sama_phd/{candidate.id}",
                allowed_mime_types=PHD_ALLOWED_MIME_TYPES,
                max_size_bytes=PHD_MAX_FILE_SIZE_BYTES,
                mime_type=upload_file.content_type,
            )
        except StorageInvalidFileTypeError as exc:
            raise PhdStorageValidationError(str(exc), status_code=415, code="PHD_UNSUPPORTED_MEDIA_TYPE") from exc
        except StorageSizeLimitError as exc:
            raise PhdStorageValidationError(str(exc), status_code=413, code="PHD_FILE_TOO_LARGE") from exc
        except StorageError as exc:
            raise PhdStorageValidationError(str(exc), status_code=400, code="PHD_STORAGE_ERROR") from exc

        # Lock existing current document in the same (candidate_id, document_group_key)
        # and demote BEFORE inserting the new current version to satisfy partial unique index.
        try:
            current_doc = db.scalar(
                select(PhdCandidateDocument)
                .where(
                    PhdCandidateDocument.candidate_id == candidate.id,
                    PhdCandidateDocument.document_group_key == group_key,
                    PhdCandidateDocument.is_current.is_(True),
                )
                .with_for_update()
            )

            next_version = 1
            replaces_id: Optional[uuid.UUID] = None
            if current_doc is not None:
                next_version = current_doc.version_number + 1
                replaces_id = current_doc.id
                current_doc.is_current = False
                db.flush()

            doc = PhdCandidateDocument(
                candidate_id=candidate.id,
                category=category.value,
                document_group_key=group_key,
                version_number=next_version,
                is_current=True,
                replaces_document_id=replaces_id,
                title=clean_title,
                original_filename=stored.original_filename,
                stored_filename=stored.stored_filename,
                storage_key=stored.storage_key,
                mime_type=stored.mime_type,
                file_size_bytes=stored.file_size_bytes,
                sha256_checksum=stored.sha256_checksum,
                uploaded_by_user_id=actor.user_id,
                uploaded_by_role_snapshot=actor.actor_role,
                is_archived=False,
            )
            db.add(doc)
            db.flush()

            history = PhdCandidateStageHistory(
                candidate_id=candidate.id,
                event_category=PhdStageEventCategory.ADMINISTRATIVE_LOG.value,
                step_domain=PhdStepDomain.ONBOARDING.value,
                from_stage=candidate.workflow_stage,
                to_stage=candidate.workflow_stage,
                action_name="DOCUMENT_UPLOADED",
                actor_user_id=actor.user_id,
                actor_authority_id=actor.authority_id,
                actor_role_snapshot=actor.actor_role,
                actor_name_snapshot=actor.display_name,
                remarks=f"Uploaded {category.value} ({group_key} v{next_version}).",
                metadata_json={
                    "document_id": str(doc.id),
                    "category": doc.category,
                    "document_group_key": doc.document_group_key,
                    "version_number": doc.version_number,
                    "sha256_checksum": doc.sha256_checksum,
                },
            )
            db.add(history)

            _log_doc_audit(
                db,
                module="SAMA_PHD",
                action="DOCUMENT_UPLOADED",
                entity_name="sama_phd_documents",
                entity_id=doc.id,
                actor_user_id=actor.user_id,
                details={
                    "candidate_id": str(candidate.id),
                    "case_code": candidate.case_code,
                    "category": doc.category,
                    "document_group_key": doc.document_group_key,
                    "version_number": doc.version_number,
                    "file_size_bytes": doc.file_size_bytes,
                    "sha256_checksum": doc.sha256_checksum,
                },
                ip_address=audit_meta.ip_address,
                user_agent=audit_meta.user_agent,
            )

            db.commit()
        except Exception:
            db.rollback()
            # Compensating physical cleanup so aborted transactions leave zero orphaned files
            try:
                storage_service.delete_file(stored.storage_key)
            except Exception:
                pass
            raise

        db.refresh(doc)
        return doc

    @staticmethod
    def list_documents(
        db: Session,
        *,
        candidate_id: uuid.UUID,
        actor: PhdActorContext,
        category: Optional[PhdDocumentCategory] = None,
        current_only: bool = False,
    ) -> List[PhdCandidateDocument]:
        candidate = db.scalar(select(PhdCandidate).where(PhdCandidate.id == candidate_id))
        if candidate is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        assert_candidate_scope(actor, candidate, db)

        stmt = select(PhdCandidateDocument).where(PhdCandidateDocument.candidate_id == candidate.id)
        if category is not None:
            stmt = stmt.where(PhdCandidateDocument.category == category.value)
        if current_only:
            stmt = stmt.where(PhdCandidateDocument.is_current.is_(True))

        return list(
            db.scalars(
                stmt.order_by(
                    PhdCandidateDocument.document_group_key.asc(),
                    PhdCandidateDocument.version_number.desc(),
                )
            ).all()
        )

    @staticmethod
    def prepare_document_download(
        db: Session,
        *,
        candidate_id: uuid.UUID,
        document_id: uuid.UUID,
        actor: PhdActorContext,
        audit_meta: RequestAuditMeta,
    ) -> PhdDownloadPayload:
        candidate = db.scalar(select(PhdCandidate).where(PhdCandidate.id == candidate_id))
        if candidate is None:
            raise PhdNotFoundError(f"Ph.D. candidate '{candidate_id}' not found.")

        assert_candidate_scope(actor, candidate, db)

        doc = db.scalar(
            select(PhdCandidateDocument).where(
                PhdCandidateDocument.id == document_id,
                PhdCandidateDocument.candidate_id == candidate.id,
            )
        )
        if doc is None:
            raise PhdNotFoundError(f"Document '{document_id}' not found for candidate '{candidate_id}'.")

        file_path: Optional[Path] = None
        content_bytes: Optional[bytes] = None
        try:
            resolved_path = storage_service.get_file_path(doc.storage_key)
            if isinstance(resolved_path, Path) and resolved_path.exists():
                file_path = resolved_path
            else:
                content_bytes = storage_service.get_file_bytes(doc.storage_key)
        except NotImplementedError:
            try:
                content_bytes = storage_service.get_file_bytes(doc.storage_key)
            except StorageFileNotFoundError as exc:
                raise PhdNotFoundError("Stored document binary is unavailable in storage.") from exc
        except StorageFileNotFoundError as exc:
            raise PhdNotFoundError("Stored document binary is unavailable in storage.") from exc
        except StorageError as exc:
            raise PhdStorageValidationError(str(exc), status_code=500, code="PHD_STORAGE_READ_ERROR") from exc

        _log_doc_audit(
            db,
            module="SAMA_PHD",
            action="DOCUMENT_DOWNLOADED",
            entity_name="sama_phd_documents",
            entity_id=doc.id,
            actor_user_id=actor.user_id,
            details={
                "candidate_id": str(candidate.id),
                "case_code": candidate.case_code,
                "document_group_key": doc.document_group_key,
                "version_number": doc.version_number,
                "actor_role": actor.actor_role,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
        )
        db.commit()

        return PhdDownloadPayload(
            document=doc,
            file_path=file_path,
            content_bytes=content_bytes,
            safe_download_filename=sanitize_filename(doc.original_filename),
        )
