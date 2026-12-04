"""Reusable UI components for Climate Intelligence Platform."""
import streamlit as st
from datetime import datetime


def render_header(location="Global Earth System", pipeline_status="UNKNOWN", source_type="UNKNOWN"):
    """Render the platform header bar with live pipeline status."""
    now = datetime.now()
    status_dot = "status-dot-online" if pipeline_status == "FRESH" else "status-dot-offline"
    src_label = "LIVE API" if source_type == "LIVE_API" else ("DEMO FIXTURE" if source_type == "FALLBACK_FIXTURE" else "ERROR")
    st.markdown(f"""
    <div class="header-bar">
        <div>
            <div class="header-title">CLIMATE INTELLIGENCE</div>
            <div class="header-subtitle">Environmental Monitoring &amp; Climate Risk Platform — {location}</div>
        </div>
        <div style="text-align:right;">
            <div class="header-status">
                <span class="{status_dot}"></span> {pipeline_status} &nbsp;|&nbsp; {src_label}
            </div>
            <div style="font-family:'JetBrains Mono',monospace;font-size:0.65rem;color:#475569;margin-top:4px;">
                {now.strftime('%d %b %Y  •  %H:%M:%S UTC')}
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_footer(data_status="UNKNOWN", model_status="UNKNOWN", last_update=None, model_version="1.0.0"):
    """Render the platform footer bar."""
    if last_update is None:
        last_update = datetime.now().strftime('%H:%M:%S')
    status_color = "online" if data_status == "FRESH" else ("degraded" if data_status == "DEGRADED" else "online")
    st.markdown(f"""
    <div class="footer-bar">
        <div class="footer-item">
            <span class="label">Pipeline Status</span>
            <span class="value {status_color}">● {data_status}</span>
        </div>
        <div class="footer-item">
            <span class="label">Data Source</span>
            <span class="value {('online' if model_status == 'ONLINE' else 'degraded')}">● {model_status}</span>
        </div>
        <div class="footer-item">
            <span class="label">Last Inference</span>
            <span class="value">{last_update}</span>
        </div>
        <div class="footer-item">
            <span class="label">Model</span>
            <span class="value">v{model_version}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


def section_header(title, subtitle=""):
    """Render a styled section header."""
    sub_html = f'<span style="color:#475569;font-weight:400;margin-left:8px;font-size:0.65rem;letter-spacing:0.02em;">{subtitle}</span>' if subtitle else ""
    st.markdown(f'<div class="section-header">{title}{sub_html}</div>', unsafe_allow_html=True)


def glass_metric(label, value, unit="", delta=None, delta_color="cyan", icon=""):
    """Render a glassmorphic metric card using HTML."""
    delta_html = ""
    if delta is not None:
        d_color = {"cyan": "#00d4ff", "green": "#00ff88", "amber": "#ffaa00", "red": "#ff4444"}.get(delta_color, "#94a3b8")
        arrow = "▲" if delta > 0 else "▼" if delta < 0 else "●"
        delta_html = f'<div style="font-family:\'JetBrains Mono\',monospace;font-size:0.75rem;color:{d_color};margin-top:6px;">{arrow} {abs(delta):.1f}{unit}</div>'

    icon_html = f'<span style="font-size:1.2rem;margin-right:6px;">{icon}</span>' if icon else ""

    st.markdown(f"""
    <div class="glass-card" style="min-height:120px;">
        <div style="font-size:0.7rem;font-weight:600;text-transform:uppercase;letter-spacing:0.1em;color:#64748b;margin-bottom:10px;">
            {icon_html}{label}
        </div>
        <div style="font-family:'JetBrains Mono',monospace;font-size:1.9rem;font-weight:800;color:#e2e8f0;line-height:1;">
            {value}<span style="font-size:0.85rem;color:#64748b;font-weight:400;margin-left:4px;">{unit}</span>
        </div>
        {delta_html}
    </div>
    """, unsafe_allow_html=True)


def risk_gauge_card(title, score, icon="", level=None):
    """Render a risk gauge card using backend-provided level (NORMAL/LOW/MODERATE/HIGH/CRITICAL)."""
    # Use backend-provided level if available; otherwise derive from score
    if level and level.upper() in ("CRITICAL", "HIGH", "MODERATE", "LOW", "NORMAL"):
        level = level.upper()
        color_map = {"CRITICAL": "#ff4444", "HIGH": "#ff6b35", "MODERATE": "#ffaa00",
                     "LOW": "#00d4ff", "NORMAL": "#00ff88"}
        bg_map    = {"CRITICAL": "rgba(255,68,68,0.12)", "HIGH": "rgba(255,107,53,0.12)",
                     "MODERATE": "rgba(255,170,0,0.12)", "LOW": "rgba(0,212,255,0.12)",
                     "NORMAL": "rgba(0,255,136,0.12)"}
        color = color_map[level]
        bg = bg_map[level]
    elif score >= 80:
        level, color, bg = "CRITICAL", "#ff4444", "rgba(255,68,68,0.12)"
    elif score >= 60:
        level, color, bg = "HIGH", "#ff6b35", "rgba(255,107,53,0.12)"
    elif score >= 40:
        level, color, bg = "MODERATE", "#ffaa00", "rgba(255,170,0,0.12)"
    elif score >= 20:
        level, color, bg = "LOW", "#00d4ff", "rgba(0,212,255,0.12)"
    else:
        level, color, bg = "NORMAL", "#00ff88", "rgba(0,255,136,0.12)"

    st.markdown(f"""
    <div class="risk-gauge-card">
        <div class="risk-title">{icon} {title}</div>
        <div class="risk-score" style="color:{color};">{score}</div>
        <div class="risk-max">/ 100</div>
        <div class="risk-level" style="color:{color};background:{bg};border:1px solid {color}33;">
            {level}
        </div>
    </div>
    """, unsafe_allow_html=True)


def anomaly_badge(severity):
    """Return an HTML anomaly badge."""
    class_map = {"HIGH": "badge-high", "MODERATE": "badge-moderate", "LOW": "badge-low", "NORMAL": "badge-normal"}
    css_class = class_map.get(severity.upper(), "badge-normal")
    return f'<span class="badge {css_class}">{severity}</span>'


def status_indicator(name, status="ONLINE"):
    """Render a system health status indicator."""
    if status.upper() == "ONLINE":
        dot_class = "status-dot-online"
        status_class = "online"
    elif status.upper() == "DEGRADED":
        dot_class = "status-dot-offline"
        status_class = "degraded"
    else:
        dot_class = "status-dot-offline"
        status_class = "offline"

    st.markdown(f"""
    <div class="health-item">
        <div class="service-name">{name}</div>
        <div class="service-status {status_class}">
            <span class="{dot_class}"></span> {status}
        </div>
    </div>
    """, unsafe_allow_html=True)


def anomaly_badge(severity: str) -> str:
    """Return an HTML badge string for anomaly severity (no st call — returns HTML)."""
    sev = (severity or "").upper()
    color_map = {
        "CRITICAL": "#ff4444", "HIGH": "#ff6b35", "MODERATE": "#ffaa00",
        "LOW": "#00d4ff", "NORMAL": "#00ff88",
    }
    color = color_map.get(sev, "#64748b")
    return (
        f'<span style="background:{color}22;color:{color};padding:2px 8px;'
        f'border-radius:4px;font-size:0.72rem;font-weight:700;border:1px solid {color}44;">'
        f'{sev}</span>'
    )


def sector_impact_card(title, icon, risk_level, impacts):
    """Render an impact sector card."""
    # Use canonical risk levels: NORMAL LOW MODERATE HIGH CRITICAL
    color_map = {
        "CRITICAL": "#ff4444", "HIGH": "#ff6b35", "MODERATE": "#ffaa00",
        "LOW": "#00d4ff", "NORMAL": "#00ff88",
    }
    color = color_map.get(risk_level.upper(), "#94a3b8")
    impact_items = "".join([f'<div class="impact-item">{item}</div>' for item in impacts])

    st.markdown(f"""
    <div class="sector-card">
        <div class="sector-title">{icon} {title}</div>
        <div class="sector-risk" style="color:{color};">Risk: {risk_level}</div>
        <div style="font-size:0.7rem;font-weight:600;color:#64748b;text-transform:uppercase;letter-spacing:0.06em;margin-bottom:8px;">Potential Impact</div>
        <div class="sector-impact">{impact_items}</div>
    </div>
    """, unsafe_allow_html=True)


def render_ai_response(sections):
    """Render AI analyst response with structured sections."""
    html = '<div class="ai-response">'
    for title, content in sections:
        html += f'<div class="section-title">{title}</div>'
        html += f'<div style="font-size:0.85rem;color:#cbd5e1;margin-bottom:8px;">{content}</div>'
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)
