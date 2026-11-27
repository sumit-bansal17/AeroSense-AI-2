# AeroSense AI

A local, AI-powered drone environmental monitoring and gas response forecasting system. AeroSense AI turns telemetry CSVs into a mission archive, sensor comparisons, GPS overlays, configurable alerts, forecasts and downloadable reports.

Environmental measurements are easier to interpret when sensor activity can be traced to a specific time and location. This implementation links every reading to a distinct flight and uses measurable, reproducible forecasts to demonstrate how a telemetry platform can support that workflow.

![Live dashboard with seeded flight telemetry](outputs/AeroSense-dashboard.png)

## Architecture

```mermaid
flowchart LR
  G[Synthetic flight generator] --> R[Raw mission CSVs]
  R --> V[CSV validation and cleaning]
  V --> B[(SQLite or PostgreSQL)]
  V --> C[Cleaned dataset]
  C --> M[Flight-disjoint training]
  M --> W[Versioned Joblib models]
  W --> A[FastAPI]
  B <--> A
  A <--> U[React dashboard]
  A --> P[CSV and PDF reports]
  U --> O[OpenStreetMap tiles]
```

React, Vite, Tailwind CSS, React Router, Recharts, React Leaflet, Axios, and Lucide power the frontend. FastAPI, SQLAlchemy, Pydantic, Pandas, NumPy, ReportLab, and Uvicorn power the backend. Scikit-learn, XGBoost, and Joblib handle model training and inference.

## Windows setup

Install Python 3.11+ and a supported Node.js release (20 or newer). Run the setup and launch scripts from the project root.

```powershell
.\setup.bat
.\start.bat
```

The setup generates the raw and cleaned CSVs, inserts 36 missions, and trains/evaluates 60 configurations on CPU. Training time depends on CPU and storage. Rerunning the seed skips existing synthetic missions and completed initial model training.

### Manual PowerShell setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe generate_dataset.py
.\.venv\Scripts\python.exe seed_database.py
```

Run the backend and frontend in separate terminals.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
npm.cmd --prefix frontend run dev
```

