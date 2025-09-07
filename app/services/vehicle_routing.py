"""
Vehicle Routing Problem (VRP) Service
Implements route optimization using jsprit VRP solver with Python fallback
"""
import uuid
import asyncio
import logging
from datetime import datetime, timedelta, time
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, cast
from sqlalchemy.orm import defer
from sqlalchemy.orm import selectinload

from app.models.city import City
from app.models.core import Order, VehicleDriver
from app.models.routing import Route, RouteStop, OptimizationResult
from app.models.siting import Depot, SitingScenario
from app.db.database import get_async_db, async_session_maker
from app.services.simple_vrp import SimplePythonVRPSolver, create_simple_vrp_solution
from app.services.jsprit_client import JspritClient, VehicleType as JspritVehicleType
import uuid as _uuid

logger = logging.getLogger(__name__)

try:
    # Only needed for the explicit cast; OK to import if you already use geoalchemy2
    from geoalchemy2 import Geometry
except Exception:
    Geometry = None  # we’ll use a text cast as a fallback if needed

@dataclass
class VRPRequest:
    """VRP optimization request"""
    scenario_id: uuid.UUID
    city_id: int
    date: datetime
    depot_coords: Tuple[float, float]  # (lat, lon)
    vehicle_driver_ids: List[uuid.UUID]
    max_distance: Optional[float] = None
    max_duration: Optional[float] = None
    service_time: int = 300  # 5 minutes default service time per stop


@dataclass
class RouteOptimization:
    """Single route optimization result"""
    vehicle_driver_id: uuid.UUID
    depot_coords: Tuple[float, float]
    order_ids: List[uuid.UUID]
    sequence: List[int]
    total_distance: float
    total_duration: float
    total_cost: float
    geometry: Optional[str] = None


@dataclass
class VRPSolution:
    """Complete VRP solution"""
    request_id: uuid.UUID
    routes: List[RouteOptimization]
    total_distance: float
    total_duration: float
    total_cost: float
    unassigned_orders: List[uuid.UUID]
    optimization_time: float
    solver_used: str


