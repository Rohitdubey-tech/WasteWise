"""Generate a realistic synthetic smart-bin dataset for WasteWise.

The simulation models one year of daily readings from IoT fill-level sensors in
smart waste bins spread across eight city zones. Waste generation depends on:

* zone type (commercial, market, residential, institutional, industrial, mixed)
* day of week, public holidays, a festival season and random local events
* weather (temperature and monsoon rainfall)
* bin capacity and waste stream (general, recyclable, organic)
* a slowly drifting per-bin usage level, so recent history is informative

Bins are emptied on a zone schedule, or reactively when a sensor reports a bin
above 85 % full. Waste that does not fit is recorded as an overflow event.
Sensor faults (missing readings and spikes) are injected so the preprocessing
step has real work to do.

Run:  python -m ml.datasets.generate_data
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml.config import (
    BINS_CSV,
    CITY_CENTER,
    DATASETS_DIR,
    N_DAYS,
    RANDOM_SEED,
    READINGS_CSV,
    START_DATE,
    ZONES_CSV,
)

ZONES = [
    # id, name, type, lat offset, lon offset, population density (people/km2), bins, collect every N days
    ("Z1", "Central Business District", "commercial", 0.004, 0.006, 14500, 18, 1),
    ("Z2", "Old Market Quarter", "market", -0.012, 0.014, 18200, 16, 1),
    ("Z3", "Lakeside Residency", "residential", 0.026, -0.018, 11800, 17, 3),
    ("Z4", "Green Valley Homes", "residential", -0.030, -0.024, 9600, 15, 3),
    ("Z5", "University Campus", "institutional", 0.032, 0.028, 7400, 13, 2),
    ("Z6", "Industrial Estate", "industrial", -0.038, 0.040, 3100, 12, 2),
    ("Z7", "Tech Corridor", "commercial", 0.012, 0.046, 12600, 14, 2),
    ("Z8", "Riverside Mixed-Use", "mixed", -0.006, -0.040, 13300, 15, 2),
]

# Mean daily fraction of capacity filled, by zone type.
BASE_FILL_RATE = {
    "commercial": 0.40,
    "market": 0.52,
    "residential": 0.30,
    "institutional": 0.36,
    "industrial": 0.42,
    "mixed": 0.36,
}

# Monday=0 .. Sunday=6
WEEKDAY_PATTERN = {
    "commercial": [1.10, 1.05, 1.05, 1.08, 1.15, 0.80, 0.55],
    "market": [0.95, 0.95, 1.00, 1.00, 1.10, 1.25, 1.15],
    "residential": [0.95, 0.92, 0.92, 0.95, 1.00, 1.15, 1.25],
    "institutional": [1.15, 1.15, 1.10, 1.10, 1.00, 0.55, 0.40],
    "industrial": [1.15, 1.15, 1.15, 1.15, 1.10, 0.60, 0.30],
    "mixed": [1.00, 1.00, 1.00, 1.02, 1.08, 1.05, 0.95],
}

# How each zone type reacts to a public holiday.
HOLIDAY_EFFECT = {
    "commercial": 0.60,
    "market": 1.20,
    "residential": 1.25,
    "institutional": 0.45,
    "industrial": 0.35,
    "mixed": 1.05,
}

WASTE_TYPES = ["general", "recyclable", "organic"]
WASTE_TYPE_MIX = {
    "market": [0.35, 0.20, 0.45],
    "residential": [0.45, 0.30, 0.25],
    "default": [0.50, 0.35, 0.15],
}
WASTE_TYPE_FACTOR = {"general": 1.00, "recyclable": 0.85, "organic": 1.10}

CAPACITIES_KG = [60, 150, 250]

PUBLIC_HOLIDAYS = [
    "2025-12-25", "2026-01-01", "2026-01-26", "2026-03-04", "2026-04-03",
    "2026-05-01", "2026-08-15", "2026-10-02", "2026-10-20", "2026-11-08",
    "2026-11-09", "2026-12-25",
]
FESTIVAL_SEASON = ("2026-10-10", "2026-11-15")
UNIVERSITY_BREAKS = [("2026-05-15", "2026-07-10"), ("2025-12-20", "2026-01-05")]


def _weather(dates: pd.DatetimeIndex, rng: np.random.Generator) -> pd.DataFrame:
    """City-wide daily temperature (C) and rainfall (mm) with a monsoon season."""
    doy = np.asarray(dates.dayofyear)
    temp = 25.5 + 4.5 * np.sin(2 * np.pi * (doy - 60) / 365) + rng.normal(0, 1.4, len(dates))
    monsoon = np.asarray((dates.month >= 6) & (dates.month <= 9))
    rain_prob = np.where(monsoon, 0.62, 0.12)
    raining = rng.random(len(dates)) < rain_prob
    rain_amount = rng.gamma(shape=1.6, scale=np.where(monsoon, 9.0, 4.0))
    rainfall = np.where(raining, rain_amount, 0.0)
    temp = temp - np.where(raining, 1.5, 0.0)
    return pd.DataFrame(
        {"date": dates, "temperature_c": temp.round(1), "rainfall_mm": rainfall.round(1)}
    )


def _in_ranges(dates: pd.DatetimeIndex, ranges) -> np.ndarray:
    mask = np.zeros(len(dates), dtype=bool)
    for start, end in ranges:
        mask |= np.asarray((dates >= start) & (dates <= end))
    return mask


def build_zones() -> pd.DataFrame:
    lat0, lon0 = CITY_CENTER
    rows = []
    for zid, name, ztype, dlat, dlon, density, n_bins, every in ZONES:
        rows.append(
            {
                "zone_id": zid,
                "name": name,
                "zone_type": ztype,
                "lat": round(lat0 + dlat, 6),
                "lon": round(lon0 + dlon, 6),
                "population_density": density,
                "collection_interval_days": every,
                "n_bins": n_bins,
            }
        )
    return pd.DataFrame(rows)


def build_bins(zones: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for zone in zones.itertuples():
        mix = WASTE_TYPE_MIX.get(zone.zone_type, WASTE_TYPE_MIX["default"])
        for i in range(zone.n_bins):
            rows.append(
                {
                    "bin_id": f"{zone.zone_id}-B{i + 1:02d}",
                    "zone_id": zone.zone_id,
                    "waste_type": rng.choice(WASTE_TYPES, p=mix),
                    "capacity_kg": int(rng.choice(CAPACITIES_KG, p=[0.35, 0.40, 0.25])),
                    "lat": round(zone.lat + rng.normal(0, 0.0045), 6),
                    "lon": round(zone.lon + rng.normal(0, 0.0045), 6),
                    # Some bins sit in busier spots than others.
                    "usage_level": round(float(rng.lognormal(0, 0.18)), 3),
                    "installed_on": "2024-06-01",
                }
            )
    return pd.DataFrame(rows)


def simulate_readings(
    zones: pd.DataFrame, bins: pd.DataFrame, rng: np.random.Generator
) -> pd.DataFrame:
    dates = pd.date_range(START_DATE, periods=N_DAYS, freq="D")
    weather = _weather(dates, rng)
    holidays = np.asarray(dates.isin(pd.to_datetime(PUBLIC_HOLIDAYS)))
    festival = _in_ranges(dates, [FESTIVAL_SEASON])
    uni_break = _in_ranges(dates, UNIVERSITY_BREAKS)
    dow = np.asarray(dates.dayofweek)
    t = np.arange(N_DAYS)
    # Gentle growth in city waste over the year plus mild annual seasonality.
    trend = 1.0 + 0.06 * t / N_DAYS
    season = 1.0 + 0.05 * np.sin(2 * np.pi * (np.asarray(dates.dayofyear) - 100) / 365)

    zone_lookup = zones.set_index("zone_id")
    # Local events (fairs, concerts, matches): ~3 % of zone-days.
    zone_events = {zid: rng.random(N_DAYS) < 0.03 for zid in zones.zone_id}

    temp = weather.temperature_c.to_numpy()
    rain = weather.rainfall_mm.to_numpy()

    frames = []
    for b in bins.itertuples():
        zone = zone_lookup.loc[b.zone_id]
        ztype = zone.zone_type
        pattern = np.array(WEEKDAY_PATTERN[ztype])[dow]
        holiday_mult = np.where(holidays, HOLIDAY_EFFECT[ztype], 1.0)
        festival_mult = np.where(festival, 1.22 if ztype in ("market", "residential", "mixed") else 1.10, 1.0)
        event_mult = np.where(zone_events[b.zone_id], 1.45, 1.0)
        break_mult = np.where(uni_break, 0.45, 1.0) if ztype == "institutional" else 1.0

        # Rain keeps people indoors: less street/commercial waste.
        outdoor = ztype in ("commercial", "market", "mixed")
        rain_mult = 1.0 - (0.006 if outdoor else 0.002) * np.minimum(rain, 40)
        # Heat raises drink containers (recyclables) and organic volume.
        heat = np.maximum(temp - 27.0, 0)
        heat_mult = 1.0 + {"recyclable": 0.035, "organic": 0.02, "general": 0.008}[b.waste_type] * heat

        # Persistent random-walk usage drift, so recent history carries signal.
        drift = np.exp(np.cumsum(rng.normal(0, 0.018, N_DAYS)))
        drift = drift / drift.mean()

        mean_kg = (
            b.capacity_kg
            * BASE_FILL_RATE[ztype]
            * WASTE_TYPE_FACTOR[b.waste_type]
            * b.usage_level
            * pattern * holiday_mult * festival_mult * event_mult * break_mult
            * rain_mult * heat_mult * trend * season * drift
        )
        waste = mean_kg * rng.lognormal(-0.0072, 0.12, N_DAYS)

        # Fill-level and collection simulation.
        fill = 0.0
        interval = int(zone.collection_interval_days)
        offset = int(rng.integers(0, interval))
        fill_end = np.zeros(N_DAYS)
        collected = np.zeros(N_DAYS, dtype=bool)
        overflow_kg = np.zeros(N_DAYS)
        for d in range(N_DAYS):
            scheduled = (d + offset) % interval == 0
            # Reactive pickup when yesterday's sensor reading was above 85 %,
            # but crews only manage it on ~70 % of such days.
            reactive = fill >= 0.85 * b.capacity_kg and rng.random() < 0.7
            if scheduled or reactive:
                fill = 0.0
                collected[d] = True
            fill += waste[d]
            if fill > b.capacity_kg:
                overflow_kg[d] = fill - b.capacity_kg
                fill = float(b.capacity_kg)
            fill_end[d] = fill

        frames.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "bin_id": b.bin_id,
                    "zone_id": b.zone_id,
                    "waste_kg": waste.round(2),
                    "fill_level_pct": (100 * fill_end / b.capacity_kg).round(1),
                    "collected": collected,
                    "overflow": overflow_kg > 0,
                    "overflow_kg": overflow_kg.round(2),
                    "is_holiday": holidays,
                    "is_festival_season": festival,
                    "local_event": zone_events[b.zone_id],
                    "temperature_c": weather.temperature_c.to_numpy(),
                    "rainfall_mm": weather.rainfall_mm.to_numpy(),
                }
            )
        )

    readings = pd.concat(frames, ignore_index=True)

    # Inject sensor faults: dropped readings and spikes.
    n = len(readings)
    missing = rng.random(n) < 0.012
    spikes = (rng.random(n) < 0.004) & ~missing
    readings.loc[missing, "waste_kg"] = np.nan
    readings.loc[spikes, "waste_kg"] = (readings.loc[spikes, "waste_kg"] * rng.uniform(4, 9, spikes.sum())).round(2)
    # A handful of duplicated rows from sensor retransmission.
    dupes = readings.sample(frac=0.002, random_state=RANDOM_SEED)
    readings = pd.concat([readings, dupes], ignore_index=True)
    readings = readings.sort_values(["bin_id", "date"]).reset_index(drop=True)
    readings["date"] = readings["date"].dt.strftime("%Y-%m-%d")
    return readings


def generate(seed: int = RANDOM_SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    zones = build_zones()
    bins = build_bins(zones, rng)
    readings = simulate_readings(zones, bins, rng)
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    zones.to_csv(ZONES_CSV, index=False)
    bins.to_csv(BINS_CSV, index=False)
    readings.to_csv(READINGS_CSV, index=False)
    return {"zones": zones, "bins": bins, "readings": readings}


if __name__ == "__main__":
    data = generate()
    r = data["readings"]
    print(f"zones: {len(data['zones'])}  bins: {len(data['bins'])}  readings: {len(r)}")
    print(f"date range: {r.date.min()} -> {r.date.max()}")
    print(f"overflow rate: {r.overflow.mean():.2%}  missing waste_kg: {r.waste_kg.isna().mean():.2%}")
    print(f"written to {DATASETS_DIR}")
