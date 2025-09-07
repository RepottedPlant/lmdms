"""
Multi-City Support Models
"""
import uuid
from datetime import datetime
from typing import Optional, TYPE_CHECKING

from sqlalchemy import Integer, String, Boolean, DateTime, Text, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geography

from app.db.database import Base

# Forward references for type checking
if TYPE_CHECKING:
    from app.models.core import Order
    from app.models.siting import Depot
    from app.models.routing import OptimizationResult


class City(Base):
    """City/Region model for multi-city support"""
    __tablename__ = "cities"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    region: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC")
    currency: Mapped[str] = mapped_column(String(10), default="USD")
    city_bounds: Mapped[Optional[str]] = mapped_column(Geography("POLYGON", 4326), nullable=True)
    population: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    area_sq_km: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    city_center: Mapped[Optional[str]] = mapped_column(Geography("POINT", 4326), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default="CURRENT_TIMESTAMP")
    
    # Relationships (using string references and lazy loading to avoid circular imports)
    orders = relationship("Order", back_populates="city", lazy="select")
    depots = relationship("Depot", back_populates="city", lazy="select")
    optimization_results = relationship("OptimizationResult", back_populates="city", lazy="select")
    
    def __repr__(self):
        return f"<City(id={self.id}, name='{self.name}', country='{self.country}')>"
