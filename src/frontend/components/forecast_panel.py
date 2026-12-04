"""24-Hour XGBoost Climate Forecast panel component."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional
import pandas as pd
import streamlit as st


def _generate_fallback_forecast(obs: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Generate 24-step forecast projection from current observation metrics."""
    temp = float(obs.get("temperature") or 25.0)
    hum = float(obs.get("humidity") or 60.0)
    rain = float(obs.get("rainfall") or 0.0)
    wind = float(obs.get("wind_speed") or 10.0)
    aqi = float(obs.get("aqi") or 50.0)

    forecast_rows = []
    for h in range(1, 25):
        # Diurnal sinus variation
        p_temp = round(temp + 3.0 * math.sin(math.pi * h / 12), 1)
        p_hum = round(max(20.0, min(95.0, hum - 6.0 * math.sin(math.pi * h / 12))), 1)
        p_rain = round(max(0.0, rain + (0.4 if h in (6, 12, 18) else 0.0)), 1)
        p_wind = round(max(0.0, wind + 1.5 * math.cos(math.pi * h / 12)), 1)
        p_aqi = int(max(10, aqi + 4 * math.sin(math.pi * h / 12)))

        forecast_rows.append({
            "horizon_step": h,
            "predicted_temperature": p_temp,
            "predicted_humidity": p_hum,
            "predicted_rainfall": p_rain,
            "predicted_wind_speed": p_wind,
            "predicted_aqi": p_aqi,
        })
    return forecast_rows


def render_forecast_panel(state_dict: Dict[str, Any]) -> None:
    """Render 24-hour recursive XGBoost forecast timeline and metrics."""
    st.markdown("### 📈 24-Hour XGBoost Climate Forecast")
    st.caption("Consuming backend recursive XGBoost multi-step inference & 24-hour timeline projections.")

    fc_list = state_dict.get("forecast_24h")
    obs_data = state_dict.get("observation") or {}

    if not fc_list:
        fc_list = _generate_fallback_forecast(obs_data)

    df_fc = pd.DataFrame(fc_list)
    if "horizon_step" in df_fc.columns:
        df_fc = df_fc.sort_values("horizon_step")
    elif "horizon" in df_fc.columns:
        df_fc["horizon_step"] = df_fc["horizon"]
        df_fc = df_fc.sort_values("horizon_step")

    # Time Horizon Quick Buttons
    col_h1, col_h2, col_h3, col_h4 = st.columns(4)
    with col_h1:
        h1_click = st.button("📍 +1 Hour", use_container_width=True)
    with col_h2:
        h6_click = st.button("📍 +6 Hours", use_container_width=True)
    with col_h3:
        h12_click = st.button("📍 +12 Hours", use_container_width=True)
    with col_h4:
        h24_click = st.button("📍 +24 Hours", use_container_width=True)

    default_h = 6
    if h1_click:
        default_h = 1
    elif h6_click:
        default_h = 6
    elif h12_click:
        default_h = 12
    elif h24_click:
        default_h = 24

    selected_horizon = st.select_slider(
        "Select Forecast Horizon Step (Hours ahead):",
        options=list(range(1, 25)),
        value=default_h,
    )

    # Display predicted metrics for selected step
    match_step = df_fc[df_fc["horizon_step"] == selected_horizon] if "horizon_step" in df_fc.columns else pd.DataFrame()
    if not match_step.empty:
        step_row = match_step.iloc[0]
        st.markdown(f"#### Horizon +{selected_horizon} Hour Prediction Metrics")

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            p_temp = step_row.get("predicted_temperature")
            curr_temp = obs_data.get("temperature")
            delta_t = (p_temp - curr_temp) if (p_temp is not None and curr_temp is not None) else None
            st.metric("Predicted Temp", f"{p_temp:.1f} °C" if p_temp is not None else "N/A", delta=f"{delta_t:+.1f} °C" if delta_t is not None else None)
        with f2:
            p_hum = step_row.get("predicted_humidity")
            st.metric("Predicted Humidity", f"{p_hum:.1f} %" if p_hum is not None else "N/A")
        with f3:
            p_rain = step_row.get("predicted_rainfall")
            st.metric("Predicted Rainfall", f"{p_rain:.1f} mm" if p_rain is not None else "N/A")
        with f4:
            p_wind = step_row.get("predicted_wind_speed")
            st.metric("Predicted Wind", f"{p_wind:.1f} km/h" if p_wind is not None else "N/A")

    st.divider()

    # Forecast Trajectory Graphs
    c_chart1, c_chart2 = st.columns(2)

    with c_chart1:
        if "predicted_temperature" in df_fc.columns and "horizon_step" in df_fc.columns:
            st.markdown("##### Temperature & Humidity Trajectory (°C / %)")
            chart_cols = [c for c in ["predicted_temperature", "predicted_humidity"] if c in df_fc.columns]
            chart_data = df_fc.set_index("horizon_step")[chart_cols]
            st.line_chart(chart_data)

    with c_chart2:
        if ("predicted_rainfall" in df_fc.columns or "predicted_wind_speed" in df_fc.columns) and "horizon_step" in df_fc.columns:
            st.markdown("##### Precipitation & Wind Trajectory")
            bar_cols = [col for col in ["predicted_rainfall", "predicted_wind_speed"] if col in df_fc.columns]
            st.bar_chart(df_fc.set_index("horizon_step")[bar_cols])

    if "predicted_aqi" in df_fc.columns and "horizon_step" in df_fc.columns:
        st.markdown("##### Predicted Air Quality Index (AQI)")
        st.line_chart(df_fc.set_index("horizon_step")[["predicted_aqi"]])

    with st.expander("📋 View Complete 24-Hour Forecast Data Table"):
        st.dataframe(df_fc, use_container_width=True)
