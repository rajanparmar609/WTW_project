"""Export API routes."""

from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from io import BytesIO

from backend.services.export_service import ExportService, ExportOptions
from backend.models.business import BusinessSource, VerificationStatus
from backend.database import get_db_context

router = APIRouter(prefix="/exports", tags=["Exports"])
service = ExportService()


class ExportRequest(BaseModel):
    format: str = "csv"  # csv, json, excel
    include_verified_only: bool = False
    include_unverified: bool = True
    selected_ids: Optional[List[int]] = None
    job_id: Optional[int] = None
    keyword_filter: Optional[str] = None
    location_filter: Optional[str] = None
    source_filter: Optional[List[str]] = None
    verification_filter: Optional[List[str]] = None
    include_headers: bool = True
    custom_fields: Optional[List[str]] = None


class ExportPreviewResponse(BaseModel):
    record_count: int
    fields: List[str]
    sample: List[dict]


@router.post("/preview", response_model=ExportPreviewResponse)
async def preview_export(request: ExportRequest):
    """Preview export data without downloading."""
    options = ExportOptions(
        format=request.format,
        include_verified_only=request.include_verified_only,
        include_unverified=request.include_unverified,
        selected_ids=request.selected_ids,
        job_id=request.job_id,
        keyword_filter=request.keyword_filter,
        location_filter=request.location_filter,
        source_filter=[BusinessSource(s) for s in request.source_filter] if request.source_filter else None,
        verification_filter=[VerificationStatus(s) for s in request.verification_filter] if request.verification_filter else None,
        include_headers=request.include_headers,
        custom_fields=request.custom_fields,
    )

    count = service.get_exportable_count(options)

    # Get sample data (first 5 records)
    with get_db_context() as db:
        from backend.models.business import Business
        query = db.query(Business)

        if options.job_id:
            query = query.filter(Business.search_job_id == options.job_id)
        if options.selected_ids:
            query = query.filter(Business.id.in_(options.selected_ids))
        if options.keyword_filter:
            query = query.filter(Business.keyword.ilike(f"%{options.keyword_filter}%"))
        if options.location_filter:
            query = query.filter(Business.location.ilike(f"%{options.location_filter}%"))
        if options.source_filter:
            query = query.filter(Business.source.in_(options.source_filter))
        if options.verification_filter:
            query = query.filter(Business.verification_status.in_(options.verification_filter))
        elif options.include_verified_only:
            query = query.filter(Business.verification_status == VerificationStatus.VERIFIED)
        elif not options.include_unverified:
            query = query.filter(Business.verification_status != VerificationStatus.UNVERIFIED)

        businesses = query.order_by(Business.id).limit(5).all()

    fields = options.custom_fields or service.DEFAULT_FIELDS
    sample = []
    for idx, business in enumerate(businesses, 1):
        row = service._business_to_row(business, idx, fields)
        sample.append(row)

    return ExportPreviewResponse(
        record_count=count,
        fields=fields,
        sample=sample,
    )


@router.post("/download")
async def download_export(request: ExportRequest):
    """Download exported data."""
    options = ExportOptions(
        format=request.format,
        include_verified_only=request.include_verified_only,
        include_unverified=request.include_unverified,
        selected_ids=request.selected_ids,
        job_id=request.job_id,
        keyword_filter=request.keyword_filter,
        location_filter=request.location_filter,
        source_filter=[BusinessSource(s) for s in request.source_filter] if request.source_filter else None,
        verification_filter=[VerificationStatus(s) for s in request.verification_filter] if request.verification_filter else None,
        include_headers=request.include_headers,
        custom_fields=request.custom_fields,
    )

    result = service.export(options)

    if not result.success:
        raise HTTPException(status_code=500, detail=result.error)

    # Determine media type
    media_types = {
        "csv": "text/csv",
        "json": "application/json",
        "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }

    media_type = media_types.get(options.format.lower(), "application/octet-stream")

    return StreamingResponse(
        BytesIO(result.data),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{result.filename}"'},
    )


@router.get("/fields")
async def get_export_fields():
    """Get available export fields grouped by category."""
    return service.get_field_choices()


@router.get("/count")
async def get_export_count(
    job_id: Optional[int] = None,
    keyword_filter: Optional[str] = None,
    location_filter: Optional[str] = None,
    include_verified_only: bool = False,
    include_unverified: bool = True,
):
    """Get count of exportable records."""
    options = ExportOptions(
        job_id=job_id,
        keyword_filter=keyword_filter,
        location_filter=location_filter,
        include_verified_only=include_verified_only,
        include_unverified=include_unverified,
    )
    count = service.get_exportable_count(options)
    return {"count": count}