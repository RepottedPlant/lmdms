"""
jsprit Service Client for VRP Optimization

This module provides a Python client for communicating with the jsprit optimization service.
It handles API requests, response parsing, and error handling for VRP optimization tasks.
"""

import asyncio
import aiohttp
import json
import logging
from typing import Dict, List, Optional, Union
from aiohttp import ClientSession, ClientTimeout
import os
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class Location:
    """Location data for orders and depots"""
    lat: Optional[float] = None
    lng: Optional[float] = None
    x: Optional[float] = None
    y: Optional[float] = None


@dataclass
class TimeWindow:
    """Time window constraint"""
    start: float  # minutes from start of day
    end: float    # minutes from start of day


@dataclass
class Order:
    """Order/service request"""
    id: str
    location: Location
    demand: Dict[str, float]  # e.g., {"weight": 10.5, "volume": 0.5}
    time_windows: Optional[List[TimeWindow]] = None
    service_time: float = 5.0  # minutes
    priority: int = 1  # 1-5, higher is more important


@dataclass
class Depot:
    """Depot/starting location"""
    id: str
    location: Location


@dataclass
class VehicleType:
    """Vehicle type specification"""
    type_id: str
    capacity: Dict[str, float]  # e.g., {"weight": 1500, "volume": 8.0}
    fixed_cost: float = 0.0
    variable_cost: float = 1.0
    max_vehicles: Optional[int] = None
    working_hours: float = 8.0


@dataclass
class VRPConstraints:
    """VRP optimization constraints"""
    max_route_time: float = 480.0  # 8 hours in minutes
    fleet_size_type: str = "INFINITE"  # INFINITE or FINITE


@dataclass
class OptimizationConfig:
    """Optimization algorithm configuration"""
    max_iterations: int = 2000
    time_limit_seconds: int = 600
    consider_fixed_costs: bool = True


class JspritClient:
    """Client for jsprit optimization service"""
    
    def __init__(self, base_url: Optional[str] = None):
        from app.core.config import get_settings
        settings = get_settings()

        default_url = "http://localhost:8080/api/v1/vrp"

        self.base_url = (base_url or getattr(settings, "JSPRIT_BASE_URL", None) or default_url).rstrip("/")
        self._session: Optional[ClientSession] = None  # optional backing field
        self._timeout = ClientTimeout(total=60)        # tweak as you like
        self.logger = logging.getLogger(__name__)

    async def _ensure_session(self) -> ClientSession:
        """Create or return a live aiohttp session (never None)."""
        if self._session is None or self._session.closed:
            self._session = ClientSession(timeout=self._timeout)
        return self._session

    async def __aenter__(self) -> "JspritClient":
        await self._ensure_session()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self._session and not self._session.closed:
            await self._session.close()

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            url = f"{self.base_url}/health"
            async with session.get(url) as resp:
                ok = resp.status == 200
                if not ok:
                    self.logger.warning("jsprit health %s -> %s", url, resp.status)
                return ok
        except Exception as e:
            self.logger.error("Health check failed for %s: %s", self.base_url, e)
            return False
    
    async def optimize_vrp_async(
        self,
        orders: List["Order"],
        depots: List["Depot"],
        vehicle_types: List["VehicleType"],
        constraints: Optional["VRPConstraints"] = None,
        optimization_config: Optional["OptimizationConfig"] = None
    ) -> Dict:
        request_data = {
            "orders": [self._order_to_dict(order) for order in orders],
            "depots": [self._depot_to_dict(depot) for depot in depots],
            "vehicle_types": [self._vehicle_type_to_dict(vt) for vt in vehicle_types],
            "constraints": asdict(constraints) if constraints else asdict(VRPConstraints()),
            "optimization_config": asdict(optimization_config) if optimization_config else asdict(OptimizationConfig())
        }
        try:
            session = await self._ensure_session()
            async with session.post(
                f"{self.base_url}/optimize",
                json=request_data,
                headers={"Content-Type": "application/json"}
            ) as response:
                if response.status == 202:
                    return await response.json()
                error_text = await response.text()
                raise Exception(f"Optimization request failed: {response.status} - {error_text}")
        except Exception as e:
            self.logger.error(f"VRP optimization request failed: {e}")
            raise
    
    async def optimize_vrp_sync(
        self,
        orders: List["Order"],
        depots: List["Depot"],
        vehicle_types: List["VehicleType"],
        constraints: Optional["VRPConstraints"] = None,
        optimization_config: Optional["OptimizationConfig"] = None
    ) -> Dict:
        request_data = {
            "orders": [self._order_to_dict(order) for order in orders],
            "depots": [self._depot_to_dict(depot) for depot in depots],
            "vehicle_types": [self._vehicle_type_to_dict(vt) for vt in vehicle_types],
            "constraints": asdict(constraints) if constraints else asdict(VRPConstraints()),
            "optimization_config": asdict(optimization_config) if optimization_config else asdict(OptimizationConfig())
        }
        try:
            session = await self._ensure_session()
            async with session.post(
                f"{self.base_url}/optimize/sync",
                json=request_data,
                headers={"Content-Type": "application/json"}
            ) as response:
                if response.status == 200:
                    return await response.json()
                error_text = await response.text()
                raise Exception(f"Synchronous optimization failed: {response.status} - {error_text}")
        except Exception as e:
            self.logger.error(f"Synchronous VRP optimization failed: {e}")
            raise
    
    async def get_job_status(self, job_id: str) -> Dict:
        try:
            session = await self._ensure_session()
            async with session.get(f"{self.base_url}/jobs/{job_id}") as response:
                if response.status == 200:
                    return await response.json()
                if response.status == 404:
                    return {"status": "NOT_FOUND", "error_message": "Job not found"}
                error_text = await response.text()
                raise Exception(f"Job status request failed: {response.status} - {error_text}")
        except Exception as e:
            self.logger.error(f"Job status request failed: {e}")
            raise
    
    async def wait_for_completion(self, job_id: str, max_wait_seconds: int = 600, check_interval: float = 2.0) -> Dict:
        start_time = datetime.now()
        # small grace delay so the async worker can mark the job in Redis
        await asyncio.sleep(min(check_interval, 1.0))

        while (datetime.now() - start_time).total_seconds() < max_wait_seconds:
            try:
                status_response = await self.get_job_status(job_id)
                status = (status_response or {}).get("status")

                if status == "COMPLETED":
                    return status_response
                if status == "FAILED":
                    raise Exception(f"Optimization failed: {status_response.get('error_message', 'Unknown error')}")

                # Treat NOT_FOUND as transient (Redis not yet populated); keep polling
                if status in (None, "PENDING", "RUNNING", "NOT_FOUND"):
                    await asyncio.sleep(check_interval)
                    continue

                # Anything unexpected – keep waiting rather than crashing immediately
                await asyncio.sleep(check_interval)

            except Exception as e:
                # Network hiccup? keep trying unless time’s up
                self.logger.warning(f"Error checking job status: {e}, retrying...")
                await asyncio.sleep(check_interval)

        raise TimeoutError(f"Job {job_id} did not complete within {max_wait_seconds} seconds")
    
    def _order_to_dict(self, order: Order) -> Dict:
        """Convert Order to dictionary"""
        order_dict = {
            "id": order.id,
            "location": asdict(order.location),
            "demand": order.demand,
            "service_time": order.service_time
        }
        
        if order.time_windows:
            order_dict["time_windows"] = [asdict(tw) for tw in order.time_windows]
        
        return order_dict
    
    def _depot_to_dict(self, depot: Depot) -> Dict:
        """Convert Depot to dictionary"""
        return {
            "id": depot.id,
            "location": asdict(depot.location)
        }
    
    def _vehicle_type_to_dict(self, vehicle_type: VehicleType) -> Dict:
        """Convert VehicleType to dictionary"""
        return {
            "type_id": vehicle_type.type_id,
            "capacity": vehicle_type.capacity,
            "fixed_cost": vehicle_type.fixed_cost,
            "variable_cost": vehicle_type.variable_cost,
            "max_vehicles": vehicle_type.max_vehicles,
            "working_hours": vehicle_type.working_hours
        }


