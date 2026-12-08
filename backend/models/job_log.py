"""Job log models."""

import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, Index
from sqlalchemy.orm import relationship
from backend.database import Base


class LogLevel(str, enum.Enum):
    """Log levels."""
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class JobLog(Base):
    """Job log model for tracking search job events."""

    __tablename__ = "job_logs"

    id = Column(Integer, primary_key=True, index=True)
    search_job_id = Column(Integer, ForeignKey("search_jobs.id", ondelete="CASCADE"), nullable=False, index=True)

    level = Column(Enum(LogLevel), default=LogLevel.INFO, nullable=False)
    message = Column(Text, nullable=False)
    details = Column(Text, nullable=True)  # JSON or additional details

    # Context
    keyword = Column(String(255), nullable=True, index=True)
    location = Column(String(255), nullable=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id"), nullable=True, index=True)

    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    search_job = relationship("SearchJob", back_populates="logs")

    # Indexes
    __table_args__ = (
        Index("ix_job_log_job_level", "search_job_id", "level"),
        Index("ix_job_log_created", "created_at"),
    )

    def __repr__(self):
        return f"<JobLog(id={self.id}, job_id={self.search_job_id}, level='{self.level}')>"