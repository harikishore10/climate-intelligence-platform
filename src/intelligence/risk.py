"""Risk Engine module for climate hazard risk assessment."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Union

import numpy as np
import pandas as pd

from src.features.baseline import BASELINE_FIELDS, BaselineSummary, lookup_baseline
from src.schemas.climate_schema import ClimateRecord


SEVERITY_BANDS = ("NORMAL", "LOW", "MODERATE", "HIGH", "CRITICAL")


def get_severity_level(score: float) -> str:
    """Map a numerical risk score (0-100) to a project-level severity band."""

    val = float(score)
    if val < 20.0:
        return "NORMAL"
    if val < 40.0:
        return "LOW"
    if val < 60.0:
        return "MODERATE"
    if val < 80.0:
        return "HIGH"
    return "CRITICAL"


@dataclass(frozen=True, slots=True)
class HazardRisk:
    """Structured result for an individual climate hazard risk."""

    hazard: str
    score: float
    level: str
    contributing_factors: Dict[str, float]
    explanation: str


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    """Structured overall risk assessment across all hazards."""

    timestamp: str
    overall_score: float
    overall_level: str
    risks: Dict[str, HazardRisk]
    explanation: str


def _extract_dict(obs: Any) -> Dict[str, Any]:
    if isinstance(obs, ClimateRecord):
        return obs.to_dict()
    if isinstance(obs, dict):
        return dict(obs)
    if isinstance(obs, pd.Series):
        return obs.to_dict()
    if isinstance(obs, pd.DataFrame):
        if obs.empty:
            raise ValueError("Input observation DataFrame is empty")
        return obs.iloc[0].to_dict()
    raise TypeError(f"Unsupported observation type: {type(obs)}")


def _to_float(value: Any, field_name: str) -> Optional[float]:
    if value is None or pd.isna(value):
        return None
    try:
        val = float(value)
        if not np.isfinite(val):
            return None
        return val
    except (ValueError, TypeError) as err:
        raise ValueError(f"Field '{field_name}' must be numeric, got {value}") from err


def _parse_timestamp(timestamp: Any) -> str:
    if timestamp is None or pd.isna(timestamp):
        raise ValueError("timestamp column or field is required")
    try:
        ts = pd.to_datetime(timestamp, errors="coerce")
        if pd.isna(ts):
            raise ValueError("timestamp contains invalid values")
        return str(ts)
    except Exception as err:
        raise ValueError("timestamp contains invalid values") from err


def _extract_baseline_stats(
    baseline: Optional[BaselineSummary],
    variable: str,
    timestamp_str: str,
) -> Optional[Dict[str, float]]:
    if baseline is None or variable not in BASELINE_FIELDS:
        return None
    try:
        return lookup_baseline(baseline, variable, timestamp=timestamp_str)
    except Exception:
        return None


def calculate_heat_risk(
    obs_dict: Dict[str, Any],
    baseline: Optional[BaselineSummary] = None,
    anomaly_data: Optional[Dict[str, Any]] = None,
    forecast_data: Optional[Dict[str, Any]] = None,
) -> HazardRisk:
    """Calculate heat risk score (0-100) using transparent weighted factors."""

    temp = _to_float(obs_dict.get("temperature"), "temperature")
    humidity = _to_float(obs_dict.get("humidity"), "humidity")
    timestamp_str = _parse_timestamp(obs_dict.get("timestamp"))

    if temp is None:
        raise ValueError("temperature is required for heat risk calculation")

    factors: Dict[str, float] = {}

    # 1. Current Temperature Factor (0 - 40 points)
    b_stats = _extract_baseline_stats(baseline, "temperature", timestamp_str)
    abs_temp_score = min(40.0, max(0.0, (temp - 20.0) / 22.0 * 40.0))
    if b_stats and np.isfinite(b_stats.get("mean", np.nan)) and np.isfinite(b_stats.get("std", np.nan)) and b_stats["std"] > 0:
        z_temp = (temp - b_stats["mean"]) / b_stats["std"]
        z_temp_score = min(40.0, max(0.0, z_temp * 10.0 + 15.0))
        temp_score = max(abs_temp_score, z_temp_score)
    else:
        temp_score = abs_temp_score
    factors["current_temperature"] = round(float(temp_score), 2)

    # 2. Forecast Temperature Factor (0 - 30 points)
    forecast_temp = None
    if forecast_data:
        if isinstance(forecast_data, dict):
            forecast_temp = _to_float(forecast_data.get("predicted_temperature"), "predicted_temperature")
        elif isinstance(forecast_data, (pd.Series, pd.DataFrame)):
            forecast_temp = _to_float(forecast_data.get("predicted_temperature"), "predicted_temperature")

    if forecast_temp is not None:
        abs_f_score = min(30.0, max(0.0, (forecast_temp - 20.0) / 22.0 * 30.0))
        if b_stats and np.isfinite(b_stats.get("mean", np.nan)) and np.isfinite(b_stats.get("std", np.nan)) and b_stats["std"] > 0:
            z_f_temp = (forecast_temp - b_stats["mean"]) / b_stats["std"]
            z_f_score = min(30.0, max(0.0, z_f_temp * 8.0 + 12.0))
            f_score = max(abs_f_score, z_f_score)
        else:
            f_score = abs_f_score
    else:
        # Fallback to current temperature proxy
        f_score = temp_score * 0.75
    factors["forecast_temperature"] = round(float(f_score), 2)

    # 3. Humidity Amplification / Heat Index Factor (0 - 15 points)
    if humidity is not None and temp >= 28.0:
        humidity_score = min(15.0, max(0.0, (humidity - 40.0) / 50.0 * 15.0))
    else:
        humidity_score = 0.0
    factors["humidity_heat_index"] = round(float(humidity_score), 2)

    # 4. Anomaly Signal Penalty (0 - 15 points)
    anomaly_score = 0.0
    if anomaly_data:
        if isinstance(anomaly_data, dict):
            ml_flag = bool(anomaly_data.get("ml_anomaly", False))
            z_val = abs(_to_float(anomaly_data.get("z_score"), "z_score") or 0.0)
            if ml_flag:
                anomaly_score += 7.5
            if z_val >= 2.0:
                anomaly_score += 7.5
    factors["anomaly_signal"] = round(float(min(15.0, anomaly_score)), 2)

    total_score = min(100.0, max(0.0, sum(factors.values())))
    level = get_severity_level(total_score)

    explanations = []
    if temp >= 35.0:
        explanations.append(f"extreme temperature observed ({temp:.1f}°C)")
    elif temp >= 30.0:
        explanations.append(f"elevated temperature ({temp:.1f}°C)")
    if forecast_temp and forecast_temp >= 35.0:
        explanations.append(f"forecast predicts high temperature ({forecast_temp:.1f}°C)")
    if humidity_score > 5.0:
        explanations.append("high humidity amplifying heat index")
    if anomaly_score > 0:
        explanations.append("anomaly detection flags detected")

    if not explanations:
        explanations.append("temperature within expected historical normal range")

    explanation_str = "Heat risk is " + level + ": " + "; ".join(explanations)

    return HazardRisk(
        hazard="heat",
        score=round(float(total_score), 2),
        level=level,
        contributing_factors=factors,
        explanation=explanation_str,
    )


def calculate_flood_risk(
    obs_dict: Dict[str, Any],
    baseline: Optional[BaselineSummary] = None,
    anomaly_data: Optional[Dict[str, Any]] = None,
    forecast_data: Optional[Dict[str, Any]] = None,
) -> HazardRisk:
    """Calculate flood risk score (0-100) using transparent weighted factors."""

    rainfall = _to_float(obs_dict.get("rainfall"), "rainfall")
    soil_moisture = _to_float(obs_dict.get("soil_moisture"), "soil_moisture")
    pressure = _to_float(obs_dict.get("pressure"), "pressure")
    timestamp_str = _parse_timestamp(obs_dict.get("timestamp"))

    if rainfall is None:
        rainfall = 0.0

    factors: Dict[str, float] = {}

    # 1. Current Rainfall Intensity Factor (0 - 50 points)
    b_stats = _extract_baseline_stats(baseline, "rainfall", timestamp_str)
    if b_stats and np.isfinite(b_stats.get("p95", np.nan)) and b_stats["p95"] > 0:
        if rainfall >= b_stats["p95"]:
            rain_score = min(50.0, 25.0 + (rainfall - b_stats["p95"]) / max(1.0, b_stats["p95"]) * 25.0)
        else:
            rain_score = (rainfall / b_stats["p95"]) * 25.0
    else:
        rain_score = min(50.0, max(0.0, rainfall / 50.0 * 50.0))
    factors["rainfall_intensity"] = round(float(rain_score), 2)

    # 2. Soil Saturation Factor (0 - 25 points)
    if soil_moisture is not None:
        if soil_moisture >= 70.0:
            soil_score = min(25.0, (soil_moisture - 60.0) / 35.0 * 25.0)
        else:
            soil_score = max(0.0, (soil_moisture - 40.0) / 30.0 * 10.0)
    else:
        soil_score = 0.0
    factors["soil_saturation"] = round(float(soil_score), 2)

    # 3. Atmospheric Pressure Drop Factor (0 - 10 points)
    p_stats = _extract_baseline_stats(baseline, "pressure", timestamp_str)
    if pressure is not None:
        mean_p = p_stats["mean"] if (p_stats and np.isfinite(p_stats.get("mean", np.nan))) else 1013.25
        if pressure < mean_p:
            pressure_score = min(10.0, max(0.0, (mean_p - pressure) / 15.0 * 10.0))
        else:
            pressure_score = 0.0
    else:
        pressure_score = 0.0
    factors["pressure_drop"] = round(float(pressure_score), 2)

    # 4. Anomaly Signal Penalty (0 - 15 points)
    anomaly_score = 0.0
    if anomaly_data:
        if isinstance(anomaly_data, dict):
            ml_flag = bool(anomaly_data.get("ml_anomaly", False))
            percentile_flag = bool(anomaly_data.get("percentile_anomaly", False))
            if ml_flag:
                anomaly_score += 7.5
            if percentile_flag:
                anomaly_score += 7.5
    factors["anomaly_signal"] = round(float(min(15.0, anomaly_score)), 2)

    total_score = min(100.0, max(0.0, sum(factors.values())))
    level = get_severity_level(total_score)

    explanations = []
    if rainfall >= 25.0:
        explanations.append(f"heavy rainfall intensity ({rainfall:.1f} mm/h)")
    elif rainfall > 0.0:
        explanations.append(f"moderate rainfall recorded ({rainfall:.1f} mm/h)")
    if soil_moisture and soil_moisture >= 70.0:
        explanations.append(f"high soil moisture saturation ({soil_moisture:.1f}%)")
    if pressure_score > 3.0:
        explanations.append("low atmospheric pressure drop")
    if anomaly_score > 0:
        explanations.append("anomaly detection signals active")

    if not explanations:
        explanations.append("no significant rainfall or flood drivers present")

    explanation_str = "Flood risk is " + level + ": " + "; ".join(explanations)

    return HazardRisk(
        hazard="flood",
        score=round(float(total_score), 2),
        level=level,
        contributing_factors=factors,
        explanation=explanation_str,
    )


def calculate_drought_risk(
    obs_dict: Dict[str, Any],
    baseline: Optional[BaselineSummary] = None,
    anomaly_data: Optional[Dict[str, Any]] = None,
    forecast_data: Optional[Dict[str, Any]] = None,
) -> HazardRisk:
    """Calculate drought risk score (0-100) using transparent weighted factors."""

    soil_moisture = _to_float(obs_dict.get("soil_moisture"), "soil_moisture")
    rainfall = _to_float(obs_dict.get("rainfall"), "rainfall")
    temp = _to_float(obs_dict.get("temperature"), "temperature")
    humidity = _to_float(obs_dict.get("humidity"), "humidity")
    timestamp_str = _parse_timestamp(obs_dict.get("timestamp"))

    factors: Dict[str, float] = {}

    # 1. Soil Moisture Deficit Factor (0 - 40 points)
    if soil_moisture is not None:
        if soil_moisture < 40.0:
            sm_score = min(40.0, max(0.0, (40.0 - soil_moisture) / 35.0 * 40.0))
        else:
            sm_score = 0.0
    else:
        sm_score = 0.0
    factors["soil_moisture_deficit"] = round(float(sm_score), 2)

    # 2. Rainfall Deficit Factor (0 - 30 points)
    # Only assign rainfall deficit points if moisture levels or humidity indicate dryness
    dryness_indicator = (soil_moisture is not None and soil_moisture < 40.0) or (humidity is not None and humidity < 40.0)
    if (rainfall is None or rainfall == 0.0) and dryness_indicator:
        if soil_moisture is not None and soil_moisture < 25.0:
            rain_score = 30.0
        else:
            rain_score = 15.0
    elif rainfall is not None and rainfall < 2.0 and dryness_indicator:
        rain_score = 10.0
    else:
        rain_score = 0.0
    factors["rainfall_deficit"] = round(float(rain_score), 2)

    # 3. Heat Stress Factor (0 - 15 points)
    if temp is not None and temp >= 28.0:
        heat_score = min(15.0, max(0.0, (temp - 28.0) / 15.0 * 15.0))
    else:
        heat_score = 0.0
    factors["heat_stress"] = round(float(heat_score), 2)

    # 4. Humidity Deficit Factor (0 - 15 points)
    if humidity is not None and humidity < 40.0:
        hum_score = min(15.0, max(0.0, (40.0 - humidity) / 30.0 * 15.0))
    else:
        hum_score = 0.0
    factors["humidity_deficit"] = round(float(hum_score), 2)

    total_score = min(100.0, max(0.0, sum(factors.values())))
    level = get_severity_level(total_score)

    explanations = []
    if soil_moisture is not None and soil_moisture < 25.0:
        explanations.append(f"critically low soil moisture ({soil_moisture:.1f}%)")
    elif soil_moisture is not None and soil_moisture < 40.0:
        explanations.append(f"low soil moisture ({soil_moisture:.1f}%)")
    if rain_score >= 15.0:
        explanations.append("absence of rainfall during dry period")
    if heat_score > 5.0:
        explanations.append("high temperature accelerating evapotranspiration")
    if hum_score > 5.0:
        explanations.append("low atmospheric humidity")

    if not explanations:
        explanations.append("adequate moisture and normal conditions")

    explanation_str = "Drought risk is " + level + ": " + "; ".join(explanations)

    return HazardRisk(
        hazard="drought",
        score=round(float(total_score), 2),
        level=level,
        contributing_factors=factors,
        explanation=explanation_str,
    )


def calculate_risk(
    current_obs: Any,
    baseline: Optional[BaselineSummary] = None,
    anomaly_data: Optional[Union[Dict[str, Any], pd.Series, pd.DataFrame]] = None,
    forecast_data: Optional[Union[Dict[str, Any], pd.Series, pd.DataFrame]] = None,
) -> RiskAssessment:
    """Master function: calculate heat, flood, and drought risk assessment."""

    obs_dict = _extract_dict(current_obs)
    timestamp_str = _parse_timestamp(obs_dict.get("timestamp"))

    anomaly_dict: Optional[Dict[str, Any]] = None
    # An empty frame means "no anomalies detected", which is a normal result.
    if anomaly_data is not None and not (isinstance(anomaly_data, pd.DataFrame) and anomaly_data.empty):
        anomaly_dict = _extract_dict(anomaly_data) if not isinstance(anomaly_data, dict) else dict(anomaly_data)

    forecast_dict: Optional[Dict[str, Any]] = None
    if forecast_data is not None:
        forecast_dict = _extract_dict(forecast_data) if not isinstance(forecast_data, dict) else dict(forecast_data)

    heat = calculate_heat_risk(obs_dict, baseline=baseline, anomaly_data=anomaly_dict, forecast_data=forecast_dict)
    flood = calculate_flood_risk(obs_dict, baseline=baseline, anomaly_data=anomaly_dict, forecast_data=forecast_dict)
    drought = calculate_drought_risk(obs_dict, baseline=baseline, anomaly_data=anomaly_dict, forecast_data=forecast_dict)

    risks = {
        "heat": heat,
        "flood": flood,
        "drought": drought,
    }

    # Overall score is the maximum hazard score
    max_hazard = max(risks.values(), key=lambda r: r.score)
    overall_score = max_hazard.score
    overall_level = get_severity_level(overall_score)

    overall_explanation = (
        f"Overall risk level is {overall_level} ({overall_score:.1f}/100), driven primarily by {max_hazard.hazard} risk. "
        + max_hazard.explanation
    )

    return RiskAssessment(
        timestamp=timestamp_str,
        overall_score=round(float(overall_score), 2),
        overall_level=overall_level,
        risks=risks,
        explanation=overall_explanation,
    )
