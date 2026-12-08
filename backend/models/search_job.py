"""Search job models."""

import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, JSON, Float, Boolean
from sqlalchemy.orm import relationship
from backend.database import Base


class SearchJobStatus(str, enum.Enum):
    """Status of a search job."""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class SearchJob(Base):
    """Search job model for tracking search operations."""

    __tablename__ = "search_jobs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)

    # Search parameters
    keywords = Column(JSON, nullable=False, default=list)  # List of keywords
    locations = Column(JSON, nullable=False, default=list)  # List of locations

    # Search settings (JSON for flexibility)
    settings = Column(JSON, nullable=True, default=dict)

    # Status and progress
    status = Column(Enum(SearchJobStatus), default=SearchJobStatus.PENDING, nullable=False, index=True)
    progress = Column(Float, default=0.0, nullable=False)
    current_keyword_index = Column(Integer, default=0, nullable=False)
    current_location_index = Column(Integer, default=0, nullable=False)
    total_combinations = Column(Integer, default=0, nullable=False)
    completed_combinations = Column(Integer, default=0, nullable=False)

    # Results summary
    total_results = Column(Integer, default=0, nullable=False)
    verified_results = Column(Integer, default=0, nullable=False)
    failed_results = Column(Integer, default=0, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    # Error tracking
    error_message = Column(Text, nullable=True)

    # Relationships
    businesses = relationship("Business", back_populates="search_job", cascade="all, delete-orphan")
    logs = relationship("JobLog", back_populates="search_job", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<SearchJob(id={self.id}, name='{self.name}', status='{self.status}')>"


class SearchSettings(Base):
    """User-defined search settings template."""

    __tablename__ = "search_settings"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)

    # Default search parameters
    default_keywords = Column(JSON, nullable=True, default=list)
    default_locations = Column(JSON, nullable=True, default=list)

    # Extraction settings
    fast_mode = Column(Boolean, default=False, nullable=False)
    delay_between_requests = Column(Float, default=2.0, nullable=False)
    max_websites_per_job = Column(Integer, default=50, nullable=False)
    website_research_timeout = Column(Integer, default=30, nullable=False)
    extract_email = Column(Boolean, default=True, nullable=False)
    extract_phone = Column(Boolean, default=True, nullable=False)
    extract_lat_lng = Column(Boolean, default=True, nullable=False)
    max_concurrent_requests = Column(Integer, default=3, nullable=False)
    duplicate_detection = Column(Boolean, default=True, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<SearchSettings(id={self.id}, name='{self.name}')>"