"""Frontend integration tests for the merged Climate Intelligence Platform.

Tests cover:
  - api_client.py: fallback loading, offline mode, health check errors
  - mock_engine.py (build_page_state): ClimateState field mapping
  - Page state invariants: observation fields, risk levels, anomaly structure
  - Canonical pm25 (NOT pm2_5) field usage
  - Risk level vocabulary: NORMAL LOW MODERATE HIGH CRITICAL (not MINIMAL)
  - Graceful handling of missing/partial/degraded states

All tests are fully offline — no real API calls.
"""
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys
import os

# Add New folder to path so we can import its modules
_REPO_ROOT = Path(__file__).resolve().parent.parent
_NF_PATH = _REPO_ROOT / "New folder"
sys.path.insert(0, str(_NF_PATH))
sys.path.insert(0, str(_REPO_ROOT))

# ── Minimal ClimateState fixture ──────────────────────────────────────────────
MINIMAL_CLIMATE_STATE = {
    "metadata": {
        "timestamp": "2026-08-10T10:00:00+00:00",
        "location": "TestCity",
        "status": "FRESH",
        "model_version": "1.0.0",
        "created_at": "2026-08-10T10:00:00+00:00",
    },
    "observation": {
        "temperature": 35.0,
        "humidity": 70.0,
        "pressure": 1013.0,
        "rainfall": 0.0,
        "wind_speed": 12.0,
        "aqi": 80.0,
        "pm25": 25.0,  # canonical backend field
        "pm10": 45.0,
        "soil_moisture": 0.25,
        "latitude": 11.01,
        "longitude": 76.95,
        "location": "TestCity",
    },
    "baseline": {
        "overall": {
            "temperature": {"mean": 30.0, "std": 4.0, "p25": 27.0, "p50": 30.5, "p75": 33.0, "p90": 36.0},
            "humidity": {"mean": 65.0, "std": 10.0},
        },
        "monthly": {
            "8": {
                "temperature": {"mean": 31.0, "std": 3.5, "p25": 28.0, "p50": 31.0, "p75": 34.0},
                "humidity": {"mean": 67.0, "std": 9.0},
            }
        },
    },
    "forecast_24h": [
        {"horizon_step": 1, "predicted_temperature": 35.5, "predicted_humidity": 69.0},
        {"horizon_step": 2, "predicted_temperature": 36.0, "predicted_humidity": 68.5},
    ],
    "anomaly_results": [
        {
            "feature": "temperature",
            "is_anomaly": True,
            "severity": "HIGH",
            "z_score": 1.25,
            "method": "z_score",
        },
        {
            "feature": "humidity",
            "is_anomaly": False,
            "severity": "NORMAL",
            "z_score": 0.50,
            "method": "z_score",
        },
    ],
    "risk_assessment": {
        "overall_score": 62.0,
        "overall_level": "HIGH",
        "explanation": "Elevated heat and moderate humidity.",
        "recommendations": ["Stay hydrated", "Avoid midday outdoor activity"],
        "risks": {
            "heat": {"hazard": "heat", "score": 75.0, "level": "HIGH", "contributing_factors": ["temperature", "humidity"]},
            "flood": {"hazard": "flood", "score": 20.0, "level": "LOW", "contributing_factors": ["rainfall"]},
            "drought": {"hazard": "drought", "score": 30.0, "level": "MODERATE", "contributing_factors": ["soil_moisture"]},
        },
    },
    "impact_assessment": {
        "overall_impact_level": "HIGH",
        "summary": "Heat stress expected for agriculture and public health.",
        "impacts": [
            {
                "sector": "Agriculture",
                "hazard": "heat",
                "severity": "HIGH",
                "impact_description": "Crop heat stress likely during midday.",
                "affected_variables": ["temperature", "humidity"],
                "adaptation_measures": ["Adjust irrigation schedules"],
            },
            {
                "sector": "Public Health",
                "hazard": "heat",
                "severity": "MODERATE",
                "impact_description": "Heat exhaustion risk for outdoor workers.",
                "affected_variables": ["temperature"],
                "adaptation_measures": ["Issue heat health warnings"],
            },
        ],
    },
}

PARTIAL_CLIMATE_STATE = {
    **MINIMAL_CLIMATE_STATE,
    "metadata": {**MINIMAL_CLIMATE_STATE["metadata"], "status": "PARTIAL"},
    "observation": {
        "temperature": 30.0,
        "humidity": 60.0,
        "pressure": 1010.0,
        "rainfall": 0.0,
        "wind_speed": 10.0,
        # No AQ data in PARTIAL state
        "aqi": None,
        "pm25": None,
        "pm10": None,
        "soil_moisture": None,
        "latitude": 11.01,
        "longitude": 76.95,
        "location": "TestCity",
    },
    "anomaly_results": [],
    "risk_assessment": None,
    "impact_assessment": None,
}

