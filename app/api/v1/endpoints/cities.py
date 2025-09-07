"""
City Management API Endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from app.db.database import get_db
from app.services.city_service import CityService
from pydantic import BaseModel

router = APIRouter()


class CityCreate(BaseModel):
    name: str
    country: str
    region: Optional[str] = None
    timezone: str = "UTC"
    currency: str = "USD"
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None
    population: Optional[int] = None
    area_sq_km: Optional[float] = None
    is_active: bool = True


class CityResponse(BaseModel):
    id: int
    name: str
    country: str
    region: Optional[str]
    timezone: str
    currency: str
    population: Optional[int]
    area_sq_km: Optional[float]
    is_active: bool
    order_count: int


@router.get("/", response_model=List[CityResponse])
async def get_cities(
    active_only: bool = Query(True, description="Filter to active cities only"),
    db: Session = Depends(get_db)
) -> List[Dict[str, Any]]:
    """Get all cities with order statistics"""
    try:
        cities = CityService.get_all_cities(db, active_only=active_only)
        return cities
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching cities: {str(e)}"
        )


@router.get("/{city_id}")
async def get_city_details(
    city_id: int,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get detailed city information"""
    try:
        city = CityService.get_city_by_id(db, city_id)
        if not city:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"City with ID {city_id} not found"
            )
        return city
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching city details: {str(e)}"
        )


@router.get("/{city_id}/orders")
async def get_city_orders(
    city_id: int,
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get orders for a specific city"""
    try:
        # Verify city exists
        city = CityService.get_city_by_id(db, city_id)
        if not city:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"City with ID {city_id} not found"
            )
        
        orders = CityService.get_orders_by_city(db, city_id, limit, offset)
        return orders
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching city orders: {str(e)}"
        )


@router.post("/detect-city")
async def detect_city_from_coordinates(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Detect city from coordinates"""
    try:
        result = CityService.detect_city_from_coordinates(db, lat, lon)
        if not result:
            return {
                "detected": False,
                "message": "No city detected for these coordinates"
            }
        
        return {
            "detected": True,
            "city_id": result["city_id"],
            "city_name": result["city_name"],
            "confidence": result["confidence"]
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error detecting city: {str(e)}"
        )


@router.post("/update-assignments")
async def update_order_city_assignments(
    confidence_threshold: float = Query(0.7, ge=0.1, le=1.0),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Update city assignments for orders without city_id"""
    try:
        result = CityService.update_order_cities(db, confidence_threshold)
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error updating city assignments: {str(e)}"
        )


@router.post("/", response_model=Dict[str, Any])
async def create_city(
    city_data: CityCreate,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Create a new city"""
    try:
        result = CityService.create_city(db, city_data.dict())
        if not result["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"]
            )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error creating city: {str(e)}"
        )


@router.get("/analytics/overview")
async def get_city_analytics(
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get comprehensive city analytics"""
    try:
        analytics = CityService.get_city_analytics(db)
        return analytics
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching city analytics: {str(e)}"
        )


# Integration with existing depot optimization
@router.get("/{city_id}/depot-analysis")
async def get_city_depot_analysis(
    city_id: int,
    num_depots: int = Query(3, ge=1, le=10),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get depot optimization analysis for specific city"""
    try:
        # Verify city exists and has orders
        city_orders = CityService.get_orders_by_city(db, city_id, limit=10000)
        
        if city_orders["total_orders"] == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"City has no orders for optimization"
            )
        
        # Here you would integrate with your existing depot optimization
        # For now, return basic info
        return {
            "city_id": city_id,
            "total_orders": city_orders["total_orders"],
            "recommended_depots": num_depots,
            "message": "City-specific depot optimization ready for implementation"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error analyzing city depots: {str(e)}"
        )
