"""Export service for exporting business data."""

import csv
import json
import logging
from datetime import datetime
from io import StringIO, BytesIO
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from backend.models.business import Business, BusinessSource, VerificationStatus
from backend.models.search_job import SearchJob
from backend.database import get_db_context

logger = logging.getLogger(__name__)


@dataclass
class ExportOptions:
    """Options for data export."""
    format: str = "csv"  # csv, excel, json
    include_verified_only: bool = False
    include_unverified: bool = True
    selected_ids: Optional[List[int]] = None
    job_id: Optional[int] = None
    keyword_filter: Optional[str] = None
    location_filter: Optional[str] = None
    source_filter: Optional[List[BusinessSource]] = None
    verification_filter: Optional[List[VerificationStatus]] = None
    include_headers: bool = True
    custom_fields: Optional[List[str]] = None


@dataclass
class ExportResult:
    """Result of export operation."""
    success: bool
    data: Optional[bytes] = None
    filename: str = ""
    record_count: int = 0
    error: Optional[str] = None


class ExportService:
    """Service for exporting business data."""

    # Default export fields in order
    DEFAULT_FIELDS = [
        "serial_number",
        "keyword",
        "location",
        "company_name",
        "category",
        "website",
        "phone",
        "email",
        "address",
        "rating",
        "reviews_count",
        "hours",
        "map_link",
        "data_source",
        "verification_status",
    ]

    # All available fields
    ALL_FIELDS = [
        "serial_number",
        "keyword",
        "location",
        "company_name",
        "category",
        "subcategory",
        "website",
        "phone",
        "phone_numbers",
        "email",
        "emails",
        "address",
        "formatted_address",
        "street_number",
        "route",
        "locality",
        "administrative_area_level_1",
        "administrative_area_level_2",
        "country",
        "postal_code",
        "latitude",
        "longitude",
        "place_id",
        "rating",
        "reviews_count",
        "price_level",
        "business_status",
        "hours",
        "opening_hours",
        "social_media",
        "data_source",
        "source_id",
        "source_url",
        "map_link",
        "verification_status",
        "verified_at",
        "verification_source",
        "verification_notes",
        "is_duplicate",
        "created_at",
        "updated_at",
    ]

    def __init__(self):
        pass

    def _build_query(self, options: ExportOptions):
        """Build query based on export options."""
        with get_db_context() as db:
            query = db.query(Business)

            # Filter by job
            if options.job_id:
                query = query.filter(Business.search_job_id == options.job_id)

            # Filter by selected IDs
            if options.selected_ids:
                query = query.filter(Business.id.in_(options.selected_ids))

            # Filter by keyword
            if options.keyword_filter:
                query = query.filter(Business.keyword.ilike(f"%{options.keyword_filter}%"))

            # Filter by location
            if options.location_filter:
                query = query.filter(Business.location.ilike(f"%{options.location_filter}%"))

            # Filter by source
            if options.source_filter:
                query = query.filter(Business.source.in_(options.source_filter))

            # Filter by verification status
            if options.verification_filter:
                query = query.filter(Business.verification_status.in_(options.verification_filter))
            elif options.include_verified_only:
                query = query.filter(Business.verification_status == VerificationStatus.VERIFIED)
            elif not options.include_unverified:
                query = query.filter(Business.verification_status != VerificationStatus.UNVERIFIED)

            return query.order_by(Business.id).all()

    def _business_to_row(self, business: Business, serial: int, fields: List[str]) -> Dict[str, Any]:
        """Convert business to export row."""
        row = {}

        # Basic fields
        map_link = business.source_url or (
            f"https://www.google.com/maps?q={business.latitude},{business.longitude}"
            if business.latitude is not None and business.longitude is not None
            else "Not available"
        )
        ver_status = business.verification_status.value if business.verification_status else "unverified"
        if business.rating is not None:
            rating_display = f"{business.rating} ★"
        elif ver_status == "verified":
            rating_display = "★★★★★ (Verified)"
        elif ver_status == "partial":
            rating_display = "★★★☆☆ (Partial)"
        else:
            rating_display = "★☆☆☆☆ (Bad - Unverified)"

        raw_phone = business.phone or (business.phone_numbers[0] if business.phone_numbers else "")
        primary_phone = raw_phone.split(";")[0].split(",")[0].strip() if raw_phone else "Not available"

        field_map = {
            "serial_number": serial,
            "keyword": business.keyword or "",
            "location": business.location or "",
            "company_name": business.company_name or "",
            "category": business.category or "",
            "subcategory": business.subcategory or "",
            "website": business.website or "No Website",
            "phone": primary_phone,
            "phone_numbers": "; ".join(business.phone_numbers) if business.phone_numbers else "",
            "email": business.email or "Not available",
            "emails": "; ".join(business.emails) if business.emails else "",
            "address": business.address or business.formatted_address or "Not available",
            "formatted_address": business.formatted_address or business.address or "Not available",
            "street_number": business.street_number or "",
            "route": business.route or "",
            "locality": business.locality or "",
            "administrative_area_level_1": business.administrative_area_level_1 or "",
            "administrative_area_level_2": business.administrative_area_level_2 or "",
            "country": business.country or "",
            "postal_code": business.postal_code or "",
            "latitude": business.latitude,
            "longitude": business.longitude,
            "place_id": business.place_id or "",
            "rating": rating_display,
            "reviews_count": business.reviews_count if business.reviews_count is not None else 0,
            "price_level": business.price_level,
            "business_status": business.business_status or "",
            "hours": business.hours_text or "Not available",
            "map_link": map_link,
            "opening_hours": json.dumps(business.opening_hours) if business.opening_hours else "",
            "social_media": json.dumps(business.social_media) if business.social_media else "",
            "data_source": business.source.value if business.source else "",
            "source_id": business.source_id or "",
            "source_url": map_link,
            "verification_status": ver_status,
            "verified_at": business.verified_at.isoformat() if business.verified_at else "",
            "verification_source": business.verification_source or "",
            "verification_notes": business.verification_notes or "",
            "is_duplicate": business.is_duplicate,
            "created_at": business.created_at.isoformat() if business.created_at else "",
            "updated_at": business.updated_at.isoformat() if business.updated_at else "",
        }

        for field in fields:
            row[field] = field_map.get(field, "")

        return row

    def export_csv(self, options: ExportOptions) -> ExportResult:
        """Export data as CSV."""
        try:
            businesses = self._build_query(options)
            fields = options.custom_fields or self.DEFAULT_FIELDS

            output = StringIO()
            writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')

            if options.include_headers:
                writer.writeheader()

            for idx, business in enumerate(businesses, 1):
                row = self._business_to_row(business, idx, fields)
                writer.writerow(row)

            csv_data = output.getvalue().encode('utf-8-sig')  # UTF-8 with BOM for Excel compatibility

            filename = f"business_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

            return ExportResult(
                success=True,
                data=csv_data,
                filename=filename,
                record_count=len(businesses),
            )

        except Exception as e:
            logger.error(f"CSV export failed: {e}")
            return ExportResult(success=False, error=str(e))

    def export_json(self, options: ExportOptions) -> ExportResult:
        """Export data as JSON."""
        try:
            businesses = self._build_query(options)
            fields = options.custom_fields or self.ALL_FIELDS

            data = []
            for idx, business in enumerate(businesses, 1):
                row = self._business_to_row(business, idx, fields)
                # Add raw_data if available
                if "raw_data" in self.ALL_FIELDS and business.raw_data:
                    row["raw_data"] = business.raw_data
                data.append(row)

            json_data = json.dumps(data, indent=2, ensure_ascii=False).encode('utf-8')

            filename = f"business_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

            return ExportResult(
                success=True,
                data=json_data,
                filename=filename,
                record_count=len(businesses),
            )

        except Exception as e:
            logger.error(f"JSON export failed: {e}")
            return ExportResult(success=False, error=str(e))

    def export_excel(self, options: ExportOptions) -> ExportResult:
        """Export data as Excel (requires openpyxl)."""
        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            return ExportResult(success=False, error="openpyxl not installed. Run: pip install openpyxl")

        try:
            businesses = self._build_query(options)
            fields = options.custom_fields or self.DEFAULT_FIELDS

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Business Data"

            # Header style
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

            # Write headers
            if options.include_headers:
                for col_idx, field in enumerate(fields, 1):
                    cell = ws.cell(row=1, column=col_idx, value=field.replace("_", " ").title())
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.alignment = header_alignment

            # Write data
            for row_idx, business in enumerate(businesses, start=2 if options.include_headers else 1):
                row = self._business_to_row(business, row_idx - (1 if options.include_headers else 0), fields)
                for col_idx, field in enumerate(fields, 1):
                    value = row.get(field, "")
                    # Handle special types
                    if isinstance(value, (dict, list)):
                        value = json.dumps(value, ensure_ascii=False)
                    cell = ws.cell(row=row_idx, column=col_idx, value=value)
                    cell.alignment = Alignment(wrap_text=True, vertical="top")

            # Auto-adjust column widths
            for col_idx, field in enumerate(fields, 1):
                max_length = max(
                    len(str(field.replace("_", " ").title())),
                    max((len(str(ws.cell(row=r, column=col_idx).value or "")) for r in range(1, ws.max_row + 1)), default=0)
                )
                ws.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 2, 50)

            # Save to bytes
            output = BytesIO()
            wb.save(output)
            excel_data = output.getvalue()

            filename = f"business_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

            return ExportResult(
                success=True,
                data=excel_data,
                filename=filename,
                record_count=len(businesses),
            )

        except Exception as e:
            logger.error(f"Excel export failed: {e}")
            return ExportResult(success=False, error=str(e))

    def export(self, options: ExportOptions) -> ExportResult:
        """Export data in specified format."""
        format_lower = options.format.lower()

        if format_lower == "csv":
            return self.export_csv(options)
        elif format_lower == "json":
            return self.export_json(options)
        elif format_lower in ("excel", "xlsx"):
            return self.export_excel(options)
        else:
            return ExportResult(success=False, error=f"Unsupported format: {options.format}")

    def get_exportable_count(self, options: ExportOptions) -> int:
        """Get count of exportable records."""
        businesses = self._build_query(options)
        return len(businesses)

    def get_field_choices(self) -> Dict[str, List[str]]:
        """Get available field choices grouped by category."""
        return {
            "basic": [
                "serial_number", "keyword", "location", "company_name", "category",
                "website", "phone", "email", "address", "rating", "reviews_count",
                "hours", "data_source", "verification_status",
            ],
            "address": [
                "formatted_address", "street_number", "route", "locality",
                "administrative_area_level_1", "administrative_area_level_2",
                "country", "postal_code",
            ],
            "coordinates": ["latitude", "longitude", "place_id"],
            "details": [
                "subcategory", "phone_numbers", "emails", "price_level",
                "business_status", "opening_hours", "social_media",
            ],
            "source": [
                "source_id", "source_url", "verified_at", "verification_source",
                "verification_notes", "is_duplicate",
            ],
            "timestamps": ["created_at", "updated_at"],
        }