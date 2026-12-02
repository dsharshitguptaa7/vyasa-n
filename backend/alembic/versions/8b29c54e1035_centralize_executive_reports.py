"""centralize_executive_reports

Revision ID: 8b29c54e1035
Revises: 8b29c54e1034
Create Date: 2026-12-02 12:35:00.000000+00:00

Safely evolves `nivaran_executive_reports` into centralized multi-pillar
`vyasa_executive_reports` without dropping data, losing storage keys, or
creating duplicate report history tables.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1035"
down_revision: Union[str, None] = "8b29c54e1034"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "vyasa_executive_reports" in tables:
        return

    if "nivaran_executive_reports" in tables:
        # 1. Preserve existing data & storage references by renaming in-place
        op.rename_table("nivaran_executive_reports", "vyasa_executive_reports")

        # Drop old NIVARAN-named indexes cleanly if present
        existing_indexes = {idx["name"] for idx in insp.get_indexes("vyasa_executive_reports")}
        for old_idx in (
            "ix_nivaran_exec_rpt_section",
            "ix_nivaran_exec_rpt_type_status",
            "ix_nivaran_executive_reports_created_at",
            "ix_nivaran_executive_reports_generated_by_user_id",
            "ix_nivaran_executive_reports_report_code",
        ):
            if old_idx in existing_indexes:
                op.drop_index(old_idx, table_name="vyasa_executive_reports")

        # 2. Convert rigid PostgreSQL enum columns -> extensible VARCHAR(64)
        #    and section_id UUID -> VARCHAR(128) for cross-pillar section keys
        op.alter_column(
            "vyasa_executive_reports",
            "report_type",
            existing_type=sa.Enum("OVERALL", "SECTION", name="executive_report_type"),
            type_=sa.String(length=64),
            postgresql_using="report_type::text",
            existing_nullable=False,
        )
        op.alter_column(
            "vyasa_executive_reports",
            "section_type",
            existing_type=sa.Enum(
                "SUBJECT_CLUSTER",
                "GRIEVANCE_CLUSTER",
                "CATEGORY",
                name="executive_report_section_type",
            ),
            type_=sa.String(length=64),
            postgresql_using="section_type::text",
            existing_nullable=True,
        )
        op.alter_column(
            "vyasa_executive_reports",
            "section_id",
            existing_type=postgresql.UUID(as_uuid=True),
            type_=sa.String(length=128),
            postgresql_using="section_id::text",
            existing_nullable=True,
        )

        # Drop superseded rigid enum types (executive_report_status remains active)
        postgresql.ENUM(name="executive_report_type").drop(bind, checkfirst=True)
        postgresql.ENUM(name="executive_report_section_type").drop(bind, checkfirst=True)

        # 3. Add centralized multi-pillar columns with safe defaults
        op.add_column(
            "vyasa_executive_reports",
            sa.Column(
                "scope_type",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'PILLAR'"),
            ),
        )
        op.add_column(
            "vyasa_executive_reports",
            sa.Column("pillar_key", sa.String(length=64), nullable=True),
        )
        op.add_column(
            "vyasa_executive_reports",
            sa.Column("pillar_name_snapshot", sa.String(length=150), nullable=True),
        )
        op.add_column(
            "vyasa_executive_reports",
            sa.Column(
                "filters_snapshot",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'{}'::jsonb"),
            ),
        )

        # 4. Backfill existing NIVARAN records accurately
        op.execute(
            sa.text(
                """
                UPDATE vyasa_executive_reports
                SET
                    pillar_key = 'atharva_veda_nivaran',
                    pillar_name_snapshot = 'Atharva Veda — NIVARAN',
                    scope_type = CASE
                        WHEN report_type = 'SECTION' THEN 'SECTION'
                        ELSE 'PILLAR'
                    END
                WHERE pillar_key IS NULL
                """
            )
        )

        # 5. Create centralized indexes
        op.create_index(
            op.f("ix_vyasa_executive_reports_report_code"),
            "vyasa_executive_reports",
            ["report_code"],
            unique=True,
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_pillar_key"),
            "vyasa_executive_reports",
            ["pillar_key"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_generated_by_user_id"),
            "vyasa_executive_reports",
            ["generated_by_user_id"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_created_at"),
            "vyasa_executive_reports",
            ["created_at"],
            unique=False,
        )
        op.create_index(
            "ix_vyasa_exec_rpt_pillar_status",
            "vyasa_executive_reports",
            ["pillar_key", "status", "created_at"],
            unique=False,
        )
        op.create_index(
            "ix_vyasa_exec_rpt_scope_type",
            "vyasa_executive_reports",
            ["scope_type", "report_type", "created_at"],
            unique=False,
        )
        op.create_index(
            "ix_vyasa_exec_rpt_section",
            "vyasa_executive_reports",
            ["pillar_key", "section_type", "section_id"],
            unique=False,
        )
    else:
        # Fresh bootstrap fallback if 8b29c54e1034 table was never present
        report_status_enum = postgresql.ENUM(
            "GENERATING",
            "COMPLETED",
            "FAILED",
            name="executive_report_status",
            create_type=False,
        )
        report_status_enum.create(bind, checkfirst=True)
        op.create_table(
            "vyasa_executive_reports",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("report_code", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column(
                "scope_type",
                sa.String(length=32),
                nullable=False,
                server_default=sa.text("'PILLAR'"),
            ),
            sa.Column("pillar_key", sa.String(length=64), nullable=True),
            sa.Column("pillar_name_snapshot", sa.String(length=150), nullable=True),
            sa.Column("report_type", sa.String(length=64), nullable=False),
            sa.Column("section_type", sa.String(length=64), nullable=True),
            sa.Column("section_id", sa.String(length=128), nullable=True),
            sa.Column("section_name_snapshot", sa.String(length=200), nullable=True),
            sa.Column("period_preset", sa.String(length=32), nullable=True),
            sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
            sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "filters_snapshot",
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=False,
                server_default=sa.text("'{}'::jsonb"),
            ),
            sa.Column("selected_components", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column("generated_by_user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("generated_by_authority_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("generated_by_name_snapshot", sa.String(length=150), nullable=False),
            sa.Column("status", report_status_enum, nullable=False),
            sa.Column("error_details", sa.Text(), nullable=True),
            sa.Column("storage_key", sa.String(length=1000), nullable=True),
            sa.Column("file_name", sa.String(length=255), nullable=True),
            sa.Column("file_size_bytes", sa.Integer(), nullable=True),
            sa.Column("content_hash", sa.String(length=64), nullable=True),
            sa.Column("page_count", sa.Integer(), nullable=True),
            sa.Column("summary_metrics_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["generated_by_user_id"], ["users.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(
                ["generated_by_authority_id"], ["nivaran_authorities.id"], ondelete="RESTRICT"
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_report_code"),
            "vyasa_executive_reports",
            ["report_code"],
            unique=True,
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_pillar_key"),
            "vyasa_executive_reports",
            ["pillar_key"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_generated_by_user_id"),
            "vyasa_executive_reports",
            ["generated_by_user_id"],
            unique=False,
        )
        op.create_index(
            op.f("ix_vyasa_executive_reports_created_at"),
            "vyasa_executive_reports",
            ["created_at"],
            unique=False,
        )
        op.create_index(
            "ix_vyasa_exec_rpt_pillar_status",
            "vyasa_executive_reports",
            ["pillar_key", "status", "created_at"],
            unique=False,
        )
        op.create_index(
            "ix_vyasa_exec_rpt_scope_type",
            "vyasa_executive_reports",
            ["scope_type", "report_type", "created_at"],
            unique=False,
        )
        op.create_index(
            "ix_vyasa_exec_rpt_section",
            "vyasa_executive_reports",
            ["pillar_key", "section_type", "section_id"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())
    if "vyasa_executive_reports" not in tables:
        return

    # Remove non-NIVARAN rows only when explicitly downgrading back to NIVARAN-only table
    op.execute(
        sa.text(
            "DELETE FROM vyasa_executive_reports WHERE pillar_key IS DISTINCT FROM 'atharva_veda_nivaran'"
        )
    )

    for idx_name in (
        "ix_vyasa_exec_rpt_section",
        "ix_vyasa_exec_rpt_scope_type",
        "ix_vyasa_exec_rpt_pillar_status",
        op.f("ix_vyasa_executive_reports_created_at"),
        op.f("ix_vyasa_executive_reports_generated_by_user_id"),
        op.f("ix_vyasa_executive_reports_pillar_key"),
        op.f("ix_vyasa_executive_reports_report_code"),
    ):
        op.drop_index(idx_name, table_name="vyasa_executive_reports")

    op.drop_column("vyasa_executive_reports", "filters_snapshot")
    op.drop_column("vyasa_executive_reports", "pillar_name_snapshot")
    op.drop_column("vyasa_executive_reports", "pillar_key")
    op.drop_column("vyasa_executive_reports", "scope_type")

    report_type_enum = postgresql.ENUM("OVERALL", "SECTION", name="executive_report_type", create_type=False)
    section_type_enum = postgresql.ENUM(
        "SUBJECT_CLUSTER",
        "GRIEVANCE_CLUSTER",
        "CATEGORY",
        name="executive_report_section_type",
        create_type=False,
    )
    report_type_enum.create(bind, checkfirst=True)
    section_type_enum.create(bind, checkfirst=True)

    op.alter_column(
        "vyasa_executive_reports",
        "report_type",
        type_=report_type_enum,
        postgresql_using="CASE WHEN report_type IN ('OVERALL','SECTION') THEN report_type::executive_report_type ELSE 'OVERALL'::executive_report_type END",
        existing_nullable=False,
    )
    op.alter_column(
        "vyasa_executive_reports",
        "section_type",
        type_=section_type_enum,
        postgresql_using="CASE WHEN section_type IN ('SUBJECT_CLUSTER','GRIEVANCE_CLUSTER','CATEGORY') THEN section_type::executive_report_section_type ELSE NULL END",
        existing_nullable=True,
    )
    op.alter_column(
        "vyasa_executive_reports",
        "section_id",
        type_=postgresql.UUID(as_uuid=True),
        postgresql_using="NULLIF(section_id, '')::uuid",
        existing_nullable=True,
    )

    op.rename_table("vyasa_executive_reports", "nivaran_executive_reports")
    op.create_index(
        op.f("ix_nivaran_executive_reports_report_code"),
        "nivaran_executive_reports",
        ["report_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_nivaran_executive_reports_generated_by_user_id"),
        "nivaran_executive_reports",
        ["generated_by_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_nivaran_executive_reports_created_at"),
        "nivaran_executive_reports",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_nivaran_exec_rpt_type_status",
        "nivaran_executive_reports",
        ["report_type", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_nivaran_exec_rpt_section",
        "nivaran_executive_reports",
        ["section_type", "section_id"],
        unique=False,
    )
