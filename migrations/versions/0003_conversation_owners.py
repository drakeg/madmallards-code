"""Associate saved conversations with a user without deleting legacy data.

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "coding_sessions",
        sa.Column(
            "owner_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_coding_sessions_owner_id", "coding_sessions", ["owner_id"])
    connection = op.get_bind()
    owner = connection.execute(
        sa.text("SELECT id FROM users WHERE is_admin = 1 ORDER BY created_at, id LIMIT 1")
    ).scalar_one_or_none()
    if owner is not None:
        connection.execute(
            sa.text("UPDATE coding_sessions SET owner_id = :owner WHERE owner_id IS NULL"),
            {"owner": owner},
        )


def downgrade():
    op.drop_index("ix_coding_sessions_owner_id", table_name="coding_sessions")
    op.drop_column("coding_sessions", "owner_id")
