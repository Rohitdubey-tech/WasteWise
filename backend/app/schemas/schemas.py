from __future__ import annotations

from datetime import date, datetime, timezone

DateT = date  # alias for fields that are themselves called "date"
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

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


class ActualOutcome(BaseModel):
    waste_kg: float
    fill_level_pct: float
    overflow: bool
    collected: bool
    within_range: bool


class WeatherInfo(BaseModel):
    temperature_c: float
    rainfall_mm: float
    source: Literal["observed", "forecast", "recent"]


class ForecastAccuracy(BaseModel):
    bins_compared: int
    mae_kg: float
    wmape: float
    within_range_pct: float
    predicted_total_kg: float
    actual_total_kg: float
    overflows: dict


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
    lower_kg: float
    upper_kg: float
    predicted_fill_pct: float
    overflow_risk: float
    days_to_full: float | None
    status: BinStatus
    action: Literal["Collect today", "Collect within 24h", "Monitor", "No action"]
    actual: ActualOutcome | None = None


class ForecastSummary(BaseModel):
    as_of: date
    forecast_date: date
    model_name: str
    weather: WeatherInfo
    accuracy: ForecastAccuracy | None = None
    total_predicted_kg: float
    bins_to_collect: int
    high_risk_bins: int
    forecasts: list[BinForecast]


class DailyForecastPoint(BaseModel):
    date: date
    predicted_waste_kg: float
    lower_kg: float
    upper_kg: float
    cumulative_fill_pct: float
    scheduled_fill_pct: float
    scheduled_pickup: bool
    weather_source: str
    actual_waste_kg: float | None = None


class BinForecastSeries(BaseModel):
    bin_id: str
    as_of: date
    capacity_kg: float
    current_fill_pct: float
    collection_interval_days: int
    history: list[ReadingOut]
    forecast: list[DailyForecastPoint]
    days_until_full: int | None
    days_until_full_with_schedule: int | None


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
    lower_kg: float
    upper_kg: float
    predicted_fill_pct_of_capacity: float
    model_name: str
    inputs_used: dict


class RouteStop(BaseModel):
    order: int
    trip: int = 1
    collected: bool = False
    collected_by: str | None = None
    bin_id: str
    zone_name: str
    lat: float
    lon: float
    load_kg: float
    predicted_fill_pct: float
    overflow_risk: float


class TruckRoute(BaseModel):
    truck_id: int
    depot: str
    trips: int
    stops: list[RouteStop]
    distance_km: float
    duration_min: int
    load_kg: float
    utilisation_pct: float
    path: list[tuple[float, float]]


class RoutePlan(BaseModel):
    forecast_date: date
    threshold_pct: float
    depot: dict
    depots: list[dict]
    solver: str
    distance_source: str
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


# ---------------------------------------------------------------- auth & users
Role = Literal["admin", "planner", "driver"]


class LoginIn(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    role: Role
    truck_id: int | None = None
    status: Literal["active", "pending"] = "active"
    created_at: datetime | None = None

    @field_validator("created_at")
    @classmethod
    def _utc(cls, v):
        # SQLite drops the timezone; stored values are UTC.
        return v.replace(tzinfo=timezone.utc) if v and v.tzinfo is None else v


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    """Self-registration. Admin accounts can't be requested."""

    name: str = Field(min_length=1, max_length=80)
    email: str = Field(max_length=120, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)
    requested_role: Literal["planner", "driver"] = "driver"


class DemoLoginIn(BaseModel):
    role: Literal["admin", "planner", "driver"]


class ApproveIn(BaseModel):
    role: Role
    truck_id: int | None = Field(None, ge=1, le=10)


class UserCreate(BaseModel):
    email: str = Field(max_length=120, pattern=EMAIL_PATTERN)
    name: str = Field(min_length=1, max_length=80)
    role: Role
    password: str = Field(min_length=8, max_length=128)
    truck_id: int | None = Field(None, ge=1, le=10)


# ---------------------------------------------------------------- pickups
class CollectionIn(BaseModel):
    bin_id: str
    date: date
    truck_id: int | None = Field(None, ge=1, le=10)
    note: str | None = Field(None, max_length=200)


class CollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    bin_id: str
    date: date
    truck_id: int | None
    collected_at: datetime
    user_name: str | None = None

    @field_validator("collected_at")
    @classmethod
    def _utc(cls, v):
        return v.replace(tzinfo=timezone.utc) if v.tzinfo is None else v
    note: str | None = None


# ---------------------------------------------------------------- alerts & model ops
class AlertOut(BaseModel):
    id: str
    kind: Literal["overflow_risk", "drift", "sensor"]
    severity: Literal["critical", "warning", "info"]
    title: str
    detail: str
    bin_id: str | None = None
    date: DateT | None = None


class AlertsOut(BaseModel):
    forecast_date: date
    alerts: list[AlertOut]
    channels: dict


class RetrainIn(BaseModel):
    source: Literal["db", "csv"] = "db"
