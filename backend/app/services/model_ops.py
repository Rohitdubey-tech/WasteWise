"""Retraining jobs (on demand or on a schedule) run in a background thread."""
from __future__ import annotations

import asyncio
import logging
import threading
from datetime import datetime, timezone

from app.config import DATABASE_URL, RETRAIN_EVERY_HOURS

log = logging.getLogger("wastewise.retrain")
_lock = threading.Lock()
_status: dict = {"state": "idle", "source": None, "started_at": None, "finished_at": None,
                 "trigger": None, "log": [], "error": None, "result": None}


def status() -> dict:
    with _lock:
        return {**_status, "log": _status["log"][-40:], "schedule_hours": RETRAIN_EVERY_HOURS or None}


def _run(source: str, trigger: str) -> None:
    from app.services import prediction_service as ps
    from ml.training.train import main as train_main

    def say(msg: str) -> None:
        log.info(msg)
        with _lock:
            _status["log"].append(msg)

    try:
        metrics = train_main(source=source, database_url=DATABASE_URL, log=say)
        ps.load_model(force=True)
        ps.invalidate_cache()
        with _lock:
            _status.update(state="done", result={
                "model": metrics["selected_model"], "mae": metrics["test_metrics"]["mae"],
                "data_end_date": metrics["data_end_date"], "trained_at": metrics["trained_at"],
            })
    except Exception as exc:  # noqa: BLE001 - report any failure to the UI
        log.exception("Retraining failed")
        with _lock:
            _status.update(state="failed", error=str(exc))
    finally:
        with _lock:
            _status["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")


def start(source: str = "db", trigger: str = "manual") -> bool:
    """Start a retrain unless one is already running. Returns True if started."""
    with _lock:
        if _status["state"] == "running":
            return False
        _status.update(state="running", source=source, trigger=trigger, log=[], error=None, result=None,
                       started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), finished_at=None)
    threading.Thread(target=_run, args=(source, trigger), daemon=True, name="retrain").start()
    return True


async def schedule_loop() -> None:
    """Retrain from the database every RETRAIN_EVERY_HOURS (if set)."""
    if RETRAIN_EVERY_HOURS <= 0:
        return
    while True:
        await asyncio.sleep(RETRAIN_EVERY_HOURS * 3600)
        if start("db", trigger="schedule"):
            log.info("Scheduled retraining started")
