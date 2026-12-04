"""Unit tests for live environmental data ingestion foundation."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from src.data.ingestion.air_quality import AirQualityApiAdapter
from src.data.ingestion.base import (
    APIClientError,
    APITimeoutError,
    NormalizationError,
    StaleDataError,
)
from src.data.ingestion.normalizer import (
    convert_pressure,
    convert_speed,
    convert_temperature,
    normalize_coordinate,
    normalize_timestamp,
)
from src.data.ingestion.weather import WeatherApiAdapter
from src.schemas.climate_schema import ClimateRecord


class IngestionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.weather_adapter = WeatherApiAdapter(max_age_hours=3.0)
        self.aq_adapter = AirQualityApiAdapter(max_age_hours=3.0)
        self.current_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()

    def test_unit_conversions(self) -> None:
        # Temperature
        self.assertAlmostEqual(convert_temperature(300.15, "kelvin"), 27.0, places=2)
        self.assertAlmostEqual(convert_temperature(86.0, "fahrenheit"), 30.0, places=2)
        self.assertAlmostEqual(convert_temperature(25.0, "celsius"), 25.0, places=2)

        # Pressure
        self.assertAlmostEqual(convert_pressure(101325, "pa"), 1013.25, places=2)
        self.assertAlmostEqual(convert_pressure(29.92, "inhg"), 1013.21, places=1)
        self.assertAlmostEqual(convert_pressure(1012.0, "hpa"), 1012.0, places=2)

        # Wind Speed
        self.assertAlmostEqual(convert_speed(36.0, "kmh"), 10.0, places=2)
        self.assertAlmostEqual(convert_speed(22.3694, "mph"), 10.0, places=2)
        self.assertAlmostEqual(convert_speed(5.5, "ms"), 5.5, places=2)

    def test_coordinate_validation(self) -> None:
        self.assertEqual(normalize_coordinate(12.9716, "lat"), 12.9716)
        self.assertEqual(normalize_coordinate(77.5946, "lon"), 77.5946)

        with self.assertRaises(NormalizationError):
            normalize_coordinate(95.0, "lat")

        with self.assertRaises(NormalizationError):
            normalize_coordinate(-200.0, "lon")

        with self.assertRaises(NormalizationError):
            normalize_coordinate("invalid", "lat")

    def test_weather_adapter_openmeteo_format(self) -> None:
        mock_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": self.current_iso,
                "temperature": 29.5,
                "windspeed": 12.6,
                "winddirection": 180.0,
            },
            "hourly": {
                "time": [self.current_iso],
                "relative_humidity_2m": [65.0],
                "surface_pressure": [1006.5],
                "rain": [0.0],
            },
        }

        record = self.weather_adapter.parse_to_record(mock_payload, location_name="Bengaluru")

        self.assertIsInstance(record, ClimateRecord)
        self.assertEqual(record.location, "Bengaluru")
        self.assertEqual(record.latitude, 12.97)
        self.assertEqual(record.longitude, 77.59)
        self.assertEqual(record.temperature, 29.5)
        self.assertEqual(record.humidity, 65.0)
        self.assertEqual(record.pressure, 1006.5)
        self.assertEqual(record.rainfall, 0.0)
        self.assertEqual(record.wind_speed, 12.6)

    def test_weather_adapter_openweather_format(self) -> None:
        mock_payload = {
            "coord": {"lat": 13.08, "lon": 80.27},
            "dt": datetime.now(timezone.utc).timestamp(),
            "main": {
                "temp": 305.15,  # Kelvin -> 32°C
                "humidity": 70,
                "pressure": 1008,
            },
            "wind": {"speed": 4.5, "deg": 90},
            "rain": {"1h": 2.5},
        }

        record = self.weather_adapter.parse_to_record(mock_payload, location_name="Chennai")

        self.assertEqual(record.location, "Chennai")
        self.assertAlmostEqual(record.temperature, 32.0, places=1)
        self.assertEqual(record.humidity, 70.0)
        self.assertEqual(record.pressure, 1008.0)
        self.assertEqual(record.rainfall, 2.5)

    def test_air_quality_adapter_parsing_and_merging(self) -> None:
        mock_aq_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current": {
                "time": self.current_iso,
                "us_aqi": 85.0,
                "pm2_5": 28.5,
                "pm10": 45.0,
                "soil_moisture_0_to_1cm": 42.0,
            },
        }

        aq_record = self.aq_adapter.parse_to_record(mock_aq_payload, location_name="Bengaluru")
        self.assertEqual(aq_record.aqi, 85.0)
        self.assertEqual(aq_record.pm25, 28.5)
        self.assertEqual(aq_record.pm10, 45.0)
        self.assertEqual(aq_record.soil_moisture, 42.0)

        # Merge with existing weather record
        weather_record = ClimateRecord(
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            location="Bengaluru",
            latitude=12.97,
            longitude=77.59,
            temperature=30.0,
            humidity=60.0,
            pressure=1007.0,
            rainfall=0.0,
            wind_speed=3.5,
        )

        merged = self.aq_adapter.merge_into_record(weather_record, mock_aq_payload)
        self.assertEqual(merged.temperature, 30.0)
        self.assertEqual(merged.aqi, 85.0)
        self.assertEqual(merged.pm25, 28.5)
        self.assertEqual(merged.soil_moisture, 42.0)

    def test_stale_data_detection(self) -> None:
        stale_time = (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat()
        stale_payload = {
            "latitude": 12.97,
            "longitude": 77.59,
            "current_weather": {
                "time": stale_time,
                "temperature": 25.0,
            },
        }

        with self.assertRaises(StaleDataError):
            self.weather_adapter.parse_to_record(stale_payload)

    def test_api_error_and_timeout_handling(self) -> None:
        # Test simulated timeout error via fetch_raw mock
        with self.assertRaises(APITimeoutError):
            self.weather_adapter.fetch_raw(12.97, 77.59, mock_response=APITimeoutError("Request timed out"))

        # Test simulated API error
        with self.assertRaises(APIClientError):
            self.weather_adapter.fetch_raw(12.97, 77.59, mock_response=APIClientError("404 Not Found"))

    def test_missing_and_invalid_fields(self) -> None:
        # Empty payload dictionary
        with self.assertRaises(NormalizationError):
            self.weather_adapter.parse_to_record({})

        # Payload missing timestamp
        with self.assertRaises(NormalizationError):
            self.weather_adapter.parse_to_record({"latitude": 12.0, "longitude": 77.0})


if __name__ == "__main__":
    unittest.main()
