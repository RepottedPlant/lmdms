"""
Drivers API endpoints
"""
from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def list_drivers():
    """List all drivers"""
    return {"message": "Drivers endpoint - coming soon"}


@router.post("/")
async def create_driver():
    """Create a new driver"""
    return {"message": "Create driver - coming soon"}


@router.get("/{driver_id}")
async def get_driver(driver_id: str):
    """Get a specific driver"""
    return {"message": f"Get driver {driver_id} - coming soon"}
