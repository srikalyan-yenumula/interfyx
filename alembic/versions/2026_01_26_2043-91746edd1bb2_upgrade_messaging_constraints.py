"""upgrade_messaging_constraints

Revision ID: 91746edd1bb2
Revises: 46cb403d9b2e
Create Date: 2026-01-26 20:43:29.557729

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '91746edd1bb2'
down_revision: Union[str, Sequence[str], None] = '46cb403d9b2e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # ChatRequest constraints
    op.create_unique_constraint('uq_chat_requests_sender_receiver', 'chat_requests', ['sender_id', 'receiver_id'])
    
    # BlockedUser constraints
    op.create_unique_constraint('uq_blocked_users_blocker_blocked', 'blocked_users', ['blocker_id', 'blocked_id'])
    
    # Index for rate limiting: (sender_id, created_at DESC)
    # Note: sqlite might ignore DESC but uses the index. Postgres supports it.
    op.create_index('idx_messages_sender_created', 'messages', ['sender_id', sa.text('created_at DESC')])
    
    # Optional: Postgres functional index
    bind = op.get_bind()
    if bind.engine.name == 'postgresql':
         op.create_index(
            'idx_chat_requests_canonical', 
            'chat_requests', 
            [sa.text('LEAST(sender_id, receiver_id)'), sa.text('GREATEST(sender_id, receiver_id)')], 
            unique=True
        )


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    if bind.engine.name == 'postgresql':
        op.drop_index('idx_chat_requests_canonical', table_name='chat_requests')
        
    op.drop_index('idx_messages_sender_created', table_name='messages')
    op.drop_constraint('uq_blocked_users_blocker_blocked', 'blocked_users', type_='unique')
    op.drop_constraint('uq_chat_requests_sender_receiver', 'chat_requests', type_='unique')
