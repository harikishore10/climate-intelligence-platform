"""AI Analyst page — synthesises all ClimateState components into narrative intelligence."""
import streamlit as st
from ui.components import section_header


def render_analyst_page(state):
    """Render AI Analyst page from real ClimateState data."""
    section_header(
        "AI Climate Analyst",
        "Auto-generated intelligence narrative from backend ClimateState"
    )

    obs = state["observation"]
    risk = state["risk"]
    impact = state["impact"]
    anomaly_list = state["anomaly_list"]
    metadata = state["metadata"]
    pipeline_status = state["pipeline_status"]
    forecast_list = state["forecast_list"]

    # Derive narrative directly from real data
    n_anomalies = sum(1 for a in anomaly_list if a.get("is_anomaly", False))
    overall_risk_score = risk.get("overall_score", 0) if isinstance(risk, dict) else 0
    overall_risk_level = risk.get("overall_level", "UNKNOWN") if isinstance(risk, dict) else "UNKNOWN"
    overall_impact = impact.get("overall_impact_level", "UNKNOWN") if isinstance(impact, dict) else "UNKNOWN"
    impacts_list = impact.get("impacts", []) if isinstance(impact, dict) else []
    n_critical_impacts = sum(1 for i in impacts_list if i.get("severity", "") in ("CRITICAL", "HIGH"))

    temp = obs.get("temperature")
    humidity = obs.get("humidity")
    aqi = obs.get("aqi")
    pm25 = obs.get("pm25")
    wind_speed = obs.get("wind_speed")
    location = metadata.get("location", "the monitored location")
    timestamp = metadata.get("timestamp", "—")

    # Narrative intelligence (derived — not hallucinated)
    st.markdown("""
    <div class="glass-card" style="padding:20px 24px;margin-bottom:24px;border-left:3px solid #00d4ff;">
        <div style="font-size:0.7rem;color:#64748b;letter-spacing:0.1em;margin-bottom:8px;">
            AI ANALYST — BACKEND-DERIVED NARRATIVE
        </div>
    """, unsafe_allow_html=True)

    # Location and timestamp
    st.markdown(f"""
    **📍 Location**: `{location}` &nbsp;·&nbsp; **🕐 As of**: `{timestamp}`
    &nbsp;·&nbsp; **Pipeline**: `{pipeline_status}`
    """)

    # Temperature narrative
    if temp is not None:
        if temp > 38:
            temp_narrative = f"🌡️ **Extreme heat** — temperature is critically elevated at **{temp:.1f}°C**, significantly above comfortable thresholds."
        elif temp > 33:
            temp_narrative = f"🌡️ **High heat** — temperature at **{temp:.1f}°C** poses heat stress risk."
        elif temp < 10:
            temp_narrative = f"❄️ **Cool conditions** — temperature at **{temp:.1f}°C** may affect outdoor activities."
        else:
            temp_narrative = f"🌡️ Temperature is **{temp:.1f}°C**, within moderate range."
        st.markdown(f"> {temp_narrative}")

    # Humidity narrative
    if humidity is not None:
        if humidity > 85:
            hum_narrative = f"💧 **Very high humidity** ({humidity:.0f}%) — wet-bulb heat stress risk is elevated."
        elif humidity < 30:
            hum_narrative = f"🌵 **Low humidity** ({humidity:.0f}%) — fire-weather or drought conditions possible."
        else:
            hum_narrative = f"💧 Humidity at **{humidity:.0f}%** — comfortable range."
        st.markdown(f"> {hum_narrative}")

    # Air quality narrative
    if aqi is not None:
        if aqi > 200:
            aq_narrative = f"🌫️ **Hazardous air quality** — AQI {aqi:.0f}. PM2.5: {pm25:.1f}µg/m³. Outdoor exposure strongly discouraged." if pm25 else f"🌫️ **Hazardous air** — AQI {aqi:.0f}."
        elif aqi > 100:
            aq_narrative = f"🌫️ **Unhealthy air** — AQI {aqi:.0f}. Sensitive groups should limit outdoor activity."
        elif aqi > 50:
            aq_narrative = f"🌫️ **Moderate air quality** — AQI {aqi:.0f}. Generally acceptable."
        else:
            aq_narrative = f"✅ **Good air quality** — AQI {aqi:.0f}."
        st.markdown(f"> {aq_narrative}")

    # Anomaly narrative
    if n_anomalies > 0:
        anomaly_features = [a.get("feature", a.get("variable", "unknown"))
                            for a in anomaly_list if a.get("is_anomaly")]
        st.markdown(f"> ⚡ **{n_anomalies} statistical anomalies** detected in: `{'`, `'.join(anomaly_features[:5])}`.")
    else:
        st.markdown("> ✅ All monitored variables are within expected statistical ranges. No anomalies detected.")

    # Risk narrative
    if overall_risk_level not in ("UNKNOWN", "NORMAL"):
        st.markdown(
            f"> 🛡️ **Climate Risk**: `{overall_risk_level}` (score: **{overall_risk_score:.0f}/100**). "
            f"{risk.get('explanation', '') if isinstance(risk, dict) else ''}"
        )
    else:
        st.markdown(f"> ✅ Climate risk level: **{overall_risk_level}** — conditions are manageable.")

    # Impact narrative
    if n_critical_impacts > 0:
        critical_sectors = [i.get("sector") for i in impacts_list if i.get("severity") in ("CRITICAL", "HIGH")]
        st.markdown(
            f"> 💥 **{n_critical_impacts} high/critical sector impacts** — affected sectors: `{'`, `'.join(critical_sectors[:4])}`."
        )

    # Forecast narrative
    if forecast_list:
        st.markdown(f"> 🔮 **24-hour forecast available** — {len(forecast_list)} horizon steps from backend ML model.")
    else:
        st.markdown("> ⚠️ No 24-hour forecast data in this pipeline run.")

    st.markdown("</div>", unsafe_allow_html=True)

    st.caption("""
    🤖 **Note**: This narrative is auto-derived from the real backend ClimateState produced by
    `LiveClimatePipeline`. No language model or synthetic data was used to generate this content.
    All values shown are direct readings from the pipeline output.
    """)
