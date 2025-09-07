"""
Enhanced VRP Service with jsprit Integration

This service integrates the existing VRP system with the new jsprit optimization service,
providing enhanced vehicle recommendations and optimized routing solutions.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
import json
from dataclasses import dataclass
from datetime import datetime

# Import existing VRP components
from app.services.jsprit_client import JspritClient, Order, Depot, VehicleType, VRPConstraints, OptimizationConfig, Location, TimeWindow

# Import enhanced vehicle strategy
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


@dataclass
class EnhancedVRPRequest:
    """Enhanced VRP request with operational constraints"""
    orders: List[Dict[str, Any]]
    depot_id: int
    vehicle_preferences: Optional[Dict[str, Any]] = None
    time_constraints: Optional[Dict[str, Any]] = None
    operational_constraints: Optional[Dict[str, Any]] = None
    optimization_objective: str = "MINIMIZE_COST"  # MINIMIZE_COST, MINIMIZE_VEHICLES, MINIMIZE_TIME


@dataclass
class VehicleRecommendation:
    """Vehicle recommendation with utilization metrics"""
    vehicle_type: str
    recommended_count: int
    capacity_utilization: Dict[str, float]
    time_utilization: float
    cost_contribution: float
    feasibility_score: float
    reason: str


class EnhancedVRPService:
    """Enhanced VRP service integrating jsprit optimization"""
    
    def __init__(self, jsprit_url: str = "http://localhost:8080/api/v1/vrp"):
        self.jsprit_url = jsprit_url
        self.logger = logging.getLogger(__name__)
        
        # Standard vehicle type definitions for recommendations (motorcycle, van, truck)
        self.standard_vehicle_types = {
            "motorcycle": {
                "type_id": "motorcycle",
                "capacity": {"weight": 50, "volume": 0.2, "orders": 30},
                "fixed_cost": 120.0,
                "variable_cost": 0.08,
                "max_working_hours": 8.0,
                "average_speed_kmh": 25.0
            },
            "van": {
                "type_id": "van", 
                "capacity": {"weight": 1500, "volume": 8.0, "orders": 25},
                "fixed_cost": 170.0,
                "variable_cost": 0.15,
                "max_working_hours": 8.0,
                "average_speed_kmh": 35.0
            },
            "truck": {
                "type_id": "truck",
                "capacity": {"weight": 5000, "volume": 25.0, "orders": 20},
                "fixed_cost": 220.0,
                "variable_cost": 0.25,
                "max_working_hours": 8.0,
                "average_speed_kmh": 30.0
            }
        }
    
    async def solve_vrp_enhanced(self, request: EnhancedVRPRequest) -> Dict[str, Any]:
        """Solve VRP with enhanced optimization and recommendations"""
        
        try:
            # Step 1: Analyze demand and recommend vehicle mix
            self.logger.info("Analyzing demand and generating vehicle recommendations...")
            vehicle_recommendations = await self._analyze_and_recommend_vehicles(request)
            
            # Step 2: Convert to jsprit format
            jsprit_orders, jsprit_depots, jsprit_vehicle_types = await self._convert_to_jsprit_format(
                request, vehicle_recommendations
            )
            
            # Step 3: Set up optimization constraints
            constraints = self._create_optimization_constraints(request)
            optimization_config = self._create_optimization_config(request)
            
            # Step 4: Solve with jsprit
            self.logger.info("Starting jsprit optimization...")
            async with JspritClient(self.jsprit_url) as client:
                # Check service health
                if not await client.health_check():
                    raise Exception("jsprit service is not available")
                
                # Run optimization (use sync for now, can switch to async if needed)
                optimization_result = await client.optimize_vrp_sync(
                    orders=jsprit_orders,
                    depots=jsprit_depots,
                    vehicle_types=jsprit_vehicle_types,
                    constraints=constraints,
                    optimization_config=optimization_config
                )
            
            # Step 5: Post-process and enhance results
            enhanced_result = await self._enhance_optimization_result(
                optimization_result, vehicle_recommendations, request
            )
            
            return enhanced_result
            
        except Exception as e:
            self.logger.error(f"Enhanced VRP solving failed: {e}")
            raise
    
    async def _analyze_and_recommend_vehicles(self, request: EnhancedVRPRequest) -> List[VehicleRecommendation]:
        """Analyze orders and recommend optimal vehicle mix"""
        
        orders = request.orders
        
        # Calculate total demand
        total_weight = sum(order.get("weight", 0) for order in orders)
        total_volume = sum(order.get("volume", 0) for order in orders)
        total_orders = len(orders)
        
        # Analyze time constraints
        has_time_windows = any(order.get("time_windows") for order in orders)
        tight_time_windows = sum(1 for order in orders 
                               if order.get("time_windows") and 
                               any(tw.get("end", 1440) - tw.get("start", 0) < 120 
                                   for tw in order.get("time_windows", [])))
        
        # Analyze geographical spread (simplified)
        locations = [order.get("location", {}) for order in orders]
        lat_spread = max(loc.get("lat", 0) for loc in locations) - min(loc.get("lat", 0) for loc in locations)
        lng_spread = max(loc.get("lng", 0) for loc in locations) - min(loc.get("lng", 0) for loc in locations)
        geographical_spread = (lat_spread + lng_spread) / 2
        
        recommendations = []
        
        # Strategy 1: Cost-optimized approach (prefer larger vehicles)
        if request.optimization_objective == "MINIMIZE_COST":
            if total_weight <= 4000 and total_volume <= 20 and total_orders <= 18:
                # Single truck can handle everything
                recommendations.append(VehicleRecommendation(
                    vehicle_type="truck",
                    recommended_count=1,
                    capacity_utilization={"weight": (total_weight/5000)*100, "volume": (total_volume/25)*100},
                    time_utilization=min(85.0, (total_orders * 15 + geographical_spread * 60) / 480 * 100),
                    cost_contribution=220.0,
                    feasibility_score=90.0,
                    reason="Single truck optimal for cost efficiency"
                ))
            else:
                # Mix of vans and trucks
                trucks_needed = max(1, int(total_weight / 4000))
                vans_needed = max(0, int((total_orders - trucks_needed * 18) / 20))
                
                if trucks_needed > 0:
                    recommendations.append(VehicleRecommendation(
                        vehicle_type="truck",
                        recommended_count=trucks_needed,
                        capacity_utilization={"weight": 75.0, "volume": 70.0},
                        time_utilization=80.0,
                        cost_contribution=220.0 * trucks_needed,
                        feasibility_score=85.0,
                        reason="Trucks for high-capacity efficiency"
                    ))
                
                if vans_needed > 0:
                    recommendations.append(VehicleRecommendation(
                        vehicle_type="van",
                        recommended_count=vans_needed,
                        capacity_utilization={"weight": 65.0, "volume": 60.0},
                        time_utilization=75.0,
                        cost_contribution=170.0 * vans_needed,
                        feasibility_score=80.0,
                        reason="Vans for remaining capacity"
                    ))
        
        # Strategy 2: Time-optimized approach (more vehicles, faster delivery)
        elif request.optimization_objective == "MINIMIZE_TIME":
            if has_time_windows and tight_time_windows > total_orders * 0.3:
                # Use more smaller vehicles for flexibility
                motorcycles = min(4, max(2, int(total_orders / 25)))
                vans = max(1, int((total_orders - motorcycles * 25) / 20))
                
                recommendations.append(VehicleRecommendation(
                    vehicle_type="motorcycle",
                    recommended_count=motorcycles,
                    capacity_utilization={"weight": 60.0, "volume": 55.0},
                    time_utilization=70.0,
                    cost_contribution=120.0 * motorcycles,
                    feasibility_score=95.0,
                    reason="Motorcycles for time-sensitive deliveries"
                ))
                
                if vans > 0:
                    recommendations.append(VehicleRecommendation(
                        vehicle_type="van",
                        recommended_count=vans,
                        capacity_utilization={"weight": 70.0, "volume": 65.0},
                        time_utilization=75.0,
                        cost_contribution=170.0 * vans,
                        feasibility_score=85.0,
                        reason="Vans for remaining capacity"
                    ))
        
        # Strategy 3: Balanced approach
        else:
            # Calculate optimal mix based on capacity and constraints
            if total_orders <= 20 and total_weight <= 1200:
                recommendations.append(VehicleRecommendation(
                    vehicle_type="van",
                    recommended_count=1,
                    capacity_utilization={"weight": (total_weight/1500)*100, "volume": (total_volume/8)*100},
                    time_utilization=min(85.0, (total_orders * 12) / 480 * 100),
                    cost_contribution=170.0,
                    feasibility_score=90.0,
                    reason="Single van sufficient for balanced operation"
                ))
            else:
                # Mixed fleet
                vans = max(1, int(total_weight / 1200))
                motorcycles = max(0, int((total_orders - vans * 20) / 25))
                
                recommendations.append(VehicleRecommendation(
                    vehicle_type="van",
                    recommended_count=vans,
                    capacity_utilization={"weight": 75.0, "volume": 70.0},
                    time_utilization=80.0,
                    cost_contribution=170.0 * vans,
                    feasibility_score=85.0,
                    reason="Vans for main capacity"
                ))
                
                if motorcycles > 0:
                    recommendations.append(VehicleRecommendation(
                        vehicle_type="motorcycle",
                        recommended_count=motorcycles,
                        capacity_utilization={"weight": 65.0, "volume": 60.0},
                        time_utilization=75.0,
                        cost_contribution=120.0 * motorcycles,
                        feasibility_score=80.0,
                        reason="Motorcycles for flexibility"
                    ))
        
        # Ensure we have at least one recommendation
        if not recommendations:
            recommendations.append(VehicleRecommendation(
                vehicle_type="van",
                recommended_count=max(1, int(total_orders / 20)),
                capacity_utilization={"weight": 70.0, "volume": 65.0},
                time_utilization=75.0,
                cost_contribution=170.0,
                feasibility_score=75.0,
                reason="Default recommendation for unhandled case"
            ))
        
        return recommendations
    
    async def _convert_to_jsprit_format(
        self, 
        request: EnhancedVRPRequest, 
        vehicle_recommendations: List[VehicleRecommendation]
    ) -> tuple[List[Order], List[Depot], List[VehicleType]]:
        """Convert request to jsprit format"""
        
        # Convert orders
        jsprit_orders = []
        for order_data in request.orders:
            location = Location(
                lat=order_data.get("location", {}).get("lat"),
                lng=order_data.get("location", {}).get("lng")
            )
            
            demand = {
                "weight": order_data.get("weight", 0),
                "volume": order_data.get("volume", 0)
            }
            
            time_windows = None
            if order_data.get("time_windows"):
                time_windows = [
                    TimeWindow(start=tw.get("start", 0), end=tw.get("end", 1440))
                    for tw in order_data["time_windows"]
                ]
            
            jsprit_orders.append(Order(
                id=str(order_data.get("id", f"order_{len(jsprit_orders)}")),
                location=location,
                demand=demand,
                time_windows=time_windows,
                service_time=order_data.get("service_time", 5.0)
            ))
        
        # Convert depot (assuming single depot for now)
        # You'll need to fetch actual depot data based on depot_id
        jsprit_depots = [Depot(
            id=f"depot_{request.depot_id}",
            location=Location(lat=22.5958, lng=88.3716)  # Default location, should be fetched from DB
        )]
        
        # Convert vehicle types based on recommendations
        jsprit_vehicle_types = []
        for recommendation in vehicle_recommendations:
            vehicle_spec = self.standard_vehicle_types[recommendation.vehicle_type]
            
            jsprit_vehicle_types.append(VehicleType(
                type_id=vehicle_spec["type_id"],
                capacity=vehicle_spec["capacity"],
                fixed_cost=vehicle_spec["fixed_cost"],
                variable_cost=vehicle_spec["variable_cost"],
                max_vehicles=recommendation.recommended_count,
                working_hours=vehicle_spec["max_working_hours"]
            ))
        
        return jsprit_orders, jsprit_depots, jsprit_vehicle_types
    
    def _create_optimization_constraints(self, request: EnhancedVRPRequest) -> VRPConstraints:
        """Create optimization constraints from request"""
        
        max_route_time = 480.0  # Default 8 hours
        
        if request.operational_constraints:
            max_route_time = request.operational_constraints.get("max_route_duration_hours", 8.0) * 60
        
        return VRPConstraints(
            max_route_time=max_route_time,
            fleet_size_type="FINITE"  # Use finite fleet for better vehicle recommendations
        )
    
    def _create_optimization_config(self, request: EnhancedVRPRequest) -> OptimizationConfig:
        """Create optimization configuration"""
        
        # Adjust iterations based on problem size
        order_count = len(request.orders)
        max_iterations = min(3000, max(1000, order_count * 50))
        time_limit = min(120, max(30, order_count * 2))
        
        return OptimizationConfig(
            max_iterations=max_iterations,
            time_limit_seconds=time_limit,
            consider_fixed_costs=True
        )
    
    async def _enhance_optimization_result(
        self, 
        optimization_result: Dict[str, Any], 
        vehicle_recommendations: List[VehicleRecommendation],
        request: EnhancedVRPRequest
    ) -> Dict[str, Any]:
        """Enhance optimization result with additional insights"""
        
        enhanced_result = {
            "optimization_result": optimization_result,
            "vehicle_recommendations": [
                {
                    "vehicle_type": rec.vehicle_type,
                    "recommended_count": rec.recommended_count,
                    "capacity_utilization": rec.capacity_utilization,
                    "time_utilization": rec.time_utilization,
                    "cost_contribution": rec.cost_contribution,
                    "feasibility_score": rec.feasibility_score,
                    "reason": rec.reason
                }
                for rec in vehicle_recommendations
            ],
            "analysis": {
                "total_orders": len(request.orders),
                "optimization_objective": request.optimization_objective,
                "solution_quality": self._assess_solution_quality(optimization_result),
                "recommendations": self._generate_operational_recommendations(optimization_result, request)
            },
            "timestamp": datetime.now().isoformat()
        }
        
        return enhanced_result
    
    def _assess_solution_quality(self, optimization_result: Dict[str, Any]) -> Dict[str, Any]:
        """Assess the quality of the optimization solution"""
        
        if optimization_result.get("status") != "COMPLETED":
            return {"quality_score": 0, "issues": ["Optimization failed"]}
        
        solution = optimization_result.get("solution", {})
        routes = solution.get("routes", [])
        unassigned_orders = solution.get("unassigned_orders", [])
        
        quality_score = 100
        issues = []
        
        # Check service rate
        total_orders = optimization_result.get("metrics", {}).get("total_orders_count", 1)
        served_orders = optimization_result.get("metrics", {}).get("served_orders_count", 0)
        service_rate = (served_orders / total_orders) * 100
        
        if service_rate < 95:
            quality_score -= (95 - service_rate)
            issues.append(f"Low service rate: {service_rate:.1f}%")
        
        # Check vehicle utilization
        low_utilization_routes = 0
        for route in routes:
            load_util = route.get("load_utilization", {})
            avg_utilization = sum(load_util.values()) / len(load_util) if load_util else 0
            if avg_utilization < 60:
                low_utilization_routes += 1
        
        if low_utilization_routes > len(routes) * 0.3:
            quality_score -= 15
            issues.append("High number of underutilized vehicles")
        
        return {
            "quality_score": max(0, quality_score),
            "service_rate": service_rate,
            "issues": issues
        }
    
    def _generate_operational_recommendations(
        self, 
        optimization_result: Dict[str, Any], 
        request: EnhancedVRPRequest
    ) -> List[str]:
        """Generate operational recommendations based on results"""
        
        recommendations = []
        
        if optimization_result.get("status") != "COMPLETED":
            recommendations.append("Optimization failed - consider relaxing constraints or adding more vehicles")
            return recommendations
        
        solution = optimization_result.get("solution", {})
        unassigned_orders = solution.get("unassigned_orders", [])
        
        if unassigned_orders:
            recommendations.append(f"Consider adding {len(unassigned_orders)} more vehicles or extending working hours to serve all orders")
        
        routes = solution.get("routes", [])
        if len(routes) < 2:
            recommendations.append("Consider splitting into multiple routes for better time management")
        
        # Check route efficiency
        avg_route_time = sum(route.get("route_time", 0) for route in routes) / len(routes) if routes else 0
        if avg_route_time > 420:  # 7 hours
            recommendations.append("Routes are near maximum working time - consider optimizing for shorter routes")
        
        return recommendations


# Example usage
async def test_enhanced_vrp_service():
    """Test the enhanced VRP service"""
    
    # Sample request
    request = EnhancedVRPRequest(
        orders=[
            {
                "id": 1,
                "location": {"lat": 22.5726, "lng": 88.3639},
                "weight": 100,
                "volume": 2.0,
                "time_windows": [{"start": 480, "end": 600}]  # 8 AM - 10 AM
            },
            {
                "id": 2,
                "location": {"lat": 22.6273, "lng": 88.4281},
                "weight": 150,
                "volume": 3.0
            },
            {
                "id": 3,
                "location": {"lat": 22.5448, "lng": 88.3426},
                "weight": 80,
                "volume": 1.5,
                "time_windows": [{"start": 600, "end": 720}]  # 10 AM - 12 PM
            }
        ],
        depot_id=1,
        optimization_objective="MINIMIZE_COST",
        operational_constraints={
            "max_route_duration_hours": 8.0
        }
    )
    
    service = EnhancedVRPService()
    
    try:
        result = await service.solve_vrp_enhanced(request)
        print("Enhanced VRP Result:")
        print(json.dumps(result, indent=2, default=str))
    except Exception as e:
        print(f"Enhanced VRP test failed: {e}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_enhanced_vrp_service())
