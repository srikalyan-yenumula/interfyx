"""create_colleges_tables

Revision ID: 8f2b9e7a6c1d
Revises: 1b2c3d4e5f6a
Create Date: 2026-02-03 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op, context
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '8f2b9e7a6c1d'
down_revision: Union[str, Sequence[str], None] = '1b2c3d4e5f6a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'collegerequeststatus') THEN "
        "CREATE TYPE collegerequeststatus AS ENUM ('PENDING', 'APPROVED', 'REJECTED'); "
        "END IF; "
        "END $$;"
    )
    if context.is_offline_mode():
        op.create_table(
            'colleges',
            sa.Column('id', sa.UUID(), nullable=False),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('city', sa.String(length=100), nullable=True),
            sa.Column('state', sa.String(length=100), nullable=True),
            sa.Column('website', sa.String(length=255), nullable=True),
            sa.Column('is_verified', sa.Boolean(), nullable=False, server_default=sa.text('false')),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_colleges_name'), 'colleges', ['name'], unique=True)

        op.create_table(
            'college_requests',
            sa.Column('id', sa.UUID(), nullable=False),
            sa.Column('requested_name', sa.String(length=255), nullable=False),
            sa.Column('requested_by_user_id', sa.UUID(), nullable=False),
            sa.Column('status', postgresql.ENUM('PENDING', 'APPROVED', 'REJECTED', name='collegerequeststatus', create_type=False), nullable=False, server_default=sa.text("'PENDING'")),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(['requested_by_user_id'], ['users.id']),
            sa.PrimaryKeyConstraint('id')
        )

        op.add_column('users', sa.Column('college_id', sa.UUID(), nullable=True))
        op.create_foreign_key('fk_users_college_id', 'users', 'colleges', ['college_id'], ['id'])
        op.create_index(op.f('ix_users_college_id'), 'users', ['college_id'], unique=False)
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table('colleges'):
        op.create_table(
            'colleges',
            sa.Column('id', sa.UUID(), nullable=False),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('city', sa.String(length=100), nullable=True),
            sa.Column('state', sa.String(length=100), nullable=True),
            sa.Column('website', sa.String(length=255), nullable=True),
            sa.Column('is_verified', sa.Boolean(), nullable=False, server_default=sa.text('false')),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )

    if inspector.has_table('colleges'):
        existing_indexes = {idx["name"] for idx in inspector.get_indexes('colleges')}
        colleges_index = op.f('ix_colleges_name')
        if colleges_index not in existing_indexes:
            op.create_index(colleges_index, 'colleges', ['name'], unique=True)

    if not inspector.has_table('college_requests'):
        op.create_table(
            'college_requests',
            sa.Column('id', sa.UUID(), nullable=False),
            sa.Column('requested_name', sa.String(length=255), nullable=False),
            sa.Column('requested_by_user_id', sa.UUID(), nullable=False),
            sa.Column('status', postgresql.ENUM('PENDING', 'APPROVED', 'REJECTED', name='collegerequeststatus', create_type=False), nullable=False, server_default=sa.text("'PENDING'")),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(['requested_by_user_id'], ['users.id']),
            sa.PrimaryKeyConstraint('id')
        )

    user_columns = {col["name"] for col in inspector.get_columns("users")}
    if "college_id" not in user_columns:
        op.add_column('users', sa.Column('college_id', sa.UUID(), nullable=True))

    user_indexes = {idx["name"] for idx in inspector.get_indexes("users")}
    users_college_index = op.f('ix_users_college_id')
    if users_college_index not in user_indexes:
        op.create_index(users_college_index, 'users', ['college_id'], unique=False)

    user_fks = {fk["name"] for fk in inspector.get_foreign_keys("users")}
    if "fk_users_college_id" not in user_fks:
        op.create_foreign_key('fk_users_college_id', 'users', 'colleges', ['college_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_users_college_id'), table_name='users')
    op.drop_constraint('fk_users_college_id', 'users', type_='foreignkey')
    op.drop_column('users', 'college_id')

    op.drop_table('college_requests')
    op.drop_index(op.f('ix_colleges_name'), table_name='colleges')
    op.drop_table('colleges')
    op.execute("DROP TYPE IF EXISTS collegerequeststatus")
