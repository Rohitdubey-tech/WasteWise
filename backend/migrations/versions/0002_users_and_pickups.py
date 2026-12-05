"""Users (roles) and recorded pickups.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(120), nullable=False, unique=True, index=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("password_hash", sa.String(100), nullable=False),
        sa.Column("truck_id", sa.Integer, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "collection_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("bin_id", sa.String(16), sa.ForeignKey("bins.bin_id"), nullable=False, index=True),
        sa.Column("date", sa.Date, nullable=False, index=True),
        sa.Column("truck_id", sa.Integer, nullable=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("collected_at", sa.DateTime, nullable=False),
        sa.Column("note", sa.String(200), nullable=True),
        sa.UniqueConstraint("bin_id", "date", name="uq_collection_bin_date"),
    )


def downgrade():
    op.drop_table("collection_events")
    op.drop_table("users")
