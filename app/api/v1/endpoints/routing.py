"""
Vehicle Routing API endpoints
"""
import uuid
from datetime import datetime, date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.db.database import get_async_db
from app.services.vehicle_routing import (
    VehicleRoutingService, 
    VRPRequest, 
    run_daily_optimization
)
from app.models.core import VehicleDriver, Order
from app.models.routing import Route, RouteStop, OptimizationResult
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload
from app.models.city import City


import logging
logger = logging.getLogger(__name__)



# ---- async job registry (in-memory) ----
_JOBS: dict[str, dict] = {}
_JOBS_LOCK: asyncio.Lock | None = None  # set by lifespan

def _lock() -> asyncio.Lock:
    """Return the shared lock (create if missing — useful for tests)."""
    global _JOBS_LOCK
    if _JOBS_LOCK is None:
        _JOBS_LOCK = asyncio.Lock()
    return _JOBS_LOCK

@asynccontextmanager
async def router_lifespan(app: FastAPI):
    global _JOBS_LOCK
    _JOBS_LOCK = asyncio.Lock()
    try:
        yield
    finally:
        _JOBS.clear()
        _JOBS_LOCK = None

router = APIRouter(lifespan=router_lifespan)

# Pydantic models for API
class VehicleResponse(BaseModel):
    id: uuid.UUID
    vehicle_name: str            # <- was `name`
    license_plate: Optional[str]
    vehicle_type: Optional[str] = None
    capacity_weight: float
    capacity_volume: Optional[float]
    is_active: bool

    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
    """Order response model"""
    id: uuid.UUID
    ts: datetime
    lat: float
    lon: float
    weight: Optional[float]
    volume: Optional[float]
    address: Optional[str]
    customer_name: Optional[str]
    
    class Config:
        from_attributes = True


class RouteStopResponse(BaseModel):
    """Route stop response model"""
    id: uuid.UUID
    order_id: uuid.UUID
    seq: int
    eta_ts: Optional[datetime]
    service_min: Optional[int]
    status: Optional[str]
    order: Optional[OrderResponse]
    
    class Config:
        from_attributes = True


class RouteResponse(BaseModel):
    """Route response model"""
    id: uuid.UUID
    vehicle_driver_id: uuid.UUID
    depot_id: Optional[uuid.UUID]
    kpis: Optional[dict]
    created_at: datetime
    stops: List[RouteStopResponse]
    
    class Config:
        from_attributes = True


class OptimizationRequest(BaseModel):
    """VRP optimization request"""
    scenario_id: uuid.UUID
    city_id: int
    date: date
    vehicle_driver_ids: Optional[List[uuid.UUID]] = None
    max_distance: Optional[float] = Field(None, description="Maximum route distance in meters")
    max_duration: Optional[float] = Field(None, description="Maximum route duration in seconds")
    service_time: int = Field(300, description="Service time per stop in seconds")


class OptimizationResponse(BaseModel):
    id: uuid.UUID
    optimization_type: str
    total_distance: Optional[float] = None
    total_time: Optional[float] = None
    total_cost: Optional[float] = None
    parameters: Optional[dict] = None
    metrics: Optional[dict] = None
    kpis: Optional[dict] = None
    runtime_ms: Optional[int] = None
    status: Optional[str] = None          # <- make optional
    city_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True

class DailyOrdersResponse(BaseModel):
    """Daily orders response"""
    date: date
    city_id: int
    total_orders: int
    total_weight: float
    total_volume: float
    orders: List[OrderResponse]

class OptimizeJobCreateResponse(BaseModel):
    job_id: str
    status: str = "PENDING"   # PENDING | RUNNING | COMPLETED | FAILED

class OptimizeJobStatusResponse(BaseModel):
    job_id: str
    status: str               # PENDING | RUNNING | COMPLETED | FAILED
    optimization_id: Optional[uuid.UUID] = None
    error: Optional[str] = None
    # When completed, we also return the normalized payload you'd return before:
    result: Optional[OptimizationResponse] = None

