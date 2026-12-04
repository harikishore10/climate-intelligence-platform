"""Multi-provider weather ingestion adapter with automatic failover.

Provider priority chain:
  1. OpenWeatherMap (key 1)
  2. OpenWeatherMap (key 2) — backup
  3. WeatherAPI.com
  4. Tomorrow.io
  5. Open-Meteo          — free ultimate fallback
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from src.config import WEATHER_PROVIDER_CHAIN, DEFAULT_TIMEOUT_SECONDS, DEFAULT_MAX_AGE_HOURS
from src.data.ingestion.base import (
    APIClientError,
    APITimeoutError,
    BaseDataAdapter,
    IngestionError,
    NormalizationError,
    StaleDataError,
)
from src.data.ingestion.normalizer import build_climate_record, normalize_timestamp
from src.schemas.climate_schema import ClimateRecord

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Per-provider raw fetch helpers
# ---------------------------------------------------------------------------

def _fetch_url(url: str, timeout: float) -> Dict[str, Any]:
    """Perform a GET request and return parsed JSON dict."""
    req = urllib.request.Request(url, headers={"User-Agent": "climate-intelligence/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        raise APIClientError(f"HTTP {err.code}: {err.reason}") from err
    except urllib.error.URLError as err:
        reason = str(err.reason)
        if isinstance(err.reason, TimeoutError) or "timed out" in reason.lower():
            raise APITimeoutError(f"Request timed out ({timeout}s)") from err
        raise APIClientError(f"Network error: {reason}") from err
    except Exception as err:
        raise APIClientError(f"Fetch failed: {err}") from err


def _fetch_owm(lat: float, lon: float, api_key: str, base_url: str, timeout: float) -> Dict[str, Any]:
    """Fetch current weather from OpenWeatherMap."""
    params = urllib.parse.urlencode({
        "lat": lat, "lon": lon, "appid": api_key, "units": "metric",
    })
    return _fetch_url(f"{base_url}?{params}", timeout)


def _fetch_weatherapi(lat: float, lon: float, api_key: str, base_url: str, timeout: float) -> Dict[str, Any]:
    """Fetch current weather from WeatherAPI.com."""
    params = urllib.parse.urlencode({
        "key": api_key, "q": f"{lat},{lon}", "aqi": "yes",
    })
    return _fetch_url(f"{base_url}?{params}", timeout)


def _fetch_tomorrow(lat: float, lon: float, api_key: str, base_url: str, timeout: float) -> Dict[str, Any]:
    """Fetch current weather from Tomorrow.io."""
    params = urllib.parse.urlencode({
        "location": f"{lat},{lon}", "apikey": api_key, "units": "metric",
    })
    return _fetch_url(f"{base_url}?{params}", timeout)


def _fetch_openmeteo(lat: float, lon: float, base_url: str, timeout: float) -> Dict[str, Any]:
    """Fetch current weather from Open-Meteo (no key required)."""
    params = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon,
        "current_weather": "true",
        "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,rain,wind_speed_10m,wind_direction_10m",
    })
    return _fetch_url(f"{base_url}?{params}", timeout)


# ---------------------------------------------------------------------------
# Per-provider parse helpers  →  canonical dict for build_climate_record
# ---------------------------------------------------------------------------

def _parse_owm(raw: Dict[str, Any], lat: float, lon: float, location_name: str) -> Dict[str, Any]:
    """Parse OpenWeatherMap response."""
    main = raw.get("main", {})
    wind = raw.get("wind", {})
    rain = raw.get("rain", {})
    ts = raw.get("dt")
    if ts is None:
        raise NormalizationError("OWM: missing 'dt' timestamp")
    return {
        "timestamp": normalize_timestamp(ts),
        "location": location_name,
        "latitude": lat,
        "longitude": lon,
        "temperature": main.get("temp"),
        "humidity": main.get("humidity"),
        "pressure": main.get("pressure"),
        "rainfall": rain.get("1h", rain.get("3h", 0.0)),
        "wind_speed": wind.get("speed"),
        "wind_direction": wind.get("deg"),
    }


def _parse_weatherapi(raw: Dict[str, Any], lat: float, lon: float, location_name: str) -> Dict[str, Any]:
    """Parse WeatherAPI.com response."""
    current = raw.get("current", {})
    ts_str = current.get("last_updated")
    if ts_str is None:
        raise NormalizationError("WeatherAPI: missing 'last_updated' timestamp")
    air_quality = current.get("air_quality", {})
    return {
        "timestamp": normalize_timestamp(ts_str),
        "location": location_name,
        "latitude": lat,
        "longitude": lon,
        "temperature": current.get("temp_c"),
        "humidity": current.get("humidity"),
        "pressure": current.get("pressure_mb"),
        "rainfall": current.get("precip_mm", 0.0),
        "wind_speed": current.get("wind_kph"),
        "wind_direction": current.get("wind_degree"),
        "aqi": air_quality.get("us-epa-index"),
        "pm25": air_quality.get("pm2_5"),
        "pm10": air_quality.get("pm10"),
    }


def _parse_tomorrow(raw: Dict[str, Any], lat: float, lon: float, location_name: str) -> Dict[str, Any]:
    """Parse Tomorrow.io realtime response."""
    data = raw.get("data", {})
    values = data.get("values", {})
    ts_str = data.get("time")
    if ts_str is None:
        raise NormalizationError("Tomorrow.io: missing 'data.time' timestamp")
    return {
        "timestamp": normalize_timestamp(ts_str),
        "location": location_name,
        "latitude": lat,
        "longitude": lon,
        "temperature": values.get("temperature"),
        "humidity": values.get("humidity"),
        "pressure": values.get("pressureSurfaceLevel"),
        "rainfall": values.get("precipitationIntensity", 0.0),
        "wind_speed": values.get("windSpeed"),
        "wind_direction": values.get("windDirection"),
    }


def _parse_openmeteo(raw: Dict[str, Any], lat: float, lon: float, location_name: str) -> Dict[str, Any]:
    """Parse Open-Meteo current_weather response."""
    cw = raw.get("current_weather", {})
    raw_ts = cw.get("time")
    if raw_ts is None:
        raise NormalizationError("Open-Meteo: missing 'current_weather.time'")

    humidity = pressure = rainfall = None
    hourly = raw.get("hourly", {})
    times = hourly.get("time", [])
    if raw_ts in times:
        idx = times.index(raw_ts)
        def _safe(key: str):
            arr = hourly.get(key, [])
            return arr[idx] if idx < len(arr) else None
        humidity = _safe("relative_humidity_2m")
        pressure = _safe("surface_pressure")
        rainfall = _safe("rain")

    return {
        "timestamp": normalize_timestamp(raw_ts),
        "location": location_name,
        "latitude": lat,
        "longitude": lon,
        "temperature": cw.get("temperature"),
        "humidity": humidity,
        "pressure": pressure,
        "rainfall": rainfall,
        "wind_speed": cw.get("windspeed"),
        "wind_direction": cw.get("winddirection"),
    }


# ---------------------------------------------------------------------------
# Dispatcher — maps provider name prefix to fetch + parse functions
# ---------------------------------------------------------------------------

_PROVIDER_DISPATCH: Dict[str, Any] = {
    "OpenWeatherMap": (_fetch_owm,      _parse_owm),
    "WeatherAPI.com": (_fetch_weatherapi, _parse_weatherapi),
    "Tomorrow.io":    (_fetch_tomorrow,  _parse_tomorrow),
    "Open-Meteo":     (None,             _parse_openmeteo),  # special-cased below
}


# ---------------------------------------------------------------------------
# Main adapter
# ---------------------------------------------------------------------------

class MultiProviderWeatherAdapter(BaseDataAdapter):
    """Weather adapter that chains multiple providers for 24/7 availability.

    Tries each provider in WEATHER_PROVIDER_CHAIN order and returns the
    first successful ClimateRecord.  On failure it logs a warning and
    advances to the next provider.
    """

    def __init__(
        self,
        provider_chain: Optional[List[Tuple[str, str, Optional[str]]]] = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_age_hours: float = DEFAULT_MAX_AGE_HOURS,
    ) -> None:
        super().__init__(timeout_seconds=timeout_seconds, max_age_hours=max_age_hours)
        self.provider_chain = provider_chain or WEATHER_PROVIDER_CHAIN

    # BaseDataAdapter requires these — we delegate to fetch_and_normalize
    def fetch_raw(self, latitude: float, longitude: float, **kwargs: Any) -> Dict[str, Any]:  # type: ignore[override]
        raise NotImplementedError("Use fetch_and_normalize() directly on MultiProviderWeatherAdapter.")

    def parse_to_record(self, raw_data: Dict[str, Any], location_name: str = "LiveLocation") -> ClimateRecord:  # type: ignore[override]
        raise NotImplementedError("Use fetch_and_normalize() directly on MultiProviderWeatherAdapter.")

    def fetch_and_normalize(
        self,
        latitude: float,
        longitude: float,
        location_name: str = "LiveLocation",
        **kwargs: Any,
    ) -> ClimateRecord:
        """Try each provider in order; return first successful ClimateRecord."""
        last_error: Optional[Exception] = None

        for provider_name, base_url, api_key in self.provider_chain:
            try:
                raw = self._fetch_from_provider(
                    provider_name, base_url, api_key, latitude, longitude
                )
                record_dict = self._parse_from_provider(
                    provider_name, raw, latitude, longitude, location_name
                )
                record = build_climate_record(record_dict)
                logger.info("MultiProvider: success via %s for %s", provider_name, location_name)
                return record

            except IngestionError as err:
                logger.warning("MultiProvider: %s failed — %s", provider_name, err)
                last_error = err
            except Exception as err:
                logger.warning("MultiProvider: %s unexpected error — %s", provider_name, err)
                last_error = err

        raise IngestionError(
            f"All weather providers exhausted. Last error: {last_error}"
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fetch_from_provider(
        self,
        provider_name: str,
        base_url: str,
        api_key: Optional[str],
        lat: float,
        lon: float,
    ) -> Dict[str, Any]:
        """Dispatch raw fetch to the correct provider function."""
        t = self.timeout_seconds
        if provider_name.startswith("OpenWeatherMap"):
            return _fetch_owm(lat, lon, api_key, base_url, t)
        elif provider_name == "WeatherAPI.com":
            return _fetch_weatherapi(lat, lon, api_key, base_url, t)
        elif provider_name == "Tomorrow.io":
            return _fetch_tomorrow(lat, lon, api_key, base_url, t)
        else:  # Open-Meteo
            return _fetch_openmeteo(lat, lon, base_url, t)

    def _parse_from_provider(
        self,
        provider_name: str,
        raw: Dict[str, Any],
        lat: float,
        lon: float,
        location_name: str,
    ) -> Dict[str, Any]:
        """Dispatch parse to the correct provider function."""
        if provider_name.startswith("OpenWeatherMap"):
            return _parse_owm(raw, lat, lon, location_name)
        elif provider_name == "WeatherAPI.com":
            return _parse_weatherapi(raw, lat, lon, location_name)
        elif provider_name == "Tomorrow.io":
            return _parse_tomorrow(raw, lat, lon, location_name)
        else:  # Open-Meteo
            return _parse_openmeteo(raw, lat, lon, location_name)