DEGRADED_CLIMATE_STATE = {
    **MINIMAL_CLIMATE_STATE,
    "metadata": {**MINIMAL_CLIMATE_STATE["metadata"], "status": "DEGRADED"},
    "observation": None,
    "baseline": None,
    "forecast_24h": [],
    "anomaly_results": [],
    "risk_assessment": None,
    "impact_assessment": None,
}


# ── api_client tests ──────────────────────────────────────────────────────────
class TestApiClient:
    """Tests for New folder/data/api_client.py."""

    def test_fetch_fallback_when_offline_mode(self, tmp_path):
        """Offline mode should load fallback fixture instead of calling API."""
        from data.api_client import fetch_climate_state
        fallback_file = tmp_path / "sample.json"
        fallback_file.write_text(json.dumps(MINIMAL_CLIMATE_STATE))

        state, source_type, msg = fetch_climate_state(
            api_base_url="http://127.0.0.1:9999",
            latitude=11.01, longitude=76.95,
            offline_mode=True,
            fallback_path=fallback_file,
        )

        assert source_type == "FALLBACK_FIXTURE"
        assert state is not None
        assert state["metadata"]["status"] == "FRESH"
        assert msg is not None

    def test_fetch_fallback_on_connection_error(self, tmp_path):
        """Connection errors must fall back gracefully to fixture."""
        from data.api_client import fetch_climate_state
        fallback_file = tmp_path / "sample.json"
        fallback_file.write_text(json.dumps(MINIMAL_CLIMATE_STATE))

        state, source_type, msg = fetch_climate_state(
            api_base_url="http://127.0.0.1:9999",
            latitude=11.01, longitude=76.95,
            offline_mode=False,
            fallback_path=fallback_file,
        )

        assert source_type == "FALLBACK_FIXTURE"
        assert state is not None

    def test_fetch_returns_live_api_on_success(self, tmp_path):
        """On successful 200 response with valid ClimateState, return LIVE_API."""
        from data.api_client import fetch_climate_state
        fallback_file = tmp_path / "sample.json"
        fallback_file.write_text(json.dumps(MINIMAL_CLIMATE_STATE))

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = MINIMAL_CLIMATE_STATE

        with patch("data.api_client.httpx.get", return_value=mock_resp):
            state, source_type, msg = fetch_climate_state(
                api_base_url="http://127.0.0.1:8000",
                latitude=11.01, longitude=76.95,
                fallback_path=fallback_file,
            )

        assert source_type == "LIVE_API"
        assert msg is None
        assert state["metadata"]["location"] == "TestCity"

    def test_malformed_response_falls_back(self, tmp_path):
        """Malformed 200 response (missing metadata) must fall back to fixture."""
        from data.api_client import fetch_climate_state
        fallback_file = tmp_path / "sample.json"
        fallback_file.write_text(json.dumps(MINIMAL_CLIMATE_STATE))

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"not": "a climate state"}

        with patch("data.api_client.httpx.get", return_value=mock_resp):
            state, source_type, msg = fetch_climate_state(
                api_base_url="http://127.0.0.1:8000",
                latitude=11.01, longitude=76.95,
                fallback_path=fallback_file,
            )

        assert source_type == "FALLBACK_FIXTURE"

    def test_fallback_not_found_returns_error(self, tmp_path):
        """If fallback fixture doesn't exist, should return ERROR source_type."""
        from data.api_client import fetch_climate_state
        nonexistent = tmp_path / "missing.json"

        state, source_type, msg = fetch_climate_state(
            api_base_url="http://127.0.0.1:9999",
            latitude=11.01, longitude=76.95,
            offline_mode=False,
            fallback_path=nonexistent,
        )

        assert source_type == "ERROR"
        assert state is None
        assert msg is not None

    def test_health_check_offline(self):
        """Health check should return None and error message when API is offline."""
        from data.api_client import fetch_health
        health, msg = fetch_health("http://127.0.0.1:9999", timeout=0.5)
        assert health is None
        assert len(msg) > 0


