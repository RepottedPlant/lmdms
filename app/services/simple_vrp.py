"""
Simple Python-based Vehicle Routing Service
Fallback routing solution when jsprit is not available
"""
import math
import uuid
import logging
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class SimpleLocation:
    """Simple location for routing"""
    id: str
    lat: float
    lon: float
    demand: float = 1.0


@dataclass
class SimpleVehicle:
    """Simple vehicle for routing"""
    id: str
    capacity: float
    start_lat: float
    start_lon: float


@dataclass
class SimpleRoute:
    """Simple route result"""
    vehicle_driver_id: str
    locations: List[SimpleLocation]
    total_distance: float
    total_cost: float


class SimplePythonVRPSolver:
    """
    Simple Python-based VRP solver using nearest neighbor heuristic
    Fallback when jsprit is not available
    """
    
    def __init__(self):
        self.earth_radius_km = 6371.0
    
    def haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two points using Haversine formula"""
        
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        
        a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return self.earth_radius_km * c
    
    def nearest_neighbor_route(
        self,
        depot_lat: float,
        depot_lon: float,
        locations: List[SimpleLocation],
        vehicle_capacity: float
    ) -> List[SimpleLocation]:
        """
        Create route using nearest neighbor heuristic with capacity constraint
        """
        
        if not locations:
            return []
        
        route = []
        remaining_locations = locations.copy()
        current_lat, current_lon = depot_lat, depot_lon
        current_load = 0.0
        
        while remaining_locations and current_load < vehicle_capacity:
            # Find nearest location that fits in vehicle
            nearest_location = None
            nearest_distance = float('inf')
            
            for location in remaining_locations:
                if current_load + location.demand <= vehicle_capacity:
                    distance = self.haversine_distance(
                        current_lat, current_lon,
                        location.lat, location.lon
                    )
                    if distance < nearest_distance:
                        nearest_distance = distance
                        nearest_location = location
            
            if nearest_location:
                route.append(nearest_location)
                remaining_locations.remove(nearest_location)
                current_lat, current_lon = nearest_location.lat, nearest_location.lon
                current_load += nearest_location.demand
            else:
                # No more locations fit in this vehicle
                break
        
        return route
    
    def calculate_route_distance(
        self,
        depot_lat: float,
        depot_lon: float,
        route: List[SimpleLocation]
    ) -> float:
        """Calculate total distance for a route"""
        
        if not route:
            return 0.0
        
        total_distance = 0.0
        current_lat, current_lon = depot_lat, depot_lon
        
        # Distance from depot to first location
        for location in route:
            distance = self.haversine_distance(
                current_lat, current_lon,
                location.lat, location.lon
            )
            total_distance += distance
            current_lat, current_lon = location.lat, location.lon
        
        # Distance back to depot
        total_distance += self.haversine_distance(
            current_lat, current_lon,
            depot_lat, depot_lon
        )
        
        return total_distance
    
    def solve_vrp(
        self,
        depot_lat: float,
        depot_lon: float,
        locations: List[SimpleLocation],
        vehicles: List[SimpleVehicle]
    ) -> List[SimpleRoute]:
        """
        Solve VRP using simple heuristics
        """
        
        routes = []
        remaining_locations = locations.copy()
        
        for vehicle in vehicles:
            if not remaining_locations:
                break
            
            # Create route for this vehicle
            vehicle_route = self.nearest_neighbor_route(
                depot_lat, depot_lon,
                remaining_locations,
                vehicle.capacity
            )
            
            if vehicle_route:
                # Remove assigned locations from remaining
                for location in vehicle_route:
                    if location in remaining_locations:
                        remaining_locations.remove(location)
                
                # Calculate route metrics
                distance = self.calculate_route_distance(depot_lat, depot_lon, vehicle_route)
                cost = distance * 0.5  # Simple cost calculation ($0.50 per km)
                
                routes.append(SimpleRoute(
                    vehicle_driver_id=vehicle.id,
                    locations=vehicle_route,
                    total_distance=distance,
                    total_cost=cost
                ))
        
        return routes
    
    def create_mock_solution(
        self,
        depot_lat: float,
        depot_lon: float,
        order_count: int,
        vehicle_count: int
    ) -> Dict[str, Any]:
        """
        Create a mock solution for testing/demo purposes
        """
        
        # Generate mock locations around depot
        locations = []
        for i in range(order_count):
            # Random locations within ~5km of depot
            lat_offset = (hash(f"lat_{i}") % 1000) / 100000.0  # ±0.01 degrees
            lon_offset = (hash(f"lon_{i}") % 1000) / 100000.0  # ±0.01 degrees
            
            locations.append(SimpleLocation(
                id=f"order_{i}",
                lat=depot_lat + lat_offset,
                lon=depot_lon + lon_offset,
                demand=1.0
            ))
        
        # Generate mock vehicles
        vehicles = []
        for i in range(vehicle_count):
            vehicles.append(SimpleVehicle(
                id=f"vehicle_{i}",
                capacity=20.0,  # Can handle 20 orders
                start_lat=depot_lat,
                start_lon=depot_lon
            ))
        
        # Solve with simple algorithm
        routes = self.solve_vrp(depot_lat, depot_lon, locations, vehicles)
        
        # Format as jsprit-like solution
        solution = {
            "cost": sum(route.total_cost for route in routes),
            "distance": sum(route.total_distance for route in routes),
            "time": sum(len(route.locations) * 5 for route in routes),  # 5 min per stop
            "routes": [
                {
                    "vehicle_driver_id": route.vehicle_driver_id,
                    "locations": [
                        {
                            "id": loc.id,
                            "lat": loc.lat,
                            "lon": loc.lon,
                            "arrival_time": i * 5,  # 5 minutes per stop
                            "service_time": 5
                        }
                        for i, loc in enumerate(route.locations)
                    ],
                    "distance": route.total_distance,
                    "cost": route.total_cost
                }
                for route in routes
            ],
            "unassigned_jobs": [],
            "computation_time": 0.1
        }
        
        return solution


# Convenience function
def create_simple_vrp_solution(
    depot_lat: float,
    depot_lon: float,
    order_count: int = 50,
    vehicle_count: int = 3
) -> Dict[str, Any]:
    """Create a simple VRP solution for testing"""
    
    solver = SimplePythonVRPSolver()
    return solver.create_mock_solution(depot_lat, depot_lon, order_count, vehicle_count)
