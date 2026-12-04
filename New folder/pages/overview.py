"""Overview page — powered by real ClimateState from FastAPI backend."""
import streamlit as st
from ui.components import glass_metric, risk_gauge_card, anomaly_badge, section_header
from ui.charts import plot_dual_axis, plot_2d_climate_map


def render_overview_page(state):
    """Render Overview main dashboard."""
    obs = state["observation"]
    risk = state["risk"]
    impact = state["impact"]
    anomaly_list = state["anomaly_list"]
    metadata = state["metadata"]

    # ── Section 1: Current Environmental State ──────────────────────────
    section_header("Current Environmental State",
                   f"Real-time observations · {metadata.get('timestamp', '—')}")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        t = obs.get("temperature")
        glass_metric("Temperature", f"{t:.1f}" if t is not None else "N/A", "°C", icon="🌡️")
    with col2:
        h = obs.get("humidity")
        glass_metric("Humidity", f"{h:.0f}" if h is not None else "N/A", "%", icon="💧")
    with col3:
        r = obs.get("rainfall")
        glass_metric("Rainfall", f"{r:.1f}" if r is not None else "N/A", "mm", icon="🌧️")
    with col4:
        w = obs.get("wind_speed")
        glass_metric("Wind Speed", f"{w:.1f}" if w is not None else "N/A", "km/h", icon="💨")

    col5, col6, col7, col8 = st.columns(4)
    with col5:
        p = obs.get("pressure")
        glass_metric("Pressure", f"{p:.1f}" if p is not None else "N/A", "hPa", icon="🔵")
    with col6:
        aqi = obs.get("aqi")
        glass_metric("Air Quality (AQI)", f"{aqi:.0f}" if aqi is not None else "N/A", "", icon="🌫️")
    with col7:
        pm = obs.get("pm25")  # Backend canonical field is pm25
        glass_metric("PM2.5", f"{pm:.1f}" if pm is not None else "N/A", "µg/m³", icon="🔬")
    with col8:
        sm = obs.get("soil_moisture")
        glass_metric("Soil Moisture", f"{sm:.2f}" if sm is not None else "N/A", "m³/m³", icon="🌱")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Section 2: Anomaly & Risk Row ───────────────────────────────────
    c_left, c_right = st.columns([1.2, 1.8])

    with c_left:
        section_header("Active Anomalies", f"{len(anomaly_list)} detected by ML engine")
        st.markdown(f"""
        <div class="glass-card" style="padding:16px 20px;margin-bottom:16px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:0.8rem;color:#94a3b8;font-weight:600;">ANOMALY DETECTIONS</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:1.1rem;color:#ffaa00;font-weight:800;">{len(anomaly_list)}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if not anomaly_list:
            st.info("✅ No anomalies detected in current observation.")
        else:
            for a in anomaly_list[:4]:  # Show up to 4 anomalies
                feature = a.get("feature", a.get("variable", "Unknown"))
                severity = a.get("severity", "LOW")
                z = a.get("z_score", a.get("score"))
                is_anom = a.get("is_anomaly", False)
                badge_html = anomaly_badge(severity)
                st.markdown(f"""
                <div class="glass-card" style="padding:12px 16px;margin-bottom:8px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span style="font-weight:600;font-size:0.85rem;color:#e2e8f0;">{feature}</span>
                        {badge_html}
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:0.75rem;color:#64748b;margin-top:6px;font-family:'JetBrains Mono',monospace;">
                        <span>Z-Score: {f'{z:.2f}' if z is not None else '—'}</span>
                        <span style="color:{'#ff4444' if is_anom else '#00ff88'};">{'⚡ ANOMALY' if is_anom else '✓ Normal'}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

    with c_right:
        section_header("Current Climate Risk", "Multivariate AI Risk Assessment")
        risks_dict = risk.get("risks", {}) if isinstance(risk, dict) else {}
        overall_score = risk.get("overall_score", 0) if isinstance(risk, dict) else 0
        overall_level = risk.get("overall_level", "UNKNOWN") if isinstance(risk, dict) else "UNKNOWN"

        st.markdown(f"""
        <div class="glass-card" style="padding:12px 20px;margin-bottom:12px;">
            <span style="font-size:0.8rem;color:#94a3b8;">Overall Risk Score: </span>
            <b style="color:#ffaa00;font-size:1.1rem;">{overall_score:.0f}/100</b>
            &nbsp;<span style="background:rgba(255,170,0,0.15);color:#ffaa00;padding:2px 8px;border-radius:4px;font-size:0.75rem;">{overall_level}</span>
        </div>
        """, unsafe_allow_html=True)

        r_cols = st.columns(min(len(risks_dict), 4) or 4)
        hazard_icons = {
            "heat": "🔥", "flood": "🌊", "drought": "🍂",
            "air": "🌫️", "storm": "⛈️", "airquality": "🌫️",
        }
        for idx, (haz_name, haz_data) in enumerate(list(risks_dict.items())[:4]):
            with r_cols[idx % len(r_cols)]:
                icon = hazard_icons.get(haz_name.lower().replace("risk","").strip(), "🛡️")
                risk_gauge_card(
                    haz_data.get("hazard", haz_name).title(),
                    haz_data.get("score", 0),
                    icon,
                    level=haz_data.get("level"),
                )

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Section 3: Spatial Map ───────────────────────────────────────────
    section_header("Spatial Context & Active Telemetry")
    tab_map, tab_impact = st.tabs(["🗺️ 2D Climate Risk Map (Contextual)", "💥 Sector Impacts Summary"])

    with tab_map:
        st.caption("⚠️ Map choropleth shows contextual reference risk indices. Actual risk values for the selected location appear in the Risk Center page.")
        fig_map = plot_2d_climate_map(title="Contextual Global Climate Risk Reference Map", height=460)
        st.plotly_chart(fig_map, use_container_width=True)

    with tab_impact:
        impacts_list = impact.get("impacts", []) if isinstance(impact, dict) else []
        overall_imp = impact.get("overall_impact_level", "UNKNOWN") if isinstance(impact, dict) else "UNKNOWN"
        st.metric("Overall Impact Severity", overall_imp)
        if impacts_list:
            import pandas as pd
            df = pd.DataFrame(impacts_list)[["sector", "hazard", "severity", "impact_description"]].head(5)
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No sector impact data available.")
