"""
Depot siting models for optimization scenarios and results
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime, Float, Integer, String, JSON, Text,
    ForeignKey, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geography

from app.db.database import Base


class SitingScenario(Base):
    """Siting scenario model"""
    __tablename__ = "siting_scenarios"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    params: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    depots = relationship("Depot", back_populates="scenario")
    optimization_results = relationship("OptimizationResult", back_populates="scenario")
class Depot(Base):
    """Depot model"""
    __tablename__ = "depots"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("siting_scenarios.id"), nullable=False
    )
    geom: Mapped[str] = mapped_column(
        Geography(geometry_type='POINT', srid=4326), nullable=False
    )
    label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    capacity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # City support fields
    city_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("cities.id"), nullable=True)
    service_cities: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON array of city IDs this depot serves

    # Relationships
    city = relationship("City", back_populates="depots")
    scenario = relationship("SitingScenario", back_populates="depots")
    routes = relationship("Route", back_populates="depot")

    __table_args__ = (
        Index('idx_depots_geom', 'geom', postgresql_using='gist'),
    )