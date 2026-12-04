"""Dependency injection module for FastAPI backend."""

from typing import Optional
from src.data.ingestion.multi_provider import MultiProviderWeatherAdapter
from src.pipeline.live_pipeline import LiveClimatePipeline

_pipeline_instance: Optional[LiveClimatePipeline] = None


def get_pipeline() -> LiveClimatePipeline:
    """Provide a LiveClimatePipeline dependency instance.

    Configured with MultiProviderWeatherAdapter and auto-loaded trained models.
    Can be overridden in tests via app.dependency_overrides[get_pipeline].
    """
    global _pipeline_instance
    if _pipeline_instance is None:
        _pipeline_instance = LiveClimatePipeline(
            weather_adapter=MultiProviderWeatherAdapter(),
            auto_load_models=True,
        )
    return _pipeline_instance
