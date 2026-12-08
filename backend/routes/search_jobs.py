"""Search jobs API routes."""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel, Field

from backend.services.search_job_service import SearchJobService
from backend.models.search_job import SearchJob, SearchJobStatus, SearchSettings
from backend.models.job_log import JobLog, LogLevel

router = APIRouter(prefix="/search-jobs", tags=["Search Jobs"])
service = SearchJobService()


# Pydantic models
class SearchJobCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str = ""
    keywords: List[str] = Field(..., min_items=1)
    locations: List[str] = Field(..., min_items=1)
    settings: Optional[dict] = None


class SearchJobUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    keywords: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    settings: Optional[dict] = None


class SearchJobResponse(BaseModel):
    id: int
    name: str
    description: str
    keywords: List[str]
    locations: List[str]
    settings: dict
    status: str
    progress: float
    current_keyword_index: int
    current_location_index: int
    total_combinations: int
    completed_combinations: int
    total_results: int
    verified_results: int
    failed_results: int
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    error_message: Optional[str]

    class Config:
        from_attributes = True


class SearchProgressResponse(BaseModel):
    job_id: int
    status: str
    progress: float
    current_keyword: str
    current_location: str
    completed: int
    total: int
    total_results: int
    verified_results: int
    error: Optional[str]


class JobLogResponse(BaseModel):
    id: int
    search_job_id: int
    level: str
    message: str
    details: Optional[str]
    keyword: Optional[str]
    location: Optional[str]
    business_id: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


# Routes
@router.post("/", response_model=SearchJobResponse)
async def create_search_job(job_data: SearchJobCreate):
    """Create a new search job."""
    job = await service.create_job(
        name=job_data.name,
        keywords=job_data.keywords,
        locations=job_data.locations,
        settings=job_data.settings,
        description=job_data.description,
    )
    return SearchJobResponse.model_validate(job)


@router.get("/", response_model=List[SearchJobResponse])
async def list_search_jobs(
    skip: int = 0,
    limit: int = 50,
    status: Optional[str] = None,
):
    """List all search jobs."""
    status_enum = SearchJobStatus(status) if status else None
    jobs = service.get_jobs(skip=skip, limit=limit, status=status_enum)
    return [SearchJobResponse.model_validate(job) for job in jobs]


@router.get("/{job_id}", response_model=SearchJobResponse)
async def get_search_job(job_id: int):
    """Get a search job by ID."""
    job = service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Search job not found")
    return SearchJobResponse.model_validate(job)


@router.get("/{job_id}/progress", response_model=SearchProgressResponse)
async def get_search_progress(job_id: int):
    """Get current search progress."""
    progress = service.get_job_progress(job_id)
    if not progress:
        # Fallback to database
        job = service.get_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Search job not found")
        return SearchProgressResponse(
            job_id=job.id,
            status=job.status.value,
            progress=job.progress,
            current_keyword="",
            current_location="",
            completed=job.completed_combinations,
            total=job.total_combinations,
            total_results=job.total_results,
            verified_results=job.verified_results,
            error=job.error_message,
        )
    return SearchProgressResponse(
        job_id=progress.job_id,
        status=progress.status.value,
        progress=progress.progress,
        current_keyword=progress.current_keyword,
        current_location=progress.current_location,
        completed=progress.completed,
        total=progress.total,
        total_results=progress.total_results,
        verified_results=progress.verified_results,
        error=progress.error,
    )


@router.get("/{job_id}/logs", response_model=List[JobLogResponse])
async def get_job_logs(
    job_id: int,
    level: Optional[str] = None,
    limit: int = 100,
):
    """Get logs for a search job."""
    level_enum = LogLevel(level) if level else None
    logs = service.get_job_logs(job_id, level=level_enum, limit=limit)
    return [JobLogResponse.model_validate(log) for log in logs]


@router.post("/{job_id}/start")
async def start_search_job(job_id: int):
    """Start a search job."""
    success = await service.start_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot start job. Check job status.")
    return {"message": "Job started", "job_id": job_id}


@router.post("/{job_id}/pause")
async def pause_search_job(job_id: int):
    """Pause a search job."""
    success = await service.pause_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot pause job. Check job status.")
    return {"message": "Job paused", "job_id": job_id}


