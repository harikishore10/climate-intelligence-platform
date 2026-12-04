"""Central configuration — API keys and provider settings for live weather ingestion."""

from __future__ import annotations

# ---------------------------------------------------------------------------
# OpenWeatherMap — https://openweathermap.org/api
# Two keys are registered for round-robin / failover use.
# ---------------------------------------------------------------------------
OPENWEATHERMAP_KEY1: str = "d17ae8f2e3f2eb695688e29c71f4eaf9"
OPENWEATHERMAP_KEY2: str = "8f22da59a2b5f83f41099b8a28e4519b"

# Base URL for OpenWeatherMap current-weather endpoint
OWM_BASE_URL: str = "https://api.openweathermap.org/data/2.5/weather"

# ---------------------------------------------------------------------------
# WeatherAPI.com — https://www.weatherapi.com/
# ---------------------------------------------------------------------------
WEATHERAPI_KEY: str = "4c48f570523c49049b9135453261108"
WEATHERAPI_BASE_URL: str = "https://api.weatherapi.com/v1/current.json"

# ---------------------------------------------------------------------------
# Tomorrow.io — https://www.tomorrow.io/weather-api/
# ---------------------------------------------------------------------------
TOMORROW_IO_KEY: str = "YV93K9pmxRrsQIijoUZcgVWHTQxhlddZ"
TOMORROW_IO_BASE_URL: str = "https://api.tomorrow.io/v4/weather/realtime"

# ---------------------------------------------------------------------------
# Open-Meteo — https://open-meteo.com/ (free, no key needed, ultimate fallback)
# ---------------------------------------------------------------------------
OPEN_METEO_BASE_URL: str = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_AQ_BASE_URL: str = "https://air-quality-api.open-meteo.com/v1/air-quality"

# ---------------------------------------------------------------------------
# Provider priority order for the MultiProviderWeatherAdapter
# Each entry: (provider_name, url, api_key_or_None)
# ---------------------------------------------------------------------------
WEATHER_PROVIDER_CHAIN: list = [
    ("OpenWeatherMap-Key1", OWM_BASE_URL, OPENWEATHERMAP_KEY1),
    ("OpenWeatherMap-Key2", OWM_BASE_URL, OPENWEATHERMAP_KEY2),
    ("WeatherAPI.com", WEATHERAPI_BASE_URL, WEATHERAPI_KEY),
    ("Tomorrow.io", TOMORROW_IO_BASE_URL, TOMORROW_IO_KEY),
    ("Open-Meteo", OPEN_METEO_BASE_URL, None),
]

# ---------------------------------------------------------------------------
# Ingestion settings
# ---------------------------------------------------------------------------
DEFAULT_TIMEOUT_SECONDS: float = 10.0
DEFAULT_MAX_AGE_HOURS: float = 3.0
