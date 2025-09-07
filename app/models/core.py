"""
Core operational models for orders, drivers, vehicles, and routes
"""
import uuid
from datetime import datetime, time
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, Integer, String, Text, JSON, Time,
    ForeignKey, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geography

from app.db.database import Base


class VehicleDriver(Base):
    """Unified Vehicle-Driver model representing an operational delivery unit"""
    __tablename__ = "vehicle_drivers"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Vehicle information
    vehicle_name: Mapped[str] = mapped_column(String(255), nullable=False)
    license_plate: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True)
    vehicle_type: Mapped[str] = mapped_column(String(50), nullable=False, default="van")
    capacity_weight: Mapped[float] = mapped_column(Float, nullable=False)
    capacity_volume: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    # Driver information
    driver_name: Mapped[str] = mapped_column(String(255), nullable=False)
    driver_phone: Mapped[str] = mapped_column(String(50), nullable=False)
    driver_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    license_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # Operational details
    shift_start: Mapped[time] = mapped_column(Time, nullable=False, default=time(8, 0))
    shift_end:   Mapped[time] = mapped_column(Time, nullable=False, default=time(18, 0))
    hourly_rate: Mapped[Optional[float]] = mapped_column(Float, default=15.0)
    fuel_cost_per_km: Mapped[Optional[float]] = mapped_column(Float, default=0.12)
    
    # Status and tracking
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    current_location_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_location_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_updated: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    scenario_id: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("siting_scenarios.id"), index=True, nullable=True)

    # Relationships
    routes = relationship("Route", back_populates="vehicle_driver")


class DepotVehicleRecommendation(Base):
    """Depot vehicle recommendations based on statistical analysis"""
    __tablename__ = "depot_vehicle_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    depot_lat: Mapped[float] = mapped_column(Float, nullable=False)
    depot_lon: Mapped[float] = mapped_column(Float, nullable=False)
    city_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Daily statistics
    avg_daily_orders: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_daily_weight: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    avg_daily_volume: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    peak_daily_orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    
    # Vehicle recommendations
    recommended_vehicles_total: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    recommended_vans: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recommended_trucks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recommended_motorcycles: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    
    # Capacity utilization factors
    weight_utilization_factor: Mapped[float] = mapped_column(Float, default=0.8)
    volume_utilization_factor: Mapped[float] = mapped_column(Float, default=0.75)
    time_efficiency_factor: Mapped[float] = mapped_column(Float, default=0.9)
    
    # Cost estimates
    estimated_daily_cost: Mapped[float] = mapped_column(Float, default=0)
    cost_per_delivery: Mapped[float] = mapped_column(Float, default=0)
    
    # Analysis metadata
    analysis_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    data_period_days: Mapped[int] = mapped_column(Integer, default=30)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.5)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )


# Keep Vehicle as an alias for backward compatibility
Vehicle = VehicleDriver


class Order(Base):
    """Order model"""
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    ts: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[str] = mapped_column(
        Geography(geometry_type='POINT', srid=4326), nullable=False
    )
    weight: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    volume: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    customer_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    
    # City support fields
    city_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("cities.id"), nullable=True, index=True)
    detected_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)

    # Relationships
    city = relationship("City", back_populates="orders")
    # pod_entries = relationship("POD", back_populates="order")  # TODO: Implement POD model
    route_stops = relationship("RouteStop", back_populates="order")

    __table_args__ = (
        Index('idx_orders_geom', 'geom', postgresql_using='gist'),
        Index('idx_orders_ts', 'ts'),
    )


class Telemetry(Base):
    """Driver telemetry model"""
    __tablename__ = "telemetry"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    driver_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("drivers.id"), nullable=False
    )
    ts: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    geom: Mapped[str] = mapped_column(
        Geography(geometry_type='POINT', srid=4326), nullable=False
    )
    speed: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    battery: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    heading: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Relationships
    # driver = relationship("Driver", back_populates="telemetry")  # TODO: Implement relationship

    __table_args__ = (
        Index('idx_telemetry_driver_ts', 'driver_id', 'ts'),
        Index('idx_telemetry_geom', 'geom', postgresql_using='gist'),
    )


class POD(Base):
    """Proof of Delivery model"""
    __tablename__ = "pod"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id"), nullable=False
    )
    ts: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # photo, signature, etc.
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    geom: Mapped[Optional[str]] = mapped_column(
        Geography(geometry_type='POINT', srid=4326), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    # order = relationship("Order", back_populates="pod_entries")  # TODO: Implement relationship

    __table_args__ = (
        Index('idx_pod_order_ts', 'order_id', 'ts'),
        Index('idx_pod_geom', 'geom', postgresql_using='gist'),
    )


class Notification(Base):
    """Notification model"""
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    channel: Mapped[str] = mapped_column(String(50), nullable=False)  # sms, email, push
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    template: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    status: Mapped[Optional[str]] = mapped_column(String(50), default="pending")
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        Index('idx_notifications_status', 'status'),
        Index('idx_notifications_created_at', 'created_at'),
    )
