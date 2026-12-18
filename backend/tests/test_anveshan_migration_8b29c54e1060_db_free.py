"""
DB-free verification tests for Alembic migration 8b29c54e1060
(`anveshan_supervisor_auto_public_policy`).

Runs exclusively against an isolated in-memory SQLite database; never touches
the local development, shared, or production databases.
"""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import uuid

import pytest
import sqlalchemy as sa

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "8b29c54e1060_anveshan_supervisor_auto_public_policy.py"
)
_SPEC = importlib.util.spec_from_file_location("mig_8b29c54e1060", _MIGRATION_PATH)
assert _SPEC and _SPEC.loader
mig = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mig)


def _create_isolated_schema(conn: sa.Connection) -> dict:
    meta = sa.MetaData()
    users = sa.Table(
        "users",
        meta,
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False),
    )
    sups = sa.Table(
        "sama_phd_supervisors",
        meta,
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("faculty_category", sa.String(32), nullable=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("photo_url", sa.String(500), nullable=True),
        sa.Column("academic_qualifications", sa.Text(), nullable=True),
        sa.Column("research_interests", sa.Text(), nullable=True),
        sa.Column("research_expertise", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
    )
    pubs = sa.Table(
        "anveshan_public_profiles",
        meta,
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("target_type", sa.String(24), nullable=False),
        sa.Column("supervisor_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("applicant_profile_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("phd_candidate_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("public_slug", sa.String(220), nullable=True, unique=True),
        sa.Column("is_public_visible", sa.Boolean(), nullable=False),
        sa.Column("public_photo_url", sa.String(500), nullable=True),
        sa.Column("is_photo_public", sa.Boolean(), nullable=False),
        sa.Column("academic_qualifications", sa.Text(), nullable=True),
        sa.Column("is_qualifications_public", sa.Boolean(), nullable=False),
        sa.Column("research_interests", sa.Text(), nullable=True),
        sa.Column("research_expertise", sa.Text(), nullable=True),
        sa.Column("is_interests_public", sa.Boolean(), nullable=False),
        sa.Column("is_co_supervisor_public", sa.Boolean(), nullable=False),
        sa.Column("research_achievements", sa.Text(), nullable=True),
        sa.Column("is_achievements_public", sa.Boolean(), nullable=False),
        sa.Column("public_bio", sa.Text(), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("approved_by_user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    dets = sa.Table(
        "anveshan_supervisor_profile_details",
        meta,
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("supervisor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("is_identifiers_public", sa.Boolean(), nullable=False),
        sa.Column("is_projects_public", sa.Boolean(), nullable=False),
        sa.Column("is_ip_public", sa.Boolean(), nullable=False),
        sa.Column("is_awards_public", sa.Boolean(), nullable=False),
        sa.Column("is_historical_scholars_public", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    docs = sa.Table(
        "anveshan_supervisor_documents",
        meta,
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("supervisor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    revs = sa.Table(
        "anveshan_supervisor_scholar_reviews",
        meta,
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("supervisor_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    meta.create_all(conn)
    return {
        "users": users,
        "sups": sups,
        "pubs": pubs,
        "dets": dets,
        "docs": docs,
        "revs": revs,
    }


def test_upgrade_and_exact_downgrade_preserves_nulls_and_excludes_invalid():
    engine = sa.create_engine("sqlite:///:memory:")
    t0 = datetime(2026, 12, 1, 10, 0, 0)
    with engine.begin() as conn:
        tbls = _create_isolated_schema(conn)

        u_existing = uuid.uuid4()
        u_missing_pub = uuid.uuid4()
        u_suspended = uuid.uuid4()
        u_unsupported = uuid.uuid4()

        conn.execute(
            tbls["users"].insert(),
            [
                {"id": u_existing, "is_active": True, "suspended_at": None, "is_deleted": False},
                {"id": u_missing_pub, "is_active": True, "suspended_at": None, "is_deleted": False},
                {"id": u_suspended, "is_active": False, "suspended_at": t0, "is_deleted": False},
                {"id": u_unsupported, "is_active": True, "suspended_at": None, "is_deleted": False},
            ],
        )

        sup_existing_id = uuid.uuid4()
        sup_missing_pub_id = uuid.uuid4()
        sup_orphan_id = uuid.uuid4()
        sup_suspended_id = uuid.uuid4()
        sup_unsupported_id = uuid.uuid4()

        conn.execute(
            tbls["sups"].insert(),
            [
                {
                    "id": sup_existing_id,
                    "user_id": u_existing,
                    "faculty_category": "SUPERVISOR",
                    "full_name": "Dr. Existing Profile",
                    "photo_url": None,
                    "academic_qualifications": "Ph.D.",
                    "research_interests": "AI",
                    "research_expertise": None,
                    "is_active": True,
                },
                {
                    "id": sup_missing_pub_id,
                    "user_id": u_missing_pub,
                    "faculty_category": "FACULTY_RESEARCHER",
                    "full_name": "Dr. Missing Public",
                    "photo_url": None,
                    "academic_qualifications": None,
                    "research_interests": None,
                    "research_expertise": None,
                    "is_active": True,
                },
                {
                    "id": sup_orphan_id,
                    "user_id": None,
                    "faculty_category": "SUPERVISOR",
                    "full_name": "Dr. Orphan Null User",
                    "photo_url": None,
                    "academic_qualifications": None,
                    "research_interests": None,
                    "research_expertise": None,
                    "is_active": True,
                },
                {
                    "id": sup_suspended_id,
                    "user_id": u_suspended,
                    "faculty_category": "SUPERVISOR",
                    "full_name": "Dr. Suspended",
                    "photo_url": None,
                    "academic_qualifications": None,
                    "research_interests": None,
                    "research_expertise": None,
                    "is_active": True,
                },
                {
                    "id": sup_unsupported_id,
                    "user_id": u_unsupported,
                    "faculty_category": "EXTERNAL_ADJUNCT",
                    "full_name": "Dr. Unsupported Cat",
                    "photo_url": None,
                    "academic_qualifications": None,
                    "research_interests": None,
                    "research_expertise": None,
                    "is_active": True,
                },
            ],
        )

        # Existing private supervisor profile with NULLs + existing detail row
        existing_pub_id = uuid.uuid4()
        scholar_pub_id = uuid.uuid4()
        scholar_app_id = uuid.uuid4()
        conn.execute(
            tbls["pubs"].insert(),
            [
                {
                    "id": existing_pub_id,
                    "target_type": "SUPERVISOR",
                    "supervisor_id": sup_existing_id,
                    "applicant_profile_id": None,
                    "phd_candidate_id": None,
                    "public_slug": None,
                    "is_public_visible": False,
                    "public_photo_url": None,
                    "is_photo_public": False,
                    "academic_qualifications": None,
                    "is_qualifications_public": False,
                    "research_interests": None,
                    "research_expertise": None,
                    "is_interests_public": False,
                    "is_co_supervisor_public": False,
                    "research_achievements": None,
                    "is_achievements_public": False,
                    "public_bio": None,
                    "review_notes": None,
                    "approved_by_user_id": None,
                    "approved_at": None,
                    "created_at": t0,
                    "updated_at": t0,
                },
                {
                    "id": scholar_pub_id,
                    "target_type": "SCHOLAR",
                    "supervisor_id": None,
                    "applicant_profile_id": scholar_app_id,
                    "phd_candidate_id": None,
                    "public_slug": "scholar-1",
                    "is_public_visible": False,
                    "public_photo_url": None,
                    "is_photo_public": False,
                    "academic_qualifications": None,
                    "is_qualifications_public": False,
                    "research_interests": None,
                    "research_expertise": None,
                    "is_interests_public": False,
                    "is_co_supervisor_public": False,
                    "research_achievements": None,
                    "is_achievements_public": False,
                    "public_bio": None,
                    "review_notes": None,
                    "approved_by_user_id": None,
                    "approved_at": None,
                    "created_at": t0,
                    "updated_at": t0,
                },
            ],
        )
        conn.execute(
            tbls["dets"].insert(),
            [
                {
                    "id": uuid.uuid4(),
                    "supervisor_id": sup_existing_id,
                    "is_identifiers_public": False,
                    "is_projects_public": False,
                    "is_ip_public": False,
                    "is_awards_public": False,
                    "is_historical_scholars_public": False,
                    "updated_at": t0,
                }
            ],
        )

        summary = mig.run_upgrade(conn)
        assert summary["eligible_updated"] == 1
        assert summary["eligible_created"] == 1
        assert summary["details_updated"] == 1
        assert summary["excluded_unsupported_category"] == 1
        assert summary["excluded_orphaned_user"] == 1
        assert summary["excluded_inactive_or_suspended"] == 1

        # Verify existing & missing profiles are now public; orphan/suspended/unsupported/scholar are untouched
        rows = {
            r["supervisor_id"] or r["applicant_profile_id"]: r
            for r in conn.execute(sa.select(tbls["pubs"])).mappings().all()
        }
        assert rows[sup_existing_id]["is_public_visible"] is True
        assert rows[sup_existing_id]["public_slug"] is not None
        assert rows[sup_missing_pub_id]["is_public_visible"] is True
        assert rows[sup_missing_pub_id]["target_type"] == "FACULTY_RESEARCHER"
        assert sup_orphan_id not in rows
        assert sup_suspended_id not in rows
        assert sup_unsupported_id not in rows
        assert rows[scholar_app_id]["is_public_visible"] is False

        det_row = conn.execute(
            sa.select(tbls["dets"]).where(tbls["dets"].c.supervisor_id == sup_existing_id)
        ).mappings().one()
        assert det_row["is_identifiers_public"] is True
        assert det_row["is_projects_public"] is True
        assert det_row["is_ip_public"] is True
        assert det_row["is_awards_public"] is True
        assert det_row["is_historical_scholars_public"] is True

        # Exact downgrade restores NULLs & False flags, deletes created row, drops backup table
        down_res = mig.run_downgrade(conn)
        assert down_res["restored_profiles"] == 1
        assert down_res["restored_details"] == 1
        assert down_res["deleted_created"] == 1

        restored_pub = conn.execute(
            sa.select(tbls["pubs"]).where(tbls["pubs"].c.supervisor_id == sup_existing_id)
        ).mappings().one()
        assert restored_pub["is_public_visible"] is False
        assert restored_pub["public_slug"] is None
        assert restored_pub["public_photo_url"] is None
        assert restored_pub["public_bio"] is None
        assert restored_pub["approved_by_user_id"] is None

        restored_det = conn.execute(
            sa.select(tbls["dets"]).where(tbls["dets"].c.supervisor_id == sup_existing_id)
        ).mappings().one()
        assert restored_det["is_identifiers_public"] is False
        assert restored_det["is_projects_public"] is False
        assert restored_det["is_ip_public"] is False
        assert restored_det["is_awards_public"] is False
        assert restored_det["is_historical_scholars_public"] is False

        created_after_down = conn.execute(
            sa.select(tbls["pubs"]).where(tbls["pubs"].c.supervisor_id == sup_missing_pub_id)
        ).first()
        assert created_after_down is None
        assert not sa.inspect(conn).has_table(mig.BACKUP_TABLE)


def test_duplicate_public_profiles_aborts_upgrade():
    engine = sa.create_engine("sqlite:///:memory:")
    t0 = datetime(2026, 12, 1, 10, 0, 0)
    with engine.begin() as conn:
        tbls = _create_isolated_schema(conn)
        sup_id = uuid.uuid4()
        conn.execute(
            tbls["pubs"].insert(),
            [
                {
                    "id": uuid.uuid4(),
                    "target_type": "SUPERVISOR",
                    "supervisor_id": sup_id,
                    "is_public_visible": False,
                    "is_photo_public": False,
                    "is_qualifications_public": False,
                    "is_interests_public": False,
                    "is_co_supervisor_public": False,
                    "is_achievements_public": False,
                    "created_at": t0,
                    "updated_at": t0,
                },
                {
                    "id": uuid.uuid4(),
                    "target_type": "SUPERVISOR",
                    "supervisor_id": sup_id,
                    "is_public_visible": True,
                    "is_photo_public": True,
                    "is_qualifications_public": True,
                    "is_interests_public": True,
                    "is_co_supervisor_public": False,
                    "is_achievements_public": True,
                    "created_at": t0,
                    "updated_at": t0,
                },
            ],
        )
        with pytest.raises(RuntimeError, match="duplicate anveshan_public_profiles"):
            mig.run_upgrade(conn)


def test_downgrade_aborts_if_dependent_record_created_after_migration():
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        tbls = _create_isolated_schema(conn)
        u_id = uuid.uuid4()
        sup_id = uuid.uuid4()
        conn.execute(
            tbls["users"].insert(),
            [{"id": u_id, "is_active": True, "suspended_at": None, "is_deleted": False}],
        )
        conn.execute(
            tbls["sups"].insert(),
            [
                {
                    "id": sup_id,
                    "user_id": u_id,
                    "faculty_category": "SUPERVISOR",
                    "full_name": "Dr. Dependent Test",
                    "is_active": True,
                }
            ],
        )

        mig.run_upgrade(conn)

        # Simulate a dependent document created after migration
        conn.execute(
            tbls["docs"].insert(),
            [
                {
                    "id": uuid.uuid4(),
                    "supervisor_id": sup_id,
                    "created_at": datetime.now(timezone.utc) + timedelta(seconds=5),
                }
            ],
        )

        with pytest.raises(RuntimeError, match="dependent record"):
            mig.run_downgrade(conn)
