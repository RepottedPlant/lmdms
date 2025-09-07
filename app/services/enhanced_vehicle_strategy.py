"""
Enhanced Vehicle Recommendation Strategy
Considers time constraints, order distribution, and operational realities
"""
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import math

@dataclass
class VehicleSpec:
    """Enhanced vehicle specification with operational constraints"""
    weight_capacity: float      # kg
    volume_capacity: float      # m³
    avg_speed_kmh: float       # Average speed including stops
    max_working_hours: float   # Maximum daily working hours
    loading_time_min: float    # Time to load vehicle at depot
    service_time_per_stop_min: float  # Average service time per delivery
    cost_per_day: float        # Daily operational cost
    fuel_cost_per_km: float    # Variable fuel cost
    max_stops_per_route: int   # Practical limit on daily stops

@dataclass
class OrderProfile:
    """Order characteristics for capacity planning"""
    avg_daily_orders: float    # Average daily order count
    avg_weight_kg: float
    avg_volume_m3: float
    weight_std_dev: float      # Weight distribution variability
    volume_std_dev: float      # Volume distribution variability
    peak_factor: float         # Peak day multiplier (e.g., 1.5x average)
    time_distribution: Dict[int, float]  # Hourly distribution (hour -> % of orders)

@dataclass
class ServiceArea:
    """Service area characteristics affecting delivery efficiency"""
    avg_distance_to_orders_km: float
    order_density_per_km2: float
    traffic_factor: float      # Speed reduction due to traffic (0.5-1.0)
    urban_factor: float        # Urban vs rural delivery complexity

