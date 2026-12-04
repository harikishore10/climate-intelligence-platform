"""Forecasting evaluation experiment for the synthetic climate pipeline."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.feature_engineering import create_features
from src.ml.forecasting import (
    ForecastModelBundle,
    build_prediction_frame,
    evaluate,
    persistence_predict,
    predict,
    prepare_forecasting_data,
    save_model,
    split_temporal,
    train_model,
)


DEFAULT_RESULTS_DIR = Path("results") / "forecasting"


@dataclass(frozen=True, slots=True)
class ForecastExperimentArtifacts:
    """Locations for the experiment outputs."""

    results_dir: Path
    metrics_path: Path
    predictions_path: Path
    feature_importance_path: Path
    actual_vs_predicted_plot_path: Path
    prediction_error_plot_path: Path
    model_path: Path


def build_experiment_frames() -> Dict[str, pd.DataFrame]:
    """Build the cleaned, feature-engineered, and split forecasting frames."""

    dataset = generate_synthetic_climate_dataset()
    clean_df = preprocess([record.to_dict() for record in dataset.records])
    features_df = create_features(clean_df)
    prepared = prepare_forecasting_data(features_df)
    split = split_temporal(prepared.frame)

    return {
        "clean": clean_df,
        "features": features_df,
        "prepared": prepared.frame,
        "train": split.train,
        "validation": split.validation,
        "test": split.test,
        "feature_columns": pd.DataFrame({"feature": list(prepared.feature_columns)}),
    }


def validate_target_alignment(feature_df: pd.DataFrame) -> None:
    """Ensure each target equals the next timestamp's temperature."""

    ordered = feature_df.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    actual_next_temperature = ordered["temperature"].shift(-1)
    comparison = ordered["target_temperature"].iloc[:-1].reset_index(drop=True)
    if not comparison.equals(actual_next_temperature.iloc[:-1].reset_index(drop=True)):
        raise ValueError("target_temperature is not aligned to the next-hour temperature")


def validate_chronological_split(train_df: pd.DataFrame, validation_df: pd.DataFrame, test_df: pd.DataFrame) -> None:
    """Ensure the split periods are strictly chronological."""

    if train_df.empty or validation_df.empty or test_df.empty:
        raise ValueError("all split frames must be non-empty")

    train_max = pd.to_datetime(train_df["timestamp"]).max()
    validation_min = pd.to_datetime(validation_df["timestamp"]).min()
    validation_max = pd.to_datetime(validation_df["timestamp"]).max()
    test_min = pd.to_datetime(test_df["timestamp"]).min()

    if not (train_max < validation_min and validation_max < test_min):
        raise ValueError("split frames are not strictly chronological")


def validate_no_feature_leakage(train_df: pd.DataFrame, validation_df: pd.DataFrame, test_df: pd.DataFrame) -> None:
    """Ensure the feature frames do not contain target leakage or time travel."""

    for frame in (train_df, validation_df, test_df):
        if "target_temperature" not in frame.columns:
            raise ValueError("target_temperature is required for leakage validation")

        feature_columns = [column for column in frame.columns if column not in {"timestamp", "location", "target_temperature"}]
        if "target_temperature" in feature_columns:
            raise ValueError("target_temperature leaked into feature columns")

    validate_chronological_split(train_df, validation_df, test_df)


def _save_json(path: Path, payload: Dict[str, object]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file_handle:
        json.dump(payload, file_handle, indent=2, sort_keys=True)
    return path


def _save_csv(path: Path, frame: pd.DataFrame) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return path


def _plot_actual_vs_predicted(path: Path, prediction_frame: pd.DataFrame, title: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(prediction_frame["timestamp"], prediction_frame["actual_temperature"], label="Actual", linewidth=1.2)
    ax.plot(prediction_frame["timestamp"], prediction_frame["predicted_temperature"], label="Predicted", linewidth=1.2)
    ax.set_title(title)
    ax.set_xlabel("Timestamp")
    ax.set_ylabel("Temperature (°C)")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _plot_prediction_error(path: Path, prediction_frame: pd.DataFrame, title: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(prediction_frame["timestamp"], prediction_frame["error"], label="Prediction error", color="#b04f2f", linewidth=1.0)
    ax.axhline(0.0, color="#333333", linestyle="--", linewidth=1.0)
    ax.set_title(title)
    ax.set_xlabel("Timestamp")
    ax.set_ylabel("Predicted - Actual (°C)")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def extract_feature_importance(model_bundle: ForecastModelBundle) -> pd.DataFrame:
    """Return sorted feature importance from the trained XGBoost model."""

    importance = getattr(model_bundle.model, "feature_importances_", None)
    if importance is None:
        raise ValueError("model does not expose feature importances")

    frame = pd.DataFrame(
        {
            "feature": list(model_bundle.feature_columns),
            "importance": np.asarray(importance, dtype=float),
        }
    )
    frame = frame.sort_values(["importance", "feature"], ascending=[False, True]).reset_index(drop=True)
    return frame


def run_forecasting_experiment(results_dir: Path = DEFAULT_RESULTS_DIR) -> ForecastExperimentArtifacts:
    """Run the end-to-end forecasting evaluation experiment."""

    dataset = generate_synthetic_climate_dataset()
    clean_df = preprocess([record.to_dict() for record in dataset.records])
    features_df = create_features(clean_df)
    validate_target_alignment(features_df)

    prepared = prepare_forecasting_data(features_df)
    split = split_temporal(prepared.frame)
    validate_chronological_split(split.train, split.validation, split.test)
    validate_no_feature_leakage(split.train, split.validation, split.test)

    model_bundle = train_model(
        split.train,
        validation_frame=split.validation,
        feature_columns=prepared.feature_columns,
    )

    persistence_predictions = persistence_predict(split.test)
    model_predictions = predict(model_bundle, split.test)
    actual = pd.to_numeric(split.test["target_temperature"], errors="coerce")

    persistence_metrics = evaluate(actual, persistence_predictions)
    model_metrics = evaluate(actual, model_predictions)

    prediction_frame = build_prediction_frame(split.test, model_predictions)
    feature_importance = extract_feature_importance(model_bundle)

    artifacts = ForecastExperimentArtifacts(
        results_dir=results_dir,
        metrics_path=results_dir / "metrics.json",
        predictions_path=results_dir / "predictions.csv",
        feature_importance_path=results_dir / "feature_importance.csv",
        actual_vs_predicted_plot_path=results_dir / "actual_vs_predicted.png",
        prediction_error_plot_path=results_dir / "prediction_error.png",
        model_path=results_dir / "forecast_model.pkl",
    )

    results_dir.mkdir(parents=True, exist_ok=True)
    save_model(model_bundle, artifacts.model_path)
    _save_json(
        artifacts.metrics_path,
        {
            "persistence": persistence_metrics,
            "xgboost": model_metrics,
            "test_rows": int(len(split.test)),
        },
    )
    _save_csv(artifacts.predictions_path, prediction_frame)
    _save_csv(artifacts.feature_importance_path, feature_importance)
    _plot_actual_vs_predicted(artifacts.actual_vs_predicted_plot_path, prediction_frame, "Forecast: Actual vs Predicted")
    _plot_prediction_error(artifacts.prediction_error_plot_path, prediction_frame, "Forecast: Prediction Error")

    return artifacts


if __name__ == "__main__":
    run_forecasting_experiment()
