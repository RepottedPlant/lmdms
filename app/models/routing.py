"""
Routing models for routes and route stops
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    DateTime, Integer, String, JSON, Text, Float,
    ForeignKey, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class Route(Base):
    """Route model"""
    __tablename__ = "routes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    optimization_result_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("optimization_results.id"), nullable=False
    )
    vehicle_driver_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vehicle_drivers.id"), nullable=False
    )
    depot_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("depots.id"), nullable=True
    )
    kpis: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    vehicle_driver = relationship("VehicleDriver", back_populates="routes")
    optimization_result = relationship("OptimizationResult", back_populates="routes")
    depot = relationship("Depot", back_populates="routes")
    stops = relationship("RouteStop", back_populates="route", order_by="RouteStop.seq")

    # Properties for API compatibility
    @property
    def vehicle_id(self) -> uuid.UUID:
        """Return vehicle_driver_id as vehicle_id for API compatibility"""
        return self.vehicle_driver_id


class RouteStop(Base):
    """Route stop model"""
    __tablename__ = "route_stops"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    route_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("routes.id"), nullable=False
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)  # sequence in route
    eta_ts: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    service_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(50), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    route = relationship("Route", back_populates="stops")
    order = relationship("Order", back_populates="route_stops")

    __table_args__ = (
        Index('idx_route_stops_route_seq', 'route_id', 'seq'),
    )


class OptimizationResult(Base):
    """Optimization result model for route and depot optimization outcomes"""
    __tablename__ = "optimization_results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    scenario_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("siting_scenarios.id"), nullable=True
    )
    optimization_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'routing', 'siting', 'combined'
    objective_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_distance: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    parameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    
    # City support fields
    city_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("cities.id"), nullable=True)
    city_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Relationships
    city = relationship("City", back_populates="optimization_results")
    scenario = relationship("SitingScenario", back_populates="optimization_results")

    __table_args__ = (
        Index('idx_optimization_results_scenario', 'scenario_id'),
        Index('idx_optimization_results_city', 'city_id'),
    )
