"""replace discoverability with private visibility and add notifications

Revision ID: c42ef8610a97
Revises: b711ad920f3c
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "c42ef8610a97"
down_revision = "b711ad920f3c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_private", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.drop_column("users", "is_discoverable")
    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recipient_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("event_key", sa.String(length=100), nullable=False, unique=True),
        sa.Column("post_id", sa.Integer(), sa.ForeignKey("posts.id", ondelete="CASCADE")),
        sa.Column("comment_id", sa.Integer(), sa.ForeignKey("comments.id", ondelete="CASCADE")),
        sa.Column("like_id", sa.Integer(), sa.ForeignKey("likes.id", ondelete="CASCADE")),
        sa.Column("follow_id", sa.Integer(), sa.ForeignKey("follows.id", ondelete="CASCADE")),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("recipient_id != actor_id", name="ck_notifications_not_self"),
    )
    op.create_index("ix_notifications_recipient_created", "notifications", ["recipient_id", "created_at"])
    op.create_index("ix_notifications_recipient_read", "notifications", ["recipient_id", "is_read"])


def downgrade() -> None:
    op.drop_index("ix_notifications_recipient_read", table_name="notifications")
    op.drop_index("ix_notifications_recipient_created", table_name="notifications")
    op.drop_table("notifications")
    op.drop_column("users", "is_private")
    op.add_column("users", sa.Column("is_discoverable", sa.Boolean(), nullable=False, server_default=sa.false()))
