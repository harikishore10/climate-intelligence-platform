"""Forecasting pipeline for one-hour-ahead temperature prediction."""

from __future__ import annotations

import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Mapping, Sequence

import numpy as np
import pandas as pd
from xgboost import XGBRegressor


TARGET_COLUMN = "target_temperature"
TIMESTAMP_COLUMN = "timestamp"


@dataclass(frozen=True, slots=True)
class ForecastPreparedData:
    """Feature matrix and labels ready for forecasting."""

    frame: pd.DataFrame
    feature_columns: tuple[str, ...]
    target_column: str = TARGET_COLUMN


@dataclass(frozen=True, slots=True)
class TemporalSplit:
    """Chronological train/validation/test split."""

    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


@dataclass(frozen=True, slots=True)
class ForecastModelBundle:
    """Trained forecasting model with metadata needed for inference."""

    model: XGBRegressor
    feature_columns: tuple[str, ...]
    target_column: str = TARGET_COLUMN
    model_name: str = "xgboost"


def _sort_and_validate_frame(df: pd.DataFrame) -> pd.DataFrame:
    if TIMESTAMP_COLUMN not in df.columns:
        raise ValueError("timestamp column is required for forecasting")

    ordered = df.copy()
    ordered[TIMESTAMP_COLUMN] = pd.to_datetime(ordered[TIMESTAMP_COLUMN], errors="coerce")
    if ordered[TIMESTAMP_COLUMN].isna().any():
        raise ValueError("timestamp column contains invalid values")

    ordered = ordered.sort_values(TIMESTAMP_COLUMN, kind="mergesort").reset_index(drop=True)
    return ordered


def _resolve_feature_columns(frame: pd.DataFrame) -> tuple[str, ...]:
    numeric_columns = frame.select_dtypes(include=["number"]).columns.tolist()
    feature_columns = [column for column in numeric_columns if column != TARGET_COLUMN]
    return tuple(feature_columns)


def prepare_forecasting_data(feature_df: pd.DataFrame) -> ForecastPreparedData:
    """Prepare a cleaned feature DataFrame for forecasting.

    The prepared data keeps the timestamp for chronology and the target column
    for supervised learning while selecting numeric feature columns only.
    """

    ordered = _sort_and_validate_frame(feature_df)
    if TARGET_COLUMN not in ordered.columns:
        raise ValueError("target_temperature column is required for forecasting")

    prepared = ordered.loc[ordered[TARGET_COLUMN].notna()].copy()
    feature_columns = _resolve_feature_columns(prepared)
    return ForecastPreparedData(frame=prepared, feature_columns=feature_columns)


