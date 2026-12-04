"""Impact Assessment page — powered by real ClimateState impact_assessment."""
import streamlit as st
import pandas as pd
from ui.components import section_header, glass_metric


def render_impact_page(state):
    """Render Impact Assessment page from backend impact_assessment data."""
    section_header(
        "Sector Impact Assessment",
        "Backend multi-sector climate impact analysis"
    )

    impact = state["impact"]

    if not isinstance(impact, dict) or not impact:
        st.warning("""
        ⚠️ **No impact assessment data available** in this ClimateState.

        This usually means the risk assessment upstream produced no data
        or the pipeline ran in a DEGRADED state. Check System Health.
        """)
        return

    overall_level = impact.get("overall_impact_level", "UNKNOWN")
    summary = impact.get("summary", "")
    impacts_list = impact.get("impacts", [])

    level_color_map = {
        "CRITICAL": "#ff4444", "HIGH": "#ff6b35", "MODERATE": "#ffaa00",
        "LOW": "#00d4ff", "NORMAL": "#00ff88", "UNKNOWN": "#64748b"
    }
    lvl_color = level_color_map.get(overall_level, "#64748b")

    # Overall impact banner
    st.markdown(f"""
    <div class="glass-card" style="padding:20px 28px;margin-bottom:24px;border:1px solid {lvl_color}33;">
        <div style="display:flex;justify-content:space-between;align-items:center;">
            <div>
                <div style="font-size:0.75rem;color:#94a3b8;letter-spacing:0.08em;margin-bottom:4px;">OVERALL IMPACT SEVERITY</div>
                <div style="font-size:0.9rem;color:#e2e8f0;max-width:560px;line-height:1.5;">{summary}</div>
            </div>
            <div>
                <span style="background:{lvl_color}22;color:{lvl_color};padding:8px 18px;border-radius:8px;font-weight:700;font-size:1.1rem;border:1px solid {lvl_color}55;">
                    {overall_level}
                </span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if not impacts_list:
        st.info("No per-sector impact breakdown available in this ClimateState.")
        return

    # Sector tabs
    sectors = list({imp.get("sector", "General") for imp in impacts_list})
    tab_all, tab_filter = st.tabs(["📋 All Sectors", "🔍 Filter by Sector"])

    with tab_all:
        for imp in impacts_list:
            sector = imp.get("sector", "Unknown")
            hazard = imp.get("hazard", "—")
            severity = imp.get("severity", "—")
            description = imp.get("impact_description", imp.get("description", "—"))
            affected_vars = ", ".join(imp.get("affected_variables", []))
            adaptation = imp.get("adaptation_measures", [])

            sev_color = level_color_map.get(severity, "#64748b")

            st.markdown(f"""
            <div class="glass-card" style="padding:14px 20px;margin-bottom:10px;border-left:3px solid {sev_color};">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <div>
                        <span style="font-weight:700;color:#e2e8f0;">{sector}</span>
                        <span style="font-size:0.75rem;color:#64748b;margin-left:12px;">hazard: {hazard}</span>
                    </div>
                    <span style="color:{sev_color};font-weight:700;font-size:0.85rem;">{severity}</span>
                </div>
                <div style="font-size:0.82rem;color:#94a3b8;">{description}</div>
                {f'<div style="font-size:0.72rem;color:#64748b;margin-top:4px;">Affected: {affected_vars}</div>' if affected_vars else ''}
            </div>
            """, unsafe_allow_html=True)

            if adaptation:
                with st.expander(f"📌 Adaptation Measures — {sector}"):
                    for measure in adaptation:
                        st.markdown(f"- {measure}")

    with tab_filter:
        selected_sector = st.selectbox("Select Sector", sectors)
        filtered = [i for i in impacts_list if i.get("sector", "") == selected_sector]
        if filtered:
            df = pd.DataFrame([{
                "Hazard": i.get("hazard", "—"),
                "Severity": i.get("severity", "—"),
                "Description": i.get("impact_description", i.get("description", "—")),
            } for i in filtered])
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No impacts for selected sector.")
