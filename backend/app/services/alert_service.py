"""Alerts: likely overflows, model drift and silent sensors; optional email/webhook delivery."""
from __future__ import annotations

import json
import logging
import smtplib
from datetime import timedelta
from email.message import EmailMessage

import requests
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import (
    ALERT_EMAIL_FROM, ALERT_EMAIL_TO, ALERT_WEBHOOK_URL, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER,
)
from app.models import Bin, Reading
from app.services import prediction_service as ps

log = logging.getLogger("wastewise.alerts")


def channels() -> dict:
    return {"email": bool(SMTP_HOST and ALERT_EMAIL_TO and ALERT_EMAIL_FROM), "webhook": bool(ALERT_WEBHOOK_URL)}


def build_alerts(db: Session, as_of) -> dict:
    forecast = ps.cached_forecast(db, as_of)
    target = forecast["forecast_date"]
    alerts = []
    for f in forecast["forecasts"]:
        if f["overflow_risk"] >= 0.5:
            alerts.append({
                "id": f"overflow-{f['bin_id']}-{target}", "kind": "overflow_risk",
                "severity": "critical" if f["overflow_risk"] >= 0.8 else "warning",
                "title": f"{f['bin_id']} likely to overflow",
                "detail": f"{f['zone_name']}: {round(f['overflow_risk'] * 100)}% chance on {target}, "
                          f"predicted {f['predicted_fill_pct']:.0f}% full.",
                "bin_id": f["bin_id"], "date": target,
            })
    # Bins that stopped reporting: no reading in the 3 days up to as_of.
    day = forecast["as_of"]
    last_seen = dict(db.execute(select(Reading.bin_id, func.max(Reading.date)).where(Reading.date <= day).group_by(Reading.bin_id)).all())
    for (bin_id,) in db.execute(select(Bin.bin_id)).all():
        seen = last_seen.get(bin_id)
        if seen is None or seen < day - timedelta(days=2):
            alerts.append({
                "id": f"sensor-{bin_id}-{day}", "kind": "sensor", "severity": "warning",
                "title": f"{bin_id} sensor silent",
                "detail": f"No reading since {seen or 'installation'}.", "bin_id": bin_id, "date": day,
            })
    try:
        drift = ps.recent_performance(db)
        if drift["status"] in ("watch", "drifting"):
            alerts.append({
                "id": f"drift-{drift['latest_data']}", "kind": "drift",
                "severity": "critical" if drift["status"] == "drifting" else "info",
                "title": "Forecast accuracy is slipping", "detail": drift["message"], "date": drift["latest_data"],
            })
    except Exception:  # noqa: BLE001 - drift is best-effort
        log.debug("drift check failed", exc_info=True)
    order = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda a: order[a["severity"]])
    return {"forecast_date": target, "alerts": alerts, "channels": channels()}


def send(payload: dict) -> dict:
    """Deliver a digest to the configured channels. Returns which ones were used."""
    alerts = payload["alerts"]
    lines = [f"- [{a['severity'].upper()}] {a['title']}: {a['detail']}" for a in alerts] or ["No alerts."]
    subject = f"WasteWise: {len(alerts)} alert(s) for {payload['forecast_date']}"
    body = subject + "\n\n" + "\n".join(lines)
    sent = {}
    ch = channels()
    if ch["email"]:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, ALERT_EMAIL_FROM, ", ".join(ALERT_EMAIL_TO)
        msg.set_content(body)
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(msg)
        sent["email"] = len(ALERT_EMAIL_TO)
    if ch["webhook"]:
        r = requests.post(
            ALERT_WEBHOOK_URL,
            data=json.dumps({"text": body, "alerts": alerts}, default=str),
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        r.raise_for_status()
        sent["webhook"] = r.status_code
    return sent
