"""
Vehicle Recommendation Service
Provides intelligent vehicle recommendations based on historical order data and depot locations
"""
from typing import Dict, List, Optional, Tuple
from datetime import datetime, date, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, text
from app.models.core import Order, VehicleDriver, DepotVehicleRecommendation
from app.db.database import get_async_db
import logging

logger = logging.getLogger(__name__)


class VehicleRecommendationService:
    """Service for calculating vehicle recommendations for depots"""
    
    def __init__(self):
        # Standard vehicle type specifications
        self.vehicle_specs = {
            "motorcycle": {"weight": 50, "volume": 0.2, "cost_daily": 120, "orders_per_day": 25},
            "van": {"weight": 1500, "volume": 8.0, "cost_daily": 170, "orders_per_day": 15},
            "truck": {"weight": 5000, "volume": 25.0, "cost_daily": 220, "orders_per_day": 12}
        }
        
        # Efficiency factors
        self.weight_utilization = 0.8  # Use 80% of weight capacity
        self.volume_utilization = 0.75  # Use 75% of volume capacity
        self.safety_margin = 1.2  # 20% safety margin for peak days
    
    async def calculate_recommendations(
        self,
        db: AsyncSession,
        depot_lat: float,
        depot_lon: float,
        radius_km: float = 10.0,
        analysis_days: int = 30,
        city_id: Optional[int] = None
    ) -> Dict:
        """
        Calculate vehicle recommendations for a depot location using Python logic
        
        Args:
            db: Database session
            depot_lat: Depot latitude
            depot_lon: Depot longitude
            radius_km: Analysis radius in kilometers
            analysis_days: Number of days to analyze
            city_id: Optional city filter
            
        Returns:
            Dictionary with vehicle recommendations and statistics
        """
        try:
            # Get order statistics from database
            stats = await self._get_order_statistics(db, depot_lat, depot_lon, radius_km, analysis_days)
            
            # Calculate vehicle requirements using Python logic
            vehicle_reqs = self._calculate_vehicle_requirements(stats)
            
            # Calculate cost estimates
            costs = self._calculate_cost_estimates(vehicle_reqs, stats)
            
            # Build comprehensive recommendation response
            recommendations = {
                "depot_location": {"lat": depot_lat, "lon": depot_lon},
                "analysis_radius_km": radius_km,
                "analysis_period_days": analysis_days,
                "statistics": {
                    "avg_daily_orders": stats["avg_daily_orders"],
                    "avg_daily_weight_kg": stats["avg_daily_weight"],
                    "avg_daily_volume_m3": stats["avg_daily_volume"],
                    "peak_daily_orders": stats["peak_daily_orders"],
                    "total_orders_analyzed": stats["total_orders"],
                    "analysis_days": stats["analysis_days"]
                },
                "vehicle_recommendations": {
                    "total_vehicles": vehicle_reqs["total"],
                    "motorcycles": vehicle_reqs["motorcycles"],
                    "vans": vehicle_reqs["vans"], 
                    "trucks": vehicle_reqs["trucks"]
                },
                "detailed_recommendations": [
                    {
                        "vehicle_type": "Truck",
                        "recommended_count": vehicle_reqs["trucks"],
                        "capacity_weight": 5000,
                        "capacity_volume": 25,
                        "reasoning": "For heavy/bulk deliveries",
                        "daily_cost": vehicle_reqs["trucks"] * self.vehicle_specs["truck"]["cost_daily"]
                    },
                    {
                        "vehicle_type": "Van", 
                        "recommended_count": vehicle_reqs["vans"],
                        "capacity_weight": 1500,
                        "capacity_volume": 8,
                        "reasoning": "For regular deliveries",
                        "daily_cost": vehicle_reqs["vans"] * self.vehicle_specs["van"]["cost_daily"]
                    },
                    {
                        "vehicle_type": "Motorcycle",
                        "recommended_count": vehicle_reqs["motorcycles"],
                        "capacity_weight": 50,
                        "capacity_volume": 0.2,
                        "reasoning": "For light/express deliveries",
                        "daily_cost": vehicle_reqs["motorcycles"] * self.vehicle_specs["motorcycle"]["cost_daily"]
                    }
                ],
                "cost_estimates": costs,
                "efficiency_metrics": {
                    "orders_per_vehicle": stats["avg_daily_orders"] / max(vehicle_reqs["total"], 1),
                    "weight_per_vehicle_kg": stats["avg_daily_weight"] / max(vehicle_reqs["total"], 1),
                    "volume_per_vehicle_m3": stats["avg_daily_volume"] / max(vehicle_reqs["total"], 1),
                    "vehicle_utilization": self._calculate_utilization(stats, vehicle_reqs)
                }
            }
            
            return recommendations
                
        except Exception as e:
            logger.error(f"Error calculating vehicle recommendations: {e}")
            return self._get_default_recommendation(depot_lat, depot_lon)
    
    def _get_default_recommendation(self, depot_lat: float, depot_lon: float) -> Dict:
        """Provide default recommendation when no data is available"""
        return {
            "depot_location": {"lat": depot_lat, "lon": depot_lon},
            "analysis_radius_km": 10.0,
            "analysis_period_days": 30,
            "statistics": {
                "avg_daily_orders": 10.0,
                "avg_daily_weight_kg": 50.0,
                "avg_daily_volume_m3": 0.5,
                "peak_daily_orders": 15,
                "total_orders_analyzed": 0,
                "analysis_days": 0
            },
            "vehicle_recommendations": {
                "total_vehicles": 1,
                "motorcycles": 0,
                "vans": 1,
                "trucks": 0
            },
            "detailed_recommendations": [
                {
                    "vehicle_type": "Truck",
                    "recommended_count": 0,
                    "capacity_weight": 5000,
                    "capacity_volume": 25,
                    "reasoning": "For heavy/bulk deliveries",
                    "daily_cost": 0
                },
                {
                    "vehicle_type": "Van",
                    "recommended_count": 1,
                    "capacity_weight": 1500,
                    "capacity_volume": 8,
                    "reasoning": "For regular deliveries",
                    "daily_cost": 170
                },
                {
                    "vehicle_type": "Motorcycle",
                    "recommended_count": 0,
                    "capacity_weight": 50,
                    "capacity_volume": 0.2,
                    "reasoning": "For light/express deliveries",
                    "daily_cost": 0
                }
            ],
            "cost_estimates": {
                "estimated_daily_cost": 170.0,
                "cost_per_delivery": 17.0,
                "monthly_cost_estimate": 5100.0,
                "annual_cost_estimate": 62050.0
            },
            "efficiency_metrics": {
                "orders_per_vehicle": 10.0,
                "weight_per_vehicle_kg": 50.0,
                "volume_per_vehicle_m3": 0.5,
                "vehicle_utilization": 50.0
            },
            "note": "Default recommendation - no historical data available"
        }
    
    async def _get_order_statistics(
        self,
        db: AsyncSession,
        depot_lat: float,
        depot_lon: float,
        radius_km: float,
        analysis_days: int
    ) -> Dict:
        """Get order statistics from the database"""
        
        # Query for orders within radius and timeframe
        query = text("""
            WITH daily_stats AS (
                SELECT 
                    DATE(ts) as order_date,
                    COUNT(*) as daily_orders,
                    COALESCE(SUM(weight), COUNT(*) * 5.0) as daily_weight,
                    COALESCE(SUM(volume), COUNT(*) * 0.05) as daily_volume
                FROM orders 
                WHERE ST_DWithin(
                    geom, 
                    ST_SetSRID(ST_MakePoint(:depot_lon, :depot_lat), 4326)::geography, 
                    :radius_m
                )
                AND ts >= (CURRENT_DATE - INTERVAL '1 day' * :analysis_days)
                GROUP BY DATE(ts)
                ORDER BY order_date DESC
            ),
            aggregated_stats AS (
                SELECT
                    AVG(daily_orders) as avg_orders,
                    AVG(daily_weight) as avg_weight,
                    AVG(daily_volume) as avg_volume,
                    MAX(daily_orders) as peak_orders,
                    COUNT(*) as analysis_days,
                    SUM(daily_orders) as total_orders
                FROM daily_stats
            )
            SELECT 
                COALESCE(avg_orders, 0) as avg_daily_orders,
                COALESCE(avg_weight, 0) as avg_daily_weight,
                COALESCE(avg_volume, 0) as avg_daily_volume,
                COALESCE(peak_orders, 0) as peak_daily_orders,
                COALESCE(analysis_days, 0) as analysis_days,
                COALESCE(total_orders, 0) as total_orders
            FROM aggregated_stats
        """)
        
        result = await db.execute(query, {
            "depot_lat": depot_lat,
            "depot_lon": depot_lon,
            "radius_m": radius_km * 1000,
            "analysis_days": analysis_days
        })
        
        row = result.fetchone()
        
        if row and row.total_orders > 0:
            return {
                "avg_daily_orders": float(row.avg_daily_orders),
                "avg_daily_weight": float(row.avg_daily_weight),
                "avg_daily_volume": float(row.avg_daily_volume),
                "peak_daily_orders": int(row.peak_daily_orders),
                "analysis_days": int(row.analysis_days),
                "total_orders": int(row.total_orders)
            }
        else:
            # If no recent data, try all available data
            query_all = text("""
                WITH daily_stats AS (
                    SELECT 
                        DATE(ts) as order_date,
                        COUNT(*) as daily_orders,
                        COALESCE(SUM(weight), COUNT(*) * 5.0) as daily_weight,
                        COALESCE(SUM(volume), COUNT(*) * 0.05) as daily_volume
                    FROM orders 
                    WHERE ST_DWithin(
                        geom, 
                        ST_SetSRID(ST_MakePoint(:depot_lon, :depot_lat), 4326)::geography, 
                        :radius_m
                    )
                    GROUP BY DATE(ts)
                    ORDER BY order_date DESC
                ),
                aggregated_stats AS (
                    SELECT
                        AVG(daily_orders) as avg_orders,
                        AVG(daily_weight) as avg_weight,
                        AVG(daily_volume) as avg_volume,
                        MAX(daily_orders) as peak_orders,
                        COUNT(*) as analysis_days,
                        SUM(daily_orders) as total_orders
                    FROM daily_stats
                )
                SELECT 
                    COALESCE(avg_orders, 0) as avg_daily_orders,
                    COALESCE(avg_weight, 0) as avg_daily_weight,
                    COALESCE(avg_volume, 0) as avg_daily_volume,
                    COALESCE(peak_orders, 0) as peak_daily_orders,
                    COALESCE(analysis_days, 0) as analysis_days,
                    COALESCE(total_orders, 0) as total_orders
                FROM aggregated_stats
            """)
            
            result = await db.execute(query_all, {
                "depot_lat": depot_lat,
                "depot_lon": depot_lon,
                "radius_m": radius_km * 1000
            })
            
            row = result.fetchone()
            
            return {
                "avg_daily_orders": float(row.avg_daily_orders) if row else 0,
                "avg_daily_weight": float(row.avg_daily_weight) if row else 0,
                "avg_daily_volume": float(row.avg_daily_volume) if row else 0,
                "peak_daily_orders": int(row.peak_daily_orders) if row else 0,
                "analysis_days": int(row.analysis_days) if row else 0,
                "total_orders": int(row.total_orders) if row else 0
            }
    
    def _calculate_vehicle_requirements(self, stats: Dict) -> Dict:
        """Calculate vehicle requirements based on order statistics"""
        
        avg_orders = stats["avg_daily_orders"]
        avg_weight = stats["avg_daily_weight"]
        avg_volume = stats["avg_daily_volume"]
        peak_orders = stats["peak_daily_orders"]
        
        # If no data, return minimum viable fleet
        if avg_orders == 0:
            return {"total": 1, "trucks": 0, "vans": 1, "motorcycles": 0}
        
        # Calculate weight and volume per order
        weight_per_order = avg_weight / max(avg_orders, 1)
        volume_per_order = avg_volume / max(avg_orders, 1)
        
        # Determine primary vehicle type based on average load characteristics
        trucks_needed = 0
        vans_needed = 0
        motorcycles_needed = 0
        
        # Heavy items (>15kg per order or >0.15m³ per order) need trucks
        if weight_per_order > 15 or volume_per_order > 0.15:
            # Calculate trucks needed based on capacity constraints
            truck_capacity = min(
                self.vehicle_specs["truck"]["weight"] * self.weight_utilization,
                self.vehicle_specs["truck"]["volume"] * self.volume_utilization / volume_per_order * weight_per_order
            )
            trucks_needed = max(1, int((avg_weight * self.safety_margin) / truck_capacity))
            
            # Remaining capacity can be handled by vans
            remaining_weight = max(0, avg_weight * self.safety_margin - trucks_needed * truck_capacity)
            if remaining_weight > 0:
                van_capacity = min(
                    self.vehicle_specs["van"]["weight"] * self.weight_utilization,
                    self.vehicle_specs["van"]["volume"] * self.volume_utilization / volume_per_order * weight_per_order
                )
                vans_needed = int(remaining_weight / van_capacity)
        
        # Medium items (2-15kg per order) primarily use vans
        elif weight_per_order > 2:
            van_capacity = min(
                self.vehicle_specs["van"]["weight"] * self.weight_utilization,
                self.vehicle_specs["van"]["volume"] * self.volume_utilization / volume_per_order * weight_per_order
            )
            vans_needed = max(1, int((avg_weight * self.safety_margin) / van_capacity))
            
            # For high volume, add some trucks for efficiency
            if avg_orders > 100:
                trucks_needed = max(1, int(vans_needed * 0.3))  # 30% trucks
                vans_needed = int(vans_needed * 0.7)  # Reduce vans accordingly
        
        # Light items (<2kg per order) can use motorcycles, but limit them
        else:
            # Base fleet of vans for reliability
            base_capacity_needed = avg_weight * self.safety_margin
            van_capacity = self.vehicle_specs["van"]["weight"] * self.weight_utilization
            vans_needed = max(1, int(base_capacity_needed / van_capacity * 0.7))  # 70% vans
            
            # Limited motorcycles for express/light deliveries (max 30% of fleet)
            if avg_orders > vans_needed * 20:  # If more than 20 orders per van
                excess_orders = avg_orders - (vans_needed * 20)
                motorcycles_needed = min(
                    int(excess_orders / self.vehicle_specs["motorcycle"]["orders_per_day"]),
                    max(1, int(vans_needed * 0.5))  # Max 50% of van count
                )
        
        # Ensure minimum and maximum fleet constraints
        total_vehicles = trucks_needed + vans_needed + motorcycles_needed
        
        # Minimum fleet size
        if total_vehicles == 0:
            vans_needed = 1
            total_vehicles = 1
        
        # Maximum practical motorcycles (for safety and operational reasons)
        if motorcycles_needed > total_vehicles * 0.4:  # Max 40% motorcycles
            excess_motorcycles = motorcycles_needed - int(total_vehicles * 0.4)
            motorcycles_needed = int(total_vehicles * 0.4)
            vans_needed += int(excess_motorcycles / 2)  # Convert excess to vans
            total_vehicles = trucks_needed + vans_needed + motorcycles_needed
        
        # Recalculate total
        total_vehicles = trucks_needed + vans_needed + motorcycles_needed
        
        return {
            "total": int(total_vehicles),
            "trucks": int(trucks_needed),
            "vans": int(vans_needed),
            "motorcycles": int(motorcycles_needed)
        }
    
    def _calculate_cost_estimates(self, vehicle_reqs: Dict, stats: Dict) -> Dict:
        """Calculate cost estimates for the vehicle fleet"""
        
        daily_cost = (
            vehicle_reqs["trucks"] * self.vehicle_specs["truck"]["cost_daily"] +
            vehicle_reqs["vans"] * self.vehicle_specs["van"]["cost_daily"] +
            vehicle_reqs["motorcycles"] * self.vehicle_specs["motorcycle"]["cost_daily"]
        )
        
        cost_per_delivery = daily_cost / max(stats["avg_daily_orders"], 1)
        
        return {
            "estimated_daily_cost": daily_cost,
            "cost_per_delivery": cost_per_delivery,
            "monthly_cost_estimate": daily_cost * 30,
            "annual_cost_estimate": daily_cost * 365,
            "cost_breakdown": {
                "trucks_daily": vehicle_reqs["trucks"] * self.vehicle_specs["truck"]["cost_daily"],
                "vans_daily": vehicle_reqs["vans"] * self.vehicle_specs["van"]["cost_daily"],
                "motorcycles_daily": vehicle_reqs["motorcycles"] * self.vehicle_specs["motorcycle"]["cost_daily"]
            }
        }
    
    def _calculate_utilization(self, stats: Dict, vehicle_reqs: Dict) -> float:
        """Calculate fleet utilization percentage"""
        
        if vehicle_reqs["total"] == 0:
            return 0.0
            
        # Calculate theoretical max capacity
        total_weight_capacity = (
            vehicle_reqs["trucks"] * self.vehicle_specs["truck"]["weight"] +
            vehicle_reqs["vans"] * self.vehicle_specs["van"]["weight"] +
            vehicle_reqs["motorcycles"] * self.vehicle_specs["motorcycle"]["weight"]
        )
        
        total_volume_capacity = (
            vehicle_reqs["trucks"] * self.vehicle_specs["truck"]["volume"] +
            vehicle_reqs["vans"] * self.vehicle_specs["van"]["volume"] +
            vehicle_reqs["motorcycles"] * self.vehicle_specs["motorcycle"]["volume"]
        )
        
        # Calculate utilization based on weight and volume
        weight_utilization = (stats["avg_daily_weight"] / max(total_weight_capacity, 1)) * 100
        volume_utilization = (stats["avg_daily_volume"] / max(total_volume_capacity, 1)) * 100
        
        # Return the higher utilization (limiting factor)
        return min(max(weight_utilization, volume_utilization), 100.0)
    
    async def save_recommendation(
        self,
        db: AsyncSession,
        depot_lat: float,
        depot_lon: float,
        recommendations: Dict,
        city_id: Optional[int] = None
    ) -> DepotVehicleRecommendation:
        """Save vehicle recommendation to database"""
        
        recommendation = DepotVehicleRecommendation(
            depot_lat=depot_lat,
            depot_lon=depot_lon,
            city_id=city_id,
            avg_daily_orders=recommendations["statistics"]["avg_daily_orders"],
            avg_daily_weight=recommendations["statistics"]["avg_daily_weight_kg"],
            avg_daily_volume=recommendations["statistics"]["avg_daily_volume_m3"],
            peak_daily_orders=int(recommendations["statistics"]["avg_daily_orders"] * 1.5),
            recommended_vehicles_total=recommendations["vehicle_recommendations"]["total_vehicles"],
            recommended_vans=recommendations["vehicle_recommendations"]["vans"],
            recommended_trucks=recommendations["vehicle_recommendations"]["trucks"],
            recommended_motorcycles=recommendations["vehicle_recommendations"]["motorcycles"],
            estimated_daily_cost=recommendations["cost_estimates"]["estimated_daily_cost"],
            cost_per_delivery=recommendations["cost_estimates"]["cost_per_delivery"],
            data_period_days=recommendations["analysis_period_days"],
            confidence_score=0.8 if "note" not in recommendations else 0.3
        )
        
        db.add(recommendation)
        await db.commit()
        await db.refresh(recommendation)
        
        return recommendation
    
    async def get_recommendations_for_depots(
        self,
        db: AsyncSession,
        depot_locations: List[Tuple[float, float]],
        radius_km: float = 10.0
    ) -> List[Dict]:
        """Get vehicle recommendations for multiple depot locations"""
        
        recommendations = []
        for lat, lon in depot_locations:
            rec = await self.calculate_recommendations(
                db, lat, lon, radius_km=radius_km
            )
            recommendations.append(rec)
        
        return recommendations
    
    async def get_existing_recommendations(
        self,
        db: AsyncSession,
        depot_lat: float,
        depot_lon: float,
        tolerance_km: float = 1.0
    ) -> Optional[DepotVehicleRecommendation]:
        """Get existing recommendation for a depot location (within tolerance)"""
        
        # Convert tolerance from km to degrees (approximate)
        lat_tolerance = tolerance_km / 111.0  # 1 degree ≈ 111 km
        lon_tolerance = tolerance_km / (111.0 * abs(depot_lat))  # Adjust for latitude
        
        query = select(DepotVehicleRecommendation).where(
            and_(
                DepotVehicleRecommendation.depot_lat.between(
                    depot_lat - lat_tolerance, depot_lat + lat_tolerance
                ),
                DepotVehicleRecommendation.depot_lon.between(
                    depot_lon - lon_tolerance, depot_lon + lon_tolerance
                )
            )
        ).order_by(DepotVehicleRecommendation.updated_at.desc())
        
        result = await db.execute(query)
        return result.scalar_one_or_none()


# Convenience function for getting recommendations
async def get_vehicle_recommendations(
    depot_lat: float,
    depot_lon: float,
    radius_km: float = 10.0,
    analysis_days: int = 30,
    city_id: Optional[int] = None
) -> Dict:
    """Get vehicle recommendations for a depot location"""
    
    service = VehicleRecommendationService()
    
    async_gen = get_async_db()
    db: AsyncSession = await async_gen.__anext__()
    
    try:
        recommendations = await service.calculate_recommendations(
            db, depot_lat, depot_lon, radius_km, analysis_days, city_id
        )
        return recommendations
    finally:
        await db.close()
