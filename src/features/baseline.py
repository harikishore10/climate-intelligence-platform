"""Historical baseline statistics for cleaned climate time series."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, MutableMapping

import pandas as pd


BASELINE_FIELDS = ("temperature", "humidity", "pressure", "rainfall", "wind_speed")
BASELINE_PERCENTILES = (5, 25, 50, 75, 90, 95, 99)


@dataclass(frozen=True, slots=True)
class BaselineSummary:
    """Overall and month-wise historical statistics for climate variables."""

    overall: Dict[str, Dict[str, float]]
    monthly: Dict[int, Dict[str, Dict[str, float]]]


def _empty_stat_block() -> Dict[str, float]:
    return {
        "mean": float("nan"),
        "std": float("nan"),
        "min": float("nan"),
        "max": float("nan"),
        "p5": float("nan"),
        "p25": float("nan"),
        "p50": float("nan"),
        "p75": float("nan"),
        "p90": float("nan"),
        "p95": float("nan"),
        "p99": float("nan"),
    }


def _calculate_stats(series: pd.Series) -> Dict[str, float]:
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    if numeric.empty:
        return _empty_stat_block()

    stats = {
        "mean": float(numeric.mean()),
        "std": float(numeric.std(ddof=0)),
        "min": float(numeric.min()),
        "max": float(numeric.max()),
    }
    for percentile in BASELINE_PERCENTILES:
        stats[f"p{percentile}"] = float(numeric.quantile(percentile / 100.0))
    return stats


def calculate_baseline(clean_df: pd.DataFrame) -> BaselineSummary:
    """Calculate overall and month-wise baselines for the core climate fields."""

    if "timestamp" not in clean_df.columns:
        raise ValueError("timestamp column is required for baseline calculation")

    ordered = clean_df.copy()
    ordered["timestamp"] = pd.to_datetime(ordered["timestamp"], errors="coerce")
    if ordered["timestamp"].isna().any():
        raise ValueError("timestamp column contains invalid values")

    ordered = ordered.sort_values("timestamp", kind="mergesort").reset_index(drop=True)
    ordered["month"] = ordered["timestamp"].dt.month

    overall = {field: _calculate_stats(ordered[field]) for field in BASELINE_FIELDS}
    monthly: Dict[int, Dict[str, Dict[str, float]]] = {}
    for month, month_frame in ordered.groupby("month", sort=True):
        monthly[int(month)] = {field: _calculate_stats(month_frame[field]) for field in BASELINE_FIELDS}

    return BaselineSummary(overall=overall, monthly=monthly)


def lookup_baseline(
    baseline: BaselineSummary,
    field: str,
    month: int | None = None,
    timestamp: pd.Timestamp | str | None = None,
) -> Dict[str, float]:
    """Return baseline statistics for a field, optionally scoped to a month."""

    if field not in BASELINE_FIELDS:
        raise KeyError(f"Unsupported baseline field: {field}")

    resolved_month = month
    if resolved_month is None and timestamp is not None:
        resolved_month = pd.Timestamp(timestamp).month

    if resolved_month is not None:
        month_baseline = baseline.monthly.get(int(resolved_month))
        if month_baseline is not None and field in month_baseline:
            return month_baseline[field]

    return baseline.overall[field]


def calculate_z_score(value: float, baseline_stats: Mapping[str, float]) -> float:
    """Calculate a standard z-score from baseline statistics."""

    mean = baseline_stats.get("mean")
    std = baseline_stats.get("std")
    if mean is None or std is None:
        raise ValueError("baseline statistics must contain mean and std")
    if pd.isna(mean) or pd.isna(std):
        return float("nan")
    if std == 0:
        return 0.0
    return (value - float(mean)) / float(std)


def calculate_statistical_anomaly(
    value: float,
    baseline_stats: Mapping[str, float],
    threshold: float = 2.0,
) -> Dict[str, float | bool]:
    """Return z-score and anomaly flag for a value against a baseline."""

    z_score = calculate_z_score(value, baseline_stats)
    if pd.isna(z_score):
        return {"z_score": z_score, "is_anomaly": False, "deviation": float("nan")}

    mean = float(baseline_stats["mean"])
    return {
        "z_score": z_score,
        "is_anomaly": abs(z_score) >= threshold,
        "deviation": value - mean,
    }
