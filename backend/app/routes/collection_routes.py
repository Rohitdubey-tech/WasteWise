from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import TRUCK_CAPACITY_KG
from app.database.session import get_db
from app.models import CollectionEvent
from app.routes.deps import as_of_date
from app.schemas.schemas import RoutePlan
from app.services import prediction_service as ps
from app.services.route_service import plan_routes

router = APIRouter(prefix="/api/routes", tags=["collection routes"])

# Plans are cached so a driver sees the same stop order on every refresh
# (the solver is time-limited and may otherwise vary between runs).
_plans: dict = {}


@router.get("/optimize", response_model=RoutePlan)
def optimize_routes(
    threshold_pct: float = Query(75, ge=0, le=100, description="Collect bins predicted at or above this fill %"),
    trucks: int = Query(3, ge=1, le=10),
    truck_capacity_kg: float = Query(TRUCK_CAPACITY_KG, gt=0),
    trips: int = Query(1, ge=1, le=3, description="Trips per truck (unloading at the depot in between)"),
    shift_hours: float = Query(8, ge=1, le=12),
    zone_id: str | None = None,
    as_of: date = Depends(as_of_date),
    db: Session = Depends(get_db),
):
    forecast = ps.cached_forecast(db, as_of)
    key = (id(forecast), threshold_pct, trucks, truck_capacity_kg, trips, shift_hours, zone_id)
    if key not in _plans:
        if len(_plans) > 32:
            _plans.clear()
        _plans[key] = plan_routes(
            forecast["forecasts"], threshold_pct=threshold_pct, n_trucks=trucks,
            truck_capacity_kg=truck_capacity_kg, zone_id=zone_id, trips_per_truck=trips, shift_hours=shift_hours,
        )
    plan = _plans[key]

    # Overlay pickups already recorded for the forecast day.
    done = {
        e.bin_id: e
        for e in db.scalars(
            select(CollectionEvent).options(selectinload(CollectionEvent.user))
            .where(CollectionEvent.date == forecast["forecast_date"])
        )
    }
    trucks_out = []
    for t in plan["trucks"]:
        stops = [
            {**s, "collected": s["bin_id"] in done,
             "collected_by": done[s["bin_id"]].user.name if s["bin_id"] in done and done[s["bin_id"]].user else None}
            for s in t["stops"]
        ]
        trucks_out.append({**t, "stops": stops})
    return {**plan, "trucks": trucks_out}
