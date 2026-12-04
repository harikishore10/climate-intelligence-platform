from __future__ import annotations

import unittest

import pandas as pd

from src.data.preprocessing import preprocess, validate_dataframe


class PreprocessingTests(unittest.TestCase):
    def test_unsorted_timestamps_get_sorted(self) -> None:
        df = pd.DataFrame(
            [
                {"timestamp": "2024-01-01 02:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 30.0, "humidity": 60.0, "pressure": 1005.0, "rainfall": 0.0, "wind_speed": 4.0, "wind_direction": 180.0, "aqi": 50.0, "pm25": 20.0, "pm10": 30.0, "soil_moisture": 40.0},
                {"timestamp": "2024-01-01 00:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 29.0, "humidity": 65.0, "pressure": 1006.0, "rainfall": 0.0, "wind_speed": 3.0, "wind_direction": 170.0, "aqi": 48.0, "pm25": 19.0, "pm10": 28.0, "soil_moisture": 41.0},
            ]
        )

        clean_df = preprocess(df)
        self.assertEqual(list(clean_df["timestamp"].astype(str)), ["2024-01-01 00:00:00", "2024-01-01 02:00:00"])

    def test_duplicate_timestamps_are_handled(self) -> None:
        df = pd.DataFrame(
            [
                {"timestamp": "2024-01-01 00:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 29.0, "humidity": 65.0, "pressure": 1006.0, "rainfall": 0.0, "wind_speed": 3.0, "wind_direction": 170.0, "aqi": 48.0, "pm25": 19.0, "pm10": 28.0, "soil_moisture": 41.0},
                {"timestamp": "2024-01-01 00:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 31.0, "humidity": 61.0, "pressure": 1007.0, "rainfall": 1.0, "wind_speed": 4.0, "wind_direction": 175.0, "aqi": 51.0, "pm25": 21.0, "pm10": 31.0, "soil_moisture": 42.0},
            ]
        )

        clean_df = preprocess(df)
        self.assertEqual(len(clean_df), 1)
        self.assertEqual(clean_df.iloc[0]["temperature"], 29.0)

    def test_invalid_humidity_is_rejected(self) -> None:
        df = self._base_frame(humidity=120.0)
        with self.assertRaises(ValueError):
            preprocess(df)

    def test_negative_rainfall_is_rejected(self) -> None:
        df = self._base_frame(rainfall=-0.5)
        with self.assertRaises(ValueError):
            preprocess(df)

    def test_invalid_temperature_is_rejected(self) -> None:
        df = self._base_frame(temperature=75.0)
        with self.assertRaises(ValueError):
            preprocess(df)

    def test_missing_values_are_handled(self) -> None:
        df = pd.DataFrame(
            [
                {"timestamp": "2024-01-01 00:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 29.0, "humidity": None, "pressure": 1006.0, "rainfall": None, "wind_speed": 3.0, "wind_direction": 170.0, "aqi": None, "pm25": 19.0, "pm10": None, "soil_moisture": 41.0},
                {"timestamp": "2024-01-01 01:00:00", "location": None, "latitude": 1.0, "longitude": 2.0, "temperature": 31.0, "humidity": 61.0, "pressure": 1007.0, "rainfall": 1.0, "wind_speed": 4.0, "wind_direction": 175.0, "aqi": 51.0, "pm25": 21.0, "pm10": 31.0, "soil_moisture": 42.0},
            ]
        )

        clean_df = preprocess(df)
        self.assertFalse(clean_df[["humidity", "rainfall", "aqi", "pm10"]].isna().any().any())
        self.assertTrue(clean_df["location"].notna().all())

    def test_required_columns_are_enforced(self) -> None:
        df = pd.DataFrame(
            [{"timestamp": "2024-01-01 00:00:00", "location": "A", "latitude": 1.0, "temperature": 29.0}]
        )

        with self.assertRaises(ValueError):
            validate_dataframe(df)

    def test_output_is_chronologically_ordered(self) -> None:
        df = pd.DataFrame(
            [
                {"timestamp": "2024-01-01 03:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 30.0, "humidity": 60.0, "pressure": 1005.0, "rainfall": 0.0, "wind_speed": 4.0, "wind_direction": 180.0, "aqi": 50.0, "pm25": 20.0, "pm10": 30.0, "soil_moisture": 40.0},
                {"timestamp": "2024-01-01 01:00:00", "location": "A", "latitude": 1.0, "longitude": 2.0, "temperature": 29.0, "humidity": 61.0, "pressure": 1006.0, "rainfall": 0.0, "wind_speed": 3.0, "wind_direction": 170.0, "aqi": 48.0, "pm25": 19.0, "pm10": 28.0, "soil_moisture": 41.0},
            ]
        )

        clean_df = preprocess(df)
        self.assertTrue(clean_df["timestamp"].is_monotonic_increasing)

    def _base_frame(self, **overrides: float) -> pd.DataFrame:
        row = {
            "timestamp": "2024-01-01 00:00:00",
            "location": "A",
            "latitude": 1.0,
            "longitude": 2.0,
            "temperature": 29.0,
            "humidity": 65.0,
            "pressure": 1006.0,
            "rainfall": 0.0,
            "wind_speed": 3.0,
            "wind_direction": 170.0,
            "aqi": 48.0,
            "pm25": 19.0,
            "pm10": 28.0,
            "soil_moisture": 41.0,
        }
        row.update(overrides)
        return pd.DataFrame([row])


if __name__ == "__main__":
    unittest.main()
