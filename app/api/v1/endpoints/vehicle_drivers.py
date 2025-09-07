"""
VehicleDriver API endpoints - Unified vehicle and driver management
"""
from uuid import UUID, uuid4
from datetime import datetime, time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update, delete, text, func, cast
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from math import pi
from geoalchemy2 import Geometry

from app.db.database import get_async_db
from app.models.core import VehicleDriver
from app.models.siting import Depot
from app.services.vehicle_recommendations import VehicleRecommendationService
from app.services.enhanced_vehicle_strategy import (
    EnhancedVehicleRecommendationStrategy,
    OrderProfile,
    ServiceArea,
    VehicleSpec,
)

router = APIRouter()

# Pydantic models for request/response
class VehicleDriverCreate(BaseModel):
    """Model for creating a new vehicle-driver"""
    vehicle_name: str = Field(..., description="Name/identifier for the vehicle")
    license_plate: Optional[str] = Field(None, description="Vehicle license plate")
    vehicle_type: str = Field("van", description="Type of vehicle (van, truck, motorcycle)")
    capacity_weight: float = Field(..., description="Maximum weight capacity in kg")
    capacity_volume: Optional[float] = Field(None, description="Maximum volume capacity in m³")
    
    driver_name: str = Field(..., description="Driver's full name")
    driver_phone: str = Field(..., description="Driver's phone number")
    driver_email: Optional[str] = Field(None, description="Driver's email address")
    license_number: Optional[str] = Field(None, description="Driver's license number")
    
    shift_start: time = Field(time(8, 0), description="Shift start time")
    shift_end:   time = Field(time(18, 0), description="Shift end time")
    hourly_rate: Optional[float] = Field(15.0, description="Driver's hourly rate")
    fuel_cost_per_km: Optional[float] = Field(0.12, description="Fuel cost per kilometer")
    is_active: bool = Field(True, description="Whether the vehicle-driver is active")

class VehicleDriverUpdate(BaseModel):
    """Model for updating a vehicle-driver"""
    vehicle_name: Optional[str] = None
    license_plate: Optional[str] = None
    vehicle_type: Optional[str] = None
    capacity_weight: Optional[float] = None
    capacity_volume: Optional[float] = None
    
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None
    driver_email: Optional[str] = None
    license_number: Optional[str] = None
    
    shift_start: Optional[time] = None
    shift_end:   Optional[time] = None
    hourly_rate: Optional[float] = None
    fuel_cost_per_km: Optional[float] = None
    is_active: Optional[bool] = None

class VehicleDriverResponse(BaseModel):
    """Model for vehicle-driver response"""
    id: UUID
    vehicle_name: str
    license_plate: Optional[str]
    vehicle_type: str
    capacity_weight: float
    capacity_volume: Optional[float]
    driver_name: str
    driver_phone: str
    is_active: bool
    
    class Config:
        from_attributes = True


@router.get("/", response_model=List[VehicleDriverResponse])
async def list_vehicle_drivers(
    active_only: bool = Query(True),
    vehicle_type: Optional[str] = Query(None),
    scenario_id: Optional[UUID] = Query(None, description="Filter by scenario"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_async_db),
):
    query = select(VehicleDriver)
    if active_only:
        query = query.where(VehicleDriver.is_active == True)
    if vehicle_type:
        query = query.where(VehicleDriver.vehicle_type == vehicle_type)
    if scenario_id:
        query = query.where(VehicleDriver.scenario_id == scenario_id)

    query = query.order_by(VehicleDriver.vehicle_name).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()

@router.post("/", response_model=VehicleDriverResponse)
async def create_vehicle_driver(
    vehicle_driver_data: VehicleDriverCreate,
    db: AsyncSession = Depends(get_async_db)
):
    """Create a new vehicle-driver"""
    # Check if license plate already exists (if provided)
    if vehicle_driver_data.license_plate:
        existing_query = select(VehicleDriver).where(
            VehicleDriver.license_plate == vehicle_driver_data.license_plate
        )
        existing_result = await db.execute(existing_query)
        if existing_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400, 
                detail=f"License plate {vehicle_driver_data.license_plate} already exists"
            )
    
    # Create new vehicle-driver
    vehicle_driver = VehicleDriver(**vehicle_driver_data.dict())
    db.add(vehicle_driver)
    await db.commit()
    await db.refresh(vehicle_driver)
    
    return vehicle_driver


