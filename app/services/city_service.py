"""
City Management Service
Handles multi-city operations and city detection
"""

from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import text, func
from app.models.city import City
from app.models.core import Order
import logging

logger = logging.getLogger(__name__)


class CityService:
    """Service for managing cities and city-based operations"""
    
    @staticmethod
    def get_all_cities(db: Session, active_only: bool = True) -> List[Dict[str, Any]]:
        """Get all cities with order counts"""
        query = db.query(City)
        if active_only:
            query = query.filter(City.is_active == True)
            
        cities = query.all()
        
        result = []
        for city in cities:
            # Get order count for this city
            order_count = db.query(func.count(Order.id)).filter(Order.city_id == city.id).scalar()
            
            result.append({
                "id": city.id,
                "name": city.name,
                "country": city.country,
                "region": city.region,
                "timezone": city.timezone,
                "currency": city.currency,
                "population": city.population,
                "area_sq_km": float(city.area_sq_km) if city.area_sq_km else None,
                "is_active": city.is_active,
                "order_count": order_count,
                "created_at": city.created_at
            })
            
        return sorted(result, key=lambda x: x['order_count'], reverse=True)
    
    @staticmethod
    def get_city_by_id(db: Session, city_id: int) -> Optional[Dict[str, Any]]:
        """Get city details by ID"""
        city = db.query(City).filter(City.id == city_id).first()
        if not city:
            return None
            
        # Get detailed statistics
        stats_query = text("""
            SELECT 
                COUNT(o.id) as total_orders,
                AVG(o.weight) as avg_weight,
                MIN(o.ts) as earliest_order,
                MAX(o.ts) as latest_order,
                ST_AsText(ST_Envelope(ST_Collect(o.geom::geometry))) as order_bounds
            FROM orders o 
            WHERE o.city_id = :city_id
        """)
        
        stats = db.execute(stats_query, {"city_id": city_id}).fetchone()
        
        return {
            "id": city.id,
            "name": city.name,
            "country": city.country,
            "region": city.region,
            "timezone": city.timezone,
            "currency": city.currency,
            "population": city.population,
            "area_sq_km": float(city.area_sq_km) if city.area_sq_km else None,
            "is_active": city.is_active,
            "statistics": {
                "total_orders": stats.total_orders if stats else 0,
                "avg_weight": float(stats.avg_weight) if stats and stats.avg_weight else 0,
                "earliest_order": stats.earliest_order if stats else None,
                "latest_order": stats.latest_order if stats else None,
                "order_bounds": stats.order_bounds if stats else None
            }
        }
    
    @staticmethod
    def detect_city_from_coordinates(db: Session, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        """Detect city from coordinates using database function"""
        query = text("""
            SELECT city_id, city_name, confidence 
            FROM detect_city_from_coordinates(:lat, :lon)
        """)
        
        result = db.execute(query, {"lat": lat, "lon": lon}).fetchone()
        
        if result and result.confidence > 0.5:  # Minimum confidence threshold
            return {
                "city_id": result.city_id,
                "city_name": result.city_name,
                "confidence": float(result.confidence)
            }
        return None
    
    @staticmethod
    def get_orders_by_city(db: Session, city_id: int, limit: int = 1000, offset: int = 0) -> Dict[str, Any]:
        """Get orders for a specific city"""
        # Get total count
        total_count = db.query(func.count(Order.id)).filter(Order.city_id == city_id).scalar()
        
        # Get orders with pagination
        orders = db.query(Order).filter(Order.city_id == city_id).offset(offset).limit(limit).all()
        
        return {
            "city_id": city_id,
            "total_orders": total_count,
            "orders": [
                {
                    "id": str(order.id),
                    "lat": order.lat,
                    "lon": order.lon,
                    "weight": float(order.weight) if order.weight else 1.0,
                    "address": order.address,
                    "ts": order.ts,
                    "detected_city": order.detected_city
                }
                for order in orders
            ],
            "pagination": {
                "limit": limit,
                "offset": offset,
                "total": total_count,
                "has_more": offset + limit < total_count
            }
        }
    
    @staticmethod
    def update_order_cities(db: Session, confidence_threshold: float = 0.7) -> Dict[str, Any]:
        """Update city assignments for all orders without city_id"""
        try:
            # Update orders without city assignment
            update_query = text("""
                UPDATE orders 
                SET city_id = subquery.city_id,
                    detected_city = subquery.city_name
                FROM (
                    SELECT 
                        o.id as order_id,
                        d.city_id,
                        d.city_name
                    FROM orders o
                    CROSS JOIN LATERAL detect_city_from_coordinates(o.lat, o.lon) d
                    WHERE o.city_id IS NULL AND d.confidence > :threshold
                ) subquery
                WHERE orders.id = subquery.order_id
            """)
            
            result = db.execute(update_query, {"threshold": confidence_threshold})
            db.commit()
            
            # Get updated statistics
            stats_query = text("""
                SELECT 
                    COUNT(*) as total_orders,
                    COUNT(city_id) as assigned_orders,
                    COUNT(*) - COUNT(city_id) as unassigned_orders
                FROM orders
            """)
            
            stats = db.execute(stats_query).fetchone()
            
            return {
                "success": True,
                "updated_count": result.rowcount,
                "statistics": {
                    "total_orders": stats.total_orders,
                    "assigned_orders": stats.assigned_orders,
                    "unassigned_orders": stats.unassigned_orders,
                    "assignment_rate": (stats.assigned_orders / stats.total_orders * 100) if stats.total_orders > 0 else 0
                }
            }
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error updating order cities: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    def create_city(db: Session, city_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new city"""
        try:
            city = City(
                name=city_data["name"],
                country=city_data["country"],
                region=city_data.get("region"),
                timezone=city_data.get("timezone", "UTC"),
                currency=city_data.get("currency", "USD"),
                population=city_data.get("population"),
                area_sq_km=city_data.get("area_sq_km"),
                is_active=city_data.get("is_active", True)
            )
            
            # Set city center if provided
            if "center_lat" in city_data and "center_lon" in city_data:
                city.city_center = f"POINT({city_data['center_lon']} {city_data['center_lat']})"
            
            db.add(city)
            db.commit()
            db.refresh(city)
            
            return {
                "success": True,
                "city_id": city.id,
                "message": f"City '{city.name}' created successfully"
            }
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error creating city: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    def get_city_analytics(db: Session) -> Dict[str, Any]:
        """Get comprehensive city analytics"""
        query = text("""
            SELECT 
                c.id,
                c.name,
                c.country,
                COUNT(o.id) as order_count,
                COALESCE(AVG(o.weight), 0) as avg_weight,
                COUNT(DISTINCT DATE(o.ts)) as active_days,
                -- Geographic spread
                COALESCE(
                    ST_Distance(
                        ST_Centroid(ST_Collect(o.geom::geometry)),
                        c.city_center::geometry
                    ) / 1000, 0
                ) as avg_distance_from_center
            FROM cities c
            LEFT JOIN orders o ON c.id = o.city_id
            WHERE c.is_active = true
            GROUP BY c.id, c.name, c.country, c.city_center
            ORDER BY order_count DESC
        """)
        
        results = db.execute(query).fetchall()
        
        return {
            "cities": [
                {
                    "city_id": row.id,
                    "name": row.name,
                    "country": row.country,
                    "order_count": row.order_count,
                    "avg_weight": float(row.avg_weight),
                    "active_days": row.active_days,
                    "avg_distance_from_center_km": float(row.avg_distance_from_center)
                }
                for row in results
            ],
            "summary": {
                "total_cities": len(results),
                "total_orders": sum(row.order_count for row in results),
                "cities_with_orders": sum(1 for row in results if row.order_count > 0)
            }
        }
