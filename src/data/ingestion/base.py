"""Base adapter interface and custom exceptions for data ingestion."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from src.schemas.climate_schema import ClimateRecord


class IngestionError(Exception):
    """Base exception for data ingestion errors."""


class APIClientError(IngestionError):
    """Raised when an HTTP error code (e.g. 4xx, 5xx) is returned by an API."""


class APITimeoutError(IngestionError):
    """Raised when an API request times out."""


class StaleDataError(IngestionError):
    """Raised when retrieved observation data exceeds maximum allowed age."""


class NormalizationError(IngestionError):
    """Raised when raw payload data cannot be normalized into a ClimateRecord."""


class BaseDataAdapter(ABC):
    """Abstract base class for external data source adapters."""

    def __init__(self, api_key: Optional[str] = None, timeout_seconds: float = 10.0, max_age_hours: float = 3.0) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.max_age_hours = max_age_hours

    @abstractmethod
    def fetch_raw(self, latitude: float, longitude: float, **kwargs: Any) -> Dict[str, Any]:
        """Fetch raw JSON payload from external API endpoint."""

    @abstractmethod
    def parse_to_record(self, raw_data: Dict[str, Any], location_name: str = "LiveLocation") -> ClimateRecord:
        """Parse raw payload dictionary into standard ClimateRecord."""

    def fetch_and_normalize(self, latitude: float, longitude: float, location_name: str = "LiveLocation", **kwargs: Any) -> ClimateRecord:
        """Fetch raw data and parse into normalized ClimateRecord with error handling."""

        raw_data = self.fetch_raw(latitude, longitude, **kwargs)
        return self.parse_to_record(raw_data, location_name=location_name)
