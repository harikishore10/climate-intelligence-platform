"""Unified ClimateState integration module."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from src.features.baseline import BaselineSummary
from src.intelligence.impact import ImpactAssessment, SectorImpact
from src.intelligence.risk import HazardRisk, RiskAssessment
from src.schemas.climate_schema import ClimateRecord


MODEL_VERSION = "1.0.0"


@dataclass(frozen=True, slots=True)
class ClimateStateMetadata:
    """Metadata tracking timestamp, location, data freshness, and model versioning."""

    timestamp: str
    location: str
    status: str
    model_version: str
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ClimateStateMetadata:
        return cls(
            timestamp=str(data["timestamp"]),
            location=str(data["location"]),
            status=str(data["status"]),
            model_version=str(data.get("model_version", MODEL_VERSION)),
            created_at=str(data.get("created_at", datetime.now(timezone.utc).isoformat())),
        )


@dataclass(frozen=True, slots=True)
class ClimateState:
    """Unified container integrating all pipeline stages and intelligence outputs."""

    metadata: ClimateStateMetadata
    observation: Optional[Dict[str, Any]] = None
    baseline: Optional[Dict[str, Any]] = None
    forecast_24h: Optional[List[Dict[str, Any]]] = None
    anomaly_results: Optional[List[Dict[str, Any]]] = None
    risk_assessment: Optional[Dict[str, Any]] = None
    impact_assessment: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the complete climate state to a native python dictionary."""

        return {
            "metadata": self.metadata.to_dict(),
            "observation": self.observation,
            "baseline": self.baseline,
            "forecast_24h": self.forecast_24h,
            "anomaly_results": self.anomaly_results,
            "risk_assessment": self.risk_assessment,
            "impact_assessment": self.impact_assessment,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ClimateState:
        """Construct a ClimateState instance from a dictionary representation."""

        if "metadata" not in data or not isinstance(data["metadata"], dict):
            raise ValueError("State data must contain a valid 'metadata' dictionary")

        metadata = ClimateStateMetadata.from_dict(data["metadata"])
        return cls(
            metadata=metadata,
            observation=data.get("observation"),
            baseline=data.get("baseline"),
            forecast_24h=data.get("forecast_24h"),
            anomaly_results=data.get("anomaly_results"),
            risk_assessment=data.get("risk_assessment"),
            impact_assessment=data.get("impact_assessment"),
        )

    def to_json(self, indent: Optional[int] = None) -> str:
        """Serialize state to a JSON string."""

        return json.dumps(self.to_dict(), indent=indent, default=str)

    @classmethod
    def from_json(cls, json_str: str) -> ClimateState:
        """Deserialize state from a JSON string."""

        data = json.loads(json_str)
        return cls.from_dict(data)


def _serialize_observation(obs: Any) -> Optional[Dict[str, Any]]:
    if obs is None:
        return None
    if isinstance(obs, ClimateRecord):
        return obs.to_dict()
    if isinstance(obs, dict):
        return dict(obs)
    if isinstance(obs, pd.Series):
        return obs.to_dict()
    if isinstance(obs, pd.DataFrame):
        if obs.empty:
            return None
        return obs.iloc[0].to_dict()
    raise TypeError(f"Unsupported observation type: {type(obs)}")


def _serialize_baseline(baseline: Any) -> Optional[Dict[str, Any]]:
    if baseline is None:
        return None
    if isinstance(baseline, BaselineSummary):
        return {
            "overall": baseline.overall,
            "monthly": {str(m): stats for m, stats in baseline.monthly.items()},
        }
    if isinstance(baseline, dict):
        return dict(baseline)
    raise TypeError(f"Unsupported baseline type: {type(baseline)}")


def _serialize_forecast(forecast: Any) -> Optional[List[Dict[str, Any]]]:
    if forecast is None:
        return None
    if isinstance(forecast, pd.DataFrame):
        return forecast.to_dict(orient="records")
    if isinstance(forecast, list):
        return [dict(item) if isinstance(item, dict) else item for item in forecast]
    if isinstance(forecast, dict):
        return [dict(forecast)]
    raise TypeError(f"Unsupported forecast type: {type(forecast)}")


def _serialize_anomalies(anomalies: Any) -> Optional[List[Dict[str, Any]]]:
    if anomalies is None:
        return None
    if isinstance(anomalies, pd.DataFrame):
        return anomalies.to_dict(orient="records")
    if isinstance(anomalies, list):
        return [dict(item) if isinstance(item, dict) else item for item in anomalies]
    if isinstance(anomalies, dict):
        return [dict(anomalies)]
    raise TypeError(f"Unsupported anomaly results type: {type(anomalies)}")


def _serialize_risk(risk: Any) -> Optional[Dict[str, Any]]:
    if risk is None:
        return None
    if isinstance(risk, RiskAssessment):
        return {
            "timestamp": risk.timestamp,
            "overall_score": risk.overall_score,
            "overall_level": risk.overall_level,
            "explanation": risk.explanation,
            "risks": {
                name: {
                    "hazard": h.hazard,
                    "score": h.score,
                    "level": h.level,
                    "contributing_factors": h.contributing_factors,
                    "explanation": h.explanation,
                }
                for name, h in risk.risks.items()
            },
        }
    if isinstance(risk, dict):
        return dict(risk)
    raise TypeError(f"Unsupported risk assessment type: {type(risk)}")


def _serialize_impact(impact: Any) -> Optional[Dict[str, Any]]:
    if impact is None:
        return None
    if isinstance(impact, ImpactAssessment):
        return {
            "timestamp": impact.timestamp,
            "overall_impact_level": impact.overall_impact_level,
            "summary": impact.summary,
            "impacts": [
                {
                    "hazard": imp.hazard,
                    "sector": imp.sector,
                    "severity": imp.severity,
                    "impact_description": imp.impact_description,
                    "contributing_drivers": imp.contributing_drivers,
                }
                for imp in impact.impacts
            ],
        }
    if isinstance(impact, dict):
        return dict(impact)
    raise TypeError(f"Unsupported impact assessment type: {type(impact)}")


def build_climate_state(
    observation: Any = None,
    baseline: Any = None,
    forecast_24h: Any = None,
    anomaly_results: Any = None,
    risk_assessment: Any = None,
    impact_assessment: Any = None,
    location: Optional[str] = None,
    timestamp: Optional[str] = None,
    model_version: str = MODEL_VERSION,
    status: Optional[str] = None,
) -> ClimateState:
    """Combine pipeline outputs into a single validated ClimateState instance."""

    obs_dict = _serialize_observation(observation)
    base_dict = _serialize_baseline(baseline)
    fc_list = _serialize_forecast(forecast_24h)
    anom_list = _serialize_anomalies(anomaly_results)
    risk_dict = _serialize_risk(risk_assessment)
    imp_dict = _serialize_impact(impact_assessment)

    # Resolve timestamp
    resolved_ts = timestamp
    if resolved_ts is None and obs_dict:
        resolved_ts = str(obs_dict.get("timestamp"))
    if resolved_ts is None and risk_dict:
        resolved_ts = str(risk_dict.get("timestamp"))
    if resolved_ts is None and imp_dict:
        resolved_ts = str(imp_dict.get("timestamp"))
    if resolved_ts is None:
        resolved_ts = datetime.now(timezone.utc).isoformat()

    # Resolve location
    resolved_loc = location
    if resolved_loc is None and obs_dict:
        resolved_loc = str(obs_dict.get("location", "Unknown"))
    if resolved_loc is None:
        resolved_loc = "Unknown"

    # Resolve status / freshness
    if status is None:
        all_components = [obs_dict, base_dict, fc_list, anom_list, risk_dict, imp_dict]
        present_count = sum(1 for c in all_components if c is not None)
        if present_count == len(all_components):
            resolved_status = "FRESH"
        elif obs_dict is not None and (risk_dict is not None or fc_list is not None):
            resolved_status = "PARTIAL"
        else:
            resolved_status = "DEGRADED"
    else:
        resolved_status = status

    metadata = ClimateStateMetadata(
        timestamp=resolved_ts,
        location=resolved_loc,
        status=resolved_status,
        model_version=model_version,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    return ClimateState(
        metadata=metadata,
        observation=obs_dict,
        baseline=base_dict,
        forecast_24h=fc_list,
        anomaly_results=anom_list,
        risk_assessment=risk_dict,
        impact_assessment=imp_dict,
    )
