from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.feature_engineering import create_features
from src.ml.forecasting import evaluate, persistence_predict, predict, prepare_forecasting_data, split_temporal, train_model
from src.experiments.forecasting_evaluation import (
    extract_feature_importance,
    run_forecasting_experiment,
    validate_chronological_split,
    validate_no_feature_leakage,
    validate_target_alignment,
)


class ForecastingExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dataset = generate_synthetic_climate_dataset()
        clean_df = preprocess([record.to_dict() for record in dataset.records])
        features_df = create_features(clean_df)
        cls.features_df = features_df
        cls.prepared = prepare_forecasting_data(features_df)
        cls.split = split_temporal(cls.prepared.frame)
        cls.model_bundle = train_model(cls.split.train, validation_frame=cls.split.validation, feature_columns=cls.prepared.feature_columns)

    def test_target_alignment_matches_next_hour(self) -> None:
        validate_target_alignment(self.features_df)
        ordered = self.features_df.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
        self.assertTrue(ordered["target_temperature"].iloc[:-1].reset_index(drop=True).equals(ordered["temperature"].shift(-1).iloc[:-1].reset_index(drop=True)))

    def test_chronological_splitting_is_strict(self) -> None:
        validate_chronological_split(self.split.train, self.split.validation, self.split.test)
        self.assertLess(pd.to_datetime(self.split.train["timestamp"]).max(), pd.to_datetime(self.split.validation["timestamp"]).min())
        self.assertLess(pd.to_datetime(self.split.validation["timestamp"]).max(), pd.to_datetime(self.split.test["timestamp"]).min())

    def test_feature_leakage_checks_pass(self) -> None:
        validate_no_feature_leakage(self.split.train, self.split.validation, self.split.test)
        self.assertNotIn("target_temperature", [column for column in self.split.test.columns if column not in {"timestamp", "location", "target_temperature"}])

    def test_prediction_length_matches_test_set(self) -> None:
        predictions = predict(self.model_bundle, self.split.test)
        self.assertEqual(len(predictions), len(self.split.test))

    def test_finite_metrics_are_returned(self) -> None:
        actual = pd.to_numeric(self.split.test["target_temperature"], errors="coerce")
        model_metrics = evaluate(actual, predict(self.model_bundle, self.split.test))
        persistence_metrics = evaluate(actual, persistence_predict(self.split.test))
        for metric_name in ("mae", "rmse", "r2"):
            self.assertTrue(math.isfinite(model_metrics[metric_name]))
            self.assertTrue(math.isfinite(persistence_metrics[metric_name]))

    def test_experiment_outputs_and_feature_importance(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            artifacts = run_forecasting_experiment(Path(temp_dir) / "forecasting")
            self.assertTrue(artifacts.metrics_path.exists())
            self.assertTrue(artifacts.predictions_path.exists())
            self.assertTrue(artifacts.feature_importance_path.exists())
            self.assertTrue(artifacts.actual_vs_predicted_plot_path.exists())
            self.assertTrue(artifacts.prediction_error_plot_path.exists())

            metrics = json.loads(artifacts.metrics_path.read_text(encoding="utf-8"))
            self.assertIn("persistence", metrics)
            self.assertIn("xgboost", metrics)

            feature_importance = pd.read_csv(artifacts.feature_importance_path)
            self.assertFalse(feature_importance.empty)
            self.assertTrue(feature_importance["importance"].is_monotonic_decreasing)

    def test_feature_importance_sorting(self) -> None:
        importance = extract_feature_importance(self.model_bundle)
        self.assertTrue(importance["importance"].is_monotonic_decreasing)


if __name__ == "__main__":
    unittest.main()
