"""Configuration management for the backend."""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "Business Research Assistant"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"

    # API
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = "sqlite:///./data/business_research.db"
    DATABASE_ECHO: bool = False

    # Google Maps Platform API
    GOOGLE_MAPS_API_KEY: Optional[str] = Field(default=None, alias="GOOGLE_MAPS_API_KEY")
    GOOGLE_PLACES_API_KEY: Optional[str] = Field(default=None, alias="GOOGLE_PLACES_API_KEY")
    USE_GOOGLE_PLACES_NEW: bool = True

    # Geoapify Free Places & Geocoding API
    GEOAPIFY_API_KEY: Optional[str] = Field(default=None, alias="GEOAPIFY_API_KEY")

    # Search Settings
    DEFAULT_DELAY_BETWEEN_REQUESTS: float = 2.0
    DEFAULT_MAX_WEBSITES_PER_JOB: int = 50
    DEFAULT_WEBSITE_RESEARCH_TIMEOUT: int = 30
    DEFAULT_MAX_CONCURRENT_REQUESTS: int = 3

    # Website Research
    RESPECT_ROBOTS_TXT: bool = True
    USER_AGENT: str = "BusinessResearchBot/1.0 (+https://example.com/bot)"
    REQUEST_TIMEOUT: int = 30
    MAX_RETRIES: int = 3
    BACKOFF_FACTOR: float = 1.0

    # CORS
    ALLOWED_ORIGINS: list = [
        "chrome-extension://*",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"


settings = Settings()

# Ensure data directory exists
Path("data").mkdir(exist_ok=True)
Path("logs").mkdir(exist_ok=True)
Path("exports").mkdir(exist_ok=True)