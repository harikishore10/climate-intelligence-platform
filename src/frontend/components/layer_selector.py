"""Layer selector component for NASA Vital Signs style navigation."""

from __future__ import annotations

from typing import Dict, List, Tuple

LAYER_CATEGORIES: Dict[str, List[Tuple[str, str, str]]] = {
    "Atmospheric": [
        ("temperature", "Temperature", "°C"),
        ("humidity", "Humidity", "%"),
        ("pressure", "Pressure", "hPa"),
        ("wind_speed", "Wind Speed", "km/h"),
        ("wind_direction", "Wind Direction", "°"),
        ("rainfall", "Rainfall / Precipitation", "mm"),
    ],
    "Air Quality": [
        ("aqi", "Air Quality Index (AQI)", "AQI"),
        ("pm25", "PM2.5 Concentration", "µg/m³"),
        ("pm10", "PM10 Concentration", "µg/m³"),
        ("ozone", "Ozone (O3)", "µg/m³"),
    ],
    "Land / Water": [
        ("soil_moisture", "Soil Moisture", "m³/m³"),
        ("sst", "Sea Surface Temperature", "°C"),
        ("water_storage", "Water Storage Anomaly", "%"),
    ],
    "AI Intelligence": [
        ("anomaly_temp", "Temperature Anomaly", "Z-Score"),
        ("anomaly_rainfall", "Rainfall Anomaly", "Z-Score"),
        ("anomaly_humidity", "Humidity Anomaly", "Z-Score"),
        ("anomaly_aqi", "Air Quality Anomaly", "Z-Score"),
        ("anomaly_overall", "Overall Anomaly Score", "0-100"),
    ],
    "Forecast Layers": [
        ("forecast_temp", "Temperature Forecast (XGBoost)", "°C"),
        ("forecast_humidity", "Humidity Forecast Trajectory", "%"),
        ("forecast_rainfall", "Precipitation Forecast", "mm"),
        ("forecast_wind", "Wind Speed Forecast", "km/h"),
    ],
    "Hazard Risks": [
        ("risk_heat", "Heat Risk Assessment", "0-100"),
        ("risk_flood", "Flood Risk Assessment", "0-100"),
        ("risk_drought", "Drought Risk Assessment", "0-100"),
        ("risk_overall", "Overall Climate Risk", "0-100"),
    ],
    "Sector Impacts": [
        ("impact_agriculture", "Agriculture Impact", "Severity"),
        ("impact_water", "Water Resources", "Severity"),
        ("impact_energy", "Energy Grid", "Severity"),
        ("impact_infrastructure", "Infrastructure", "Severity"),
        ("impact_transport", "Transport Networks", "Severity"),
        ("impact_public_health", "Public Health", "Severity"),
        ("impact_ecosystems", "Ecosystems", "Severity"),
        ("impact_outdoor", "Outdoor Activity", "Severity"),
    ],
}
