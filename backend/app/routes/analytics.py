from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.routes.deps import as_of_date
from app.schemas.schemas import Kpis
from app.services import analytics_service as svc

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary", response_model=Kpis)
def summary(as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return svc.kpis(db, as_of)


@router.get("/trends")
def trends(days: int = Query(90, ge=7, le=365), as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return svc.daily_trend(db, days=days, as_of=as_of)


@router.get("/zones")
def zones(days: int = Query(30, ge=1, le=365), as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return svc.zone_breakdown(db, days=days, as_of=as_of)


@router.get("/weekday")
def weekday(as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return svc.weekday_profile(db, as_of=as_of)


@router.get("/composition")
def composition(days: int = Query(30, ge=1, le=365), as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return svc.composition(db, days=days, as_of=as_of)


@router.get("/monthly")
def monthly(as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return svc.monthly(db, as_of=as_of)
