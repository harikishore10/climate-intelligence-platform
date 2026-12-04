"""Dynamic legend component rendering spatial scales and thresholds."""

from __future__ import annotations

import streamlit as st


def render_dynamic_legend(layer_key: str, layer_name: str, unit: str) -> None:
    """Render a dynamic color bar and legend tailored to the selected layer."""
    
    if "anomaly" in layer_key:
        st.markdown(
            f"""
            <div style="background: rgba(8, 18, 36, 0.85); border: 1px solid rgba(0, 212, 255, 0.25); border-radius: 8px; padding: 10px 14px; margin-bottom: 12px;">
                <div style="font-size: 11px; font-weight: 700; color: #00D4FF; letter-spacing: 0.08em; text-transform: uppercase;">
                    DYNAMIC LEGEND — {layer_name.upper()}
                </div>
                <div style="height: 8px; border-radius: 4px; background: linear-gradient(90deg, #3B82F6 0%, #10B981 50%, #EF4444 100%); margin: 8px 0 4px 0;"></div>
                <div style="display: flex; justify-space-between: space-between; font-size: 10px; color: #94A3B8;">
                    <span>BELOW BASELINE (-3σ)</span>
                    <span>NORMAL BASELINE (0σ)</span>
                    <span>ABOVE BASELINE (+3σ)</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif "risk" in layer_key:
        st.markdown(
            f"""
            <div style="background: rgba(8, 18, 36, 0.85); border: 1px solid rgba(0, 212, 255, 0.25); border-radius: 8px; padding: 10px 14px; margin-bottom: 12px;">
                <div style="font-size: 11px; font-weight: 700; color: #00D4FF; letter-spacing: 0.08em; text-transform: uppercase;">
                    DYNAMIC LEGEND — {layer_name.upper()}
                </div>
                <div style="height: 8px; border-radius: 4px; background: linear-gradient(90deg, #10B981 0%, #84CC16 25%, #EAB308 50%, #F97316 75%, #EF4444 100%); margin: 8px 0 4px 0;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #94A3B8;">
                    <span style="color:#10B981">NORMAL</span>
                    <span style="color:#84CC16">LOW</span>
                    <span style="color:#EAB308">MODERATE</span>
                    <span style="color:#F97316">HIGH</span>
                    <span style="color:#EF4444">CRITICAL</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif "impact" in layer_key:
        st.markdown(
            f"""
            <div style="background: rgba(8, 18, 36, 0.85); border: 1px solid rgba(0, 212, 255, 0.25); border-radius: 8px; padding: 10px 14px; margin-bottom: 12px;">
                <div style="font-size: 11px; font-weight: 700; color: #00D4FF; letter-spacing: 0.08em; text-transform: uppercase;">
                    DYNAMIC LEGEND — {layer_name.upper()}
                </div>
                <div style="height: 8px; border-radius: 4px; background: linear-gradient(90deg, #3B82F6 0%, #EAB308 50%, #EF4444 100%); margin: 8px 0 4px 0;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #94A3B8;">
                    <span>NO IMPACT</span>
                    <span>MODERATE DISRUPTION</span>
                    <span>SEVERE SECTORAL IMPACT</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    elif layer_key == "aqi":
        st.markdown(
            f"""
            <div style="background: rgba(8, 18, 36, 0.85); border: 1px solid rgba(0, 212, 255, 0.25); border-radius: 8px; padding: 10px 14px; margin-bottom: 12px;">
                <div style="font-size: 11px; font-weight: 700; color: #00D4FF; letter-spacing: 0.08em; text-transform: uppercase;">
                    DYNAMIC LEGEND — AIR QUALITY INDEX (AQI)
                </div>
                <div style="height: 8px; border-radius: 4px; background: linear-gradient(90deg, #10B981 0%, #EAB308 30%, #F97316 60%, #EF4444 100%); margin: 8px 0 4px 0;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #94A3B8;">
                    <span>GOOD (0-50)</span>
                    <span>MODERATE (51-100)</span>
                    <span>UNHEALTHY (101-200)</span>
                    <span>HAZARDOUS (>200)</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        # Environmental metric gradient
        st.markdown(
            f"""
            <div style="background: rgba(8, 18, 36, 0.85); border: 1px solid rgba(0, 212, 255, 0.25); border-radius: 8px; padding: 10px 14px; margin-bottom: 12px;">
                <div style="font-size: 11px; font-weight: 700; color: #00D4FF; letter-spacing: 0.08em; text-transform: uppercase;">
                    DYNAMIC LEGEND — {layer_name.upper()} ({unit})
                </div>
                <div style="height: 8px; border-radius: 4px; background: linear-gradient(90deg, #3B82F6 0%, #06B6D4 35%, #10B981 65%, #EF4444 100%); margin: 8px 0 4px 0;"></div>
                <div style="display: flex; justify-content: space-between; font-size: 10px; color: #94A3B8;">
                    <span>LOW MINIMUM</span>
                    <span>BASELINE MEDIAN</span>
                    <span>HIGH MAXIMUM</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
