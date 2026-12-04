"""Data reliability, freshness & pipeline health status HUD component."""

from __future__ import annotations

from typing import Any, Dict, Optional
import streamlit as st


def render_status_hud(
    state_dict: Dict[str, Any],
    source_type: str,
    status_msg: str,
    api_url: str,
) -> None:
    """Render top data freshness badge, provider health, and degraded/partial state alerts."""
    meta = state_dict.get("metadata") or {}
    status_code = meta.get("status", "UNKNOWN").upper()
    ts_str = meta.get("timestamp", "N/A")
    created_at = meta.get("created_at", "N/A")
    model_ver = meta.get("model_version", "1.0.0")
    loc = meta.get("location", "Location")

    # Top Status Bar Metrics
    col1, col2, col3, col4, col5 = st.columns([2, 2, 2, 2, 2])

    with col1:
        st.metric("Location", loc)

    with col2:
        if status_code == "FRESH":
            st.markdown('**Pipeline Status**: <span style="background:#DCFCE7;color:#166534;padding:3px 10px;border-radius:12px;font-weight:700;font-size:12px;">🟢 FRESH</span>', unsafe_allow_html=True)
        elif status_code == "PARTIAL":
            st.markdown('**Pipeline Status**: <span style="background:#FEF9C3;color:#854D0E;padding:3px 10px;border-radius:12px;font-weight:700;font-size:12px;">🟡 PARTIAL</span>', unsafe_allow_html=True)
        else:
            st.markdown('**Pipeline Status**: <span style="background:#FEE2E2;color:#991B1B;padding:3px 10px;border-radius:12px;font-weight:700;font-size:12px;">🔴 DEGRADED</span>', unsafe_allow_html=True)

    with col3:
        st.metric("Data Source", f"{source_type}")

    with col4:
        st.metric("Last Updated", ts_str[:19] if len(ts_str) >= 19 else ts_str)

    with col5:
        st.metric("Model Version", model_ver)

    # Informative Banners
    if source_type == "LIVE_API":
        st.toast(f"Connected to Live FastAPI Backend: {api_url}", icon="🟢")
    elif source_type == "FALLBACK_FIXTURE":
        st.warning(f"⚠️ **Offline Fallback Active**: {status_msg}")

    if status_code == "PARTIAL":
        st.info(
            "🟡 **PARTIAL DATA STATE**: Some environmental data sources (e.g. air quality sensors) were unavailable. "
            "Available intelligence is still being displayed."
        )
    elif status_code == "DEGRADED":
        risk_info = state_dict.get("risk_assessment") or {}
        explanation = risk_info.get("explanation", "Live weather ingestion failed.")
        st.error(
            f"🔴 **DEGRADED PIPELINE STATE**: Live data could not be fully retrieved. "
            f"Some intelligence is unavailable. Cause: {explanation}"
        )
