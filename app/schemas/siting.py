"""
Pydantic schemas for Depot Siting API
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field


class DepotLocation(BaseModel):
    """Depot location schema"""
    id: int = Field(..., description="Client-side depot identifier (e.g., cluster index)")
    lat: float = Field(..., ge=-90, le=90, description="Latitude")
    lon: float = Field(..., ge=-180, le=180, description="Longitude")
    capacity: Optional[float] = Field(None, description="Depot capacity")


class OrderCluster(BaseModel):
    """Order cluster schema"""
    cluster_id: int = Field(..., description="Cluster identifier")
    center_lat: float = Field(..., description="Cluster center latitude")
    center_lon: float = Field(..., description="Cluster center longitude")
    order_count: int = Field(..., description="Number of orders in cluster")
    order_ids: List[UUID] = Field(..., description="Order IDs in this cluster")
    avg_distance_to_center: float = Field(..., description="Average distance to cluster center (km)")


class SitingAnalysisRequest(BaseModel):
    """Request schema for depot siting analysis"""
    num_depots: int = Field(..., ge=1, le=20, description="Number of depots to optimize for")
    max_iterations: int = Field(100, ge=10, le=1000, description="Maximum k-means iterations")
    algorithm: str = Field("kmeans", description="Clustering algorithm to use")
    cost_per_km: float = Field(0.5, gt=0, description="Cost per kilometer (fuel + vehicle cost)")
    time_per_km: float = Field(1.5, gt=0, description="Time per kilometer in minutes")
    depot_fixed_cost: float = Field(10000, gt=0, description="Fixed cost per depot per year")


class SitingAnalysisResult(BaseModel):
    """
    Result schema for depot siting analysis.

    Note:
    - `scenario_id` is optional so stateless analyses (that don't persist to DB)
      don't have to fabricate a UUID. When saving to a scenario, set this to that
      scenario's ID.
    """
    scenario_id: Optional[UUID] = Field(
        None,
        description="Scenario identifier if the result is associated with a saved scenario"
    )
    num_depots: int = Field(..., description="Number of depots analyzed")
    depots: List[DepotLocation] = Field(..., description="Optimized depot locations")
    clusters: List[OrderCluster] = Field(..., description="Order clusters")
    analysis_metrics: Dict[str, float] = Field(..., description="Analysis metrics")
    total_cost: float = Field(..., description="Total estimated annual cost")
    total_distance: float = Field(..., description="Total delivery distance (km)")
    avg_delivery_distance: float = Field(..., description="Average delivery distance per order (km)")
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SitingScenarioCreate(BaseModel):
    """Schema for creating a siting scenario"""
    name: str = Field(..., min_length=1, max_length=255, description="Scenario name")
    description: Optional[str] = Field(None, description="Scenario description")
    analysis_params: SitingAnalysisRequest = Field(..., description="Analysis parameters")


class SitingScenarioResponse(BaseModel):
    """Schema for siting scenario response"""
    id: UUID = Field(..., description="Scenario ID")
    name: str = Field(..., description="Scenario name")
    description: Optional[str] = Field(None, description="Scenario description")
    params: Dict[str, Any] = Field(..., description="Scenario parameters")
    results: Optional[SitingAnalysisResult] = Field(None, description="Analysis results if available")
    created_at: datetime = Field(..., description="Creation timestamp")

    class Config:
        from_attributes = True


class SitingComparisonRequest(BaseModel):
    """Request schema for comparing multiple scenarios"""
    scenario_ids: List[UUID] = Field(..., min_length=2, max_length=10, description="Scenario IDs to compare")


class SitingComparisonResult(BaseModel):
    """Result schema for scenario comparison"""
    scenarios: List[SitingScenarioResponse] = Field(..., description="Compared scenarios")
    comparison_metrics: Dict[str, List[float]] = Field(..., description="Metrics comparison")
    best_scenario_id: UUID = Field(..., description="ID of the best performing scenario")
    improvement_percentage: float = Field(..., description="Percentage improvement of best vs worst")


class DepotCoverageAnalysis(BaseModel):
    """Schema for depot coverage analysis"""
    depot_id: int = Field(..., description="Depot identifier (matches DepotLocation.id)")
    lat: float = Field(..., description="Depot latitude")
    lon: float = Field(..., description="Depot longitude")
    coverage_radius_km: float = Field(..., description="Effective coverage radius")
    orders_covered: int = Field(..., description="Number of orders covered")
    avg_distance_to_orders: float = Field(..., description="Average distance to covered orders")
    max_distance_to_orders: float = Field(..., description="Maximum distance to covered orders")
