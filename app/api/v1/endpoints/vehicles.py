"""
Vehicles API endpoints
"""
from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def list_vehicles():
    """List all vehicles"""
    return {"message": "Vehicles endpoint - coming soon"}


@router.post("/")
async def create_vehicle():
    """Create a new vehicle"""
    return {"message": "Create vehicle - coming soon"}


@router.get("/{vehicle_driver_id}")
async def get_vehicle(vehicle_driver_id: str):
    """Get a specific vehicle"""
    return {"message": f"Get vehicle {vehicle_driver_id} - coming soon"}
