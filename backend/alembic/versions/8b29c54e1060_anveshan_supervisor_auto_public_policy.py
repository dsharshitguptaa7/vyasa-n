"""SHODHSETU: Automatic public visibility migration for active Supervisors.

Revision ID: 8b29c54e1060
Revises: 8b29c54e1059
Create Date: 2026-12-17

Safety-remediated, lossless reversible migration:
- Pre-flight duplicate detection on `anveshan_public_profiles` and
  `anveshan_supervisor_profile_details` (aborts on duplicates).
- Strictly filters `faculty_category IN ('SUPERVISOR', 'FACULTY_RESEARCHER')`.
- Excludes orphaned supervisors (`user_id IS NULL` or missing `users` row) and
  inactive/suspended/deleted accounts from automatic publication.
- Snapshots complete pre-migration state (preserving NULLs) for every affected
  `anveshan_public_profiles` row and `anveshan_supervisor_profile_details` row
  in `anveshan_supervisor_visibility_migration_backup`.
- Safe `downgrade()`: restores exact prior values (including NULLs), checks
  for post-migration edits and dependent records before deleting any
  migration-created rows, and aborts with RuntimeError if unsafe.
- Leaves `SCHOLAR` profiles, `VAULT_DOCUMENT`s, and unverified uploaded CVs
  strictly untouched.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Sequence
import uuid

from alembic import op
import sqlalchemy as sa

revision: str = "8b29c54e1060"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1059"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SUPPORTED_CATEGORIES = ("SUPERVISOR", "FACULTY_RESEARCHER")
BACKUP_TABLE = "anveshan_supervisor_visibility_migration_backup"


def _build_unique_slug(full_name: Optional[str], sup_id: uuid.UUID, used_slugs: Set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (full_name or "supervisor").lower()).strip("-") or "supervisor"
    candidate = f"{base}-{str(sup_id)[:8]}"
    if candidate not in used_slugs:
        used_slugs.add(candidate)
        return candidate
    candidate_full = f"{base}-{str(sup_id).replace('-', '')}"
    if candidate_full not in used_slugs:
        used_slugs.add(candidate_full)
        return candidate_full
    idx = 2
    while f"{candidate_full}-{idx}" in used_slugs:
        idx += 1
    final_slug = f"{candidate_full}-{idx}"
    used_slugs.add(final_slug)
    return final_slug


def _backup_table_def(metadata: sa.MetaData) -> sa.Table:
    uuid_col = sa.Uuid(as_uuid=True)
    return sa.Table(
        BACKUP_TABLE,
        metadata,
        sa.Column("supervisor_id", uuid_col, primary_key=True),
        sa.Column("had_public_profile", sa.Boolean(), nullable=False),
        sa.Column("created_public_profile_id", uuid_col, nullable=True),
        sa.Column("prev_target_type", sa.String(24), nullable=True),
        sa.Column("prev_public_slug", sa.String(220), nullable=True),
        sa.Column("prev_is_public_visible", sa.Boolean(), nullable=True),
        sa.Column("prev_public_photo_url", sa.String(500), nullable=True),
        sa.Column("prev_is_photo_public", sa.Boolean(), nullable=True),
        sa.Column("prev_academic_qualifications", sa.Text(), nullable=True),
        sa.Column("prev_is_qualifications_public", sa.Boolean(), nullable=True),
        sa.Column("prev_research_interests", sa.Text(), nullable=True),
        sa.Column("prev_research_expertise", sa.Text(), nullable=True),
        sa.Column("prev_is_interests_public", sa.Boolean(), nullable=True),
        sa.Column("prev_is_co_supervisor_public", sa.Boolean(), nullable=True),
        sa.Column("prev_research_achievements", sa.Text(), nullable=True),
        sa.Column("prev_is_achievements_public", sa.Boolean(), nullable=True),
        sa.Column("prev_public_bio", sa.Text(), nullable=True),
        sa.Column("prev_review_notes", sa.Text(), nullable=True),
        sa.Column("prev_approved_by_user_id", uuid_col, nullable=True),
        sa.Column("prev_approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("prev_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("had_detail_row", sa.Boolean(), nullable=False),
        sa.Column("prev_is_identifiers_public", sa.Boolean(), nullable=True),
        sa.Column("prev_is_projects_public", sa.Boolean(), nullable=True),
        sa.Column("prev_is_ip_public", sa.Boolean(), nullable=True),
        sa.Column("prev_is_awards_public", sa.Boolean(), nullable=True),
        sa.Column("prev_is_historical_scholars_public", sa.Boolean(), nullable=True),
        sa.Column("prev_detail_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("migrated_at", sa.DateTime(timezone=True), nullable=False),
    )


def _norm_uuid(val: Any, col: sa.Column, bind: sa.Connection) -> Any:
    if val is None:
        return None
    if isinstance(col.type, sa.Uuid):
        return val if isinstance(val, uuid.UUID) else uuid.UUID(str(val))
    if bind.dialect.name == "sqlite" and isinstance(val, uuid.UUID):
        return val.hex
    return val


def _as_uuid_obj(val: Any) -> Optional[uuid.UUID]:
    if val is None:
        return None
    return val if isinstance(val, uuid.UUID) else uuid.UUID(str(val))


def _reflect_tables(bind: sa.Connection) -> Tuple[sa.Table, sa.Table, sa.Table, sa.Table]:
    meta = sa.MetaData()
    sup_t = sa.Table("sama_phd_supervisors", meta, autoload_with=bind)
    users_t = sa.Table("users", meta, autoload_with=bind)
    pub_t = sa.Table("anveshan_public_profiles", meta, autoload_with=bind)
    det_t = sa.Table("anveshan_supervisor_profile_details", meta, autoload_with=bind)
    return sup_t, users_t, pub_t, det_t


def run_upgrade(bind: sa.Connection) -> Dict[str, Any]:
    inspector = sa.inspect(bind)
    sup_t, users_t, pub_t, det_t = _reflect_tables(bind)

    # 1. Pre-flight duplicate checks
    dup_pub = bind.execute(
        sa.select(pub_t.c.supervisor_id, sa.func.count().label("cnt"))
        .where(pub_t.c.supervisor_id.is_not(None))
        .group_by(pub_t.c.supervisor_id)
        .having(sa.func.count() > 1)
    ).fetchall()
    if dup_pub:
        raise RuntimeError(
            f"Aborting migration: duplicate anveshan_public_profiles rows detected for supervisor_ids: "
            f"{[str(r[0]) for r in dup_pub]}"
        )

    dup_det = bind.execute(
        sa.select(det_t.c.supervisor_id, sa.func.count().label("cnt"))
        .group_by(det_t.c.supervisor_id)
        .having(sa.func.count() > 1)
    ).fetchall()
    if dup_det:
        raise RuntimeError(
            f"Aborting migration: duplicate anveshan_supervisor_profile_details rows detected for supervisor_ids: "
            f"{[str(r[0]) for r in dup_det]}"
        )

    # 2. Create backup table if absent
    backup_meta = sa.MetaData()
    backup_t = _backup_table_def(backup_meta)
    if not inspector.has_table(BACKUP_TABLE):
        backup_t.create(bind)

    # 3. Load canonical supervisors, users, public profiles, and detail rows
    supervisors = bind.execute(sa.select(sup_t)).mappings().all()
    users_by_id = {u["id"]: u for u in bind.execute(sa.select(users_t)).mappings().all()}
    pub_rows = bind.execute(sa.select(pub_t)).mappings().all()
    pub_by_sup = {
        p["supervisor_id"]: p
        for p in pub_rows
        if p["supervisor_id"] is not None
    }
    used_slugs: Set[str] = {p["public_slug"] for p in pub_rows if p["public_slug"]}
    det_by_sup = {
        d["supervisor_id"]: d
        for d in bind.execute(sa.select(det_t)).mappings().all()
    }
    existing_backups = {
        b["supervisor_id"]
        for b in bind.execute(sa.select(backup_t.c.supervisor_id)).mappings().all()
    }

    now = datetime.now(timezone.utc)
    summary: Dict[str, Any] = {
        "eligible_updated": 0,
        "eligible_created": 0,
        "details_updated": 0,
        "excluded_unsupported_category": 0,
        "excluded_orphaned_user": 0,
        "excluded_inactive_or_suspended": 0,
    }

    for sup in supervisors:
        cat = sup["faculty_category"]
        if cat not in SUPPORTED_CATEGORIES:
            summary["excluded_unsupported_category"] += 1
            continue

        if not bool(sup["is_active"]):
            summary["excluded_inactive_or_suspended"] += 1
            continue

        uid = sup["user_id"]
        user = users_by_id.get(uid) if uid is not None else None
        if uid is None or user is None:
            summary["excluded_orphaned_user"] += 1
            continue

        if (
            not bool(user["is_active"])
            or user["suspended_at"] is not None
            or bool(user["is_deleted"])
        ):
            summary["excluded_inactive_or_suspended"] += 1
            continue

        sup_id = sup["id"]
        pub = pub_by_sup.get(sup_id)
        det = det_by_sup.get(sup_id)
        created_pub_id: Optional[uuid.UUID] = None

        if pub is None:
            created_pub_id = uuid.uuid4()
            slug = _build_unique_slug(sup["full_name"], sup_id, used_slugs)
            bind.execute(
                pub_t.insert().values(
                    id=_norm_uuid(created_pub_id, pub_t.c.id, bind),
                    target_type=cat,
                    supervisor_id=_norm_uuid(sup_id, pub_t.c.supervisor_id, bind),
                    public_slug=slug,
                    is_public_visible=True,
                    public_photo_url=sup["photo_url"],
                    is_photo_public=True,
                    academic_qualifications=sup["academic_qualifications"],
                    is_qualifications_public=True,
                    research_interests=sup["research_interests"],
                    research_expertise=sup["research_expertise"],
                    is_interests_public=True,
                    is_co_supervisor_public=False,
                    is_achievements_public=True,
                    created_at=now,
                    updated_at=now,
                )
            )
            summary["eligible_created"] += 1
        else:
            slug = pub["public_slug"] or _build_unique_slug(sup["full_name"], sup_id, used_slugs)
            bind.execute(
                pub_t.update()
                .where(pub_t.c.id == pub["id"])
                .values(
                    target_type=cat,
                    public_slug=slug,
                    is_public_visible=True,
                    is_photo_public=True,
                    is_qualifications_public=True,
                    is_interests_public=True,
                    is_achievements_public=True,
                    updated_at=now,
                )
            )
            summary["eligible_updated"] += 1

        if det is not None:
            bind.execute(
                det_t.update()
                .where(det_t.c.id == det["id"])
                .values(
                    is_identifiers_public=True,
                    is_projects_public=True,
                    is_ip_public=True,
                    is_awards_public=True,
                    is_historical_scholars_public=True,
                    updated_at=now,
                )
            )
            summary["details_updated"] += 1

        if sup_id not in existing_backups:
            bind.execute(
                backup_t.insert().values(
                    supervisor_id=_as_uuid_obj(sup_id),
                    had_public_profile=pub is not None,
                    created_public_profile_id=_as_uuid_obj(created_pub_id),
                    prev_target_type=pub["target_type"] if pub else None,
                    prev_public_slug=pub["public_slug"] if pub else None,
                    prev_is_public_visible=pub["is_public_visible"] if pub else None,
                    prev_public_photo_url=pub["public_photo_url"] if pub else None,
                    prev_is_photo_public=pub["is_photo_public"] if pub else None,
                    prev_academic_qualifications=pub["academic_qualifications"] if pub else None,
                    prev_is_qualifications_public=pub["is_qualifications_public"] if pub else None,
                    prev_research_interests=pub["research_interests"] if pub else None,
                    prev_research_expertise=pub["research_expertise"] if pub else None,
                    prev_is_interests_public=pub["is_interests_public"] if pub else None,
                    prev_is_co_supervisor_public=pub["is_co_supervisor_public"] if pub else None,
                    prev_research_achievements=pub["research_achievements"] if pub else None,
                    prev_is_achievements_public=pub["is_achievements_public"] if pub else None,
                    prev_public_bio=pub["public_bio"] if pub else None,
                    prev_review_notes=pub["review_notes"] if pub else None,
                    prev_approved_by_user_id=_as_uuid_obj(pub["approved_by_user_id"]) if pub else None,
                    prev_approved_at=pub["approved_at"] if pub else None,
                    prev_updated_at=pub["updated_at"] if pub else None,
                    had_detail_row=det is not None,
                    prev_is_identifiers_public=det["is_identifiers_public"] if det else None,
                    prev_is_projects_public=det["is_projects_public"] if det else None,
                    prev_is_ip_public=det["is_ip_public"] if det else None,
                    prev_is_awards_public=det["is_awards_public"] if det else None,
                    prev_is_historical_scholars_public=det["is_historical_scholars_public"] if det else None,
                    prev_detail_updated_at=det["updated_at"] if det else None,
                    migrated_at=now,
                )
            )

    return summary


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def run_downgrade(bind: sa.Connection) -> Dict[str, Any]:
    inspector = sa.inspect(bind)
    if not inspector.has_table(BACKUP_TABLE):
        raise RuntimeError(
            f"Aborting downgrade: backup table '{BACKUP_TABLE}' does not exist."
        )

    sup_t, _, pub_t, det_t = _reflect_tables(bind)
    backup_meta = sa.MetaData()
    backup_t = _backup_table_def(backup_meta)

    backups = bind.execute(sa.select(backup_t)).mappings().all()
    restored_profiles = 0
    restored_details = 0
    deleted_created = 0

    for b in backups:
        sup_id = b["supervisor_id"]
        sup_id_pub = _norm_uuid(sup_id, pub_t.c.supervisor_id, bind)
        if b["had_public_profile"]:
            res = bind.execute(
                pub_t.update()
                .where(pub_t.c.supervisor_id == sup_id_pub)
                .values(
                    target_type=b["prev_target_type"],
                    public_slug=b["prev_public_slug"],
                    is_public_visible=b["prev_is_public_visible"],
                    public_photo_url=b["prev_public_photo_url"],
                    is_photo_public=b["prev_is_photo_public"],
                    academic_qualifications=b["prev_academic_qualifications"],
                    is_qualifications_public=b["prev_is_qualifications_public"],
                    research_interests=b["prev_research_interests"],
                    research_expertise=b["prev_research_expertise"],
                    is_interests_public=b["prev_is_interests_public"],
                    is_co_supervisor_public=b["prev_is_co_supervisor_public"],
                    research_achievements=b["prev_research_achievements"],
                    is_achievements_public=b["prev_is_achievements_public"],
                    public_bio=b["prev_public_bio"],
                    review_notes=b["prev_review_notes"],
                    approved_by_user_id=_norm_uuid(b["prev_approved_by_user_id"], pub_t.c.approved_by_user_id, bind),
                    approved_at=b["prev_approved_at"],
                    updated_at=b["prev_updated_at"],
                )
            )
            restored_profiles += res.rowcount or 0
        else:
            row = bind.execute(
                sa.select(pub_t).where(pub_t.c.supervisor_id == sup_id_pub)
            ).mappings().first()
            if row is not None:
                if b["created_public_profile_id"] is not None and _as_uuid_obj(row["id"]) != _as_uuid_obj(b["created_public_profile_id"]):
                    raise RuntimeError(
                        f"Aborting downgrade: supervisor {sup_id} public profile ID changed after migration."
                    )
                row_updated = _as_utc(row["updated_at"])
                mig_at = _as_utc(b["migrated_at"])
                if row_updated is not None and mig_at is not None and row_updated > mig_at:
                    raise RuntimeError(
                        f"Aborting downgrade: migration-created public profile for supervisor {sup_id} "
                        f"was modified after migration (updated_at={row_updated} > migrated_at={mig_at})."
                    )
                if any(
                    row[col] is not None
                    for col in ("public_bio", "research_achievements", "review_notes", "approved_by_user_id", "approved_at")
                ):
                    raise RuntimeError(
                        f"Aborting downgrade: migration-created public profile for supervisor {sup_id} "
                        f"contains post-migration showcase/approval data."
                    )

                # Check dependent records created after migration (e.g., documents or scholar reviews)
                for dep_table in ("anveshan_supervisor_documents", "anveshan_supervisor_scholar_reviews"):
                    if inspector.has_table(dep_table):
                        dep_t = sa.Table(dep_table, sa.MetaData(), autoload_with=bind)
                        dep_cnt = bind.execute(
                            sa.select(sa.func.count())
                            .select_from(dep_t)
                            .where(
                                dep_t.c.supervisor_id == _norm_uuid(sup_id, dep_t.c.supervisor_id, bind),
                                dep_t.c.created_at > b["migrated_at"],
                            )
                        ).scalar()
                        if dep_cnt:
                            raise RuntimeError(
                                f"Aborting downgrade: supervisor {sup_id} has {dep_cnt} dependent "
                                f"record(s) in '{dep_table}' created after migration."
                            )

                bind.execute(pub_t.delete().where(pub_t.c.id == row["id"]))
                deleted_created += 1

        if b["had_detail_row"]:
            res_det = bind.execute(
                det_t.update()
                .where(det_t.c.supervisor_id == _norm_uuid(sup_id, det_t.c.supervisor_id, bind))
                .values(
                    is_identifiers_public=b["prev_is_identifiers_public"],
                    is_projects_public=b["prev_is_projects_public"],
                    is_ip_public=b["prev_is_ip_public"],
                    is_awards_public=b["prev_is_awards_public"],
                    is_historical_scholars_public=b["prev_is_historical_scholars_public"],
                    updated_at=b["prev_detail_updated_at"],
                )
            )
            restored_details += res_det.rowcount or 0

    backup_t.drop(bind)
    return {
        "restored_profiles": restored_profiles,
        "restored_details": restored_details,
        "deleted_created": deleted_created,
    }


def upgrade() -> None:
    run_upgrade(op.get_bind())


def downgrade() -> None:
    run_downgrade(op.get_bind())
