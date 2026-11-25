from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BinStatus = Literal["normal", "moderate", "high", "critical"]
ZoneType = Literal["commercial", "market", "residential", "institutional", "industrial", "mixed"]
WasteType = Literal["general", "recyclable", "organic"]


class ZoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    zone_id: str
    name: str
    zone_type: str
    lat: float
    lon: float
    population_density: int
    collection_interval_days: int
    bin_count: int = 0
    avg_fill_pct: float = 0.0
    critical_bins: int = 0
    waste_30d_kg: float = 0.0
    overflows_30d: int = 0


class BinOut(BaseModel):
    bin_id: str
    zone_id: str
    zone_name: str
    zone_type: str
    waste_type: str
    capacity_kg: float
    lat: float
    lon: float
    fill_level_pct: float
    fill_kg: float
    status: BinStatus
    last_reading: date
    last_collected: date | None
    avg_daily_kg_7d: float
    overflows_30d: int


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    waste_kg: float
    fill_level_pct: float
    collected: bool
    overflow: bool
    temperature_c: float
    rainfall_mm: float
    sensor_fault: bool


class BinDetail(BinOut):
    history: list[ReadingOut]


class ReadingIn(BaseModel):
    """A new daily reading pushed by a bin's IoT sensor."""

    bin_id: str
    date: date
    waste_kg: float = Field(ge=0)
    fill_level_pct: float = Field(ge=0, le=100)
    collected: bool = False
    temperature_c: float = 27.0
    rainfall_mm: float = Field(0.0, ge=0)
    local_event: bool = False


class BinForecast(BaseModel):
    bin_id: str
    zone_id: str
    zone_name: str
    zone_type: str
    waste_type: str
    capacity_kg: float
    lat: float
    lon: float
    forecast_date: date
    current_fill_pct: float
    predicted_waste_kg: float
    predicted_fill_pct: float
    overflow_risk: float
    days_to_full: float | None
    status: BinStatus
    action: Literal["Collect today", "Collect within 24h", "Monitor", "No action"]


class ForecastSummary(BaseModel):
    forecast_date: date
    model_name: str
    total_predicted_kg: float
    bins_to_collect: int
    high_risk_bins: int
    forecasts: list[BinForecast]


class DailyForecastPoint(BaseModel):
    date: date
    predicted_waste_kg: float
    cumulative_fill_pct: float
    lower_kg: float
    upper_kg: float


class BinForecastSeries(BaseModel):
    bin_id: str
    capacity_kg: float
    current_fill_pct: float
    history: list[ReadingOut]
    forecast: list[DailyForecastPoint]
    days_until_full: int | None


class WhatIfInput(BaseModel):
    zone_type: ZoneType = "residential"
    waste_type: WasteType = "general"
    capacity_kg: float = Field(150, gt=0, le=2000)
    population_density: int = Field(11000, ge=0)
    date: date
    temperature_c: float = Field(27.0, ge=-10, le=50)
    rainfall_mm: float = Field(0.0, ge=0, le=300)
    is_holiday: bool = False
    local_event: bool = False
    yesterday_kg: float = Field(45.0, ge=0)
    recent_avg_kg: float = Field(45.0, ge=0, description="Average daily kg over the last weeks")
    same_weekday_avg_kg: float | None = Field(None, ge=0)


class WhatIfOutput(BaseModel):
    predicted_waste_kg: float
    predicted_fill_pct_of_capacity: float
    model_name: str
    inputs_used: dict


class RouteStop(BaseModel):
    order: int
    bin_id: str
    zone_name: str
    lat: float
    lon: float
    load_kg: float
    predicted_fill_pct: float
    overflow_risk: float


class TruckRoute(BaseModel):
    truck_id: int
    stops: list[RouteStop]
    distance_km: float
    load_kg: float
    utilisation_pct: float
    path: list[tuple[float, float]]


class RoutePlan(BaseModel):
    forecast_date: date
    threshold_pct: float
    depot: dict
    trucks: list[TruckRoute]
    bins_selected: int
    bins_total: int
    total_distance_km: float
    baseline_distance_km: float
    distance_saved_pct: float
    fuel_saved_l: float
    co2_saved_kg: float
    unassigned_bins: list[str]


class Kpis(BaseModel):
    as_of: date
    total_bins: int
    total_zones: int
    avg_fill_pct: float
    critical_bins: int
    high_bins: int
    waste_today_kg: float
    waste_30d_kg: float
    waste_30d_change_pct: float
    overflows_30d: int
    recycling_share_pct: float
    collections_7d: int
    sensor_faults_30d: int
    waste_7d_kg: float
    waste_7d_change_pct: float
    overflows_7d: int
    overflows_7d_change_pct: float
    avg_fill_change_pct: float
    critical_bins_change_pct: float


class ModelMetrics(BaseModel):
    model_config = ConfigDict(extra="allow")

    selected_model: str
    trained_at: str
    test_metrics: dict
    model_comparison: dict
    feature_importance: list[dict]
    overflow_alerts: dict
