"""Anomaly Detection page — powered by real ClimateState anomaly_results."""
import streamlit as st
import pandas as pd
from ui.components import section_header, anomaly_badge


def render_anomalies_page(state):
    """Render Anomaly Detection page from backend anomaly results."""
    section_header(
        "Anomaly Detection",
        "ML-detected anomalies from backend IsolationForest & Z-Score ensemble"
    )

    anomaly_list = state["anomaly_list"]
    df_anomaly = state["df_anomaly"]
    obs = state["observation"]

    if not anomaly_list:
        st.success("✅ **No anomalies detected** in current pipeline run. All environmental features are within expected statistical ranges.")
        return

    # Summary banner
    n_anomalies = sum(1 for a in anomaly_list if a.get("is_anomaly", False))
    total = len(anomaly_list)

    st.markdown(f"""
    <div class="glass-card" style="padding:16px 24px;margin-bottom:24px;border:1px solid {'rgba(255,68,68,0.3)' if n_anomalies>0 else 'rgba(0,255,136,0.2)'};">
        <div style="display:flex;justify-content:space-between;align-items:center;">
            <div>
                <div style="font-size:0.75rem;color:#94a3b8;letter-spacing:0.08em;">ANOMALY DETECTION RESULTS</div>
                <div style="font-size:1.4rem;font-weight:800;font-family:'JetBrains Mono';color:{'#ff4444' if n_anomalies>0 else '#00ff88'};">
                    {n_anomalies} / {total} features anomalous
                </div>
            </div>
            <div style="font-size:2rem;">{'🚨' if n_anomalies>0 else '✅'}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    tab_table, tab_detail = st.tabs(["📋 Summary Table", "🔍 Feature Detail"])

    with tab_table:
        rows = []
        for a in anomaly_list:
            feature = a.get("feature", a.get("variable", "Unknown"))
            is_anom = a.get("is_anomaly", False)
            z_score = a.get("z_score", a.get("score"))
            severity = a.get("severity", "—")
            method = a.get("detection_method", a.get("method", "—"))
            deviation = a.get("deviation", "—")
            rows.append({
                "Feature": feature,
                "Anomalous": "⚡ YES" if is_anom else "✓ No",
                "Severity": severity,
                "Z-Score": f"{z_score:.3f}" if isinstance(z_score, (int, float)) else str(z_score),
                "Method": method,
                "Deviation": deviation,
            })

        df_display = pd.DataFrame(rows)
        st.dataframe(
            df_display.style.apply(_color_anomaly_rows, axis=1),
            use_container_width=True,
            hide_index=True,
        )

    with tab_detail:
        # Select a specific anomaly for detail
        anomaly_features = [a.get("feature", a.get("variable", "Unknown")) for a in anomaly_list]
        selected_feature = st.selectbox("Select feature to inspect", anomaly_features)
        matched = next((a for a in anomaly_list
                        if a.get("feature", a.get("variable", "")) == selected_feature), None)
        if matched:
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Raw Detection Data (from backend):**")
                st.json(matched)
            with col2:
                st.markdown("**Current Observation Value:**")
                field = selected_feature.lower().replace(" ", "_")
                current = obs.get(field, obs.get("pm25" if "pm2.5" in field.lower() else field))
                if current is not None:
                    st.metric(f"Current {selected_feature}", current)
                else:
                    st.info("Observation field not directly mappable.")


def _color_anomaly_rows(row):
    """Colour anomaly rows red, normal rows green."""
    if "⚡ YES" in str(row.get("Anomalous", "")):
        return ["background-color: rgba(255,68,68,0.08)"] * len(row)
    return ["background-color: rgba(0,255,136,0.04)"] * len(row)
