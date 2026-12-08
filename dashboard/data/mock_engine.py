"""Production state adapter for Climate Intelligence Platform.

THIS MODULE NO LONGER GENERATES ANY SYNTHETIC OR RANDOM DATA.

It translates the canonical ClimateState JSON produced by the FastAPI
backend into the page-ready state dictionary consumed by every page
module.  All data originates from the backend API exclusively.
"""

from __future__ import annotations

from typing import Any, Dict, Optional
import pandas as pd
from datetime import datetime


def build_page_state(
    climate_state: Dict[str, Any],
    source_type: str,
    status_msg: Optional[str],
) -> Dict[str, Any]:
    """Convert a ClimateState dict into the page-state dict consumed by all pages.

    Args:
        climate_state: The raw ClimateState JSON dict from the API.
        source_type: 'LIVE_API' | 'FALLBACK_FIXTURE' | 'ERROR'
        status_msg: Error/warning message if backend was unavailable.

    Returns:
        A page_state dict with all pages' data sources pre-computed.
    """
    metadata = climate_state.get("metadata", {})
    observation = climate_state.get("observation") or {}
    baseline = climate_state.get("baseline") or {}
    forecast_list = climate_state.get("forecast_24h") or []
    anomaly_list = climate_state.get("anomaly_results") or []
    risk_data = climate_state.get("risk_assessment") or {}
    impact_data = climate_state.get("impact_assessment") or {}

    # Build forecast DataFrame from the backend list-of-dicts
    df_forecast = _build_forecast_df(forecast_list)

    # Build anomaly DataFrame from the backend list-of-dicts
    df_anomaly = _build_anomaly_df(anomaly_list)

    return {
        # ── provenance ──────────────────────────────────────────────────────
        "source_type": source_type,          # 'LIVE_API' | 'FALLBACK_FIXTURE' | 'ERROR'
        "status_msg": status_msg,            # warning message or None

        # ── ClimateState components (canonical keys) ─────────────────────
        "metadata": metadata,                # timestamp, location, status, model_version, created_at
        "observation": observation,          # pm25 (not pm2_5), temperature, humidity, …
        "baseline": baseline,               # overall + monthly percentiles
        "forecast_list": forecast_list,     # raw list-of-dicts for tables
        "anomaly_list": anomaly_list,       # raw list-of-dicts for tables
        "risk": risk_data,                  # overall_score, overall_level, risks{hazard:{score,level,…}}
        "impact": impact_data,              # overall_impact_level, summary, impacts[{sector,hazard,…}]

        # ── pre-computed DataFrames ──────────────────────────────────────
        "df_forecast": df_forecast,         # indexed by horizon_step
        "df_anomaly": df_anomaly,           # indexed by feature

        # ── shorthand metadata ───────────────────────────────────────────
        "location": metadata.get("location", "Unknown"),
        "pipeline_status": metadata.get("status", "UNKNOWN"),   # FRESH | PARTIAL | DEGRADED
        "model_version": metadata.get("model_version", "—"),
        "timestamp": metadata.get("timestamp", "—"),
        "created_at": metadata.get("created_at", "—"),
        "now": datetime.utcnow(),
    }


def _build_forecast_df(forecast_list: list) -> pd.DataFrame:
    """Build a forecast DataFrame with a horizon_step index."""
    if not forecast_list:
        return pd.DataFrame()
    df = pd.DataFrame(forecast_list)
    if "horizon_step" in df.columns:
        df = df.set_index("horizon_step").sort_index()
    return df


def _build_anomaly_df(anomaly_list: list) -> pd.DataFrame:
    """Build an anomaly DataFrame from the backend list-of-dicts."""
    if not anomaly_list:
        return pd.DataFrame()
    return pd.DataFrame(anomaly_list)