# ── build_page_state tests (mock_engine.py) ───────────────────────────────────
class TestBuildPageState:
    """Tests for data.mock_engine.build_page_state."""

    def _build(self, climate_state, source_type="LIVE_API"):
        from data.mock_engine import build_page_state
        return build_page_state(climate_state, source_type, None)

    def test_observation_fields_present(self):
        """Page state must expose all observation fields including canonical pm25."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        obs = state["observation"]
        assert obs.get("temperature") == 35.0
        assert obs.get("pm25") == 25.0  # canonical: pm25 NOT pm2_5
        assert obs.get("aqi") == 80.0
        assert obs.get("humidity") == 70.0
        assert obs.get("rainfall") == 0.0

    def test_no_pm2_5_field_in_observation(self):
        """observation must NOT expose pm2_5 — only pm25."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        obs = state["observation"]
        assert "pm2_5" not in obs, "Frontend must use 'pm25' not 'pm2_5'"

    def test_forecast_dataframe_built(self):
        """forecast_24h list must be turned into a DataFrame with horizon_step index."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        df = state["df_forecast"]
        assert not df.empty
        assert df.index.name == "horizon_step"
        assert "predicted_temperature" in df.columns

    def test_anomaly_list_preserved(self):
        """anomaly_results list-of-dicts must be preserved as-is in page state."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        anomaly_list = state["anomaly_list"]
        assert len(anomaly_list) == 2
        temp_anom = next(a for a in anomaly_list if a["feature"] == "temperature")
        assert temp_anom["is_anomaly"] is True
        assert temp_anom["severity"] == "HIGH"

    def test_risk_levels_are_canonical(self):
        """Risk levels from backend must be NORMAL/LOW/MODERATE/HIGH/CRITICAL (not MINIMAL)."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        risk = state["risk"]
        assert risk["overall_level"] == "HIGH"
        for haz_key, haz_data in risk["risks"].items():
            assert haz_data["level"] in ("NORMAL", "LOW", "MODERATE", "HIGH", "CRITICAL"), \
                f"Invalid risk level '{haz_data['level']}' for hazard '{haz_key}'"

    def test_pipeline_status_fresh(self):
        """pipeline_status must reflect metadata.status."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        assert state["pipeline_status"] == "FRESH"

    def test_pipeline_status_partial(self):
        """PARTIAL pipeline state must be correctly propagated."""
        state = self._build(PARTIAL_CLIMATE_STATE)
        assert state["pipeline_status"] == "PARTIAL"
        obs = state["observation"]
        assert obs.get("aqi") is None
        assert obs.get("pm25") is None

    def test_pipeline_status_degraded(self):
        """DEGRADED pipeline state must be handled gracefully (empty observation)."""
        state = self._build(DEGRADED_CLIMATE_STATE)
        assert state["pipeline_status"] == "DEGRADED"
        assert state["observation"] == {} or state["observation"] is None or state["observation"] == {}

    def test_location_shorthand(self):
        """location shorthand must come from metadata.location."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        assert state["location"] == "TestCity"

    def test_source_type_propagated(self):
        """source_type must be passed through correctly."""
        from data.mock_engine import build_page_state
        state = build_page_state(MINIMAL_CLIMATE_STATE, "FALLBACK_FIXTURE", "Test warning")
        assert state["source_type"] == "FALLBACK_FIXTURE"
        assert state["status_msg"] == "Test warning"

    def test_impact_assessment_structure(self):
        """impact.impacts list must contain sector, hazard, severity, description."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        impacts = state["impact"]["impacts"]
        assert len(impacts) == 2
        for imp in impacts:
            assert "sector" in imp
            assert "hazard" in imp
            assert "severity" in imp

    def test_risk_explanations_and_recs(self):
        """Risk explanation and recommendations must be present."""
        state = self._build(MINIMAL_CLIMATE_STATE)
        risk = state["risk"]
        assert "explanation" in risk
        assert len(risk["recommendations"]) > 0

    def test_partial_state_empty_anomaly(self):
        """PARTIAL state with no anomalies should return empty anomaly_list."""
        state = self._build(PARTIAL_CLIMATE_STATE)
        assert state["anomaly_list"] == []
        assert state["df_anomaly"].empty


# ── Config tests ──────────────────────────────────────────────────────────────
class TestConfig:
    """Tests for config.py."""

    def test_risk_level_colors_canonical(self):
        """Risk level color map must not contain MINIMAL."""
        from config import RISK_LEVEL_COLORS
        assert "MINIMAL" not in RISK_LEVEL_COLORS, "Remove MINIMAL — use NORMAL instead"
        assert "NORMAL" in RISK_LEVEL_COLORS
        assert "CRITICAL" in RISK_LEVEL_COLORS

    def test_default_api_url(self):
        """Default API URL must target local FastAPI."""
        from config import DEFAULT_API_URL
        assert "8000" in DEFAULT_API_URL or "localhost" in DEFAULT_API_URL or "127.0.0.1" in DEFAULT_API_URL

    def test_preset_locations(self):
        """At least Coimbatore/India preset must exist."""
        from config import PRESET_LOCATIONS
        keys_lower = [k.lower() for k in PRESET_LOCATIONS]
        assert any("coimbatore" in k or "india" in k for k in keys_lower)
        # Every preset must have (lat, lon, label) tuple
        for name, val in PRESET_LOCATIONS.items():
            assert len(val) == 3, f"Preset {name} must have (lat, lon, label)"

    def test_pages_list(self):
        """PAGES list must include all 10 pages."""
        from config import PAGES
        page_names = [name for _, name in PAGES]
        required = ["Overview", "Live Monitoring", "Anomalies", "Forecast",
                    "Risk Center", "Impact", "System Health", "AI Analyst"]
        for req in required:
            assert req in page_names, f"Missing page: {req}"


# ── Run directly ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
