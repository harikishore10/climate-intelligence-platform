"""Live climate inference pipeline module."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from src.data.ingestion.air_quality import AirQualityApiAdapter
from src.data.ingestion.base import IngestionError
from src.data.ingestion.weather import WeatherApiAdapter
from src.data.preprocessing import preprocess
from src.features.baseline import BaselineSummary, calculate_baseline
from src.intelligence.climate_state import ClimateState, build_climate_state
from src.intelligence.impact import assess_impacts
from src.intelligence.risk import calculate_risk
from src.ml.anomaly import detect_anomalies, load_anomaly_model
from src.ml.forecasting import load_model, predict
from src.ml.multi_step_forecasting import recursive_temperature_forecast
from src.pipeline.buffer import HistoricalBuffer
from src.schemas.climate_schema import ClimateRecord

logger = logging.getLogger(__name__)


class LiveClimatePipeline:
    """Live climate pipeline executing end-to-end ingestion, ML, risk, and impact inference."""

    def __init__(
        self,
        weather_adapter: Optional[WeatherApiAdapter] = None,
        aq_adapter: Optional[AirQualityApiAdapter] = None,
        baseline_summary: Optional[BaselineSummary] = None,
        forecast_model_bundle: Optional[Any] = None,
        anomaly_model_bundle: Optional[Any] = None,
        historical_buffer: Optional[HistoricalBuffer] = None,
        auto_load_models: bool = True,
    ) -> None:
        self.weather_adapter = weather_adapter or WeatherApiAdapter()
        self.aq_adapter = aq_adapter or AirQualityApiAdapter()
        self.baseline_summary = baseline_summary
        self.forecast_model_bundle = forecast_model_bundle
        self.anomaly_model_bundle = anomaly_model_bundle
        self.buffer = historical_buffer or HistoricalBuffer()

        if auto_load_models:
            if self.forecast_model_bundle is None:
                f_path = Path("results/forecasting/forecast_model.pkl")
                if f_path.exists():
                    try:
                        self.forecast_model_bundle = load_model(f_path)
                    except Exception as err:
                        logger.warning("Failed to auto-load forecast model bundle: %s", err)
                        self.forecast_model_bundle = None

            if self.anomaly_model_bundle is None:
                a_path = Path("results/anomaly/isolation_forest.pkl")
                if a_path.exists():
                    try:
                        self.anomaly_model_bundle = load_anomaly_model(a_path)
                    except Exception as err:
                        logger.warning("Failed to auto-load anomaly model bundle: %s", err)
                        self.anomaly_model_bundle = None

    def run(
        self,
        latitude: float,
        longitude: float,
        location_name: str = "LiveLocation",
        **kwargs: Any,
    ) -> ClimateState:
        """Run the end-to-end live climate inference pipeline."""

        # Step 1: Ingest Weather Data
        weather_record: Optional[ClimateRecord] = None
        weather_error: Optional[str] = None

        try:
            weather_record = self.weather_adapter.fetch_and_normalize(
                latitude, longitude, location_name=location_name, **kwargs
            )
        except (IngestionError, Exception) as err:
            weather_error = str(err)

        if weather_record is None:
            # Weather ingestion failed: return degraded ClimateState
            now_iso = datetime.now(timezone.utc).isoformat()
            return build_climate_state(
                location=location_name,
                status="DEGRADED",
                risk_assessment={
                    "timestamp": now_iso,
                    "overall_score": 0.0,
                    "overall_level": "UNKNOWN",
                    "explanation": f"Pipeline degraded due to weather ingestion failure: {weather_error}",
                },
                impact_assessment={
                    "timestamp": now_iso,
                    "overall_impact_level": "UNKNOWN",
                    "summary": f"Impact assessment unavailable: {weather_error}",
                    "impacts": [],
                },
            )

        # Step 2: Ingest Air Quality Data (optional component)
        final_record = weather_record
        is_aq_fresh = True

        try:
            raw_aq = self.aq_adapter.fetch_raw(latitude, longitude, **kwargs)
            final_record = self.aq_adapter.merge_into_record(weather_record, raw_aq)
        except (IngestionError, Exception):
            is_aq_fresh = False

        # Step 3: Append live observation to historical buffer & preprocess
        self.buffer.add_observation(final_record)
        history_df = self.buffer.get_as_dataframe()
        current_df = preprocess([final_record.to_dict()])

        # Step 4: Baseline Lookup / Calculation
        baseline = self.baseline_summary
        if baseline is None:
            baseline = calculate_baseline(history_df if not history_df.empty else current_df)

        # Step 5: Forecasting Inference (if model bundle available and sufficient history exists)
        forecast_df: Optional[pd.DataFrame] = None
        if self.forecast_model_bundle is not None and self.buffer.has_sufficient_history():
            try:
                fc_result = recursive_temperature_forecast(
                    self.forecast_model_bundle, history_df, horizon=24
                )
                forecast_df = fc_result.forecast
            except Exception as err:
                logger.warning("Live forecasting inference failed: %s", err)
                forecast_df = None

        # Step 6: Anomaly Detection (Statistical + Isolation Forest ML if available)
        anomaly_df: Optional[pd.DataFrame] = None
        try:
            anomaly_df = detect_anomalies(
                current_df, baseline=baseline, model_bundle=self.anomaly_model_bundle
            )
        except Exception as err:
            logger.warning("Anomaly detection inference failed: %s", err)
            anomaly_df = None

        # Step 7: Risk Assessment
        risk_assessment = calculate_risk(
            final_record,
            baseline=baseline,
            anomaly_data=anomaly_df,
            forecast_data=forecast_df,
        )

        # Step 8: Impact Assessment
        impact_assessment = assess_impacts(risk_assessment)

        # Step 9: ClimateState Aggregation
        resolved_status = "FRESH" if is_aq_fresh else "PARTIAL"

        return build_climate_state(
            observation=final_record,
            baseline=baseline,
            forecast_24h=forecast_df,
            anomaly_results=anomaly_df,
            risk_assessment=risk_assessment,
            impact_assessment=impact_assessment,
            location=location_name,
            status=resolved_status,
        )
