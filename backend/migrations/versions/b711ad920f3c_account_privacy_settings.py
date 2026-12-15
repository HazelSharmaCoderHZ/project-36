"""add opt-in local discoverability and comment permission settings

Revision ID: b711ad920f3c
Revises: 9c31d8e64a21
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "b711ad920f3c"
down_revision = "9c31d8e64a21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_discoverable", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("comment_permission", sa.String(length=12), nullable=False, server_default="followers"))


def downgrade() -> None:
    op.drop_column("users", "comment_permission")
    op.drop_column("users", "is_discoverable")
