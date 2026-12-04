"""Unit tests for Streamlit frontend client and fallback logic."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import httpx

from src.frontend.client import DEFAULT_FALLBACK_FIXTURE, fetch_climate_state


def test_fetch_climate_state_live_api_success(tmp_path):
    """Test fetch_climate_state returns LIVE_API status when backend succeeds."""
    mock_payload = {
        "metadata": {"status": "FRESH", "location": "TestCity"},
        "observation": {"temperature": 25.0},
    }

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = mock_payload

    with patch("httpx.get", return_value=mock_response):
        data, source_type, status_msg = fetch_climate_state(
            api_base_url="http://127.0.0.1:8000",
            latitude=12.97,
            longitude=77.59,
            location_name="TestCity",
            fallback_path=tmp_path / "nonexistent.json",
        )

    assert source_type == "LIVE_API"
    assert data["metadata"]["status"] == "FRESH"
    assert "Successfully connected" in status_msg


def test_fetch_climate_state_backend_unreachable_fallback(tmp_path):
    """Test fetch_climate_state falls back to JSON fixture when backend is unreachable."""
    fixture_path = tmp_path / "sample_fixture.json"
    sample_data = {
        "metadata": {"status": "FRESH", "location": "FallbackCity"},
        "observation": {"temperature": 18.0},
    }
    fixture_path.write_text(json.dumps(sample_data), encoding="utf-8")

    with patch("httpx.get", side_effect=httpx.ConnectError("Connection refused")):
        data, source_type, status_msg = fetch_climate_state(
            api_base_url="http://127.0.0.1:9999",
            latitude=12.97,
            longitude=77.59,
            location_name="FallbackCity",
            fallback_path=fixture_path,
        )

    assert source_type == "FALLBACK_FIXTURE"
    assert data["metadata"]["location"] == "FallbackCity"
    assert "Displaying fallback UI fixture" in status_msg


def test_fetch_climate_state_missing_fixture(tmp_path):
    """Test fetch_climate_state returns ERROR when both API and fixture fail."""
    missing_path = tmp_path / "missing.json"

    with patch("httpx.get", side_effect=httpx.ConnectError("Connection refused")):
        data, source_type, status_msg = fetch_climate_state(
            api_base_url="http://127.0.0.1:9999",
            latitude=12.97,
            longitude=77.59,
            fallback_path=missing_path,
        )

    assert data is None
    assert source_type == "ERROR"
    assert "does not exist" in status_msg