@router.get("/{vehicle_driver_id}", response_model=VehicleDriverResponse)
async def get_vehicle_driver(
    vehicle_driver_id: UUID,
    db: AsyncSession = Depends(get_async_db)
):
    """Get a specific vehicle-driver by ID"""
    query = select(VehicleDriver).where(VehicleDriver.id == vehicle_driver_id)
    result = await db.execute(query)
    vehicle_driver = result.scalar_one_or_none()
    
    if not vehicle_driver:
        raise HTTPException(status_code=404, detail="Vehicle-driver not found")
    
    return vehicle_driver


@router.put("/{vehicle_driver_id}", response_model=VehicleDriverResponse)
async def update_vehicle_driver(
    vehicle_driver_id: UUID,
    vehicle_driver_data: VehicleDriverUpdate,
    db: AsyncSession = Depends(get_async_db)
):
    """Update a vehicle-driver"""
    # Check if vehicle-driver exists
    query = select(VehicleDriver).where(VehicleDriver.id == vehicle_driver_id)
    result = await db.execute(query)
    vehicle_driver = result.scalar_one_or_none()
    
    if not vehicle_driver:
        raise HTTPException(status_code=404, detail="Vehicle-driver not found")
    
    # Check license plate uniqueness if updating
    if vehicle_driver_data.license_plate and vehicle_driver_data.license_plate != vehicle_driver.license_plate:
        existing_query = select(VehicleDriver).where(
            VehicleDriver.license_plate == vehicle_driver_data.license_plate,
            VehicleDriver.id != vehicle_driver_id
        )
        existing_result = await db.execute(existing_query)
        if existing_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400, 
                detail=f"License plate {vehicle_driver_data.license_plate} already exists"
            )
    
    # Update fields
    update_data = vehicle_driver_data.dict(exclude_unset=True)
    if update_data:
        update_data['updated_at'] = datetime.utcnow()
        
        await db.execute(
            update(VehicleDriver)
            .where(VehicleDriver.id == vehicle_driver_id)
            .values(**update_data)
        )
        await db.commit()
        await db.refresh(vehicle_driver)
    
    return vehicle_driver


@router.delete("/{vehicle_driver_id}")
async def delete_vehicle_driver(
    vehicle_driver_id: UUID,
    soft_delete: bool = Query(True, description="Soft delete (deactivate) instead of hard delete"),
    db: AsyncSession = Depends(get_async_db)
):
    """Delete or deactivate a vehicle-driver"""
    # Check if vehicle-driver exists
    query = select(VehicleDriver).where(VehicleDriver.id == vehicle_driver_id)
    result = await db.execute(query)
    vehicle_driver = result.scalar_one_or_none()
    
    if not vehicle_driver:
        raise HTTPException(status_code=404, detail="Vehicle-driver not found")
    
    if soft_delete:
        # Soft delete - just deactivate
        await db.execute(
            update(VehicleDriver)
            .where(VehicleDriver.id == vehicle_driver_id)
            .values(is_active=False, updated_at=datetime.utcnow())
        )
        await db.commit()
        return {"message": "Vehicle-driver deactivated successfully"}
    else:
        # Hard delete
        await db.execute(
            delete(VehicleDriver).where(VehicleDriver.id == vehicle_driver_id)
        )
        await db.commit()
        return {"message": "Vehicle-driver deleted successfully"}


@router.get("/types/summary")
async def get_vehicle_types_summary(
    active_only: bool = Query(True, description="Count only active vehicle-drivers"),
    db: AsyncSession = Depends(get_async_db)
):
    """Get summary of vehicle types and counts"""
    query = select(VehicleDriver.vehicle_type, VehicleDriver.id)
    
    if active_only:
        query = query.where(VehicleDriver.is_active == True)
    
    result = await db.execute(query)
    vehicle_drivers = result.all()
    
    # Count by type
    type_counts = {}
    total_capacity_weight = {}
    total_capacity_volume = {}
    
    for vd in vehicle_drivers:
        vehicle_type = vd.vehicle_type
        if vehicle_type not in type_counts:
            type_counts[vehicle_type] = 0
            total_capacity_weight[vehicle_type] = 0
            total_capacity_volume[vehicle_type] = 0
        
        type_counts[vehicle_type] += 1
    
    # Get capacity details
    for vehicle_type in type_counts.keys():
        capacity_query = select(VehicleDriver.capacity_weight, VehicleDriver.capacity_volume).where(
            VehicleDriver.vehicle_type == vehicle_type
        )
        if active_only:
            capacity_query = capacity_query.where(VehicleDriver.is_active == True)
        
        capacity_result = await db.execute(capacity_query)
        capacities = capacity_result.all()
        
        total_capacity_weight[vehicle_type] = sum(c.capacity_weight for c in capacities)
        total_capacity_volume[vehicle_type] = sum(c.capacity_volume or 0 for c in capacities)
    
    return {
        "total_vehicle_drivers": sum(type_counts.values()),
        "by_type": [
            {
                "vehicle_type": vehicle_type,
                "count": count,
                "total_weight_capacity": total_capacity_weight[vehicle_type],
                "total_volume_capacity": total_capacity_volume[vehicle_type]
            }
            for vehicle_type, count in type_counts.items()
        ]
    }


