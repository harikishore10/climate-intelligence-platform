"""Preprocessing pipeline for canonical climate records.

The pipeline is intentionally source-agnostic: synthetic and real datasets should
both be normalized into the same schema before feature engineering or ML.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence

import numpy as np
import pandas as pd

from src.schemas.climate_schema import CLIMATE_FIELD_ORDER


REQUIRED_COLUMNS = ("timestamp", "location", "latitude", "longitude")
OPTIONAL_NUMERIC_COLUMNS = (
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
OPTIONAL_NUMERIC_COLUMN_LIST = list(OPTIONAL_NUMERIC_COLUMNS)

EXPECTED_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_NUMERIC_COLUMNS


def _coerce_frame(data: pd.DataFrame | Sequence[Mapping[str, object]] | Iterable[Mapping[str, object]]) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        return data.copy()
    return pd.DataFrame(list(data))


def validate_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Validate the schema shape and required columns."""

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")

    validated = df.copy()
    validated = validated.loc[:, [column for column in validated.columns if column in EXPECTED_COLUMNS or column not in CLIMATE_FIELD_ORDER]]
    return validated


def normalize_timestamps(df: pd.DataFrame) -> pd.DataFrame:
    """Parse timestamps, remove invalid rows, and order chronologically."""

    normalized = df.copy()
    normalized["timestamp"] = pd.to_datetime(normalized["timestamp"], errors="coerce", utc=False)
    normalized = normalized.dropna(subset=["timestamp"])
    normalized["timestamp"] = normalized["timestamp"].dt.tz_localize(None)
    normalized = normalized.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    return normalized


def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Remove duplicated timestamp rows after sorting."""

    deduplicated = df.copy()
    deduplicated = deduplicated.sort_values("timestamp", kind="mergesort")
    deduplicated = deduplicated.drop_duplicates(subset=["timestamp"], keep="first")
    return deduplicated.reset_index(drop=True)


def handle_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Fill missing optional values while preserving required fields."""

    handled = df.copy()
    handled = handled.sort_values("timestamp", kind="mergesort").reset_index(drop=True)

    for column in OPTIONAL_NUMERIC_COLUMNS:
        if column not in handled.columns:
            handled[column] = np.nan

    handled[OPTIONAL_NUMERIC_COLUMN_LIST] = handled[OPTIONAL_NUMERIC_COLUMN_LIST].apply(pd.to_numeric, errors="coerce")
    handled[OPTIONAL_NUMERIC_COLUMN_LIST] = handled[OPTIONAL_NUMERIC_COLUMN_LIST].interpolate(method="linear", limit_direction="both")
    handled[OPTIONAL_NUMERIC_COLUMN_LIST] = handled[OPTIONAL_NUMERIC_COLUMN_LIST].ffill().bfill()
    defaults = {
        "rainfall": 0.0,
        "soil_moisture": 30.0,
        "aqi": 50.0,
        "pm25": 10.0,
        "pm10": 20.0,
        "wind_direction": 0.0,
        "wind_speed": 0.0,
        "temperature": 20.0,
        "humidity": 50.0,
        "pressure": 1013.25,
    }
    handled[OPTIONAL_NUMERIC_COLUMN_LIST] = handled[OPTIONAL_NUMERIC_COLUMN_LIST].fillna(defaults).fillna(0.0)

    for column in ["location"]:
        if column in handled.columns:
            handled[column] = handled[column].ffill().bfill()

    if handled[["timestamp", "location", "latitude", "longitude"]].isna().any().any():
        raise ValueError("Required fields contain missing values after missing-value handling")

    return handled


def validate_ranges(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce expected climate bounds for known fields."""

    validated = df.copy()

    if (validated["humidity"] < 0).any() or (validated["humidity"] > 100).any():
        raise ValueError("Humidity must be within 0-100")
    if (validated["rainfall"] < 0).any():
        raise ValueError("Rainfall cannot be negative")
    if (validated["temperature"] < -40).any() or (validated["temperature"] > 60).any():
        raise ValueError("Temperature must be within -40 to 60")
    if (validated["pressure"] < 870).any() or (validated["pressure"] > 1085).any():
        raise ValueError("Pressure must be within 870 to 1085")
    if (validated["wind_speed"] < 0).any() or (validated["wind_speed"] > 75).any():
        raise ValueError("Wind speed must be within 0 to 75")
    if (validated["wind_direction"] < 0).any() or (validated["wind_direction"] >= 360).any():
        raise ValueError("Wind direction must be within 0 to 359.999...")
    if (validated["aqi"] < 0).any():
        raise ValueError("AQI cannot be negative")
    if (validated["pm25"] < 0).any() or (validated["pm10"] < 0).any():
        raise ValueError("Particulate matter values cannot be negative")
    if (validated["soil_moisture"] < 0).any() or (validated["soil_moisture"] > 100).any():
        raise ValueError("Soil moisture must be within 0-100")

    return validated


def normalize_units(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize source-specific unit conventions into the standard schema."""

    normalized = df.copy()

    if "temperature_unit" in normalized.columns:
        celsius_mask = normalized["temperature_unit"].astype(str).str.lower().eq("c")
        fahrenheit_mask = normalized["temperature_unit"].astype(str).str.lower().eq("f")
        normalized.loc[fahrenheit_mask, "temperature"] = (normalized.loc[fahrenheit_mask, "temperature"] - 32.0) * (5.0 / 9.0)
        normalized.loc[celsius_mask, "temperature"] = normalized.loc[celsius_mask, "temperature"]

    if "rainfall_unit" in normalized.columns:
        millimeter_mask = normalized["rainfall_unit"].astype(str).str.lower().isin({"mm", "millimeter", "millimeters"})
        inch_mask = normalized["rainfall_unit"].astype(str).str.lower().isin({"in", "inch", "inches"})
        normalized.loc[inch_mask, "rainfall"] = normalized.loc[inch_mask, "rainfall"] * 25.4
        normalized.loc[millimeter_mask, "rainfall"] = normalized.loc[millimeter_mask, "rainfall"]

    for column in OPTIONAL_NUMERIC_COLUMNS:
        if column in normalized.columns:
            normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

    return normalized


def preprocess(data: pd.DataFrame | Sequence[Mapping[str, object]] | Iterable[Mapping[str, object]]) -> pd.DataFrame:
    """Clean climate data into the canonical ordered form."""

    df = _coerce_frame(data)
    df = validate_dataframe(df)
    df = normalize_timestamps(df)
    df = remove_duplicates(df)
    df = handle_missing_values(df)
    df = validate_ranges(df)
    df = normalize_units(df)
    df = df.sort_values("timestamp", kind="mergesort").reset_index(drop=True)

    ordered_columns = [column for column in EXPECTED_COLUMNS if column in df.columns]
    remaining_columns = [column for column in df.columns if column not in ordered_columns]
    return df.loc[:, ordered_columns + remaining_columns]
