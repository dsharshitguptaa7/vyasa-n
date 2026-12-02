"""
Applicant Directory & Account Management Service for Atharva Veda (NIVARAN).

Provides:
- Unified, consistent registered applicant counting (active, non-deleted applicants only).
- Read-only searchable directory and profile dossiers for authorized institutional authorities.
- Admin account lifecycle operations (suspend, reactivate, soft-delete/archive, restore)
  with strict RBAC, preserved grievance/E-File history, and immutable audit trails.
"""
from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.applicant_profile import ApplicantProfile
from app.models.audit import AuditLog
from app.models.role import Role
from app.models.user import User
from app.modules.atharva_veda.nivaran.models.authority import NivaranAuthority
from app.modules.atharva_veda.nivaran.models.efile import EFile
from app.modules.atharva_veda.nivaran.models.enums import GrievanceStatus
from app.modules.atharva_veda.nivaran.models.grievance import Grievance, StudentMasterRecord

logger = logging.getLogger("vyasa.atharva.nivaran.services.applicant_directory")

OPEN_GRIEVANCE_STATUSES = (
    GrievanceStatus.SUBMITTED,
    GrievanceStatus.AI_PROCESSING,
    GrievanceStatus.PENDING_REVIEW,
    GrievanceStatus.ASSIGNED,
    GrievanceStatus.IN_PROGRESS,
    GrievanceStatus.AWAITING_INFORMATION,
    GrievanceStatus.ESCALATED,
    GrievanceStatus.REOPENED,
)


