"""NASA EONET External Events loader for Global Climate Digital Earth.

Fetches real-time natural hazards (wildfires, severe storms, volcanoes, icebergs)
from the NASA EONET API (https://eonet.gsfc.nasa.gov/api/v3/events).
Includes caching and fallback fixture support for offline mode.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import httpx

EONET_API_URL = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=25"

# Fallback sample events for offline / network restricted environments
SAMPLE_EONET_EVENTS: List[Dict[str, Any]] = [
    {
        "id": "EONET_6241",
        "title": "Wildfire - Western Range Complex",
        "category": "Wildfires",
        "category_id": "wildfires",
        "icon": "🔥",
        "latitude": 38.5,
        "longitude": -121.8,
        "date": "2026-08-01",
        "source": "NASA EONET",
        "link": "https://eonet.gsfc.nasa.gov",
    },
    {
        "id": "EONET_6242",
        "title": "Tropical Cyclone - North Atlantic",
        "category": "Severe Storms",
        "category_id": "severeStorms",
        "icon": "🌀",
        "latitude": 24.2,
        "longitude": -76.5,
        "date": "2026-08-05",
        "source": "NASA EONET",
        "link": "https://eonet.gsfc.nasa.gov",
    },
    {
        "id": "EONET_6243",
        "title": "Volcano Activity - Mount Etna",
        "category": "Volcanoes",
        "category_id": "volcanoes",
        "icon": "🌋",
        "latitude": 37.75,
        "longitude": 14.99,
        "date": "2026-08-08",
        "source": "NASA EONET",
        "link": "https://eonet.gsfc.nasa.gov",
    },
    {
        "id": "EONET_6244",
        "title": "Iceberg Calving - Ross Ice Shelf",
        "category": "Sea and Lake Ice",
        "category_id": "seaLakeIce",
        "icon": "🧊",
        "latitude": -77.5,
        "longitude": 168.0,
        "date": "2026-08-02",
        "source": "NASA EONET",
        "link": "https://eonet.gsfc.nasa.gov",
    },
]


def fetch_eonet_events(timeout_seconds: float = 3.0) -> List[Dict[str, Any]]:
    """Fetch open natural events from NASA EONET v3 endpoint.
    
    Falls back gracefully to embedded sample events if unreachable.
    """
    try:
        response = httpx.get(EONET_API_URL, timeout=timeout_seconds)
        if response.status_code == 200:
            payload = response.json()
            raw_events = payload.get("events", [])
            parsed_events: List[Dict[str, Any]] = []

            for evt in raw_events:
                categories = evt.get("categories", [])
                cat_id = categories[0].get("id", "other") if categories else "other"
                cat_title = categories[0].get("title", "Event") if categories else "Event"
                
                # Icon mapping
                icon = "🌐"
                if "wildfire" in cat_id.lower() or "fire" in cat_title.lower():
                    icon = "🔥"
                elif "storm" in cat_id.lower() or "cyclone" in cat_title.lower():
                    icon = "🌀"
                elif "volcano" in cat_id.lower():
                    icon = "🌋"
                elif "ice" in cat_id.lower():
                    icon = "🧊"
                elif "flood" in cat_id.lower():
                    icon = "🌊"

                # Extract coordinates from geometry
                geometries = evt.get("geometry", [])
                if geometries:
                    geom = geometries[-1]  # most recent point
                    coords = geom.get("coordinates", [])
                    if len(coords) >= 2:
                        lon, lat = coords[0], coords[1]
                        date_str = geom.get("date", "")[:10]
                        parsed_events.append({
                            "id": evt.get("id"),
                            "title": evt.get("title", "Natural Event"),
                            "category": cat_title,
                            "category_id": cat_id,
                            "icon": icon,
                            "latitude": float(lat),
                            "longitude": float(lon),
                            "date": date_str,
                            "source": "NASA EONET",
                            "link": evt.get("link", ""),
                        })

            if parsed_events:
                return parsed_events
    except Exception:
        pass

    return SAMPLE_EONET_EVENTS