# Example usage and testing functions
async def test_jsprit_service():
    """Test function for the jsprit service"""
    
    # Create test data
    orders = [
        Order(
            id="order_1",
            location=Location(lat=22.5726, lng=88.3639),  # Kolkata
            demand={"weight": 100, "volume": 2.0}
        ),
        Order(
            id="order_2", 
            location=Location(lat=22.6273, lng=88.4281),  # Salt Lake
            demand={"weight": 150, "volume": 3.0}
        ),
        Order(
            id="order_3",
            location=Location(lat=22.5448, lng=88.3426),  # Park Street
            demand={"weight": 80, "volume": 1.5}
        )
    ]
    
    depots = [
        Depot(
            id="depot_1",
            location=Location(lat=22.5958, lng=88.3716)  # Central Kolkata
        )
    ]
    
    vehicle_types = [
        VehicleType(
            type_id="motorcycle",
            capacity={"weight": 50, "volume": 0.2},
            fixed_cost=120.0,
            variable_cost=0.08,
            max_vehicles=3
        ),
        VehicleType(
            type_id="van",
            capacity={"weight": 1500, "volume": 8.0},
            fixed_cost=170.0,
            variable_cost=0.15,
            max_vehicles=2
        ),
        VehicleType(
            type_id="truck", 
            capacity={"weight": 5000, "volume": 25.0},
            fixed_cost=220.0,
            variable_cost=0.25,
            max_vehicles=1
        )
    ]
    
    constraints = VRPConstraints(
        max_route_time=480.0,  # 8 hours
        fleet_size_type="FINITE"
    )
    
    optimization_config = OptimizationConfig(
        max_iterations=1000,
        time_limit_seconds=30,
        consider_fixed_costs=True
    )
    
    async with JspritClient() as client:
        # Check health
        print("Checking jsprit service health...")
        is_healthy = await client.health_check()
        print(f"Service healthy: {is_healthy}")
        
        if not is_healthy:
            print("Service is not healthy, skipping optimization test")
            return
        
        # Test synchronous optimization
        print("\nTesting synchronous optimization...")
        try:
            sync_result = await client.optimize_vrp_sync(
                orders=orders,
                depots=depots,
                vehicle_types=vehicle_types,
                constraints=constraints,
                optimization_config=optimization_config
            )
            print(f"Synchronous result: {json.dumps(sync_result, indent=2)}")
        
        except Exception as e:
            print(f"Synchronous optimization failed: {e}")
        
        # Test asynchronous optimization
        print("\nTesting asynchronous optimization...")
        try:
            async_result = await client.optimize_vrp_async(
                orders=orders,
                depots=depots,
                vehicle_types=vehicle_types,
                constraints=constraints,
                optimization_config=optimization_config
            )
            print(f"Async request submitted: {async_result}")
            
            if async_result.get("status") == "PENDING":
                job_id = async_result["job_id"]
                print(f"Waiting for job {job_id} to complete...")
                
                final_result = await client.wait_for_completion(job_id)
                print(f"Final result: {json.dumps(final_result, indent=2)}")
        
        except Exception as e:
            print(f"Asynchronous optimization failed: {e}")


if __name__ == "__main__":
    # Run the test
    asyncio.run(test_jsprit_service())
