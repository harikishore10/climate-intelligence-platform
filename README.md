# Climate AI Intelligence Platform

An end-to-end **AI/ML Climate Intelligence Platform** that ingests live weather and air-quality telemetry, detects environmental anomalies, forecasts 24-hour temperature trajectories, assesses multi-hazard climate risks, evaluates sector-level disruptions, and visualizes insights through a FastAPI service and interactive Streamlit dashboards.

---

## Architecture Overview

```text
Live APIs (OpenWeatherMap / WeatherAPI / Tomorrow.io / Open-Meteo)
        │
        ▼
Ingestion & Normalization (src/data/ingestion/, src/data/preprocessing.py)
        │
        ▼
Historical Buffer & Feature Engineering (src/pipeline/buffer.py, src/features/)
        │
        ├──► ML Forecasting (src/ml/forecasting.py, src/ml/multi_step_forecasting.py)
        │       └─ XGBoost 1h & recursive 24h temperature forecasting
        │
        ├──► ML Anomaly Detection (src/ml/anomaly.py)
        │       └─ Isolation Forest + statistical baseline Z-scores
        │
        ├──► Hazard Risk Engine (src/intelligence/risk.py)
        │       └─ 0–100 scoring (NORMAL → CRITICAL) for heat, flood, drought
        │
        └──► Sector Impact Engine (src/intelligence/impact.py)
                └─ Disruption assessments across agriculture, energy, water,
                   outdoor activity, ecosystems, transport, infrastructure
        │
        ▼
Unified ClimateState (src/intelligence/climate_state.py)
        │
        ├──► FastAPI REST Service (src/api/app.py)  [/api/v1/*]
        ├──► 3D Digital Earth UI (src/frontend/app.py)  [Streamlit + globe.gl + NASA EONET]
        └──► Multi-Page Analytics UI (New folder/app.py)  [10-page Streamlit dashboard]
```

---

## Key Capabilities

- **Multi-Provider Live Ingestion (`src/data/ingestion/`)**: Fetches real-time weather and air-quality observations (`WeatherApiAdapter`, `AirQualityApiAdapter`, `MultiProviderWeatherAdapter`) with schema normalization into `ClimateRecord`.
- **Machine Learning Forecasting (`src/ml/`)**:
  - **1-Hour Forecasting** (`XGBRegressor` in `src/ml/forecasting.py`) using chronological train/validation/test splits to prevent temporal leakage.
  - **24-Hour Recursive Forecasting** (`src/ml/multi_step_forecasting.py`) rolling forward predictions over an hourly historical buffer.
- **Hybrid Anomaly Detection (`src/ml/anomaly.py`)**: Combines scikit-learn `IsolationForest` across 10 environmental variables (`temperature`, `humidity`, `pressure`, `rainfall`, `wind_speed`, `wind_direction`, `aqi`, `pm25`, `pm10`, `soil_moisture`) with baseline Z-score thresholds.
- **Climate Hazard Risk & Sector Impact (`src/intelligence/`)**:
  - Computes transparent 0–100 risk scores and severity bands (`NORMAL`, `LOW`, `MODERATE`, `HIGH`, `CRITICAL`) for `heat`, `flood`, and `drought`.
  - Translates hazard levels into actionable sector impact advisories.
- **Two Frontend Experiences**:
  - **Global Climate Digital Earth** (`src/frontend/app.py`): 3D `globe.gl` interactive Earth visualization with NASA EONET live natural event markers, layer toggles, and intelligence panels.
  - **Climate Intelligence Dashboard** (`New folder/app.py`): 10-page Streamlit app (`Overview`, `Live Monitoring`, `Trends`, `Anomalies`, `Forecast`, `Risk Center`, `Impact`, `Outlook`, `AI Climate Analyst`, `System Health`) with offline/demo fixture fallback.

---

## Project Structure