@router.get("/vehicles", response_model=List[VehicleResponse])
async def get_vehicles(
    active_only: bool = True,
    scenario_id: Optional[uuid.UUID] = None,
    db: AsyncSession = Depends(get_async_db),
):
    q = select(VehicleDriver)
    if active_only:
        q = q.where(VehicleDriver.is_active == True)
    if scenario_id:
        q = q.where(VehicleDriver.scenario_id == scenario_id)
    res = await db.execute(q)
    vds = res.scalars().all()
    return [
        VehicleResponse(
            id=vd.id,
            vehicle_name=vd.vehicle_name,      # <- match field name
            license_plate=vd.license_plate,
            vehicle_type=vd.vehicle_type,
            capacity_weight=vd.capacity_weight,
            capacity_volume=vd.capacity_volume,
            is_active=vd.is_active,
        )
        for vd in vds
    ]


@router.get("/orders/daily", response_model=DailyOrdersResponse)
async def get_daily_orders(
    city_id: int = Query(..., description="City ID"),
    date: date = Query(..., description="Date for orders"),
    db: AsyncSession = Depends(get_async_db)
):
    """Get orders for a specific city and date"""
    vrp_service = VehicleRoutingService(db)
    
    # Convert date to datetime
    datetime_obj = datetime.combine(date, datetime.min.time())
    orders = await vrp_service.get_daily_orders(city_id, datetime_obj)
    
    # Calculate totals
    total_weight = sum(order.weight or 0 for order in orders)
    total_volume = sum(order.volume or 0 for order in orders)
    
    return DailyOrdersResponse(
        date=date,
        city_id=city_id,
        total_orders=len(orders),
        total_weight=total_weight,
        total_volume=total_volume,
        orders=orders
    )

async def _run_optimize_job(job_id: str, request: OptimizationRequest) -> None:
    
    async with _lock():
        _JOBS[job_id]["status"] = "RUNNING"

    try:
        dt = datetime.combine(request.date, datetime.min.time())
        result = await run_daily_optimization(
            scenario_id=request.scenario_id,
            city_id=request.city_id,
            date=dt,
            vehicle_driver_ids=request.vehicle_driver_ids,
            service_time=request.service_time,
            max_distance=request.max_distance,
            max_duration=request.max_duration,
        )

        if not result:
            raise ValueError("No optimization result (no eligible vehicles and/or no orders for the selected date/city).")

        metrics = getattr(result, "metrics", None) or getattr(result, "kpis", {}) or {}
        payload = OptimizationResponse(
            id=result.id,
            optimization_type=getattr(result, "optimization_type", None) or getattr(result, "model", "routing"),
            total_distance=getattr(result, "total_distance", None),
            total_time=getattr(result, "total_time", None),
            total_cost=getattr(result, "total_cost", None),
            parameters=getattr(result, "parameters", None),
            metrics=metrics,
            kpis=metrics,
            runtime_ms=(metrics or {}).get("runtime_ms") if isinstance(metrics, dict) else getattr(result, "runtime_ms", None),
            status=getattr(result, "status", None) or "completed",
            city_id=getattr(result, "city_id", None),
            created_at=result.created_at,
        )

        async with _lock():
            _JOBS[job_id].update({
                "status": "COMPLETED",
                "optimization_id": result.id,
                "result": payload.dict(),
            })

    except Exception as e:
        logger.exception("Async optimize job %s failed", job_id)
        async with _lock():
            _JOBS[job_id].update({
                "status": "FAILED",
                "error": str(e),
            })

@router.post("/optimize", status_code=status.HTTP_202_ACCEPTED, response_model=OptimizeJobCreateResponse)
async def optimize_routes(request: OptimizationRequest):
    """
    Kick off optimization asynchronously.
    Returns a job_id immediately; poll /routing/jobs/{job_id} for status/result.
    """
    job_id = str(uuid.uuid4())
    
    async with _lock():
        _JOBS[job_id] = {"job_id": job_id, "status": "PENDING"}

    # fire-and-forget on the server event loop
    asyncio.create_task(_run_optimize_job(job_id, request))
    return OptimizeJobCreateResponse(job_id=job_id, status="PENDING")


