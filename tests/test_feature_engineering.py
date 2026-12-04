from __future__ import annotations

import unittest

import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.feature_engineering import create_features, validate_hourly_continuity


class FeatureEngineeringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dataset = generate_synthetic_climate_dataset()
        cls.clean_df = preprocess([record.to_dict() for record in dataset.records])
        cls.features_df = create_features(cls.clean_df)

    def test_synthetic_timestamps_are_continuous_hourly(self) -> None:
        ordered = validate_hourly_continuity(self.clean_df)
        self.assertTrue(ordered["timestamp"].diff().dropna().eq(pd.Timedelta(hours=1)).all())

    def test_hour_feature_is_correct(self) -> None:
        row = self.features_df.iloc[0]
        self.assertEqual(row["hour"], 0)

    def test_month_feature_is_correct(self) -> None:
        row = self.features_df.iloc[0]
        self.assertEqual(row["month"], 1)

    def test_day_of_week_feature_is_correct(self) -> None:
        row = self.features_df.iloc[0]
        self.assertEqual(row["day_of_week"], 0)

    def test_cyclical_values_are_bounded(self) -> None:
        for column in ["hour_sin", "hour_cos", "month_sin", "month_cos"]:
            self.assertTrue(self.features_df[column].dropna().between(-1.0, 1.0).all())

    def test_temperature_lag_one_matches_previous_observation(self) -> None:
        row = self.features_df.iloc[1]
        self.assertEqual(row["temperature_lag_1"], self.features_df.iloc[0]["temperature"])

    def test_temperature_lag_24_matches_previous_day_observation(self) -> None:
        row = self.features_df.iloc[24]
        self.assertEqual(row["temperature_lag_24"], self.features_df.iloc[0]["temperature"])

    def test_rolling_mean_is_correct(self) -> None:
        row = self.features_df.iloc[5]
        expected_mean = self.features_df.loc[0:5, "temperature"].mean()
        self.assertAlmostEqual(row["temperature_roll_mean_6"], expected_mean)

    def test_rolling_sum_is_correct(self) -> None:
        row = self.features_df.iloc[5]
        expected_sum = self.features_df.loc[0:5, "rainfall"].sum()
        self.assertAlmostEqual(row["rainfall_roll_sum_6"], expected_sum)

    def test_no_future_observations_are_used(self) -> None:
        base_window = self.features_df.loc[0:5, "temperature"].mean()
        altered_df = self.clean_df.copy()
        altered_df.loc[6:, "temperature"] = 999.0
        altered_features = create_features(altered_df)
        self.assertAlmostEqual(altered_features.iloc[5]["temperature_roll_mean_6"], base_window)

    def test_target_temperature_equals_next_timestamp_temperature(self) -> None:
        row = self.features_df.iloc[10]
        self.assertEqual(row["target_temperature"], self.features_df.iloc[11]["temperature"])

    def test_initial_rows_keep_missing_lag_and_rolling_values_explicitly(self) -> None:
        first_row = self.features_df.iloc[0]
        self.assertTrue(pd.isna(first_row["temperature_lag_1"]))
        self.assertTrue(pd.isna(first_row["temperature_lag_24"]))
        self.assertTrue(pd.isna(first_row["temperature_roll_std_24"]))


if __name__ == "__main__":
    unittest.main()
