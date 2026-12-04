"""Forecast page — powered by real 24-hour forecast from ClimateState.forecast_24h."""
import streamlit as st
import pandas as pd
from ui.components import section_header, glass_metric
from ui.charts import plot_time_series, COLORS


def render_forecast_page(state):
    """Render Forecast page from backend 24-hour forecast data."""
    section_header(
        "24-Hour Climate Forecast",
        "ML model predictions from backend XGBoost/RandomForest ensemble"
    )

    df_forecast = state["df_forecast"]
    forecast_list = state["forecast_list"]
    obs = state["observation"]

    if df_forecast.empty:
        st.warning("""
        ⚠️ **No forecast data available** in this ClimateState.

        Possible reasons:
        - Pipeline ran in DEGRADED mode
        - Insufficient historical data for feature engineering
        - Feature engineering step was skipped

        → Check System Health page for pipeline diagnostics.
        """)
        return

    available_vars = [
        c for c in df_forecast.columns
        if not c.endswith("_lower") and not c.endswith("_upper")
        and c not in ("horizon_step", "timestamp", "hour_ahead")
    ]

    if not available_vars:
        st.warning("Forecast data exists but no numeric fields are available for charting.")
        st.json(forecast_list[:3])
        return

    # Variable selector
    selected_var = st.selectbox("Forecast Variable", available_vars)

    col1, col2, col3 = st.columns(3)
    if selected_var in df_forecast.columns:
        col_data = df_forecast[selected_var].dropna()
        if not col_data.empty:
            with col1:
                glass_metric("Next Hour", f"{col_data.iloc[0]:.2f}", icon="🔮")
            with col2:
                glass_metric("24h Peak", f"{col_data.max():.2f}", icon="⬆️")
            with col3:
                glass_metric("24h Trough", f"{col_data.min():.2f}", icon="⬇️")

    st.markdown("<br>", unsafe_allow_html=True)

    # Forecast time series chart
    tab_chart, tab_table = st.tabs(["📈 Forecast Chart", "📋 Full Data Table"])

    with tab_chart:
        # Use index as x-axis (horizon_step = hours ahead)
        fig = plot_time_series(
            df_forecast,
            columns=[selected_var],
            title=f"24-Hour Forecast — {selected_var.replace('_', ' ').title()}",
            colors=[COLORS["purple"]],
            height=400,
        )
        # Update x-axis label
        fig.update_xaxes(title_text="Hours Ahead")
        st.plotly_chart(fig, use_container_width=True)

        # Overlay current obs value if available
        current_obs_val = obs.get(selected_var)
        if current_obs_val is not None:
            st.caption(f"📍 **Current observed {selected_var}**: `{current_obs_val:.2f}`")

    with tab_table:
        display_cols = ["horizon_step"] if "horizon_step" in df_forecast.columns else []
        display_cols += available_vars[:8]
        st.dataframe(
            df_forecast[[c for c in display_cols if c in df_forecast.columns or c == df_forecast.index.name]],
            use_container_width=True,
        )

    # Disclaimer
    st.markdown("""
    <div class="glass-card" style="padding:12px 16px;margin-top:16px;border:1px solid rgba(168,85,247,0.2);">
        <span style="font-size:0.75rem;color:#64748b;">
        🔮 <b>Note</b>: Forecast produced by backend ML pipeline (XGBoost/RandomForest).
        Horizon steps represent <b>hours ahead</b> from last observation.
        Confidence bounds are shown when available from the backend.
        </span>
    </div>
    """, unsafe_allow_html=True)
