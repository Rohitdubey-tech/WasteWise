from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, UniqueConstraint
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