class VehicleRoutingService:
    """Main VRP service class with jsprit and Python fallback"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.jsprit_client = JspritClient()
        self.simple_vrp_solver = SimplePythonVRPSolver()
    
    async def _get_jsprit_service(self):
        """Get jsprit VRP service if available"""
        try:
            from app.core.config import get_settings
            base_url = getattr(get_settings(), "JSPRIT_BASE_URL", "http://localhost:8080/api/v1/vrp")
            client = JspritClient(base_url=base_url)
            await client.__aenter__()
            healthy = await client.health_check()
            if healthy:
                logger.info("jsprit health OK at %s", base_url)
                return client
            logger.warning("jsprit health check failed at %s", base_url)
            await client.__aexit__(None, None, None)
            return None
        except Exception:
            logger.exception("Failed to create jsprit client")
            return None
    
    async def get_daily_orders(
        self, 
        city_id: int, 
        date: datetime
    ) -> List[Order]:
        """Get orders for a specific city and date"""
        start_date = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = start_date + timedelta(days=1)
        
        query = select(Order).where(
            and_(
                Order.city_id == city_id,
                Order.ts >= start_date,
                Order.ts < end_date
            )
        ).order_by(Order.ts)
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def get_available_vehicles(
        self, 
        vehicle_driver_ids: Optional[List[uuid.UUID]] = None
    ) -> List[VehicleDriver]:
        """Get available vehicles"""
        query = select(VehicleDriver).where(VehicleDriver.is_active == True)
        
        if vehicle_driver_ids:
            query = query.where(VehicleDriver.id.in_(vehicle_driver_ids))
        
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    # app/services/vehicle_routing.py
    async def get_depots_for_scenario(self, scenario_id: uuid.UUID) -> List[Depot]:
        """
        Get all depots for a scenario, extracting (lat, lon) from a GEOGRAPHY(POINT,4326) column.
        Robust to PostGIS/geography quirks and keeps the session healthy on errors.
        """
        # --- Attempt 1: compute lat/lon without selecting the raw geom column ---
        try:
            if Geometry is not None:
                geom_as_geom = cast(Depot.geom, Geometry(geometry_type="POINT", srid=4326))
            else:
                # Fallback textual cast if geoalchemy2 isn't available
                # This produces: (depots.geom)::geometry in SQL
                geom_as_geom = Depot.geom.op("::")(type_="geometry")

            q = (
                select(
                    Depot.id,
                    Depot.scenario_id,
                    Depot.label,
                    Depot.capacity,
                    Depot.city_id,
                    Depot.service_cities,
                    func.ST_Y(geom_as_geom).label("lat"),
                    func.ST_X(geom_as_geom).label("lon"),
                )
                .where(Depot.scenario_id == scenario_id)
            )
            res = await self.db.execute(q)
            rows = res.all()

            depots: List[Depot] = []
            for row in rows:
                # row is a tuple in the order of the select list
                (
                    dep_id, sc_id, label, capacity, city_id, service_cities, lat, lon
                ) = row

                d = Depot(
                    id=dep_id,
                    scenario_id=sc_id,
                    label=label,
                    capacity=capacity,
                    city_id=city_id,
                    service_cities=service_cities,
                )
                # attach transient attributes for downstream use
                d.lat = float(lat) if lat is not None else None
                d.lon = float(lon) if lon is not None else None
                depots.append(d)

            if depots:
                return depots

        except Exception as e:
            # CRITICAL: clear the aborted state so subsequent queries can run
            logger.warning("Depot lat/lon extraction via ST_X/ST_Y failed. Rolling back. Error: %s", e)
            try:
                await self.db.rollback()
            except Exception:
                pass

        # --- Attempt 2: fallback that avoids all PostGIS functions and avoids fetching geom ---
        try:
            res = await self.db.execute(
                select(Depot)
                .options(
                    defer(Depot.geom)  # do NOT fetch geom to avoid ST_AsBinary on geography
                )
                .where(Depot.scenario_id == scenario_id)
            )
            depots = []
            for depot_obj in res.scalars().all():
                # If your table doesn’t have numeric lat/lon columns,
                # these will remain None; caller should guard against that.
                depot_obj.lat = getattr(depot_obj, "lat", None)
                depot_obj.lon = getattr(depot_obj, "lon", None)
                depots.append(depot_obj)
            return depots
        except Exception:
            logger.exception("Depot fallback select failed")
            raise


    async def get_depot_for_scenario(
        self, 
        scenario_id: uuid.UUID
    ) -> Optional[Depot]:
        """Get the most recent (first) depot for a scenario; legacy convenience."""
        depots = await self.get_depots_for_scenario(scenario_id)
        return depots[0] if depots else None
    
    def _convert_jsprit_solution_to_routes(
        self,
        jsprit_solution,
        vehicles: List[VehicleDriver],
        depot_coords: Tuple[float, float]
    ) -> List[RouteOptimization]:
        """Convert jsprit solution to RouteOptimization objects"""
        routes = []
        
        for route_data in jsprit_solution.routes:
            # Find vehicle by ID
            vehicle = next((v for v in vehicles if str(v.id) == route_data['vehicleDriverId']), None)
            if not vehicle:
                continue
            
            # Extract order IDs from activities
            order_ids = []
            sequence = []
            
            for i, activity in enumerate(route_data.get('activities', [])):
                if activity.get('type') == 'delivery':
                    try:
                        order_id = uuid.UUID(activity['locationId'])
                        order_ids.append(order_id)
                        sequence.append(i)
                    except (ValueError, KeyError):
                        continue
            
            route_opt = RouteOptimization(
                vehicle_driver_id=vehicle.id,
                depot_coords=depot_coords,
                order_ids=order_ids,
                sequence=sequence,
                total_distance=route_data.get('distance', 0.0),
                total_duration=route_data.get('time', 0.0),
                total_cost=route_data.get('cost', 0.0)
            )
            routes.append(route_opt)
        
        return routes
    
    async def optimize_routes(self, request: VRPRequest) -> VRPSolution:
        """Main VRP optimization method with jsprit and Python fallback"""
        start_time = datetime.utcnow()
        
        # Get data
        orders = await self.get_daily_orders(request.city_id, request.date)
        vehicles = await self.get_available_vehicles(request.vehicle_driver_ids)
        depots = await self.get_depots_for_scenario(request.scenario_id)
        
        logger.info(f"VRP Data: {len(orders)} orders, {len(vehicles)} vehicles, {len(depots)} depots")
        
        if not orders:
            logger.warning(f"No orders found for city {request.city_id} on {request.date}")
            return VRPSolution(
                request_id=uuid.uuid4(),
                routes=[],
                total_distance=0.0,
                total_duration=0.0,
                total_cost=0.0,
                unassigned_orders=[],
                optimization_time=0.0,
                solver_used="no_data"
            )
        
        if not vehicles:
            logger.warning("No vehicles available for optimization")
            return VRPSolution(
                request_id=uuid.uuid4(),
                routes=[],
                total_distance=0.0,
                total_duration=0.0,
                total_cost=0.0,
                unassigned_orders=[order.id for order in orders],
                optimization_time=0.0,
                solver_used="no_vehicles"
            )
            
        if not depots:
            logger.warning(f"No depots found for scenario {request.scenario_id}")
            return VRPSolution(
                request_id=uuid.uuid4(),
                routes=[],
                total_distance=0.0,
                total_duration=0.0,
                total_cost=0.0,
                unassigned_orders=[order.id for order in orders],
                optimization_time=0.0,
                solver_used="no_depots"
            )
        
        # Use the first depot for now (multi-depot optimization can be added later)
        main_depot = depots[0] if depots else None
        if not main_depot or main_depot.lat is None or main_depot.lon is None:
            raise ValueError("Depot found but missing coordinates (lat/lon). "
                            "Verify depots.geom and PostGIS availability.")
        depot_coords = (main_depot.lat, main_depot.lon)
        
        # Try jsprit first if available
        jsprit_service = await self._get_jsprit_service()
        if jsprit_service:
            try:
                logger.info("Attempting jsprit optimization...")

                from app.services.jsprit_client import Order as JspritOrder, Depot as JspritDepot, VehicleType, Location

                # filter out bad orders (no coords)
                valid_orders = [o for o in orders if o.lat is not None and o.lon is not None]
                if not valid_orders:
                    logger.warning("No geocoded orders; skipping jsprit")
                    raise RuntimeError("no_geocoded_orders")

                jsprit_orders = [
                    JspritOrder(
                        id=str(o.id),
                        location=Location(lat=o.lat, lng=o.lon),
                        demand={"weight": 1.0},
                        service_time=5.0
                    )
                    for o in valid_orders
                ]

                depot = JspritDepot(
                    id="main_depot",
                    location=Location(lat=main_depot.lat, lng=main_depot.lon)
                )

                vehicle_types = self._build_jsprit_vehicle_types_from_db(vehicles)

                # Submit async job
                submit = await jsprit_service.optimize_vrp_async(
                    orders=jsprit_orders,
                    depots=[depot],
                    vehicle_types=vehicle_types,
                )

                from app.services.jsprit_client import OptimizationConfig
                optimization_config = OptimizationConfig()
                # derive a max wait: time limit + buffer, or fall back
                time_limit = (optimization_config.time_limit_seconds if optimization_config else None) or 600
                max_wait = max(time_limit + 120, 300)  # buffer 2 mins, minimum 5 mins

                # If we got a job envelope, wait for completion (solver needs ~237s per your logs)
                if submit and submit.get("status") in {"PENDING", "RUNNING"} and submit.get("job_id"):
                    jsprit_result = await jsprit_service.wait_for_completion(submit["job_id"], max_wait_seconds=max_wait)
                else:
                    jsprit_result = submit  # inline result shape

                return await self._convert_jsprit_solution(jsprit_result, valid_orders, vehicles, depot_coords)

                
            except Exception as e:
                logger.warning(f"jsprit optimization failed: {e}", exc_info=True)

            finally:
                try:
                    await jsprit_service.__aexit__(None, None, None)
                except Exception:
                    pass
        
        # Fallback to Python-based optimization
        logger.info("Using Python fallback optimization...")
        return await self._python_fallback_optimization(orders, vehicles, depot_coords)
    
    async def _convert_jsprit_solution(self, jsprit_result: dict, orders, vehicles, depot_coords) -> VRPSolution:
        def _f(x, d=0.0):
            try:
                return float(x)
            except (TypeError, ValueError):
                return float(d)

        # Some servers return the solution at top-level, some under "result"
        envelope = jsprit_result or {}
        solution = envelope.get("solution") or envelope.get("result", {}).get("solution") or {}
        routes_in = solution.get("routes") or []

        # fast lookup of orders
        order_ids_set = {o.id for o in orders}

        # vehicle fallback pool (round-robin)
        from collections import deque
        vehicle_pool = deque(v.id for v in vehicles)

        routes: list[RouteOptimization] = []
        for route in routes_in:
            vid = route.get("vehicle_driver_id") or route.get("vehicleDriverId") or ""
            vehicle = next((v for v in vehicles if str(v.id) == str(vid)), None)
            if not vehicle:
                # jsprit id doesn't match our UUIDs -> assign next available
                if not vehicle_pool:
                    continue
                assigned_vid = vehicle_pool[0]
                vehicle_pool.rotate(-1)
            else:
                assigned_vid = vehicle.id

            # collect order ids from either 'stops' or 'activities'
            collected: list[uuid.UUID] = []

            stops = route.get("stops")
            if isinstance(stops, list):
                for s in stops:
                    loc = s.get("order_id") or s.get("locationId")
                    if loc and loc != "depot":
                        try:
                            oid = uuid.UUID(loc)
                            if oid in order_ids_set:
                                collected.append(oid)
                        except Exception:
                            pass
            else:
                for act in route.get("activities") or []:
                    loc = act.get("locationId")
                    if loc and loc != "depot":
                        try:
                            oid = uuid.UUID(loc)
                            if oid in order_ids_set:
                                collected.append(oid)
                        except Exception:
                            pass

            routes.append(RouteOptimization(
                vehicle_driver_id=assigned_vid,
                depot_coords=depot_coords,
                order_ids=collected,
                sequence=list(range(len(collected))),
                total_distance=_f(route.get("route_distance") or route.get("distance")),
                total_duration=_f(route.get("route_time") or route.get("time")),
                total_cost=_f(route.get("route_cost") or route.get("cost")),
            ))

        assigned = {oid for r in routes for oid in r.order_ids}
        unassigned = [o.id for o in orders if o.id not in assigned]

        # computation time might be top-level or under metrics; might be None
        ms = envelope.get("computation_time_ms")
        if ms is None:
            ms = (envelope.get("metrics") or {}).get("computation_time_ms")
        optimization_time = _f(ms) / 1000.0

        return VRPSolution(
            request_id=uuid.uuid4(),
            routes=routes,
            total_distance=_f(solution.get("total_distance")),
            total_duration=_f(solution.get("total_time") or solution.get("total_duration")),
            total_cost=_f(solution.get("total_cost")),
            unassigned_orders=unassigned,
            optimization_time=optimization_time,
            solver_used="jsprit",
        )

    
    async def _python_fallback_optimization(
        self,
        orders: List[Order],
        vehicles: List[VehicleDriver],
        depot_coords: Tuple[float, float]
    ) -> VRPSolution:
        """Python-based fallback optimization using simple VRP solver"""
        start_time = datetime.utcnow()
        
        # Create mock solution for now (can be enhanced with real optimization)
        depot_lat, depot_lon = depot_coords
        solution_data = create_simple_vrp_solution(
            depot_lat=depot_lat,
            depot_lon=depot_lon,
            order_count=len(orders),
            vehicle_count=len(vehicles)
        )
        
        # Convert to RouteOptimization objects
        routes = []
        for i, route_data in enumerate(solution_data["routes"]):
            if i < len(vehicles):
                vehicle = vehicles[i]
                # Assign orders to this route (simple distribution)
                orders_per_vehicle = len(orders) // len(vehicles) + (1 if i < len(orders) % len(vehicles) else 0)
                start_idx = i * (len(orders) // len(vehicles)) + min(i, len(orders) % len(vehicles))
                end_idx = start_idx + orders_per_vehicle
                
                route_orders = orders[start_idx:end_idx] if start_idx < len(orders) else []
                
                route_opt = RouteOptimization(
                    vehicle_driver_id=vehicle.id,
                    depot_coords=depot_coords,
                    order_ids=[order.id for order in route_orders],
                    sequence=list(range(len(route_orders))),
                    total_distance=route_data.get("distance", 50.0),
                    total_duration=len(route_orders) * 5,  # 5 minutes per stop
                    total_cost=route_data.get("cost", 25.0)
                )
                routes.append(route_opt)
        
        # Calculate totals
        total_distance = solution_data.get("distance", 100.0)
        total_duration = solution_data.get("time", 60.0)
        total_cost = solution_data.get("cost", 50.0)
        
        # All orders are assigned in this simple case
        unassigned_orders = []
        
        optimization_time = (datetime.utcnow() - start_time).total_seconds()
        
        return VRPSolution(
            request_id=uuid.uuid4(),
            routes=routes,
            total_distance=total_distance,
            total_duration=total_duration,
            total_cost=total_cost,
            unassigned_orders=unassigned_orders,
            optimization_time=optimization_time,
            solver_used="python_fallback"
        )
    
    def _fallback_simple_assignment(
        self,
        orders: List[Order],
        vehicles: List[VehicleDriver],
        depot_coords: Tuple[float, float]
    ) -> VRPSolution:
        """Fallback simple assignment when jsprit fails"""
        routes = []
        orders_per_vehicle = len(orders) // len(vehicles) + 1
        
        for i, vehicle in enumerate(vehicles):
            start_idx = i * orders_per_vehicle
            end_idx = min((i + 1) * orders_per_vehicle, len(orders))
            vehicle_orders = orders[start_idx:end_idx]
            
            if vehicle_orders:
                route_opt = RouteOptimization(
                    vehicle_driver_id=vehicle.id,
                    depot_coords=depot_coords,
                    order_ids=[order.id for order in vehicle_orders],
                    sequence=list(range(len(vehicle_orders))),
                    total_distance=len(vehicle_orders) * 5000.0,  # 5km per stop estimate
                    total_duration=len(vehicle_orders) * 900.0,   # 15 min per stop estimate
                    total_cost=len(vehicle_orders) * 10.0         # $10 per stop estimate
                )
                routes.append(route_opt)
        
        total_distance = sum(route.total_distance for route in routes)
        total_duration = sum(route.total_duration for route in routes)
        total_cost = sum(route.total_cost for route in routes)
        
        assigned_order_ids = set()
        for route in routes:
            assigned_order_ids.update(route.order_ids)
        
        unassigned_orders = [
            order.id for order in orders 
            if order.id not in assigned_order_ids
        ]
        
        return VRPSolution(
            request_id=uuid.uuid4(),
            routes=routes,
            total_distance=total_distance,
            total_duration=total_duration,
            total_cost=total_cost,
            unassigned_orders=unassigned_orders,
            optimization_time=0.1,
            solver_used="fallback"
        )
    

    async def save_solution(
        self, 
        solution: VRPSolution, 
        scenario_id: uuid.UUID,
        city_id: int
    ) -> OptimizationResult:
        """Save VRP solution to database"""
        routes_count = len(solution.routes)
        assigned = sum(len(r.order_ids) for r in solution.routes)
        total_stops = assigned + len(solution.unassigned_orders)

        # Canonical metrics (DB column: metrics JSON)
        kpis: Dict[str, Any] = {
            # unit-explicit values
            "total_distance_m": solution.total_distance,
            "total_duration_s": solution.total_duration,
            "total_cost": solution.total_cost,
            "solver": solution.solver_used,
            "total_routes": routes_count,
            "unassigned_orders": len(solution.unassigned_orders),

            # convenient unit-transformed values the UI already expects
            "total_distance_km": (solution.total_distance or 0) / 1000.0,
            "total_duration_hours": (solution.total_duration or 0) / 3600.0,

            # averages/ratios
            "average_route_distance_m": (solution.total_distance or 0) / max(routes_count, 1),
            "average_route_distance": ((solution.total_distance or 0) / max(routes_count, 1)) / 1000.0,  # km alias for UI
            "utilization_rate": 1.0 - (len(solution.unassigned_orders) / max(total_stops, 1)),

            # runtime hint for UI
            "runtime_ms": int((solution.optimization_time or 0) * 1000),
        }

        valid_city_id = None
        if city_id is not None:
            try:
                res = await self.db.execute(select(City.id).where(City.id == city_id))
                if res.scalar_one_or_none() is not None:
                    valid_city_id = city_id
            except Exception:
                pass

        # store canonical stuff where your model/table expect them
        optimization_result = OptimizationResult(
            scenario_id=scenario_id,
            optimization_type="routing",
            objective_value=None,
            total_cost=solution.total_cost,
            total_distance=solution.total_distance,
            total_time=solution.total_duration,
            parameters={"solver": solution.solver_used},
            metrics=kpis,
            status="completed",
            city_id=valid_city_id,   # <- use validated id
            city_name=None,
        )
        self.db.add(optimization_result)
        await self.db.flush()

        # Persist per-route rows
        for route_opt in solution.routes:
            route = Route(
                scenario_id=scenario_id,
                vehicle_driver_id=route_opt.vehicle_driver_id,
                kpis={
                    "total_distance_m": route_opt.total_distance,
                    "total_duration_s": route_opt.total_duration,
                    "total_cost": route_opt.total_cost,
                    "num_stops": len(route_opt.order_ids),
                    "geometry": route_opt.geometry,
                    # legacy aliases
                    "total_distance": route_opt.total_distance,
                    "total_duration": route_opt.total_duration,
                }
            )
            self.db.add(route)
            await self.db.flush()

            for seq, order_id in enumerate(route_opt.order_ids, start=1):
                self.db.add(RouteStop(
                    route_id=route.id,
                    order_id=order_id,
                    seq=seq,
                    service_min=5
                ))

        await self.db.commit()
        return optimization_result
    
    def _hours_between(self, start, end) -> float:
        """Compute hours between two time objects; defaults to 8h if invalid."""
        try:
            if isinstance(start, time) and isinstance(end, time):
                secs = (end.hour*3600 + end.minute*60 + end.second) - (start.hour*3600 + start.minute*60 + start.second)
                # handle overnight shifts minimally (e.g., 22:00 → 06:00)
                if secs <= 0:
                    secs += 24*3600
                return max(0.5, secs / 3600.0)
        except Exception:
            pass
        return 8.0

    def _build_jsprit_vehicle_types_from_db(self, vehicles) -> list[JspritVehicleType]:
        """
        Represent each vehicle as its own jsprit 'vehicle type' with max_vehicles=1.
        This keeps per-vehicle capacity/costs exact and avoids over-creating vehicles.
        """
        vtypes: list[JspritVehicleType] = []
        for v in vehicles:
            # Robust defaults
            weight_cap = float(getattr(v, "capacity_weight", 0.0) or 0.0)
            volume_cap = float(getattr(v, "capacity_volume", 0.0) or 0.0)
            hourly_rate = float(getattr(v, "hourly_rate", 0.0) or 0.0)
            per_km = float(getattr(v, "fuel_cost_per_km", 0.0) or 0.0)
            start = getattr(v, "shift_start", None)
            end = getattr(v, "shift_end", None)
            hours = self._hours_between(start, end)

            # Type id encodes the real vehicle UUID so we can recover it later
            type_id = str(getattr(v, "id"))
            if not type_id or type_id == "None":
                # fallback if model is odd
                type_id = f"{getattr(v, 'vehicle_type', 'vehicle')}_{_uuid.uuid4()}"

            vtypes.append(
                JspritVehicleType(
                    type_id=type_id,
                    capacity={"weight": max(0.0, weight_cap), "volume": max(0.0, volume_cap)},
                    fixed_cost=max(0.0, hourly_rate * hours),     # per-day cost from DB hourly_rate * hours
                    variable_cost=max(0.0, per_km),               # your DB fuel cost per km
                    max_vehicles=1,                                # one real vehicle
                    working_hours=hours,                           # inform solver constraints
                )
            )
        return vtypes



# Utility functions for API endpoints
async def run_daily_optimization(
    scenario_id: uuid.UUID,
    city_id: int,
    date: datetime,
    vehicle_driver_ids: Optional[List[uuid.UUID]] = None,
    service_time: int = 300,
    max_distance: Optional[float] = None,
    max_duration: Optional[float] = None
) -> OptimizationResult:
    """Run VRP optimization for a specific date using jsprit"""
    async with async_session_maker() as db:
        vrp_service = VehicleRoutingService(db)
        
        # Get depot coordinates
        depot = await vrp_service.get_depot_for_scenario(scenario_id)
        if not depot:
            raise ValueError(f"No depot found for scenario {scenario_id}")
        
        # Create VRP request
        request = VRPRequest(
            scenario_id=scenario_id,
            city_id=city_id,
            date=date,
            depot_coords=(depot.lat, depot.lon),
            vehicle_driver_ids=vehicle_driver_ids or [],
            service_time=service_time,
            max_distance=max_distance,
            max_duration=max_duration
        )
        
        # Optimize routes
        solution = await vrp_service.optimize_routes(request)
        
        # Save solution
        return await vrp_service.save_solution(solution, scenario_id, city_id)
