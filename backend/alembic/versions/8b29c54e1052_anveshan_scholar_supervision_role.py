"""Add supervision_role and role-aware partial unique indexes on anveshan_scholar_supervisions.

Revision ID: 8b29c54e1052
Revises: 8b29c54e1051
Create Date: 2026-12-06 07:50:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "8b29c54e1052"
down_revision = "8b29c54e1051"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "anveshan_scholar_supervisions",
        sa.Column(
            "supervision_role",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'SUPERVISOR'"),
        ),
    )
    op.create_index(
        "ix_anveshan_scholar_supervisions_supervision_role",
        "anveshan_scholar_supervisions",
        ["supervision_role"],
        unique=False,
    )
    op.create_check_constraint(
        "ck_anv_supv_role_valid",
        "anveshan_scholar_supervisions",
        "supervision_role IN ('SUPERVISOR', 'CO_SUPERVISOR')",
    )

    # Replace single-active-row indexes with role-aware & primary-supervisor uniqueness indexes
    op.drop_index("uq_anv_supv_one_current_applicant", table_name="anveshan_scholar_supervisions")
    op.drop_index("uq_anv_supv_one_current_candidate", table_name="anveshan_scholar_supervisions")

    op.create_index(
        "uq_anv_supv_active_sup_app_role",
        "anveshan_scholar_supervisions",
        ["supervisor_id", "applicant_profile_id", "supervision_role"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE AND applicant_profile_id IS NOT NULL"),
    )
    op.create_index(
        "uq_anv_supv_active_sup_cand_role",
        "anveshan_scholar_supervisions",
        ["supervisor_id", "phd_candidate_id", "supervision_role"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE AND phd_candidate_id IS NOT NULL"),
    )
    op.create_index(
        "uq_anv_supv_one_current_primary_app",
        "anveshan_scholar_supervisions",
        ["applicant_profile_id"],
        unique=True,
        postgresql_where=sa.text(
            "is_current IS TRUE AND applicant_profile_id IS NOT NULL AND supervision_role = 'SUPERVISOR'"
        ),
    )
    op.create_index(
        "uq_anv_supv_one_current_primary_cand",
        "anveshan_scholar_supervisions",
        ["phd_candidate_id"],
        unique=True,
        postgresql_where=sa.text(
            "is_current IS TRUE AND phd_candidate_id IS NOT NULL AND supervision_role = 'SUPERVISOR'"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_anv_supv_one_current_primary_cand", table_name="anveshan_scholar_supervisions")
    op.drop_index("uq_anv_supv_one_current_primary_app", table_name="anveshan_scholar_supervisions")
    op.drop_index("uq_anv_supv_active_sup_cand_role", table_name="anveshan_scholar_supervisions")
    op.drop_index("uq_anv_supv_active_sup_app_role", table_name="anveshan_scholar_supervisions")

    op.create_index(
        "uq_anv_supv_one_current_candidate",
        "anveshan_scholar_supervisions",
        ["phd_candidate_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE AND phd_candidate_id IS NOT NULL"),
    )
    op.create_index(
        "uq_anv_supv_one_current_applicant",
        "anveshan_scholar_supervisions",
        ["applicant_profile_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE AND applicant_profile_id IS NOT NULL"),
    )

    op.drop_constraint("ck_anv_supv_role_valid", "anveshan_scholar_supervisions", type_="check")
    op.drop_index(
        "ix_anveshan_scholar_supervisions_supervision_role",
        table_name="anveshan_scholar_supervisions",
    )
    op.drop_column("anveshan_scholar_supervisions", "supervision_role")
