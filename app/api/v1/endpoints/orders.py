"""
Orders API endpoints - Full CRUD operations with geospatial support
"""
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
import math

from app.db.session import get_db
from app.services.orders import OrderService
from app.schemas.orders import (
    OrderResponse,
    OrderCreate,
    OrderUpdate,
    OrderListResponse,
    OrderSearchParams,
    GeospatialStats
)

router = APIRouter()


@router.get("/", response_model=OrderListResponse)
async def list_orders(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(50, ge=1, le=1000, description="Page size"),
    lat: Optional[float] = Query(None, ge=-90, le=90, description="Search center latitude"),
    lon: Optional[float] = Query(None, ge=-180, le=180, description="Search center longitude"),
    radius_km: Optional[float] = Query(None, gt=0, le=100, description="Search radius in kilometers"),
    db: Session = Depends(get_db)
):
    """
    List orders with pagination and optional geospatial filtering
    
    - **page**: Page number (1-based)
    - **size**: Number of orders per page (max 1000)
    - **lat/lon/radius_km**: Optional geospatial search within radius
    """
    skip = (page - 1) * size
    
    # Build search parameters
    search_params = None
    if lat is not None and lon is not None and radius_km is not None:
        search_params = OrderSearchParams(
            lat=lat, 
            lon=lon, 
            radius_km=radius_km, 
            start_date=None, 
            end_date=None
        )
    
    # Get orders and total count
    orders, total = OrderService.get_orders(db, skip=skip, limit=size, search_params=search_params)
    
    # Calculate pagination info
    pages = math.ceil(total / size) if total > 0 else 1
    
    return OrderListResponse(
        orders=[OrderResponse.model_validate(order) for order in orders],
        total=total,
        page=page,
        size=size,
        pages=pages
    )


@router.get("/stats", response_model=GeospatialStats)
async def get_order_statistics(db: Session = Depends(get_db)):
    """
    Get statistical overview of orders including geospatial bounds
    """
    stats = OrderService.get_geospatial_stats(db)
    return GeospatialStats(**stats)


@router.get("/nearby")
async def get_nearby_orders(
    lat: float = Query(..., ge=-90, le=90, description="Center latitude"),
    lon: float = Query(..., ge=-180, le=180, description="Center longitude"),
    radius_km: float = Query(..., gt=0, le=50, description="Search radius in kilometers"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of orders to return"),
    db: Session = Depends(get_db)
):
    """
    Find orders within a specific radius of a geographic point
    
    Useful for:
    - Finding deliveries near a depot location
    - Route planning optimization
    - Geographic analysis
    """
    orders = OrderService.get_orders_within_radius(
        db=db,
        center_lat=lat,
        center_lon=lon,
        radius_km=radius_km,
        limit=limit
    )
    
    return {
        "center": {"lat": lat, "lon": lon},
        "radius_km": radius_km,
        "count": len(orders),
        "orders": [OrderResponse.model_validate(order) for order in orders]
    }


@router.post("/", response_model=OrderResponse, status_code=201)
async def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new delivery order
    
    The system will automatically:
    - Generate a unique UUID
    - Create PostGIS geometry from lat/lon
    - Set creation timestamps
    """
    try:
        order = OrderService.create_order(db, order_data)
        return OrderResponse.model_validate(order)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create order: {str(e)}")


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get a specific order by ID
    """
    order = OrderService.get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return OrderResponse.model_validate(order)


@router.put("/{order_id}", response_model=OrderResponse)
async def update_order(
    order_id: UUID,
    order_data: OrderUpdate,
    db: Session = Depends(get_db)
):
    """
    Update an existing order
    
    Only provided fields will be updated.
    If lat/lon are updated, PostGIS geometry will be automatically recalculated.
    """
    order = OrderService.update_order(db, order_id, order_data)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return OrderResponse.model_validate(order)


@router.delete("/{order_id}")
async def delete_order(
    order_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Delete an order
    """
    success = OrderService.delete_order(db, order_id)
    if not success:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return {"message": "Order deleted successfully"}


@router.get("/volume/daily")
async def get_daily_order_volume(
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD format)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD format)"),
    db: Session = Depends(get_db)
):
    """
    Get daily order volume analysis
    
    Returns the number of orders per day, useful for:
    - Understanding delivery demand patterns
    - Capacity planning
    - Seasonal analysis
    - Business intelligence
    
    **Parameters:**
    - **start_date**: Optional start date filter (YYYY-MM-DD)
    - **end_date**: Optional end date filter (YYYY-MM-DD)
    
    **Returns:**
    - List of daily volumes with date and order count
    - Summary statistics (total days, average daily volume, peak day, etc.)
    """
    try:
        from sqlalchemy import func, extract, text
        from app.models.core import Order
        
        # Build base query
        query = db.query(
            func.date(Order.ts).label('date'),
            func.count(Order.id).label('order_count')
        ).where(
            Order.ts.isnot(None)
        )
        
        # Add date filters if provided
        if start_date:
            query = query.filter(func.date(Order.ts) >= start_date)
        if end_date:
            query = query.filter(func.date(Order.ts) <= end_date)
        
        # Group by date and order by date
        query = query.group_by(func.date(Order.ts)).order_by(func.date(Order.ts))
        
        # Execute query
        daily_volumes = query.all()
        
        # Convert to list of dictionaries
        volume_data = []
        for date, count in daily_volumes:
            volume_data.append({
                "date": str(date),
                "order_count": count
            })
        
        # Calculate summary statistics
        if volume_data:
            order_counts = [item['order_count'] for item in volume_data]
            total_orders = sum(order_counts)
            total_days = len(volume_data)
            avg_daily_volume = total_orders / total_days if total_days > 0 else 0
            peak_day = max(volume_data, key=lambda x: x['order_count'])
            min_day = min(volume_data, key=lambda x: x['order_count'])
            
            summary = {
                "total_days": total_days,
                "total_orders": total_orders,
                "avg_daily_volume": round(avg_daily_volume, 2),
                "peak_day": {
                    "date": peak_day['date'],
                    "order_count": peak_day['order_count']
                },
                "slowest_day": {
                    "date": min_day['date'],
                    "order_count": min_day['order_count']
                },
                "date_range": {
                    "start": volume_data[0]['date'],
                    "end": volume_data[-1]['date']
                }
            }
        else:
            summary = {
                "total_days": 0,
                "total_orders": 0,
                "avg_daily_volume": 0,
                "peak_day": None,
                "slowest_day": None,
                "date_range": None
            }
        
        return {
            "daily_volumes": volume_data,
            "summary": summary
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error calculating daily volume: {str(e)}"
        )
