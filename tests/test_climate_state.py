"""Unit tests for the unified ClimateState module."""

from __future__ import annotations

import json
import unittest
from datetime import datetime

import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.baseline import calculate_baseline
from src.intelligence.climate_state import (
    ClimateState,
    ClimateStateMetadata,
    build_climate_state,
)
from src.intelligence.impact import assess_impacts
from src.intelligence.risk import calculate_risk
from src.schemas.climate_schema import ClimateRecord


class ClimateStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.synthetic = generate_synthetic_climate_dataset(seed=42)
        cls.clean_df = preprocess([record.to_dict() for record in cls.synthetic.records])
        cls.baseline = calculate_baseline(cls.clean_df)

    def test_complete_state_construction(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 6, 1, 12, 0, 0),
            location="TestCity",
            latitude=12.0,
            longitude=77.0,
            temperature=32.0,
            humidity=60.0,
            pressure=1008.0,
            rainfall=10.0,
            wind_speed=4.0,
            wind_direction=180.0,
            aqi=45.0,
            pm25=15.0,
            pm10=25.0,
            soil_moisture=65.0,
        )

        forecast_df = pd.DataFrame([
            {"timestamp": "2024-06-01 13:00:00", "predicted_temperature": 33.5},
            {"timestamp": "2024-06-01 14:00:00", "predicted_temperature": 34.0},
        ])

        anomaly_df = pd.DataFrame([
            {"timestamp": "2024-06-01 12:00:00", "variable": "temperature", "z_score": 2.2, "ml_anomaly": True}
        ])

        risk = calculate_risk(record, baseline=self.baseline)
        impact = assess_impacts(risk)

        state = build_climate_state(
            observation=record,
            baseline=self.baseline,
            forecast_24h=forecast_df,
            anomaly_results=anomaly_df,
            risk_assessment=risk,
            impact_assessment=impact,
            location="TestCity",
        )

        self.assertIsInstance(state, ClimateState)
        self.assertEqual(state.metadata.status, "FRESH")
        self.assertEqual(state.metadata.location, "TestCity")
        self.assertIsNotNone(state.observation)
        self.assertIsNotNone(state.baseline)
        self.assertEqual(len(state.forecast_24h), 2)
        self.assertEqual(len(state.anomaly_results), 1)
        self.assertIsNotNone(state.risk_assessment)
        self.assertIsNotNone(state.impact_assessment)

    def test_missing_components_handling(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 6, 1, 12, 0, 0),
            location="TestCity",
            latitude=12.0,
            longitude=77.0,
            temperature=22.0,
        )

        state = build_climate_state(
            observation=record,
            risk_assessment={"timestamp": "2024-06-01 12:00:00", "overall_score": 15.0},
        )

        self.assertEqual(state.metadata.status, "PARTIAL")
        self.assertIsNone(state.baseline)
        self.assertIsNone(state.forecast_24h)
        self.assertIsNone(state.anomaly_results)
        self.assertIsNone(state.impact_assessment)
        self.assertIsNotNone(state.observation)
        self.assertIsNotNone(state.risk_assessment)

    def test_serialization_and_deserialization_round_trip(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 6, 1, 12, 0, 0),
            location="CityA",
            latitude=10.0,
            longitude=20.0,
            temperature=25.0,
        )
        risk = calculate_risk(record)
        impact = assess_impacts(risk)

        original_state = build_climate_state(
            observation=record,
            risk_assessment=risk,
            impact_assessment=impact,
        )

        # Dictionary round-trip
        state_dict = original_state.to_dict()
        reconstructed_dict = ClimateState.from_dict(state_dict)
        self.assertEqual(reconstructed_dict.metadata.location, "CityA")
        self.assertEqual(reconstructed_dict.to_dict(), state_dict)

        # JSON round-trip
        json_str = original_state.to_json()
        self.assertIsInstance(json_str, str)
        reconstructed_json = ClimateState.from_json(json_str)
        self.assertEqual(reconstructed_json.to_dict(), state_dict)

    def test_schema_validation(self) -> None:
        # Invalid metadata in from_dict
        with self.assertRaises(ValueError):
            ClimateState.from_dict({})

        with self.assertRaises(ValueError):
            ClimateState.from_dict({"metadata": "not_a_dict"})

        # Unsupported type in builder
        with self.assertRaises(TypeError):
            build_climate_state(observation=12345)

    def test_compatibility_with_existing_risk_and_impact_objects(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 6, 1, 12, 0, 0),
            location="MetroArea",
            latitude=15.0,
            longitude=75.0,
            temperature=38.0,
            humidity=70.0,
            rainfall=0.0,
        )
        risk = calculate_risk(record, baseline=self.baseline)
        impact = assess_impacts(risk)

        state = build_climate_state(
            observation=record,
            risk_assessment=risk,
            impact_assessment=impact,
        )

        self.assertEqual(state.risk_assessment["overall_level"], risk.overall_level)
        self.assertEqual(state.risk_assessment["explanation"], risk.explanation)
        self.assertEqual(state.impact_assessment["overall_impact_level"], impact.overall_impact_level)
        self.assertEqual(state.impact_assessment["summary"], impact.summary)


if __name__ == "__main__":
    unittest.main()
