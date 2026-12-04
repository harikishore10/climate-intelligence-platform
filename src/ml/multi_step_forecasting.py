"""Recursive multi-step forecasting built on the one-hour model contract."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Sequence

import numpy as np
import pandas as pd

from src.features.feature_engineering import create_features
from src.ml.forecasting import ForecastModelBundle


BASE_ENV_COLUMNS = (
    "timestamp",
    "location",
    "latitude",
    "longitude",
    "temperature",
    "humidity",
    "pressure",
    "rainfall",
    "wind_speed",
    "wind_direction",
    "aqi",
    "pm25",
    "pm10",
    "soil_moisture",
)

MAX_RECURSIVE_CONTEXT_ROWS = 72


@dataclass(frozen=True, slots=True)
class RecursiveForecastResult:
    """Container for recursive multi-step forecast output."""

    origin_timestamp: pd.Timestamp
    forecast: pd.DataFrame


def _validate_horizon(horizon: int) -> None:
    if not isinstance(horizon, int):
        raise TypeError("horizon must be an integer")
    if horizon <= 0:
        raise ValueError("horizon must be greater than 0")


def _prepare_history(historical_data: pd.DataFrame) -> pd.DataFrame:
    missing_columns = [column for column in BASE_ENV_COLUMNS if column not in historical_data.columns]
    if missing_columns:
        raise ValueError(f"historical data is missing required columns: {', '.join(missing_columns)}")

    history = historical_data.loc[:, list(BASE_ENV_COLUMNS)].copy()
    history["timestamp"] = pd.to_datetime(history["timestamp"], errors="coerce").dt.round("h")
    if history["timestamp"].isna().any():
        raise ValueError("historical data contains invalid timestamps")

    history = history.drop_duplicates(subset=["timestamp"], keep="last").sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    if len(history) < 24:
        raise ValueError("historical data must contain at least 24 hourly rows for recursive forecasting")

    deltas = history["timestamp"].diff().dropna()
    if not deltas.eq(pd.Timedelta(hours=1)).all():
        raise ValueError("historical data timestamps must be continuous hourly observations")

    return history


def _build_feature_row(
    model_bundle: ForecastModelBundle,
    history_sequence: pd.DataFrame,
) -> pd.DataFrame:
    context_frame = history_sequence.tail(MAX_RECURSIVE_CONTEXT_ROWS).copy()
    feature_frame = create_features(context_frame)
    current_row = feature_frame.iloc[-1]

    missing_features = [column for column in model_bundle.feature_columns if column not in current_row.index]
    if missing_features:
        raise ValueError(f"feature compatibility error, missing columns: {', '.join(missing_features)}")

    x_values = pd.DataFrame(
        [[current_row[column] for column in model_bundle.feature_columns]],
        columns=list(model_bundle.feature_columns),
    )
    if x_values.isna().any().any():
        raise ValueError("generated recursive features contain NaN values")

    return x_values


def recursive_temperature_forecast(
    model_bundle: ForecastModelBundle,
    historical_data: pd.DataFrame,
    horizon: int = 24,
) -> RecursiveForecastResult:
    """Generate recursive hourly temperature predictions.

    This function uses only historical observations plus previously predicted
    temperatures. It never reads actual future observations.
    """

    _validate_horizon(horizon)
    history_sequence = _prepare_history(historical_data)

    origin_timestamp = pd.Timestamp(history_sequence.iloc[-1]["timestamp"])
    template_row = history_sequence.iloc[-1].copy()

    forecast_rows = []
    for step in range(1, horizon + 1):
        x_values = _build_feature_row(model_bundle, history_sequence)
        predicted_temperature = float(model_bundle.model.predict(x_values)[0])

        next_timestamp = origin_timestamp + timedelta(hours=step)
        forecast_rows.append(
            {
                "origin_timestamp": origin_timestamp,
                "timestamp": next_timestamp,
                "horizon": step,
                "predicted_temperature": predicted_temperature,
            }
        )

        # Append only the predicted temperature into a temporary recursive path.
        next_row = template_row.copy()
        next_row["timestamp"] = next_timestamp
        next_row["temperature"] = predicted_temperature
        history_sequence = pd.concat([history_sequence, pd.DataFrame([next_row])], ignore_index=True)

    forecast_frame = pd.DataFrame(forecast_rows)
    return RecursiveForecastResult(origin_timestamp=origin_timestamp, forecast=forecast_frame)
