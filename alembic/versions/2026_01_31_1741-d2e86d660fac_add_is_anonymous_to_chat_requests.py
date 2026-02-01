"""add_is_anonymous_to_chat_requests

Revision ID: d2e86d660fac
Revises: 2b8ca0ddf0e8
Create Date: 2026-01-31 17:41:55.483257

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd2e86d660fac'
down_revision: Union[str, Sequence[str], None] = '2b8ca0ddf0e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('chat_requests', sa.Column('is_anonymous', sa.Boolean(), server_default='false', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('chat_requests', 'is_anonymous')
