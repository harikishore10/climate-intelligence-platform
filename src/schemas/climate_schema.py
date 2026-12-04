"""Frozen climate data contract used across the system."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, Optional, Tuple


CLIMATE_FIELD_ORDER: Tuple[str, ...] = (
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


@dataclass(frozen=True, slots=True)
class ClimateRecord:
    """Canonical climate observation.

    Required fields define the stable contract. All other fields are nullable so
    different sources can map into this shape without inventing placeholder
    values.
    """

    timestamp: datetime
    location: str
    latitude: float
    longitude: float
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    pressure: Optional[float] = None
    rainfall: Optional[float] = None
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    aqi: Optional[float] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    soil_moisture: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a serializable mapping that preserves the field contract."""

        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat(sep=" ")
        return {field: data.get(field) for field in CLIMATE_FIELD_ORDER}

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "ClimateRecord":
        """Build a record from a mapping that follows the standard contract."""

        timestamp = payload["timestamp"]
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)

        return cls(
            timestamp=timestamp,
            location=payload["location"],
            latitude=payload["latitude"],
            longitude=payload["longitude"],
            temperature=payload.get("temperature"),
            humidity=payload.get("humidity"),
            pressure=payload.get("pressure"),
            rainfall=payload.get("rainfall"),
            wind_speed=payload.get("wind_speed"),
            wind_direction=payload.get("wind_direction"),
            aqi=payload.get("aqi"),
            pm25=payload.get("pm25"),
            pm10=payload.get("pm10"),
            soil_moisture=payload.get("soil_moisture"),
        )
