"""Live climate pipeline scheduler module."""

from __future__ import annotations

import time
from typing import Any, Optional

from src.intelligence.climate_state import ClimateState
from src.pipeline.live_pipeline import LiveClimatePipeline


class LivePipelineScheduler:
    """Scheduler for orchestrating live climate pipeline runs with automatic retry capability."""

    def __init__(
        self,
        pipeline: Optional[LiveClimatePipeline] = None,
        max_retries: int = 3,
        retry_delay_seconds: float = 0.05,
    ) -> None:
        self.pipeline = pipeline or LiveClimatePipeline()
        self.max_retries = max_retries
        self.retry_delay_seconds = retry_delay_seconds

    def execute_with_retry(
        self,
        latitude: float,
        longitude: float,
        location_name: str = "LiveLocation",
        **kwargs: Any,
    ) -> ClimateState:
        """Execute the pipeline with retry behavior on transient failures or degraded status."""

        last_state: Optional[ClimateState] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                state = self.pipeline.run(latitude, longitude, location_name=location_name, **kwargs)
                last_state = state
                if state.metadata.status in ("FRESH", "PARTIAL"):
                    return state
            except Exception:
                pass

            if attempt < self.max_retries and self.retry_delay_seconds > 0:
                time.sleep(self.retry_delay_seconds)

        if last_state is not None:
            return last_state

        # Fallback if all attempts raised unhandled exception
        return self.pipeline.run(latitude, longitude, location_name=location_name, **kwargs)

    def run_once(
        self,
        latitude: float,
        longitude: float,
        location_name: str = "LiveLocation",
        **kwargs: Any,
    ) -> ClimateState:
        """Run a single scheduled iteration of the climate pipeline."""

        return self.execute_with_retry(latitude, longitude, location_name=location_name, **kwargs)
