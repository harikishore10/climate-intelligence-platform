"""Climate state endpoint router."""

from typing import Any, Dict
from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_pipeline
from src.pipeline.live_pipeline import LiveClimatePipeline

router = APIRouter()


@router.get("/climate/state", tags=["Climate State"])
def get_climate_state(
    latitude: float = Query(..., ge=-90.0, le=90.0, description="Latitude between -90.0 and 90.0"),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="Longitude between -180.0 and 180.0"),
    location: str = Query("LiveLocation", description="Location name"),
    pipeline: LiveClimatePipeline = Depends(get_pipeline),
) -> Dict[str, Any]:
    """Return complete unified ClimateState for specified coordinates."""
    state = pipeline.run(latitude=latitude, longitude=longitude, location_name=location)
    return state.to_dict()
