"""Health check endpoint router."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health", tags=["Health"])
def get_health():
    """Return service health status."""
    return {
        "status": "healthy",
        "service": "climate-api",
        "version": "1.0.0",
    }
