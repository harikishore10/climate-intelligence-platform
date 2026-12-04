"""Air Quality API adapter for live air quality data ingestion."""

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
from src.data.ingestion.normalizer import build_climate_record, clean_numeric, normalize_timestamp
from src.schemas.climate_schema import ClimateRecord


class AirQualityApiAdapter(BaseDataAdapter):
    """Adapter for Air Quality API endpoints (e.g. Open-Meteo Air Quality / OpenAQ)."""

    def fetch_raw(self, latitude: float, longitude: float, **kwargs: Any) -> Dict[str, Any]:
        """Fetch raw air quality payload from HTTP endpoint or mock."""

        if "mock_aq_response" in kwargs:
            mock = kwargs["mock_aq_response"]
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

        base_url = kwargs.get("url", "https://air-quality-api.open-meteo.com/v1/air-quality")
        params = {
            "latitude": str(latitude),
            "longitude": str(longitude),
            "current": "us_aqi,pm2_5,pm10,soil_moisture_0_to_1cm",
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
            raise APIClientError(f"Air Quality API returned status code {err.code}: {err.reason}") from err
        except urllib.error.URLError as err:
            if isinstance(err.reason, TimeoutError) or "timed out" in str(err.reason).lower():
                raise APITimeoutError(f"Air Quality API request timed out after {self.timeout_seconds} seconds") from err
            raise APIClientError(f"Air Quality API request failed: {err.reason}") from err
        except Exception as err:
            raise APIClientError(f"Air Quality API fetch failed: {err}") from err

    def parse_to_record(self, raw_data: Dict[str, Any], location_name: str = "LiveLocation") -> ClimateRecord:
        """Parse raw air quality JSON into canonical ClimateRecord."""

        if not isinstance(raw_data, dict) or not raw_data:
            raise NormalizationError("Raw air quality data must be a non-empty dictionary")

        lat = raw_data.get("latitude", raw_data.get("coord", {}).get("lat"))
        lon = raw_data.get("longitude", raw_data.get("coord", {}).get("lon"))

        if "current" in raw_data and ("us_aqi" in raw_data["current"] or "aqi" in raw_data["current"] or "pm2_5" in raw_data["current"]):
            current = raw_data["current"]
            raw_ts = current.get("time", current.get("dt"))
            aqi = current.get("us_aqi", current.get("aqi"))
            pm25 = current.get("pm2_5", current.get("pm25"))
            pm10 = current.get("pm10")
            soil_m = current.get("soil_moisture_0_to_1cm", current.get("soil_moisture"))
        elif "results" in raw_data and isinstance(raw_data["results"], list) and raw_data["results"]:
            item = raw_data["results"][0]
            raw_ts = item.get("lastUpdated", item.get("date", {}).get("utc"))
            aqi = item.get("aqi")
            pm25 = item.get("pm25", item.get("pm2_5"))
            pm10 = item.get("pm10")
            soil_m = None
        else:
            raw_ts = raw_data.get("timestamp", raw_data.get("time"))
            aqi = raw_data.get("aqi", raw_data.get("us_aqi"))
            pm25 = raw_data.get("pm25", raw_data.get("pm2_5"))
            pm10 = raw_data.get("pm10")
            soil_m = raw_data.get("soil_moisture")

        if raw_ts is None:
            raise NormalizationError("Air quality payload missing timestamp field")

        obs_dt = normalize_timestamp(raw_ts)

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        age_hours = (now - obs_dt).total_seconds() / 3600.0
        if age_hours > self.max_age_hours:
            raise StaleDataError(f"Air quality data timestamp {obs_dt} is {age_hours:.1f} hours old (max allowed {self.max_age_hours}h)")

        payload = {
            "timestamp": obs_dt,
            "location": location_name,
            "latitude": lat,
            "longitude": lon,
            "aqi": aqi,
            "pm25": pm25,
            "pm10": pm10,
            "soil_moisture": soil_m,
        }

        return build_climate_record(payload)

    def merge_into_record(self, record: ClimateRecord, raw_aq_data: Dict[str, Any]) -> ClimateRecord:
        """Merge air quality measurements into an existing ClimateRecord."""

        aq_record = self.parse_to_record(raw_aq_data, location_name=record.location)
        record_dict = record.to_dict()
        record_dict["aqi"] = aq_record.aqi if aq_record.aqi is not None else record.aqi
        record_dict["pm25"] = aq_record.pm25 if aq_record.pm25 is not None else record.pm25
        record_dict["pm10"] = aq_record.pm10 if aq_record.pm10 is not None else record.pm10
        if aq_record.soil_moisture is not None:
            record_dict["soil_moisture"] = aq_record.soil_moisture

        return ClimateRecord.from_dict(record_dict)
