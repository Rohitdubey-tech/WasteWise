from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.schemas import RetrainIn
from app.security import ADMIN, STAFF
from app.services import model_ops
from app.services import prediction_service as ps

router = APIRouter(prefix="/api/model", tags=["model"])


@router.get("/metrics", dependencies=[Depends(STAFF)])
def metrics():
    """Selected model, test metrics per horizon, calibration and feature importance."""
    return ps.model_metrics()


@router.get("/evaluation", dependencies=[Depends(STAFF)])
def evaluation():
    """Held-out evaluation: per-segment errors, actual vs predicted, residuals."""
    return ps.evaluation_report()


@router.get("/drift", dependencies=[Depends(STAFF)])
def drift(db: Session = Depends(get_db)):
    """Next-day error on data that arrived after training, vs the test-period error."""
    return ps.recent_performance(db)


@router.post("/retrain", status_code=202, dependencies=[Depends(ADMIN)])
def retrain(payload: RetrainIn | None = None):
    """Retrain all models in the background (from the database by default)."""
    if not model_ops.start((payload or RetrainIn()).source):
        raise HTTPException(409, "A retraining run is already in progress.")
    return model_ops.status()


@router.get("/retrain/status", dependencies=[Depends(STAFF)])
def retrain_status():
    return model_ops.status()


@router.post("/reload", dependencies=[Depends(ADMIN)])
def reload_model():
    """Reload the model file from disk after retraining outside the API."""
    bundle = ps.load_model(force=True)
    ps.invalidate_cache()
    return {"model_name": bundle["model_name"], "trained_at": bundle["trained_at"]}
