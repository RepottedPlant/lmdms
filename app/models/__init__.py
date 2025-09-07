"""Database models"""

# Import all models to ensure they're registered with SQLAlchemy
from app.models.base import Base
from app.models.core import VehicleDriver, DepotVehicleRecommendation, Order, Telemetry, POD, Notification
from app.models.siting import SitingScenario, Depot
from app.models.routing import Route, RouteStop, OptimizationResult
from app.models.city import City

# Backward compatibility aliases
Driver = VehicleDriver  # For any code still using Driver
Vehicle = VehicleDriver  # For any code still using Vehicle

__all__ = [
    "Base",
    "VehicleDriver", "DepotVehicleRecommendation", "Order", "Telemetry", "POD", "Notification",
    "Driver", "Vehicle",  # Backward compatibility
    "SitingScenario", "Depot",
    "Route", "RouteStop", "OptimizationResult",
    "City"
]