@router.get("/routes/{scenario_id}", response_model=List[RouteResponse])
async def get_scenario_routes(
    scenario_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db)
):
    """Get all routes for a scenario"""
    query = select(Route).where(
        Route.scenario_id == scenario_id
    ).options(
        selectinload(Route.stops).selectinload(RouteStop.order)
    ).order_by(Route.created_at.desc())
    
    result = await db.execute(query)
    routes = result.scalars().all()
    return routes


@router.get("/routes/{route_id}/details", response_model=RouteResponse)
async def get_route_details(
    route_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db)
):
    """Get detailed route information including stops and orders"""
    query = select(Route).where(
        Route.id == route_id
    ).options(
        selectinload(Route.stops).selectinload(RouteStop.order)
    )
    
    result = await db.execute(query)
    route = result.scalar_one_or_none()
    
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    
    return route


@router.get("/optimization-results", response_model=List[OptimizationResponse])
async def get_optimization_results(
    scenario_id: Optional[uuid.UUID] = Query(None, description="Filter by scenario"),
    city_id: Optional[int] = Query(None, description="Filter by city"),
    optimization_type: str = Query("routing", description="Type of optimization"),
    limit: int = Query(10, description="Maximum number of results"),
    db: AsyncSession = Depends(get_async_db),
):
    query = select(OptimizationResult).where(OptimizationResult.optimization_type == optimization_type)
    if scenario_id:
        query = query.where(OptimizationResult.scenario_id == scenario_id)
    if city_id:
        query = query.where(OptimizationResult.city_id == city_id)
    query = query.order_by(OptimizationResult.created_at.desc()).limit(limit)

    result = await db.execute(query)
    rows = result.scalars().all()

    # map metrics -> kpis and surface runtime_ms
    out = []
    for r in rows:
        item = OptimizationResponse.model_validate(r).model_dump()
        m = item.get("metrics") or {}
        item["kpis"] = m
        item["runtime_ms"] = m.get("runtime_ms")
        out.append(item)
    return out


@router.get("/optimization-results/{optimization_id}", response_model=OptimizationResponse)
async def get_optimization_result(
    optimization_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db)
):
    """Get specific optimization result"""
    query = select(OptimizationResult).where(
        OptimizationResult.id == optimization_id
    )
    
    result = await db.execute(query)
    optimization_result = result.scalar_one_or_none()
    
    if not optimization_result:
        raise HTTPException(status_code=404, detail="Optimization result not found")
    
    return optimization_result


