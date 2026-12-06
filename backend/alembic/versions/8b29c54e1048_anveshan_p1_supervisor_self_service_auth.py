"""anveshan p1 supervisor self service user linkage and role

Revision ID: 8b29c54e1048
Revises: 8b29c54e1047
Create Date: 2026-12-05 15:35:00.000000

"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "8b29c54e1048"
down_revision: Union[str, Sequence[str], None] = "8b29c54e1047"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add nullable unique user_id FK on sama_phd_supervisors and seed dedicated supervisor role."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    sup_cols = {c["name"] for c in inspector.get_columns("sama_phd_supervisors")}
    if "user_id" not in sup_cols:
        op.add_column(
            "sama_phd_supervisors",
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        )

    sup_fks = {fk.get("name") for fk in inspector.get_foreign_keys("sama_phd_supervisors")}
    if "fk_sama_phd_sup_user_id" not in sup_fks:
        op.create_foreign_key(
            "fk_sama_phd_sup_user_id",
            "sama_phd_supervisors",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    sup_indexes = {ix.get("name") for ix in inspector.get_indexes("sama_phd_supervisors")}
    if "uq_sama_phd_sup_user_id" not in sup_indexes:
        op.create_index(
            "uq_sama_phd_sup_user_id",
            "sama_phd_supervisors",
            ["user_id"],
            unique=True,
            postgresql_where=sa.text("user_id IS NOT NULL"),
        )

    # Seed dedicated 'supervisor' role idempotently without modifying existing roles or User constraints
    tables = set(inspector.get_table_names())
    if "roles" in tables:
        role_id = str(uuid.uuid4())
        op.execute(
            sa.text(
                """
                INSERT INTO roles (id, name, description, is_system)
                SELECT CAST(:role_id AS uuid), 'supervisor',
                       'ANVESHAN Ph.D. Supervisor / Faculty Researcher accessing self-service research profile',
                       true
                WHERE NOT EXISTS (
                    SELECT 1 FROM roles WHERE lower(name) = 'supervisor'
                )
                """
            ).bindparams(role_id=role_id)
        )


def downgrade() -> None:
    """Safely remove supervisor user_id linkage without modifying users or supervisor records."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    sup_indexes = {ix.get("name") for ix in inspector.get_indexes("sama_phd_supervisors")}
    if "uq_sama_phd_sup_user_id" in sup_indexes:
        op.drop_index("uq_sama_phd_sup_user_id", table_name="sama_phd_supervisors")

    sup_fks = {fk.get("name") for fk in inspector.get_foreign_keys("sama_phd_supervisors")}
    if "fk_sama_phd_sup_user_id" in sup_fks:
        op.drop_constraint("fk_sama_phd_sup_user_id", "sama_phd_supervisors", type_="foreignkey")

    sup_cols = {c["name"] for c in inspector.get_columns("sama_phd_supervisors")}
    if "user_id" in sup_cols:
        op.drop_column("sama_phd_supervisors", "user_id")
