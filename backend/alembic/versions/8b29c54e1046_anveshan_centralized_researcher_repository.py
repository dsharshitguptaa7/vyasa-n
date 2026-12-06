"""anveshan centralized researcher repository

Revision ID: 8b29c54e1046
Revises: 8b29c54e1045
Create Date: 2026-12-05 08:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "8b29c54e1046"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1045"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Additive schema evolution for Centralized ANVESHAN Researcher Repository."""
    # 1. Extend sama_phd_supervisors for Faculty Researchers + Superannuation Governance
    op.add_column(
        "sama_phd_supervisors",
        sa.Column(
            "faculty_category",
            sa.String(length=32),
            nullable=False,
            server_default="SUPERVISOR",
        ),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("calculated_superannuation_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("effective_superannuation_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column(
            "is_superannuation_overridden",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("superannuation_override_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column(
            "superannuation_override_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("superannuation_override_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column(
            "superannuation_review_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("academic_qualifications", sa.Text(), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("research_expertise", sa.Text(), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("research_interests", sa.Text(), nullable=True),
    )
    op.add_column(
        "sama_phd_supervisors",
        sa.Column("photo_url", sa.String(length=500), nullable=True),
    )
    op.create_check_constraint(
        "ck_sama_phd_sup_faculty_category",
        "sama_phd_supervisors",
        "faculty_category IN ('SUPERVISOR', 'FACULTY_RESEARCHER')",
    )
    op.create_index("ix_sama_phd_sup_category", "sama_phd_supervisors", ["faculty_category"])

    # Backfill calculated & effective superannuation from DOB (62-year institutional rule)
    op.execute(
        sa.text(
            """
            UPDATE sama_phd_supervisors
            SET
                calculated_superannuation_date = CASE
                    WHEN date_of_birth IS NOT NULL
                    THEN (date_of_birth + interval '62 years')::date
                    ELSE NULL
                END,
                effective_superannuation_date = CASE
                    WHEN date_of_superannuation IS NOT NULL THEN date_of_superannuation
                    WHEN date_of_birth IS NOT NULL THEN (date_of_birth + interval '62 years')::date
                    ELSE NULL
                END,
                date_of_superannuation = COALESCE(
                    date_of_superannuation,
                    CASE
                        WHEN date_of_birth IS NOT NULL THEN (date_of_birth + interval '62 years')::date
                        ELSE NULL
                    END
                ),
                is_superannuation_overridden = CASE
                    WHEN date_of_superannuation IS NOT NULL
                         AND date_of_birth IS NOT NULL
                         AND date_of_superannuation <> (date_of_birth + interval '62 years')::date
                    THEN true
                    ELSE false
                END,
                superannuation_override_reason = CASE
                    WHEN date_of_superannuation IS NOT NULL
                         AND date_of_birth IS NOT NULL
                         AND date_of_superannuation <> (date_of_birth + interval '62 years')::date
                    THEN 'Existing institutional superannuation date preserved during repository migration'
                    ELSE NULL
                END,
                superannuation_review_required = CASE
                    WHEN date_of_birth IS NOT NULL AND date_of_birth > CURRENT_DATE
                    THEN true
                    ELSE false
                END
            """
        )
    )

    # 2. Extend applicant_profiles for manual Research Scholars (without mandatory user_id login)
    op.alter_column("applicant_profiles", "user_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.alter_column("applicant_profiles", "subject_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.alter_column("applicant_profiles", "subject_name", existing_type=sa.String(length=150), nullable=True)
    op.add_column("applicant_profiles", sa.Column("manual_full_name", sa.String(length=200), nullable=True))
    op.add_column("applicant_profiles", sa.Column("manual_email", sa.String(length=255), nullable=True))
    op.add_column("applicant_profiles", sa.Column("manual_contact_number", sa.String(length=30), nullable=True))
    op.add_column("applicant_profiles", sa.Column("research_title", sa.Text(), nullable=True))
    op.add_column("applicant_profiles", sa.Column("profile_photo_url", sa.String(length=500), nullable=True))
    op.add_column(
        "applicant_profiles",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "applicant_profiles",
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # 3. Superannuation override & DOB-review audit history
    op.create_table(
        "anveshan_superannuation_override_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "supervisor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("previous_dob", sa.Date(), nullable=True),
        sa.Column("new_dob", sa.Date(), nullable=True),
        sa.Column("previous_calculated_date", sa.Date(), nullable=True),
        sa.Column("new_calculated_date", sa.Date(), nullable=True),
        sa.Column("previous_effective_date", sa.Date(), nullable=True),
        sa.Column("new_effective_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "changed_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_anveshan_superannuation_override_history_supervisor_id",
        "anveshan_superannuation_override_history",
        ["supervisor_id"],
    )

    # 4. Extend anveshan_public_profiles for FACULTY_RESEARCHER public directory support
    op.add_column("anveshan_public_profiles", sa.Column("research_expertise", sa.Text(), nullable=True))
    op.drop_constraint("ck_anv_pub_target_type", "anveshan_public_profiles", type_="check")
    op.drop_constraint("ck_anv_pub_target_integrity", "anveshan_public_profiles", type_="check")
    op.create_check_constraint(
        "ck_anv_pub_target_type",
        "anveshan_public_profiles",
        "target_type IN ('SUPERVISOR', 'FACULTY_RESEARCHER', 'SCHOLAR')",
    )
    op.create_check_constraint(
        "ck_anv_pub_target_integrity",
        "anveshan_public_profiles",
        "(target_type IN ('SUPERVISOR', 'FACULTY_RESEARCHER') AND supervisor_id IS NOT NULL "
        "AND applicant_profile_id IS NULL AND phd_candidate_id IS NULL) OR "
        "(target_type = 'SCHOLAR' AND supervisor_id IS NULL "
        "AND (applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL))",
    )


def downgrade() -> None:
    """Revert Centralized ANVESHAN Researcher Repository additive schema changes."""
    op.drop_constraint("ck_anv_pub_target_integrity", "anveshan_public_profiles", type_="check")
    op.drop_constraint("ck_anv_pub_target_type", "anveshan_public_profiles", type_="check")
    op.execute(
        sa.text(
            "UPDATE anveshan_public_profiles SET target_type = 'SUPERVISOR' WHERE target_type = 'FACULTY_RESEARCHER'"
        )
    )
    op.create_check_constraint(
        "ck_anv_pub_target_type",
        "anveshan_public_profiles",
        "target_type IN ('SUPERVISOR', 'SCHOLAR')",
    )
    op.create_check_constraint(
        "ck_anv_pub_target_integrity",
        "anveshan_public_profiles",
        "(target_type = 'SUPERVISOR' AND supervisor_id IS NOT NULL "
        "AND applicant_profile_id IS NULL AND phd_candidate_id IS NULL) OR "
        "(target_type = 'SCHOLAR' AND supervisor_id IS NULL "
        "AND (applicant_profile_id IS NOT NULL OR phd_candidate_id IS NOT NULL))",
    )
    op.drop_column("anveshan_public_profiles", "research_expertise")

    op.drop_index(
        "ix_anveshan_superannuation_override_history_supervisor_id",
        table_name="anveshan_superannuation_override_history",
    )
    op.drop_table("anveshan_superannuation_override_history")

    op.drop_column("applicant_profiles", "created_by_user_id")
    op.drop_column("applicant_profiles", "is_active")
    op.drop_column("applicant_profiles", "profile_photo_url")
    op.drop_column("applicant_profiles", "research_title")
    op.drop_column("applicant_profiles", "manual_contact_number")
    op.drop_column("applicant_profiles", "manual_email")
    op.drop_column("applicant_profiles", "manual_full_name")

    op.drop_index("ix_sama_phd_sup_category", table_name="sama_phd_supervisors")
    op.drop_constraint("ck_sama_phd_sup_faculty_category", "sama_phd_supervisors", type_="check")
    for col in (
        "photo_url",
        "research_interests",
        "research_expertise",
        "academic_qualifications",
        "superannuation_review_required",
        "superannuation_override_at",
        "superannuation_override_by_user_id",
        "superannuation_override_reason",
        "is_superannuation_overridden",
        "effective_superannuation_date",
        "calculated_superannuation_date",
        "faculty_category",
    ):
        op.drop_column("sama_phd_supervisors", col)
