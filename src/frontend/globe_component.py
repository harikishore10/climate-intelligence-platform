"""Interactive 3D WebGL Digital Earth component for Streamlit — NASA Eyes on Earth style.

Embeds three.js and globe.gl as inline JavaScript (read from local static files)
to render a full 3D interactive Earth visualization.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import streamlit.components.v1 as components

# Local static libraries — downloaded into src/frontend/static/
_STATIC = Path(__file__).parent / "static"
_THREE_JS   = _STATIC / "three.min.js"
_GLOBE_GL   = _STATIC / "globe.gl.min.js"

# Preset reference stations for global spatial point network
WORLD_STATIONS = [
    {"name": "San Francisco", "lat": 37.7749, "lng": -122.4194},
    {"name": "New York", "lat": 40.7128, "lng": -74.0060},
    {"name": "London", "lat": 51.5074, "lng": -0.1278},
    {"name": "Tokyo", "lat": 35.6762, "lng": 139.6503},
    {"name": "Bangalore", "lat": 12.9716, "lng": 77.5946},
    {"name": "Sydney", "lat": -33.8688, "lng": 151.2093},
    {"name": "Cairo", "lat": 30.0444, "lng": 31.2357},
    {"name": "Rio de Janeiro", "lat": -22.9068, "lng": -43.1729},
]


def _read_js(path: Path) -> str:
    """Return the JS file content, or empty string if missing."""
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def render_globe(
    latitude: float,
    longitude: float,
    location_name: str = "Location",
    obs: Optional[Dict[str, Any]] = None,
    anomaly_results: Optional[List[Dict[str, Any]]] = None,
    risk_assessment: Optional[Dict[str, Any]] = None,
    forecast_24h: Optional[List[Dict[str, Any]]] = None,
    eonet_events: Optional[List[Dict[str, Any]]] = None,
    selected_layer: str = "temperature",
    selected_layer_name: str = "Temperature",
    selected_unit: str = "°C",
    show_events: bool = True,
    status_code: str = "FRESH",
    auto_rotate: bool = True,
    height: int = 620,
) -> None:
    """Embed the interactive 3D WebGL Digital Earth into Streamlit."""
    obs = obs or {}
    anomaly_results = anomaly_results or []
    risk_assessment = risk_assessment or {}
    forecast_24h = forecast_24h or []
    eonet_events = eonet_events or []

    _has_anomaly = any(a.get("is_anomaly") or a.get("severity") in ("CRITICAL", "HIGH", "MODERATE") for a in anomaly_results)
    
    # Layer specific metric values
    temp       = obs.get("temperature", "N/A")
    humidity   = obs.get("humidity", "N/A")
    aqi        = obs.get("aqi", "N/A")
    wind_speed = obs.get("wind_speed", "N/A")
    pressure   = obs.get("pressure", "N/A")
    rainfall   = obs.get("rainfall", "N/A")
    soil_m     = obs.get("soil_moisture", "N/A")

    # Resolve active value for selected layer
    layer_display_val = f"{temp} °C"
    if selected_layer == "humidity":
        layer_display_val = f"{humidity} %"
    elif selected_layer == "pressure":
        layer_display_val = f"{pressure} hPa"
    elif selected_layer == "wind_speed":
        layer_display_val = f"{wind_speed} km/h"
    elif selected_layer == "rainfall":
        layer_display_val = f"{rainfall} mm"
    elif selected_layer == "aqi":
        layer_display_val = f"{aqi}"
    elif selected_layer == "soil_moisture":
        layer_display_val = f"{soil_m} m³/m³"
    elif "anomaly" in selected_layer:
        layer_display_val = "⚠ Anomaly Active" if _has_anomaly else "Normal Baseline"
    elif "risk" in selected_layer:
        overall_level = risk_assessment.get("overall_level", "NORMAL")
        overall_score = risk_assessment.get("overall_score", 0.0)
        layer_display_val = f"{overall_level} ({overall_score:.0f}/100)"
    elif "impact" in selected_layer:
        layer_display_val = "Sector Disruption Assessment"
    elif "forecast" in selected_layer:
        layer_display_val = "24-Hour XGBoost Projection"

    # Risk level & score
    overall_score = risk_assessment.get("overall_score", 0.0)
    overall_level = risk_assessment.get("overall_level", "NORMAL")

    # Status Badge Styling
    status_colors = {
        "FRESH": ("🟢 LIVE FRESH", "#10B981", "rgba(16,185,129,0.15)"),
        "PARTIAL": ("🟡 PARTIAL DATA", "#EAB308", "rgba(234,179,8,0.15)"),
        "DEGRADED": ("🔴 DEGRADED PIPELINE", "#EF4444", "rgba(239,68,68,0.15)"),
    }
    status_txt, status_cl, status_bg = status_colors.get(status_code, ("🟢 LIVE", "#00D4FF", "rgba(0,212,255,0.15)"))

    # Pin & Ring colors based on layer / anomaly
    pin_color = "#FF3B30" if _has_anomaly else "#00D4FF"
    ring_color = "#FF3B30" if _has_anomaly else "#3BFFB0"
    if "risk" in selected_layer:
        if overall_level in ("HIGH", "CRITICAL"):
            pin_color = "#EF4444"
            ring_color = "#EF4444"
        elif overall_level == "MODERATE":
            pin_color = "#EAB308"
            ring_color = "#EAB308"
    elif "anomaly" in selected_layer and _has_anomaly:
        pin_color = "#EF4444"
        ring_color = "#EF4444"

    # Temperature arc color
    try:
        t_val = float(temp)
        ratio = max(0.0, min(1.0, (t_val + 20) / 70))
        if ratio < 0.25:
            r, g, b = 0, int(ratio * 4 * 255), 255
        elif ratio < 0.50:
            r, g, b = 0, 255, int((1 - (ratio - 0.25) * 4) * 255)
        elif ratio < 0.75:
            r, g, b = int((ratio - 0.50) * 4 * 255), 255, 0
        else:
            r, g, b = 255, int((1 - (ratio - 0.75) * 4) * 255), 0
        arc_color = f"rgba({r},{g},{b},0.85)"
    except (TypeError, ValueError):
        arc_color = "rgba(0,212,255,0.85)"

    three_js = _read_js(_THREE_JS)
    globe_js = _read_js(_GLOBE_GL)

    timer_polyfill = r"""
