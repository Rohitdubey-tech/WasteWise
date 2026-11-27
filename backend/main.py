"""WasteWise API entry point.

Run from the backend folder:  uvicorn main:app --reload --port 8010
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import config  # noqa: F401  (adds the project root to sys.path)
from sqlalchemy.orm import Session

from app.database.seed import init_db, seed_if_empty
from app.database.session import get_db
from app.routes.deps import earliest_as_of
from app.services.bin_service import data_range
from app.routes import analytics, bins, collection_routes, model_info, predictions, zones
from app.services.prediction_service import ModelNotTrained, load_model

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("wastewise")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if config.SEED_ON_STARTUP and seed_if_empty():
        log.info("Database seeded from ml/datasets")
    try:
        bundle = load_model()
        log.info("Loaded model: %s (trained %s)", bundle["model_name"], bundle["trained_at"])
    except ModelNotTrained as exc:
        log.warning("%s", exc)
    yield


app = FastAPI(
    title="WasteWise API",
    description="Smart-city waste generation forecasting, bin monitoring and collection route planning.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ModelNotTrained)
async def model_missing(_: Request, exc: ModelNotTrained):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.get("/api/health", tags=["health"])
def health(db: Session = Depends(get_db)):
    try:
        bundle = load_model()
        model = {"loaded": True, "name": bundle["model_name"], "trained_at": bundle["trained_at"]}
    except ModelNotTrained:
        model = {"loaded": False}
    first, last = data_range(db)
    data = (
        {"first_day": first, "last_day": last, "earliest_as_of": earliest_as_of(first)}
        if last
        else None
    )
    return {"status": "ok", "model": model, "data": data}


for module in (zones, bins, predictions, collection_routes, analytics, model_info):
    app.include_router(module.router)
