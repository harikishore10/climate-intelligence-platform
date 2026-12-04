"""Current observation & historical baseline comparison panel."""

from __future__ import annotations

from typing import Any, Dict, Optional
import streamlit as st


def render_observation_and_baseline_panel(
    state_dict: Dict[str, Any],
    location_name: str,
    lat_val: float,
    lon_val: float,
) -> None:
    """Render current observations and baseline comparisons from ClimateState."""
    obs = state_dict.get("observation") or {}
    baseline = state_dict.get("baseline") or {}
    meta = state_dict.get("metadata") or {}

    st.markdown("### 🌡️ Current Observation Panel")
    st.caption("📍 **Spatial Point Observation**: Data measured directly at specified coordinates.")

    if not obs:
        st.warning("⚠️ Observation data currently unavailable in this ClimateState.")
        return

    # Observation Grid
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        temp = obs.get("temperature")
        st.metric("Temperature", f"{temp:.1f} °C" if temp is not None else "N/A")
        hum = obs.get("humidity")
        st.metric("Humidity", f"{hum:.1f} %" if hum is not None else "N/A")

    with col2:
        press = obs.get("pressure")
        st.metric("Pressure", f"{press:.1f} hPa" if press is not None else "N/A")
        rain = obs.get("rainfall")
        st.metric("Precipitation", f"{rain:.1f} mm" if rain is not None else "N/A")

    with col3:
        w_speed = obs.get("wind_speed")
        st.metric("Wind Speed", f"{w_speed:.1f} km/h" if w_speed is not None else "N/A")
        w_dir = obs.get("wind_direction")
        st.metric("Wind Direction", f"{w_dir}°" if w_dir is not None else "N/A")

    with col4:
        aqi = obs.get("aqi")
        st.metric("Air Quality (AQI)", f"{int(aqi)}" if aqi is not None else "N/A")
        pm25 = obs.get("pm25")
        st.metric("PM2.5", f"{pm25:.1f} µg/m³" if pm25 is not None else "N/A")

    col5, col6 = st.columns(2)
    with col5:
        pm10 = obs.get("pm10")
        st.metric("PM10", f"{pm10:.1f} µg/m³" if pm10 is not None else "N/A")
    with col6:
        soil = obs.get("soil_moisture")
        st.metric("Soil Moisture", f"{soil:.2f} m³/m³" if soil is not None else "N/A")

    st.divider()

    # Baseline Comparison Section
    st.markdown("### 📊 Historical Baseline Comparison")
    st.caption("Comparison of current observations against backend baseline distribution.")

    overall_base = baseline.get("overall") or {}
    if not overall_base:
        st.info("Historical baseline reference metrics not available in state.")
        return

    # Compare key metrics against baseline
    comp_cols = st.columns(3)
    metrics_to_compare = [
        ("temperature", "Temperature", "°C"),
        ("humidity", "Humidity", "%"),
        ("pressure", "Pressure", "hPa"),
    ]

    for idx, (m_key, m_label, m_unit) in enumerate(metrics_to_compare):
        curr_val = obs.get(m_key)
        stats = overall_base.get(m_key) or {}

        with comp_cols[idx % 3]:
            if curr_val is not None and isinstance(stats, dict) and "mean" in stats:
                mean_val = stats["mean"]
                std_val = stats.get("std", 1.0)
                diff = curr_val - mean_val
                z_score = diff / std_val if std_val > 0 else 0.0

                st.markdown(f"**{m_label}**")
                c1, c2, c3 = st.columns(3)
                c1.metric("Current", f"{curr_val:.1f} {m_unit}")
                c2.metric("Baseline", f"{mean_val:.1f} {m_unit}")
                c3.metric("Deviation", f"{diff:+.1f} {m_unit}", delta=f"Z={z_score:+.2f}")
            else:
                st.markdown(f"**{m_label}**: N/A")
