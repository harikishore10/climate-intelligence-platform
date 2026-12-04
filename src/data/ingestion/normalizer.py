"""Normalizer module for data cleaning, unit conversion, and ClimateRecord building."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Union

import numpy as np
import pandas as pd

from src.data.ingestion.base import NormalizationError
from src.schemas.climate_schema import ClimateRecord


def normalize_timestamp(ts_input: Any) -> datetime:
    """Normalize raw timestamp (Unix epoch, ISO string, datetime) into UTC datetime."""

    if ts_input is None or pd.isna(ts_input):
        raise NormalizationError("Timestamp is missing or null")

    try:
        if isinstance(ts_input, (int, float)):
            # Check if milliseconds or seconds
            if ts_input > 1e11:
                ts_input = ts_input / 1000.0
            dt = datetime.fromtimestamp(ts_input, tz=timezone.utc).replace(tzinfo=None)
            return dt

        if isinstance(ts_input, datetime):
            if ts_input.tzinfo is not None:
                return ts_input.astimezone(timezone.utc).replace(tzinfo=None)
            return ts_input

        parsed = pd.to_datetime(ts_input, errors="coerce")
        if pd.isna(parsed):
            raise NormalizationError(f"Unable to parse timestamp: {ts_input}")

        dt = parsed.to_pydatetime()
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except Exception as err:
        raise NormalizationError(f"Timestamp normalization failed for {ts_input}") from err


def normalize_coordinate(val: Any, coord_type: str = "lat") -> float:
    """Normalize and validate latitude [-90, 90] or longitude [-180, 180]."""

    if val is None or pd.isna(val):
        raise NormalizationError(f"Coordinate '{coord_type}' is missing or null")

    try:
        coord = float(val)
        if not np.isfinite(coord):
            raise NormalizationError(f"Coordinate '{coord_type}' is non-finite: {val}")

        if coord_type in ("lat", "latitude"):
            if not (-90.0 <= coord <= 90.0):
                raise NormalizationError(f"Latitude out of valid range [-90, 90]: {coord}")
        elif coord_type in ("lon", "longitude"):
            if not (-180.0 <= coord <= 180.0):
                raise NormalizationError(f"Longitude out of valid range [-180, 180]: {coord}")

        return round(coord, 6)
    except (ValueError, TypeError) as err:
        raise NormalizationError(f"Coordinate '{coord_type}' must be numeric, got {val}") from err


def clean_numeric(
    val: Any,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> Optional[float]:
    """Clean and bounds-check numeric values."""

    if val is None or pd.isna(val):
        return None

    try:
        num = float(val)
        if not np.isfinite(num):
            return None
        if min_val is not None and num < min_val:
            return None
        if max_val is not None and num > max_val:
            return None
        return round(num, 4)
    except (ValueError, TypeError):
        return None


def convert_temperature(val: Any, unit: Optional[str] = None) -> Optional[float]:
    """Convert temperature to Celsius (°C)."""

    clean_val = clean_numeric(val)
    if clean_val is None:
        return None

    u = unit.lower().strip() if unit is not None else "celsius"

    # Auto-detect Kelvin (> 150 K) or Fahrenheit (> 70 °F) if unspecified
    if u == "celsius":
        if clean_val > 150.0:
            u = "kelvin"
        elif clean_val > 70.0:
            u = "fahrenheit"

    if u in ("kelvin", "k"):
        c = clean_val - 273.15
    elif u in ("fahrenheit", "f"):
        c = (clean_val - 32.0) * 5.0 / 9.0
    else:
        c = clean_val

    return clean_numeric(c, min_val=-90.0, max_val=70.0)


def convert_pressure(val: Any, unit: Optional[str] = None) -> Optional[float]:
    """Convert atmospheric pressure to hPa."""

    clean_val = clean_numeric(val)
    if clean_val is None:
        return None

    u = unit.lower().strip() if unit is not None else "hpa"

    # Auto-detect Pa (> 2000 Pa)
    if u == "hpa" and clean_val > 2000.0:
        u = "pa"

    if u in ("pa", "pascal"):
        hpa = clean_val / 100.0
    elif u in ("inhg", "inches_hg"):
        hpa = clean_val * 33.8639
    elif u in ("mmhg", "torr"):
        hpa = clean_val * 1.33322
    else:
        hpa = clean_val

    return clean_numeric(hpa, min_val=800.0, max_val=1100.0)


def convert_speed(val: Any, unit: Optional[str] = None) -> Optional[float]:
    """Convert wind speed to m/s."""

    clean_val = clean_numeric(val, min_val=0.0)
    if clean_val is None:
        return None

    u = unit.lower().strip() if unit is not None else "ms"

    if u in ("kmh", "km/h", "kph"):
        ms = clean_val / 3.6
    elif u in ("mph", "miles/h"):
        ms = clean_val * 0.44704
    elif u in ("knots", "kt"):
        ms = clean_val * 0.514444
    else:
        ms = clean_val

    return clean_numeric(ms, min_val=0.0, max_val=150.0)


def build_climate_record(payload: Dict[str, Any]) -> ClimateRecord:
    """Build a canonical ClimateRecord from a clean normalized payload dictionary."""

    if "timestamp" not in payload or "location" not in payload or "latitude" not in payload or "longitude" not in payload:
        raise NormalizationError("Payload missing required ClimateRecord header fields")

    timestamp = normalize_timestamp(payload["timestamp"])
    location = str(payload["location"])
    latitude = normalize_coordinate(payload["latitude"], "lat")
    longitude = normalize_coordinate(payload["longitude"], "lon")

    return ClimateRecord(
        timestamp=timestamp,
        location=location,
        latitude=latitude,
        longitude=longitude,
        temperature=convert_temperature(payload.get("temperature"), payload.get("temperature_unit")),
        humidity=clean_numeric(payload.get("humidity"), min_val=0.0, max_val=100.0),
        pressure=convert_pressure(payload.get("pressure"), payload.get("pressure_unit")),
        rainfall=clean_numeric(payload.get("rainfall"), min_val=0.0, max_val=500.0),
        wind_speed=convert_speed(payload.get("wind_speed"), payload.get("wind_speed_unit")),
        wind_direction=clean_numeric(payload.get("wind_direction"), min_val=0.0, max_val=360.0),
        aqi=clean_numeric(payload.get("aqi"), min_val=0.0, max_val=500.0),
        pm25=clean_numeric(payload.get("pm25"), min_val=0.0, max_val=1000.0),
        pm10=clean_numeric(payload.get("pm10"), min_val=0.0, max_val=1000.0),
        soil_moisture=clean_numeric(payload.get("soil_moisture"), min_val=0.0, max_val=100.0),
    )
