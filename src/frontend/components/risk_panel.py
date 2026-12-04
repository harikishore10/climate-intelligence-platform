"""Integrated Hazard Risk Assessment panel component."""

from __future__ import annotations

from typing import Any, Dict, Optional
import streamlit as st


def render_risk_panel(state_dict: Dict[str, Any]) -> None:
    """Render Heat, Flood, Drought, and Overall Risk assessments."""
    st.markdown("### 🛡️ Integrated Climate Hazard Risk")
    st.caption("Consuming backend rule-based and ML hazard risk scoring.")

    risk_data = state_dict.get("risk_assessment")

    if not risk_data:
        st.warning("⚠️ Risk assessment data not available in current ClimateState.")
        return

    overall_score = risk_data.get("overall_score", 0.0)
    overall_level = risk_data.get("overall_level", "NORMAL")
    explanation = risk_data.get("explanation", "Hazard evaluation completed.")
    recommendations = risk_data.get("recommendations", [])

    # Overview Card
    st.markdown(
        f"""
        <div style="background: rgba(8, 18, 36, 0.9); border: 1px solid rgba(0, 212, 255, 0.3); border-radius: 10px; padding: 16px; margin-bottom: 16px;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <span style="font-size: 11px; font-weight: 700; color: #5F9FBF; text-transform: uppercase;">OVERALL CLIMATE HAZARD SCORE</span>
                    <div style="font-size: 32px; font-weight: 800; color: #E8F4FF;">{overall_score:.1f} <span style="font-size: 16px; color: #94A3B8;">/ 100</span></div>
                </div>
                <div style="text-align: right;">
                    <span style="font-size: 11px; font-weight: 700; color: #5F9FBF; text-transform: uppercase;">SEVERITY LEVEL</span>
                    <div style="font-size: 20px; font-weight: 700; color: #00D4FF;">{overall_level}</div>
                </div>
            </div>
            <div style="margin-top: 10px; font-size: 13px; color: #DCEEFF; line-height: 1.5;">
                {explanation}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if recommendations:
        with st.expander("💡 Recommended Risk Mitigation Measures", expanded=True):
            for rec in recommendations:
                st.markdown(f"- {rec}")

    st.markdown("#### Individual Hazard Breakdown")
    risks = risk_data.get("risks", {})

    if not risks:
        st.info("No detailed hazard breakdown recorded.")
        return

    cols = st.columns(len(risks))
    for idx, (h_key, h_data) in enumerate(risks.items()):
        with cols[idx % len(cols)]:
            h_name = h_data.get("hazard", h_key).capitalize()
            score = h_data.get("score", 0.0)
            level = h_data.get("level", "NORMAL")
            factors = h_data.get("contributing_factors", [])
            expl = h_data.get("explanation", "")

            # Level color badge
            badge_color = "#10B981"
            if level == "MODERATE":
                badge_color = "#EAB308"
            elif level == "HIGH":
                badge_color = "#F97316"
            elif level == "CRITICAL":
                badge_color = "#EF4444"

            st.markdown(
                f"""
                <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid {badge_color}; border-radius: 8px; padding: 12px; margin-bottom: 10px;">
                    <div style="font-weight: 700; font-size: 15px; color: #F8FAFC;">{h_name} Risk</div>
                    <div style="font-size: 24px; font-weight: 800; color: {badge_color}; margin: 4px 0;">{score:.1f}</div>
                    <div style="font-size: 11px; font-weight: 700; color: {badge_color}; text-transform: uppercase; margin-bottom: 6px;">LEVEL: {level}</div>
                    <div style="font-size: 11px; color: #94A3B8; margin-bottom: 4px;"><b>Drivers</b>: {", ".join(factors) if factors else "None"}</div>
                    <div style="font-size: 11px; color: #CBD5E1; line-height: 1.4;">{expl}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
