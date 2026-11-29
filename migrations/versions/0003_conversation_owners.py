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
    # Batch mode recreates the table on SQLite and alters it on MariaDB.
    with op.batch_alter_table("coding_sessions") as batch:
        batch.add_column(sa.Column("owner_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_coding_sessions_owner_id_users", "users", ["owner_id"], ["id"],
            ondelete="SET NULL",
        )
        batch.create_index("ix_coding_sessions_owner_id", ["owner_id"])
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
    with op.batch_alter_table("coding_sessions") as batch:
        batch.drop_index("ix_coding_sessions_owner_id")
        batch.drop_constraint("fk_coding_sessions_owner_id_users", type_="foreignkey")
        batch.drop_column("owner_id")
