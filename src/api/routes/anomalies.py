"""Anomalies read-only endpoint router."""

from typing import Any, Dict
from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_pipeline
from src.pipeline.live_pipeline import LiveClimatePipeline

router = APIRouter()


@router.get("/climate/anomalies", tags=["Anomalies"])
@router.get("/climate/anomaly", tags=["Anomalies"], include_in_schema=False)
def get_climate_anomalies(
    latitude: float = Query(..., ge=-90.0, le=90.0, description="Latitude between -90.0 and 90.0"),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="Longitude between -180.0 and 180.0"),
    location: str = Query("LiveLocation", description="Location name"),
    pipeline: LiveClimatePipeline = Depends(get_pipeline),
) -> Dict[str, Any]:
    """Return anomaly detection view from ClimateState."""
    state = pipeline.run(latitude=latitude, longitude=longitude, location_name=location)
    return {
        "metadata": state.metadata.to_dict(),
        "anomaly_results": state.anomaly_results,
    }
