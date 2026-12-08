"""Production API client for Climate Intelligence Platform.

This module is the SINGLE source of climate data for the frontend.
It connects to the FastAPI backend at /api/v1/climate/state and
/api/v1/health, with an explicit offline/demo fallback mode only.

No synthetic or random data is ever generated here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx

# Default paths
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent  # capstone/
_DEFAULT_FALLBACK = _REPO_ROOT / "results" / "sample_climate_state.json"

_DEFAULT_TIMEOUT = 8.0


def fetch_climate_state(
    api_base_url: str,
    latitude: float,
    longitude: float,
    location_name: str = "LiveLocation",
    timeout: float = _DEFAULT_TIMEOUT,
    offline_mode: bool = False,
    fallback_path: Path = _DEFAULT_FALLBACK,
) -> Tuple[Optional[Dict[str, Any]], str, Optional[str]]:
    """Fetch ClimateState from FastAPI backend.

    Returns:
        (state_dict, source_type, status_message)
        source_type: 'LIVE_API' | 'FALLBACK_FIXTURE' | 'ERROR'
    """
    if offline_mode:
        return _load_fallback(fallback_path, reason="Offline/demo mode selected by user.")

    clean_base = api_base_url.rstrip("/")
    endpoint = f"{clean_base}/api/v1/climate/state"
    params = {"latitude": latitude, "longitude": longitude, "location": location_name}

    try:
        response = httpx.get(endpoint, params=params, timeout=timeout)
        if response.status_code == 200:
            payload = response.json()
            if not isinstance(payload, dict) or "metadata" not in payload:
                return _load_fallback(
                    fallback_path,
                    reason=f"Malformed ClimateState response from backend (missing 'metadata' key).",
                )
            return payload, "LIVE_API", None
        else:
            reason = f"Backend HTTP {response.status_code}: {response.text[:200]}"
    except httpx.TimeoutException:
        reason = f"Connection to backend timed out after {timeout}s at {endpoint}."
    except httpx.ConnectError:
        reason = f"Backend API unreachable at {endpoint}. Is the FastAPI server running?"
    except json.JSONDecodeError as e:
        reason = f"Backend returned malformed JSON: {e}"
    except Exception as e:
        reason = f"Unexpected error contacting backend: {e}"

    return _load_fallback(fallback_path, reason=reason)


def fetch_health(
    api_base_url: str,
    timeout: float = _DEFAULT_TIMEOUT,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """Fetch health status from GET /api/v1/health.

    Returns:
        (health_dict, status_message)
    """
    clean_base = api_base_url.rstrip("/")
    endpoint = f"{clean_base}/api/v1/health"
    try:
        response = httpx.get(endpoint, timeout=timeout)
        if response.status_code == 200:
            return response.json(), "ONLINE"
        return None, f"Backend health endpoint returned HTTP {response.status_code}"
    except httpx.TimeoutException:
        return None, f"Health check timed out at {endpoint}"
    except Exception as e:
        return None, f"Health check failed: {e}"


def _load_fallback(
    fallback_path: Path, reason: str
) -> Tuple[Optional[Dict[str, Any]], str, str]:
    """Attempt to load the offline fixture as fallback."""
    if fallback_path.exists():
        try:
            payload = json.loads(fallback_path.read_text(encoding="utf-8"))
            return payload, "FALLBACK_FIXTURE", (
                f"{reason}  Displaying sample fixture from {fallback_path.name}."
            )
        except Exception as fe:
            return None, "ERROR", f"{reason}  Fallback fixture load failed: {fe}"
    return None, "ERROR", f"{reason}  Fallback fixture not found at {fallback_path}."
