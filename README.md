# WasteWise: Smart City Waste Intelligence

WasteWise forecasts how much waste each smart bin will receive over the next 7 days and flags bins likely to overflow. It plans truck routes that visit only the bins that need it, and gives drivers an ordered stop list on which they record each pickup.

| Layer | Stack |
| --- | --- |
| ML | pandas, scikit-learn (gradient boosting with quantile models), scipy |
| Backend | FastAPI, SQLAlchemy and Alembic (SQLite locally, PostgreSQL in Docker), OR-Tools, JWT auth |
| Frontend | React 19, Vite, Recharts, Leaflet; dark and light themes |
| External (optional) | Open-Meteo weather forecast, OSRM road routing |

## Features

**Forecasting**
- **Next 7 days per bin:** one model per day ahead (direct forecasts, nothing fed back in). Each forecast has an 80% range.
- **Calibrated ranges:** the quantile ranges are widened on a validation window (split-conformal), so they cover about 80% of outcomes.
- **Overflow risk:** the chance a bin overflows, computed from its free space and the forecast range. A calibration method is picked on validation data, and the reliability chart shows how honest the risk is.
- **Weather:** the live Open-Meteo forecast for upcoming days, recorded weather when back-testing, and the last week's average as a fallback.
- **Pickup schedule:** each bin's usual pickup days are estimated from its history and used in the 7-day fill projection.

**Looking back**
- **Any past day:** the date picker shows the city as of that day, and every page and endpoint follows it.
- **Forecast vs actual:** for a past day, each forecast is shown next to what the sensors measured. A summary gives the average error, % inside the range, and overflows caught, missed and falsely alarmed.

**Operations**
- **Route planner:** Google OR-Tools vehicle routing with truck capacity, shift hours, several trips per truck (unloading in between), two depots and balanced workloads. Distances and drawn routes come from the road network (OSRM), falling back to straight lines.
- **Crew view:** each driver sees their truck's stops in order, opens directions, and taps **Collected**. Planners see progress live on the route.
- **Alerts:** likely overflows, silent sensors and model drift. An optional email or webhook digest can be sent.
- **Model ops:**
  - drift check on data the model has not seen;
  - one-click retraining from the database (admin), or on a schedule;
  - automatic hot-reload of the new model.

**Access**
- **Registration:** anyone can create an account from the sign-in page as collection crew or planner and use it straight away; crew pick their truck in the route view. `REGISTRATION_MODE=approval` makes new accounts wait for an admin (who sets the role and truck); `off` disables sign-up.
- **Try the demo:** the sign-in page has one-click buttons to enter as the demo admin, planner or driver. The server issues the session, so no password is in the page. Set `DEMO_LOGIN=false` wherever real data is involved.
- Sign-in with three roles:
  - **admin:** everything, plus users, retraining and sending alerts;
  - **planner:** dashboards, forecasts, analytics, routes;
  - **driver:** their own route and pickups.

## Results (held-out last 60 days)

| Model | MAE (kg/bin/day) | R² |
| --- | --- | --- |
| Naive: same day last week | 11.63 | 0.824 |
| Ridge regression | 9.35 | 0.896 |
| Random forest | 9.26 | 0.899 |
| **Gradient boosting (selected)** | **8.88** | **0.907** |

| Days ahead | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MAE (kg) | 8.9 | 9.0 | 9.3 | 9.4 | 9.6 | 9.8 | 10.0 |
| 80% range coverage | 79% | 80% | 82% | 82% | 83% | 83% | 82% |

- **Overflow alerts:** at 50% risk, alerts catch most overflows; precision and recall are on the Model Insights page.
- **Known limitation:** the risk is somewhat overstated in the 30–70% band (the reliability chart shows it). Calibration fitted on the 30-day validation window did not improve the score, so the raw risk is used.

## Run locally

Requirements: Python 3.11+ and Node 20+.

```bash
pip install -r requirements.txt
```

1. Train. A trained model is committed, so this is only needed after changing data or code. Run from `wastewise/`; it takes about 4 minutes:

```bash
python -m ml.training.train
```

2. Start the API. On first start it applies migrations, seeds the database from `ml/datasets` and creates demo users:

```bash
cd backend && uvicorn main:app --reload --port 8010
```

3. Start the dashboard. Vite proxies `/api` to port 8010:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5190. Use **Try the demo**, create an account, or sign in with a demo account; the demo accounts (admin, planner, two drivers) and their passwords are in `backend/app/database/seed_users.py`. Before anyone else can reach the app, change those passwords (or set the `DEMO_*_PASSWORD` variables) and set `DEMO_LOGIN=false`.

### Configuration

