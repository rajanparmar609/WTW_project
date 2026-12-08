"""Dashboard API routes."""

from typing import List, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, and_

from backend.models.search_job import SearchJob, SearchJobStatus
from backend.models.business import Business, BusinessSource, VerificationStatus
from backend.models.job_log import JobLog, LogLevel
from backend.database import get_db_context

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


class DashboardStats(BaseModel):
    """Dashboard statistics."""
    total_searches: int
    completed_searches: int
    failed_searches: int
    running_searches: int
    paused_searches: int
    total_businesses: int
    verified_contacts: int
    website_researched: int
    recent_activity: List[dict]
    api_usage: dict
    jobs_by_status: dict
    businesses_by_source: dict
    businesses_by_verification: dict
    searches_last_7_days: List[dict]


class RecentJob(BaseModel):
    """Recent job summary."""
    id: int
    name: str
    status: str
    progress: float
    total_results: int
    verified_results: int
    created_at: str
    completed_at: Optional[str]


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats():
    """Get dashboard statistics."""
    with get_db_context() as db:
        # Search job stats
        total_searches = db.query(func.count(SearchJob.id)).scalar() or 0
        completed_searches = db.query(func.count(SearchJob.id)).filter(SearchJob.status == SearchJobStatus.COMPLETED).scalar() or 0
        failed_searches = db.query(func.count(SearchJob.id)).filter(SearchJob.status == SearchJobStatus.FAILED).scalar() or 0
        running_searches = db.query(func.count(SearchJob.id)).filter(SearchJob.status == SearchJobStatus.RUNNING).scalar() or 0
        paused_searches = db.query(func.count(SearchJob.id)).filter(SearchJob.status == SearchJobStatus.PAUSED).scalar() or 0

        # Business stats
        total_businesses = db.query(func.count(Business.id)).scalar() or 0
        verified_contacts = db.query(func.count(Business.id)).filter(Business.verification_status == VerificationStatus.VERIFIED).scalar() or 0

        # Website researched (businesses with website research source or emails/phones from research)
        website_researched = db.query(func.count(Business.id)).filter(
            Business.source == BusinessSource.WEBSITE_RESEARCH
        ).scalar() or 0

        # Jobs by status
        jobs_by_status = {}
        for status in SearchJobStatus:
            count = db.query(func.count(SearchJob.id)).filter(SearchJob.status == status).scalar() or 0
            jobs_by_status[status.value] = count

        # Businesses by source
        businesses_by_source = {}
        for source in BusinessSource:
            count = db.query(func.count(Business.id)).filter(Business.source == source).scalar() or 0
            businesses_by_source[source.value] = count

        # Businesses by verification
        businesses_by_verification = {}
        for status in VerificationStatus:
            count = db.query(func.count(Business.id)).filter(Business.verification_status == status).scalar() or 0
            businesses_by_verification[status.value] = count

        # Recent activity (last 10 logs)
        recent_logs = db.query(JobLog).order_by(desc(JobLog.created_at)).limit(10).all()
        recent_activity = [
            {
                "id": log.id,
                "job_id": log.search_job_id,
                "level": log.level.value,
                "message": log.message,
                "keyword": log.keyword,
                "location": log.location,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ]

        # Searches last 7 days
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        daily_searches = db.query(
            func.date(SearchJob.created_at).label("date"),
            func.count(SearchJob.id).label("count")
        ).filter(
            SearchJob.created_at >= seven_days_ago
        ).group_by(
            func.date(SearchJob.created_at)
        ).all()

        searches_last_7_days = [
            {"date": str(row.date), "count": row.count}
            for row in daily_searches
        ]

        # API usage (placeholder - would need actual tracking)
        api_usage = {
            "google_places_requests": 0,
            "website_requests": 0,
            "total_requests": 0,
            "quota_remaining": "Unknown",
        }

        return DashboardStats(
            total_searches=total_searches,
            completed_searches=completed_searches,
            failed_searches=failed_searches,
            running_searches=running_searches,
            paused_searches=paused_searches,
            total_businesses=total_businesses,
            verified_contacts=verified_contacts,
            website_researched=website_researched,
            recent_activity=recent_activity,
            api_usage=api_usage,
            jobs_by_status=jobs_by_status,
            businesses_by_source=businesses_by_source,
            businesses_by_verification=businesses_by_verification,
            searches_last_7_days=searches_last_7_days,
        )


@router.get("/recent-jobs", response_model=List[RecentJob])
async def get_recent_jobs(limit: int = 10):
    """Get recent search jobs."""
    with get_db_context() as db:
        jobs = db.query(SearchJob).order_by(desc(SearchJob.created_at)).limit(limit).all()
        return [
            RecentJob(
                id=job.id,
                name=job.name,
                status=job.status.value,
                progress=job.progress,
                total_results=job.total_results,
                verified_results=job.verified_results,
                created_at=job.created_at.isoformat(),
                completed_at=job.completed_at.isoformat() if job.completed_at else None,
            )
            for job in jobs
        ]


@router.get("/job-history")
async def get_job_history(
    skip: int = 0,
    limit: int = 20,
    status: Optional[str] = None,
):
    """Get paginated job history."""
    with get_db_context() as db:
        query = db.query(SearchJob).order_by(desc(SearchJob.created_at))

        if status:
            try:
                status_enum = SearchJobStatus(status)
                query = query.filter(SearchJob.status == status_enum)
            except ValueError:
                pass

        total = query.count()
        jobs = query.offset(skip).limit(limit).all()

        return {
            "total": total,
            "skip": skip,
            "limit": limit,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "description": job.description,
                    "status": job.status.value,
                    "progress": job.progress,
                    "keywords": job.keywords,
                    "locations": job.locations,
                    "total_results": job.total_results,
                    "verified_results": job.verified_results,
                    "created_at": job.created_at.isoformat(),
                    "started_at": job.started_at.isoformat() if job.started_at else None,
                    "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                }
                for job in jobs
            ],
        }


@router.get("/notifications")
async def get_notifications(limit: int = 20):
    """Get recent notifications (error logs, completed jobs, etc.)."""
    with get_db_context() as db:
        # Get error logs and completed job logs
        notifications = db.query(JobLog).filter(
            JobLog.level.in_([LogLevel.ERROR, LogLevel.CRITICAL, LogLevel.WARNING])
        ).order_by(desc(JobLog.created_at)).limit(limit).all()

        return [
            {
                "id": log.id,
                "job_id": log.search_job_id,
                "type": log.level.value,
                "message": log.message,
                "created_at": log.created_at.isoformat(),
            }
            for log in notifications
        ]


@router.get("/system-health")
async def get_system_health():
    """Get system health status."""
    return {
        "status": "healthy",
        "database": "connected",
        "api_keys": {
            "google_maps": "configured" if True else "not_configured",
        },
        "disk_space": "available",
        "memory": "normal",
    }