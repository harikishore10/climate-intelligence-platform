"""System Health page — shows pipeline status, API health, and data freshness."""
import streamlit as st
from ui.components import section_header, glass_metric
from data.api_client import fetch_health
import json
from datetime import datetime


def render_health_page(state, api_base_url="http://127.0.0.1:8000"):
    """Render System Health page with live API health check."""
    section_header(
        "System Health & Diagnostics",
        "FastAPI backend status, pipeline integrity, and data freshness"
    )

    metadata = state["metadata"]
    pipeline_status = state["pipeline_status"]
    source_type = state["source_type"]
    status_msg = state["status_msg"]

    # ── API Health Check ───────────────────────────────────────────────────
    section_header("Backend API Health")

    if st.button("🔄 Re-check API Health", type="secondary"):
        st.cache_data.clear()

    health_data, health_status = fetch_health(api_base_url)

    if health_data:
        st.success(f"🟢 FastAPI backend is **ONLINE** at `{api_base_url}`")
        col1, col2, col3 = st.columns(3)
        with col1:
            glass_metric("API Status", health_data.get("status", "—"), icon="🌐")
        with col2:
            glass_metric("Version", health_data.get("version", "—"), icon="🔖")
        with col3:
            glass_metric("Env", health_data.get("environment", "—"), icon="⚙️")

        with st.expander("Full health response"):
            st.json(health_data)
    else:
        st.error(f"🔴 **API Offline**: {health_status}")
        st.info("""
        To start the backend:
        ```
        py -m uvicorn src.api.app:app --reload --port 8000
        ```
        """)

    st.markdown("<br>", unsafe_allow_html=True)

    # ── ClimateState Metadata ──────────────────────────────────────────────
    section_header("Pipeline State Metadata")

    status_color_map = {"FRESH": "#00ff88", "PARTIAL": "#ffaa00", "DEGRADED": "#ff4444", "UNKNOWN": "#64748b"}
    pipeline_color = status_color_map.get(pipeline_status, "#64748b")

    st.markdown(f"""
    <div class="glass-card" style="padding:16px 24px;margin-bottom:16px;border-left:3px solid {pipeline_color};">
        <div style="display:flex;justify-content:space-between;">
            <div>
                <div style="font-size:0.75rem;color:#94a3b8;letter-spacing:0.08em;margin-bottom:4px;">PIPELINE STATUS</div>
                <div style="font-size:1.4rem;font-weight:800;font-family:'JetBrains Mono';color:{pipeline_color};">{pipeline_status}</div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.75rem;color:#94a3b8;">Data Source</div>
                <div style="font-size:0.9rem;color:#e2e8f0;font-weight:600;">{source_type.replace('_',' ')}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if status_msg:
        st.warning(f"⚠️ {status_msg}")

    # Metadata fields
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        glass_metric("Location", metadata.get("location", "—"), icon="📍")
    with col2:
        ts = metadata.get("timestamp", "—")
        glass_metric("Last Observation", ts[:19] if len(str(ts)) >= 19 else str(ts), icon="🕐")
    with col3:
        glass_metric("Created At", metadata.get("created_at", "—")[:19], icon="📅")
    with col4:
        glass_metric("Model Version", metadata.get("model_version", "—"), icon="🤖")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Data Freshness ────────────────────────────────────────────────────
    section_header("Data Freshness")
    ts_str = metadata.get("timestamp", "")
    if ts_str:
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            now_utc = datetime.utcnow()
            age_minutes = (now_utc - ts.replace(tzinfo=None)).total_seconds() / 60
            if age_minutes < 5:
                st.success(f"✅ Data is **fresh** — {age_minutes:.1f} minutes old.")
            elif age_minutes < 60:
                st.warning(f"⚠️ Data is **{age_minutes:.0f} minutes** old.")
            else:
                st.error(f"🔴 Data is **stale** — {age_minutes/60:.1f} hours old.")
            glass_metric("Data Age", f"{age_minutes:.1f} min", icon="⏱️")
        except Exception:
            st.info(f"Last timestamp: `{ts_str}`")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── Full ClimateState Raw View ─────────────────────────────────────────
    with st.expander("🔍 Full ClimateState Raw JSON"):
        raw_state = {
            "metadata": state["metadata"],
            "observation": state["observation"],
            "baseline": state["baseline"],
            "forecast_24h_count": len(state["forecast_list"]),
            "anomaly_results_count": len(state["anomaly_list"]),
            "risk_assessment_summary": {
                "overall_score": state["risk"].get("overall_score") if isinstance(state["risk"], dict) else None,
                "overall_level": state["risk"].get("overall_level") if isinstance(state["risk"], dict) else None,
            },
            "impact_assessment_summary": {
                "overall_impact_level": state["impact"].get("overall_impact_level") if isinstance(state["impact"], dict) else None,
                "impacts_count": len(state["impact"].get("impacts", [])) if isinstance(state["impact"], dict) else 0,
            },
        }
        st.json(raw_state)
