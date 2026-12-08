"""Custom Places & Map API routes for fast area search, storage, and map markers."""

from datetime import datetime
from typing import List, Optional
from urllib.parse import quote_plus

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, or_

from backend.database import get_db_context
from backend.models.business import Business, BusinessSource, VerificationStatus
from backend.models.search_job import SearchJob, SearchJobStatus
from backend.services.google_places import GooglePlacesService

router = APIRouter(prefix="/places", tags=["Places & Map API"])
places_service = GooglePlacesService()


class PlaceCreate(BaseModel):
    """Schema for storing a custom place in the database."""

    company_name: str = Field(..., min_length=1, max_length=500)
    keyword: str = "custom"
    location: str = "custom"
    category: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    hours_text: Optional[str] = None
    rating: Optional[float] = None
    reviews_count: Optional[int] = 0
    job_id: Optional[int] = None


class PlaceItem(BaseModel):
    """Serialized place response."""

    id: int
    search_job_id: int
    keyword: Optional[str]
    location: Optional[str]
    company_name: str
    category: Optional[str]
    website: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    address: Optional[str]
    formatted_address: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    rating: Optional[float]
    reviews_count: Optional[int]
    hours_text: Optional[str]
    source_url: Optional[str]
    verification_status: str

    class Config:
        from_attributes = True


class FastAreaSearchResponse(BaseModel):
    """Response for fast area search + bulk storage."""

    job_id: int
    keyword: str
    location: str
    cached: bool
    total: int
    places: List[PlaceItem]


def _build_map_url(name: str, address: Optional[str], lat: Optional[float], lng: Optional[float]) -> str:
    query = f"{name}, {address or ''}".strip(", ")
    if query:
        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"
    if lat is not None and lng is not None:
        return f"https://www.google.com/maps?q={lat},{lng}"
    return ""


@router.get("/search", response_model=FastAreaSearchResponse)
async def fast_area_search(
    keyword: str = Query(..., min_length=1, description="Place type or name, e.g. Pre School, Hospital"),
    location: str = Query(..., min_length=1, description="City or area, e.g. Ahmedabad, Surat"),
    limit: int = Query(100, ge=1, le=200),
    refresh: bool = Query(False, description="Force live fetch instead of cached DB results"),
):
    """
    Fast area search & bulk storage API.

    - Checks local database cache first for instant (<50ms) results unless `refresh=true`.
    - Otherwise fetches up to `limit` places across the whole area, bulk-stores them in a single transaction, and returns them immediately.
    """
    kw_clean = keyword.strip()
    loc_clean = location.strip()

    if not refresh:
        with get_db_context() as db:
            cached_rows = (
                db.query(Business)
                .filter(
                    Business.keyword.ilike(kw_clean),
                    Business.location.ilike(loc_clean),
                )
                .order_by(desc(Business.id))
                .limit(limit)
                .all()
            )
            if cached_rows:
                return FastAreaSearchResponse(
                    job_id=cached_rows[0].search_job_id,
                    keyword=kw_clean,
                    location=loc_clean,
                    cached=True,
                    total=len(cached_rows),
                    places=[PlaceItem.model_validate(b) for b in cached_rows],
                )

    found = await places_service.text_search(query=f"{kw_clean} in {loc_clean}", max_results=limit)

    with get_db_context() as db:
        job = SearchJob(
            name=f"Fast API: {kw_clean} in {loc_clean}",
            keywords=[kw_clean],
            locations=[loc_clean],
            settings={"fast_mode": True, "source": "places_api"},
            status=SearchJobStatus.COMPLETED,
            progress=100.0,
            total_combinations=1,
            completed_combinations=1,
            total_results=len(found),
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )
        db.add(job)
        db.flush()

        new_records: List[Business] = []
        for p in found:
            lat = p.location.get("lat") if p.location else None
            lng = p.location.get("lng") if p.location else None
            phone = p.phone.split(";")[0].split(",")[0].strip() if p.phone else None
            new_records.append(
                Business(
                    search_job_id=job.id,
                    source=BusinessSource.GOOGLE_PLACES,
                    source_id=p.place_id,
                    source_url=_build_map_url(p.name, p.formatted_address, lat, lng),
                    keyword=kw_clean,
                    location=loc_clean,
                    company_name=p.name,
                    category=p.types[0] if p.types else None,
                    website=p.website,
                    phone=phone,
                    email=p.email,
                    emails=[p.email] if p.email else [],
                    address=p.formatted_address,
                    formatted_address=p.formatted_address,
                    latitude=lat,
                    longitude=lng,
                    rating=p.rating,
                    reviews_count=p.user_ratings_total,
                    business_status=p.business_status,
                    opening_hours=p.opening_hours,
                    hours_text=places_service.format_opening_hours(p.opening_hours),
                    raw_data=p.raw_data,
                    verification_status=VerificationStatus.PARTIAL if (phone or p.website or p.email) else VerificationStatus.UNVERIFIED,
                )
            )

        if new_records:
            db.add_all(new_records)
        db.commit()
        for rec in new_records:
            db.refresh(rec)

        return FastAreaSearchResponse(
            job_id=job.id,
            keyword=kw_clean,
            location=loc_clean,
            cached=False,
            total=len(new_records),
            places=[PlaceItem.model_validate(b) for b in new_records],
        )


