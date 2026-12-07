"""Anomaly detection using baseline statistics and Isolation Forest."""

from __future__ import annotations

import json
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.data.generate_synthetic import SyntheticAnomalyEvent, generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.baseline import BASELINE_FIELDS, BaselineSummary, calculate_baseline, calculate_z_score, lookup_baseline


DEFAULT_ML_FEATURE_COLUMNS = (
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
DEFAULT_STAT_VARIABLES = BASELINE_FIELDS


@dataclass(frozen=True, slots=True)
class IsolationForestBundle:
    """Persistable Isolation Forest model bundle."""

    model: IsolationForest
    feature_columns: tuple[str, ...]
    contamination: float
    random_state: int


def _validate_frame(df: pd.DataFrame, required_columns: Sequence[str]) -> pd.DataFrame:
    missing_columns = [column for column in required_columns if column not in df.columns]
    if missing_columns:
        raise ValueError(f"missing required columns: {', '.join(missing_columns)}")

    frame = df.copy()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    if frame["timestamp"].isna().any():
        raise ValueError("timestamp column contains invalid values")
    frame = frame.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    return frame


def _extract_ml_features(df: pd.DataFrame, feature_columns: Sequence[str]) -> pd.DataFrame:
    frame = df.loc[:, list(feature_columns)].apply(pd.to_numeric, errors="coerce")
    if frame.isna().any().any():
        raise ValueError("Isolation Forest features contain missing or non-numeric values")
    return frame


def train_isolation_forest(
    clean_df: pd.DataFrame,
    feature_columns: Sequence[str] = DEFAULT_ML_FEATURE_COLUMNS,
    contamination: float = 0.02,
    random_state: int = 42,
) -> IsolationForestBundle:
    """Fit Isolation Forest over the environmental feature space."""

    if contamination <= 0.0 or contamination >= 0.5:
        raise ValueError("contamination must be in the interval (0, 0.5)")

    required_columns = ["timestamp", *feature_columns]
    frame = _validate_frame(clean_df, required_columns)
    x_values = _extract_ml_features(frame, feature_columns)

    model = IsolationForest(
        n_estimators=300,
        contamination=contamination,
        random_state=random_state,
        n_jobs=1,
    )
    model.fit(x_values)
    return IsolationForestBundle(
        model=model,
        feature_columns=tuple(feature_columns),
        contamination=contamination,
        random_state=random_state,
    )


def predict_isolation_forest(model_bundle: IsolationForestBundle, clean_df: pd.DataFrame) -> np.ndarray:
    """Predict anomaly labels; returns True for anomalous rows."""

    required_columns = ["timestamp", *model_bundle.feature_columns]
    frame = _validate_frame(clean_df, required_columns)
    x_values = _extract_ml_features(frame, model_bundle.feature_columns)
    labels = model_bundle.model.predict(x_values)
    return labels == -1


def calculate_isolation_scores(model_bundle: IsolationForestBundle, clean_df: pd.DataFrame) -> np.ndarray:
    """Return positive-going anomaly scores where larger means more anomalous."""

    required_columns = ["timestamp", *model_bundle.feature_columns]
    frame = _validate_frame(clean_df, required_columns)
    x_values = _extract_ml_features(frame, model_bundle.feature_columns)
    return -model_bundle.model.decision_function(x_values)


def save_anomaly_model(model_bundle: IsolationForestBundle, path: str | Path) -> Path:
    """Save an Isolation Forest model bundle to disk."""

    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as file_handle:
        pickle.dump(model_bundle, file_handle)
    return output_path


class _AnomalyUnpickler(pickle.Unpickler):
    def find_class(self, module: str, name: str) -> type:
        if name == "IsolationForestBundle":
            return IsolationForestBundle
        return super().find_class(module, name)


def load_anomaly_model(path: str | Path) -> IsolationForestBundle:
    """Load a persisted Isolation Forest bundle."""

    with Path(path).open("rb") as file_handle:
        bundle = _AnomalyUnpickler(file_handle).load()
    if not isinstance(bundle, IsolationForestBundle):
        raise TypeError("loaded object is not an IsolationForestBundle")
    return bundle


def classify_severity(
    z_score: float,
    percentile_flag: bool,
    ml_anomaly_flag: bool,
    observed_value: float,
    baseline_stats: Mapping[str, float],
) -> str:
    """Map anomaly signal strength to severity classes."""

    abs_z = abs(z_score) if np.isfinite(z_score) else 0.0
    p99 = float(baseline_stats.get("p99", np.nan))
    p5 = float(baseline_stats.get("p5", np.nan))
    extreme_percentile = (np.isfinite(p99) and observed_value > p99) or (np.isfinite(p5) and observed_value < p5)

    if abs_z >= 4.0 or (ml_anomaly_flag and extreme_percentile):
        return "CRITICAL"
    if abs_z >= 3.0 or (ml_anomaly_flag and percentile_flag):
        return "HIGH"
    if abs_z >= 2.0 or percentile_flag or ml_anomaly_flag:
        return "MODERATE"
    return "LOW"


def _build_reason(variable: str, z_score: float, percentile_flag: bool, ml_anomaly_flag: bool) -> str:
    reasons: list[str] = []
    if np.isfinite(z_score):
        reasons.append(f"{variable} z-score={z_score:.2f}")
    if percentile_flag:
        reasons.append(f"{variable} outside historical percentile band")
    if ml_anomaly_flag:
        reasons.append("multivariate Isolation Forest anomaly")
    return "; ".join(reasons) if reasons else f"{variable} deviation from baseline"


def _stat_signal(
    variable: str,
    observed_value: float,
    timestamp: pd.Timestamp,
    baseline: BaselineSummary,
    zscore_threshold: float,
) -> Dict[str, object]:
    baseline_stats = lookup_baseline(baseline, variable, timestamp=timestamp)
    z_score = float(calculate_z_score(observed_value, baseline_stats))
    deviation = float(observed_value - float(baseline_stats["mean"]))
    p5 = float(baseline_stats.get("p5", np.nan))
    p95 = float(baseline_stats.get("p95", np.nan))
    # Strict bounds: in dry months rainfall has p5 == p95 == 0, so "<=" would flag every dry hour.
    percentile_flag = (np.isfinite(p5) and observed_value < p5) or (np.isfinite(p95) and observed_value > p95)
    # A p5/p95 band covers ~10% of normal hours per variable, so it informs severity but never triggers.
    statistical_flag = np.isfinite(z_score) and abs(z_score) >= zscore_threshold

    return {
        "baseline_stats": {key: float(value) for key, value in baseline_stats.items()},
        "z_score": z_score,
        "deviation": deviation,
        "percentile_flag": bool(percentile_flag),
        "statistical_flag": bool(statistical_flag),
    }


def detect_anomalies(
    clean_df: pd.DataFrame,
    baseline: BaselineSummary,
    model_bundle: IsolationForestBundle | None = None,
    variables: Sequence[str] = DEFAULT_STAT_VARIABLES,
    zscore_threshold: float = 2.5,
) -> pd.DataFrame:
    """Combine baseline and ML anomaly signals into structured detections.

    With a model bundle, a row is reported only when the Isolation Forest flags it and at
    least one variable exceeds the z-score threshold. Without one, the z-score alone decides.
    """

    if zscore_threshold <= 0:
        raise ValueError("zscore_threshold must be greater than zero")
    if not variables:
        raise ValueError("variables must contain at least one variable")

    required_columns = ["timestamp", *variables]
    frame = _validate_frame(clean_df, required_columns)

    for variable in variables:
        if variable not in BASELINE_FIELDS:
            raise ValueError(f"unsupported statistical variable: {variable}")

    ml_flags = np.zeros(len(frame), dtype=bool)
    ml_scores = np.zeros(len(frame), dtype=float)
    if model_bundle is not None:
        ml_flags = predict_isolation_forest(model_bundle, frame)
        ml_scores = calculate_isolation_scores(model_bundle, frame)

    detections: list[dict[str, object]] = []
    for index, row in frame.iterrows():
        timestamp = pd.Timestamp(row["timestamp"])
        row_ml_flag = bool(ml_flags[index])
        if model_bundle is not None and not row_ml_flag:
            continue

        variable_signals: list[dict[str, object]] = []
        for variable in variables:
            observed_value = float(pd.to_numeric(row[variable], errors="coerce"))
            if not np.isfinite(observed_value):
                continue

            signal = _stat_signal(variable, observed_value, timestamp, baseline, zscore_threshold)
            signal.update(
                {
                    "variable": variable,
                    "observed_value": observed_value,
                }
            )
            variable_signals.append(signal)

        for item in (signal for signal in variable_signals if signal["statistical_flag"]):
            baseline_stats = item["baseline_stats"]
            z_score = float(item["z_score"])
            percentile_flag = bool(item["percentile_flag"])
            severity = classify_severity(z_score, percentile_flag, row_ml_flag, float(item["observed_value"]), baseline_stats)
            reason = _build_reason(str(item["variable"]), z_score, percentile_flag, row_ml_flag)

            detections.append(
                {
                    "timestamp": timestamp,
                    "variable": str(item["variable"]),
                    "observed_value": float(item["observed_value"]),
                    "baseline_statistics": baseline_stats,
                    "deviation": float(item["deviation"]),
                    "z_score": z_score,
                    "percentile_anomaly": percentile_flag,
                    "ml_anomaly": row_ml_flag,
                    "ml_score": float(ml_scores[index]) if model_bundle is not None else 0.0,
                    "severity": severity,
                    "reason": reason,
                }
            )

    anomaly_frame = pd.DataFrame(detections)
    if anomaly_frame.empty:
        return pd.DataFrame(
            columns=[
                "timestamp",
                "variable",
                "observed_value",
                "baseline_statistics",
                "deviation",
                "z_score",
                "percentile_anomaly",
                "ml_anomaly",
                "ml_score",
                "severity",
                "reason",
            ]
        )

    return anomaly_frame.sort_values(["timestamp", "variable"], kind="mergesort").reset_index(drop=True)


def _expand_event_timestamps(events: Sequence[SyntheticAnomalyEvent]) -> set[pd.Timestamp]:
    timestamps: set[pd.Timestamp] = set()
    for event in events:
        current = pd.Timestamp(event.start)
        end = pd.Timestamp(event.end)
        while current <= end:
            timestamps.add(current)
            current += pd.Timedelta(hours=1)
    return timestamps


def evaluate_anomaly_detection(
    detections: pd.DataFrame,
    events: Sequence[SyntheticAnomalyEvent],
    timeline: pd.Series,
) -> Dict[str, float]:
    """Evaluate timestamp-level anomaly detection against synthetic labels."""

    timeline_set = {pd.Timestamp(item) for item in pd.to_datetime(timeline)}
    truth = _expand_event_timestamps(events).intersection(timeline_set)
    predicted = {pd.Timestamp(item) for item in pd.to_datetime(detections["timestamp"]).dropna().unique()}

    tp = len(predicted.intersection(truth))
    fp = len(predicted - truth)
    fn = len(truth - predicted)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "tp": float(tp),
        "fp": float(fp),
        "fn": float(fn),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
    }


