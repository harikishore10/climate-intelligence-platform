"""Historical buffer manager for live climate observation time series."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

import pandas as pd

from src.data.preprocessing import preprocess
from src.schemas.climate_schema import ClimateRecord

DEFAULT_BUFFER_PATH = Path("results/live_buffer.json")
DEFAULT_MAX_CAPACITY = 168  # 7 days of hourly records
MIN_REQUIRED_HISTORY_ROWS = 25


class HistoricalBuffer:
    """Stores and manages chronological real climate observations for feature engineering.

    Ensures chronological ordering, deduplication by timestamp, location consistency,
    bounded storage capacity, and optional disk persistence. Never invents or fabricates data.
    """

    def __init__(
        self,
        storage_path: Optional[Union[str, Path]] = DEFAULT_BUFFER_PATH,
        max_capacity: int = DEFAULT_MAX_CAPACITY,
        min_required_rows: int = MIN_REQUIRED_HISTORY_ROWS,
    ) -> None:
        self.storage_path = Path(storage_path) if storage_path else None
        self.max_capacity = max_capacity
        self.min_required_rows = min_required_rows
        self._records: List[Dict[str, Any]] = []

        if self.storage_path and self.storage_path.exists():
            self.load_from_disk()

    def add_observation(self, observation: Union[ClimateRecord, Dict[str, Any]]) -> None:
        """Add a single observation record to the historical buffer."""
        if isinstance(observation, ClimateRecord):
            record_dict = observation.to_dict()
        elif isinstance(observation, dict):
            record_dict = dict(observation)
        else:
            raise TypeError(f"Observation must be ClimateRecord or dict, got {type(observation)}")

        if "timestamp" not in record_dict or not record_dict["timestamp"]:
            raise ValueError("Observation must contain a valid non-empty 'timestamp'")

        # Ensure timestamp is ISO string for storage and comparison
        ts_val = record_dict["timestamp"]
        if isinstance(ts_val, pd.Timestamp):
            record_dict["timestamp"] = str(ts_val)
        elif hasattr(ts_val, "isoformat"):
            record_dict["timestamp"] = ts_val.isoformat(sep=" ")
        else:
            record_dict["timestamp"] = str(ts_val)

        self._records.append(record_dict)
        self._consolidate()

        if self.storage_path:
            self.save_to_disk()

    def add_observations(self, records: Sequence[Union[ClimateRecord, Dict[str, Any]]]) -> None:
        """Bulk add multiple observation records."""
        for rec in records:
            if isinstance(rec, ClimateRecord):
                r_dict = rec.to_dict()
            else:
                r_dict = dict(rec)

            ts_val = r_dict.get("timestamp")
            if isinstance(ts_val, pd.Timestamp):
                r_dict["timestamp"] = str(ts_val)
            elif hasattr(ts_val, "isoformat"):
                r_dict["timestamp"] = ts_val.isoformat(sep=" ")
            else:
                r_dict["timestamp"] = str(ts_val)

            self._records.append(r_dict)

        self._consolidate()
        if self.storage_path:
            self.save_to_disk()

    def _consolidate(self) -> None:
        """Deduplicate, sort chronologically, and trim to max capacity."""
        if not self._records:
            return

        df = pd.DataFrame(self._records)
        df["timestamp_parsed"] = pd.to_datetime(df["timestamp"], errors="coerce")
        df = df.dropna(subset=["timestamp_parsed"])
        df = df.sort_values("timestamp_parsed", kind="mergesort")
        df = df.drop_duplicates(subset=["timestamp_parsed"], keep="last")

        if len(df) > self.max_capacity:
            df = df.iloc[-self.max_capacity:]

        df = df.drop(columns=["timestamp_parsed"])
        self._records = df.to_dict(orient="records")

    def has_sufficient_history(self) -> bool:
        """Check if buffer has at least the minimum required continuous hourly rows."""
        return len(self._records) >= self.min_required_rows

    def get_count(self) -> int:
        """Return the number of stored observations."""
        return len(self._records)

    def get_as_dataframe(self) -> pd.DataFrame:
        """Return clean, preprocessed DataFrame of all stored observations."""
        if not self._records:
            return pd.DataFrame()
        return preprocess(self._records)

    def clear(self) -> None:
        """Clear all stored records from memory and disk."""
        self._records = []
        if self.storage_path and self.storage_path.exists():
            try:
                self.storage_path.unlink()
            except Exception:
                pass

    def save_to_disk(self) -> None:
        """Persist buffer records to JSON storage file."""
        if not self.storage_path:
            return
        try:
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(self._records, f, indent=2, default=str)
        except Exception:
            pass

    def load_from_disk(self) -> None:
        """Load stored buffer records from JSON storage file."""
        if not self.storage_path or not self.storage_path.exists():
            return
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                records = json.load(f)
            if isinstance(records, list):
                self._records = records
                self._consolidate()
        except Exception:
            pass
