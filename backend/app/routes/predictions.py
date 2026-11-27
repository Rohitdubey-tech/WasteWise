from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.routes.deps import as_of_date
from app.models import Bin
from app.schemas.schemas import BinForecastSeries, ForecastSummary, WhatIfInput, WhatIfOutput
from app.services import prediction_service as ps

router = APIRouter(prefix="/api/predictions", tags=["predictions"])


@router.get("", response_model=ForecastSummary)
def next_day_forecast(
    zone_id: str | None = None,
    action: str | None = None,
    as_of: date = Depends(as_of_date),
    db: Session = Depends(get_db),
):
    """Tomorrow's predicted waste, fill level and overflow risk for every bin."""
    result = ps.cached_forecast(db, as_of)
    rows = result["forecasts"]
    if zone_id:
        rows = [r for r in rows if r["zone_id"] == zone_id]
    if action:
        rows = [r for r in rows if r["action"] == action]
    return {**result, "forecasts": rows}


@router.get("/{bin_id}", response_model=BinForecastSeries)
def bin_forecast(
    bin_id: str,
    days: int = Query(7, ge=1, le=14),
    as_of: date = Depends(as_of_date),
    db: Session = Depends(get_db),
):
    """Multi-day forecast for one bin, assuming it is not emptied."""
    if db.get(Bin, bin_id) is None:
        raise HTTPException(404, f"Bin {bin_id} not found")
    return ps.forecast_bin(db, bin_id, days=days, as_of=as_of)


@router.post("/what-if", response_model=WhatIfOutput)
def what_if(payload: WhatIfInput):
    """Score a hypothetical bin/day scenario with the trained model."""
    return ps.what_if(payload)