@router.get("/", response_model=List[PlaceItem])
async def list_stored_places(
    keyword: Optional[str] = None,
    location: Optional[str] = None,
    job_id: Optional[int] = None,
    search: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
):
    """Query stored places from the database."""
    with get_db_context() as db:
        query = db.query(Business)
        if job_id is not None:
            query = query.filter(Business.search_job_id == job_id)
        if keyword:
            query = query.filter(Business.keyword.ilike(f"%{keyword}%"))
        if location:
            query = query.filter(Business.location.ilike(f"%{location}%"))
        if search:
            term = f"%{search}%"
            query = query.filter(
                or_(
                    Business.company_name.ilike(term),
                    Business.address.ilike(term),
                    Business.phone.ilike(term),
                    Business.email.ilike(term),
                )
            )
        rows = query.order_by(desc(Business.id)).limit(limit).all()
        return [PlaceItem.model_validate(b) for b in rows]


@router.post("/", response_model=PlaceItem)
async def store_place(payload: PlaceCreate):
    """Store a custom place directly in the database so it appears in the extension."""
    with get_db_context() as db:
        job_id = payload.job_id
        if job_id is None:
            job = SearchJob(
                name=f"Custom Places ({payload.location})",
                keywords=[payload.keyword],
                locations=[payload.location],
                settings={"source": "manual_api"},
                status=SearchJobStatus.COMPLETED,
                progress=100.0,
                total_combinations=1,
                completed_combinations=1,
                total_results=1,
                started_at=datetime.utcnow(),
                completed_at=datetime.utcnow(),
            )
            db.add(job)
            db.flush()
            job_id = job.id

        phone = payload.phone.split(";")[0].split(",")[0].strip() if payload.phone else None
        place = Business(
            search_job_id=job_id,
            source=BusinessSource.MANUAL_ENTRY,
            source_url=_build_map_url(payload.company_name, payload.address, payload.latitude, payload.longitude),
            keyword=payload.keyword,
            location=payload.location,
            company_name=payload.company_name,
            category=payload.category,
            website=payload.website,
            phone=phone,
            email=payload.email,
            emails=[payload.email] if payload.email else [],
            address=payload.address,
            formatted_address=payload.address,
            latitude=payload.latitude,
            longitude=payload.longitude,
            hours_text=payload.hours_text,
            rating=payload.rating,
            reviews_count=payload.reviews_count or 0,
            verification_status=VerificationStatus.VERIFIED if (phone or payload.email) else VerificationStatus.UNVERIFIED,
        )
        db.add(place)
        db.commit()
        db.refresh(place)
        return PlaceItem.model_validate(place)


@router.get("/map")
async def get_map_geojson(
    keyword: Optional[str] = None,
    location: Optional[str] = None,
    job_id: Optional[int] = None,
    limit: int = Query(200, ge=1, le=500),
):
    """Return GeoJSON FeatureCollection of stored places for map rendering."""
    with get_db_context() as db:
        query = db.query(Business).filter(
            Business.latitude.isnot(None),
            Business.longitude.isnot(None),
        )
        if job_id is not None:
            query = query.filter(Business.search_job_id == job_id)
        if keyword:
            query = query.filter(Business.keyword.ilike(f"%{keyword}%"))
        if location:
            query = query.filter(Business.location.ilike(f"%{location}%"))

        rows = query.order_by(desc(Business.id)).limit(limit).all()
        features = [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [b.longitude, b.latitude],
                },
                "properties": {
                    "id": b.id,
                    "name": b.company_name,
                    "category": b.category,
                    "address": b.formatted_address or b.address,
                    "phone": b.phone,
                    "website": b.website,
                    "hours": b.hours_text,
                    "map_link": b.source_url,
                },
            }
            for b in rows
        ]
        return {
            "type": "FeatureCollection",
            "count": len(features),
            "features": features,
        }


@router.delete("/{place_id}")
async def delete_place(place_id: int):
    """Delete a stored place by ID."""
    with get_db_context() as db:
        place = db.query(Business).filter(Business.id == place_id).first()
        if not place:
            raise HTTPException(status_code=404, detail="Place not found")
        db.delete(place)
        db.commit()
        return {"deleted": True, "id": place_id}
