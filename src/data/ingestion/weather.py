"""Weather API adapter for live weather data ingestion."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from src.data.ingestion.base import (
    APIClientError,
    APITimeoutError,
    BaseDataAdapter,
    NormalizationError,
    StaleDataError,
)
from src.data.ingestion.normalizer import build_climate_record, normalize_timestamp
from src.schemas.climate_schema import ClimateRecord


class WeatherApiAdapter(BaseDataAdapter):
    """Adapter for weather data API endpoints (e.g. Open-Meteo / OpenWeather)."""

    def fetch_raw(self, latitude: float, longitude: float, **kwargs: Any) -> Dict[str, Any]:
        """Fetch raw weather payload from HTTP endpoint or mocked handler."""

        if "mock_weather_response" in kwargs:
            mock = kwargs["mock_weather_response"]
            if isinstance(mock, Exception):
                raise mock
            if isinstance(mock, dict):
                return mock

        if "mock_response" in kwargs:
            mock = kwargs["mock_response"]
            if isinstance(mock, Exception):
                raise mock
            if isinstance(mock, dict):
                return mock

        base_url = kwargs.get("url", "https://api.open-meteo.com/v1/forecast")
        params = {
            "latitude": str(latitude),
            "longitude": str(longitude),
            "current_weather": "true",
            "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,rain,wind_speed_10m,wind_direction_10m",
        }
        if self.api_key:
            params["appid"] = self.api_key

        url = f"{base_url}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "antigravity-climate/1.0"})

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as response:
                content = response.read().decode("utf-8")
                return json.loads(content)
        except urllib.error.HTTPError as err:
            raise APIClientError(f"Weather API returned status code {err.code}: {err.reason}") from err
        except urllib.error.URLError as err:
            if isinstance(err.reason, TimeoutError) or "timed out" in str(err.reason).lower():
                raise APITimeoutError(f"Weather API request timed out after {self.timeout_seconds} seconds") from err
            raise APIClientError(f"Weather API network request failed: {err.reason}") from err
        except Exception as err:
            raise APIClientError(f"Weather API fetch failed: {err}") from err

    def parse_to_record(self, raw_data: Dict[str, Any], location_name: str = "LiveLocation") -> ClimateRecord:
        """Parse raw weather API JSON into canonical ClimateRecord."""

        if not isinstance(raw_data, dict) or not raw_data:
            raise NormalizationError("Raw weather data must be a non-empty dictionary")

        lat = raw_data.get("latitude", raw_data.get("coord", {}).get("lat"))
        lon = raw_data.get("longitude", raw_data.get("coord", {}).get("lon"))

        if "current_weather" in raw_data:
            cw = raw_data["current_weather"]
            raw_ts = cw.get("time")
            temp = cw.get("temperature")
            wind_sp = cw.get("windspeed")
            wind_dir = cw.get("winddirection")
            humidity = None
            pressure = None
            rainfall = None

            if "hourly" in raw_data and isinstance(raw_data["hourly"], dict):
                hourly = raw_data["hourly"]
                times = hourly.get("time", [])
                if raw_ts in times:
                    idx = times.index(raw_ts)
                    humidity = hourly.get("relative_humidity_2m", [None])[idx] if idx < len(hourly.get("relative_humidity_2m", [])) else None
                    pressure = hourly.get("surface_pressure", [None])[idx] if idx < len(hourly.get("surface_pressure", [])) else None
                    rainfall = hourly.get("rain", [None])[idx] if idx < len(hourly.get("rain", [])) else None

        elif "main" in raw_data:
            main = raw_data["main"]
            raw_ts = raw_data.get("dt")
            temp = main.get("temp")
            humidity = main.get("humidity")
            pressure = main.get("pressure")
            wind_info = raw_data.get("wind", {})
            wind_sp = wind_info.get("speed")
            wind_dir = wind_info.get("deg")
            rain_info = raw_data.get("rain", {})
            rainfall = rain_info.get("1h", rain_info.get("3h", 0.0))
        elif "current" in raw_data and ("temperature" in raw_data["current"] or "temp" in raw_data["current"]):
            cw = raw_data["current"]
            raw_ts = cw.get("time", cw.get("dt"))
            temp = cw.get("temperature", cw.get("temp"))
            humidity = cw.get("humidity")
            pressure = cw.get("pressure")
            rainfall = cw.get("rainfall", cw.get("rain"))
            wind_sp = cw.get("wind_speed", cw.get("windspeed"))
            wind_dir = cw.get("wind_direction", cw.get("winddirection"))
        else:
            raw_ts = raw_data.get("timestamp", raw_data.get("time"))
            temp = raw_data.get("temperature", raw_data.get("temp"))
            humidity = raw_data.get("humidity")
            pressure = raw_data.get("pressure")
            rainfall = raw_data.get("rainfall", raw_data.get("rain"))
            wind_sp = raw_data.get("wind_speed", raw_data.get("windspeed"))
            wind_dir = raw_data.get("wind_direction", raw_data.get("winddirection"))

        if raw_ts is None:
            raise NormalizationError("Weather payload missing timestamp field")

        obs_dt = normalize_timestamp(raw_ts)

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        age_hours = (now - obs_dt).total_seconds() / 3600.0
        if age_hours > self.max_age_hours:
            raise StaleDataError(f"Weather data timestamp {obs_dt} is {age_hours:.1f} hours old (max allowed {self.max_age_hours}h)")

        payload = {
            "timestamp": obs_dt,
            "location": location_name,
            "latitude": lat,
            "longitude": lon,
            "temperature": temp,
            "humidity": humidity,
            "pressure": pressure,
            "rainfall": rainfall,
            "wind_speed": wind_sp,
            "wind_direction": wind_dir,
        }

        return build_climate_record(payload)
