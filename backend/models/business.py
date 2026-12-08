"""Business models."""

import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, JSON, Float, Boolean, Index
from sqlalchemy.orm import relationship
from backend.database import Base


class BusinessSource(str, enum.Enum):
    """Source of business data."""
    GOOGLE_PLACES = "google_places"
    WEBSITE_RESEARCH = "website_research"
    MANUAL_ENTRY = "manual_entry"
    IMPORT = "import"
    OTHER = "other"


class VerificationStatus(str, enum.Enum):
    """Verification status of business contact info."""
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    FAILED = "failed"
    PARTIAL = "partial"
    NOT_APPLICABLE = "not_applicable"


class Business(Base):
    """Business model for storing business information."""

    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True)

    # Search job reference
    search_job_id = Column(Integer, ForeignKey("search_jobs.id", ondelete="CASCADE"), nullable=False, index=True)

    # Source identification
    source = Column(Enum(BusinessSource), default=BusinessSource.OTHER, nullable=False, index=True)
    source_id = Column(String(255), nullable=True, index=True)  # e.g., Google Place ID
    source_url = Column(String(500), nullable=True)  # URL where data was found

    # Search context
    keyword = Column(String(255), nullable=True, index=True)
    location = Column(String(255), nullable=True, index=True)

    # Basic business info
    company_name = Column(String(500), nullable=False, index=True)
    category = Column(String(255), nullable=True, index=True)
    subcategory = Column(String(255), nullable=True)

    # Contact information
    website = Column(String(500), nullable=True)
    phone = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True, index=True)

    # Address
    address = Column(Text, nullable=True)
    formatted_address = Column(Text, nullable=True)
    street_number = Column(String(50), nullable=True)
    route = Column(String(255), nullable=True)
    locality = Column(String(255), nullable=True)
    administrative_area_level_1 = Column(String(255), nullable=True)
    administrative_area_level_2 = Column(String(255), nullable=True)
    country = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)

    # Coordinates
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Google Places specific
    place_id = Column(String(255), nullable=True, index=True)
    rating = Column(Float, nullable=True)
    reviews_count = Column(Integer, nullable=True)
    price_level = Column(Integer, nullable=True)
    business_status = Column(String(50), nullable=True)

    # Hours
    opening_hours = Column(JSON, nullable=True)  # Structured hours
    hours_text = Column(Text, nullable=True)  # Human readable

    # Additional info
    phone_numbers = Column(JSON, nullable=True, default=list)  # All found phones
    emails = Column(JSON, nullable=True, default=list)  # All found emails
    social_media = Column(JSON, nullable=True, default=dict)  # Social media links

    # Verification
    verification_status = Column(Enum(VerificationStatus), default=VerificationStatus.UNVERIFIED, nullable=False, index=True)
    verified_at = Column(DateTime, nullable=True)
    verification_source = Column(String(255), nullable=True)  # URL where verified
    verification_notes = Column(Text, nullable=True)

    # Data quality
    is_duplicate = Column(Boolean, default=False, nullable=False)
    duplicate_of_id = Column(Integer, ForeignKey("businesses.id"), nullable=True)

    # Metadata
    raw_data = Column(JSON, nullable=True)  # Original API response
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    search_job = relationship("SearchJob", back_populates="businesses")

    # Indexes
    __table_args__ = (
        Index("ix_business_company_location", "company_name", "location"),
        Index("ix_business_email_phone", "email", "phone"),
        Index("ix_business_source_source_id", "source", "source_id"),
    )

    def __repr__(self):
        return f"<Business(id={self.id}, name='{self.company_name}', source='{self.source}')>"