@router.patch("/{vehicle_driver_id}/activate")
async def activate_vehicle_driver(
    vehicle_driver_id: UUID,
    db: AsyncSession = Depends(get_async_db)
):
    """Activate a vehicle-driver"""
    query = select(VehicleDriver).where(VehicleDriver.id == vehicle_driver_id)
    result = await db.execute(query)
    vehicle_driver = result.scalar_one_or_none()
    
    if not vehicle_driver:
        raise HTTPException(status_code=404, detail="Vehicle-driver not found")
    
    await db.execute(
        update(VehicleDriver)
        .where(VehicleDriver.id == vehicle_driver_id)
        .values(is_active=True, updated_at=datetime.utcnow())
    )
    await db.commit()
    
    return {"message": "Vehicle-driver activated successfully"}


@router.patch("/{vehicle_driver_id}/deactivate")
async def deactivate_vehicle_driver(
    vehicle_driver_id: UUID,
    db: AsyncSession = Depends(get_async_db)
):
    """Deactivate a vehicle-driver"""
    query = select(VehicleDriver).where(VehicleDriver.id == vehicle_driver_id)
    result = await db.execute(query)
    vehicle_driver = result.scalar_one_or_none()
    
    if not vehicle_driver:
        raise HTTPException(status_code=404, detail="Vehicle-driver not found")
    
    await db.execute(
        update(VehicleDriver)
        .where(VehicleDriver.id == vehicle_driver_id)
        .values(is_active=False, updated_at=datetime.utcnow())
    )
    await db.commit()
    
    return {"message": "Vehicle-driver deactivated successfully"}


