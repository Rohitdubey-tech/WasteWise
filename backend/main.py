"""WasteWise API entry point.

Run from the backend folder:  uvicorn main:app --reload --port 8010
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app import config
from app.database.seed import init_db, seed_if_empty
from app.database.seed_users import seed_users_if_empty
from app.database.session import get_db
from app.routes import (
    alerts, analytics, auth, bins, collection_routes, collections, model_info, predictions, users, zones,
)
from app.routes.deps import earliest_as_of
from app.security import ANY_USER, STAFF
from app.services import model_ops
from app.services.bin_service import data_range
from app.services.prediction_service import ModelNotTrained, load_model

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("wastewise")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if config.SEED_ON_STARTUP and seed_if_empty():
        log.info("Database seeded from ml/datasets")
    if seed_users_if_empty():
        log.info("Demo users created (see app/database/seed_users.py)")
    try:
        bundle = load_model()
        log.info("Loaded model: %s (trained %s)", bundle["model_name"], bundle["trained_at"])
    except ModelNotTrained as exc:
        log.warning("%s", exc)
    scheduler = asyncio.create_task(model_ops.schedule_loop())
    yield
    scheduler.cancel()


app = FastAPI(
    title="WasteWise API",
    description="Smart-city waste forecasting, bin monitoring, collection routing and crew pickups.",
    version="2.0.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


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
    data = {"first_day": first, "last_day": last, "earliest_as_of": earliest_as_of(first)} if last else None
    return {
        "status": "ok", "model": model, "data": data,
        "auth": config.AUTH_ENABLED,
        "registration": config.REGISTRATION_MODE != "off",
        "registration_mode": config.REGISTRATION_MODE,
        "demo_login": config.DEMO_LOGIN,
    }


# Who can reach what. Drivers see bins, routes, pickups; planners also forecasts
# and analytics; admins also manage users, retraining and alert delivery.
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(zones.router, dependencies=[Depends(ANY_USER)])
app.include_router(bins.router, dependencies=[Depends(ANY_USER)])
app.include_router(collection_routes.router, dependencies=[Depends(ANY_USER)])
app.include_router(collections.router)
app.include_router(predictions.router, dependencies=[Depends(STAFF)])
app.include_router(analytics.router, dependencies=[Depends(STAFF)])
app.include_router(alerts.router)
app.include_router(model_info.router)