(function() {
  function ClimateTimer() {
    this._clock = new THREE.Clock();
    this.deltaTime = 0;
    this.elapsedTime = 0;
  }
  ClimateTimer.prototype.update = function() {
    this.deltaTime  = this._clock.getDelta();
    this.elapsedTime = this._clock.getElapsedTime();
    return this;
  };
  ClimateTimer.prototype.getDelta = function() { return this.deltaTime; };
  ClimateTimer.prototype.getElapsed = function() { return this.elapsedTime; };
  THREE.Timer = ClimateTimer;
  THREE.__ClimateTimer = ClimateTimer;
})();
"""
    libs_ok = bool(three_js and globe_js)

    stations_json = json.dumps(WORLD_STATIONS)
    events_json = json.dumps(eonet_events if show_events else [])

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8"/>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:100%;height:{height}px;background:#000511;overflow:hidden;font-family:system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif}}
#globeViz{{width:100%;height:100%}}

#topHUD{{
  position:absolute;top:14px;left:14px;
  background:rgba(8,18,36,0.90);
  border:1px solid rgba(0,212,255,0.35);
  border-radius:12px;padding:12px 16px;
  color:#dceeff;font-size:12px;line-height:1.7;
  backdrop-filter:blur(12px);
  box-shadow:0 4px 30px rgba(0,0,0,0.7);
  min-width:250px;pointer-events:none;z-index:10;
}}
#topHUD .title{{font-size:14px;font-weight:700;color:#00D4FF;letter-spacing:.04em;margin-bottom:6px}}
#topHUD .loc{{font-size:13px;font-weight:700;color:{pin_color};margin-bottom:4px}}
#topHUD .row{{display:flex;justify-content:space-between;gap:12px}}
#topHUD .lbl{{color:#5f9fbf;font-size:11px;text-transform:uppercase;letter-spacing:.05em}}
#topHUD .val{{font-weight:600;color:#e8f4ff}}

#layerBadge{{
  position:absolute;top:14px;right:14px;
  background:rgba(8,18,36,0.90);
  border:1px solid rgba(0,212,255,0.35);
  border-radius:12px;padding:10px 16px;
  color:#00D4FF;font-size:12px;font-weight:700;letter-spacing:.06em;
  backdrop-filter:blur(10px);pointer-events:none;z-index:10;
  text-transform:uppercase;text-align:right;
}}
#layerBadge .sub{{font-size:10px;color:#94A3B8;font-weight:400;text-transform:none}}

#statusBadge{{
  position:absolute;bottom:14px;right:14px;
  background:{status_bg};border:1px solid {status_cl};color:{status_cl};
  font-size:11px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;
  padding:6px 14px;border-radius:20px;pointer-events:none;z-index:10;
}}

#legendHUD{{
  position:absolute;bottom:14px;left:14px;
  background:rgba(8,18,36,0.85);
  border:1px solid rgba(0,212,255,0.25);
  border-radius:10px;padding:8px 14px;
  color:#94A3B8;font-size:11px;
  backdrop-filter:blur(10px);pointer-events:none;z-index:10;
}}
</style>
</head>
<body>
<div id="globeViz"></div>

<div id="topHUD">
  <div class="title">🌍 GLOBAL DIGITAL EARTH</div>
  <div class="loc">📍 {location_name}</div>
  <div class="row"><span class="lbl">Latitude / Longitude</span><span class="val">{latitude:.3f}°, {longitude:.3f}°</span></div>
  <div class="row"><span class="lbl">Active Layer</span><span class="val" style="color:#00D4FF">{selected_layer_name}</span></div>
  <div class="row"><span class="lbl">Active Value</span><span class="val" style="color:#3BFFB0">{layer_display_val}</span></div>
  <div class="row"><span class="lbl">Temperature</span><span class="val">{temp} °C</span></div>
  <div class="row"><span class="lbl">Air Quality (AQI)</span><span class="val">{aqi}</span></div>
  <div class="row"><span class="lbl">Hazard Risk</span><span class="val" style="color:#F97316">{overall_level} ({overall_score:.0f}/100)</span></div>
</div>

<div id="layerBadge">
  LAYER: {selected_layer_name.upper()}
  <div class="sub">Value: {layer_display_val} · Unit: {selected_unit}</div>
</div>

<div id="statusBadge">{status_txt}</div>

<div id="legendHUD">
  📍 <b>Point Observation</b>: Single-source climate measurement<br/>
  🌐 <b>World Stations</b>: {len(WORLD_STATIONS)} reference points active
  {" · 🔥 " + str(len(eonet_events)) + " EONET natural events overlay" if show_events and eonet_events else ""}
</div>

<script>
{three_js if libs_ok else ""}
</script>

<script>
{timer_polyfill if libs_ok else ""}
</script>

<script>
{globe_js if libs_ok else ""}
</script>

<script>
(function() {{
  var LAT  = {latitude};
  var LON  = {longitude};
  var LOC  = {repr(location_name)};
  var PIN  = "{pin_color}";
  var RING = "{ring_color}";
  var ARC  = "{arc_color}";
  var AUTO = {str(auto_rotate).lower()};
  var STATIONS = {stations_json};
  var EVENTS   = {events_json};

  {"" if libs_ok else "document.getElementById('globeViz').innerHTML = '<div style=\"color:#f87171;text-align:center;padding:40px;font-size:14px\">⚠ WebGL Globe libraries not found in src/frontend/static/</div>'; return;"}

  var el = document.getElementById('globeViz');
  var W  = el.clientWidth  || window.innerWidth;
  var H  = el.clientHeight || {height};

  var globe = Globe({{ animateIn: true }})
    .width(W).height(H)
    .backgroundColor('#000511')
    .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-blue-marble.jpg')
    .bumpImageUrl('https://unpkg.com/three-globe/example/img/earth-topology.png')
    .atmosphereColor('#1a5fa8')
    .atmosphereAltitude(0.24)
    (el);

  // Starfield particle system
  (function() {{
    var geo = new THREE.BufferGeometry();
    var n   = 4500;
    var pos = new Float32Array(n * 3);
    for (var i = 0; i < n * 3; i++) pos[i] = (Math.random() - 0.5) * 2600;
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    var mat = new THREE.PointsMaterial({{ color: 0xffffff, size: 0.5, transparent: true, opacity: 0.85 }});
    globe.scene().add(new THREE.Points(geo, mat));
  }})();

  // Combine point data: Current Location + World Stations
  var pointsData = [{{ lat: LAT, lng: LON, name: LOC, r: 0.75, color: PIN, isMain: true }}];
  STATIONS.forEach(function(st) {{
    if (Math.abs(st.lat - LAT) > 0.5 || Math.abs(st.lng - LON) > 0.5) {{
      pointsData.push({{ lat: st.lat, lng: st.lng, name: st.name + " (Station)", r: 0.35, color: "#00D4FF", isMain: false }});
    }}
  }});

  globe
    .pointsData(pointsData)
    .pointAltitude(function(d) {{ return d.isMain ? 0.03 : 0.015; }})
    .pointRadius('r')
    .pointColor('color')
    .pointLabel(function(d) {{
      return '<div style="background:rgba(8,18,36,.92);border:1px solid '+ d.color +';padding:6px 12px;border-radius:8px;color:#dceeff;font-size:12px">'
        + '<b>' + d.name + '</b><br>' + d.lat.toFixed(3) + '°, ' + d.lng.toFixed(3) + '°</div>';
    }});

  // Radar pulse rings at current location
  globe
    .ringsData([{{ lat: LAT, lng: LON }}])
    .ringColor(function() {{ return RING; }})
    .ringMaxRadius(5.0)
    .ringPropagationSpeed(2.4)
    .ringRepeatPeriod(1000);

  // Connection Arcs from world reference points to selected location
  var arcsData = STATIONS.map(function(st) {{
    return {{
      sLat: st.lat, sLng: st.lng,
      eLat: LAT, eLng: LON,
      color: ARC
    }};
  }});

  globe
    .arcsData(arcsData)
    .arcStartLat('sLat').arcStartLng('sLng')
    .arcEndLat('eLat').arcEndLng('eLng')
    .arcColor('color')
    .arcAltitude(0.25)
    .arcStroke(0.5)
    .arcDashLength(0.4)
    .arcDashGap(0.3)
    .arcDashAnimateTime(2000);

  // External NASA EONET events markers
  if (EVENTS && EVENTS.length > 0) {{
    globe
      .htmlElementsData(EVENTS.concat([{{ lat: LAT, lng: LON, isTarget: true }}]))
      .htmlElement(function(d) {{
        var el = document.createElement('div');
        if (d.isTarget) {{
          el.style.cssText =
            'width:16px;height:16px;border-radius:50%;' +
            'background:' + PIN + ';' +
            'border:2px solid #ffffff;' +
            'box-shadow:0 0 14px ' + PIN + ',0 0 32px ' + PIN + ';' +
            'animation:pulse 1.5s ease-in-out infinite;';
        }} else {{
          el.style.cssText =
            'font-size:16px;cursor:pointer;filter:drop-shadow(0 0 6px rgba(255,255,255,0.8));';
          el.innerHTML = d.icon || '🌐';
          el.title = (d.category || 'Event') + ': ' + (d.title || '') + ' (' + d.date + ')';
        }}
        return el;
      }});
  }}

  // Keyframe pulse animation
  var st = document.createElement('style');
  st.textContent = '@keyframes pulse{{0%,100%{{transform:scale(1);opacity:1}}50%{{transform:scale(1.9);opacity:.4}}}}';
  document.head.appendChild(st);

  // Focus Camera
  globe.pointOfView({{ lat: LAT, lng: LON, altitude: 2.1 }}, 1400);

  // Auto-rotation controls
  globe.controls().autoRotate      = AUTO;
  globe.controls().autoRotateSpeed = 0.5;
  globe.controls().enableZoom      = true;

  el.addEventListener('mouseenter', function() {{ if (AUTO) globe.controls().autoRotate = false; }});
  el.addEventListener('mouseleave', function() {{ if (AUTO) globe.controls().autoRotate = true;  }});

  window.addEventListener('resize', function() {{
    globe.width(el.clientWidth).height(el.clientHeight);
  }});
}})();
</script>
</body>
</html>"""

    components.html(html, height=height, scrolling=False)