def run_anomaly_evaluation(results_dir: str | Path = Path("results") / "anomaly") -> dict[str, Path]:
    """Run anomaly detection evaluation and persist artifacts."""

    dataset = generate_synthetic_climate_dataset()
    clean_df = preprocess([record.to_dict() for record in dataset.records])
    baseline = calculate_baseline(clean_df)
    model_bundle = train_isolation_forest(clean_df)

    detections = detect_anomalies(clean_df, baseline, model_bundle=model_bundle, variables=DEFAULT_STAT_VARIABLES)
    metrics = evaluate_anomaly_detection(detections, dataset.anomaly_events, clean_df["timestamp"])

    output_dir = Path(results_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    metrics_path = output_dir / "metrics.json"
    detections_path = output_dir / "detections.csv"
    events_path = output_dir / "synthetic_events.csv"
    model_path = output_dir / "isolation_forest.pkl"

    with metrics_path.open("w", encoding="utf-8") as file_handle:
        json.dump(metrics, file_handle, indent=2, sort_keys=True)

    detections.to_csv(detections_path, index=False)
    save_anomaly_model(model_bundle, model_path)

    events_frame = pd.DataFrame(
        [
            {
                "kind": event.kind,
                "start": pd.Timestamp(event.start),
                "end": pd.Timestamp(event.end),
                "affected_fields": ",".join(event.affected_fields),
                "magnitude": event.magnitude,
            }
            for event in dataset.anomaly_events
        ]
    )
    events_frame.to_csv(events_path, index=False)

    return {
        "metrics": metrics_path,
        "detections": detections_path,
        "events": events_path,
        "model": model_path,
    }


if __name__ == "__main__":
    run_anomaly_evaluation()
