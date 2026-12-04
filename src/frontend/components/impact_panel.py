"""Sectoral Climate Impact Assessment panel component."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import pandas as pd
import streamlit as st


def render_impact_panel(state_dict: Dict[str, Any], selected_sector: Optional[str] = None) -> None:
    """Render sector-level impact/disruption analysis."""
    st.markdown("### 🏢 Sectoral Climate Impact Assessment")
    
    # Explicit distinction reminder badge
    st.markdown(
        """
        <div style="background: rgba(30, 41, 59, 0.6); border-left: 4px solid #3B82F6; padding: 8px 14px; border-radius: 4px; margin-bottom: 12px; font-size: 12px; color: #CBD5E1;">
            <b>STAGE DISTINCTION</b>: 
            <span style="color:#60A5FA">OBSERVED</span> → 
            <span style="color:#34D399">FORECAST</span> → 
            <span style="color:#FBBF24">ANOMALY</span> → 
            <span style="color:#F87171">RISK</span> → 
            <span style="color:#C084FC">POTENTIAL IMPACT</span> 
            <br/><i style="font-size:11px;color:#94A3B8;">Potential impact represents projected sectoral vulnerability under current climate state, NOT a confirmed historical event.</i>
        </div>
        """,
        unsafe_allow_html=True,
    )

    imp_data = state_dict.get("impact_assessment")

    if not imp_data:
        st.warning("⚠️ Sectoral impact assessment data not available in current ClimateState.")
        return

    overall_lvl = imp_data.get("overall_impact_level", "UNKNOWN")
    summary_text = imp_data.get("summary", "Impact assessment completed.")

    st.markdown(f"**Overall Impact Severity**: `{overall_lvl}`")
    st.info(f"**Summary**: {summary_text}")

    impacts_list = imp_data.get("impacts", [])

    if not impacts_list:
        st.success("✅ No severe sectoral climate disruptions flagged under current conditions.")
        return

    # DataFrame Summary View
    imp_df = pd.DataFrame(impacts_list)
    st.dataframe(imp_df, use_container_width=True)

    st.markdown("#### Individual Sector Assessment Cards")
    for imp in impacts_list:
        sec = imp.get("sector", "Sector")
        haz = imp.get("hazard", "Climate Hazard")
        sev = imp.get("severity", "LOW")
        desc = imp.get("impact_description", "")
        drivers = imp.get("contributing_drivers", [])
        measures = imp.get("adaptation_measures", [])

        is_focused = bool(selected_sector and selected_sector.lower() in sec.lower())

        border_col = "#3B82F6"
        if sev == "MODERATE":
            border_col = "#EAB308"
        elif sev == "HIGH":
            border_col = "#F97316"
        elif sev == "CRITICAL":
            border_col = "#EF4444"

        with st.expander(f"📌 {sec.upper()} — Severity: {sev} ({haz.capitalize()} Hazard)", expanded=is_focused):
            st.markdown(f"**Hazard Trigger**: `{haz}`")
            st.markdown(f"**Potential Disruption**: {desc}")
            if drivers:
                st.markdown(f"**Contributing Drivers**: {', '.join(str(d) for d in drivers)}")
            if measures:
                st.markdown("**Adaptation / Mitigation Measures**:")
                for m in measures:
                    st.markdown(f"  - {m}")