class ApplicantDirectoryService:
    """Canonical service for applicant directory queries, counting, and admin lifecycle."""

    @staticmethod
    def derive_account_status(user: User) -> str:
        """Derive canonical account status ('ACTIVE', 'SUSPENDED', or 'DELETED')."""
        if getattr(user, "is_deleted", False):
            return "DELETED"
        if not getattr(user, "is_active", True):
            return "SUSPENDED"
        return "ACTIVE"

    @staticmethod
    def _active_applicant_filter():
        return (
            Role.name == "applicant",
            User.is_active.is_(True),
            User.is_deleted.is_(False),
        )

    @classmethod
    def count_registered_applicants(cls, db: Session) -> int:
        """
        Canonical count of active, non-deleted registered applicant accounts.
        Excludes suspended and soft-deleted applicants.
        """
        return (
            db.scalar(
                select(func.count(func.distinct(User.id)))
                .join(User.roles)
                .where(*cls._active_applicant_filter())
            )
            or 0
        )

    @classmethod
    def get_status_counts(
        cls,
        db: Session,
        *,
        include_deleted: bool = False,
    ) -> Dict[str, int]:
        """Return consistent status counts for dashboard and directory summary cards."""
        active_count = cls.count_registered_applicants(db)

        suspended_count = (
            db.scalar(
                select(func.count(func.distinct(User.id)))
                .join(User.roles)
                .where(
                    Role.name == "applicant",
                    User.is_active.is_(False),
                    User.is_deleted.is_(False),
                )
            )
            or 0
        )

        deleted_count = 0
        if include_deleted:
            deleted_count = (
                db.scalar(
                    select(func.count(func.distinct(User.id)))
                    .join(User.roles)
                    .where(
                        Role.name == "applicant",
                        User.is_deleted.is_(True),
                    )
                )
                or 0
            )

        return {
            "registered_applicants": active_count,
            "active_applicants": active_count,
            "suspended_applicants": suspended_count,
            "deleted_applicants": deleted_count,
            "total_applicants": active_count + suspended_count + deleted_count,
        }

    @classmethod
    def _build_directory_item(
        cls,
        user: User,
        profile: Optional[ApplicantProfile],
        smr: Optional[StudentMasterRecord],
        grv_counts: Dict[str, int],
        *,
        include_admin_metadata: bool = False,
    ) -> Dict[str, Any]:
        full_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email
        registration_id = (
            (profile.phd_registration_number if profile and profile.phd_registration_number else None)
            or (smr.registration_number_snapshot if smr and smr.registration_number_snapshot else None)
        )
        university_roll_number = (
            (profile.university_roll_number if profile and profile.university_roll_number else None)
            or (smr.enrollment_number_snapshot if smr and smr.enrollment_number_snapshot else None)
        )
        item: Dict[str, Any] = {
            "user_id": user.id,
            "full_name": full_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "registration_id": registration_id,
            "university_roll_number": university_roll_number,
            "email": user.email,
            "mobile_number": user.phone or (smr.mobile_snapshot if smr else None),
            "department": profile.department if profile else None,
            "subject_id": profile.subject_id if profile else (smr.subject_id if smr else None),
            "subject_name": (
                profile.subject_name
                if profile and profile.subject_name
                else (smr.subject.name if smr and getattr(smr, "subject", None) else None)
            ),
            "registration_date": profile.created_at if profile and profile.created_at else user.created_at,
            "account_status": cls.derive_account_status(user),
            "is_active": bool(user.is_active),
            "is_verified": bool(user.is_verified),
            "is_deleted": bool(getattr(user, "is_deleted", False)),
            "total_grievances": grv_counts.get("total", 0),
            "open_grievances": grv_counts.get("open", 0),
            "resolved_grievances": grv_counts.get("resolved", 0),
            "closed_grievances": grv_counts.get("closed", 0),
            "student_record_id": smr.id if smr else None,
            "student_record_number": smr.record_number if smr else None,
        }
        if include_admin_metadata:
            item.update({
                "suspended_at": getattr(user, "suspended_at", None),
                "suspension_reason": getattr(user, "suspension_reason", None),
                "deleted_at": getattr(user, "deleted_at", None),
                "deletion_reason": getattr(user, "deletion_reason", None),
            })
        return item

    @classmethod
    def list_applicants(
        cls,
        db: Session,
        *,
        search: Optional[str] = None,
        status_filter: Optional[str] = None,
        page: int = 1,
        page_size: int = 15,
        include_deleted: bool = False,
        include_admin_metadata: bool = False,
    ) -> Tuple[List[Dict[str, Any]], int, Dict[str, int]]:
        """
        Return paginated applicant directory items, total matching count, and status summary.
        Authorities pass include_deleted=False; Admins pass include_deleted=True.
        """
        base_stmt = (
            select(User.id)
            .join(User.roles)
            .outerjoin(ApplicantProfile, ApplicantProfile.user_id == User.id)
            .where(Role.name == "applicant")
        )

        if not include_deleted:
            base_stmt = base_stmt.where(User.is_deleted.is_(False))

        normalized_status = status_filter.strip().upper() if status_filter else "ALL"
        if normalized_status == "ACTIVE":
            base_stmt = base_stmt.where(User.is_active.is_(True), User.is_deleted.is_(False))
        elif normalized_status == "SUSPENDED":
            base_stmt = base_stmt.where(User.is_active.is_(False), User.is_deleted.is_(False))
        elif normalized_status == "DELETED":
            if not include_deleted:
                return [], 0, cls.get_status_counts(db, include_deleted=False)
            base_stmt = base_stmt.where(User.is_deleted.is_(True))
        elif normalized_status not in ("ALL", ""):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid account status filter '{status_filter}'. Allowed: ALL, ACTIVE, SUSPENDED"
                + (", DELETED" if include_deleted else ""),
            )

        if search and search.strip():
            q = f"%{search.strip()}%"
            smr_match = exists(
                select(StudentMasterRecord.id).where(
                    StudentMasterRecord.student_vyasa_user_id == User.id,
                    or_(
                        StudentMasterRecord.registration_number_snapshot.ilike(q),
                        StudentMasterRecord.enrollment_number_snapshot.ilike(q),
                        StudentMasterRecord.record_number.ilike(q),
                        StudentMasterRecord.mobile_snapshot.ilike(q),
                    ),
                )
            )
            base_stmt = base_stmt.where(
                or_(
                    User.first_name.ilike(q),
                    User.last_name.ilike(q),
                    func.concat(User.first_name, " ", User.last_name).ilike(q),
                    User.email.ilike(q),
                    User.phone.ilike(q),
                    ApplicantProfile.phd_registration_number.ilike(q),
                    ApplicantProfile.university_roll_number.ilike(q),
                    smr_match,
                )
            )

        distinct_ids_subq = base_stmt.distinct().subquery()
        total = db.scalar(select(func.count()).select_from(distinct_ids_subq)) or 0

        offset = (page - 1) * page_size
        ordered_ids = db.scalars(
            select(User.id)
            .where(User.id.in_(select(distinct_ids_subq.c.id)))
            .order_by(User.created_at.desc())
            .offset(offset)
            .limit(page_size)
        ).all()

        summary = cls.get_status_counts(db, include_deleted=include_deleted)

        if not ordered_ids:
            return [], total, summary

        users = db.scalars(
            select(User)
            .options(selectinload(User.applicant_profile))
            .where(User.id.in_(ordered_ids))
        ).all()
        user_map = {u.id: u for u in users}

        smrs = db.scalars(
            select(StudentMasterRecord)
            .options(selectinload(StudentMasterRecord.subject))
            .where(StudentMasterRecord.student_vyasa_user_id.in_(ordered_ids))
        ).all()
        smr_map = {s.student_vyasa_user_id: s for s in smrs}

        # Batch-aggregate grievance counts per applicant
        grv_rows = db.execute(
            select(
                Grievance.applicant_vyasa_user_id,
                Grievance.status,
                func.count(Grievance.id),
            )
            .where(Grievance.applicant_vyasa_user_id.in_(ordered_ids))
            .group_by(Grievance.applicant_vyasa_user_id, Grievance.status)
        ).all()

        counts_by_user: Dict[uuid.UUID, Dict[str, int]] = {}
        for uid, st, cnt in grv_rows:
            bucket = counts_by_user.setdefault(
                uid, {"total": 0, "open": 0, "resolved": 0, "closed": 0}
            )
            bucket["total"] += cnt
            if st in OPEN_GRIEVANCE_STATUSES:
                bucket["open"] += cnt
            elif st == GrievanceStatus.RESOLVED:
                bucket["resolved"] += cnt
            elif st == GrievanceStatus.CLOSED:
                bucket["closed"] += cnt

        items = []
        for uid in ordered_ids:
            user = user_map.get(uid)
            if not user:
                continue
            items.append(
                cls._build_directory_item(
                    user=user,
                    profile=getattr(user, "applicant_profile", None),
                    smr=smr_map.get(uid),
                    grv_counts=counts_by_user.get(uid, {}),
                    include_admin_metadata=include_admin_metadata,
                )
            )

        return items, total, summary

    @classmethod
    def _load_applicant_user(
        cls,
        db: Session,
        applicant_user_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> User:
        stmt = (
            select(User)
            .options(
                selectinload(User.roles),
                selectinload(User.applicant_profile),
            )
            .where(User.id == applicant_user_id)
        )
        if for_update:
            stmt = stmt.with_for_update()

        user = db.scalar(stmt)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Applicant account not found.",
            )

        role_names = {r.name.lower() for r in (user.roles or [])}
        if "applicant" not in role_names:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Applicant account not found.",
            )
        return user

    @classmethod
    def get_applicant_detail(
        cls,
        db: Session,
        applicant_user_id: uuid.UUID,
        *,
        include_deleted: bool = False,
        include_audit_logs: bool = False,
    ) -> Dict[str, Any]:
        """Return complete applicant registration profile and grievance submission history."""
        user = cls._load_applicant_user(db, applicant_user_id)
        if not include_deleted and getattr(user, "is_deleted", False):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Applicant account not found.",
            )

        profile = getattr(user, "applicant_profile", None)
        smr = db.scalar(
            select(StudentMasterRecord)
            .options(selectinload(StudentMasterRecord.subject))
            .where(StudentMasterRecord.student_vyasa_user_id == user.id)
        )

        grievances = db.scalars(
            select(Grievance)
            .options(
                selectinload(Grievance.category),
                selectinload(Grievance.subject),
                selectinload(Grievance.assigned_authority),
            )
            .where(Grievance.applicant_vyasa_user_id == user.id)
            .order_by(Grievance.created_at.desc())
        ).all()

        efiles = db.scalars(
            select(EFile)
            .options(selectinload(EFile.grievance))
            .where(EFile.applicant_vyasa_user_id == user.id)
            .order_by(EFile.created_at.desc())
        ).all()
        efile_by_grievance = {ef.grievance_id: ef for ef in efiles}

        grv_counts = {"total": len(grievances), "open": 0, "resolved": 0, "closed": 0}
        grievance_history: List[Dict[str, Any]] = []
        for g in grievances:
            if g.status in OPEN_GRIEVANCE_STATUSES:
                grv_counts["open"] += 1
            elif g.status == GrievanceStatus.RESOLVED:
                grv_counts["resolved"] += 1
            elif g.status == GrievanceStatus.CLOSED:
                grv_counts["closed"] += 1

            linked_ef = efile_by_grievance.get(g.id)
            grievance_history.append({
                "id": g.id,
                "grievance_id": g.grievance_id,
                "title": g.title,
                "status": g.status.value,
                "priority": g.priority.value,
                "category_name": g.category.name if g.category else "Uncategorized",
                "subject_name": g.subject.name if g.subject else None,
                "assigned_authority_name": (
                    g.assigned_authority.name_snapshot if g.assigned_authority else None
                ),
                "created_at": g.created_at,
                "resolved_at": g.resolved_at,
                "closed_at": g.closed_at,
                "e_file_id": linked_ef.id if linked_ef else None,
                "e_file_number": linked_ef.e_file_number if linked_ef else None,
            })

        efile_list = [
            {
                "id": ef.id,
                "e_file_number": ef.e_file_number,
                "grievance_id": ef.grievance_id,
                "grievance_ref": ef.grievance.grievance_id if ef.grievance else "Unknown",
                "status": ef.status.value,
                "page_count": ef.page_count,
                "content_hash": ef.content_hash,
                "is_sealed": ef.is_sealed,
                "sealed_at": ef.sealed_at,
                "created_at": ef.created_at,
            }
            for ef in efiles
        ]

        detail = cls._build_directory_item(
            user=user,
            profile=profile,
            smr=smr,
            grv_counts=grv_counts,
            include_admin_metadata=include_audit_logs or include_deleted,
        )
        detail["updated_at"] = user.updated_at
        detail["grievances"] = grievance_history
        detail["efiles"] = efile_list

        if include_audit_logs:
            audit_rows = db.scalars(
                select(AuditLog)
                .options(selectinload(AuditLog.user))
                .where(
                    AuditLog.entity_name == "User",
                    AuditLog.entity_id == str(user.id),
                    AuditLog.action.in_([
                        "applicant.suspended",
                        "applicant.reactivated",
                        "applicant.deleted",
                        "applicant.restored",
                    ]),
                )
                .order_by(AuditLog.created_at.desc())
                .limit(50)
            ).all()
            detail["audit_history"] = [
                {
                    "id": log.id,
                    "action": log.action,
                    "actor_user_id": log.user_id,
                    "actor_email": log.user.email if log.user else (log.details or {}).get("actor_email"),
                    "reason": (log.details or {}).get("reason"),
                    "details": log.details,
                    "ip_address": log.ip_address,
                    "created_at": log.created_at,
                }
                for log in audit_rows
            ]
        else:
            detail["audit_history"] = []

        return detail

    @classmethod
    def _ensure_manageable_applicant(cls, db: Session, target_user: User) -> None:
        """Prevent suspending/deleting accounts that also hold admin or active authority privileges."""
        role_names = {r.name.lower() for r in (target_user.roles or [])}
        if "super_admin" in role_names or "administrator" in role_names:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify an administrator account via Applicant Management.",
            )
        active_auth = db.scalar(
            select(NivaranAuthority).where(
                NivaranAuthority.vyasa_user_id == target_user.id,
                NivaranAuthority.is_active.is_(True),
            )
        )
        if active_auth:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify an active institutional authority account via Applicant Management.",
            )

    @classmethod
    def _record_admin_audit(
        cls,
        db: Session,
        *,
        actor_user: User,
        target_user: User,
        action: str,
        action_performed: str,
        previous_status: str,
        new_status: str,
        reason: str,
        now: datetime,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        from app.services.audit_service import CentralAuditService

        profile = getattr(target_user, "applicant_profile", None)
        CentralAuditService.log(
            db,
            module="atharva_veda",
            action=action,
            entity_name="User",
            entity_id=str(target_user.id),
            actor_user_id=actor_user.id,
            details={
                "action_performed": action_performed,
                "actor_user_id": str(actor_user.id),
                "actor_email": actor_user.email,
                "actor_name": actor_user.full_name,
                "applicant_user_id": str(target_user.id),
                "applicant_email": target_user.email,
                "applicant_name": target_user.full_name,
                "registration_id": profile.phd_registration_number if profile else None,
                "previous_status": previous_status,
                "new_status": new_status,
                "reason": reason,
                "action_timestamp": now.isoformat(),
            },
            ip_address=ip_address,
            user_agent=user_agent,
            commit=False,
        )

    @classmethod
    def suspend_applicant(
        cls,
        db: Session,
        *,
        applicant_user_id: uuid.UUID,
        actor_user: User,
        reason: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Suspend an active applicant account with mandatory audit trail."""
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A clear reason for suspension (at least 3 characters) is required.",
            )

        user = cls._load_applicant_user(db, applicant_user_id, for_update=True)
        cls._ensure_manageable_applicant(db, user)

        if getattr(user, "is_deleted", False):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Deleted applicant accounts cannot be suspended. Restore the account first if needed.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Applicant account is already suspended.",
            )

        now = datetime.now(timezone.utc)
        user.is_active = False
        user.suspended_at = now
        user.suspended_by_user_id = actor_user.id
        user.suspension_reason = clean_reason
        db.add(user)

        cls._record_admin_audit(
            db,
            actor_user=actor_user,
            target_user=user,
            action="applicant.suspended",
            action_performed="SUSPEND",
            previous_status="ACTIVE",
            new_status="SUSPENDED",
            reason=clean_reason,
            now=now,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        return cls.get_applicant_detail(db, user.id, include_deleted=True, include_audit_logs=True)

    @classmethod
    def reactivate_applicant(
        cls,
        db: Session,
        *,
        applicant_user_id: uuid.UUID,
        actor_user: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Reactivate a suspended applicant account with audit logging."""
        user = cls._load_applicant_user(db, applicant_user_id, for_update=True)
        cls._ensure_manageable_applicant(db, user)

        if getattr(user, "is_deleted", False):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Deleted applicant accounts cannot be reactivated directly. Use restore instead.",
            )
        if user.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Applicant account is already active.",
            )

        clean_reason = (reason or "").strip() or "Account reactivated by administrator."
        now = datetime.now(timezone.utc)
        user.is_active = True
        user.suspended_at = None
        user.suspended_by_user_id = None
        user.suspension_reason = None
        db.add(user)

        cls._record_admin_audit(
            db,
            actor_user=actor_user,
            target_user=user,
            action="applicant.reactivated",
            action_performed="REACTIVATE",
            previous_status="SUSPENDED",
            new_status="ACTIVE",
            reason=clean_reason,
            now=now,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        return cls.get_applicant_detail(db, user.id, include_deleted=True, include_audit_logs=True)

    @classmethod
    def delete_applicant(
        cls,
        db: Session,
        *,
        applicant_user_id: uuid.UUID,
        actor_user: User,
        reason: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Soft-delete (archive) an applicant account while preserving all grievances,
        StudentMasterRecords, E-Files, and unique identifiers (email, PhD reg no).
        """
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A clear reason for deletion (at least 3 characters) is required.",
            )

        user = cls._load_applicant_user(db, applicant_user_id, for_update=True)
        cls._ensure_manageable_applicant(db, user)

        if getattr(user, "is_deleted", False):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Applicant account is already deleted.",
            )

        previous_status = cls.derive_account_status(user)
        now = datetime.now(timezone.utc)
        user.is_active = False
        user.is_deleted = True
        user.deleted_at = now
        user.deleted_by_user_id = actor_user.id
        user.deletion_reason = clean_reason
        db.add(user)

        cls._record_admin_audit(
            db,
            actor_user=actor_user,
            target_user=user,
            action="applicant.deleted",
            action_performed="DELETE",
            previous_status=previous_status,
            new_status="DELETED",
            reason=clean_reason,
            now=now,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        return cls.get_applicant_detail(db, user.id, include_deleted=True, include_audit_logs=True)

    @classmethod
    def restore_applicant(
        cls,
        db: Session,
        *,
        applicant_user_id: uuid.UUID,
        actor_user: User,
        reason: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Explicitly restore a soft-deleted applicant account back to Active status."""
        user = cls._load_applicant_user(db, applicant_user_id, for_update=True)
        cls._ensure_manageable_applicant(db, user)

        if not getattr(user, "is_deleted", False):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Applicant account is not deleted.",
            )

        clean_reason = (reason or "").strip() or "Account explicitly restored by administrator."
        now = datetime.now(timezone.utc)
        user.is_deleted = False
        user.deleted_at = None
        user.deleted_by_user_id = None
        user.deletion_reason = None
        user.is_active = True
        user.suspended_at = None
        user.suspended_by_user_id = None
        user.suspension_reason = None
        db.add(user)

        cls._record_admin_audit(
            db,
            actor_user=actor_user,
            target_user=user,
            action="applicant.restored",
            action_performed="RESTORE",
            previous_status="DELETED",
            new_status="ACTIVE",
            reason=clean_reason,
            now=now,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        return cls.get_applicant_detail(db, user.id, include_deleted=True, include_audit_logs=True)
