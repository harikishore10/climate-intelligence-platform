"""Live Monitoring page — powered by real ClimateState from FastAPI backend."""
import streamlit as st
import pandas as pd
from ui.components import glass_metric, section_header
from ui.charts import plot_time_series, plot_2d_climate_map


def render_monitoring_page(state):
    """Render Live Monitoring page."""
    obs = state["observation"]
    metadata = state["metadata"]
    source_type = state["source_type"]
    pipeline_status = state["pipeline_status"]

    section_header(
        "Live Monitoring Telemetry",
        f"Source: {source_type} · Status: {pipeline_status} · {metadata.get('timestamp', '—')}"
    )

    tab_map, tab_atm, tab_aq, tab_land = st.tabs([
        "🗺️ Spatial Map", "🌤️ Atmospheric", "🌫️ Air Quality", "🌱 Land & Hydrology"
    ])

    with tab_map:
        st.caption("⚠️ Contextual reference map — not driven by real-time global telemetry.")
        scope_choice = st.radio(
            "Map Scope", ["World (Global)", "Asia / India Focus"], horizontal=True
        )
        scope = "india" if "Asia" in scope_choice else "world"
        fig_map = plot_2d_climate_map(scope=scope, title="2D Climate Risk Reference Map", height=500)
        st.plotly_chart(fig_map, use_container_width=True)

    with tab_atm:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            t = obs.get("temperature")
            glass_metric("Temperature", f"{t:.1f}" if t is not None else "N/A", "°C", icon="🌡️")
        with c2:
            h = obs.get("humidity")
            glass_metric("Humidity", f"{h:.0f}" if h is not None else "N/A", "%", icon="💧")
        with c3:
            p = obs.get("pressure")
            glass_metric("Barometric Pressure", f"{p:.1f}" if p is not None else "N/A", "hPa", icon="🔵")
        with c4:
            ws = obs.get("wind_speed")
            wd = obs.get("wind_direction")
            wd_str = f"  {wd:.0f}°" if wd is not None else ""
            glass_metric("Wind", f"{ws:.1f}" if ws is not None else "N/A", f"km/h{wd_str}", icon="💨")

        st.markdown("<br>", unsafe_allow_html=True)
        # Build a single-row observation dataframe for time chart reference
        _obs_info(obs)

    with tab_aq:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            aqi = obs.get("aqi")
            glass_metric("AQI (US)", f"{aqi:.0f}" if aqi is not None else "N/A", "", icon="🌫️")
        with c2:
            pm25 = obs.get("pm25")  # canonical backend field
            glass_metric("PM2.5", f"{pm25:.1f}" if pm25 is not None else "N/A", "µg/m³", icon="🔬")
        with c3:
            pm10 = obs.get("pm10")
            glass_metric("PM10", f"{pm10:.1f}" if pm10 is not None else "N/A", "µg/m³", icon="🧱")
        with c4:
            glass_metric("Data Source", source_type.replace("_", " "), "", icon="📡")

        if obs.get("aqi") is None and obs.get("pm25") is None:
            st.info("ℹ️ Air quality sensors unavailable in this ClimateState (PARTIAL data state).")
        else:
            st.markdown("<br>", unsafe_allow_html=True)
            _obs_info(obs, fields=["aqi", "pm25", "pm10"])

    with tab_land:
        c1, c2, c3 = st.columns(3)
        with c1:
            sm = obs.get("soil_moisture")
            glass_metric("Soil Moisture", f"{sm:.2f}" if sm is not None else "N/A", "m³/m³", icon="🌱")
        with c2:
            glass_metric("Location", obs.get("location", "—"), "", icon="📍")
        with c3:
            glass_metric("Coordinates",
                         f"{obs.get('latitude','—'):.4f}, {obs.get('longitude','—'):.4f}"
                         if obs.get('latitude') is not None else "—",
                         "", icon="🗺️")
        st.info("💡 Single-observation snapshot from the live pipeline. Historical series require data archive integration.")


def _obs_info(obs: dict, fields=None):
    """Render a styled observation field table."""
    show_fields = fields or ["temperature", "humidity", "pressure", "rainfall", "wind_speed"]
    rows = [(f.replace("_", " ").title(), obs.get(f, "—")) for f in show_fields]
    df = pd.DataFrame(rows, columns=["Field", "Value"])
    st.dataframe(df, use_container_width=True, hide_index=True)
