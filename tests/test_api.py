"""Offline unit tests for FastAPI backend API endpoints."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.dependencies import get_pipeline
from src.intelligence.climate_state import ClimateState, build_climate_state
from src.schemas.climate_schema import ClimateRecord


@pytest.fixture
def mock_pipeline():
    return MagicMock()


@pytest.fixture
def client(mock_pipeline):
    app.dependency_overrides[get_pipeline] = lambda: mock_pipeline
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_record():
    return ClimateRecord(
        timestamp=datetime.now(timezone.utc),
        location="TestCity",
        latitude=12.97,
        longitude=77.59,
        temperature=28.5,
        humidity=65.0,
        pressure=1012.0,
        rainfall=0.0,
        wind_speed=12.0,
        wind_direction=180.0,
        aqi=45.0,
        pm25=12.0,
        pm10=30.0,
        soil_moisture=0.25,
    )


def test_health_endpoint(client):
    """Test GET /api/v1/health returns healthy status."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "climate-api"
    assert data["version"] == "1.0.0"


def test_climate_state_success(client, mock_pipeline, sample_record):
    """Test GET /api/v1/climate/state with fresh complete pipeline output."""
    fresh_state = build_climate_state(
        observation=sample_record,
        baseline={"overall": {"temp_mean": 25.0}},
        forecast_24h=[{"horizon_step": 1, "predicted_temperature": 29.0}],
        anomaly_results=[{"feature": "temperature", "is_anomaly": False}],
        risk_assessment={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "overall_score": 15.0,
            "overall_level": "LOW",
            "explanation": "Normal conditions",
        },
        impact_assessment={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "overall_impact_level": "LOW",
            "summary": "Low risk",
            "impacts": [],
        },
        location="TestCity",
        status="FRESH",
    )
    mock_pipeline.run.return_value = fresh_state

    response = client.get(
        "/api/v1/climate/state",
        params={"latitude": 12.97, "longitude": 77.59, "location": "TestCity"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["metadata"]["location"] == "TestCity"
    assert data["metadata"]["status"] == "FRESH"
    assert data["observation"]["temperature"] == 28.5
    assert data["risk_assessment"]["overall_level"] == "LOW"
    mock_pipeline.run.assert_called_once_with(
        latitude=12.97, longitude=77.59, location_name="TestCity"
    )


def test_climate_state_degraded(client, mock_pipeline):
    """Test GET /api/v1/climate/state with degraded state payload."""
    degraded_state = build_climate_state(
        location="TestCity",
        status="DEGRADED",
        risk_assessment={
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "overall_score": 0.0,
            "overall_level": "UNKNOWN",
            "explanation": "Pipeline degraded due to ingestion failure",
        },
    )
    mock_pipeline.run.return_value = degraded_state

    response = client.get(
        "/api/v1/climate/state",
        params={"latitude": 12.97, "longitude": 77.59},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["metadata"]["status"] == "DEGRADED"
    assert data["observation"] is None
    assert "ingestion failure" in data["risk_assessment"]["explanation"]


def test_climate_state_partial(client, mock_pipeline, sample_record):
    """Test GET /api/v1/climate/state with partial state payload (e.g. missing optional AQ data)."""
    partial_state = build_climate_state(
        observation=sample_record,
        location="TestCity",
        status="PARTIAL",
    )
    mock_pipeline.run.return_value = partial_state

    response = client.get(
        "/api/v1/climate/state",
        params={"latitude": 12.97, "longitude": 77.59},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["metadata"]["status"] == "PARTIAL"
    assert data["observation"] is not None


def test_validation_errors(client):
    """Test validation errors for missing or out-of-range coordinates."""
    # Missing required latitude and longitude
    resp = client.get("/api/v1/climate/state")
    assert resp.status_code == 422

    # Latitude out of range (> 90.0)
    resp = client.get("/api/v1/climate/state", params={"latitude": 95.0, "longitude": 77.59})
    assert resp.status_code == 422

    # Longitude out of range (< -180.0)
    resp = client.get("/api/v1/climate/state", params={"latitude": 12.97, "longitude": -190.0})
    assert resp.status_code == 422

    # Non-numeric coordinate string
    resp = client.get("/api/v1/climate/state", params={"latitude": "invalid", "longitude": 77.59})
    assert resp.status_code == 422


def test_component_read_only_endpoints(client, mock_pipeline, sample_record):
    """Test component read-only views (observations, forecast, anomalies, risks, impacts)."""
    fresh_state = build_climate_state(
        observation=sample_record,
        forecast_24h=[{"horizon_step": 1, "predicted_temperature": 30.0}],
        anomaly_results=[{"feature": "rainfall", "is_anomaly": True}],
        risk_assessment={"overall_level": "MEDIUM", "overall_score": 45.0},
        impact_assessment={"overall_impact_level": "MODERATE", "impacts": []},
        location="TestCity",
        status="FRESH",
    )
    mock_pipeline.run.return_value = fresh_state

    params = {"latitude": 12.97, "longitude": 77.59, "location": "TestCity"}

    # Observations endpoint
    obs_resp = client.get("/api/v1/climate/observations", params=params)
    assert obs_resp.status_code == 200
    assert obs_resp.json()["observation"]["temperature"] == 28.5

    # Forecast endpoint
    fc_resp = client.get("/api/v1/climate/forecast", params=params)
    assert fc_resp.status_code == 200
    assert fc_resp.json()["forecast_24h"][0]["predicted_temperature"] == 30.0

    # Anomalies endpoint
    anom_resp = client.get("/api/v1/climate/anomalies", params=params)
    assert anom_resp.status_code == 200
    assert anom_resp.json()["anomaly_results"][0]["is_anomaly"] is True

    # Risks endpoint
    risk_resp = client.get("/api/v1/climate/risks", params=params)
    assert risk_resp.status_code == 200
    assert risk_resp.json()["risk_assessment"]["overall_level"] == "MEDIUM"

    # Impacts endpoint
    imp_resp = client.get("/api/v1/climate/impacts", params=params)
    assert imp_resp.status_code == 200
    assert imp_resp.json()["impact_assessment"]["overall_impact_level"] == "MODERATE"
