"""Search job service for managing search operations."""

import asyncio
import logging
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.models.search_job import SearchJob, SearchJobStatus, SearchSettings
from backend.models.business import Business, BusinessSource, VerificationStatus
from backend.models.job_log import JobLog, LogLevel
from backend.services.google_places import GooglePlacesService, PlaceResult
from backend.services.website_research import WebsiteResearchService
from backend.database import get_db_context

logger = logging.getLogger(__name__)


@dataclass
class SearchProgress:
    """Search progress information."""
    job_id: int
    status: SearchJobStatus
    progress: float
    current_keyword: str = ""
    current_location: str = ""
    completed: int = 0
    total: int = 0
    total_results: int = 0
    verified_results: int = 0
    error: Optional[str] = None


class SearchJobService:
    """Service for managing search jobs."""

    def __init__(self):
        self.places_service = GooglePlacesService()
        self.website_service = WebsiteResearchService()
        self._running_jobs: Dict[int, asyncio.Task] = {}
        self._job_progress: Dict[int, SearchProgress] = {}

    async def create_job(
        self,
        name: str,
        keywords: List[str],
        locations: List[str],
        settings: Optional[Dict] = None,
        description: str = "",
    ) -> SearchJob:
        """Create a new search job."""
        with get_db_context() as db:
            job = SearchJob(
                name=name,
                description=description,
                keywords=keywords,
                locations=locations,
                settings=settings or {},
                total_combinations=len(keywords) * len(locations),
                status=SearchJobStatus.PENDING,
            )
            db.add(job)
            db.flush()
            job_id = job.id
            db.commit()

            logger.info(f"Created search job {job_id}: {name}")
            return job

    def get_job(self, job_id: int) -> Optional[SearchJob]:
        """Get search job by ID."""
        with get_db_context() as db:
            return db.query(SearchJob).filter(SearchJob.id == job_id).first()

    def get_jobs(
        self,
        skip: int = 0,
        limit: int = 50,
        status: Optional[SearchJobStatus] = None,
    ) -> List[SearchJob]:
        """Get list of search jobs."""
        with get_db_context() as db:
            query = db.query(SearchJob).order_by(desc(SearchJob.created_at))
            if status:
                query = query.filter(SearchJob.status == status)
            return query.offset(skip).limit(limit).all()

    def update_job_status(
        self,
        job_id: int,
        status: SearchJobStatus,
        error_message: Optional[str] = None,
    ) -> Optional[SearchJob]:
        """Update job status."""
        with get_db_context() as db:
            job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
            if job:
                job.status = status
                if error_message:
                    job.error_message = error_message
                if status == SearchJobStatus.RUNNING and not job.started_at:
                    job.started_at = datetime.utcnow()
                elif status in (SearchJobStatus.COMPLETED, SearchJobStatus.FAILED, SearchJobStatus.STOPPED):
                    job.completed_at = datetime.utcnow()
                db.commit()
                db.refresh(job)
            return job

    def update_job_progress(
        self,
        job_id: int,
        progress: float,
        current_keyword: str = "",
        current_location: str = "",
        completed: int = 0,
    ) -> None:
        """Update job progress."""
        with get_db_context() as db:
            job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
            if job:
                job.progress = progress
                job.current_keyword_index = completed // len(job.locations) if job.locations else 0
                job.current_location_index = completed % len(job.locations) if job.locations else 0
                job.completed_combinations = completed
                db.commit()

        # Update in-memory progress
        if job_id in self._job_progress:
            self._job_progress[job_id].progress = progress
            self._job_progress[job_id].current_keyword = current_keyword
            self._job_progress[job_id].current_location = current_location
            self._job_progress[job_id].completed = completed

    def get_job_progress(self, job_id: int) -> Optional[SearchProgress]:
        """Get current job progress."""
        return self._job_progress.get(job_id)

    def add_log(
        self,
        job_id: int,
        level: LogLevel,
        message: str,
        details: str = None,
        keyword: str = None,
        location: str = None,
        business_id: int = None,
    ) -> JobLog:
        """Add a log entry for a job."""
        with get_db_context() as db:
            log = JobLog(
                search_job_id=job_id,
                level=level,
                message=message,
                details=details,
                keyword=keyword,
                location=location,
                business_id=business_id,
            )
            db.add(log)
            db.commit()
            db.refresh(log)
            return log

    def get_job_logs(self, job_id: int, level: Optional[LogLevel] = None, limit: int = 100) -> List[JobLog]:
        """Get logs for a job."""
        with get_db_context() as db:
            query = db.query(JobLog).filter(JobLog.search_job_id == job_id).order_by(desc(JobLog.created_at))
            if level:
                query = query.filter(JobLog.level == level)
            return query.limit(limit).all()

    async def start_job(self, job_id: int) -> bool:
        """Start a search job."""
        job = self.get_job(job_id)
        if not job or job.status != SearchJobStatus.PENDING:
            return False

        # Update status to running
        self.update_job_status(job_id, SearchJobStatus.RUNNING)

        # Initialize progress tracking
        self._job_progress[job_id] = SearchProgress(
            job_id=job_id,
            status=SearchJobStatus.RUNNING,
            progress=0.0,
            total=job.total_combinations,
        )

        # Start background task
        task = asyncio.create_task(self._run_search_job(job_id))
        self._running_jobs[job_id] = task

        return True

    async def pause_job(self, job_id: int) -> bool:
        """Pause a running search job."""
        if job_id in self._running_jobs:
            task = self._running_jobs[job_id]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            del self._running_jobs[job_id]

        self.update_job_status(job_id, SearchJobStatus.PAUSED)
        if job_id in self._job_progress:
            self._job_progress[job_id].status = SearchJobStatus.PAUSED
        return True

    async def resume_job(self, job_id: int) -> bool:
        """Resume a paused search job."""
        job = self.get_job(job_id)
        if not job or job.status != SearchJobStatus.PAUSED:
            return False

        self.update_job_status(job_id, SearchJobStatus.RUNNING)
        if job_id in self._job_progress:
            self._job_progress[job_id].status = SearchJobStatus.RUNNING

        task = asyncio.create_task(self._run_search_job(job_id))
        self._running_jobs[job_id] = task
        return True

    async def stop_job(self, job_id: int) -> bool:
        """Stop a search job."""
        if job_id in self._running_jobs:
            task = self._running_jobs[job_id]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            del self._running_jobs[job_id]

        self.update_job_status(job_id, SearchJobStatus.STOPPED)
        if job_id in self._job_progress:
            self._job_progress[job_id].status = SearchJobStatus.STOPPED
        return True

    async def _run_search_job(self, job_id: int) -> None:
        """Run the search job in background."""
        try:
            job = self.get_job(job_id)
            if not job:
                return

            keywords = job.keywords or []
            locations = job.locations or []
            settings = job.settings or {}

            # Extract settings
            fast_mode = settings.get("fast_mode", False)
            delay = settings.get("delay_between_requests", 2.0)
            max_websites = settings.get("max_websites_per_job", 50)
            extract_email = settings.get("extract_email", True)
            extract_phone = settings.get("extract_phone", True)
            extract_lat_lng = settings.get("extract_lat_lng", True)
            max_concurrent = settings.get("max_concurrent_requests", 3)
            duplicate_detection = settings.get("duplicate_detection", True)

            completed = 0
            total_results = 0
            verified_results = 0

            for kw_idx, keyword in enumerate(keywords):
                for loc_idx, location in enumerate(locations):
                    # Check if job was cancelled
                    if job_id not in self._running_jobs:
                        return

                    # Update progress
                    current_keyword = keyword
                    current_location = location
                    progress = (completed / job.total_combinations) * 100 if job.total_combinations > 0 else 0

                    self.update_job_progress(
                        job_id, progress, current_keyword, current_location, completed
                    )
                    if job_id in self._job_progress:
                        self._job_progress[job_id].current_keyword = current_keyword
                        self._job_progress[job_id].current_location = current_location

                    self.add_log(job_id, LogLevel.INFO, f"Searching: {keyword} in {location}", keyword=keyword, location=location)

                    # Search Google Places
                    try:
                        places = await self.places_service.text_search(
                            query=f"{keyword} in {location}",
                            max_results=100,
                        )

                        # Process each place
                        for idx, place in enumerate(places):
                            if job_id not in self._running_jobs:
                                return

                            # Check for duplicates
                            if duplicate_detection:
                                existing = self._find_duplicate_business(job_id, place, keyword, location)
                                if existing:
                                    self.add_log(job_id, LogLevel.INFO, f"Duplicate found: {place.name}", keyword=keyword, location=location)
                                    continue

                            # Create business record
                            business = self._create_business_from_place(
                                job_id=job_id,
                                place=place,
                                keyword=keyword,
                                location=location,
                                extract_lat_lng=extract_lat_lng,
                            )

                            # Research website if available
                            if business.website and not fast_mode and (extract_email or extract_phone):
                                self.add_log(job_id, LogLevel.INFO, f"Researching website: {business.website}", keyword=keyword, location=location)
                                contact_info = await self.website_service.research_website(
                                    business.website,
                                    max_pages=3,
                                    extract_email=extract_email,
                                    extract_phone=extract_phone,
                                )

                                if contact_info.emails:
                                    business.emails = contact_info.emails
                                    business.email = contact_info.emails[0]
                                if contact_info.phones:
                                    business.phone_numbers = contact_info.phones
                                    if not business.phone:
                                        business.phone = contact_info.phones[0]
                                if contact_info.social_media:
                                    business.social_media = contact_info.social_media

                                business.verification_status = VerificationStatus.VERIFIED if (contact_info.emails or contact_info.phones) else VerificationStatus.PARTIAL
                                business.verified_at = datetime.utcnow()
                                business.verification_source = "; ".join(contact_info.sources)
                                verified_results += 1

                            with get_db_context() as db:
                                db.add(business)
                                db.commit()

                            total_results += 1

                            # Update job stats
                            with get_db_context() as db:
                                job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
                                if job:
                                    job.total_results = total_results
                                    job.verified_results = verified_results
                                    db.commit()

                            if job_id in self._job_progress:
                                self._job_progress[job_id].total_results = total_results
                                self._job_progress[job_id].verified_results = verified_results
                                total_combos = max(job.total_combinations, 1)
                                self._job_progress[job_id].progress = min(
                                    99.0,
                                    ((completed + (idx + 1) / max(len(places), 1)) / total_combos) * 100,
                                )

                            # Rate limiting
                            if not fast_mode:
                                await asyncio.sleep(delay)

                    except Exception as e:
                        logger.error(f"Error searching {keyword} in {location}: {e}")
                        self.add_log(job_id, LogLevel.ERROR, f"Search failed: {str(e)}", keyword=keyword, location=location)

                    completed += 1

            # Mark job as completed
            self.update_job_status(job_id, SearchJobStatus.COMPLETED)
            self.update_job_progress(job_id, 100.0, "", "", completed)
            if job_id in self._job_progress:
                self._job_progress[job_id].status = SearchJobStatus.COMPLETED
                self._job_progress[job_id].total_results = total_results
                self._job_progress[job_id].verified_results = verified_results

            self.add_log(job_id, LogLevel.INFO, f"Search completed. Found {total_results} results, {verified_results} verified.")

        except asyncio.CancelledError:
            logger.info(f"Job {job_id} was cancelled")
            raise
        except Exception as e:
            logger.error(f"Job {job_id} failed: {e}")
            self.update_job_status(job_id, SearchJobStatus.FAILED, str(e))
            self.add_log(job_id, LogLevel.ERROR, f"Job failed: {str(e)}")
        finally:
            if job_id in self._running_jobs:
                del self._running_jobs[job_id]

    def _find_duplicate_business(
        self,
        job_id: int,
        place: PlaceResult,
        keyword: str,
        location: str,
    ) -> Optional[Business]:
        """Find duplicate business in current job."""
        with get_db_context() as db:
            # Check by place_id first
            if place.place_id:
                existing = db.query(Business).filter(
                    Business.search_job_id == job_id,
                    Business.place_id == place.place_id,
                ).first()
                if existing:
                    return existing

            # Check by name and location
            existing = db.query(Business).filter(
                Business.search_job_id == job_id,
                Business.company_name == place.name,
                Business.location == location,
            ).first()
            return existing

    def _create_business_from_place(
        self,
        job_id: int,
        place: PlaceResult,
        keyword: str,
        location: str,
        extract_lat_lng: bool = True,
    ) -> Business:
        """Create Business record from PlaceResult."""
        lat = place.location.get("lat") if place.location else None
        lng = place.location.get("lng") if place.location else None
        from urllib.parse import quote_plus
        search_query = f"{place.name}, {place.formatted_address}".strip(", ")
        if search_query:
            map_url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(search_query)}"
        elif lat is not None and lng is not None:
            map_url = f"https://www.google.com/maps?q={lat},{lng}"
        else:
            map_url = f"https://www.google.com/maps/place/?q=place_id:{place.place_id}"

        business = Business(
            search_job_id=job_id,
            source=BusinessSource.GOOGLE_PLACES,
            source_id=place.place_id,
            source_url=map_url,
            keyword=keyword,
            location=location,
            company_name=place.name,
            category=place.types[0] if place.types else None,
            website=place.website,
            phone=place.phone,
            email=place.email,
            emails=[place.email] if place.email else [],
            address=place.formatted_address,
            formatted_address=place.formatted_address,
            rating=place.rating,
            reviews_count=place.user_ratings_total,
            price_level=place.price_level,
            business_status=place.business_status,
            opening_hours=place.opening_hours,
            hours_text=self.places_service.format_opening_hours(place.opening_hours),
            raw_data=place.raw_data,
        )

        if extract_lat_lng and place.location:
            business.latitude = place.location.get("lat")
            business.longitude = place.location.get("lng")

        return business

    def delete_job(self, job_id: int) -> bool:
        """Delete a search job and all associated data."""
        with get_db_context() as db:
            job = db.query(SearchJob).filter(SearchJob.id == job_id).first()
            if job:
                db.delete(job)
                db.commit()
                return True
        return False

    # Search Settings methods
    def create_settings(self, name: str, **kwargs) -> SearchSettings:
        """Create search settings template."""
        with get_db_context() as db:
            settings = SearchSettings(name=name, **kwargs)
            db.add(settings)
            db.commit()
            db.refresh(settings)
            return settings

    def get_settings(self, settings_id: int) -> Optional[SearchSettings]:
        """Get search settings by ID."""
        with get_db_context() as db:
            return db.query(SearchSettings).filter(SearchSettings.id == settings_id).first()

    def get_all_settings(self) -> List[SearchSettings]:
        """Get all search settings."""
        with get_db_context() as db:
            return db.query(SearchSettings).order_by(desc(SearchSettings.created_at)).all()

    def update_settings(self, settings_id: int, **kwargs) -> Optional[SearchSettings]:
        """Update search settings."""
        with get_db_context() as db:
            settings = db.query(SearchSettings).filter(SearchSettings.id == settings_id).first()
            if settings:
                for key, value in kwargs.items():
                    if hasattr(settings, key):
                        setattr(settings, key, value)
                db.commit()
                db.refresh(settings)
            return settings

    def delete_settings(self, settings_id: int) -> bool:
        """Delete search settings."""
        with get_db_context() as db:
            settings = db.query(SearchSettings).filter(SearchSettings.id == settings_id).first()
            if settings:
                db.delete(settings)
                db.commit()
                return True
        return False