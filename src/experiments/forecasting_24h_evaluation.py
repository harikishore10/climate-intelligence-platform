"""Backtest experiment for recursive 24-hour temperature forecasting."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.feature_engineering import create_features
from src.ml.forecasting import evaluate, prepare_forecasting_data, split_temporal, train_model
from src.ml.multi_step_forecasting import recursive_temperature_forecast


DEFAULT_RESULTS_DIR = Path("results") / "forecasting_24h"


@dataclass(frozen=True, slots=True)
class Forecast24hArtifacts:
    results_dir: Path
    metrics_path: Path
    predictions_path: Path
    horizon_error_path: Path
    plot_path: Path


def _evaluate_horizon_errors(predictions: pd.DataFrame) -> pd.DataFrame:
    grouped = predictions.groupby("horizon", sort=True)
    rows = []
    for horizon, frame in grouped:
        metrics = evaluate(frame["actual_temperature"], frame["predicted_temperature"])
        rows.append(
            {
                "horizon": int(horizon),
                "count": int(len(frame)),
                "mae": float(metrics["mae"]),
                "rmse": float(metrics["rmse"]),
            }
        )
    return pd.DataFrame(rows)


def _save_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file_handle:
        json.dump(payload, file_handle, indent=2, sort_keys=True)


def _plot_actual_vs_forecast(path: Path, predictions: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    first_origin = predictions["origin_timestamp"].min()
    frame = predictions.loc[predictions["origin_timestamp"] == first_origin].copy()
    frame = frame.sort_values("horizon", kind="mergesort")

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(frame["horizon"], frame["actual_temperature"], label="Actual", linewidth=1.4)
    ax.plot(frame["horizon"], frame["predicted_temperature"], label="Forecast", linewidth=1.4)
    ax.set_xlabel("Forecast horizon (hours)")
    ax.set_ylabel("Temperature (°C)")
    ax.set_title("Recursive 24h Forecast vs Actual (First Backtest Origin)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run_recursive_24h_backtest(
    results_dir: Path = DEFAULT_RESULTS_DIR,
    horizon: int = 24,
    origin_stride: int = 24,
) -> Forecast24hArtifacts:
    """Backtest recursive 24-hour forecasting on the synthetic test period."""

    if horizon <= 0:
        raise ValueError("horizon must be greater than 0")
    if origin_stride <= 0:
        raise ValueError("origin_stride must be greater than 0")

    dataset = generate_synthetic_climate_dataset()
    clean_df = preprocess([record.to_dict() for record in dataset.records])
    features_df = create_features(clean_df)
    prepared = prepare_forecasting_data(features_df)
    split = split_temporal(prepared.frame)

    model_bundle = train_model(split.train, validation_frame=split.validation, feature_columns=prepared.feature_columns)

    clean_lookup = clean_df.set_index(pd.to_datetime(clean_df["timestamp"]))["temperature"]
    test_timestamps = pd.to_datetime(split.test["timestamp"]).reset_index(drop=True)
    max_actual_timestamp = clean_lookup.index.max()

    all_predictions = []
    for row_index in range(0, len(test_timestamps), origin_stride):
        origin_timestamp = test_timestamps.iloc[row_index]
        forecast_end = origin_timestamp + pd.Timedelta(hours=horizon)
        if forecast_end > max_actual_timestamp:
            continue

        history = clean_df.loc[pd.to_datetime(clean_df["timestamp"]) <= origin_timestamp].copy()
        result = recursive_temperature_forecast(model_bundle, history, horizon=horizon)
        forecast_frame = result.forecast.copy()

        forecast_frame["actual_temperature"] = forecast_frame["timestamp"].map(clean_lookup)
        forecast_frame["error"] = forecast_frame["predicted_temperature"] - forecast_frame["actual_temperature"]
        all_predictions.append(forecast_frame)

    if not all_predictions:
        raise ValueError("no valid 24-hour backtest origins were produced")

    predictions = pd.concat(all_predictions, ignore_index=True)
    predictions = predictions.dropna(subset=["actual_temperature"]).reset_index(drop=True)

    overall_metrics = evaluate(predictions["actual_temperature"], predictions["predicted_temperature"])
    horizon_errors = _evaluate_horizon_errors(predictions)

    artifacts = Forecast24hArtifacts(
        results_dir=results_dir,
        metrics_path=results_dir / "metrics.json",
        predictions_path=results_dir / "predictions.csv",
        horizon_error_path=results_dir / "horizon_error.csv",
        plot_path=results_dir / "actual_vs_forecast.png",
    )

    results_dir.mkdir(parents=True, exist_ok=True)
    _save_json(
        artifacts.metrics_path,
        {
            "overall": {
                "mae": float(overall_metrics["mae"]),
                "rmse": float(overall_metrics["rmse"]),
                "r2": float(overall_metrics["r2"]),
            },
            "horizon": horizon,
            "origin_stride": origin_stride,
            "prediction_rows": int(len(predictions)),
        },
    )
    predictions.to_csv(artifacts.predictions_path, index=False)
    horizon_errors.to_csv(artifacts.horizon_error_path, index=False)
    _plot_actual_vs_forecast(artifacts.plot_path, predictions)

    return artifacts


if __name__ == "__main__":
    run_recursive_24h_backtest()
