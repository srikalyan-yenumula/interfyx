"""add_round_name_and_types

Revision ID: 1b2c3d4e5f6a
Revises: 5191dc47c1fb
Create Date: 2026-02-03 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1b2c3d4e5f6a'
down_revision: Union[str, Sequence[str], None] = '5191dc47c1fb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Add new enum values for roundtype (PostgreSQL)
    op.execute("ALTER TYPE roundtype ADD VALUE IF NOT EXISTS 'SCREENING'")
    op.execute("ALTER TYPE roundtype ADD VALUE IF NOT EXISTS 'MANAGER'")

    # Add optional round name for 'other' type
    op.add_column('experience_rounds', sa.Column('round_name', sa.String(length=100), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('experience_rounds', 'round_name')
    # NOTE: PostgreSQL enums are not easily reversible; values remain.
