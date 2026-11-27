from fastapi import APIRouter

from app.services import prediction_service as ps

router = APIRouter(prefix="/api/model", tags=["model"])


@router.get("/metrics")
def metrics():
    """Selected model, test metrics, model comparison and feature importance."""
    return ps.model_metrics()


@router.get("/evaluation")
def evaluation():
    """Held-out evaluation: per-segment errors, actual vs predicted, residuals."""
    return ps.evaluation_report()


@router.post("/reload")
def reload_model():
    """Reload the model file from disk after retraining."""
    bundle = ps.load_model(force=True)
    ps.invalidate_cache()
    return {"model_name": bundle["model_name"], "trained_at": bundle["trained_at"]}