@router.post("/{job_id}/resume")
async def resume_search_job(job_id: int):
    """Resume a paused search job."""
    success = await service.resume_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot resume job. Check job status.")
    return {"message": "Job resumed", "job_id": job_id}


@router.post("/{job_id}/stop")
async def stop_search_job(job_id: int):
    """Stop a search job."""
    success = await service.stop_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot stop job. Check job status.")
    return {"message": "Job stopped", "job_id": job_id}


@router.delete("/{job_id}")
async def delete_search_job(job_id: int):
    """Delete a search job and all associated data."""
    success = service.delete_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Search job not found")
    return {"message": "Job deleted", "job_id": job_id}


# Search Settings routes
@router.post("/settings/", response_model=dict)
async def create_search_settings(
    name: str,
    description: str = "",
    default_keywords: List[str] = [],
    default_locations: List[str] = [],
    fast_mode: bool = False,
    delay_between_requests: float = 2.0,
    max_websites_per_job: int = 50,
    website_research_timeout: int = 30,
    extract_email: bool = True,
    extract_phone: bool = True,
    extract_lat_lng: bool = True,
    max_concurrent_requests: int = 3,
    duplicate_detection: bool = True,
):
    """Create search settings template."""
    settings = service.create_settings(
        name=name,
        description=description,
        default_keywords=default_keywords,
        default_locations=default_locations,
        fast_mode=fast_mode,
        delay_between_requests=delay_between_requests,
        max_websites_per_job=max_websites_per_job,
        website_research_timeout=website_research_timeout,
        extract_email=extract_email,
        extract_phone=extract_phone,
        extract_lat_lng=extract_lat_lng,
        max_concurrent_requests=max_concurrent_requests,
        duplicate_detection=duplicate_detection,
    )
    return {"id": settings.id, "name": settings.name, "message": "Settings created"}


@router.get("/settings/", response_model=List[dict])
async def list_search_settings():
    """List all search settings."""
    settings = service.get_all_settings()
    return [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "default_keywords": s.default_keywords,
            "default_locations": s.default_locations,
            "fast_mode": s.fast_mode,
            "delay_between_requests": s.delay_between_requests,
            "max_websites_per_job": s.max_websites_per_job,
            "extract_email": s.extract_email,
            "extract_phone": s.extract_phone,
            "created_at": s.created_at.isoformat(),
        }
        for s in settings
    ]


@router.get("/settings/{settings_id}", response_model=dict)
async def get_search_settings(settings_id: int):
    """Get search settings by ID."""
    settings = service.get_settings(settings_id)
    if not settings:
        raise HTTPException(status_code=404, detail="Settings not found")
    return {
        "id": settings.id,
        "name": settings.name,
        "description": settings.description,
        "default_keywords": settings.default_keywords,
        "default_locations": settings.default_locations,
        "fast_mode": settings.fast_mode,
        "delay_between_requests": settings.delay_between_requests,
        "max_websites_per_job": settings.max_websites_per_job,
        "website_research_timeout": settings.website_research_timeout,
        "extract_email": settings.extract_email,
        "extract_phone": settings.extract_phone,
        "extract_lat_lng": settings.extract_lat_lng,
        "max_concurrent_requests": settings.max_concurrent_requests,
        "duplicate_detection": settings.duplicate_detection,
        "created_at": settings.created_at.isoformat(),
        "updated_at": settings.updated_at.isoformat(),
    }


@router.put("/settings/{settings_id}", response_model=dict)
async def update_search_settings(settings_id: int, **kwargs):
    """Update search settings."""
    settings = service.update_settings(settings_id, **kwargs)
    if not settings:
        raise HTTPException(status_code=404, detail="Settings not found")
    return {"message": "Settings updated", "id": settings.id}


@router.delete("/settings/{settings_id}")
async def delete_search_settings(settings_id: int):
    """Delete search settings."""
    success = service.delete_settings(settings_id)
    if not success:
        raise HTTPException(status_code=404, detail="Settings not found")
    return {"message": "Settings deleted", "id": settings_id}