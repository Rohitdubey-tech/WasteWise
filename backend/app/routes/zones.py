from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.routes.deps import as_of_date
from app.models import Zone
from app.schemas.schemas import ZoneOut
from app.services.analytics_service import zone_breakdown

router = APIRouter(prefix="/api/zones", tags=["zones"])


def _zones_with_stats(db: Session, as_of: date | None = None) -> list[ZoneOut]:
    stats = {z["zone_id"]: z for z in zone_breakdown(db, days=30, as_of=as_of)}
    out = []
    for zone in db.scalars(select(Zone).order_by(Zone.zone_id)):
        s = stats.get(zone.zone_id, {})
        out.append(
            ZoneOut.model_validate(zone).model_copy(
                update={
                    "bin_count": s.get("bin_count", 0),
                    "avg_fill_pct": s.get("avg_fill_pct", 0.0),
                    "critical_bins": s.get("critical_bins", 0),
                    "waste_30d_kg": s.get("waste_kg", 0.0),
                    "overflows_30d": s.get("overflows", 0),
                }
            )
        )
    return out


@router.get("", response_model=list[ZoneOut])
def list_zones(as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return _zones_with_stats(db, as_of)


@router.get("/{zone_id}", response_model=ZoneOut)
def get_zone(zone_id: str, as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    for z in _zones_with_stats(db, as_of):
        if z.zone_id == zone_id:
            return z
    raise HTTPException(404, f"Zone {zone_id} not found")
