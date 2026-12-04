from __future__ import annotations

import unittest
from datetime import datetime

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.schemas.climate_schema import CLIMATE_FIELD_ORDER, ClimateRecord


class ClimateSchemaTests(unittest.TestCase):
    def test_optional_fields_default_to_none(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 1, 1, 0, 0),
            location="Coimbatore",
            latitude=11.0168,
            longitude=76.9558,
        )

        self.assertIsNone(record.temperature)
        self.assertIsNone(record.humidity)
        self.assertIsNone(record.pressure)
        self.assertIsNone(record.rainfall)
        self.assertIsNone(record.wind_speed)
        self.assertIsNone(record.wind_direction)
        self.assertIsNone(record.aqi)
        self.assertIsNone(record.pm25)
        self.assertIsNone(record.pm10)
        self.assertIsNone(record.soil_moisture)

    def test_round_trip_dict_preserves_contract(self) -> None:
        record = ClimateRecord(
            timestamp=datetime(2024, 1, 1, 0, 0),
            location="Coimbatore",
            latitude=11.0168,
            longitude=76.9558,
            temperature=30.5,
            humidity=72.0,
            pressure=1008.2,
        )

        payload = record.to_dict()
        self.assertEqual(tuple(payload.keys()), CLIMATE_FIELD_ORDER)
        self.assertEqual(ClimateRecord.from_dict(payload), record)


class SyntheticGeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dataset = generate_synthetic_climate_dataset()

    def test_two_year_hourly_span(self) -> None:
        self.assertEqual(len(self.dataset.records), 17544)
        self.assertEqual(self.dataset.records[0].timestamp.isoformat(sep=" "), "2024-01-01 00:00:00")
        self.assertEqual(self.dataset.records[-1].timestamp.isoformat(sep=" "), "2025-12-31 23:00:00")

    def test_anomaly_windows_are_labeled(self) -> None:
        self.assertEqual(len(self.dataset.anomaly_events), 4)
        self.assertTrue(all(event.kind in {"heat_wave", "rainfall_burst"} for event in self.dataset.anomaly_events))

    def test_generated_values_stay_in_expected_ranges(self) -> None:
        for record in self.dataset.records:
            self.assertGreaterEqual(record.temperature, -10.0)
            self.assertLessEqual(record.temperature, 60.0)
            self.assertGreaterEqual(record.humidity, 0.0)
            self.assertLessEqual(record.humidity, 100.0)
            self.assertGreaterEqual(record.pressure, 995.0)
            self.assertLessEqual(record.pressure, 1018.5)
            self.assertGreaterEqual(record.rainfall, 0.0)
            self.assertLessEqual(record.rainfall, 120.0)
            self.assertGreaterEqual(record.wind_speed, 0.0)
            self.assertLessEqual(record.wind_speed, 24.0)
            self.assertGreaterEqual(record.wind_direction, 0.0)
            self.assertLess(record.wind_direction, 360.0)
            self.assertGreaterEqual(record.soil_moisture, 0.0)
            self.assertLessEqual(record.soil_moisture, 100.0)


if __name__ == "__main__":
    unittest.main()
