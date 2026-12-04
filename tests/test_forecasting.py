from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.feature_engineering import create_features
from src.ml.forecasting import (
    ForecastModelBundle,
    build_prediction_frame,
    evaluate,
    load_model,
    persistence_predict,
    predict,
    prepare_forecasting_data,
    save_model,
    split_temporal,
    train_model,
)


class ForecastingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dataset = generate_synthetic_climate_dataset()
        clean_df = preprocess([record.to_dict() for record in dataset.records])
        features_df = create_features(clean_df)
        cls.prepared = prepare_forecasting_data(features_df)
        cls.split = split_temporal(cls.prepared.frame)
        cls.model_bundle = train_model(
            cls.split.train,
            validation_frame=cls.split.validation,
            feature_columns=cls.prepared.feature_columns,
        )

    def test_prepare_forecasting_data_drops_unavailable_target_row(self) -> None:
        self.assertTrue(self.prepared.frame["target_temperature"].notna().all())
        self.assertEqual(len(self.prepared.frame), 17543)

    def test_split_temporal_is_chronological(self) -> None:
        self.assertLess(self.split.train["timestamp"].max(), self.split.validation["timestamp"].min())
        self.assertLess(self.split.validation["timestamp"].max(), self.split.test["timestamp"].min())

    def test_split_temporal_uses_contiguous_blocks(self) -> None:
        self.assertTrue(self.split.train["timestamp"].is_monotonic_increasing)
        self.assertTrue(self.split.validation["timestamp"].is_monotonic_increasing)
        self.assertTrue(self.split.test["timestamp"].is_monotonic_increasing)

    def test_persistence_baseline_predicts_current_temperature(self) -> None:
        predictions = persistence_predict(self.split.test)
        self.assertTrue(pd.Series(predictions).equals(pd.to_numeric(self.split.test["temperature"], errors="coerce")))

    def test_xgboost_training_returns_model_bundle(self) -> None:
        self.assertIsInstance(self.model_bundle, ForecastModelBundle)
        self.assertEqual(self.model_bundle.target_column, "target_temperature")
        self.assertGreater(len(self.model_bundle.feature_columns), 0)

    def test_prediction_length_matches_input(self) -> None:
        predictions = predict(self.model_bundle, self.split.test)
        self.assertEqual(len(predictions), len(self.split.test))

    def test_evaluate_computes_required_metrics(self) -> None:
        actual = pd.to_numeric(self.split.test["target_temperature"], errors="coerce")
        predictions = predict(self.model_bundle, self.split.test)
        metrics = evaluate(actual, predictions)
        self.assertIn("mae", metrics)
        self.assertIn("rmse", metrics)
        self.assertIn("r2", metrics)
        self.assertGreaterEqual(metrics["mae"], 0.0)
        self.assertGreaterEqual(metrics["rmse"], 0.0)

    def test_model_beats_persistence_baseline_on_synthetic_data(self) -> None:
        actual = pd.to_numeric(self.split.test["target_temperature"], errors="coerce")
        persistence_metrics = evaluate(actual, persistence_predict(self.split.test))
        model_metrics = evaluate(actual, predict(self.model_bundle, self.split.test))
        self.assertLessEqual(model_metrics["mae"], persistence_metrics["mae"])

    def test_save_and_load_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            model_path = Path(temp_dir) / "forecast_model.pkl"
            save_model(self.model_bundle, model_path)
            loaded_bundle = load_model(model_path)

            self.assertIsInstance(loaded_bundle, ForecastModelBundle)
            original_predictions = predict(self.model_bundle, self.split.test.iloc[:50])
            loaded_predictions = predict(loaded_bundle, self.split.test.iloc[:50])
            self.assertTrue(pd.Series(original_predictions).equals(pd.Series(loaded_predictions)))

    def test_prediction_frame_contains_expected_columns(self) -> None:
        predictions = predict(self.model_bundle, self.split.test.iloc[:10])
        prediction_frame = build_prediction_frame(self.split.test.iloc[:10], predictions)
        self.assertEqual(list(prediction_frame.columns), ["timestamp", "actual_temperature", "predicted_temperature", "error"])
        self.assertEqual(len(prediction_frame), 10)


if __name__ == "__main__":
    unittest.main()
