"""Feature & Isolation Forest Anomaly Detection panel component."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import pandas as pd
import streamlit as st


def render_anomaly_panel(state_dict: Dict[str, Any]) -> None:
    """Render backend statistical and Isolation Forest anomaly results."""
    st.markdown("### ⚡ AI Anomaly Intelligence")
    st.caption("Consuming backend Isolation Forest & Statistical Z-Score anomaly detectors.")

    anom_list = state_dict.get("anomaly_results") or []

    if not anom_list:
        st.info("ℹ️ No anomaly results returned in this ClimateState.")
        return

    parsed_anomalies = []
    for a in anom_list:
        var_name = a.get("variable") or a.get("feature") or "Metric"
        obs_val = a.get("observed_value") if "observed_value" in a else a.get("observed")
        
        base_stats = a.get("baseline_statistics") or {}
        base_mean = base_stats.get("mean") if isinstance(base_stats, dict) else a.get("baseline_mean")
        
        dev = a.get("deviation")
        if dev is None and obs_val is not None and base_mean is not None:
            dev = obs_val - base_mean

        z_score = float(a.get("z_score", 0.0))
        sev = str(a.get("severity", "NORMAL")).upper()
        
        is_anom = a.get("is_anomaly")
        if is_anom is None:
            is_anom = sev in ("CRITICAL", "HIGH", "MODERATE") or abs(z_score) >= 2.0 or bool(a.get("percentile_anomaly")) or bool(a.get("ml_anomaly"))
        
        method = a.get("method") or ("Isolation Forest + Z-Score" if a.get("ml_anomaly") else "Statistical Z-Score")
        reason = a.get("reason") or a.get("explanation") or f"{var_name} departure from historical baseline"

        parsed_anomalies.append({
            "variable": var_name,
            "is_anomaly": bool(is_anom),
            "severity": sev,
            "observed_value": obs_val,
            "baseline_mean": base_mean,
            "deviation": dev,
            "z_score": z_score,
            "method": method,
            "reason": reason,
        })

    anom_df = pd.DataFrame(parsed_anomalies)
    anom_count = sum(1 for item in parsed_anomalies if item["is_anomaly"])

    if anom_count > 0:
        st.warning(f"⚠️ **{anom_count} Anomaly(ies) Detected**: Departures exceeding statistical & ML thresholds.")
    else:
        st.success("✅ **Baseline Operational State**: All environmental features operating within normal statistical limits.")

    st.markdown("#### Anomaly Diagnostics Summary Table")
    st.dataframe(
        anom_df.style.apply(
            lambda row: ["background-color: rgba(239, 68, 68, 0.2)" if row.get("is_anomaly") else "" for _ in row],
            axis=1,
        ),
        use_container_width=True,
    )

    st.markdown("#### Feature Anomaly Diagnostics")
    for item in parsed_anomalies:
        var_name = item["variable"]
        is_anom = item["is_anomaly"]
        sev = item["severity"]
        z_score = item["z_score"]
        method = item["method"]
        obs_val = item["observed_value"]
        base_val = item["baseline_mean"]
        dev = item["deviation"]
        reason = item["reason"]

        if sev == "CRITICAL":
            badge = "🔴 CRITICAL ANOMALY"
        elif sev == "HIGH":
            badge = "🟠 HIGH ANOMALY"
        elif sev == "MODERATE":
            badge = "🟡 MODERATE ANOMALY"
        else:
            badge = "🟢 NORMAL"

        with st.expander(f"{badge} — {var_name.upper()} (Severity: {sev}, Z-Score: {z_score:+.2f})"):
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Observed Value", f"{obs_val:.2f}" if obs_val is not None else "N/A")
            c2.metric("Historical Mean", f"{base_val:.2f}" if base_val is not None else "N/A")
            c3.metric("Deviation", f"{dev:+.2f}" if dev is not None else "N/A")
            c4.metric("Z-Score", f"{z_score:+.2f}")
            
            st.markdown(f"**Detector Algorithm**: `{method}`")
            st.markdown(f"**Explanation**: {reason}")
