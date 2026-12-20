<div align="center">

# WasteWise

### Smart-city waste forecasting and collection routing, from sensor to truck

Forecasts every smart bin's fill level up to 7 days ahead, flags bins likely to overflow, and sends trucks only to the bins that need emptying.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.9-F7931E?logo=scikitlearn&logoColor=white)
![OR-Tools](https://img.shields.io/badge/Google%20OR--Tools-routing-4285F4?logo=google&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-34%20passing-2e9d4c)

![WasteWise dashboard](docs/screenshots/02-dashboard.jpg)

</div>

## Highlights

| | |
| --- | --- |
| **44% shorter collection routes** | 92 km instead of 166 km a day, by visiting only the bins forecast to be nearly full. Saves about 26 L of diesel and 69 kg of CO₂ per day. |
| **24% more accurate than a naive forecast** | 8.9 kg mean absolute error per bin per day (R² 0.91), against 11.6 kg for "same day last week". |
| **Catches 92% of overflows a day ahead** | Alerts at 50% risk, with 80% precision, on 60 days of data the model never saw. |
| **Uncertainty you can trust** | 80% forecast ranges cover 79–83% of real outcomes at every horizon from 1 to 7 days. |

**End to end:** a data pipeline, an ML training system with honest evaluation, a FastAPI backend with authentication and roles, a vehicle-routing optimiser on real road distances, a React dashboard, a mobile-friendly crew app, migrations, 34 automated tests, CI, and a one-command Docker deployment.

> **About the data:** the city data is a realistic **synthetic** simulation of 120 IoT bins across 8 zones of Bengaluru over one year, because no public dataset of this kind exists. It is built so that real sensor exports can replace it with one command (see [Using real data](#using-real-data)).

---

## Try it in 60 seconds

```bash
git clone <this-repo> wastewise && cd wastewise
docker compose up --build
```

Open **http://localhost:8080** and click **Try the demo → Admin, Planner or Driver**. No setup is needed: the database is seeded and a trained model is included.

<details>
<summary>Run without Docker</summary>

```bash
pip install -r requirements.txt
cd backend && uvicorn main:app --reload --port 8010     # API (seeds itself on first start)
cd frontend && npm install && npm run dev                # dashboard on http://localhost:5190
```

</details>

---

## Screenshots

| | |
| --- | --- |
| ![Sign in](docs/screenshots/01-sign-in.jpg) | ![Forecast vs actual](docs/screenshots/03-forecast-vs-actual.jpg) |
| **Sign in and register.** Instant sign-up, plus one-click demo accounts. | **Forecast vs actual.** Pick any past day and see how each forecast compared with what the sensors measured. |
| ![Route planner](docs/screenshots/04-route-planner.jpg) | ![Crew route](docs/screenshots/05-crew-route.jpg) |
| **Route planner.** OR-Tools routing on real road distances across 3 trucks and 2 depots, compared with visiting every bin. | **Crew view.** A driver's stops in order, with directions and one-tap "Collected". |
| ![Model insights](docs/screenshots/06-model-insights.jpg) | ![Bin monitor](docs/screenshots/07-bin-monitor.jpg) |
| **Model insights.** Accuracy by days ahead, a reliability chart, drift check, one-click retraining. | **Bin monitor.** Every sensor on a live map, with each bin's fill history. |
| ![Analytics](docs/screenshots/08-analytics.jpg) | ![Light mode](docs/screenshots/09-light-mode.jpg) |
| **Analytics.** Daily trends by waste stream, weekly rhythm by zone type, seasonality. | **Light mode.** Every page, every chart. |

<p align="center"><img src="docs/screenshots/10-mobile-crew.jpg" width="300" alt="Crew view on a phone"><br><em>The crew view works on a phone.</em></p>

---

## What it does

**For planners and city operations**
- **7-day forecasts for every bin**, each with an 80% range and the chance the bin overflows.
- **"Collect next" list** ranked by overflow risk, with a plain-language action for each bin: Collect today, Collect within 24h, Monitor.
- **Route planner:** choose a fill threshold, number of trucks, capacity, trips and shift length. It returns optimised routes on the real road network, with distance, fuel and CO₂ saved.
- **Time travel:** a date picker rewinds the whole app to any past day. Forecasts made "back then" are shown beside what really happened.
- **Weather-aware:** live Open-Meteo forecasts for upcoming days, and recorded weather when back-testing.
- **Alerts:** likely overflows, silent sensors and model drift. An optional email or webhook digest can be sent.
- **Analytics, CSV export, and a what-if simulator** ("how much waste would a market bin get on a rainy holiday?").

**For collection crews**
- Their truck's stops in driving order, one-tap **Collected**, directions to the next stop, and progress. Works on a phone.

**For administrators**
- Users and roles (admin, planner, driver), approval of new sign-ups when enabled, a drift monitor, and **one-click retraining** from live data with hot-reload.

---

## How it works

```mermaid
flowchart LR
    S["Smart-bin sensors<br/>(daily fill readings)"] --> DB[("PostgreSQL / SQLite")]
    DB --> TRAIN["Training pipeline<br/>clean → features → model selection<br/>7 horizon models + quantiles<br/>conformal ranges + risk calibration"]
    TRAIN --> MODEL[("Model bundle")]
    MODEL --> API["FastAPI<br/>forecasts · risk · routing<br/>auth · alerts · model ops"]
    DB --> API
    WX["Open-Meteo<br/>weather"] --> API
    OSRM["OSRM<br/>road network"] --> API
    API --> DASH["React dashboard<br/>planners & admins"]
    API --> CREW["Crew view<br/>drivers"]
    CREW -- "pickups" --> API
    API -- "retrain from live data" --> TRAIN
```

### 1. Data and cleaning
Daily readings per bin (fill level, kg added, pickups, overflows, weather, holidays). The cleaning step:

- removes duplicate sensor transmissions;
- drops spikes larger than 3.5× the bin's rolling median;
- interpolates gaps.

At forecast time, missing days are filled per bin so that one late sensor can never shift other bins' features.

### 2. Forecasting model
- **Features, built from what is known the evening before:** lags of 1, 2, 7 and 14 days; 7- and 28-day rolling means and spread; an exponentially weighted mean; the same weekday over the last 4 weeks; calendar (weekday, season, holidays, festival season, local events); weather; bin and zone attributes. The same feature code runs in training and in the API, so there is no training/serving skew.
- **Model selection:** ridge regression, random forest and gradient boosting are compared against two naive baselines on a strict **time-based split** (the last 60 days are held out).
- **Direct multi-horizon forecasting:** a separate model for each of 1–7 days ahead, so errors don't compound the way a model fed its own predictions does.
- **Uncertainty:**
  - 10th and 90th percentile (quantile) models for each horizon;
  - then **split-conformal calibration** on a 30-day validation window, so the "80% range" really contains about 80% of outcomes.
- **Overflow risk:** the probability that tomorrow's waste exceeds the bin's free space, from a split-normal fitted to the quantiles. Platt, isotonic and no calibration are compared on validation data, and the best is used.

### 3. Route optimisation
- **Which bins:** those forecast at or above a fill threshold, or with high overflow risk.
- **Road distances:** a depot-to-bin matrix from **OSRM**, fetched in blocks and cached on disk because bins don't move.
- **Solver:** a capacitated vehicle-routing problem solved with **Google OR-Tools** (guided local search) under these constraints:
  - truck capacity;
  - shift length (driving time plus a few minutes per stop);
  - several trips per truck with unloading in between;
  - two depots;
  - a span cost that balances work across crews.
- **Fallbacks:** if OSRM is unreachable, straight-line distances; if OR-Tools is missing, a sweep + nearest-neighbour + 2-opt heuristic.
- **Stable for drivers:** plans are cached, so a crew sees the same stop order every time they refresh.

---

## Results

Measured on the held-out last 60 days (7,200 bin-days the models never saw).

| Model | MAE (kg / bin / day) | R² | wMAPE |
| --- | --- | --- | --- |
| Naive: same day last week | 11.63 | 0.824 | 18.0% |
| Naive: 7-day mean | 12.65 | 0.806 | 19.6% |
| Ridge regression | 9.35 | 0.896 | 14.5% |
| Random forest | 9.26 | 0.899 | 14.3% |
| **Gradient boosting (selected)** | **8.88** | **0.907** | **13.7%** |

| Days ahead | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MAE (kg) | 8.9 | 9.0 | 9.3 | 9.4 | 9.6 | 9.7 | 10.0 |
| 80% range coverage | 79% | 80% | 82% | 82% | 83% | 83% | 83% |

**Overflow alerts** (risk ≥ 50%, bins not emptied that morning): **92% recall, 80% precision** (504 caught, 43 missed, 124 false alarms).

**Routing** (default plan, 75% threshold, 3 trucks): **92.5 km against 166.5 km** for a fixed route visiting every bin, **−44.5%**.

**A known limitation, reported honestly:** the reliability chart shows the overflow risk is somewhat **overstated in the 30–70% band**. Platt and isotonic calibration fitted on the 30-day validation window did not beat the raw risk on held-out data, so the raw risk is used, and the chart says so in the app.

---

## Engineering highlights

- **No leakage, no skew:**
  - strictly time-based train / validation / test splits;
  - one shared feature module for training and serving;
  - forecasts for a past day use only data available on that day.
- **Time travel across the stack:** every data endpoint takes `?as_of=YYYY-MM-DD`, which powers back-testing and the "forecast vs actual" view.
- **Robust to messy sensors:** a single early reading can't move the city's "latest day", and gaps are filled per bin before features are computed. A regression test covers this.
- **Authentication and roles:** JWT tokens and bcrypt passwords. Roles are enforced on the server (admin / planner / driver), with open or approval-based registration and a password-free demo sign-in that can be switched off.
- **Model operations:**
  - background or scheduled retraining from the live database;
  - atomic model swaps with hot-reload;
  - a drift check on unseen data;
  - the scikit-learn version is recorded with the model, and a mismatch is flagged.
- **Database migrations** with Alembic. Existing databases are detected and upgraded in place.
- **Graceful degradation:** weather, road distances and the solver each have a fallback, and the UI shows which source was used.
- **Frontend quality:**
  - pages load on demand and vendor code is split into chunks;
  - a colour-blind-checked chart palette, and status never shown by colour alone;
  - dark and light themes, responsive down to phones.
- **Tests and CI:** 23 API tests (pytest) and 11 UI tests (Vitest + Testing Library). GitHub Actions runs both, plus the production build.
- **Docker:** PostgreSQL, API and nginx-served frontend, with volumes for the model and the routing cache. Verified end to end.

---

## Tech stack

| Layer | Technologies |
| --- | --- |
| Machine learning | Python, pandas, NumPy, scikit-learn (HistGradientBoosting, quantile loss, isotonic / Platt), SciPy |
| Optimisation | Google OR-Tools (CVRP with capacity, time and disjunctions), OSRM road network |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PyJWT, bcrypt |
| Data | PostgreSQL (Docker) or SQLite (local) |
| Frontend | React 19, React Router, Vite, Recharts, Leaflet, Lucide icons |
| Quality | pytest, Vitest, Testing Library, GitHub Actions |
| Delivery | Docker Compose, nginx |
| External APIs | Open-Meteo (weather), OSRM (routing); both optional, with fallbacks |

---

## Project structure

```
wastewise/
├── ml/
│   ├── datasets/            synthetic city generator, real-data importer, CSVs
│   ├── preprocessing/       cleaning; loading from CSV or the live database
│   ├── feature_engineering/ horizon-aware features (shared with the API)
│   ├── training/            model selection, per-horizon quantile models, conformal ranges, risk calibration
│   ├── evaluation/          metrics, overflow-risk maths
│   └── saved_models/        trained bundle + metrics + evaluation report
├── backend/
│   ├── main.py              app, role wiring, startup (migrations, seeding, scheduler)
│   ├── app/routes/          auth, users, zones, bins, predictions, routes, pickups, alerts, analytics, model
│   ├── app/services/        prediction, weather, OSRM engine, OR-Tools solver, alerts, model ops, analytics
│   ├── app/models/          Zone, Bin, Reading, User, CollectionEvent
│   ├── migrations/          Alembic revisions
│   └── tests/               pytest
├── frontend/src/
│   ├── pages/               Dashboard, Bins, Forecasts, RoutePlanner, Driver, Analytics, ModelInsights, Users, Login
│   ├── components/          Sidebar, Topbar, BinMap, Gauge, CityIllustration, StatCard…
│   ├── charts/              Recharts components + theme-aware palette
│   ├── hooks/ services/     auth, theme, data fetching, API client
│   └── test/                Vitest
├── notebooks/               exploratory analysis and model evaluation
├── docs/screenshots/
├── .github/workflows/ci.yml
└── docker-compose.yml
```

---

## Configuration

All settings are environment variables; `backend/.env.example` lists them all.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | SQLite file | Database |
| `WASTEWISE_SECRET` | random, generated | Signs sign-in tokens (32+ characters) |
| `REGISTRATION_MODE` | `open` | `open` (instant access), `approval` (admin approves) or `off` |
| `DEMO_LOGIN` | `true` | One-click demo sign-in; set `false` wherever real data is involved |
| `WEATHER_PROVIDER` | `openmeteo` | `off` uses recent weather only |
| `ROUTING_PROVIDER` / `OSRM_URL` | `osrm` / public demo server | `straight` skips road routing; use your own OSRM server in production |
| `RETRAIN_EVERY_HOURS` | `0` | Scheduled retraining from the database |
| `SMTP_*`, `ALERT_EMAIL_*`, `ALERT_WEBHOOK_URL` | off | Alert digest delivery |
| `API_PORT` / `WEB_PORT` | `8010` / `8080` | Docker host ports |

Demo accounts and their passwords are in `backend/app/database/seed_users.py`. Change them before deploying anywhere shared.

## Tests

```bash
cd backend && python -m pytest tests -q
```

```bash
cd frontend && npm test
```

## Retraining

```bash
python -m ml.training.train               # from ml/datasets (about 4 minutes)
python -m ml.training.train --source db   # from the live database
```

Admins can also click **Retrain now** on the Model Insights page. The running API swaps in the new model when training finishes.

## Using real data

```bash
python -m ml.datasets.import_data --zones zones.csv --bins bins.csv --readings readings.csv --check-only
```

The importer validates the files: required columns, unknown bins, enough history and so on. Without `--check-only` it backs up the synthetic data and installs yours. Then retrain, and delete `backend/wastewise.db` so the API reseeds.

## API overview

Interactive docs are served at `/docs`. Every data endpoint accepts `?as_of=YYYY-MM-DD`. Everything except health, login, register and demo needs a `Bearer` token.

| Method | Path | Roles |
| --- | --- | --- |
| POST | `/api/auth/login`, `/api/auth/register`, `/api/auth/demo` · GET `/api/auth/me` | public / all |
| GET · POST · DELETE | `/api/users`, POST `/api/users/{id}/approve` | admin |
| GET | `/api/zones`, `/api/bins`, `/api/bins/{id}` | all |
| GET | `/api/predictions` (with actuals and accuracy for past days), `/api/predictions/{bin_id}?days=7` | admin, planner |
| POST | `/api/predictions/what-if`, `/api/bins/readings` | admin, planner |
| GET | `/api/routes/optimize?threshold_pct=&trucks=&trips=&shift_hours=` | all |
| GET · POST · DELETE | `/api/collections` (pickups) | all |
| GET / POST | `/api/alerts`, `/api/alerts/send` | planner / admin |
| GET | `/api/analytics/*`, `/api/model/metrics`, `/evaluation`, `/drift` | admin, planner |
| POST | `/api/model/retrain`, `/api/model/reload` | admin |

---

## What I'd build next

- **Real deployment data:** swap the simulation for a city's sensor feed through the importer, then re-evaluate.
- **Better risk calibration:** calibrate on a longer, rolling window to fix the mid-range over-confidence.
- **Live traffic and time windows** in routing (market hours, school zones), and re-planning during a shift.
- **Push notifications** to crews, and offline support in the crew view.

---

<div align="center">

Built end to end by Rohit Kumar Dubey: data simulation, ML, optimisation, backend, frontend, testing and deployment.

[LinkedIn](https://www.linkedin.com/in/rohit-dubeytech/) · [Email](mailto:rohitdubey0601@gmail.com) · [Portfolio](https://rohitportfolio6.netlify.app/)

</div>
