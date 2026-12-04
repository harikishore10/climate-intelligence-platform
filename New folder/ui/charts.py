"""Plotly chart factories with consistent dark theme for Climate Intelligence Platform."""
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
import pandas as pd

# ── Common Layout ─────────────────────────────────────────────
CHART_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color="#94a3b8", size=11),
    margin=dict(l=40, r=20, t=40, b=40),
    legend=dict(
        bgcolor="rgba(0,0,0,0)",
        bordercolor="rgba(0,212,255,0.1)",
        borderwidth=1,
        font=dict(color="#94a3b8", size=10),
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="center",
        x=0.5,
    ),
    xaxis=dict(
        gridcolor="rgba(255,255,255,0.04)",
        zerolinecolor="rgba(255,255,255,0.06)",
        linecolor="rgba(255,255,255,0.06)",
        tickfont=dict(size=10),
    ),
    yaxis=dict(
        gridcolor="rgba(255,255,255,0.04)",
        zerolinecolor="rgba(255,255,255,0.06)",
        linecolor="rgba(255,255,255,0.06)",
        tickfont=dict(size=10),
    ),
    hoverlabel=dict(
        bgcolor="#1e293b",
        bordercolor="rgba(0,212,255,0.2)",
        font=dict(family="JetBrains Mono, monospace", size=11, color="#e2e8f0"),
    ),
    hovermode="x unified",
)

COLORS = {
    "cyan": "#00d4ff",
    "green": "#00ff88",
    "amber": "#ffaa00",
    "red": "#ff4444",
    "purple": "#a855f7",
    "blue": "#3b82f6",
    "pink": "#ec4899",
    "teal": "#14b8a6",
}

COLOR_SEQUENCE = ["#00d4ff", "#00ff88", "#ffaa00", "#a855f7", "#ff4444", "#3b82f6", "#ec4899", "#14b8a6"]


def _apply_layout(fig, title="", height=400):
    """Apply the common dark layout to a figure."""
    fig.update_layout(
        **CHART_LAYOUT,
        title=dict(text=title, font=dict(size=13, color="#e2e8f0", family="Inter, sans-serif"), x=0, xanchor="left") if title else {},
        height=height,
    )
    return fig


def hex_to_rgba(hex_str, opacity=0.1):
    """Convert 6-character hex color string to rgba() format for Plotly compatibility."""
    if not isinstance(hex_str, str):
        return f"rgba(0,212,255,{opacity})"
    clean_hex = hex_str.lstrip('#')
    if len(clean_hex) >= 6:
        try:
            r = int(clean_hex[0:2], 16)
            g = int(clean_hex[2:4], 16)
            b = int(clean_hex[4:6], 16)
            return f"rgba({r},{g},{b},{opacity})"
        except ValueError:
            pass
    return f"rgba(0,212,255,{opacity})"


def plot_time_series(df, columns, title="", colors=None, height=400):
    """Multi-line time series chart."""
    fig = go.Figure()
    if colors is None:
        colors = COLOR_SEQUENCE

    for i, col in enumerate(columns):
        if col in df.columns:
            color = colors[i % len(colors)]
            fig.add_trace(go.Scatter(
                x=df.index if isinstance(df.index, pd.DatetimeIndex) else df.get("time", df.index),
                y=df[col],
                name=col.replace("_", " ").title(),
                line=dict(color=color, width=2),
                mode="lines",
                fill="tozeroy" if len(columns) == 1 else None,
                fillcolor=hex_to_rgba(color, 0.1) if len(columns) == 1 else None,
            ))

    return _apply_layout(fig, title, height)