All settings are environment variables; see `backend/.env.example`. The main ones:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | SQLite file | Database |
| `WASTEWISE_SECRET` | random key in `backend/.wastewise_secret` | Signs sign-in tokens; set it in production |
| `WEATHER_PROVIDER` | `openmeteo` | `off` uses recent weather only |
| `ROUTING_PROVIDER` / `OSRM_URL` | `osrm` / public demo server | `straight` skips road routing; point `OSRM_URL` at your own server for production |
| `RETRAIN_EVERY_HOURS` | `0` | Scheduled retraining from the database |
| `REGISTRATION_MODE` | `open` | `open` (instant access), `approval` (admin approves) or `off` |
| `DEMO_LOGIN` | `true` | One-click demo sign-in on the login page |
| `SMTP_*`, `ALERT_EMAIL_*`, `ALERT_WEBHOOK_URL` | off | Alert digest delivery |

### Tests

```bash
cd backend && python -m pytest tests -q
```

```bash
cd frontend && npm test
```

CI (`.github/workflows/ci.yml`) runs both test suites and the production build on every push and pull request.

## Run with Docker

```bash
docker compose up --build
```

- Dashboard: http://localhost:8080. API docs: http://localhost:8010/docs.
- If those ports are taken (for example by a local dev server), pick others: `API_PORT=8011 WEB_PORT=8081 docker compose up --build`.
- PostgreSQL holds the data. The trained model and the road-distance cache live in named volumes, so retraining survives restarts.

## Using real data

The bundled data is **synthetic**: 120 bins in 8 fictional zones placed on a map of Bengaluru, simulated over one year. To use real sensor exports:

```bash
python -m ml.datasets.import_data --zones zones.csv --bins bins.csv --readings readings.csv --check-only
```

The importer lists any problems: missing columns, unknown bin IDs, too little history and so on. Without `--check-only` it backs up the synthetic files and installs yours. Then retrain, and delete `backend/wastewise.db` so the API reseeds. The required columns are listed at the top of `ml/datasets/import_data.py`.

## Project structure

```
wastewise/
├── frontend/src/
│   ├── pages/        Dashboard, Bins, Forecasts, RoutePlanner, Driver, Analytics, ModelInsights, Users, Login
│   ├── components/   Sidebar, Topbar (date picker, alerts, user menu), BinMap, Gauge, StatCard…
│   ├── charts/       Recharts components + theme-aware palette
│   ├── hooks/        useApi, useAuth, useTheme
│   ├── services/     api.js (auth, as-of date)
│   └── test/         Vitest tests
├── backend/
│   ├── main.py       app, role wiring, startup (migrations, seeding, scheduler)
│   ├── app/routes/   auth, users, zones, bins, predictions, collection_routes, collections, alerts, analytics, model_info
│   ├── app/services/ prediction, weather, routing engine (OSRM), route solver (OR-Tools), alerts, model ops, analytics
│   ├── app/models/   Zone, Bin, Reading, User, CollectionEvent
│   ├── migrations/   Alembic revisions
│   └── tests/        pytest
├── ml/
│   ├── datasets/            generator, importer, CSVs
│   ├── preprocessing/       cleaning; loading from CSV or the database
│   ├── feature_engineering/ horizon-aware features (shared with the API)
│   ├── training/            selection, per-horizon quantile models, conformal ranges, risk calibration
│   ├── evaluation/          metrics and overflow-risk maths
│   └── saved_models/
├── notebooks/
├── .github/workflows/ci.yml
└── docker-compose.yml
```

## API overview

Every data endpoint accepts `?as_of=YYYY-MM-DD` to answer as if that were the latest day. `/api/health` returns the valid range. All endpoints except health and login need a `Bearer` token from `POST /api/auth/login`.

| Method | Path | Roles |
| --- | --- | --- |
| POST | `/api/auth/login`, `/api/auth/register`, `/api/auth/demo`, GET `/api/auth/me` | all (register and demo are public) |
| GET/POST/DELETE | `/api/users`, POST `/api/users/{id}/approve` | admin |
| GET | `/api/zones`, `/api/bins`, `/api/bins/{id}` | all |
| POST | `/api/bins/readings` | admin, planner |
| GET | `/api/predictions` (next day, with actuals and accuracy when known), `/api/predictions/{bin_id}?days=7` | admin, planner |
| POST | `/api/predictions/what-if` | admin, planner |
| GET | `/api/routes/optimize?threshold_pct=&trucks=&trips=&shift_hours=` | all |
| GET/POST/DELETE | `/api/collections` (pickups) | all (drivers undo only their own) |
| GET | `/api/alerts`, POST `/api/alerts/send` | planners read, admin sends |
| GET | `/api/analytics/*` | admin, planner |
| GET | `/api/model/metrics`, `/evaluation`, `/drift`, `/retrain/status` | admin, planner |
| POST | `/api/model/retrain`, `/api/model/reload` | admin |
