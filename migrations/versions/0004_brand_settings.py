"""Database-backed single-installation white-label brand settings.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import MEDIUMBLOB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "brand_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_name", sa.String(100), nullable=False),
        sa.Column("company_name", sa.String(100), nullable=False),
        sa.Column("tagline", sa.String(200), nullable=False),
        sa.Column("primary_color", sa.String(7), nullable=False),
        sa.Column("accent_color", sa.String(7), nullable=False),
        sa.Column("logo_bytes", sa.LargeBinary().with_variant(MEDIUMBLOB, "mysql"), nullable=True),
        sa.Column("logo_mime", sa.String(32), nullable=True),
    )


def downgrade():
    op.drop_table("brand_settings")
