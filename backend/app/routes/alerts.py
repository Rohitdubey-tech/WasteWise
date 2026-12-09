from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.routes.deps import as_of_date
from app.schemas.schemas import AlertsOut
from app.security import ADMIN, STAFF
from app.services import alert_service

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=AlertsOut, dependencies=[Depends(STAFF)])
def list_alerts(as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    return alert_service.build_alerts(db, as_of)


@router.post("/send", dependencies=[Depends(ADMIN)])
def send_alerts(as_of: date = Depends(as_of_date), db: Session = Depends(get_db)):
    """Send the current alerts as one digest to the configured email/webhook."""
    if not any(alert_service.channels().values()):
        raise HTTPException(400, "No alert channel configured. Set SMTP_* or ALERT_WEBHOOK_URL on the server.")
    payload = alert_service.build_alerts(db, as_of)
    try:
        sent = alert_service.send(payload)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Delivery failed: {exc}")
    return {"sent": sent, "alerts": len(payload["alerts"])}
