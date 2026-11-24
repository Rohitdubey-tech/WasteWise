"""Create tables and load the cleaned dataset into the database on first run."""
from __future__ import annotations

import logging

import pandas as pd
from sqlalchemy import func, select

from app.database.session import Base, SessionLocal, engine
from app.models import Bin, Reading, Zone

log = logging.getLogger("wastewise.seed")

READING_COLUMNS = [
    "bin_id", "zone_id", "date", "waste_kg", "fill_level_pct", "collected", "overflow",
    "overflow_kg", "is_holiday", "is_festival_season", "local_event", "temperature_c",
    "rainfall_mm", "sensor_fault",
]


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def seed_if_empty() -> bool:
    """Seed zones, bins and readings from ml/datasets. Returns True if seeded."""
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Zone)):
            return False

    from ml.preprocessing.preprocess import clean_readings, load_raw

    zones, bins, readings = load_raw()
    clean, report = clean_readings(readings)
    log.info("Seeding database: %s", report)

    with SessionLocal() as db:
        db.add_all(
            Zone(
                zone_id=z.zone_id, name=z.name, zone_type=z.zone_type, lat=z.lat, lon=z.lon,
                population_density=int(z.population_density),
                collection_interval_days=int(z.collection_interval_days),
            )
            for z in zones.itertuples()
        )
        db.add_all(
            Bin(
                bin_id=b.bin_id, zone_id=b.zone_id, waste_type=b.waste_type,
                capacity_kg=float(b.capacity_kg), lat=b.lat, lon=b.lon,
                installed_on=pd.Timestamp(b.installed_on).date(),
            )
            for b in bins.itertuples()
        )
        db.commit()

    frame = clean[READING_COLUMNS].copy()
    frame["date"] = pd.to_datetime(frame["date"]).dt.date
    frame.to_sql(Reading.__tablename__, engine, if_exists="append", index=False, chunksize=5000)
    return True
