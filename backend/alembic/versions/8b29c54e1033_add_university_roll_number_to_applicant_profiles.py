"""add_university_roll_number_to_applicant_profiles

Revision ID: 8b29c54e1033
Revises: 8b29c54e1032
Create Date: 2026-11-28 16:25:00.000000+00:00

Mandatory Applicant Details Schema Alignment:
1. Adds university_roll_number column to applicant_profiles table (nullable for historical backward compatibility).
2. Adds index on university_roll_number for quick lookup.
3. Preserves all existing applicant profiles and grievance records without modification.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b29c54e1033'
down_revision: Union[str, None] = '8b29c54e1032'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    columns = [c['name'] for c in insp.get_columns('applicant_profiles')]
    if 'university_roll_number' not in columns:
        op.add_column(
            'applicant_profiles',
            sa.Column('university_roll_number', sa.String(length=100), nullable=True)
        )
        op.create_index(
            op.f('ix_applicant_profiles_university_roll_number'),
            'applicant_profiles',
            ['university_roll_number'],
            unique=False
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    columns = [c['name'] for c in insp.get_columns('applicant_profiles')]
    if 'university_roll_number' in columns:
        op.drop_index(op.f('ix_applicant_profiles_university_roll_number'), table_name='applicant_profiles')
        op.drop_column('applicant_profiles', 'university_roll_number')