def plot_forecast(historical_df, forecast_df, variable, title="", height=420):
    """Historical + forecast chart with NOW marker and confidence band."""
    fig = go.Figure()

    # Historical
    fig.add_trace(go.Scatter(
        x=historical_df.index,
        y=historical_df[variable],
        name="Historical",
        line=dict(color="#00d4ff", width=2),
        mode="lines",
    ))

    # Confidence band (if available)
    if f"{variable}_upper" in forecast_df.columns and f"{variable}_lower" in forecast_df.columns:
        fig.add_trace(go.Scatter(
            x=forecast_df.index.tolist() + forecast_df.index.tolist()[::-1],
            y=forecast_df[f"{variable}_upper"].tolist() + forecast_df[f"{variable}_lower"].tolist()[::-1],
            fill="toself",
            fillcolor="rgba(168,85,247,0.1)",
            line=dict(color="rgba(0,0,0,0)"),
            name="Confidence Band",
            showlegend=True,
        ))

    # Forecast
    fig.add_trace(go.Scatter(
        x=forecast_df.index,
        y=forecast_df[variable],
        name="Forecast",
        line=dict(color="#a855f7", width=2, dash="dot"),
        mode="lines",
    ))

    # NOW marker
    if len(historical_df) > 0:
        now_x = historical_df.index[-1]
        now_y = historical_df[variable].iloc[-1]
        fig.add_vline(x=now_x, line=dict(color="#ffaa00", width=1, dash="dash"), opacity=0.5)
        fig.add_annotation(
            x=now_x, y=now_y,
            text="NOW", showarrow=True, arrowhead=2,
            font=dict(color="#ffaa00", size=10, family="JetBrains Mono"),
            arrowcolor="#ffaa00",
            ax=0, ay=-30,
        )

    return _apply_layout(fig, title, height)


def plot_anomaly(df, baseline_values, anomaly_mask, variable, title="", height=400):
    """Values with baseline and anomalous points highlighted."""
    fig = go.Figure()

    time_col = df.index if isinstance(df.index, pd.DatetimeIndex) else df.get("time", df.index)

    # Baseline
    fig.add_trace(go.Scatter(
        x=time_col, y=baseline_values,
        name="Baseline",
        line=dict(color="#64748b", width=1.5, dash="dash"),
        mode="lines",
    ))

    # Actual values
    fig.add_trace(go.Scatter(
        x=time_col, y=df[variable],
        name="Actual",
        line=dict(color="#00d4ff", width=2),
        mode="lines",
    ))

    # Anomalous points
    anomaly_times = time_col[anomaly_mask]
    anomaly_values = df[variable][anomaly_mask]
    fig.add_trace(go.Scatter(
        x=anomaly_times, y=anomaly_values,
        name="Anomaly",
        mode="markers",
        marker=dict(color="#ff4444", size=10, symbol="diamond",
                    line=dict(color="#ff4444", width=1)),
    ))

    return _apply_layout(fig, title, height)


def plot_actual_vs_baseline(actual_series, baseline_mean, baseline_upper, baseline_lower, title="", height=400):
    """Current vs historical baseline with range shading."""
    fig = go.Figure()
    time_col = actual_series.index

    # Historical range
    fig.add_trace(go.Scatter(
        x=time_col.tolist() + time_col.tolist()[::-1],
        y=baseline_upper.tolist() + baseline_lower.tolist()[::-1],
        fill="toself",
        fillcolor="rgba(100,116,139,0.1)",
        line=dict(color="rgba(0,0,0,0)"),
        name="Historical Range",
    ))

    # Historical baseline
    fig.add_trace(go.Scatter(
        x=time_col, y=baseline_mean,
        name="Historical Baseline",
        line=dict(color="#64748b", width=1.5, dash="dash"),
        mode="lines",
    ))

    # Actual
    fig.add_trace(go.Scatter(
        x=time_col, y=actual_series,
        name="Current",
        line=dict(color="#00d4ff", width=2.5),
        mode="lines",
    ))

    return _apply_layout(fig, title, height)


