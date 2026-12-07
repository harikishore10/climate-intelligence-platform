"""Unit and integration tests for live ML model integration, historical buffer, and cold-start handling."""

from __future__ import annotations

import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pandas as pd

from src.data.ingestion.air_quality import AirQualityApiAdapter
from src.data.ingestion.weather import WeatherApiAdapter
from src.data.preprocessing import preprocess
from src.features.baseline import calculate_baseline
from src.features.feature_engineering import create_features
from src.ml.anomaly import IsolationForestBundle, detect_anomalies, load_anomaly_model, train_isolation_forest
from src.ml.forecasting import ForecastModelBundle, load_model, predict, train_model
from src.pipeline.buffer import HistoricalBuffer
from src.pipeline.live_pipeline import LiveClimatePipeline
from src.schemas.climate_schema import ClimateRecord


class TestLiveModelIntegration(unittest.TestCase):
    """Test suite covering model loading, historical buffer, cold-start, and live inference."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.forecast_path = Path("results/forecasting/forecast_model.pkl")
        cls.anomaly_path = Path("results/anomaly/isolation_forest.pkl")

    def test_01_model_artifact_loading(self) -> None:
        """Verify that trained model artifacts exist and load correctly."""
        self.assertTrue(self.forecast_path.exists(), "Forecast model artifact missing")
        self.assertTrue(self.anomaly_path.exists(), "Anomaly model artifact missing")

        f_bundle = load_model(self.forecast_path)
        self.assertIsInstance(f_bundle, ForecastModelBundle)
        self.assertEqual(len(f_bundle.feature_columns), 36)

        a_bundle = load_anomaly_model(self.anomaly_path)
        self.assertIsInstance(a_bundle, IsolationForestBundle)
        self.assertEqual(len(a_bundle.feature_columns), 10)

    def test_02_feature_compatibility(self) -> None:
        """Verify feature engineering outputs match trained model expectations."""
        f_bundle = load_model(self.forecast_path)

        # Generate 25 dummy hourly observations
        dates = pd.date_range("2026-08-10 00:00", periods=25, freq="1h")
        sample_records = [
            {
                "timestamp": d,
                "location": "TestCity",
                "latitude": 12.97,
                "longitude": 77.59,
                "temperature": 25.0,
                "humidity": 60.0,
                "pressure": 1010.0,
                "rainfall": 0.0,
                "wind_speed": 5.0,
                "wind_direction": 180.0,
                "aqi": 50.0,
                "pm25": 12.0,
                "pm10": 25.0,
                "soil_moisture": 30.0,
            }
            for d in dates
        ]

        df_clean = preprocess(sample_records)
        featured = create_features(df_clean)

        for col in f_bundle.feature_columns:
            self.assertIn(col, featured.columns, f"Missing feature: {col}")

        # Check prediction execution
        preds = predict(f_bundle, featured)
        self.assertEqual(len(preds), len(featured))

    def test_03_historical_buffer_operations(self) -> None:
        """Test HistoricalBuffer sorting, deduplication, capacity, and cold-start check."""
        buffer = HistoricalBuffer(storage_path=None, max_capacity=50, min_required_rows=24)
        self.assertFalse(buffer.has_sufficient_history())

        base_time = datetime(2026, 8, 10, 0, 0)
        # Add out-of-order records with duplicates
        records = [
            ClimateRecord(
                timestamp=base_time + timedelta(hours=i),
                location="LocA",
                latitude=10.0,
                longitude=20.0,
                temperature=20.0 + i,
            )
            for i in [5, 2, 0, 2, 10, 8]
        ]
        buffer.add_observations(records)

        self.assertEqual(buffer.get_count(), 5)  # Deduplicated from 6 to 5
        self.assertFalse(buffer.has_sufficient_history())

        df = buffer.get_as_dataframe()
        self.assertTrue(df["timestamp"].is_monotonic_increasing)

        # Add remaining to reach 25 rows
        more_records = [
            ClimateRecord(
                timestamp=base_time + timedelta(hours=i),
                location="LocA",
                latitude=10.0,
                longitude=20.0,
                temperature=20.0 + i,
            )
            for i in range(11, 31)
        ]
        buffer.add_observations(more_records)
        self.assertTrue(buffer.has_sufficient_history())

    def test_04_cold_start_pipeline_behavior(self) -> None:
        """Test pipeline behavior during cold start (<24 hours of history)."""
        buffer = HistoricalBuffer(storage_path=None, min_required_rows=24)
        pipeline = LiveClimatePipeline(
            historical_buffer=buffer,
            auto_load_models=True,
        )

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        mock_weather = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": now.isoformat(),
                "temperature": 25.0,
                "windspeed": 5.0,
                "winddirection": 180.0,
            },
            "hourly": {
                "time": [now.isoformat()],
                "relative_humidity_2m": [60.0],
                "surface_pressure": [1010.0],
                "rain": [0.0],
            },
        }
        mock_aq = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current": {
                "time": now.isoformat(),
                "us_aqi": 50.0,
                "pm2_5": 12.0,
                "pm10": 25.0,
                "soil_moisture_0_to_1cm": 30.0,
            },
        }

        # Run pipeline once (1 row in buffer < 24)
        state = pipeline.run(12.97, 77.59, location_name="TestLoc", mock_weather_response=mock_weather, mock_aq_response=mock_aq)

        self.assertIsNotNone(state.observation)
        self.assertIsNone(state.forecast_24h, "Forecast must be None during cold start")
        self.assertIsNotNone(state.anomaly_results)
        self.assertIsNotNone(state.risk_assessment)
        self.assertIsNotNone(state.impact_assessment)
        self.assertIn(state.metadata.status, ("FRESH", "PARTIAL"))

    def test_05_sufficient_history_pipeline_behavior(self) -> None:
        """Test pipeline behavior when >=24 hours of history exists in buffer."""
        buffer = HistoricalBuffer(storage_path=None, min_required_rows=25)
        now = datetime.now(timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
        base_time = now - timedelta(hours=25)

        for i in range(25):
            rec = ClimateRecord(
                timestamp=base_time + timedelta(hours=i),
                location="TestLoc",
                latitude=12.97,
                longitude=77.59,
                temperature=22.0 + (i % 5),
                humidity=60.0,
                pressure=1010.0,
                rainfall=0.0,
                wind_speed=5.0,
                wind_direction=180.0,
                aqi=45.0,
                pm25=10.0,
                pm10=20.0,
                soil_moisture=25.0,
            )
            buffer.add_observation(rec)

        self.assertTrue(buffer.has_sufficient_history())

        pipeline = LiveClimatePipeline(
            historical_buffer=buffer,
            auto_load_models=True,
        )

        mock_weather = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": now.isoformat(),
                "temperature": 48.0,
                "windspeed": 5.0,
                "winddirection": 180.0,
            },
            "hourly": {
                "time": [now.isoformat()],
                "relative_humidity_2m": [10.0],
                "surface_pressure": [1010.0],
                "rain": [0.0],
            },
        }
        mock_aq = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current": {
                "time": now.isoformat(),
                "us_aqi": 50.0,
                "pm2_5": 12.0,
                "pm10": 25.0,
                "soil_moisture_0_to_1cm": 30.0,
            },
        }

        state = pipeline.run(12.97, 77.59, location_name="TestLoc", mock_weather_response=mock_weather, mock_aq_response=mock_aq)

        self.assertIsNotNone(state.forecast_24h, "Forecast should be present when >=24h history exists")
        self.assertEqual(len(state.forecast_24h), 24)
        self.assertEqual(state.metadata.status, "FRESH")

        # Verify Isolation Forest outputs inside anomaly results
        anom_list = state.anomaly_results
        self.assertIsNotNone(anom_list)
        self.assertTrue(any("ml_anomaly" in item for item in anom_list))
        self.assertTrue(any("ml_score" in item for item in anom_list))

    def test_06_model_failure_resilience(self) -> None:
        """Verify pipeline handles model inference exceptions without crashing."""
        class FaultyModelBundle:
            feature_columns = ("temperature",)
            model = None

        buffer = HistoricalBuffer(storage_path=None)
        pipeline = LiveClimatePipeline(
            forecast_model_bundle=FaultyModelBundle(),
            anomaly_model_bundle=FaultyModelBundle(),
            historical_buffer=buffer,
            auto_load_models=False,
        )

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        mock_weather = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": now.isoformat(),
                "temperature": 25.0,
                "windspeed": 5.0,
                "winddirection": 180.0,
            },
            "hourly": {
                "time": [now.isoformat()],
                "relative_humidity_2m": [60.0],
                "surface_pressure": [1010.0],
                "rain": [0.0],
            },
        }

        # Pipeline run should complete without raising exception
        state = pipeline.run(12.97, 77.59, location_name="TestLoc", mock_weather_response=mock_weather)
        self.assertIsNotNone(state)
        self.assertIsNone(state.forecast_24h)
        self.assertIn(state.metadata.status, ("FRESH", "PARTIAL"))


if __name__ == "__main__":
    unittest.main()
