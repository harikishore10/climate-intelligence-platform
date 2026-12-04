"""End-to-end integration test suite for Climate AI pipeline and FastAPI backend."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.app import app
from src.api.dependencies import get_pipeline
from src.data.ingestion.air_quality import AirQualityApiAdapter
from src.data.ingestion.weather import WeatherApiAdapter
from src.intelligence.climate_state import ClimateState
from src.pipeline.live_pipeline import LiveClimatePipeline


@pytest.fixture
def sample_weather_payload():
    now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    return {
        "latitude": 12.97,
        "longitude": 77.59,
        "current_weather": {
            "time": now_iso,
            "temperature": 32.5,
            "windspeed": 18.2,
            "winddirection": 250.0,
        },
        "hourly": {
            "time": [now_iso],
            "relative_humidity_2m": [78.0],
            "surface_pressure": [1008.2],
            "rain": [12.5],
        },
    }


@pytest.fixture
def sample_aq_payload():
    now_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    return {
        "latitude": 12.97,
        "longitude": 77.59,
        "current": {
            "time": now_iso,
            "us_aqi": 115.0,
            "pm2_5": 42.0,
            "pm10": 85.0,
            "soil_moisture_0_to_1cm": 0.35,
        },
    }


def test_full_e2e_pipeline_to_fastapi_integration(sample_weather_payload, sample_aq_payload):
    """Validate full flow: Ingestion -> Preprocessing -> Baseline -> Risk -> Impact -> State -> FastAPI."""
    weather_adapter = WeatherApiAdapter()
    aq_adapter = AirQualityApiAdapter()
    live_pipeline = LiveClimatePipeline(
        weather_adapter=weather_adapter,
        aq_adapter=aq_adapter,
    )

    # Override FastAPI dependency with live_pipeline that uses mock payloads
    def custom_get_pipeline():
        class MockablePipelineWrapper:
            def run(self, latitude, longitude, location_name="LiveLocation", **kwargs):
                return live_pipeline.run(
                    latitude=latitude,
                    longitude=longitude,
                    location_name=location_name,
                    mock_weather_response=sample_weather_payload,
                    mock_aq_response=sample_aq_payload,
                    **kwargs,
                )

        return MockablePipelineWrapper()

    app.dependency_overrides[get_pipeline] = custom_get_pipeline
    client = TestClient(app)

    try:
        # 1. Health check
        health_resp = client.get("/api/v1/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["status"] == "healthy"

        # 2. Complete Climate State endpoint
        state_resp = client.get(
            "/api/v1/climate/state",
            params={"latitude": 12.97, "longitude": 77.59, "location": "IntegrationCity"},
        )
        assert state_resp.status_code == 200
        data = state_resp.json()

        # Validate deserialization back into ClimateState contract
        state_obj = ClimateState.from_dict(data)
        assert state_obj.metadata.status == "FRESH"
        assert state_obj.metadata.location == "IntegrationCity"

        # Validate observation content
        assert state_obj.observation["temperature"] == 32.5
        assert state_obj.observation["rainfall"] == 12.5
        assert state_obj.observation["aqi"] == 115.0
        assert state_obj.observation["pm25"] == 42.0

        # Validate baseline present
        assert state_obj.baseline is not None
        assert "overall" in state_obj.baseline

        # Validate anomaly results present
        assert state_obj.anomaly_results is not None

        # Validate risk assessment present and structured
        assert state_obj.risk_assessment is not None
        assert "overall_level" in state_obj.risk_assessment
        assert "risks" in state_obj.risk_assessment

        # Validate impact assessment present and structured
        assert state_obj.impact_assessment is not None
        assert "overall_impact_level" in state_obj.impact_assessment
        assert "impacts" in state_obj.impact_assessment

        # 3. Component endpoints return coherent read-only views
        obs_resp = client.get(
            "/api/v1/climate/observations",
            params={"latitude": 12.97, "longitude": 77.59, "location": "IntegrationCity"},
        )
        assert obs_resp.status_code == 200
        assert obs_resp.json()["observation"]["temperature"] == 32.5

        risk_resp = client.get(
            "/api/v1/climate/risks",
            params={"latitude": 12.97, "longitude": 77.59, "location": "IntegrationCity"},
        )
        assert risk_resp.status_code == 200
        assert risk_resp.json()["risk_assessment"] is not None

    finally:
        app.dependency_overrides.clear()
