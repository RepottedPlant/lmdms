"""
Pydantic schemas for Orders API
"""
from datetime import datetime
from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field


class OrderBase(BaseModel):
    """Base order schema"""
    ts: datetime = Field(..., description="Delivery timestamp")
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lon: float = Field(..., ge=-180, le=180, description="Longitude")
    weight: Optional[float] = Field(None, description="Package weight in kg")
    volume: Optional[float] = Field(None, description="Package volume in cubic meters")
    address: Optional[str] = Field(None, description="Delivery address")
    customer_name: Optional[str] = Field(None, description="Customer name")
    phone: Optional[str] = Field(None, description="Customer phone")
    notes: Optional[str] = Field(None, description="Additional notes")


class OrderCreate(OrderBase):
    """Schema for creating a new order"""
    pass


class OrderUpdate(BaseModel):
    """Schema for updating an order"""
    ts: Optional[datetime] = None
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    weight: Optional[float] = None
    volume: Optional[float] = None
    address: Optional[str] = None
    customer_name: Optional[str] = None
    phone: Optional[str] = None
    notes: Optional[str] = None


class OrderResponse(OrderBase):
    """Schema for order responses"""
    id: UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class OrderListResponse(BaseModel):
    """Schema for paginated order list"""
    orders: list[OrderResponse]
    total: int
    page: int
    size: int
    pages: int


class OrderSearchParams(BaseModel):
    """Schema for order search parameters"""
    lat: Optional[float] = Field(None, ge=-90, le=90, description="Search center latitude")
    lon: Optional[float] = Field(None, ge=-180, le=180, description="Search center longitude")
    radius_km: Optional[float] = Field(None, gt=0, le=100, description="Search radius in kilometers")
    start_date: Optional[datetime] = Field(None, description="Start date filter")
    end_date: Optional[datetime] = Field(None, description="End date filter")


class GeospatialStats(BaseModel):
    """Schema for comprehensive order statistics"""
    total_orders: int
    date_range: Dict[str, Optional[datetime]]
    geographic_bounds: Dict[str, float]
    avg_distance_km: Optional[float] = None
    
    # Vehicle recommendation statistics
    avg_weight_kg: Optional[float] = Field(None, description="Average package weight in kg")
    avg_volume_m3: Optional[float] = Field(None, description="Average package volume in cubic meters")
    weight_std_dev: Optional[float] = Field(None, description="Standard deviation of package weights")
    volume_std_dev: Optional[float] = Field(None, description="Standard deviation of package volumes")
    orders_per_day: Optional[float] = Field(None, description="Average orders per day")
    peak_day_orders: Optional[int] = Field(None, description="Maximum orders in a single day")
    min_day_orders: Optional[int] = Field(None, description="Minimum orders in a single day")
    total_weight_kg: Optional[float] = Field(None, description="Total weight of all packages")
    total_volume_m3: Optional[float] = Field(None, description="Total volume of all packages")
    
    # Distribution data for enhanced vehicle recommendations
    weight_distribution: Optional[Dict[str, Any]] = Field(None, description="Weight distribution histogram and percentiles")
    volume_distribution: Optional[Dict[str, Any]] = Field(None, description="Volume distribution histogram and percentiles")
