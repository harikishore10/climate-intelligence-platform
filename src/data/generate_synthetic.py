"""Synthetic climate data generator with labeled anomalies.

The generator produces a controlled two-year hourly dataset that follows the
canonical climate schema. It intentionally injects a small number of heat and
rainfall events so downstream anomaly detection can be verified against known
ground truth.
"""

from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Iterator, List, Sequence, Tuple

from src.schemas.climate_schema import ClimateRecord


DEFAULT_START = datetime(2024, 1, 1, 0, 0)
DEFAULT_END = datetime(2025, 12, 31, 23, 0)
DEFAULT_LOCATION = "Coimbatore"
DEFAULT_LATITUDE = 11.0168
DEFAULT_LONGITUDE = 76.9558


@dataclass(frozen=True, slots=True)
class SyntheticAnomalyEvent:
    """Metadata for a deliberately injected anomaly window."""

    kind: str
    start: datetime
    end: datetime
    affected_fields: Tuple[str, ...]
    magnitude: float


@dataclass(frozen=True, slots=True)
class SyntheticClimateDataset:
    """Generated climate records plus anomaly metadata."""

    records: Tuple[ClimateRecord, ...]
    anomaly_events: Tuple[SyntheticAnomalyEvent, ...]


def hourly_timestamps(start: datetime, end: datetime) -> Iterator[datetime]:
    """Yield inclusive hourly timestamps."""

    current = start
    while current <= end:
        yield current
        current += timedelta(hours=1)


def _day_of_year(timestamp: datetime) -> int:
    return timestamp.timetuple().tm_yday


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _seasonal_temperature(timestamp: datetime) -> float:
    day = _day_of_year(timestamp)
    return 28.5 + 4.5 * math.sin(2 * math.pi * (day - 30) / 365.25)


def _daily_temperature(timestamp: datetime) -> float:
    hour = timestamp.hour + timestamp.minute / 60
    return 3.6 * math.sin(2 * math.pi * (hour - 14) / 24)


def _wind_direction(timestamp: datetime, index: int) -> float:
    drift = 110 * math.sin(2 * math.pi * index / (24 * 17))
    seasonal = 70 * math.sin(2 * math.pi * _day_of_year(timestamp) / 365.25)
    return (190 + drift + seasonal) % 360


def _base_rain_probability(timestamp: datetime) -> float:
    month = timestamp.month
    if month in {6, 7, 8, 9, 10}:
        return 0.12
    if month in {4, 5, 11}:
        return 0.05
    return 0.02


def _soil_moisture_from_rain(previous: float, rainfall: float) -> float:
    recharge = rainfall * 0.45
    drain = 1.8
    return _clamp(previous * 0.975 + recharge - drain, 0.0, 100.0)


def _make_event(start: datetime, hours: int, kind: str, affected_fields: Sequence[str], magnitude: float) -> SyntheticAnomalyEvent:
    return SyntheticAnomalyEvent(
        kind=kind,
        start=start,
        end=start + timedelta(hours=hours - 1),
        affected_fields=tuple(affected_fields),
        magnitude=magnitude,
    )


def _build_anomaly_schedule(start: datetime, end: datetime, rng: random.Random) -> Tuple[SyntheticAnomalyEvent, ...]:
    """Create a small, labeled set of anomalies across the full time span."""

    events: List[SyntheticAnomalyEvent] = []
    years = range(start.year, end.year + 1)

    for year in years:
        heat_anchor = datetime(year, rng.choice([4, 5]), rng.randint(10, 24), rng.choice([12, 13, 14, 15]))
        heat_hours = rng.randint(30, 72)
        events.append(_make_event(heat_anchor, heat_hours, "heat_wave", ["temperature", "humidity"], rng.uniform(6.0, 10.0)))

        rainfall_anchor = datetime(year, rng.choice([7, 8, 9, 10]), rng.randint(1, 20), rng.choice([0, 1, 2, 3, 4, 5, 18, 19, 20, 21]))
        rainfall_hours = rng.randint(12, 48)
        events.append(_make_event(rainfall_anchor, rainfall_hours, "rainfall_burst", ["rainfall", "humidity", "soil_moisture"], rng.uniform(35.0, 95.0)))

    return tuple(events)


def _event_multiplier(timestamp: datetime, events: Sequence[SyntheticAnomalyEvent], field: str) -> float:
    multiplier = 0.0
    for event in events:
        if event.start <= timestamp <= event.end and field in event.affected_fields:
            multiplier += event.magnitude
    return multiplier


