"""Global Climate Digital Earth — Streamlit Frontend Application.

NASA Eyes on the Earth / Vital Signs inspired 3D Digital Earth Interface
for the Climate AI Intelligence Platform.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple
import pandas as pd
import streamlit as st

from src.frontend.client import fetch_climate_state
from src.frontend.globe_component import render_globe
from src.frontend.components.eonet_events import fetch_eonet_events
from src.frontend.components.layer_selector import LAYER_CATEGORIES
from src.frontend.components.legend import render_dynamic_legend
from src.frontend.components.info_panel import render_observation_and_baseline_panel
from src.frontend.components.forecast_panel import render_forecast_panel
from src.frontend.components.anomaly_panel import render_anomaly_panel
from src.frontend.components.risk_panel import render_risk_panel
from src.frontend.components.impact_panel import render_impact_panel
from src.frontend.components.status_panel import render_status_hud

# Page configuration
st.set_page_config(
    page_title="Global Climate Digital Earth — Climate AI",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Dark Space Theme Aesthetics
st.markdown(
    """
    <style>
    .stApp {
        background-color: #000511;
        color: #DCEEFF;
    }
    header[data-testid="stHeader"] {
        background: rgba(0, 5, 17, 0.85);
        backdrop-filter: blur(10px);
    }
    div[data-testid="stSidebar"] {
        background-color: #040D21;
        border-right: 1px solid rgba(0, 212, 255, 0.2);
    }
    
    .hero-title {
        font-size: 2.2rem;
        font-weight: 800;
        letter-spacing: 0.02em;
        background: linear-gradient(135deg, #00D4FF 0%, #3BFFB0 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    .hero-sub {
        font-size: 1.0rem;
        color: #7BA3C8;
        margin-bottom: 1.2rem;
    }
    
    div[data-testid="stMetric"] {
        background: rgba(15, 23, 42, 0.7);
        border: 1px solid rgba(59, 130, 246, 0.25);
        border-radius: 8px;
        padding: 10px 14px;
    }
    div[data-testid="stMetricLabel"] {
        color: #94A3B8 !important;
        font-size: 11px !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    div[data-testid="stMetricValue"] {
        color: #E2E8F0 !important;
        font-weight: 700 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Preset Locations
PRESET_LOCATIONS: Dict[str, Tuple[float, float]] = {
    "San Francisco, USA": (37.7749, -122.4194),
    "New York, USA": (40.7128, -74.0060),
    "London, UK": (51.5074, -0.1278),
    "Tokyo, Japan": (35.6762, 139.6503),
    "Bangalore, India": (12.9716, 77.5946),
    "Sydney, Australia": (-33.8688, 151.2093),
    "Cairo, Egypt": (30.0444, 31.2357),
    "Rio de Janeiro, Brazil": (-22.9068, -43.1729),
    "Custom Coordinates": (37.7749, -122.4194),
}

# ── Session State Initialization ─────────────────────────────────────────────
if "selected_category" not in st.session_state:
    st.session_state["selected_category"] = "Atmospheric"
if "selected_layer_key" not in st.session_state:
    st.session_state["selected_layer_key"] = "temperature"
if "selected_layer_name" not in st.session_state:
    st.session_state["selected_layer_name"] = "Temperature"
if "selected_layer_unit" not in st.session_state:
    st.session_state["selected_layer_unit"] = "°C"
if "view_mode" not in st.session_state:
    st.session_state["view_mode"] = "GLOBAL VIEW"
if "show_events" not in st.session_state:
    st.session_state["show_events"] = True
if "auto_rotate" not in st.session_state:
    st.session_state["auto_rotate"] = True

# ── Sidebar Controls ──────────────────────────────────────────────────────────
st.sidebar.markdown("<div style='font-weight:800;font-size:16px;color:#00D4FF;margin-bottom:12px;'>⚙️ DIGITAL EARTH CONTROLS</div>", unsafe_allow_html=True)

api_base_url = st.sidebar.text_input("Backend API Base URL", value="http://127.0.0.1:8000")

preset = st.sidebar.selectbox("Preset Location Focus", list(PRESET_LOCATIONS.keys()))
default_lat, default_lon = PRESET_LOCATIONS[preset]

if preset != "Custom Coordinates":
    lat_val = default_lat
    lon_val = default_lon
    location_name = preset.split(",")[0]
else:
    lat_val = st.sidebar.number_input("Latitude", min_value=-90.0, max_value=90.0, value=37.7749, step=0.01)
    lon_val = st.sidebar.number_input("Longitude", min_value=-180.0, max_value=180.0, value=-122.4194, step=0.01)
    location_name = st.sidebar.text_input("Location Name", value="CustomLocation")

st.sidebar.divider()

# Mode Switch
view_mode_choice = st.sidebar.radio(
    "Select Display Mode",
    ["GLOBAL VIEW", "LOCATION VIEW"],
    index=0 if st.session_state["view_mode"] == "GLOBAL VIEW" else 1,
)
st.session_state["view_mode"] = view_mode_choice

# Overlay Controls
st.session_state["show_events"] = st.sidebar.checkbox("NASA EONET Events Overlay", value=st.session_state["show_events"])
st.session_state["auto_rotate"] = st.sidebar.checkbox("Globe Auto-Rotation", value=st.session_state["auto_rotate"])

refresh_btn = st.sidebar.button("🔄 Refresh Backend State", type="primary", use_container_width=True)

st.sidebar.divider()

# Provider Status Panel
with st.sidebar.expander("📡 Ingestion Data Providers", expanded=False):
    st.markdown(
        """
        <div style='font-size:12px;color:#94A3B8;line-height:1.6;'>
            🟢 <b>OpenWeatherMap</b> (Primary / Ingestion)<br/>
            🟢 <b>WeatherAPI.com</b> (Secondary)<br/>
            🟢 <b>Tomorrow.io</b> (Secondary)<br/>
            🟡 <b>Open-Meteo</b> (Fallback free API)<br/>
            🔥 <b>NASA EONET v3</b> (External events)
        </div>
        """,
        unsafe_allow_html=True,
    )

# ── Main Page Header ──────────────────────────────────────────────────────────
st.markdown('<div class="hero-title">🌍 Climate AI Digital Earth</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">NASA Eyes on Earth Visual Concept · Single Source of Truth FastAPI Ingestion & XGBoost ML Pipeline</div>', unsafe_allow_html=True)

# ── Backend Data Fetching ────────────────────────────────────────────────────
state_dict, source_type, status_msg = fetch_climate_state(
    api_base_url=api_base_url,
    latitude=lat_val,
    longitude=lon_val,
    location_name=location_name,
)

if state_dict is None or "metadata" not in state_dict:
    st.error(f"❌ Failed to connect to Climate backend: {status_msg}")
    st.stop()

metadata = state_dict.get("metadata", {})
status_code = metadata.get("status", "FRESH").upper()

# Fetch external NASA EONET events
eonet_events = fetch_eonet_events() if st.session_state["show_events"] else []

# Top Status Bar HUD
render_status_hud(state_dict, source_type, status_msg or "", api_base_url)

st.divider()

# ── 1. GLOBAL 3D DIGITAL EARTH VIEW ───────────────────────────────────────────
obs_data = state_dict.get("observation") or {}
anom_data = state_dict.get("anomaly_results") or []
risk_data = state_dict.get("risk_assessment") or {}
forecast_data = state_dict.get("forecast_24h") or []

col_globe, col_side = st.columns([3, 2])

with col_side:
    st.markdown("### 🎛️ Layer Selector & Intelligence HUD")
    
    # Layer Categories Dock
    cat_names = list(LAYER_CATEGORIES.keys())
    cat_idx = cat_names.index(st.session_state["selected_category"]) if st.session_state["selected_category"] in cat_names else 0
    sel_cat = st.selectbox(
        "Select Layer Category:",
        cat_names,
        index=cat_idx,
        key="cat_selectbox",
    )
    st.session_state["selected_category"] = sel_cat

    # Layer selection inside category
    layers_in_cat = LAYER_CATEGORIES[sel_cat]
    layer_names = [l_name for _, l_name, _ in layers_in_cat]
    
    curr_l_name = st.session_state["selected_layer_name"]
    l_idx = layer_names.index(curr_l_name) if curr_l_name in layer_names else 0

    sel_layer_name = st.selectbox(
        "Select Environmental / AI Layer:",
        layer_names,
        index=l_idx,
        key="layer_selectbox",
    )
    
    # Update layer details in session state
    matched_layer = next((l for l in layers_in_cat if l[1] == sel_layer_name), layers_in_cat[0])
    l_key, _, l_unit = matched_layer
    st.session_state["selected_layer_key"] = l_key
    st.session_state["selected_layer_name"] = sel_layer_name
    st.session_state["selected_layer_unit"] = l_unit

    # Dynamic Legend
    render_dynamic_legend(l_key, sel_layer_name, l_unit)

    # Context HUD Card for Selected Layer
    st.markdown(
        f"""
        <div style="background: rgba(8, 18, 36, 0.90); border: 1px solid rgba(0, 212, 255, 0.35); border-radius: 10px; padding: 14px; margin-top: 10px;">
            <div style="font-size: 11px; font-weight: 700; color: #5F9FBF; text-transform: uppercase;">SELECTED LAYER SUMMARY</div>
            <div style="font-size: 20px; font-weight: 800; color: #00D4FF; margin: 4px 0;">{sel_layer_name}</div>
            <div style="font-size: 12px; color: #DCEEFF;">Units: <b>{l_unit}</b> · Category: <b>{sel_cat}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_globe:
    st.caption("🌐 **Interactive 3D WebGL Globe** · Drag to rotate · Scroll to zoom · Hover markers for data cards")
    render_globe(
        latitude=lat_val,
        longitude=lon_val,
        location_name=location_name,
        obs=obs_data,
        anomaly_results=anom_data,
        risk_assessment=risk_data,
        forecast_24h=forecast_data,
        eonet_events=eonet_events,
        selected_layer=st.session_state["selected_layer_key"],
        selected_layer_name=st.session_state["selected_layer_name"],
        selected_unit=st.session_state["selected_layer_unit"],
        show_events=st.session_state["show_events"],
        status_code=status_code,
        auto_rotate=st.session_state["auto_rotate"],
        height=620,
    )

st.divider()

# ── 2. GLOBAL VIEW vs LOCATION VIEW INTELLIGENCE PANELS ────────────────────────
if st.session_state["view_mode"] == "LOCATION VIEW":
    st.markdown(f"## 📌 Complete Location Intelligence: {location_name}")
    st.caption("Complete backend ClimateState breakdown including Observations, Baseline, Forecast, Anomalies, Risks, and Sector Impacts.")

    t_obs, t_base, t_fc, t_anom, t_risk, t_imp, t_events = st.tabs([
        "🌡️ Observations",
        "📊 Historical Baseline",
        "📈 24h XGBoost Forecast",
        "⚡ AI Anomalies",
        "🛡️ Hazard Risks",
        "🏢 Sector Impacts",
        "🔥 NASA Events",
    ])

    with t_obs:
        render_observation_and_baseline_panel(state_dict, location_name, lat_val, lon_val)

    with t_base:
        baseline = state_dict.get("baseline") or {}
        st.markdown("### 📊 Historical Climate Baseline Statistics")
        overall_b = baseline.get("overall") or {}
        if not overall_b:
            st.info("No historical baseline reference parameters available in state.")
        else:
            st.markdown("#### Overall Baseline Distribution Parameters")
            base_metrics = []
            for var_k, var_stats in overall_b.items():
                if isinstance(var_stats, dict):
                    base_metrics.append({
                        "Variable": var_k.capitalize(),
                        "Mean": var_stats.get("mean"),
                        "Std Dev": var_stats.get("std"),
                        "P25": var_stats.get("p25"),
                        "P50 (Median)": var_stats.get("p50"),
                        "P75": var_stats.get("p75"),
                        "P90": var_stats.get("p90"),
                    })
            if base_metrics:
                st.dataframe(pd.DataFrame(base_metrics), use_container_width=True)

            monthly_b = baseline.get("monthly") or {}
            if monthly_b:
                with st.expander("📅 View Monthly Baseline Distributions Breakdown"):
                    st.json(monthly_b)

    with t_fc:
        render_forecast_panel(state_dict)

    with t_anom:
        render_anomaly_panel(state_dict)

    with t_risk:
        render_risk_panel(state_dict)

    with t_imp:
        render_impact_panel(state_dict)

    with t_events:
        st.markdown("### 🔥 NASA EONET External Natural Events")
        if not eonet_events:
            st.info("No active natural events loaded.")
        else:
            for evt in eonet_events:
                with st.expander(f"{evt.get('icon', '🌐')} {evt.get('title')} ({evt.get('category')})"):
                    st.markdown(f"**Date**: {evt.get('date')}")
                    st.markdown(f"**Coordinates**: {evt.get('latitude'):.2f}°, {evt.get('longitude'):.2f}°")
                    st.markdown(f"**Source**: {evt.get('source')}")

else:
    # GLOBAL VIEW MODE — Layer-focused Intelligence Panel
    st.markdown(f"## 🌐 Spatial Intelligence Panel — {st.session_state['selected_layer_name']}")
    
    active_key = st.session_state["selected_layer_key"]

    if "anomaly" in active_key:
        render_anomaly_panel(state_dict)
    elif "forecast" in active_key:
        render_forecast_panel(state_dict)
    elif "risk" in active_key:
        render_risk_panel(state_dict)
    elif "impact" in active_key:
        sector_name = active_key.replace("impact_", "")
        render_impact_panel(state_dict, selected_sector=sector_name)
    else:
        render_observation_and_baseline_panel(state_dict, location_name, lat_val, lon_val)
