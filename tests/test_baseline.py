from __future__ import annotations

import unittest

import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.baseline import (
    BASELINE_FIELDS,
    BASELINE_PERCENTILES,
    BaselineSummary,
    calculate_baseline,
    calculate_statistical_anomaly,
    calculate_z_score,
    lookup_baseline,
)


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dataset = generate_synthetic_climate_dataset()
        cls.clean_df = preprocess([record.to_dict() for record in dataset.records])
        cls.baseline = calculate_baseline(cls.clean_df)

    def test_baseline_returns_expected_shape(self) -> None:
        self.assertIsInstance(self.baseline, BaselineSummary)
        self.assertEqual(set(self.baseline.overall.keys()), set(BASELINE_FIELDS))
        self.assertTrue(all(month in self.baseline.monthly for month in range(1, 13)))

    def test_overall_baseline_includes_requested_statistics(self) -> None:
        stats = self.baseline.overall["temperature"]
        expected_keys = {"mean", "std", "min", "max", *{f"p{percentile}" for percentile in BASELINE_PERCENTILES}}
        self.assertEqual(set(stats.keys()), expected_keys)

    def test_monthly_baseline_is_available(self) -> None:
        january_stats = self.baseline.monthly[1]["humidity"]
        self.assertIn("mean", january_stats)
        self.assertIn("p95", january_stats)

    def test_lookup_baseline_by_month(self) -> None:
        stats = lookup_baseline(self.baseline, "temperature", month=1)
        self.assertEqual(stats, self.baseline.monthly[1]["temperature"])

    def test_lookup_baseline_by_timestamp(self) -> None:
        stats = lookup_baseline(self.baseline, "temperature", timestamp="2024-07-01 00:00:00")
        self.assertEqual(stats, self.baseline.monthly[7]["temperature"])

    def test_lookup_baseline_falls_back_to_overall_when_month_missing(self) -> None:
        empty_baseline = BaselineSummary(overall=self.baseline.overall, monthly={})
        stats = lookup_baseline(empty_baseline, "temperature", month=1)
        self.assertEqual(stats, self.baseline.overall["temperature"])

    def test_z_score_calculation_is_correct(self) -> None:
        stats = self.baseline.overall["temperature"]
        value = stats["mean"] + stats["std"]
        self.assertAlmostEqual(calculate_z_score(value, stats), 1.0)

    def test_statistical_anomaly_detection_flags_outliers(self) -> None:
        stats = self.baseline.overall["temperature"]
        result = calculate_statistical_anomaly(stats["mean"] + 4 * stats["std"], stats, threshold=3.0)
        self.assertTrue(result["is_anomaly"])
        self.assertGreater(result["z_score"], 3.0)

    def test_statistical_anomaly_detection_handles_normal_values(self) -> None:
        stats = self.baseline.overall["humidity"]
        result = calculate_statistical_anomaly(stats["mean"], stats)
        self.assertFalse(result["is_anomaly"])
        self.assertAlmostEqual(result["z_score"], 0.0)

    def test_monthly_and_overall_statistics_differ_when_expected(self) -> None:
        july_temperature = self.baseline.monthly[7]["temperature"]["mean"]
        overall_temperature = self.baseline.overall["temperature"]["mean"]
        self.assertNotEqual(july_temperature, overall_temperature)

    def test_baseline_requires_timestamp(self) -> None:
        with self.assertRaises(ValueError):
            calculate_baseline(self.clean_df.drop(columns=["timestamp"]))

    def test_lookup_rejects_unknown_field(self) -> None:
        with self.assertRaises(KeyError):
            lookup_baseline(self.baseline, "unknown_field")


if __name__ == "__main__":
    unittest.main()