```text
.
├── src/
│   ├── config.py                    # Provider URLs, failover chain, and API settings
│   ├── api/                         # FastAPI application and /api/v1 routes
│   ├── data/                        # Synthetic data generator, preprocessing, live ingestion
│   ├── experiments/                 # 1h and 24h forecasting evaluation scripts
│   ├── features/                    # Statistical baseline & lag/rolling feature engineering
│   ├── frontend/                    # 3D Digital Earth Streamlit app & globe.gl assets
│   ├── intelligence/                # ClimateState, Risk Engine, Impact Engine
│   ├── ml/                          # XGBoost forecasting & Isolation Forest anomaly models
│   ├── pipeline/                    # LiveClimatePipeline, HistoricalBuffer, scheduler
│   └── schemas/                     # Canonical ClimateRecord schema
├── New folder/                      # 10-page Climate Intelligence Streamlit dashboard
│   ├── app.py
│   ├── config.py
│   ├── requirements.txt
│   ├── data/                        # Backend API client & offline mock engine
│   ├── pages/                       # 10 Streamlit view modules
│   └── ui/                          # Shared styling, charts, and UI components
├── results/                         # Saved model bundles (.pkl), metrics, and sample state
└── tests/                           # Unit and integration test suite
```

---

## Getting Started

### 1. Prerequisites

- Python 3.11+

### 2. Install Dependencies

Core packages used across the backend, ML pipeline, and Streamlit frontends:

```bash
pip install fastapi uvicorn httpx streamlit plotly pandas numpy scikit-learn xgboost scipy requests matplotlib
```

*(You can also reference `New folder/requirements.txt` for the dashboard dependencies.)*

### 3. Run the FastAPI Backend

```bash
uvicorn src.api.app:app --reload --host 127.0.0.1 --port 8000
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

### 4. Run a Frontend

**Option A — 3D Digital Earth Interface:**
```bash
streamlit run src/frontend/app.py
```

**Option B — 10-Page Climate Intelligence Dashboard:**
```bash
streamlit run "New folder/app.py"
```

> **Note:** Both frontends default to `http://127.0.0.1:8000` and automatically fall back to `results/sample_climate_state.json` (or offline fixture mode) when the backend is unavailable.

---

## API Endpoints (`/api/v1`)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service and pipeline health status |
| `GET` | `/api/v1/climate/state` | Unified `ClimateState` for `latitude`, `longitude`, `location` |
| `GET` | `/api/v1/climate/observations` | Latest normalized observation & baseline comparison |
| `GET` | `/api/v1/climate/forecast` | 24-hour temperature forecast trajectory |
| `GET` | `/api/v1/climate/anomalies` | Anomaly detection results & scores |
| `GET` | `/api/v1/climate/risks` | Hazard risk scores (`heat`, `flood`, `drought`) |
| `GET` | `/api/v1/climate/impacts` | Sector-level impact assessments |

---

## Model Evaluation & Experiments

Pre-computed evaluation outputs are stored in `results/`:

- **1-Hour XGBoost Temperature Forecast** (`results/forecasting/metrics.json`, `2,632` test rows):
  - **XGBoost**: MAE `0.653`, RMSE `0.821`, R² `0.910`
  - **Persistence Baseline**: MAE `1.018`, RMSE `1.269`, R² `0.785`
- **24-Hour Recursive Temperature Backtest** (`results/forecasting_24h/metrics.json`, `2,616` prediction rows):
  - **Overall**: MAE `0.662`, RMSE `0.829`, R² `0.908`
- **Anomaly Detection** (`results/anomaly/metrics.json`):
  - **Isolation Forest + Z-score (|z| ≥ 2.5)**: Precision `0.430`, Recall `0.744`, F1 `0.545` (`TP: 128`, `FN: 44`, `FP: 170`)
  - Measured in-sample on synthetic data with injected events, not on real-world labelled anomalies.

Re-run the evaluation experiments:

```bash
python -c "from src.experiments.forecasting_evaluation import run_forecasting_experiment; run_forecasting_experiment()"
python -c "from src.experiments.forecasting_24h_evaluation import run_recursive_24h_backtest; run_recursive_24h_backtest()"
```

---

## Running Tests

Run the full test suite with `unittest` or `pytest`:

```bash
python -m unittest discover -s tests -v
```
