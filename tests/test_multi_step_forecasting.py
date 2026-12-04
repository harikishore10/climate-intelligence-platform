from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.feature_engineering import create_features
from src.ml.forecasting import prepare_forecasting_data, split_temporal, train_model
from src.ml.multi_step_forecasting import recursive_temperature_forecast
from src.experiments.forecasting_24h_evaluation import run_recursive_24h_backtest


class MultiStepForecastingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dataset = generate_synthetic_climate_dataset()
        cls.clean_df = preprocess([record.to_dict() for record in dataset.records])
        features_df = create_features(cls.clean_df)
        prepared = prepare_forecasting_data(features_df)
        split = split_temporal(prepared.frame)
        cls.model_bundle = train_model(split.train, validation_frame=split.validation, feature_columns=prepared.feature_columns)
        cls.history = cls.clean_df.iloc[:1000].copy()

    def test_horizon_length_is_exact(self) -> None:
        result = recursive_temperature_forecast(self.model_bundle, self.history, horizon=24)
        self.assertEqual(len(result.forecast), 24)
        self.assertEqual(result.forecast["horizon"].tolist(), list(range(1, 25)))

    def test_hourly_timestamp_continuity(self) -> None:
        result = recursive_temperature_forecast(self.model_bundle, self.history, horizon=24)
        deltas = pd.to_datetime(result.forecast["timestamp"]).diff().dropna()
        self.assertTrue(deltas.eq(pd.Timedelta(hours=1)).all())

    def test_predictions_are_finite(self) -> None:
        result = recursive_temperature_forecast(self.model_bundle, self.history, horizon=24)
        self.assertTrue(np.isfinite(result.forecast["predicted_temperature"]).all())

    def test_invalid_horizons_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            recursive_temperature_forecast(self.model_bundle, self.history, horizon=0)
        with self.assertRaises(ValueError):
            recursive_temperature_forecast(self.model_bundle, self.history, horizon=-3)
        with self.assertRaises(TypeError):
            recursive_temperature_forecast(self.model_bundle, self.history, horizon=2.5)  # type: ignore[arg-type]

    def test_feature_compatibility_is_enforced(self) -> None:
        broken_history = self.history.drop(columns=["humidity"])
        with self.assertRaises(ValueError):
            recursive_temperature_forecast(self.model_bundle, broken_history, horizon=24)

    def test_no_future_data_leakage_from_unrelated_columns(self) -> None:
        # Add synthetic future-hint columns; predictions should remain unchanged.
        history_with_hints = self.history.copy()
        history_with_hints["future_hint_temperature"] = np.linspace(1000, 2000, len(history_with_hints))

        plain_result = recursive_temperature_forecast(self.model_bundle, self.history, horizon=24)
        hinted_result = recursive_temperature_forecast(self.model_bundle, history_with_hints, horizon=24)

        self.assertTrue(
            np.allclose(
                plain_result.forecast["predicted_temperature"].to_numpy(),
                hinted_result.forecast["predicted_temperature"].to_numpy(),
                atol=1e-10,
            )
        )

    def test_backtest_artifacts_are_generated(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            artifacts = run_recursive_24h_backtest(results_dir=Path(temp_dir) / "forecasting_24h", horizon=24, origin_stride=24)

            self.assertTrue(artifacts.metrics_path.exists())
            self.assertTrue(artifacts.predictions_path.exists())
            self.assertTrue(artifacts.horizon_error_path.exists())
            self.assertTrue(artifacts.plot_path.exists())

            horizon_error = pd.read_csv(artifacts.horizon_error_path)
            self.assertEqual(horizon_error["horizon"].tolist(), list(range(1, 25)))
            self.assertTrue(np.isfinite(horizon_error["mae"]).all())
            self.assertTrue(np.isfinite(horizon_error["rmse"]).all())


if __name__ == "__main__":
    unittest.main()
