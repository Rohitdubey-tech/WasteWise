"""Current bin state derived from the latest sensor readings."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Bin, Reading, Zone
from ml.config import STATUS_THRESHOLDS


def fill_status(fill_fraction: float) -> str:
    if fill_fraction >= STATUS_THRESHOLDS["critical"]:
        return "critical"
    if fill_fraction >= STATUS_THRESHOLDS["high"]:
        return "high"
    if fill_fraction >= STATUS_THRESHOLDS["moderate"]:
        return "moderate"
    return "normal"


# A day counts as "in" once this share of bins has reported for it. A single
# early sensor reading must not move the whole city to a new day.
COMPLETE_DAY_SHARE = 0.9


def latest_date(db: Session):
    """The most recent day for which (nearly) every bin has a reading."""
    n_bins = db.scalar(select(func.count()).select_from(Bin)) or 0
    if not n_bins:
        return db.scalar(select(func.max(Reading.date)))
    need = max(1, int(n_bins * COMPLETE_DAY_SHARE))
    day = db.scalar(
        select(Reading.date)
        .group_by(Reading.date)
        .having(func.count(func.distinct(Reading.bin_id)) >= need)
        .order_by(Reading.date.desc())
        .limit(1)
    )
    return day or db.scalar(select(func.max(Reading.date)))


def data_range(db: Session) -> tuple[date | None, date | None]:
    """First day with readings and the latest complete day."""
    return db.scalar(select(func.min(Reading.date))), latest_date(db)


def bins_frame(db: Session) -> pd.DataFrame:
    """Static attributes of every bin joined with its zone."""
    rows = db.execute(
        select(
            Bin.bin_id, Bin.zone_id, Bin.waste_type, Bin.capacity_kg, Bin.lat, Bin.lon,
            Zone.name.label("zone_name"), Zone.zone_type, Zone.population_density,
        ).join(Zone, Zone.zone_id == Bin.zone_id)
    ).all()
    return pd.DataFrame(rows, columns=[
        "bin_id", "zone_id", "waste_type", "capacity_kg", "lat", "lon",
        "zone_name", "zone_type", "population_density",
    ])


def readings_frame(db: Session, days: int, bin_id: str | None = None, end: date | None = None) -> pd.DataFrame:
    """Readings for the `days` days ending on `end` (default: latest day), optionally one bin."""
    end = end or latest_date(db)
    if end is None:
        return pd.DataFrame()
    start = end - timedelta(days=days - 1)
    table = Reading.__table__
    stmt = select(*table.columns).where(table.c.date >= start, table.c.date <= end)
    if bin_id:
        stmt = stmt.where(table.c.bin_id == bin_id)
    df = pd.DataFrame(db.execute(stmt).all(), columns=[c.name for c in table.columns])
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
    return df


def current_state(db: Session, as_of: date | None = None) -> pd.DataFrame:
    """One row per bin with its fill level and recent statistics as of a day (default: latest)."""
    bins = bins_frame(db)
    recent = readings_frame(db, days=30, end=as_of)
    if recent.empty:
        return bins.assign(fill_level_pct=0.0)

    recent = recent.sort_values(["bin_id", "date"])
    last = recent.groupby("bin_id").tail(1).set_index("bin_id")
    last_week = recent[recent["date"] > recent["date"].max() - pd.Timedelta(days=7)]
    avg7 = last_week.groupby("bin_id")["waste_kg"].mean()
    overflows = recent.groupby("bin_id")["overflow"].sum()

    all_collections = (
        db.execute(select(Reading.bin_id, func.max(Reading.date))
            .where(Reading.collected, Reading.date <= (as_of or latest_date(db)))
            .group_by(Reading.bin_id)).all()
    )
    last_collected = {b: d for b, d in all_collections}

    state = bins.set_index("bin_id")
    state["fill_level_pct"] = last["fill_level_pct"]
    state["last_reading"] = last["date"].dt.date
    state["avg_daily_kg_7d"] = avg7.round(2)
    state["overflows_30d"] = overflows.astype(int)
    state = state.reset_index()
    state["fill_level_pct"] = state["fill_level_pct"].fillna(0.0)
    state["fill_kg"] = (state["fill_level_pct"] / 100 * state["capacity_kg"]).round(2)
    state["status"] = (state["fill_level_pct"] / 100).map(fill_status)
    state["last_collected"] = state["bin_id"].map(last_collected)
    state["overflows_30d"] = state["overflows_30d"].fillna(0).astype(int)
    state["avg_daily_kg_7d"] = state["avg_daily_kg_7d"].fillna(0.0)
    return state
