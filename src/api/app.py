"""Main FastAPI application module."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import (
    anomalies,
    forecast,
    health,
    impacts,
    observations,
    risks,
    state,
)

app = FastAPI(
    title="Live Climate Intelligence Backend API",
    description="REST API service exposing live climate pipeline inference and unified ClimateState views.",
    version="1.0.0",
)

# CORS configuration suitable for Streamlit frontend and cross-origin access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all endpoint routers under /api/v1 prefix
app.include_router(health.router, prefix="/api/v1")
app.include_router(state.router, prefix="/api/v1")
app.include_router(observations.router, prefix="/api/v1")
app.include_router(forecast.router, prefix="/api/v1")
app.include_router(anomalies.router, prefix="/api/v1")
app.include_router(risks.router, prefix="/api/v1")
app.include_router(impacts.router, prefix="/api/v1")
