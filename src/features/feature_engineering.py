"""Feature engineering for cleaned climate time series.

This module stays independent from model training. It transforms a cleaned,
chronologically ordered climate DataFrame into a model-ready feature matrix.
"""

from __future__ import annotations

import math
from typing import Iterable

import pandas as pd


TEMPORAL_COLUMNS = ("hour", "day_of_week", "day_of_year", "month")
LAG_COLUMNS = (
    "temperature_lag_1",
    "temperature_lag_3",
    "temperature_lag_6",
    "temperature_lag_12",
    "temperature_lag_24",
    "rainfall_lag_1",
    "rainfall_lag_6",
    "rainfall_lag_24",
    "humidity_lag_1",
    "humidity_lag_24",
)
ROLLING_COLUMNS = (
    "temperature_roll_mean_6",
    "temperature_roll_mean_24",
    "temperature_roll_std_24",
    "rainfall_roll_sum_6",
    "rainfall_roll_sum_24",
    "humidity_roll_mean_24",
)
TARGET_COLUMN = "target_temperature"


def validate_hourly_continuity(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure timestamps form a continuous hourly sequence with no gaps."""

    if "timestamp" not in df.columns:
        raise ValueError("timestamp column is required for feature engineering")

    ordered = df.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    timestamp_series = pd.to_datetime(ordered["timestamp"], errors="coerce")
    if timestamp_series.isna().any():
        raise ValueError("timestamp column contains invalid values")

    if len(timestamp_series) > 1:
        deltas = timestamp_series.diff().dropna()
        expected_delta = pd.Timedelta(hours=1)
        if not deltas.eq(expected_delta).all():
            raise ValueError("timestamps must be continuous hourly observations")

    return ordered


def _add_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    timestamp = pd.to_datetime(df["timestamp"])
    featured = df.copy()
    featured["hour"] = timestamp.dt.hour
    featured["day_of_week"] = timestamp.dt.dayofweek
    featured["day_of_year"] = timestamp.dt.dayofyear
    featured["month"] = timestamp.dt.month

    featured["hour_sin"] = featured["hour"].apply(lambda value: math.sin(2 * math.pi * value / 24.0))
    featured["hour_cos"] = featured["hour"].apply(lambda value: math.cos(2 * math.pi * value / 24.0))
    featured["month_sin"] = featured["month"].apply(lambda value: math.sin(2 * math.pi * (value - 1) / 12.0))
    featured["month_cos"] = featured["month"].apply(lambda value: math.cos(2 * math.pi * (value - 1) / 12.0))
    return featured


def _add_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    featured = df.copy()
    featured["temperature_lag_1"] = featured["temperature"].shift(1)
    featured["temperature_lag_3"] = featured["temperature"].shift(3)
    featured["temperature_lag_6"] = featured["temperature"].shift(6)
    featured["temperature_lag_12"] = featured["temperature"].shift(12)
    featured["temperature_lag_24"] = featured["temperature"].shift(24)

    featured["rainfall_lag_1"] = featured["rainfall"].shift(1)
    featured["rainfall_lag_6"] = featured["rainfall"].shift(6)
    featured["rainfall_lag_24"] = featured["rainfall"].shift(24)

    featured["humidity_lag_1"] = featured["humidity"].shift(1)
    featured["humidity_lag_24"] = featured["humidity"].shift(24)
    return featured


def _add_rolling_features(df: pd.DataFrame) -> pd.DataFrame:
    featured = df.copy()
    temperature = featured["temperature"]
    rainfall = featured["rainfall"]
    humidity = featured["humidity"]

    featured["temperature_roll_mean_6"] = temperature.rolling(window=6, min_periods=1).mean()
    featured["temperature_roll_mean_24"] = temperature.rolling(window=24, min_periods=1).mean()
    featured["temperature_roll_std_24"] = temperature.rolling(window=24, min_periods=2).std(ddof=0)
    featured["rainfall_roll_sum_6"] = rainfall.rolling(window=6, min_periods=1).sum()
    featured["rainfall_roll_sum_24"] = rainfall.rolling(window=24, min_periods=1).sum()
    featured["humidity_roll_mean_24"] = humidity.rolling(window=24, min_periods=1).mean()
    return featured


def _add_target(df: pd.DataFrame) -> pd.DataFrame:
    featured = df.copy()
    featured[TARGET_COLUMN] = featured["temperature"].shift(-1)
    return featured


def create_features(clean_df: pd.DataFrame) -> pd.DataFrame:
    """Build a model-ready feature matrix from a cleaned climate DataFrame."""

    if clean_df.empty:
        return clean_df.copy()

    ordered = validate_hourly_continuity(clean_df)
    featured = ordered.copy()
    featured = _add_temporal_features(featured)
    featured = _add_lag_features(featured)
    featured = _add_rolling_features(featured)
    featured = _add_target(featured)

    return featured


def feature_columns() -> tuple[str, ...]:
    """Return the engineered feature names in creation order."""

    return TEMPORAL_COLUMNS + ("hour_sin", "hour_cos", "month_sin", "month_cos") + LAG_COLUMNS + ROLLING_COLUMNS + (TARGET_COLUMN,)
