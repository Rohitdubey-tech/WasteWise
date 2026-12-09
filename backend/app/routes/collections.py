from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.session import get_db
from app.models import Bin, CollectionEvent, User
from app.schemas.schemas import CollectionIn, CollectionOut
from app.security import ANY_USER

router = APIRouter(prefix="/api/collections", tags=["pickups"])


def _out(e: CollectionEvent) -> dict:
    return {"id": e.id, "bin_id": e.bin_id, "date": e.date, "truck_id": e.truck_id,
            "collected_at": e.collected_at, "note": e.note, "user_name": e.user.name if e.user else None}


@router.get("", response_model=list[CollectionOut])
def list_collections(day: date = Query(..., alias="date"), db: Session = Depends(get_db), _: User = Depends(ANY_USER)):
    rows = db.scalars(
        select(CollectionEvent).options(selectinload(CollectionEvent.user)).where(CollectionEvent.date == day)
    ).all()
    return [_out(e) for e in rows]


@router.post("", response_model=CollectionOut, status_code=201)
def record_collection(payload: CollectionIn, user: User = Depends(ANY_USER), db: Session = Depends(get_db)):
    """Mark a bin as emptied (idempotent per bin and day)."""
    if db.get(Bin, payload.bin_id) is None:
        raise HTTPException(404, f"Bin {payload.bin_id} not found")
    event = db.scalar(select(CollectionEvent).where(CollectionEvent.bin_id == payload.bin_id,
                                                    CollectionEvent.date == payload.date))
    if event is None:
        event = CollectionEvent(bin_id=payload.bin_id, date=payload.date)
        db.add(event)
    event.truck_id = payload.truck_id or getattr(user, "truck_id", None)
    event.user_id = user.id or None
    event.note = payload.note
    db.commit()
    db.refresh(event)
    return _out(event)


@router.delete("/{event_id}", status_code=204)
def undo_collection(event_id: int, user: User = Depends(ANY_USER), db: Session = Depends(get_db)):
    event = db.get(CollectionEvent, event_id)
    if event is None:
        raise HTTPException(404, "Pickup not found.")
    if user.role == "driver" and event.user_id != user.id:
        raise HTTPException(403, "Drivers can only undo their own pickups.")
    db.delete(event)
    db.commit()