@router.post("/simulate-daily")
async def simulate_daily_operations(
    scenario_id: uuid.UUID,
    city_id: int,
    start_date: date,
    end_date: date,
    vehicle_driver_ids: Optional[List[uuid.UUID]] = None,
    # forward the same constraints you added to /optimize
    service_time: int = Query(300, ge=60, le=1800, description="Service time per stop (seconds)"),
    max_distance: Optional[float] = Query(None, description="Max route distance (meters)"),
    max_duration: Optional[float] = Query(None, description="Max route duration (seconds)"),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Simulate daily operations for a date range (propagates constraints to optimizer).

    - Accepts the same constraints as /optimize
    - Runs day-by-day; failures for a single day are captured, others continue
    - Returns a per-day list plus a summary
    """
    # Basic validation
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="End date must be after start date")

    total_days = (end_date - start_date).days + 1
    if total_days > 30:
        raise HTTPException(status_code=400, detail="Date range cannot exceed 30 days")

    logger.info(
        "Simulate daily: scenario=%s city=%s start=%s end=%s days=%s service_time=%s max_distance=%s max_duration=%s vehicles=%s",
        scenario_id, city_id, start_date, end_date, total_days, service_time, max_distance, max_duration,
        (len(vehicle_driver_ids) if vehicle_driver_ids else 0),
    )

    results: list[dict] = []
    failures: list[dict] = []

    current_date = start_date
    while current_date <= end_date:
        try:
            dt = datetime.combine(current_date, datetime.min.time())

            result = await run_daily_optimization(
                scenario_id=scenario_id,
                city_id=city_id,
                date=dt,
                vehicle_driver_ids=vehicle_driver_ids,
                service_time=service_time,
                max_distance=max_distance,
                max_duration=max_duration,
            )

            # Normalize a compact day payload
            metrics = getattr(result, "metrics", None) or {}
            day_payload = {
                "date": current_date.isoformat(),
                "optimization_id": result.id,
                "status": getattr(result, "status", "completed"),
                "total_distance_m": getattr(result, "total_distance", None),
                "total_time_s": getattr(result, "total_time", None),
                "total_cost": getattr(result, "total_cost", None),
                "kpis": metrics,                  # keep full metrics for the UI
                "runtime_ms": metrics.get("runtime_ms") if isinstance(metrics, dict) else None,
            }
            results.append(day_payload)

        except Exception as e:
            # Log full traceback on server side; return a clean error item for the client
            logger.exception("simulate-daily failed for %s", current_date.isoformat())
            err_item = {
                "date": current_date.isoformat(),
                "optimization_id": None,
                "status": "failed",
                "error": str(e),
            }
            results.append(err_item)
            failures.append(err_item)

        current_date = current_date + timedelta(days=1)

    summary = {
        "scenario_id": scenario_id,
        "city_id": city_id,
        "date_range": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "total_days": len(results),
        "successful_optimizations": len([r for r in results if r.get("status") != "failed"]),
        "failed_days": len(failures),
    }

    # Helpful aggregate hints (safe if numbers are None)
    try:
        agg_distance = sum((r.get("total_distance_m") or 0) for r in results if r.get("status") != "failed")
        agg_time = sum((r.get("total_time_s") or 0) for r in results if r.get("status") != "failed")
        agg_cost = sum((r.get("total_cost") or 0) for r in results if r.get("status") != "failed")
        summary.update({
            "aggregate_distance_m": agg_distance,
            "aggregate_time_s": agg_time,
            "aggregate_cost": agg_cost,
        })
    except Exception:
        # Never fail the endpoint on summary math
        pass

    return {
        **summary,
        "results": results,
        # include errors separately for UI convenience
        "errors": failures,
    }



@router.get("/analytics/daily-summary")
async def get_daily_analytics(
    city_id: int,
    date: date,
    db: AsyncSession = Depends(get_async_db)
):
    """Get daily analytics summary"""
    vrp_service = VehicleRoutingService(db)
    
    # Convert date to datetime
    datetime_obj = datetime.combine(date, datetime.min.time())
    
    # Get orders for the day
    orders = await vrp_service.get_daily_orders(city_id, datetime_obj)
    
    # Get optimization results for this day
    query = select(OptimizationResult).where(
        and_(
            OptimizationResult.city_id == city_id,
            OptimizationResult.optimization_type == "routing",
            OptimizationResult.created_at >= datetime_obj,
            OptimizationResult.created_at < datetime_obj.replace(hour=23, minute=59, second=59)
        )
    ).order_by(OptimizationResult.created_at.desc())
    
    result = await db.execute(query)
    optimization_results = result.scalars().all()
    
    # Calculate analytics
    total_orders = len(orders)
    total_weight = sum(order.weight or 0 for order in orders)
    total_volume = sum(order.volume or 0 for order in orders)
    
    optimization_summary = None
    if optimization_results:
        latest_optimization = optimization_results[0]
        optimization_summary = {
            "id": latest_optimization.id,
            "total_distance_km": (latest_optimization.total_distance or 0) / 1000,
            "total_duration_hours": (latest_optimization.total_time or 0) / 3600,
            "total_cost": latest_optimization.total_cost,
            "metrics": latest_optimization.metrics,
            "status": latest_optimization.status
        }
    
    return {
        "date": date.isoformat(),
        "city_id": city_id,
        "orders_summary": {
            "total_orders": total_orders,
            "total_weight_kg": total_weight,
            "total_volume_m3": total_volume,
            "average_weight": total_weight / max(total_orders, 1),
            "average_volume": total_volume / max(total_orders, 1)
        },
        "optimization_summary": optimization_summary,
        "total_optimizations_today": len(optimization_results)
    }

@router.get("/jobs/{job_id}", response_model=OptimizeJobStatusResponse)
async def get_optimize_job_status(job_id: str):
    
    async with _lock():
        job = _JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    # For COMPLETED, we include the normalized OptimizationResponse in job["result"]
    return OptimizeJobStatusResponse(**job)