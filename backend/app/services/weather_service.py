"""Weather for forecast days.

Order of preference for each day:
1. observed  - the day already has readings in the database (back-testing a past date)
2. forecast  - Open-Meteo daily forecast for the city (free, no key), if the
               day is within its 16-day window and WEATHER_PROVIDER=openmeteo
3. recent    - mean of the last 7 days of recorded weather (persistence)
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import date

import pandas as pd
import requests

from app.config import WEATHER_PROVIDER
from ml.config import CITY_CENTER

log = logging.getLogger("wastewise.weather")
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
_CACHE_TTL = 3 * 3600
_cache: dict = {"at": 0.0, "days": {}}
_lock = threading.Lock()


def _open_meteo() -> dict[date, tuple[float, float]]:
    with _lock:
        if time.time() - _cache["at"] < _CACHE_TTL:
            return _cache["days"]
        days: dict[date, tuple[float, float]] = {}
        try:
            r = requests.get(
                OPEN_METEO_URL,
                params={
                    "latitude": CITY_CENTER[0], "longitude": CITY_CENTER[1],
                    "daily": "temperature_2m_mean,precipitation_sum",
                    "forecast_days": 16, "timezone": "auto",
                },
                timeout=4,
            )
            r.raise_for_status()
            d = r.json()["daily"]
            for day, t, p in zip(d["time"], d["temperature_2m_mean"], d["precipitation_sum"]):
                if t is not None:
                    days[date.fromisoformat(day)] = (float(t), float(p or 0.0))
        except (requests.RequestException, KeyError, ValueError) as exc:
            log.warning("Open-Meteo unavailable, using recent weather: %s", exc)
        _cache.update(at=time.time(), days=days)
        return days


def weather_for(days: list[date], history: pd.DataFrame, observed: pd.DataFrame | None = None) -> dict[date, dict]:
    """Temperature, rainfall and source for each requested day.

    `history`: recent readings (date, temperature_c, rainfall_mm) up to the as-of day.
    `observed`: readings that already exist for the requested days, if any.
    """
    city = history.groupby("date")[["temperature_c", "rainfall_mm"]].first().sort_index().tail(7)
    recent = (round(float(city["temperature_c"].mean()), 1), round(float(city["rainfall_mm"].mean()), 1))
    obs = {}
    if observed is not None and not observed.empty:
        o = observed.groupby("date")[["temperature_c", "rainfall_mm"]].first()
        obs = {pd.Timestamp(k).date(): (float(v.temperature_c), float(v.rainfall_mm)) for k, v in o.iterrows()}
    remote = _open_meteo() if WEATHER_PROVIDER == "openmeteo" and any(d not in obs for d in days) else {}

    out = {}
    for d in days:
        if d in obs:
            t, r, src = *obs[d], "observed"
        elif d in remote:
            t, r, src = *remote[d], "forecast"
        else:
            t, r, src = *recent, "recent"
        out[d] = {"temperature_c": round(t, 1), "rainfall_mm": round(r, 1), "source": src}
    return out
