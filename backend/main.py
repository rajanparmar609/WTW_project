"""Main FastAPI application."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn

from pathlib import Path
from backend.config import settings
from backend.database import init_db
from backend.routes import search_jobs, businesses, exports, dashboard, places
from backend.services.search_job_service import SearchJobService

# Ensure log directory exists on fresh deployments
Path(settings.LOG_FILE).parent.mkdir(parents=True, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(settings.LOG_FILE),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)

# Global service instance
search_job_service = SearchJobService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting Business Research Assistant API...")
    init_db()
    logger.info("Database initialized")

    # Store service in app state
    app.state.search_job_service = search_job_service

    yield

    # Shutdown
    logger.info("Shutting down...")
    # Stop all running jobs
    for job_id in list(search_job_service._running_jobs.keys()):
        await search_job_service.stop_job(job_id)

    # Close service clients
    await search_job_service.places_service.close()
    await search_job_service.website_service.close()

    logger.info("Shutdown complete")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Business Research Assistant - Chrome Extension Backend",
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(search_jobs.router, prefix=settings.API_PREFIX)
app.include_router(businesses.router, prefix=settings.API_PREFIX)
app.include_router(exports.router, prefix=settings.API_PREFIX)
app.include_router(dashboard.router, prefix=settings.API_PREFIX)
app.include_router(places.router, prefix=settings.API_PREFIX)


# Health check endpoint
@app.get("/health")
@app.get(f"{settings.API_PREFIX}/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


# Serve static files for exports
import os
exports_dir = "exports"
if os.path.exists(exports_dir):
    app.mount("/exports", StaticFiles(directory=exports_dir), name="exports")


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )