# WasteWise: Smart City Waste Intelligence

WasteWise forecasts how much waste each smart bin in a city will receive tomorrow. It uses those forecasts to flag bins that are about to overflow and to plan shorter collection routes for the truck fleet.

| Layer | Stack |
| --- | --- |
| ML | pandas, scikit-learn (gradient boosting, random forest, ridge) |
| Backend | FastAPI, SQLAlchemy (SQLite locally, PostgreSQL in Docker) |
| Frontend | React 19, Vite, Recharts, Leaflet |

## What it does

- **Bin monitor**: a map and table showing every bin's latest fill level, status, history and overflow count.
- **Next-day forecasts**: predicted kilograms of waste per bin, predicted fill %, overflow probability, days until full and a suggested action.
- **7-day bin outlook**: a recursive forecast with an 80% range, and a projection of when the bin will be full.
- **What-if simulator**: ask the model about any zone type, waste stream, date or weather.
- **Route planner**: visits only the bins predicted to be nearly full. Bins are split across trucks by a capacity-aware sweep, and stops are ordered by nearest-neighbour plus 2-opt. The planner reports distance, fuel and CO₂ saved compared with visiting every bin.
- **Analytics**: daily trend by waste stream, weekly rhythm per zone type, seasonality, composition and a zone breakdown.
- **Model insights**: a model comparison against naive baselines, permutation feature importance, actual vs predicted, error distribution and overflow-alert precision/recall.

## Results (held-out last 60 days)

| Model | MAE (kg/bin/day) | R² | wMAPE |
| --- | --- | --- | --- |
| Naive: same day last week | 11.63 | 0.824 | 18.0% |
| Naive: 7-day mean | 12.65 | 0.806 | 19.6% |
| Ridge regression | 9.35 | 0.896 | 14.5% |
| Random forest | 9.26 | 0.899 | 14.3% |
| **Gradient boosting (selected)** | **8.88** | **0.907** | **13.7%** |

Next-day overflow alerts built on the forecast catch **88%** of real overflows (recall), and **80%** of the alerts are correct (precision).

## Project structure

```
wastewise/
├── frontend/                 React + Vite dashboard
│   └── src/
│       ├── components/       Card, StatCard, BinMap, FillBar, StatusBadge, Sidebar…
│       ├── pages/            Dashboard, Bins, Forecasts, RoutePlanner, Analytics, ModelInsights
│       ├── charts/           Recharts components + palette
│       ├── layouts/          MainLayout (sidebar shell)
│       ├── services/         api.js: typed fetch client for the backend
│       ├── hooks/            useApi, useDebounced
│       └── assets/           logo
├── backend/
│   ├── main.py               FastAPI app (startup: create tables, seed, load model)
│   ├── app/
│   │   ├── routes/           zones, bins, predictions, collection_routes, analytics, model_info
│   │   ├── models/           SQLAlchemy: Zone, Bin, Reading
│   │   ├── schemas/          Pydantic request/response models
│   │   ├── services/         bin state, prediction, route optimisation, analytics
│   │   └── database/         session + seeding from ml/datasets
│   └── tests/                API tests (pytest)
├── ml/
│   ├── datasets/             synthetic data generator + generated CSVs
│   ├── preprocessing/        dedupe, spike removal, gap interpolation
│   ├── feature_engineering/  lags, rolling stats, calendar, weather (shared with the API)
│   ├── training/             model comparison, selection, refit, save
│   ├── evaluation/           metrics, per-segment errors, overflow-alert evaluation
│   └── saved_models/         waste_model.joblib, metrics.json, evaluation_report.json
├── notebooks/                EDA and model evaluation
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Run locally

Requirements: Python 3.11+ and Node 20+.

```bash
pip install -r requirements.txt
```

1. Build the dataset and train the model (about 20 seconds). Run from the `wastewise/` folder:

```bash
python -m ml.datasets.generate_data
```

```bash
python -m ml.training.train
```

2. Start the API. On first start it creates `backend/wastewise.db` and seeds it from `ml/datasets`:

```bash
cd backend && uvicorn main:app --reload --port 8010
```

The interactive API docs are then at http://localhost:8010/docs.

3. Start the dashboard. Vite proxies `/api` to port 8010:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5190.

### Tests

```bash
cd backend && python -m pytest tests -q
```

## Run with Docker

```bash
docker compose up --build
```

- Dashboard: http://localhost:8080
- API: http://localhost:8010/docs
- The API uses PostgreSQL and seeds it on first start. If no model file is present, the image trains one at build time.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | API and model status |
| GET | `/api/zones` | Zones with 30-day stats |
| GET | `/api/bins?zone_id=&status=&waste_type=` | Current state of every bin |
| GET | `/api/bins/{bin_id}?days=60` | One bin plus its reading history |
| POST | `/api/bins/readings` | Ingest a daily sensor reading (upsert) |
| GET | `/api/predictions?zone_id=&action=` | Next-day forecast for all bins |
| GET | `/api/predictions/{bin_id}?days=7` | Multi-day forecast for one bin |
| POST | `/api/predictions/what-if` | Score a hypothetical scenario |
| GET | `/api/routes/optimize?threshold_pct=75&trucks=3` | Forecast-driven collection routes |
| GET | `/api/analytics/summary` | KPIs |
| GET | `/api/analytics/trends?days=90` | Daily totals by waste stream |
| GET | `/api/analytics/zones`, `/weekday`, `/composition`, `/monthly` | Breakdown views |
| GET | `/api/model/metrics`, `/api/model/evaluation` | Model metrics and evaluation report |
| POST | `/api/model/reload` | Reload the model after retraining |

Every bins, zones, predictions, routes and analytics endpoint also accepts `?as_of=YYYY-MM-DD`. With it, the endpoint answers as if that day were the latest day of data: the forecast is for the following day. The dashboard's date picker uses this to view any past day. Valid days run from 35 days after the first reading (the forecast needs that much history) to the last reading; `/api/health` returns the range.

## How the model works

- **Target:** kilograms of waste added to a bin on a given day.
- **Features:** these use only what is known the evening before:
  - lags of 1, 2, 7 and 14 days, 7- and 28-day rolling means, 7-day spread, an exponentially weighted mean, and the average of the same weekday over the last 4 weeks;
  - calendar: weekday, weekend, month, seasonal sine/cosine, public holidays, festival season, local events;
  - weather: temperature and rainfall;
  - bin and zone attributes: capacity, waste stream, zone type, population density.
- **Validation:** a time-based split. The last 60 days are never seen during selection.
- **From kg to decisions:**
  - Predicted fill = today's fill + forecast.
  - Overflow risk = P(forecast error > free space). The error is assumed to be normal, with a spread taken from the test wMAPE.
  - The recommended action follows from predicted fill and risk.

`ml/feature_engineering/features.py` is used by both training and the API, so the features built at inference always match the ones the model was trained on.

## About the data

The dataset is **synthetic**: one year of daily readings from 120 bins in 8 fictional zones placed on a map of Bengaluru. It is generated by `ml/datasets/generate_data.py`, which models:

- weekday patterns that differ by zone type;
- holidays, a festival season and random local events;
- monsoon rain and heat;
- a slowly drifting usage level for each bin;
- scheduled and reactive collections.

It also injects sensor faults (missing readings, spikes, duplicate transmissions) so that cleaning matters. To use real sensor data, replace the three CSVs with files in the same format and retrain.
