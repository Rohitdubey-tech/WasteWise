from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class Zone(Base):
    __tablename__ = "zones"

    zone_id: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    zone_type: Mapped[str] = mapped_column(String(20))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    population_density: Mapped[int] = mapped_column(Integer)
    collection_interval_days: Mapped[int] = mapped_column(Integer)

    bins: Mapped[list["Bin"]] = relationship(back_populates="zone")


class Bin(Base):
    __tablename__ = "bins"

    bin_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    zone_id: Mapped[str] = mapped_column(ForeignKey("zones.zone_id"), index=True)
    waste_type: Mapped[str] = mapped_column(String(20))
    capacity_kg: Mapped[float] = mapped_column(Float)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    installed_on: Mapped[date] = mapped_column(Date)

    zone: Mapped[Zone] = relationship(back_populates="bins")
    readings: Mapped[list["Reading"]] = relationship(back_populates="bin")


class Reading(Base):
    """One day of sensor data for one bin (cleaned)."""

    __tablename__ = "readings"
    __table_args__ = (UniqueConstraint("bin_id", "date", name="uq_reading_bin_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bin_id: Mapped[str] = mapped_column(ForeignKey("bins.bin_id"), index=True)
    zone_id: Mapped[str] = mapped_column(String(8), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    waste_kg: Mapped[float] = mapped_column(Float)
    fill_level_pct: Mapped[float] = mapped_column(Float)
    collected: Mapped[bool] = mapped_column(Boolean, default=False)
    overflow: Mapped[bool] = mapped_column(Boolean, default=False)
    overflow_kg: Mapped[float] = mapped_column(Float, default=0.0)
    is_holiday: Mapped[bool] = mapped_column(Boolean, default=False)
    is_festival_season: Mapped[bool] = mapped_column(Boolean, default=False)
    local_event: Mapped[bool] = mapped_column(Boolean, default=False)
    temperature_c: Mapped[float] = mapped_column(Float)
    rainfall_mm: Mapped[float] = mapped_column(Float)
    sensor_fault: Mapped[bool] = mapped_column(Boolean, default=False)

    bin: Mapped[Bin] = relationship(back_populates="readings")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(16))  # admin | planner | driver
    password_hash: Mapped[str] = mapped_column(String(100))
    truck_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # "active" accounts can sign in; "pending" ones registered themselves and wait for an admin.
    status: Mapped[str] = mapped_column(String(16), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class CollectionEvent(Base):
    """A bin emptied by a crew (recorded from the driver view)."""

    __tablename__ = "collection_events"
    __table_args__ = (UniqueConstraint("bin_id", "date", name="uq_collection_bin_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bin_id: Mapped[str] = mapped_column(ForeignKey("bins.bin_id"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    truck_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)

    user: Mapped[User | None] = relationship()
