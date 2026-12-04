"""API client and fallback loader module for Streamlit frontend."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx

DEFAULT_FALLBACK_FIXTURE = Path("results/sample_climate_state.json")


def fetch_climate_state(
    api_base_url: str,
    latitude: float,
    longitude: float,
    location_name: str = "LiveLocation",
    timeout_seconds: float = 5.0,
    fallback_path: Path = DEFAULT_FALLBACK_FIXTURE,
) -> Tuple[Optional[Dict[str, Any]], str, Optional[str]]:
    """Fetch ClimateState from FastAPI backend with automatic fallback to sample JSON fixture.

    Returns:
        (state_dict, source_type, status_message)
        where source_type is 'LIVE_API', 'FALLBACK_FIXTURE', or 'ERROR'.
    """
    clean_base = api_base_url.rstrip("/")
    endpoint = f"{clean_base}/api/v1/climate/state"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "location": location_name,
    }

    api_error_reason: Optional[str] = None

    try:
        response = httpx.get(endpoint, params=params, timeout=timeout_seconds)
        if response.status_code == 200:
            return response.json(), "LIVE_API", "Successfully connected to Live FastAPI Backend"
        else:
            api_error_reason = f"Backend HTTP {response.status_code}: {response.text[:120]}"
    except Exception as err:
        api_error_reason = f"Backend API unreachable at {endpoint} ({err})"

    # Fallback to local sample fixture
    if fallback_path.exists():
        try:
            with open(fallback_path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            msg = f"{api_error_reason}. Displaying fallback UI fixture from {fallback_path}."
            return payload, "FALLBACK_FIXTURE", msg
        except Exception as file_err:
            return None, "ERROR", f"{api_error_reason}. Failed to load fallback fixture: {file_err}"

    return None, "ERROR", f"{api_error_reason}. Fallback fixture {fallback_path} does not exist."
