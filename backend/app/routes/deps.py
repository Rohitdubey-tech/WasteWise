"""Shared request parameters."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.bin_service import data_range
from ml.feature_engineering.features import HISTORY_DAYS


def earliest_as_of(first_day: date) -> date:
    """Forecasts need HISTORY_DAYS of history before the chosen day."""
    return first_day + timedelta(days=HISTORY_DAYS - 1)


def as_of_date(
    as_of: date | None = Query(
        None, description="View the city as of this day (YYYY-MM-DD). Defaults to the latest day with data."
    ),
    db: Session = Depends(get_db),
) -> date:
    first, last = data_range(db)
    if last is None:
        raise HTTPException(503, "No readings in the database yet.")
    if as_of is None:
        return last
    lo = earliest_as_of(first)
    if not lo <= as_of <= last:
        raise HTTPException(422, f"as_of must be between {lo} and {last}.")
    return as_of
