from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.routes.deps import as_of_date
from app.security import STAFF
from app.models import Bin, Reading
from app.schemas.schemas import BinDetail, BinOut, ReadingIn, ReadingOut
from app.services import prediction_service
from app.services.bin_service import current_state

router = APIRouter(prefix="/api/bins", tags=["bins"])


def _records(db: Session, as_of: date | None = None):
    state = current_state(db, as_of)
    state = state.astype(object).where(state.notna(), None)
    return state.to_dict("records")


@router.get("", response_model=list[BinOut])
def list_bins(
    zone_id: str | None = None,
    status: str | None = Query(None, pattern="^(normal|moderate|high|critical)$"),
    waste_type: str | None = None,
    as_of: date = Depends(as_of_date),
    db: Session = Depends(get_db),
):
    rows = _records(db, as_of)
    if zone_id:
        rows = [r for r in rows if r["zone_id"] == zone_id]
    if status:
        rows = [r for r in rows if r["status"] == status]
    if waste_type:
        rows = [r for r in rows if r["waste_type"] == waste_type]
    return sorted(rows, key=lambda r: r["fill_level_pct"], reverse=True)


@router.get("/{bin_id}", response_model=BinDetail)
def get_bin(
    bin_id: str,
    days: int = Query(60, ge=1, le=365),
    as_of: date = Depends(as_of_date),
    db: Session = Depends(get_db),
):
    match = next((r for r in _records(db, as_of) if r["bin_id"] == bin_id), None)
    if match is None:
        raise HTTPException(404, f"Bin {bin_id} not found")
    history = db.scalars(
        select(Reading).where(Reading.bin_id == bin_id, Reading.date <= as_of).order_by(Reading.date.desc()).limit(days)
    ).all()
    return {**match, "history": [ReadingOut.model_validate(h) for h in reversed(history)]}


@router.post("/readings", response_model=ReadingOut, status_code=201, dependencies=[Depends(STAFF)])
def ingest_reading(payload: ReadingIn, db: Session = Depends(get_db)):
    """Ingest a daily reading from a bin sensor (upserts on bin + date)."""
    b = db.get(Bin, payload.bin_id)
    if b is None:
        raise HTTPException(404, f"Bin {payload.bin_id} not found")
    from ml.feature_engineering.features import calendar_flags

    flags = calendar_flags(payload.date)
    reading = db.scalar(select(Reading).where(Reading.bin_id == b.bin_id, Reading.date == payload.date))
    if reading is None:
        reading = Reading(bin_id=b.bin_id, zone_id=b.zone_id, date=payload.date)
        db.add(reading)
    reading.waste_kg = payload.waste_kg
    reading.fill_level_pct = payload.fill_level_pct
    reading.collected = payload.collected
    reading.overflow = payload.fill_level_pct >= 100
    reading.overflow_kg = 0.0
    reading.temperature_c = payload.temperature_c
    reading.rainfall_mm = payload.rainfall_mm
    reading.local_event = payload.local_event
    reading.is_holiday = flags["is_holiday"]
    reading.is_festival_season = flags["is_festival_season"]
    reading.sensor_fault = False
    db.commit()
    db.refresh(reading)
    prediction_service.invalidate_cache()
    return reading
