"""Trends & Historical Baseline page — powered by real ClimateState baseline data."""
import streamlit as st
import pandas as pd
from ui.components import section_header, glass_metric


def render_trends_page(state):
    """Render Trends page using backend baseline statistics."""
    section_header(
        "Historical Baseline Context",
        "Backend baseline statistics: mean, std, percentiles, z-score"
    )

    baseline = state["baseline"]
    obs = state["observation"]

    if not baseline:
        st.warning("⚠️ No baseline data available in this ClimateState. The pipeline may not have computed baseline statistics.")
        return

    overall = baseline.get("overall", {})
    monthly = baseline.get("monthly", {})

    # Variable selector
    available_fields = [k for k in overall.keys() if isinstance(overall[k], dict)]
    if not available_fields:
        # Flat overall dict
        available_fields = list(overall.keys())
        st.info("Baseline is in flat format; displaying overall summary statistics.")
        st.json(overall)
        return

    variable = st.selectbox("Select Baseline Variable", available_fields)
    stats = overall.get(variable, {})

    st.markdown("<br>", unsafe_allow_html=True)

    # Baseline statistics row
    section_header("Overall Baseline Statistics", f"Field: {variable}")
    cols = st.columns(6)
    stat_keys = ["mean", "std", "min", "max", "p25", "p50", "p75", "p90", "p95", "p99"]
    display_stats = [(k, stats.get(k)) for k in stat_keys if k in stats]

    for i, (k, v) in enumerate(display_stats[:6]):
        with cols[i % 6]:
            glass_metric(k.upper(), f"{v:.2f}" if v is not None else "—", icon="📊")

    if len(display_stats) > 6:
        cols2 = st.columns(6)
        for i, (k, v) in enumerate(display_stats[6:]):
            with cols2[i % 6]:
                glass_metric(k.upper(), f"{v:.2f}" if v is not None else "—", icon="📊")

    # Current value vs baseline
    if variable in obs and obs[variable] is not None:
        current_val = obs[variable]
        mean_val = stats.get("mean")
        std_val = stats.get("std")
        st.markdown("<br>", unsafe_allow_html=True)
        section_header("Current Observation vs Baseline")
        dc1, dc2, dc3, dc4 = st.columns(4)
        with dc1:
            glass_metric("Current Value", f"{current_val:.2f}", icon="⚡")
        with dc2:
            glass_metric("Baseline Mean", f"{mean_val:.2f}" if mean_val is not None else "—", icon="📊")
        with dc3:
            if mean_val is not None:
                deviation = current_val - mean_val
                glass_metric("Deviation", f"{deviation:+.2f}", icon="🔀",
                              delta=deviation, delta_color="red" if abs(deviation) > (std_val or 1) * 2 else "green")
            else:
                glass_metric("Deviation", "—", icon="🔀")
        with dc4:
            if mean_val is not None and std_val and std_val > 0:
                z = (current_val - mean_val) / std_val
                glass_metric("Z-Score", f"{z:+.2f}", icon="🎯",
                              delta=z, delta_color="red" if abs(z) > 2 else "green")
            else:
                glass_metric("Z-Score", "—", icon="🎯")

    # Monthly baseline breakdown (if available)
    if monthly:
        st.markdown("<br>", unsafe_allow_html=True)
        section_header("Month-Wise Baseline Summary")
        rows = []
        for month_key, month_stats in sorted(monthly.items(), key=lambda x: int(x[0])):
            if isinstance(month_stats, dict):
                field_stats = month_stats.get(variable, month_stats)
                if isinstance(field_stats, dict):
                    rows.append({
                        "Month": _month_name(month_key),
                        "Mean": field_stats.get("mean"),
                        "Std": field_stats.get("std"),
                        "P25": field_stats.get("p25"),
                        "P50": field_stats.get("p50"),
                        "P75": field_stats.get("p75"),
                        "P90": field_stats.get("p90"),
                    })
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _month_name(m):
    names = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
             7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
    return names.get(int(m), str(m))
