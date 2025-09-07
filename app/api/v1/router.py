"""
API v1 main router
"""
from fastapi import APIRouter, FastAPI
from contextlib import asynccontextmanager
import asyncio

from app.api.v1.endpoints import orders, siting, cities, vehicle_drivers, routing

api_router = APIRouter()


# ---- async job registry (in-memory) ----
_JOBS: dict[str, dict] = {}
_JOBS_LOCK: asyncio.Lock | None = None  # set on startup

# Include endpoint routers
api_router.include_router(orders.router, prefix="/orders", tags=["orders"])
api_router.include_router(vehicle_drivers.router, prefix="/vehicle-drivers", tags=["vehicle-drivers"])
api_router.include_router(siting.router, prefix="/depot", tags=["depot siting"])
api_router.include_router(cities.router, prefix="/cities", tags=["cities"])
api_router.include_router(routing.router, prefix="/routing", tags=["vehicle routing"])  # Add routing endpoints

# Basic info endpoint
@api_router.get("/")
async def api_info():
    """API information"""
    return {
        "message": "Delivery Optimization API v1",
        "version": "0.1.0",
        "endpoints": [
            "/orders - Order management",
            "/vehicle-drivers - Unified Vehicle-Driver management", 
            "/depot - Depot location optimization with vehicle recommendations",
            "/cities - City management",
            "/routing - Vehicle routing optimization"
        ]
    }
