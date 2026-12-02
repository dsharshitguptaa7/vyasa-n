"""add_nivaran_executive_reports

Revision ID: 8b29c54e1034
Revises: 8b29c54e1033
Create Date: 2026-12-02 09:20:00.000000+00:00

Adds persistent storage metadata table `nivaran_executive_reports` for
VYASA Dean Executive Report Generator (Overall Ecosystem & Individual Section PDFs).
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b29c54e1034"
down_revision: Union[str, None] = "8b29c54e1033"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if "nivaran_executive_reports" not in insp.get_table_names():
        report_type_enum = postgresql.ENUM(
            "OVERALL",
            "SECTION",
            name="executive_report_type",
            create_type=False,
        )
        section_type_enum = postgresql.ENUM(
            "SUBJECT_CLUSTER",
            "GRIEVANCE_CLUSTER",
            "CATEGORY",
            name="executive_report_section_type",
            create_type=False,
        )
        report_status_enum = postgresql.ENUM(
            "GENERATING",
            "COMPLETED",
            "FAILED",
            name="executive_report_status",
            create_type=False,
        )

        report_type_enum.create(bind, checkfirst=True)
        section_type_enum.create(bind, checkfirst=True)
        report_status_enum.create(bind, checkfirst=True)

        op.create_table(
            "nivaran_executive_reports",
            sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("report_code", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("report_type", report_type_enum, nullable=False),
            sa.Column("section_type", section_type_enum, nullable=True),
            sa.Column("section_id", postgresql.UUID(as_uuid=True), nullable=True),
            sa.Column("section_name_snapshot", sa.String(length=200), nullable=True),
            sa.Column("period_preset", sa.String(length=32), nullable=True),
            sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
            sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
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


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if "nivaran_executive_reports" in insp.get_table_names():
        op.drop_index("ix_nivaran_exec_rpt_section", table_name="nivaran_executive_reports")
        op.drop_index("ix_nivaran_exec_rpt_type_status", table_name="nivaran_executive_reports")
        op.drop_index(op.f("ix_nivaran_executive_reports_created_at"), table_name="nivaran_executive_reports")
        op.drop_index(
            op.f("ix_nivaran_executive_reports_generated_by_user_id"),
            table_name="nivaran_executive_reports",
        )
        op.drop_index(op.f("ix_nivaran_executive_reports_report_code"), table_name="nivaran_executive_reports")
        op.drop_table("nivaran_executive_reports")

        postgresql.ENUM(name="executive_report_status").drop(bind, checkfirst=True)
        postgresql.ENUM(name="executive_report_section_type").drop(bind, checkfirst=True)
        postgresql.ENUM(name="executive_report_type").drop(bind, checkfirst=True)
