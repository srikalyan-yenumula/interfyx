"""add_roll_number_to_users

Revision ID: 5808373da154
Revises: d2e86d660fac
Create Date: 2026-01-31 17:56:46.823073

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5808373da154'
down_revision: Union[str, Sequence[str], None] = 'd2e86d660fac'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('users', sa.Column('roll_number', sa.String(length=50), nullable=True))
    op.create_unique_constraint('uq_users_roll_number', 'users', ['roll_number'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('uq_users_roll_number', 'users', type_='unique')
    op.drop_column('users', 'roll_number')
