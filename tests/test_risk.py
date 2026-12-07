"""Unit tests for the Risk Engine module."""

from __future__ import annotations

import unittest
from datetime import datetime

import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.baseline import calculate_baseline
from src.intelligence.risk import (
    SEVERITY_BANDS,
    HazardRisk,
    RiskAssessment,
    calculate_drought_risk,
    calculate_flood_risk,
    calculate_heat_risk,
    calculate_risk,
    get_severity_level,
)
from src.schemas.climate_schema import ClimateRecord


class RiskEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.synthetic = generate_synthetic_climate_dataset(seed=42)
        cls.clean_df = preprocess([record.to_dict() for record in cls.synthetic.records])
        cls.baseline = calculate_baseline(cls.clean_df)

    def test_severity_level_boundary_mapping(self) -> None:
        self.assertEqual(get_severity_level(0.0), "NORMAL")
        self.assertEqual(get_severity_level(19.99), "NORMAL")
        self.assertEqual(get_severity_level(20.0), "LOW")
        self.assertEqual(get_severity_level(39.99), "LOW")
        self.assertEqual(get_severity_level(40.0), "MODERATE")
        self.assertEqual(get_severity_level(59.99), "MODERATE")
        self.assertEqual(get_severity_level(60.0), "HIGH")
        self.assertEqual(get_severity_level(79.99), "HIGH")
        self.assertEqual(get_severity_level(80.0), "CRITICAL")
        self.assertEqual(get_severity_level(100.0), "CRITICAL")

    def test_normal_scenario(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 6, 1, 12, 0, 0),
            location="TestCity",
            latitude=12.0,
            longitude=77.0,
            temperature=22.0,
            humidity=50.0,
            pressure=1013.25,
            rainfall=0.0,
            wind_speed=3.0,
            wind_direction=180.0,
            aqi=45.0,
            pm25=15.0,
            pm10=25.0,
            soil_moisture=50.0,
        )

        assessment = calculate_risk(record, baseline=self.baseline)

        self.assertIsInstance(assessment, RiskAssessment)
        self.assertIn(assessment.overall_level, ("NORMAL", "LOW"))
        self.assertLess(assessment.overall_score, 40.0)
        self.assertEqual(assessment.risks["heat"].level, "NORMAL")
        self.assertEqual(assessment.risks["flood"].level, "NORMAL")
        self.assertEqual(assessment.risks["drought"].level, "NORMAL")

    def test_moderate_scenario(self) -> None:
        obs = {
            "timestamp": "2024-06-01 14:00:00",
            "temperature": 33.0,
            "humidity": 65.0,
            "rainfall": 15.0,
            "soil_moisture": 60.0,
            "pressure": 1008.0,
        }

        heat_risk = calculate_heat_risk(obs, baseline=self.baseline)
        flood_risk = calculate_flood_risk(obs, baseline=self.baseline)

        self.assertIn(heat_risk.level, ("MODERATE", "HIGH"))
        self.assertGreaterEqual(heat_risk.score, 40.0)
        self.assertIn(flood_risk.level, ("LOW", "MODERATE"))

    def test_high_scenario(self) -> None:
        obs = {
            "timestamp": "2024-07-15 15:00:00",
            "temperature": 39.0,
            "humidity": 75.0,
            "rainfall": 35.0,
            "soil_moisture": 80.0,
            "pressure": 995.0,
        }
        forecast = {"predicted_temperature": 41.0}
        anomaly = {"ml_anomaly": True, "z_score": 3.1, "percentile_anomaly": True}

        assessment = calculate_risk(obs, baseline=self.baseline, anomaly_data=anomaly, forecast_data=forecast)

        self.assertIn(assessment.overall_level, ("HIGH", "CRITICAL"))
        self.assertGreaterEqual(assessment.overall_score, 60.0)

    def test_critical_scenarios(self) -> None:
        # Critical Heat Scenario
        heat_obs = {
            "timestamp": "2024-05-10 14:00:00",
            "temperature": 45.0,
            "humidity": 85.0,
            "rainfall": 0.0,
            "soil_moisture": 20.0,
        }
        heat_forecast = {"predicted_temperature": 47.0}
        heat_anomaly = {"ml_anomaly": True, "z_score": 4.5}
        heat_risk = calculate_heat_risk(heat_obs, baseline=self.baseline, anomaly_data=heat_anomaly, forecast_data=heat_forecast)
        self.assertEqual(heat_risk.level, "CRITICAL")
        self.assertGreaterEqual(heat_risk.score, 80.0)

        # Critical Flood Scenario
        flood_obs = {
            "timestamp": "2024-07-20 18:00:00",
            "temperature": 25.0,
            "humidity": 95.0,
            "rainfall": 75.0,
            "soil_moisture": 95.0,
            "pressure": 980.0,
        }
        flood_anomaly = {"ml_anomaly": True, "percentile_anomaly": True}
        flood_risk = calculate_flood_risk(flood_obs, baseline=self.baseline, anomaly_data=flood_anomaly)
        self.assertEqual(flood_risk.level, "CRITICAL")
        self.assertGreaterEqual(flood_risk.score, 80.0)

        # Critical Drought Scenario
        drought_obs = {
            "timestamp": "2024-03-10 12:00:00",
            "temperature": 42.0,
            "humidity": 12.0,
            "rainfall": 0.0,
            "soil_moisture": 5.0,
        }
        drought_risk = calculate_drought_risk(drought_obs, baseline=self.baseline)
        self.assertEqual(drought_risk.level, "CRITICAL")
        self.assertGreaterEqual(drought_risk.score, 80.0)

    def test_invalid_and_missing_inputs(self) -> None:
        # Missing required temperature for heat calculation
        with self.assertRaises(ValueError):
            calculate_heat_risk({"timestamp": "2024-01-01 00:00:00"})

        # Invalid non-numeric temperature
        with self.assertRaises(ValueError):
            calculate_heat_risk({"timestamp": "2024-01-01 00:00:00", "temperature": "invalid_temp"})

        # Invalid timestamp
        with self.assertRaises(ValueError):
            calculate_risk({"timestamp": "not_a_date", "temperature": 25.0})

        # Empty DataFrame
        with self.assertRaises(ValueError):
            calculate_risk(pd.DataFrame())

        # Unsupported input type
        with self.assertRaises(TypeError):
            calculate_risk([1, 2, 3])

    def test_output_schema_and_dataclass_structure(self) -> None:
        obs = {
            "timestamp": "2024-06-01 12:00:00",
            "temperature": 28.0,
            "humidity": 55.0,
            "rainfall": 0.0,
            "soil_moisture": 45.0,
            "pressure": 1012.0,
        }

        assessment = calculate_risk(obs, baseline=self.baseline)

        self.assertIsInstance(assessment.timestamp, str)
        self.assertIsInstance(assessment.overall_score, float)
        self.assertIn(assessment.overall_level, SEVERITY_BANDS)
        self.assertIsInstance(assessment.explanation, str)
        self.assertEqual(set(assessment.risks.keys()), {"heat", "flood", "drought"})

        for hazard_name, hazard_risk in assessment.risks.items():
            self.assertIsInstance(hazard_risk, HazardRisk)
            self.assertEqual(hazard_risk.hazard, hazard_name)
            self.assertGreaterEqual(hazard_risk.score, 0.0)
            self.assertLessEqual(hazard_risk.score, 100.0)
            self.assertIn(hazard_risk.level, SEVERITY_BANDS)
            self.assertIsInstance(hazard_risk.contributing_factors, dict)
            self.assertIsInstance(hazard_risk.explanation, str)

    def test_empty_anomaly_frame_means_no_anomaly(self) -> None:
        obs = {"timestamp": "2024-06-01 12:00:00", "temperature": 25.0, "humidity": 50.0, "rainfall": 0.0}
        self.assertEqual(
            calculate_risk(obs, baseline=self.baseline, anomaly_data=pd.DataFrame()),
            calculate_risk(obs, baseline=self.baseline),
        )


if __name__ == "__main__":
    unittest.main()