class EnhancedVehicleRecommendationStrategy:
    """
    Enhanced vehicle recommendation strategy that considers:
    - 8-hour shift constraints
    - Travel time and route optimization
    - Order time distribution and delivery windows
    - Volumetric and weight distribution variability
    - Geographic density and clustering
    - Operational efficiency metrics
    """
    
    def __init__(self):
        # Enhanced vehicle specifications with motorcycle, van, truck
        self.vehicle_specs = {
            "motorcycle": VehicleSpec(
                weight_capacity=50, volume_capacity=0.2, avg_speed_kmh=25,
                max_working_hours=8, loading_time_min=15, service_time_per_stop_min=3,
                cost_per_day=120, fuel_cost_per_km=0.08, max_stops_per_route=30
            ),
            "van": VehicleSpec(
                weight_capacity=1500, volume_capacity=8.0, avg_speed_kmh=35,
                max_working_hours=8, loading_time_min=30, service_time_per_stop_min=5,
                cost_per_day=170, fuel_cost_per_km=0.15, max_stops_per_route=25
            ),
            "truck": VehicleSpec(
                weight_capacity=5000, volume_capacity=25.0, avg_speed_kmh=30,
                max_working_hours=8, loading_time_min=45, service_time_per_stop_min=8,
                cost_per_day=220, fuel_cost_per_km=0.25, max_stops_per_route=20
            )
        }
        
        # Operational constraints
        self.max_shift_hours = 8.0
        self.capacity_utilization = 0.85  # Higher utilization with better planning
        self.time_utilization = 0.90      # 90% of shift time for productive work
        self.clustering_efficiency = 0.75  # Route optimization efficiency factor
        
        
    def calculate_enhanced_recommendations(
        self,
        order_profile: OrderProfile,
        service_area: ServiceArea,
        peak_day_planning: bool = True
    ) -> Dict:
        """
        Calculate vehicle recommendations using enhanced strategy
        
        Args:
            order_profile: Statistical profile of orders
            service_area: Geographic and operational characteristics
            peak_day_planning: Whether to plan for peak days vs average days
        """
        
        # Use peak day planning for robust fleet sizing
        daily_orders = order_profile.avg_daily_orders * (order_profile.peak_factor if peak_day_planning else 1.0)
        if daily_orders <= 0:
            return {
                "analysis_type": "Enhanced Strategy with Time Constraints",
                "planning_horizon": "Peak Day" if peak_day_planning else "Average Day",
                "constraints_considered": [
                    "8-hour shift limit", "Travel time and distance", "Service time per stop",
                    "Weight and volume capacity", "Order distribution variability", "Geographic clustering efficiency"
                ],
                "individual_vehicle_analysis": {},
                "optimal_fleet_mix": {
                    "fleet_composition": {},
                    "total_daily_cost": 0.0,
                    "cost_per_delivery": 0.0,
                    "total_vehicles": 0,
                    "coverage": 0.0,
                },
                "key_insights": ["No recent orders in the analysis window; cannot compute recommendations."]
            }
        daily_weight = order_profile.avg_weight_kg * daily_orders
        daily_volume = order_profile.avg_volume_m3 * daily_orders
        
        # Calculate delivery time constraints
        available_delivery_hours = self.max_shift_hours * self.time_utilization
        
        recommendations = {}
        for vehicle_type, spec in self.vehicle_specs.items():
            # Calculate time-based capacity (how many orders can be delivered in 8 hours)
            time_based_capacity = self._calculate_time_based_capacity(
                spec, service_area, order_profile
            )
            
            # Calculate weight-based capacity
            weight_based_capacity = spec.weight_capacity * self.capacity_utilization / order_profile.avg_weight_kg
            
            # Calculate volume-based capacity  
            volume_based_capacity = spec.volume_capacity * self.capacity_utilization / order_profile.avg_volume_m3
            
            # The limiting factor determines actual capacity
            actual_capacity = min(
                time_based_capacity,
                weight_based_capacity,
                volume_based_capacity,
                spec.max_stops_per_route
            )
            
            # Calculate vehicles needed
            vehicles_needed = max(1, int(daily_orders / actual_capacity)) if actual_capacity > 0 else 1
            
            # Calculate costs
            daily_cost = vehicles_needed * spec.cost_per_day
            cost_per_delivery = daily_cost / daily_orders if daily_orders > 0 else spec.cost_per_day
            
            # Calculate efficiency metrics
            efficiency_metrics = self._calculate_efficiency_metrics(
                spec, int(actual_capacity), order_profile, service_area
            )
            
            # Identify limiting factor
            limiting_factor = self._identify_limiting_factor(
                time_based_capacity, weight_based_capacity, volume_based_capacity, spec.max_stops_per_route
            )
            
            recommendations[vehicle_type] = {
                "vehicles_needed": vehicles_needed,
                "capacity_per_vehicle": actual_capacity,
                "daily_cost": daily_cost,
                "cost_per_delivery": cost_per_delivery,
                "efficiency_metrics": efficiency_metrics,
                "limiting_factor": limiting_factor,
                "time_capacity": time_based_capacity,
                "weight_capacity": weight_based_capacity,
                "volume_capacity": volume_based_capacity
            }
        
        # Optimize fleet mix for cost and efficiency
        optimal_mix = self._optimize_fleet_mix(recommendations, daily_orders, order_profile)
        
        return {
            "analysis_type": "Enhanced Strategy with Time Constraints",
            "planning_horizon": "Peak Day" if peak_day_planning else "Average Day",
            "constraints_considered": [
                "8-hour shift limit",
                "Travel time and distance",
                "Service time per stop",
                "Weight and volume capacity",
                "Order distribution variability",
                "Geographic clustering efficiency"
            ],
            "individual_vehicle_analysis": recommendations,
            "optimal_fleet_mix": optimal_mix,
            "key_insights": self._generate_insights(recommendations, optimal_mix)
        }
    
    def _calculate_time_based_capacity(
        self, 
        spec: VehicleSpec, 
        service_area: ServiceArea,
        order_profile: OrderProfile
    ) -> int:
        """Calculate how many orders can be delivered within shift time"""
        
        # Available time for deliveries (excluding loading)
        delivery_time_hours = (self.max_shift_hours * self.time_utilization) - (spec.loading_time_min / 60)
        delivery_time_minutes = delivery_time_hours * 60
        
        # Estimate average travel time between stops
        avg_distance_between_stops = 1.0 / math.sqrt(service_area.order_density_per_km2)
        travel_time_per_stop = (avg_distance_between_stops / spec.avg_speed_kmh) * 60 * service_area.traffic_factor
        
        # Total time per stop (service + travel)
        total_time_per_stop = spec.service_time_per_stop_min + travel_time_per_stop
        
        # Apply clustering efficiency (route optimization reduces travel time)
        effective_time_per_stop = total_time_per_stop * self.clustering_efficiency
        
        # Calculate maximum orders based on time
        max_orders_by_time = int(delivery_time_minutes / effective_time_per_stop)
        
        return max(1, max_orders_by_time)
    
    def _identify_limiting_factor(
        self, 
        time_cap: int, 
        weight_cap: float, 
        volume_cap: float, 
        max_stops: int
    ) -> str:
        """Identify which constraint is most limiting"""
        capacities = {
            "Time/Shift Duration": time_cap,
            "Weight Capacity": weight_cap, 
            "Volume Capacity": volume_cap,
            "Maximum Stops": max_stops
        }
        return min(capacities.keys(), key=lambda k: capacities[k])
    
    def _calculate_efficiency_metrics(
        self,
        spec: VehicleSpec,
        actual_capacity: int,
        order_profile: OrderProfile,
        service_area: ServiceArea
    ) -> Dict:
        """Calculate operational efficiency metrics"""
        
        # Capacity utilization rates
        weight_utilization = (actual_capacity * order_profile.avg_weight_kg) / spec.weight_capacity
        volume_utilization = (actual_capacity * order_profile.avg_volume_m3) / spec.volume_capacity
        
        # Time utilization
        time_per_delivery = (self.max_shift_hours * 60) / max(actual_capacity, 1)
        time_utilization = min(1.0, time_per_delivery / (spec.service_time_per_stop_min + 10))  # 10min avg travel
        
        return {
            "weight_utilization_pct": weight_utilization * 100,
            "volume_utilization_pct": volume_utilization * 100,
            "time_utilization_pct": time_utilization * 100,
            "deliveries_per_hour": actual_capacity / self.max_shift_hours,
            "cost_efficiency_score": actual_capacity / spec.cost_per_day
        }
    
    def _optimize_fleet_mix(
        self, 
        recommendations: Dict, 
        daily_orders: float,
        order_profile: OrderProfile
    ) -> Dict:
        """Optimize mix of vehicle types for cost and efficiency"""
        
        if daily_orders <= 0:
            return {
                "fleet_composition": {},
                "total_daily_cost": 0.0,
                "cost_per_delivery": 0.0,
                "total_vehicles": 0,
                "coverage": 0.0,
            }

        # Simple optimization: choose most cost-effective vehicles first
        vehicles_by_efficiency = sorted(
            recommendations.items(),
            key=lambda x: x[1]["cost_per_delivery"]
        )
        
        remaining_orders = daily_orders
        optimal_fleet = {}
        total_cost = 0
        
        for vehicle_type, data in vehicles_by_efficiency:
            if remaining_orders <= 0:
                break
                
            capacity_per_vehicle = data["capacity_per_vehicle"]
            vehicles_needed = min(
                data["vehicles_needed"],
                math.ceil(remaining_orders / capacity_per_vehicle)
            )
            
            optimal_fleet[vehicle_type] = vehicles_needed
            total_cost += vehicles_needed * self.vehicle_specs[vehicle_type].cost_per_day
            remaining_orders -= vehicles_needed * capacity_per_vehicle
        
        return {
            "fleet_composition": optimal_fleet,
            "total_daily_cost": total_cost,
            "cost_per_delivery": total_cost / daily_orders,
            "total_vehicles": sum(optimal_fleet.values()),
            "coverage": max(0, (daily_orders - remaining_orders) / daily_orders * 100)
        }
    
    def _generate_insights(self, recommendations: Dict, optimal_mix: Dict) -> List[str]:
        """Generate actionable insights from the analysis"""
        insights = []
        
        # Identify bottlenecks
        limiting_factors = [data["limiting_factor"] for data in recommendations.values()]
        if "Time/Shift Duration" in limiting_factors:
            insights.append("⚠️ Time constraint is a major limiting factor - consider extending shifts or adding vehicles")
        
        if "Volume Capacity" in limiting_factors:
            insights.append("📦 Volume capacity is limiting - consider larger vehicles or better packing")
            
        if "Weight Capacity" in limiting_factors:
            insights.append("⚖️ Weight capacity is limiting - consider weight distribution or stronger vehicles")
        
        # Cost insights
        fleet_comp = optimal_mix["fleet_composition"]
        if fleet_comp.get("motorcycle", 0) > fleet_comp.get("truck", 0):
            insights.append("🏍️ Motorcycle-heavy fleet suggests many small, local deliveries")
        
        if optimal_mix["cost_per_delivery"] > 20:
            insights.append("💰 High cost per delivery - consider route optimization or fleet restructuring")
            
        return insights

    def calculate_distribution_based_recommendations(
        self,
        order_profile: OrderProfile,
        service_area: ServiceArea,
        weight_percentiles: Dict[str, float],
        volume_percentiles: Dict[str, float],
        peak_day_planning: bool = True
    ) -> Dict:
        """
        Calculate recommendations using actual weight/volume distribution data
        
        Args:
            order_profile: Statistical profile of orders  
            service_area: Geographic characteristics
            weight_percentiles: P25, P50, P75, P90, P95 weight percentiles
            volume_percentiles: P25, P50, P75, P90, P95 volume percentiles
            peak_day_planning: Whether to plan for peak days
        """
        
        daily_orders = order_profile.avg_daily_orders * (order_profile.peak_factor if peak_day_planning else 1.0)
        
        # Use percentile data to determine vehicle coverage
        p90_weight = weight_percentiles.get('p90', order_profile.avg_weight_kg * 1.5)
        p95_weight = weight_percentiles.get('p95', order_profile.avg_weight_kg * 2.0)
        p90_volume = volume_percentiles.get('p90', order_profile.avg_volume_m3 * 1.5)
        p95_volume = volume_percentiles.get('p95', order_profile.avg_volume_m3 * 2.0)
        
        # Calculate what percentage of orders each vehicle type can handle
        vehicle_coverage = {}
        
        for vehicle_type, spec in self.vehicle_specs.items():
            # Weight coverage (what % of orders this vehicle can carry by weight)
            if spec.weight_capacity >= p95_weight:
                weight_coverage = 100.0  # Can handle all orders
            elif spec.weight_capacity >= p90_weight:
                weight_coverage = 95.0   # Can handle 95% of orders
            elif spec.weight_capacity >= weight_percentiles.get('p75', order_profile.avg_weight_kg):
                weight_coverage = 75.0
            elif spec.weight_capacity >= weight_percentiles.get('p50', order_profile.avg_weight_kg):
                weight_coverage = 50.0
            else:
                weight_coverage = 25.0
            
            # Volume coverage (what % of orders this vehicle can carry by volume)
            if spec.volume_capacity >= p95_volume:
                volume_coverage = 100.0
            elif spec.volume_capacity >= p90_volume:
                volume_coverage = 95.0
            elif spec.volume_capacity >= volume_percentiles.get('p75', order_profile.avg_volume_m3):
                volume_coverage = 75.0
            elif spec.volume_capacity >= volume_percentiles.get('p50', order_profile.avg_volume_m3):
                volume_coverage = 50.0
            else:
                volume_coverage = 25.0
            
            # Overall coverage is limited by the most restrictive constraint
            overall_coverage = min(weight_coverage, volume_coverage)
            
            # Calculate time-based capacity
            time_capacity = self._calculate_time_based_capacity(spec, service_area, order_profile)
            
            # Effective capacity considering distribution
            effective_orders_per_vehicle = min(time_capacity, spec.max_stops_per_route)
            
            vehicle_coverage[vehicle_type] = {
                "weight_coverage_pct": weight_coverage,
                "volume_coverage_pct": volume_coverage,
                "overall_coverage_pct": overall_coverage,
                "effective_capacity": effective_orders_per_vehicle,
                "coverage_explanation": self._get_coverage_explanation(vehicle_type, overall_coverage, p90_weight, p90_volume)
            }
        
        # Calculate optimal mixed fleet based on coverage
        optimal_fleet = self._calculate_mixed_fleet_from_distribution(
            daily_orders, vehicle_coverage, weight_percentiles, volume_percentiles
        )
        
        return {
            "analysis_type": "Distribution-Based Enhanced Strategy",
            "planning_horizon": "Peak Day" if peak_day_planning else "Average Day", 
            "distribution_insights": {
                "weight_p90": p90_weight,
                "weight_p95": p95_weight,
                "volume_p90": p90_volume,
                "volume_p95": p95_volume
            },
            "vehicle_coverage_analysis": vehicle_coverage,
            "optimal_fleet_mix": optimal_fleet,
            "key_insights": self._generate_distribution_insights(vehicle_coverage, optimal_fleet, weight_percentiles, volume_percentiles),
            "constraints_considered": [
                "Actual weight/volume distributions from order data",
                "Percentile-based vehicle coverage analysis", 
                "Mixed fleet optimization for cost and coverage",
                "8-hour shift time constraints",
                "Geographic and operational factors"
            ]
        }
    
    def _get_coverage_explanation(self, vehicle_type: str, coverage_pct: float, p90_weight: float, p90_volume: float) -> str:
        """Generate explanation for vehicle coverage percentage"""
        if coverage_pct >= 95:
            return f"Can handle 95%+ of orders including heaviest/bulkiest items"
        elif coverage_pct >= 75:
            return f"Good for most orders, may need backup for {100-coverage_pct:.0f}% of heavy/bulky items"
        elif coverage_pct >= 50:
            return f"Suitable for lighter orders, {100-coverage_pct:.0f}% will need larger vehicles"
        else:
            return f"Limited capacity - only suitable for smallest orders"
    
    def _calculate_mixed_fleet_from_distribution(
        self, 
        daily_orders: float,
        vehicle_coverage: Dict,
        weight_percentiles: Dict,
        volume_percentiles: Dict
    ) -> Dict:
        """Calculate optimal mixed fleet using distribution data"""
        
        # Strategy: Use smallest/cheapest vehicles for orders they can handle
        # Then use larger vehicles for remaining orders
        
        fleet_composition = {v: 0 for v in self.vehicle_specs.keys()}
        total_cost = 0
        orders_handled = 0
        
        # Sort vehicles by cost efficiency
        vehicles_by_cost = sorted(
            self.vehicle_specs.items(),
            key=lambda x: x[1].cost_per_day
        )
        
        remaining_orders = daily_orders
        
        for vehicle_type, spec in vehicles_by_cost:
            if remaining_orders <= 0:
                break
                
            coverage_data = vehicle_coverage[vehicle_type]
            coverage_pct = coverage_data["overall_coverage_pct"]
            capacity = coverage_data["effective_capacity"]
            
            # Calculate how many orders this vehicle type should handle
            orders_for_this_type = min(
                remaining_orders,
                daily_orders * (coverage_pct / 100.0)
            )
            
            if orders_for_this_type > 0 and capacity > 0:
                vehicles_needed = math.ceil(orders_for_this_type / capacity)
                fleet_composition[vehicle_type] = vehicles_needed
                total_cost += vehicles_needed * spec.cost_per_day
                orders_handled += min(orders_for_this_type, vehicles_needed * capacity)
                remaining_orders -= orders_for_this_type
        
        # Ensure we have enough capacity for all orders
        if remaining_orders > 0:
            # Add trucks for remaining heavy/bulky orders
            truck_capacity = vehicle_coverage["truck"]["effective_capacity"]
            additional_trucks = math.ceil(remaining_orders / truck_capacity)
            fleet_composition["truck"] += additional_trucks
            total_cost += additional_trucks * self.vehicle_specs["truck"].cost_per_day
            orders_handled += remaining_orders
        
        total_vehicles = sum(fleet_composition.values())
        
        return {
            "total_vehicles": total_vehicles,
            "fleet_composition": fleet_composition,
            "total_daily_cost": total_cost,
            "cost_per_delivery": total_cost / daily_orders if daily_orders > 0 else total_cost,
            "coverage": min(100.0, (orders_handled / daily_orders) * 100) if daily_orders > 0 else 100.0,
            "distribution_strategy": "Optimized for actual order weight/volume patterns"
        }
    
    def _generate_distribution_insights(
        self, 
        vehicle_coverage: Dict, 
        optimal_fleet: Dict,
        weight_percentiles: Dict,
        volume_percentiles: Dict
    ) -> List[str]:
        """Generate insights based on distribution analysis"""
        insights = []
        
        # Coverage insights
        fleet_comp = optimal_fleet["fleet_composition"]
        
        if fleet_comp.get("motorcycle", 0) > 0:
            motor_coverage = vehicle_coverage["motorcycle"]["overall_coverage_pct"]
            insights.append(f"🏍️ Motorcycles can handle {motor_coverage:.0f}% of orders - excellent for light deliveries")
        
        if fleet_comp.get("van", 0) > 0:
            van_coverage = vehicle_coverage["van"]["overall_coverage_pct"]
            insights.append(f"🚐 Vans provide {van_coverage:.0f}% coverage - good balance of capacity and cost")
        
        if fleet_comp.get("truck", 0) > 0:
            truck_coverage = vehicle_coverage["truck"]["overall_coverage_pct"]
            insights.append(f"🚛 Trucks needed for {100-truck_coverage:.0f}% of heaviest/bulkiest orders")
        
        # Distribution-specific insights
        p90_weight = weight_percentiles.get('p90', 0)
        p95_weight = weight_percentiles.get('p95', 0)
        
        if p90_weight < 15:  # 90% of orders under 15kg
            insights.append(f"📊 90% of orders are under {p90_weight:.1f}kg - favor smaller vehicles")
        
        if p95_weight > 30:  # 5% of orders over 30kg  
            insights.append(f"⚠️ 5% of orders exceed {p95_weight:.1f}kg - ensure heavy-duty vehicle capacity")
        
        # Cost efficiency insight
        cost_per_delivery = optimal_fleet["cost_per_delivery"]
        if cost_per_delivery < 15:
            insights.append(f"💰 Excellent cost efficiency: ${cost_per_delivery:.2f} per delivery")
        else:
            insights.append(f"💡 Consider route optimization - current cost: ${cost_per_delivery:.2f} per delivery")
        
        return insights