Open the [dashboard](http://localhost:5173) or [Swagger UI](http://localhost:8000/docs). The Vite dev server proxies requests to FastAPI. The production build writes `frontend/dist`. Serve it with SPA history fallback and proxy `/api` to FastAPI, or set `VITE_API_URL` at frontend build time. Frontend cross-origin requests are allowed from the local dashboard origins by default.

SQLite initializes automatically. For optional PostgreSQL, run `docker compose up -d postgres`, copy `.env.example` to `.env`, uncomment the database URL and run the seed. A local PostgreSQL server with matching connection settings also works. Docker is unnecessary for SQLite.

## Dataset and cleaning

The generator produces 36,000 observations from 36 flights on a 10-second grid. Each scenario combines location, mission time, repeated GPS paths, altitude, environmental drift and a localized plume. Battery usage is simulated over each extended-endurance flight. See [dataset description](data/DATASET_DESCRIPTION.md) for units, ranges, injected anomalies and cleaning decisions. Mission metadata includes the scenario, location, start and duration.

Upload one UTF-8 CSV per mission. Headers must supply timestamp, GPS coordinates, and at least one supported sensor. Common aliases such as `Lat`, `Lng`, `DateTime`, and `MQ-135` are recognized. Repeated timestamps are removed, invalid GPS rows are excluded, and impossible sensor measurements become missing. Range-valid spikes can remain flagged for review. Raw generated files are preserved independently of the cleaned dataset. CSV downloads export cleaned measurements.

## Forecasting

Five targets (MQ-4, MQ-7, MQ-135, MQ-2, temperature) × four direct horizons × three regressors produce 60 model configurations. Right-closed, right-labeled bins align observations to 10-second grid points. Five, 15, 30 and 60 minutes correspond to 30, 90, 180, and 360 steps. The models use origin and prior values, rolling statistics, and time-of-day features. They require no future covariate measurements.

Flights are sorted by starting timestamp. The 36-flight dataset splits into 24 train, five validation, and seven test missions. Missing target labels are excluded. Past-only forward filling fills short gaps, and fitted imputation uses training medians for remaining missing feature values. Linear Regression uses training-fitted scaling. Validation RMSE ranks algorithms within each target and horizon. Test MAE, MSE, RMSE, and R² are reported independently alongside persistence.

Actual evaluation results, partition IDs, evaluation samples, and feature importance are recorded in [models/metrics.json](models/metrics.json). Figures are generated under `reports/evaluation/`. `train_models.py` retrains all configurations and regenerates those plots. The Prediction Studio can retrain selected configurations using flights labeled synthetic. A forecast estimates a single selected future timestamp.

### Initial held-out results

Each entry is test RMSE for the validation-selected regressor / persistence. MQ values use unitless response scores. Temperature uses °C.

| Target | 5 min | 15 min | 30 min | 60 min |
| --- | ---: | ---: | ---: | ---: |
| MQ-4 | 18.765 / 21.642 | 26.870 / 33.758 | 29.429 / 38.217 | 30.500 / 36.758 |
| MQ-7 | 12.956 / 14.957 | 18.256 / 22.459 | 20.552 / 25.941 | 21.829 / 25.572 |
| MQ-135 | 21.049 / 25.382 | 30.724 / 38.338 | 34.614 / 43.502 | 36.254 / 42.391 |
| MQ-2 | 18.844 / 22.515 | 26.700 / 34.081 | 30.132 / 38.932 | 30.984 / 37.951 |
| Temperature | 0.251 / 0.286 | 0.477 / 0.464 | 0.876 / 0.799 | 1.633 / 1.465 |

The selected regressors improved test RMSE on all 16 MQ target/horizon pairs and the five-minute temperature forecast. Persistence had lower test RMSE for the other three temperature horizons.

## Database and API

| Table | Contents |
| --- | --- |
| flights | Independent mission ID, unique source SHA-256, name, location, duration, path distance |
| sensor_readings | Flight-linked UTC and elapsed time, GPS, sensors, outlier flag |
| trained_models | Model ID, immutable artifact version reference, split and metrics |
| predictions | Flight-linked persisted forecast and model version |
| alert_configurations | Warning and critical thresholds per sensor |
| alerts | Flight-linked threshold crossing with timestamp and GPS |

Deleting a flight cascades to readings, alerts and stored predictions. Configuration updates rebuild alert history for the selected sensor in a transaction. Raw uploaded content is validated in memory and filename paths are stripped.

| API group under `/api/v1` | Operations |
| --- | --- |
| `/flights` | List, search, and paginate · POST `/preview` and `/upload` · GET/DELETE `/{id}` · GET `/{id}/readings` |
| `/analytics` | GET `/summary`, `/sensors`, and `/combined` with repeated `ids`, alignment mode, sensor and optional UTC bounds |
| `/gps` | GET `/combined` with repeated `ids` and sensor |
| `/ml` | GET `/models` and `/predictions` · POST `/train` and `/predict` |
| `/alerts` | GET `/configs`, PUT `/configs/{sensor}`, GET `/recent` |
| `/reports` | GET `/flight/{id}/csv`, `/flight/{id}/pdf`, `/environment/pdf`, `/models/pdf`, `/predictions/{id}/csv` |

## Tests and notebook

```powershell
.\.venv\Scripts\python.exe -m pytest
npm.cmd --prefix frontend run build
```

Open `notebooks/AeroSense_ML_Analysis.ipynb` with a Jupyter-compatible editor and the project’s Python interpreter. If using JupyterLab, install it into the virtual environment before opening the notebook.

## Limits and future work

Synthetic values and configurable thresholds are educational. Synthetic test scores do not establish real-world accuracy. The demonstrator counts critical flight/timestamp combinations on the dashboard. The map shows the 20 strongest threshold-crossing samples per flight and sensor, which can include neighboring samples from a single plume. Routes and line charts are downsampled for rendering while statistics use all filtered records. Leaflet overlays work offline and OpenStreetMap base tiles require internet. The environmental PDF summarizes the latest five missions. The service is intended for trusted, local use. Field calibration, geo-clustered hotspots, access control, uncertainty intervals, and validation on independent real flights would extend the project.

## Reference and attribution

Concept and feature reference by sumit-bansal17, reviewed at commit `1143c1f`. The original React interface has separate upload, flight history, combined analytics, GPS, model performance, alert, report, and settings routes. Its FastAPI v1 services use named sensor aliases, hashes, and per-flight storage. Its database includes an Alembic schema for PostgreSQL with SQLite support. Its ML code uses lagged and rolling features, a chronological 80/20 split, and recursive prediction. AeroSense AI implements the requested workflows with fresh telemetry and independent code, and evaluates direct forecasts using separate validation and test flights. The inspected reference tree contained no license file. [Original AeroSense-AI repository](https://github.com/sumit-bansal17/AeroSense-AI)
