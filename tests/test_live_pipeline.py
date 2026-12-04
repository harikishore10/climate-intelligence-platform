"""Unit tests for live climate inference pipeline and scheduler."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pandas as pd

from src.data.ingestion.air_quality import AirQualityApiAdapter
from src.data.ingestion.base import APIClientError, APITimeoutError, StaleDataError
from src.data.ingestion.weather import WeatherApiAdapter
from src.intelligence.climate_state import ClimateState
from src.pipeline.live_pipeline import LiveClimatePipeline
from src.pipeline.scheduler import LivePipelineScheduler
from src.schemas.climate_schema import ClimateRecord


class LivePipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.current_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        self.mock_weather = WeatherApiAdapter()
        self.mock_aq = AirQualityApiAdapter()

    def test_successful_end_to_end_pipeline(self) -> None:
        weather_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": self.current_iso,
                "temperature": 31.0,
                "windspeed": 5.0,
                "winddirection": 180.0,
            },
            "hourly": {
                "time": [self.current_iso],
                "relative_humidity_2m": [60.0],
                "surface_pressure": [1008.0],
                "rain": [0.0],
            },
        }

        aq_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current": {
                "time": self.current_iso,
                "us_aqi": 55.0,
                "pm2_5": 15.0,
                "pm10": 30.0,
                "soil_moisture_0_to_1cm": 50.0,
            },
        }

        pipeline = LiveClimatePipeline(
            weather_adapter=self.mock_weather,
            aq_adapter=self.mock_aq,
        )

        state = pipeline.run(
            12.97,
            77.59,
            location_name="Bengaluru",
            mock_weather_response=weather_payload,
            mock_aq_response=aq_payload,
        )

        self.assertIsInstance(state, ClimateState)
        self.assertEqual(state.metadata.status, "FRESH")
        self.assertEqual(state.metadata.location, "Bengaluru")
        self.assertIsNotNone(state.observation)
        self.assertEqual(state.observation["temperature"], 31.0)
        self.assertEqual(state.observation["aqi"], 55.0)
        self.assertIsNotNone(state.risk_assessment)
        self.assertIsNotNone(state.impact_assessment)

    def test_partial_pipeline_missing_air_quality(self) -> None:
        weather_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": self.current_iso,
                "temperature": 28.0,
                "windspeed": 3.0,
                "winddirection": 90.0,
            },
        }

        mock_aq_failing = AirQualityApiAdapter()
        mock_aq_failing.fetch_raw = MagicMock(side_effect=APIClientError("AQ API offline"))

        pipeline = LiveClimatePipeline(
            weather_adapter=self.mock_weather,
            aq_adapter=mock_aq_failing,
        )

        state = pipeline.run(
            12.97,
            77.59,
            location_name="Bengaluru",
            mock_weather_response=weather_payload,
        )

        self.assertEqual(state.metadata.status, "PARTIAL")
        self.assertEqual(state.observation["temperature"], 28.0)
        self.assertIsNone(state.observation["aqi"])
        self.assertIsNotNone(state.risk_assessment)
        self.assertIsNotNone(state.impact_assessment)

    def test_degraded_pipeline_weather_failure(self) -> None:
        mock_weather_failing = WeatherApiAdapter()
        mock_weather_failing.fetch_and_normalize = MagicMock(
            side_effect=APIClientError("Weather API 500 Internal Server Error")
        )

        pipeline = LiveClimatePipeline(weather_adapter=mock_weather_failing)
        state = pipeline.run(12.97, 77.59, location_name="Bengaluru")

        self.assertEqual(state.metadata.status, "DEGRADED")
        self.assertIsNone(state.observation)
        self.assertEqual(state.risk_assessment["overall_level"], "UNKNOWN")
        self.assertIn("Internal Server Error", state.risk_assessment["explanation"])

    def test_stale_data_handling(self) -> None:
        mock_weather_stale = WeatherApiAdapter()
        mock_weather_stale.fetch_and_normalize = MagicMock(
            side_effect=StaleDataError("Weather data timestamp is 6.0 hours old")
        )

        pipeline = LiveClimatePipeline(weather_adapter=mock_weather_stale)
        state = pipeline.run(12.97, 77.59, location_name="Bengaluru")

        self.assertEqual(state.metadata.status, "DEGRADED")
        self.assertIn("6.0 hours old", state.risk_assessment["explanation"])

    def test_scheduler_retry_behavior(self) -> None:
        weather_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": self.current_iso,
                "temperature": 25.0,
            },
        }
        aq_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current": {
                "time": self.current_iso,
                "us_aqi": 50.0,
            },
        }

        fresh_state = LiveClimatePipeline(
            weather_adapter=self.mock_weather,
            aq_adapter=self.mock_aq,
        ).run(
            12.97,
            77.59,
            mock_weather_response=weather_payload,
            mock_aq_response=aq_payload,
        )
        degraded_state = LiveClimatePipeline(
            weather_adapter=WeatherApiAdapter()
        ).run(12.97, 77.59, mock_weather_response=APIClientError("Network error"))

        mock_pipeline = LiveClimatePipeline()
        mock_pipeline.run = MagicMock(side_effect=[degraded_state, fresh_state])

        scheduler = LivePipelineScheduler(pipeline=mock_pipeline, max_retries=3, retry_delay_seconds=0.01)
        final_state = scheduler.execute_with_retry(12.97, 77.59)

        self.assertEqual(final_state.metadata.status, "FRESH")
        self.assertEqual(mock_pipeline.run.call_count, 2)

    def test_scheduler_max_retries_exceeded(self) -> None:
        degraded_state = LiveClimatePipeline(
            weather_adapter=WeatherApiAdapter()
        ).run(12.97, 77.59, mock_weather_response=APIClientError("Network error"))

        mock_pipeline = LiveClimatePipeline()
        mock_pipeline.run = MagicMock(return_value=degraded_state)

        scheduler = LivePipelineScheduler(pipeline=mock_pipeline, max_retries=3, retry_delay_seconds=0.01)
        final_state = scheduler.execute_with_retry(12.97, 77.59)

        self.assertEqual(final_state.metadata.status, "DEGRADED")
        self.assertEqual(mock_pipeline.run.call_count, 3)


if __name__ == "__main__":
    unittest.main()
