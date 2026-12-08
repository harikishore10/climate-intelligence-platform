"""Risk Center page — powered by real ClimateState risk_assessment."""
import streamlit as st
import pandas as pd
from ui.components import section_header, risk_gauge_card, glass_metric
from ui.charts import plot_risk_gauge, COLORS
import plotly.graph_objects as go


def render_risk_page(state):
    """Render Risk Center page from backend risk_assessment data."""
    section_header(
        "Climate Risk Center",
        "Backend multi-hazard risk assessment: heat · flood · drought · air quality"
    )

    risk = state["risk"]

    if not isinstance(risk, dict) or not risk:
        st.warning("""
        ⚠️ **No risk assessment data available** in this ClimateState.

        The backend risk assessment module may not have been able to compute
        risk scores due to insufficient features or a DEGRADED pipeline state.
        """)
        return

    # Overall score banner
    overall_score = risk.get("overall_score", 0)
    overall_level = risk.get("overall_level", "UNKNOWN")
    explanation = risk.get("explanation", "")
    recommendations = risk.get("recommendations", [])

    level_color_map = {
        "CRITICAL": "#ff4444", "HIGH": "#ff6b35", "MODERATE": "#ffaa00",
        "LOW": "#00d4ff", "NORMAL": "#00ff88", "UNKNOWN": "#64748b"
    }
    lvl_color = level_color_map.get(overall_level, "#64748b")

    st.markdown(f"""
    <div class="glass-card" style="padding:20px 28px;margin-bottom:24px;border:1px solid {lvl_color}33;">
        <div style="display:flex;justify-content:space-between;align-items:center;">
            <div>
                <div style="font-size:0.75rem;color:#94a3b8;letter-spacing:0.08em;margin-bottom:4px;">COMPOSITE CLIMATE RISK INDEX</div>
                <div style="font-size:2.5rem;font-weight:900;font-family:'JetBrains Mono';color:{lvl_color};">{overall_score:.1f} <span style="font-size:1rem;">/ 100</span></div>
                <div style="font-size:0.85rem;color:#94a3b8;margin-top:4px;">{explanation}</div>
            </div>
            <div style="text-align:right;">
                <span style="background:{lvl_color}22;color:{lvl_color};padding:8px 18px;border-radius:8px;font-weight:700;font-size:1.1rem;border:1px solid {lvl_color}55;">{overall_level}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Per-hazard risk gauges
    risks_dict = risk.get("risks", {})
    if not risks_dict:
        st.info("No per-hazard breakdown available.")
    else:
        tab_gauges, tab_breakdown, tab_recs = st.tabs(
            ["📊 Risk Gauges", "🔍 Hazard Breakdown", "📝 Recommendations"]
        )

        with tab_gauges:
            cols = st.columns(min(len(risks_dict), 4) or 4)
            hazard_icons = {
                "heat": "🔥", "flood": "🌊", "drought": "🍂",
                "air": "🌫️", "storm": "⛈️", "airquality": "🌫️",
            }
            for idx, (haz_key, haz_data) in enumerate(risks_dict.items()):
                if not isinstance(haz_data, dict):
                    continue
                with cols[idx % len(cols)]:
                    label = haz_data.get("hazard", haz_key).title()
                    score = haz_data.get("score", 0)
                    icon = hazard_icons.get(haz_key.lower().replace("risk","").strip(), "🛡️")
                    fig_g = plot_risk_gauge(score, title=f"{icon} {label}", height=220)
                    st.plotly_chart(fig_g, use_container_width=True)
                    level = haz_data.get("level", "UNKNOWN")
                    level_c = level_color_map.get(level, "#64748b")
                    st.markdown(
                        f"<div style='text-align:center;font-size:0.8rem;color:{level_c};font-weight:700;margin-top:-8px;'>{level}</div>",
                        unsafe_allow_html=True
                    )

        with tab_breakdown:
            rows = []
            for haz_key, haz_data in risks_dict.items():
                if not isinstance(haz_data, dict):
                    continue
                rows.append({
                    "Hazard": haz_data.get("hazard", haz_key).title(),
                    "Score": haz_data.get("score", 0),
                    "Level": haz_data.get("level", "—"),
                    "Confidence": haz_data.get("confidence", "—"),
                    "Contributing Factors": ", ".join(haz_data.get("contributing_factors", [])),
                    "Trend": haz_data.get("trend", "—"),
                })
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            # Radar/bar chart of all hazard scores
            if rows:
                all_hazards = [r["Hazard"] for r in rows]
                all_scores = [r["Score"] for r in rows]
                fig_bar = go.Figure(go.Bar(
                    x=all_hazards, y=all_scores,
                    marker_color=["#ff4444" if s >= 60 else ("#ffaa00" if s >= 40 else "#00d4ff")
                                  for s in all_scores],
                    text=[f"{s:.0f}" for s in all_scores],
                    textposition="auto",
                ))
                fig_bar.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(family="Inter, sans-serif", color="#94a3b8"),
                    title="Hazard Risk Score Comparison",
                    height=320,
                    yaxis=dict(range=[0, 100], gridcolor="rgba(255,255,255,0.05)"),
                )
                st.plotly_chart(fig_bar, use_container_width=True)

        with tab_recs:
            if recommendations:
                for rec in recommendations:
                    if isinstance(rec, str):
                        st.markdown(f"- {rec}")
                    elif isinstance(rec, dict):
                        st.markdown(f"- **{rec.get('hazard','').title()}**: {rec.get('recommendation', rec)}")
            else:
                st.info("No recommendations generated for current risk level.")
