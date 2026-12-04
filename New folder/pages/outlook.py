"""Long-Term Climate Context page.

Note: The backend does not produce long-term projections (multi-year).
This page shows the backend's baseline statistics as historical context,
clearly labelled as BASELINE DATA, not forecasts or projections.
"""
import streamlit as st
import pandas as pd
from ui.components import section_header, glass_metric


def render_outlook_page(state):
    """Render Long-Term Climate Context page from backend baseline data."""
    section_header(
        "Long-Term Climate Context",
        "Historical baseline statistics — NOT a future projection or simulation"
    )

    st.info("""
    📊 **About this page**: The Climate AI backend provides multi-year **historical baseline
    statistics** used to detect anomalies and compute risk scores. These statistics (mean,
    percentiles, standard deviation) represent the **historical norm** for the selected
    location — they are derived from real observed data, not ML projections.

    For a 24-hour forecast, see the **Forecast** page.
    """)

    baseline = state["baseline"]
    obs = state["observation"]

    if not baseline:
        st.warning("⚠️ No baseline statistics available in this ClimateState. This data is computed during pipeline execution.")
        return

    overall = baseline.get("overall", {})
    monthly = baseline.get("monthly", {})
    meta = baseline.get("metadata", {})

    # Metadata
    if meta:
        col1, col2, col3 = st.columns(3)
        with col1:
            glass_metric("Training Records", str(meta.get("training_records", "—")), icon="📁")
        with col2:
            glass_metric("Baseline Start", str(meta.get("start_date", "—")), icon="📅")
        with col3:
            glass_metric("Baseline End", str(meta.get("end_date", "—")), icon="📅")
        st.markdown("<br>", unsafe_allow_html=True)

    # Overall statistics table
    section_header("Historical Baseline Statistics", "Per-variable statistical profiles")

    baseline_rows = []
    for var_name, var_stats in overall.items():
        if isinstance(var_stats, dict):
            row = {"Variable": var_name}
            row.update({k.upper(): f"{v:.3f}" for k, v in var_stats.items()
                        if isinstance(v, (int, float))})
            current_val = obs.get(var_name)
            if current_val is not None:
                row["Current"] = f"{current_val:.2f}"
                mean = var_stats.get("mean")
                std = var_stats.get("std")
                if mean is not None and std is not None and std > 0:
                    row["Z-Score"] = f"{(current_val - mean) / std:+.2f}"
            baseline_rows.append(row)

    if baseline_rows:
        st.dataframe(pd.DataFrame(baseline_rows), use_container_width=True, hide_index=True)

    # Monthly breakdown
    if monthly:
        st.markdown("<br>", unsafe_allow_html=True)
        section_header("Seasonal Baseline (Monthly)")

        available_fields = list(overall.keys()) if overall else []
        if available_fields:
            chosen_field = st.selectbox("Select field", available_fields)
            month_rows = []
            for month_key in sorted(monthly.keys(), key=lambda x: int(x)):
                month_data = monthly[month_key]
                if isinstance(month_data, dict):
                    field_data = month_data.get(chosen_field, month_data)
                    if isinstance(field_data, dict):
                        month_rows.append({
                            "Month": _month_name(month_key),
                            "Mean": field_data.get("mean"),
                            "Std": field_data.get("std"),
                            "P10": field_data.get("p10"),
                            "P25": field_data.get("p25"),
                            "P50": field_data.get("p50"),
                            "P75": field_data.get("p75"),
                            "P90": field_data.get("p90"),
                        })
            if month_rows:
                st.dataframe(pd.DataFrame(month_rows), use_container_width=True, hide_index=True)


def _month_name(m):
    names = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
             7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
    return names.get(int(m), str(m))