def plot_risk_gauge(score, title="", height=250):
    """Semicircular gauge chart for risk score."""
    if score >= 70:
        color = "#ff4444"
    elif score >= 50:
        color = "#ffaa00"
    elif score >= 30:
        color = "#00d4ff"
    else:
        color = "#00ff88"

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title=dict(text=title, font=dict(size=12, color="#94a3b8")),
        number=dict(font=dict(size=36, color=color, family="JetBrains Mono")),
        gauge=dict(
            axis=dict(range=[0, 100], tickwidth=1, tickcolor="#334155",
                      tickfont=dict(size=9, color="#475569")),
            bar=dict(color=color, thickness=0.7),
            bgcolor="rgba(255,255,255,0.02)",
            borderwidth=1,
            bordercolor="rgba(0,212,255,0.1)",
            steps=[
                dict(range=[0, 30], color="rgba(0,255,136,0.06)"),
                dict(range=[30, 50], color="rgba(0,212,255,0.06)"),
                dict(range=[50, 70], color="rgba(255,170,0,0.06)"),
                dict(range=[70, 100], color="rgba(255,68,68,0.06)"),
            ],
            threshold=dict(line=dict(color="#e2e8f0", width=2), thickness=0.8, value=score),
        ),
    ))

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#94a3b8"),
        height=height,
        margin=dict(l=30, r=30, t=50, b=10),
    )
    return fig


