"""Businesses API routes."""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_, and_

from backend.models.business import Business, BusinessSource, VerificationStatus
from backend.database import get_db_context

router = APIRouter(prefix="/businesses", tags=["Businesses"])


# Pydantic models
class BusinessResponse(BaseModel):
    id: int
    search_job_id: int
    source: str
    source_id: Optional[str]
    source_url: Optional[str]
    keyword: Optional[str]
    location: Optional[str]
    company_name: str
    category: Optional[str]
    subcategory: Optional[str]
    website: Optional[str]
    phone: Optional[str]
    phone_numbers: List[str]
    email: Optional[str]
    emails: List[str]
    address: Optional[str]
    formatted_address: Optional[str]
    street_number: Optional[str]
    route: Optional[str]
    locality: Optional[str]
    administrative_area_level_1: Optional[str]
    administrative_area_level_2: Optional[str]
    country: Optional[str]
    postal_code: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    place_id: Optional[str]
    rating: Optional[float]
    reviews_count: Optional[int]
    price_level: Optional[int]
    business_status: Optional[str]
    hours_text: Optional[str]
    opening_hours: Optional[dict]
    social_media: dict
    verification_status: str
    verified_at: Optional[datetime]
    verification_source: Optional[str]
    verification_notes: Optional[str]
    is_duplicate: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BusinessUpdate(BaseModel):
    company_name: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    website: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    formatted_address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    rating: Optional[float] = None
    verification_status: Optional[str] = None
    verification_notes: Optional[str] = None
    is_duplicate: Optional[bool] = None


class BusinessStats(BaseModel):
    total: int
    verified: int
    unverified: int
    by_source: dict
    by_verification: dict
    by_keyword: dict
    by_location: dict


# Routes
@router.get("/", response_model=List[BusinessResponse])
async def list_businesses(
    skip: int = 0,
    limit: int = 50,
    job_id: Optional[int] = None,
    keyword: Optional[str] = None,
    location: Optional[str] = None,
    source: Optional[str] = None,
    verification_status: Optional[str] = None,
    search: Optional[str] = None,
    include_google_places: bool = True,
):
    """List businesses with filters."""
    with get_db_context() as db:
        query = db.query(Business)

        if job_id:
            query = query.filter(Business.search_job_id == job_id)

        if keyword:
            query = query.filter(Business.keyword.ilike(f"%{keyword}%"))

        if location:
            query = query.filter(Business.location.ilike(f"%{location}%"))

        if source:
            try:
                source_enum = BusinessSource(source)
                query = query.filter(Business.source == source_enum)
            except ValueError:
                pass

        if verification_status:
            try:
                status_enum = VerificationStatus(verification_status)
                query = query.filter(Business.verification_status == status_enum)
            except ValueError:
                pass

        if search:
            search_term = f"%{search}%"
            query = query.filter(
                or_(
                    Business.company_name.ilike(search_term),
                    Business.email.ilike(search_term),
                    Business.phone.ilike(search_term),
                    Business.address.ilike(search_term),
                    Business.category.ilike(search_term),
                )
            )

        # Exclude Google Places restricted content by default
        if not include_google_places:
            query = query.filter(Business.source != BusinessSource.GOOGLE_PLACES)

        businesses = query.order_by(desc(Business.created_at)).offset(skip).limit(limit).all()
        return [BusinessResponse.model_validate(b) for b in businesses]


@router.get("/stats", response_model=BusinessStats)
async def get_business_stats(job_id: Optional[int] = None):
    """Get business statistics."""
    with get_db_context() as db:
        query = db.query(Business)
        if job_id:
            query = query.filter(Business.search_job_id == job_id)

        businesses = query.all()

        total = len(businesses)
        verified = sum(1 for b in businesses if b.verification_status == VerificationStatus.VERIFIED)
        unverified = sum(1 for b in businesses if b.verification_status == VerificationStatus.UNVERIFIED)

        by_source = {}
        for b in businesses:
            src = b.source.value if b.source else "unknown"
            by_source[src] = by_source.get(src, 0) + 1

        by_verification = {}
        for b in businesses:
            status = b.verification_status.value if b.verification_status else "unknown"
            by_verification[status] = by_verification.get(status, 0) + 1

        by_keyword = {}
        for b in businesses:
            kw = b.keyword or "unknown"
            by_keyword[kw] = by_keyword.get(kw, 0) + 1

        by_location = {}
        for b in businesses:
            loc = b.location or "unknown"
            by_location[loc] = by_location.get(loc, 0) + 1

        return BusinessStats(
            total=total,
            verified=verified,
            unverified=unverified,
            by_source=by_source,
            by_verification=by_verification,
            by_keyword=by_keyword,
            by_location=by_location,
        )


@router.get("/{business_id}", response_model=BusinessResponse)
async def get_business(business_id: int):
    """Get a business by ID."""
    with get_db_context() as db:
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")
        return BusinessResponse.model_validate(business)


@router.put("/{business_id}", response_model=BusinessResponse)
async def update_business(business_id: int, update_data: BusinessUpdate):
    """Update a business record."""
    with get_db_context() as db:
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")

        update_dict = update_data.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            if key == "verification_status" and value:
                try:
                    value = VerificationStatus(value)
                except ValueError:
                    continue
            if hasattr(business, key):
                setattr(business, key, value)

        db.commit()
        db.refresh(business)
        return BusinessResponse.model_validate(business)


@router.delete("/{business_id}")
async def delete_business(business_id: int):
    """Delete a business record."""
    with get_db_context() as db:
        business = db.query(Business).filter(Business.id == business_id).first()
        if not business:
            raise HTTPException(status_code=404, detail="Business not found")
        db.delete(business)
        db.commit()
        return {"message": "Business deleted", "id": business_id}


@router.post("/bulk-delete")
async def bulk_delete_businesses(ids: List[int]):
    """Delete multiple businesses."""
    with get_db_context() as db:
        deleted = db.query(Business).filter(Business.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
        return {"message": f"Deleted {deleted} businesses", "deleted_count": deleted}


@router.post("/bulk-update-verification")
async def bulk_update_verification(ids: List[int], status: str):
    """Bulk update verification status."""
    try:
        status_enum = VerificationStatus(status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid verification status")

    with get_db_context() as db:
        updated = db.query(Business).filter(Business.id.in_(ids)).update(
            {Business.verification_status: status_enum},
            synchronize_session=False,
        )
        db.commit()
        return {"message": f"Updated {updated} businesses", "updated_count": updated}


@router.get("/sources/list")
async def list_sources():
    """List available data sources."""
    return [{"value": s.value, "label": s.value.replace("_", " ").title()} for s in BusinessSource]


@router.get("/verification-statuses/list")
async def list_verification_statuses():
    """List available verification statuses."""
    return [{"value": s.value, "label": s.value.replace("_", " ").title()} for s in VerificationStatus]