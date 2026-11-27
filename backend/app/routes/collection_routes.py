from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import TRUCK_CAPACITY_KG
from app.database.session import get_db
from app.routes.deps import as_of_date
from app.schemas.schemas import RoutePlan
from app.services import prediction_service as ps
from app.services.route_service import plan_routes

router = APIRouter(prefix="/api/routes", tags=["collection routes"])


@router.get("/optimize", response_model=RoutePlan)
def optimize_routes(
    threshold_pct: float = Query(75, ge=0, le=100, description="Collect bins predicted at or above this fill %"),
    trucks: int = Query(3, ge=1, le=10),
    truck_capacity_kg: float = Query(TRUCK_CAPACITY_KG, gt=0),
    zone_id: str | None = None,
    as_of: date = Depends(as_of_date),
    db: Session = Depends(get_db),
):
    forecast = ps.cached_forecast(db, as_of)
    return plan_routes(
        forecast["forecasts"],
        threshold_pct=threshold_pct,
        n_trucks=trucks,
        truck_capacity_kg=truck_capacity_kg,
        zone_id=zone_id,
    )