def plot_trend_sparkline(series, color="#00d4ff", height=80):
    """Compact inline trend sparkline."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        y=series, mode="lines",
        line=dict(color=color, width=1.5),
        fill="tozeroy",
        fillcolor=hex_to_rgba(color, 0.15),
        showlegend=False,
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=0, r=0, t=0, b=0),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        hovermode=False,
    )
def plot_dual_axis(df, col1, col2, name1="", name2="", color1="#00d4ff", color2="#00ff88", title="", height=400):
    """Dual-axis time series for temperature + rainfall overlay."""
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df.index, y=df[col1],
        name=name1 or col1.replace("_", " ").title(),
        line=dict(color=color1, width=2),
        yaxis="y",
    ))

    fig.add_trace(go.Bar(
        x=df.index, y=df[col2],
        name=name2 or col2.replace("_", " ").title(),
        marker_color=hex_to_rgba(color2, 0.4),
        yaxis="y2",
    ))

    layout = {**CHART_LAYOUT}
    layout["yaxis2"] = dict(
        overlaying="y", side="right",
        gridcolor="rgba(0,0,0,0)",
        tickfont=dict(size=10, color=color2),
        title=dict(text=name2, font=dict(color=color2, size=10)),
    )
    layout["yaxis"]["title"] = dict(text=name1, font=dict(color=color1, size=10))

    fig.update_layout(**layout, height=height,
                      title=dict(text=title, font=dict(size=13, color="#e2e8f0")) if title else {})
    return fig


def plot_2d_climate_map(scope="world", title="Global Climate Risk & Anomaly 2D Map", height=500):
    """
    Renders a 2D world/regional climate risk choropleth map matching the NASA dark aesthetic
    with yellow triangle markers for active anomaly/telemetry hotspots.
    """
    # Sample world country risk data (ISO-3 codes) matching the red/coral/blue palette in user reference
    country_data = {
        "USA": 65, "CAN": 25, "BRA": 88, "ARG": 42, "IND": 78, "CHN": 70,
        "RUS": 15, "AUS": 62, "DEU": 55, "FRA": 48, "ESP": 82, "ZAF": 58,
        "EGY": 68, "SAU": 74, "IDN": 52, "JPN": 35, "GBR": 40, "MEX": 60,
        "COL": 76, "PER": 50, "NGA": 80, "KEN": 72, "DZA": 75, "SDN": 85,
        "KAZ": 30, "TUR": 62, "IRN": 69, "PAK": 75, "THA": 58, "VNM": 62,
    }
    
    df_map = pd.DataFrame(list(country_data.items()), columns=["iso_alpha", "risk_index"])
    
    fig = go.Figure()

    # 1. Country Choropleth Layer matching reference image palette
    fig.add_trace(go.Choropleth(
        locations=df_map["iso_alpha"],
        z=df_map["risk_index"],
        colorscale=[
            [0.0, "#1d3557"],   # Deep dark blue
            [0.2, "#457b9d"],   # Medium blue
            [0.4, "#f1faee"],   # Soft cream / light blue
            [0.6, "#e63946"],   # Soft coral red
            [0.8, "#a81c3c"],   # Deep crimson red
            [1.0, "#540b0e"],   # Dark maroon red
        ],
        showscale=True,
        marker_line_color="rgba(15, 23, 42, 0.7)",
        marker_line_width=0.6,
        colorbar=dict(
            title=dict(text="Risk Index", font=dict(color="#94a3b8", size=10)),
            tickfont=dict(color="#94a3b8", size=9),
            len=0.7,
            thickness=12,
            x=1.01,
        ),
        hovertemplate="<b>%{location}</b><br>Climate Risk Score: %{z}/100<extra></extra>",
    ))

    # 2. Yellow Triangle Station / Anomaly Markers matching reference image
    # Concentrated in North America West Coast, India, Japan, Pacific as shown in user screenshot
    station_lats = [
        37.77, 34.05, 47.60, 40.71, 39.73, 32.71, 45.51, 36.16, 33.44, 38.58,  # US West / Interior
        11.01, 13.08, 12.97, 28.61, 19.07,                                    # India (Coimbatore, Chennai, etc.)
        35.67, 13.44, 15.18                                                   # Japan / Pacific islands
    ]
    station_lons = [
        -122.41, -118.24, -122.33, -74.00, -104.99, -117.16, -122.67, -115.13, -112.07, -121.49,
        76.95, 80.27, 77.59, 77.20, 72.87,
        139.65, 144.79, 145.77
    ]
    station_names = [
        "Station US-CA-01 (High Anomaly)", "Station US-CA-02 (High Anomaly)", "Station US-WA-01",
        "Station US-NY-01", "Station US-CO-01", "Station US-CA-03", "Station US-OR-01",
        "Station US-NV-01", "Station US-AZ-01", "Station US-CA-04",
        "Coimbatore Primary Telemetry (34.2°C Anomaly)", "Chennai Coastal Station",
        "Bengaluru Urban Station", "New Delhi Monitoring Node", "Mumbai Marine Telemetry",
        "Tokyo Bay Sensor Array", "Guam Pacific Station", "Saipan Telemetry Node"
    ]

    fig.add_trace(go.Scattergeo(
        lat=station_lats,
        lon=station_lons,
        mode="markers",
        marker=dict(
            symbol="triangle-up",
            size=9,
            color="#ffc107",
            line=dict(color="#ffffff", width=0.6)
        ),
        name="Active Telemetry / Anomaly Hotspots",
        text=station_names,
        hovertemplate="<b>▲ %{text}</b><extra></extra>",
    ))

    # 3. Geo layout configuration matching the dark oval frame in user's image
    geo_config = dict(
        showcoastlines=True, coastlinecolor="rgba(255,255,255,0.12)",
        showland=True, landcolor="#111827",
        showocean=True, oceancolor="#090d16",
        showlakes=True, lakecolor="#090d16",
        showcountries=True, countrycolor="rgba(255,255,255,0.08)",
        bgcolor="rgba(0,0,0,0)",
        framecolor="rgba(255,255,255,0.18)",
        framewidth=1.2,
    )

    if scope == "india" or scope == "asia":
        geo_config["projection_type"] = "mercator"
        geo_config["center"] = dict(lat=20.59, lon=78.96)
        geo_config["projection_scale"] = 4.2
    else:
        geo_config["projection_type"] = "mollweide"  # Creates the exact oval 2D world map frame as shown in screenshot

    fig.update_geos(**geo_config)

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#94a3b8", size=11),
        margin=dict(l=10, r=10, t=40, b=10),
        title=dict(text=title, font=dict(size=14, color="#e2e8f0", family="Inter, sans-serif"), x=0, xanchor="left") if title else {},
        height=height,
        legend=dict(
            bgcolor="rgba(10,14,26,0.8)",
            bordercolor="rgba(0,212,255,0.15)",
            borderwidth=1,
            font=dict(color="#e2e8f0", size=10),
            orientation="h",
            yanchor="bottom",
            y=0.01,
            xanchor="left",
            x=0.01,
        )
    )

    return fig