def generate_synthetic_climate_dataset(
    start: datetime = DEFAULT_START,
    end: datetime = DEFAULT_END,
    location: str = DEFAULT_LOCATION,
    latitude: float = DEFAULT_LATITUDE,
    longitude: float = DEFAULT_LONGITUDE,
    seed: int = 42,
) -> SyntheticClimateDataset:
    """Generate a controlled climate dataset with realistic relationships."""

    rng = random.Random(seed)
    anomaly_events = _build_anomaly_schedule(start, end, rng)

    records: List[ClimateRecord] = []
    soil_moisture = 42.0
    pressure_level = 1009.5

    for index, timestamp in enumerate(hourly_timestamps(start, end)):
        temperature = _seasonal_temperature(timestamp) + _daily_temperature(timestamp)
        temperature += rng.gauss(0.0, 0.75)
        temperature += _event_multiplier(timestamp, anomaly_events, "temperature")

        rainfall_probability = _base_rain_probability(timestamp)
        rainfall_probability += 0.32 if _event_multiplier(timestamp, anomaly_events, "rainfall") else 0.0
        rainfall = 0.0
        if rng.random() < rainfall_probability:
            rainfall = rng.uniform(0.2, 14.0)
        rainfall += _event_multiplier(timestamp, anomaly_events, "rainfall")
        rainfall = _clamp(rainfall, 0.0, 120.0)

        humidity = 82.0 - (temperature - 26.0) * 2.1 + rng.gauss(0.0, 4.0)
        humidity += 8.0 if rainfall > 0 else 0.0
        humidity -= 1.8 * _event_multiplier(timestamp, anomaly_events, "temperature")
        humidity = _clamp(humidity, 15.0, 100.0)

        pressure_level += math.sin(2 * math.pi * index / (24 * 45)) * 0.05
        pressure_level += rng.gauss(0.0, 0.12)
        pressure_level -= 0.7 if rainfall > 0 else 0.0
        pressure_level = _clamp(pressure_level, 995.0, 1018.5)

        wind_speed = 5.5 + 2.3 * math.sin(2 * math.pi * index / (24 * 9)) + rng.gauss(0.0, 1.4)
        wind_speed += 1.6 if rainfall > 6.0 else 0.0
        wind_speed = _clamp(abs(wind_speed), 0.0, 24.0)

        wind_direction = _wind_direction(timestamp, index)

        soil_moisture = _soil_moisture_from_rain(soil_moisture, rainfall)

        aqi = 58.0 + max(0.0, temperature - 30.0) * 2.4 + rng.gauss(0.0, 6.0)
        aqi += 12.0 if humidity < 35.0 else 0.0
        aqi = _clamp(aqi, 10.0, 220.0)

        pm25 = 18.0 + max(0.0, temperature - 28.0) * 0.8 + rng.gauss(0.0, 2.5)
        pm25 += 5.0 if rainfall == 0.0 else -2.0
        pm25 = _clamp(pm25, 2.0, 180.0)

        pm10 = pm25 * 1.35 + rng.gauss(0.0, 3.5)
        pm10 = _clamp(pm10, 5.0, 260.0)

        record = ClimateRecord(
            timestamp=timestamp,
            location=location,
            latitude=latitude,
            longitude=longitude,
            temperature=round(temperature, 2),
            humidity=round(humidity, 2),
            pressure=round(pressure_level, 2),
            rainfall=round(rainfall, 2),
            wind_speed=round(wind_speed, 2),
            wind_direction=round(wind_direction, 2),
            aqi=round(aqi, 2),
            pm25=round(pm25, 2),
            pm10=round(pm10, 2),
            soil_moisture=round(soil_moisture, 2),
        )
        records.append(record)

    return SyntheticClimateDataset(records=tuple(records), anomaly_events=anomaly_events)


def generate_synthetic_climate_records(**kwargs: object) -> Tuple[ClimateRecord, ...]:
    """Convenience wrapper that returns only the generated records."""

    dataset = generate_synthetic_climate_dataset(**kwargs)
    return dataset.records


def generate_synthetic_climate_rows(**kwargs: object) -> Tuple[Dict[str, object], ...]:
    """Return plain dictionaries for consumers that do not want dataclasses."""

    dataset = generate_synthetic_climate_dataset(**kwargs)
    return tuple(record.to_dict() for record in dataset.records)


def write_synthetic_climate_csv(path: str | Path, **kwargs: object) -> Path:
    """Persist the generated dataset to CSV."""

    dataset = generate_synthetic_climate_dataset(**kwargs)
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", newline="", encoding="utf-8") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=tuple(ClimateRecord.__dataclass_fields__.keys()))
        writer.writeheader()
        for record in dataset.records:
            writer.writerow(record.to_dict())

    return output_path


if __name__ == "__main__":
    generated = generate_synthetic_climate_dataset()
    print(f"Generated {len(generated.records)} hourly records and {len(generated.anomaly_events)} anomaly windows.")
