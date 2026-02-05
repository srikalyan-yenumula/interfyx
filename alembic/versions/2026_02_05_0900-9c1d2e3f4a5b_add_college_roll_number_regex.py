"""add_college_roll_number_regex

Revision ID: 9c1d2e3f4a5b
Revises: 8f2b9e7a6c1d
Create Date: 2026-02-05 09:00:00.000000

"""
from typing import Sequence, Union

from alembic import op, context
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9c1d2e3f4a5b'
down_revision: Union[str, Sequence[str], None] = '8f2b9e7a6c1d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    if context.is_offline_mode():
        op.add_column('colleges', sa.Column('roll_number_regex', sa.String(length=255), nullable=True))
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("colleges")}
    if "roll_number_regex" not in columns:
        op.add_column('colleges', sa.Column('roll_number_regex', sa.String(length=255), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('colleges', 'roll_number_regex')
