"""Zones, bins and daily readings.

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "zones",
        sa.Column("zone_id", sa.String(8), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("zone_type", sa.String(20), nullable=False),
        sa.Column("lat", sa.Float, nullable=False),
        sa.Column("lon", sa.Float, nullable=False),
        sa.Column("population_density", sa.Integer, nullable=False),
        sa.Column("collection_interval_days", sa.Integer, nullable=False),
    )
    op.create_table(
        "bins",
        sa.Column("bin_id", sa.String(16), primary_key=True),
        sa.Column("zone_id", sa.String(8), sa.ForeignKey("zones.zone_id"), nullable=False, index=True),
        sa.Column("waste_type", sa.String(20), nullable=False),
        sa.Column("capacity_kg", sa.Float, nullable=False),
        sa.Column("lat", sa.Float, nullable=False),
        sa.Column("lon", sa.Float, nullable=False),
        sa.Column("installed_on", sa.Date, nullable=False),
    )
    op.create_table(
        "readings",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("bin_id", sa.String(16), sa.ForeignKey("bins.bin_id"), nullable=False, index=True),
        sa.Column("zone_id", sa.String(8), nullable=False, index=True),
        sa.Column("date", sa.Date, nullable=False, index=True),
        sa.Column("waste_kg", sa.Float, nullable=False),
        sa.Column("fill_level_pct", sa.Float, nullable=False),
        sa.Column("collected", sa.Boolean, nullable=False),
        sa.Column("overflow", sa.Boolean, nullable=False),
        sa.Column("overflow_kg", sa.Float, nullable=False),
        sa.Column("is_holiday", sa.Boolean, nullable=False),
        sa.Column("is_festival_season", sa.Boolean, nullable=False),
        sa.Column("local_event", sa.Boolean, nullable=False),
        sa.Column("temperature_c", sa.Float, nullable=False),
        sa.Column("rainfall_mm", sa.Float, nullable=False),
        sa.Column("sensor_fault", sa.Boolean, nullable=False),
        sa.UniqueConstraint("bin_id", "date", name="uq_reading_bin_date"),
    )


def downgrade():
    op.drop_table("readings")
    op.drop_table("bins")
    op.drop_table("zones")
