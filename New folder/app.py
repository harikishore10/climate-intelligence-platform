"""Climate Intelligence Platform — Streamlit Main Entrypoint."""
import streamlit as st

# Page Configuration MUST be the first Streamlit command
st.set_page_config(
    page_title="Climate Intelligence Platform",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

from config import PAGES, DEFAULT_API_URL, PRESET_LOCATIONS
from ui.styles import inject_global_css
from ui.components import render_header, render_footer
from data.api_client import fetch_climate_state, fetch_health
from data.mock_engine import build_page_state

# Import all 10 page modules
from pages.overview import render_overview_page
from pages.monitoring import render_monitoring_page
from pages.trends import render_trends_page
from pages.anomalies import render_anomalies_page
from pages.forecast import render_forecast_page
from pages.risk import render_risk_page
from pages.impact import render_impact_page
from pages.outlook import render_outlook_page
from pages.analyst import render_analyst_page
from pages.health import render_health_page


def main():
    # Inject Global CSS styling
    st.markdown(inject_global_css(), unsafe_allow_html=True)

    # ── Sidebar: Settings ─────────────────────────────────────────────────
    st.sidebar.markdown("""
    <div style="padding:10px 0 20px 0;text-align:center;">
        <div style="font-size:1.8rem;">🌍</div>
        <div style="font-family:'Inter',sans-serif;font-weight:800;font-size:0.9rem;letter-spacing:0.08em;color:#00d4ff;margin-top:4px;">CLIMATE AI</div>
        <div style="font-size:0.65rem;color:#64748b;letter-spacing:0.04em;">V1.0 • LIVE INTELLIGENCE</div>
    </div>
    """, unsafe_allow_html=True)

    # API settings
    st.sidebar.markdown("**⚙️ API Configuration**")
    api_base_url = st.sidebar.text_input(
        "Backend Base URL", value=DEFAULT_API_URL, key="api_base_url"
    )
    offline_mode = st.sidebar.checkbox(
        "🔌 Offline / Demo mode (use sample fixture)", value=False, key="offline_mode"
    )

    # Location settings
    st.sidebar.markdown("**📍 Location**")
    preset_choice = st.sidebar.selectbox("Preset Location", list(PRESET_LOCATIONS.keys()), key="preset")
    default_lat, default_lon, default_name = PRESET_LOCATIONS[preset_choice]

    if preset_choice == "Custom":
        latitude = st.sidebar.number_input("Latitude", min_value=-90.0, max_value=90.0,
                                           value=default_lat, step=0.01, key="lat")
        longitude = st.sidebar.number_input("Longitude", min_value=-180.0, max_value=180.0,
                                            value=default_lon, step=0.01, key="lon")
        location_name = st.sidebar.text_input("Location Name", value=default_name, key="loc_name")
    else:
        latitude, longitude, location_name = default_lat, default_lon, default_name

    refresh = st.sidebar.button("🔄 Refresh Data", type="primary", use_container_width=True)

    # Page navigation
    page_options = [f"{icon}  {name}" for icon, name in PAGES]
    selected_page_str = st.sidebar.radio("Navigation", page_options, index=0)

    # ── Fetch Live ClimateState ───────────────────────────────────────────
    climate_state_raw, source_type, status_msg = fetch_climate_state(
        api_base_url=api_base_url,
        latitude=latitude,
        longitude=longitude,
        location_name=location_name,
        offline_mode=offline_mode,
    )

    if climate_state_raw is None:
        st.error(f"❌ **Cannot load ClimateState**: {status_msg}")
        st.info(
            "Start the FastAPI backend with:\n"
            "```\npy -m uvicorn src.api.app:app --port 8000\n```\n"
            "Or enable **Offline / Demo mode** in the sidebar to use the sample fixture."
        )
        st.stop()

    # Build unified page state from real ClimateState data
    state = build_page_state(climate_state_raw, source_type, status_msg)

    # ── Render Header ─────────────────────────────────────────────────────
    render_header(
        location=state["location"],
        pipeline_status=state["pipeline_status"],
        source_type=source_type,
    )

    # ── Connection Banner ─────────────────────────────────────────────────
    if source_type == "LIVE_API":
        st.success(f"🟢 **Live API** — FastAPI backend at `{api_base_url}` | "
                   f"Pipeline: `{state['pipeline_status']}` | "
                   f"Location: `{state['location']}`")
    elif source_type == "FALLBACK_FIXTURE":
        st.warning(f"⚠️ **Offline Fixture Mode** — {status_msg}")

    pipeline_status = state["pipeline_status"]
    if pipeline_status == "DEGRADED":
        risk_exp = (state["risk"].get("explanation", "")
                    if isinstance(state["risk"], dict) else "")
        st.error(f"🚨 **Pipeline DEGRADED**: {risk_exp or 'Ingestion or upstream service failure.'}")
    elif pipeline_status == "PARTIAL":
        st.info("ℹ️ **Pipeline PARTIAL**: Core weather data is available; optional sensors (AQ) may be missing.")

    # ── Page Router ───────────────────────────────────────────────────────
    page_name = selected_page_str.split("  ")[1]

    if page_name == "Overview":
        render_overview_page(state)
    elif page_name == "Live Monitoring":
        render_monitoring_page(state)
    elif page_name == "Trends":
        render_trends_page(state)
    elif page_name == "Anomalies":
        render_anomalies_page(state)
    elif page_name == "Forecast":
        render_forecast_page(state)
    elif page_name == "Risk Center":
        render_risk_page(state)
    elif page_name == "Impact":
        render_impact_page(state)
    elif page_name == "Long-Term Context":
        render_outlook_page(state)
    elif page_name == "AI Analyst":
        render_analyst_page(state)
    elif page_name == "System Health":
        render_health_page(state, api_base_url=api_base_url)

    # ── Footer ────────────────────────────────────────────────────────────
    render_footer(
        data_status=pipeline_status,
        model_status="ONLINE" if source_type == "LIVE_API" else "OFFLINE",
        last_update=state["created_at"][:19] if len(state["created_at"]) >= 19 else state["created_at"],
        model_version=state["model_version"],
    )


if __name__ == "__main__":
    main()
