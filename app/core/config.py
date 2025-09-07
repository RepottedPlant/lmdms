"""
Application configuration management
"""
import os
from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""
    
    # Database
    database_url: str = Field(
        default="postgresql://postgres:password@localhost:5433/delivery_opt",
        description="Database connection URL"
    )
    database_echo: bool = Field(default=False, description="SQLAlchemy echo")
    
    # API
    api_host: str = Field(default="0.0.0.0", description="API host")
    api_port: int = Field(default=8001, description="API port")
    api_reload: bool = Field(default=True, description="API auto-reload")
    
    # OSRM
    osrm_base_url: str = Field(
        default="http://router.project-osrm.org",
        description="OSRM routing service URL"
    )
    
    # Jsprit
    jsprit_base_url: Optional[str] = Field(
        default="http://localhost:8080/api/v1/vrp",
        description="Jsprit optimization service URL"
    )
    jsprit_time_limit_seconds: int = 600          # server budget for jsprit run
    jsprit_max_wait_seconds: int = 900            # client wait (time_limit + buffer)

    # GraphHopper
    graphhopper_api_key: Optional[str] = Field(
        default=None,
        description="GraphHopper API key"
    )
    
    # Redis
    redis_url: Optional[str] = Field(
        default="redis://localhost:6380",
        description="Redis connection URL"
    )
    
    # Logging
    log_level: str = Field(default="INFO", description="Logging level")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached application settings"""
    return Settings()
