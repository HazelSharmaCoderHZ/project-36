"""add follow request state and local test directory marker

Revision ID: 9c31d8e64a21
Revises: f27b86fdd538
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa


revision = "9c31d8e64a21"
down_revision = "f27b86fdd538"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing relationships represented established follows; preserve access.
    op.add_column(
        "follows",
        sa.Column("state", sa.String(length=12), nullable=False, server_default="accepted"),
    )
    op.create_index("ix_follows_state", "follows", ["state"], unique=False)
    op.add_column(
        "users",
        sa.Column("is_test_account", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("users", "is_test_account")
    op.drop_index("ix_follows_state", table_name="follows")
    op.drop_column("follows", "state")
