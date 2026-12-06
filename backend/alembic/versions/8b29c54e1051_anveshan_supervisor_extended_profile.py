"""anveshan supervisor extended academic and research profile tables

Revision ID: 8b29c54e1051
Revises: 8b29c54e1050
Create Date: 2026-12-06 04:28:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "8b29c54e1051"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1050"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _timestamps() -> list:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _sup_fk() -> sa.Column:
    return sa.Column(
        "supervisor_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("sama_phd_supervisors.id", ondelete="CASCADE"),
        nullable=False,
    )


def upgrade() -> None:
    """Create normalized tables for extended Supervisor academic & research profile."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "anveshan_supervisor_profile_details" not in tables:
        op.create_table(
            "anveshan_supervisor_profile_details",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("primary_research_area", sa.String(length=255), nullable=True),
            sa.Column("research_areas_list", postgresql.JSONB(), nullable=True),
            sa.Column("research_keywords_list", postgresql.JSONB(), nullable=True),
            sa.Column("orcid", sa.String(length=64), nullable=True),
            sa.Column("scopus_author_id_link", sa.String(length=64), nullable=True),
            sa.Column("wos_researcher_id", sa.String(length=64), nullable=True),
            sa.Column("google_scholar_url", sa.String(length=500), nullable=True),
            sa.Column("professional_recognitions", sa.Text(), nullable=True),
            sa.Column("is_identifiers_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("is_projects_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_ip_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_awards_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_historical_scholars_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            *_timestamps(),
            sa.UniqueConstraint("supervisor_id", name="uq_anv_sup_prof_detail_sup_id"),
        )

    if "anveshan_supervisor_publications" not in tables:
        op.create_table(
            "anveshan_supervisor_publications",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("publication_type", sa.String(length=32), nullable=False),
            sa.Column("title", sa.Text(), nullable=False),
            sa.Column("authors", sa.Text(), nullable=False),
            sa.Column("venue_name", sa.String(length=500), nullable=False),
            sa.Column("publisher", sa.String(length=255), nullable=True),
            sa.Column("publication_year", sa.Integer(), nullable=False),
            sa.Column("volume", sa.String(length=64), nullable=True),
            sa.Column("issue", sa.String(length=64), nullable=True),
            sa.Column("page_numbers", sa.String(length=64), nullable=True),
            sa.Column("doi", sa.String(length=255), nullable=True),
            sa.Column("indexing", sa.String(length=32), nullable=False, server_default="OTHER"),
            sa.Column("issn_isbn", sa.String(length=64), nullable=True),
            sa.Column("publication_url", sa.String(length=500), nullable=True),
            *_timestamps(),
            sa.CheckConstraint(
                "publication_type IN ('JOURNAL', 'BOOK', 'BOOK_CHAPTER', 'CONFERENCE_PAPER')",
                name="ck_anv_sup_pub_type",
            ),
            sa.CheckConstraint(
                "indexing IN ('SCOPUS', 'WEB_OF_SCIENCE', 'UGC_CARE', 'OTHER')",
                name="ck_anv_sup_pub_indexing",
            ),
        )
        op.create_index("ix_anv_sup_pub_supervisor", "anveshan_supervisor_publications", ["supervisor_id"])
        op.create_index("ix_anv_sup_pub_year", "anveshan_supervisor_publications", ["publication_year"])

    if "anveshan_supervisor_projects" not in tables:
        op.create_table(
            "anveshan_supervisor_projects",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("title", sa.String(length=500), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False),
            sa.Column("funding_agency", sa.String(length=255), nullable=False),
            sa.Column("sanctioned_amount", sa.Numeric(14, 2), nullable=True),
            sa.Column("currency", sa.String(length=10), nullable=False, server_default="INR"),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("end_date", sa.Date(), nullable=True),
            sa.Column("duration", sa.String(length=120), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="ONGOING"),
            sa.Column("description", sa.Text(), nullable=True),
            *_timestamps(),
            sa.CheckConstraint(
                "role IN ('PRINCIPAL_INVESTIGATOR', 'CO_PI', 'COLLABORATOR')",
                name="ck_anv_sup_proj_role",
            ),
            sa.CheckConstraint("status IN ('ONGOING', 'COMPLETED')", name="ck_anv_sup_proj_status"),
        )
        op.create_index("ix_anv_sup_proj_supervisor", "anveshan_supervisor_projects", ["supervisor_id"])

    if "anveshan_supervisor_patents" not in tables:
        op.create_table(
            "anveshan_supervisor_patents",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("title", sa.String(length=500), nullable=False),
            sa.Column("patent_number", sa.String(length=120), nullable=True),
            sa.Column("inventors", sa.Text(), nullable=False),
            sa.Column("filing_date", sa.Date(), nullable=True),
            sa.Column("grant_date", sa.Date(), nullable=True),
            sa.Column("current_status", sa.String(length=64), nullable=False),
            sa.Column("country", sa.String(length=120), nullable=False, server_default="India"),
            *_timestamps(),
        )
        op.create_index("ix_anv_sup_patent_supervisor", "anveshan_supervisor_patents", ["supervisor_id"])

    if "anveshan_supervisor_copyrights" not in tables:
        op.create_table(
            "anveshan_supervisor_copyrights",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("title", sa.String(length=500), nullable=False),
            sa.Column("registration_number", sa.String(length=120), nullable=True),
            sa.Column("registration_date", sa.Date(), nullable=True),
            sa.Column("category", sa.String(length=120), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            *_timestamps(),
        )
        op.create_index("ix_anv_sup_copyright_supervisor", "anveshan_supervisor_copyrights", ["supervisor_id"])

    if "anveshan_supervisor_consultancies" not in tables:
        op.create_table(
            "anveshan_supervisor_consultancies",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("title", sa.String(length=500), nullable=False),
            sa.Column("organization", sa.String(length=255), nullable=False),
            sa.Column("supervisor_role", sa.String(length=120), nullable=False),
            sa.Column("amount", sa.Numeric(14, 2), nullable=True),
            sa.Column("currency", sa.String(length=10), nullable=False, server_default="INR"),
            sa.Column("duration", sa.String(length=120), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            *_timestamps(),
        )
        op.create_index("ix_anv_sup_consult_supervisor", "anveshan_supervisor_consultancies", ["supervisor_id"])

    if "anveshan_supervisor_historical_scholars" not in tables:
        op.create_table(
            "anveshan_supervisor_historical_scholars",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("scholar_name", sa.String(length=200), nullable=False),
            sa.Column("registration_number", sa.String(length=100), nullable=True),
            sa.Column("department", sa.String(length=200), nullable=True),
            sa.Column("research_topic", sa.Text(), nullable=True),
            sa.Column("supervision_role", sa.String(length=64), nullable=False, server_default="SUPERVISOR"),
            sa.Column("registration_date", sa.Date(), nullable=True),
            sa.Column("thesis_submission_date", sa.Date(), nullable=True),
            sa.Column("degree_award_date", sa.Date(), nullable=True),
            sa.Column("current_status", sa.String(length=32), nullable=False),
            *_timestamps(),
            sa.CheckConstraint(
                "current_status IN ('CURRENTLY_ENROLLED', 'THESIS_SUBMITTED', 'DEGREE_AWARDED')",
                name="ck_anv_sup_hist_sch_status",
            ),
        )
        op.create_index("ix_anv_sup_hist_sch_supervisor", "anveshan_supervisor_historical_scholars", ["supervisor_id"])

    if "anveshan_supervisor_awards" not in tables:
        op.create_table(
            "anveshan_supervisor_awards",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("award_name", sa.String(length=300), nullable=False),
            sa.Column("awarding_organization", sa.String(length=255), nullable=False),
            sa.Column("award_year", sa.Integer(), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            *_timestamps(),
        )
        op.create_index("ix_anv_sup_award_supervisor", "anveshan_supervisor_awards", ["supervisor_id"])

    if "anveshan_supervisor_fellowships" not in tables:
        op.create_table(
            "anveshan_supervisor_fellowships",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("fellowship_name", sa.String(length=300), nullable=False),
            sa.Column("funding_organization", sa.String(length=255), nullable=False),
            sa.Column("award_year", sa.Integer(), nullable=False),
            sa.Column("duration", sa.String(length=120), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            *_timestamps(),
        )
        op.create_index("ix_anv_sup_fellow_supervisor", "anveshan_supervisor_fellowships", ["supervisor_id"])

    if "anveshan_supervisor_memberships" not in tables:
        op.create_table(
            "anveshan_supervisor_memberships",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            _sup_fk(),
            sa.Column("organization", sa.String(length=255), nullable=False),
            sa.Column("membership_type", sa.String(length=120), nullable=False),
            sa.Column("membership_id", sa.String(length=120), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("expiry_date", sa.Date(), nullable=True),
            sa.Column("current_status", sa.String(length=32), nullable=False, default="ACTIVE"),
            *_timestamps(),
        )
        op.create_index("ix_anv_sup_member_supervisor", "anveshan_supervisor_memberships", ["supervisor_id"])


def downgrade() -> None:
    """Drop extended Supervisor academic & research profile tables."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    for name in (
        "anveshan_supervisor_memberships",
        "anveshan_supervisor_fellowships",
        "anveshan_supervisor_awards",
        "anveshan_supervisor_historical_scholars",
        "anveshan_supervisor_consultancies",
        "anveshan_supervisor_copyrights",
        "anveshan_supervisor_patents",
        "anveshan_supervisor_projects",
        "anveshan_supervisor_publications",
        "anveshan_supervisor_profile_details",
    ):
        if name in tables:
            op.drop_table(name)
