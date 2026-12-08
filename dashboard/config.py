"""Central configuration for Climate Intelligence Platform."""

# ── API ────────────────────────────────────────────────────────
DEFAULT_API_URL = "http://127.0.0.1:8000"

# ── Location presets (name -> (lat, lon, label)) ───────────────
PRESET_LOCATIONS = {
    "Coimbatore, India":        (11.0168, 76.9558, "Coimbatore"),
    "Bangalore, India":         (12.9716, 77.5946, "Bangalore"),
    "New Delhi, India":         (28.6139, 77.2090, "New Delhi"),
    "San Francisco, USA":       (37.7749, -122.4194, "San Francisco"),
    "New York, USA":            (40.7128, -74.0060, "New York"),
    "London, UK":               (51.5074, -0.1278, "London"),
    "Tokyo, Japan":             (35.6762, 139.6503, "Tokyo"),
    "Custom":                   (0.0, 0.0, "CustomLocation"),
}

# ── Risk severity level → colour map ──────────────────────────
# Uses ONLY the canonical backend levels: NORMAL LOW MODERATE HIGH CRITICAL
RISK_LEVEL_COLORS = {
    "CRITICAL": "#ff4444",
    "HIGH":     "#ff6b35",
    "MODERATE": "#ffaa00",
    "LOW":      "#00d4ff",
    "NORMAL":   "#00ff88",
    "UNKNOWN":  "#64748b",
}

RISK_LEVEL_BG = {
    "CRITICAL": "rgba(255,68,68,0.15)",
    "HIGH":     "rgba(255,107,53,0.15)",
    "MODERATE": "rgba(255,170,0,0.15)",
    "LOW":      "rgba(0,212,255,0.15)",
    "NORMAL":   "rgba(0,255,136,0.15)",
    "UNKNOWN":  "rgba(100,116,139,0.15)",
}

# ── Navigation ─────────────────────────────────────────────────
PAGES = [
    ("🌍", "Overview"),
    ("📡", "Live Monitoring"),
    ("📈", "Trends"),
    ("⚠️", "Anomalies"),
    ("🔮", "Forecast"),
    ("🛡️", "Risk Center"),
    ("💥", "Impact"),
    ("📜", "Long-Term Context"),
    ("🤖", "AI Analyst"),
    ("⚙️", "System Health"),
]

# ── Variables ──────────────────────────────────────────────────
WEATHER_VARIABLES = {
    "temperature":   {"unit": "°C",       "label": "Temperature",   "icon": "🌡️"},
    "humidity":      {"unit": "%",        "label": "Humidity",      "icon": "💧"},
    "rainfall":      {"unit": "mm",       "label": "Rainfall",      "icon": "🌧️"},
    "wind_speed":    {"unit": "km/h",     "label": "Wind Speed",    "icon": "💨"},
    "pressure":      {"unit": "hPa",      "label": "Pressure",      "icon": "🔵"},
    "aqi":           {"unit": "",         "label": "AQI",           "icon": "🌫️"},
    "pm25":          {"unit": "µg/m³",    "label": "PM2.5",         "icon": "🔬"},
    "pm10":          {"unit": "µg/m³",    "label": "PM10",          "icon": "🧱"},
    "soil_moisture": {"unit": "m³/m³",   "label": "Soil Moisture",  "icon": "🌱"},
}