@router.get("/recommendations/{scenario_id}")
async def get_vehicle_recommendations_enhanced(
    scenario_id: UUID,
    radius_km: float = Query(10.0, ge=0.5, le=50.0),
    analysis_days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_async_db),
):
    """
    Get vehicle recommendations for a scenario using the EnhancedVehicleRecommendationStrategy
    (time/shift constraints, route efficiency, capacity limits).
    """
    try:
        # 1) Find one depot for the scenario (or choose first)
        depot_query = (
            select(
                func.ST_Y(cast(Depot.geom, Geometry(geometry_type="POINT", srid=4326))).label("lat"),
                func.ST_X(cast(Depot.geom, Geometry(geometry_type="POINT", srid=4326))).label("lon"),
            )
            .where(Depot.scenario_id == scenario_id)
            .limit(1)
        )
        depot_row = (await db.execute(depot_query)).first()
        if not depot_row:
            raise HTTPException(status_code=404, detail="No depot found for this scenario")

        depot_lat, depot_lon = float(depot_row.lat), float(depot_row.lon)

        # 2) Build OrderProfile + ServiceArea from DB stats around the depot
        order_profile, service_area, stats = await _build_enhanced_inputs(
            db=db,
            depot_lat=depot_lat,
            depot_lon=depot_lon,
            radius_km=radius_km,
            analysis_days=analysis_days,
        )

        # 3) Run enhanced strategy
        strategy = EnhancedVehicleRecommendationStrategy()
        result = strategy.calculate_enhanced_recommendations(
            order_profile=order_profile,
            service_area=service_area,
            peak_day_planning=True,
        )

        # 4) Shape the response (keep the contract your UI expects)
        specs = strategy.vehicle_specs
        mix = result["optimal_fleet_mix"]
        comp = mix["fleet_composition"]

        def _cap_for(vt: str):
            s = specs[vt]
            return {"capacity_weight": s.weight_capacity, "capacity_volume": s.volume_capacity}

        recommendations = [
            {
                "vehicle_type": "Truck",
                "recommended_count": int(comp.get("truck", 0)),
                **_cap_for("truck"),
                "reasoning": "Handles heavy/bulky orders; good when weight/volume is limiting",
            },
            {
                "vehicle_type": "Van",
                "recommended_count": int(comp.get("van", 0)),
                **_cap_for("van"),
                "reasoning": "Balanced capacity and time; bread-and-butter deliveries",
            },
            {
                "vehicle_type": "Motorcycle",
                "recommended_count": int(comp.get("motorcycle", 0)),
                **_cap_for("motorcycle"),
                "reasoning": "Fast for small/light, short-hop deliveries",
            },
        ]

        return {
            "strategy": "enhanced",
            "scenario_id": str(scenario_id),
            "depot_coordinates": {"lat": depot_lat, "lon": depot_lon},
            "analysis_radius_km": radius_km,
            "analysis_days": analysis_days,
            "avg_daily_orders": stats["avg_daily_orders"],
            "avg_daily_weight": stats["avg_daily_weight"],
            "avg_daily_volume": stats["avg_daily_volume"],
            "peak_day_orders": stats["peak_daily_orders"],
            "total_vehicles_needed": int(mix["total_vehicles"]),
            "estimated_daily_cost": float(mix["total_daily_cost"]),
            "cost_per_delivery": float(mix["cost_per_delivery"]),
            "coverage_pct": float(mix["coverage"]),
            "constraints_considered": result["constraints_considered"],
            "recommendations": recommendations,
            "individual_vehicle_analysis": result["individual_vehicle_analysis"],
            "insights": result["key_insights"],
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting recommendations: {e}")

async def _build_enhanced_inputs(
    db: AsyncSession,
    depot_lat: float,
    depot_lon: float,
    radius_km: float,
    analysis_days: int,
):
    """
    Pulls statistics from orders around the depot to construct:
    - OrderProfile (avg orders, avg weight/volume per order, peak factor, etc.)
    - ServiceArea   (avg distance to orders, density, traffic factor, etc.)
    Returns (OrderProfile, ServiceArea, raw_stats_dict)
    """
    # Stats by day within radius and timeframe
    q = text("""
        WITH daily AS (
            SELECT
                DATE(ts) AS d,
                COUNT(*) AS n_orders,
                COALESCE(SUM(weight), COUNT(*) * 5.0)  AS w_sum,
                COALESCE(SUM(volume), COUNT(*) * 0.05) AS v_sum
            FROM orders
            WHERE ST_DWithin(
                geom,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                :radius_m
            )
            AND ts >= (CURRENT_DATE - INTERVAL '1 day' * :analysis_days)
            GROUP BY DATE(ts)
        ),
        agg AS (
            SELECT
                COALESCE(AVG(n_orders),0) AS avg_orders,
                COALESCE(MAX(n_orders),0) AS peak_orders,
                COALESCE(AVG(w_sum),0) AS avg_w_sum,
                COALESCE(AVG(v_sum),0) AS avg_v_sum,
                COALESCE(COUNT(*),0)     AS days
            FROM daily
        ),
        dist AS (
            SELECT
                COALESCE(AVG(ST_Distance(
                    geom::geography,
                    ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
                )),0) AS avg_dist_m,
                COALESCE(COUNT(*),0) AS total_orders
            FROM orders
            WHERE ST_DWithin(
                geom,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                :radius_m
            )
            AND ts >= (CURRENT_DATE - INTERVAL '1 day' * :analysis_days)
        )
        SELECT
            agg.avg_orders,
            agg.peak_orders,
            agg.avg_w_sum,
            agg.avg_v_sum,
            agg.days,
            dist.avg_dist_m,
            dist.total_orders
        FROM agg, dist
    """)

    params = {
        "lat": depot_lat,
        "lon": depot_lon,
        "radius_m": radius_km * 1000.0,
        "analysis_days": analysis_days,
    }
    row = (await db.execute(q, params)).first()

    avg_daily_orders = float(row.avg_orders or 0.0)
    peak_daily_orders = int(row.peak_orders or 0)
    # average weight/volume *per day* (over days) -> per-order values:
    avg_daily_weight = float(row.avg_w_sum or 0.0)
    avg_daily_volume = float(row.avg_v_sum or 0.0)
    avg_weight_per_order = (avg_daily_weight / avg_daily_orders) if avg_daily_orders > 0 else 5.0
    avg_volume_per_order = (avg_daily_volume / avg_daily_orders) if avg_daily_orders > 0 else 0.05

    # Peak factor (guard div-by-zero)
    peak_factor = (peak_daily_orders / avg_daily_orders) if avg_daily_orders > 0 else 1.5

    # Average distance to orders (km)
    avg_distance_km = float((row.avg_dist_m or 0.0) / 1000.0)

    # Order density: orders per km² in the circle around depot
    area_km2 = pi * (radius_km ** 2)
    total_orders = int(row.total_orders or 0)
    density = (total_orders / area_km2) if area_km2 > 0 else 0.0

    # Build objects expected by Enhanced strategy
    order_profile = OrderProfile(
        avg_daily_orders=avg_daily_orders,
        avg_weight_kg=max(0.01, avg_weight_per_order),
        avg_volume_m3=max(0.001, avg_volume_per_order),
        weight_std_dev=avg_weight_per_order * 0.25,   # simple proxy if you don’t have distribution
        volume_std_dev=avg_volume_per_order * 0.25,   # simple proxy
        peak_factor=max(1.0, peak_factor),
        time_distribution={h: (1.0/10.0) for h in range(8, 18)}  # flat 8–18 if you lack hourlies
    )

    service_area = ServiceArea(
        avg_distance_to_orders_km=max(0.1, avg_distance_km),
        order_density_per_km2=max(0.01, density),
        traffic_factor=1.0,  # tune if you track city/traffic
        urban_factor=1.0,    # tune if you distinguish urban/suburban
    )

    stats = {
        "avg_daily_orders": avg_daily_orders,
        "avg_daily_weight": avg_daily_weight,
        "avg_daily_volume": avg_daily_volume,
        "peak_daily_orders": peak_daily_orders,
        "total_orders": total_orders,
    }
    return order_profile, service_area, stats


class VehicleRecommendation(BaseModel):
    """Model for vehicle recommendation"""
    vehicle_type: str
    recommended_count: int
    capacity_weight: float
    capacity_volume: float
    reasoning: str
    scenario_id: Optional[UUID] = None


class AutoGenerateRequest(BaseModel):
    scenario_id: UUID
    recommendations: List[VehicleRecommendation]



@router.post("/auto-generate")
async def auto_generate_vehicles(
    request: AutoGenerateRequest,
    db: AsyncSession = Depends(get_async_db),
):
    """
    Auto-generate vehicles based on recommendations and attach them to a scenario.
    Uses EnhancedVehicleRecommendationStrategy specs to set hourly_rate and fuel_cost_per_km.
    """
    try:
        scenario_id = request.scenario_id
        created = 0
        to_create = []

        strategy = EnhancedVehicleRecommendationStrategy()
        specs = strategy.vehicle_specs  # keys: "motorcycle", "van", "truck"

        def pick_spec_key(raw: str) -> str:
            k = raw.lower().replace(" ", "_").replace("-", "_")
            if k in specs:
                return k
            # simple fallbacks for common variations
            if "truck" in k:
                return "truck"
            if "van" in k:
                return "van"
            if "motor" in k or "bike" in k:
                return "motorcycle"
            raise HTTPException(status_code=400, detail=f"Unknown vehicle type '{raw}'. Allowed: {', '.join(specs.keys())}")

        for rec in request.recommendations:
            spec_key = pick_spec_key(rec.vehicle_type)
            spec = specs[spec_key]
            hours = spec.max_working_hours or 8
            hourly_rate = round(spec.cost_per_day / hours, 2)
            fuel_cost = float(spec.fuel_cost_per_km)

            for i in range(rec.recommended_count):
                created += 1
                to_create.append(
                    VehicleDriver(
                        vehicle_name=f"{rec.vehicle_type} {i+1}",
                        vehicle_type=spec_key,
                        license_plate=f"{spec_key[:3].upper()}-{1000 + created:04d}",
                        capacity_weight=float(rec.capacity_weight),
                        capacity_volume=float(rec.capacity_volume),
                        driver_name=f"Driver {created}",
                        driver_phone=f"+1-555-{1000 + created:04d}",
                        hourly_rate=hourly_rate,                # <- from cost_per_day
                        fuel_cost_per_km=fuel_cost,             # <- from spec
                        shift_start=time(8, 0),
                        shift_end=time(18, 0),
                        is_active=True,
                        scenario_id=scenario_id,
                    )
                )

        if to_create:
            db.add_all(to_create)
            await db.commit()

        return {
            "message": f"Successfully created {created} vehicles",
            "created_count": created,
            "scenario_id": str(scenario_id),
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error auto-generating vehicles: {e}")