def split_temporal(
    prepared: pd.DataFrame,
    train_ratio: float = 0.7,
    validation_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> TemporalSplit:
    """Split a prepared forecasting frame chronologically.

    No shuffling is performed. This protects the model from future-information
    leakage.
    """

    total_ratio = train_ratio + validation_ratio + test_ratio
    if not np.isclose(total_ratio, 1.0):
        raise ValueError("train_ratio, validation_ratio, and test_ratio must sum to 1.0")

    ordered = _sort_and_validate_frame(prepared)
    row_count = len(ordered)
    if row_count < 3:
        raise ValueError("at least three rows are required for temporal splitting")

    train_end = max(1, int(row_count * train_ratio))
    validation_end = max(train_end + 1, train_end + int(row_count * validation_ratio))
    validation_end = min(validation_end, row_count - 1)

    train = ordered.iloc[:train_end].reset_index(drop=True)
    validation = ordered.iloc[train_end:validation_end].reset_index(drop=True)
    test = ordered.iloc[validation_end:].reset_index(drop=True)

    if validation.empty or test.empty:
        raise ValueError("temporal split produced an empty validation or test set")

    return TemporalSplit(train=train, validation=validation, test=test)


def _extract_xy(frame: pd.DataFrame, feature_columns: Sequence[str]) -> tuple[pd.DataFrame, pd.Series]:
    features = frame.loc[:, list(feature_columns)].copy()
    target = pd.to_numeric(frame[TARGET_COLUMN], errors="coerce")
    return features, target


def _default_model_params(random_state: int = 42) -> Dict[str, object]:
    return {
        "n_estimators": 400,
        "learning_rate": 0.05,
        "max_depth": 6,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "objective": "reg:squarederror",
        "tree_method": "hist",
        "eval_metric": "rmse",
        "random_state": random_state,
        "n_jobs": 1,
    }


def train_model(
    train_frame: pd.DataFrame,
    validation_frame: pd.DataFrame | None = None,
    feature_columns: Sequence[str] | None = None,
    model_params: Mapping[str, object] | None = None,
    random_state: int = 42,
) -> ForecastModelBundle:
    """Train an XGBoost regressor for one-hour-ahead temperature prediction."""

    if TARGET_COLUMN not in train_frame.columns:
        raise ValueError("target_temperature column is required for training")

    ordered_train = _sort_and_validate_frame(train_frame)
    if feature_columns is None:
        feature_columns = _resolve_feature_columns(ordered_train)

    x_train, y_train = _extract_xy(ordered_train, feature_columns)

    params = _default_model_params(random_state=random_state)
    if model_params is not None:
        params.update(dict(model_params))

    model = XGBRegressor(**params)

    fit_kwargs: Dict[str, object] = {"verbose": False}
    if validation_frame is not None and not validation_frame.empty:
        ordered_validation = _sort_and_validate_frame(validation_frame)
        x_validation, y_validation = _extract_xy(ordered_validation, feature_columns)
        fit_kwargs["eval_set"] = [(x_validation, y_validation)]

    model.fit(x_train, y_train, **fit_kwargs)
    return ForecastModelBundle(model=model, feature_columns=tuple(feature_columns))


def predict(model_bundle: ForecastModelBundle, frame: pd.DataFrame) -> np.ndarray:
    """Predict next-hour temperature for each row in a feature frame."""

    ordered = _sort_and_validate_frame(frame)
    x_values = ordered.loc[:, list(model_bundle.feature_columns)]
    predictions = model_bundle.model.predict(x_values)
    return np.asarray(predictions, dtype=float)


def persistence_predict(frame: pd.DataFrame) -> np.ndarray:
    """Persistence baseline: predict next-hour temperature as the current temperature."""

    ordered = _sort_and_validate_frame(frame)
    if "temperature" not in ordered.columns:
        raise ValueError("temperature column is required for persistence forecasting")
    return pd.to_numeric(ordered["temperature"], errors="coerce").to_numpy(dtype=float)


def evaluate(actual: Sequence[float] | pd.Series, predicted: Sequence[float] | pd.Series) -> Dict[str, float]:
    """Compute MAE, RMSE, and R-squared."""

    actual_array = np.asarray(actual, dtype=float)
    predicted_array = np.asarray(predicted, dtype=float)
    if actual_array.shape != predicted_array.shape:
        raise ValueError("actual and predicted values must have the same shape")

    residuals = actual_array - predicted_array
    mae = float(np.mean(np.abs(residuals)))
    rmse = float(np.sqrt(np.mean(np.square(residuals))))
    total_variance = float(np.sum(np.square(actual_array - np.mean(actual_array))))
    if total_variance == 0.0:
        r2 = 0.0
    else:
        r2 = float(1.0 - (np.sum(np.square(residuals)) / total_variance))

    return {"mae": mae, "rmse": rmse, "r2": r2}


def save_model(model_bundle: ForecastModelBundle, path: str | Path) -> Path:
    """Persist a trained forecasting model bundle to disk."""

    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as file_handle:
        pickle.dump(model_bundle, file_handle)
    return output_path


class _ForecastUnpickler(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> type:
        if name == "ForecastModelBundle":
            return ForecastModelBundle
        return super().find_class(module, name)


def load_model(path: str | Path) -> ForecastModelBundle:
    """Load a persisted forecasting model bundle from disk."""

    with Path(path).open("rb") as file_handle:
        bundle = _ForecastUnpickler(file_handle).load()
    if not isinstance(bundle, ForecastModelBundle):
        raise TypeError("loaded object is not a ForecastModelBundle")
    return bundle


def build_prediction_frame(frame: pd.DataFrame, predictions: Sequence[float]) -> pd.DataFrame:
    """Create a compact forecast output for downstream consumers."""

    ordered = _sort_and_validate_frame(frame)
    actual = pd.to_numeric(ordered[TARGET_COLUMN], errors="coerce")
    forecast = pd.DataFrame(
        {
            "timestamp": ordered[TIMESTAMP_COLUMN].astype(str),
            "actual_temperature": actual,
            "predicted_temperature": np.asarray(predictions, dtype=float),
        }
    )
    forecast["error"] = forecast["predicted_temperature"] - forecast["actual_temperature"]
    return forecast
