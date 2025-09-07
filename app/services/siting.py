"""
Depot Siting Service
Implements k-means clustering and optimization algorithms for depot location optimization
"""
import logging
import numpy as np
from datetime import datetime
from uuid import UUID, uuid4
from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, text
from sklearn.cluster import KMeans
from geopy.distance import geodesic
from geoalchemy2.elements import WKTElement
from sqlalchemy import select, delete

from app.models.core import Order
from app.models.siting import (
    SitingScenario, Depot
)
from app.schemas.siting import (
    SitingAnalysisRequest, 
    SitingAnalysisResult, 
    DepotLocation, 
    OrderCluster,
    DepotCoverageAnalysis,
    SitingScenarioCreate,
    SitingScenarioResponse
)

logger = logging.getLogger(__name__)


class DepotSitingService:
    """Service for depot location optimization using clustering algorithms"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    def get_order_coordinates(self) -> List[Tuple[float, float, UUID]]:
        """
        Fetch all order coordinates from database
        Returns list of (lat, lon, order_id) tuples
        """
        try:
            # Query all orders with coordinates
            query = select(Order.id, Order.lat, Order.lon).where(
                Order.lat.isnot(None),
                Order.lon.isnot(None)
            )
            result = self.db.execute(query)
            orders = result.fetchall()
            
            # Convert to list of coordinate tuples
            coordinates = [
                (float(order.lat), float(order.lon), order.id)
                for order in orders
            ]
            
            logger.info(f"Retrieved {len(coordinates)} orders with valid coordinates")
            return coordinates
            
        except Exception as e:
            logger.error(f"Error fetching order coordinates: {e}")
            raise
    
    def calculate_distance_matrix(self, coordinates: List[Tuple[float, float, UUID]]) -> np.ndarray:
        """
        Calculate geographic distance matrix between all order locations
        Returns matrix where entry [i,j] is distance between order i and j in km
        """
        try:
            n = len(coordinates)
            distance_matrix = np.zeros((n, n))
            
            for i in range(n):
                for j in range(i + 1, n):
                    # Calculate geodesic distance
                    coord_i = (coordinates[i][0], coordinates[i][1])  # (lat, lon)
                    coord_j = (coordinates[j][0], coordinates[j][1])
                    
                    distance_km = geodesic(coord_i, coord_j).kilometers
                    distance_matrix[i, j] = distance_km
                    distance_matrix[j, i] = distance_km  # Symmetric matrix
            
            logger.info(f"Calculated distance matrix for {n} orders")
            return distance_matrix
            
        except Exception as e:
            logger.error(f"Error calculating distance matrix: {e}")
            raise
    
    def perform_kmeans_clustering(
        self, 
        coordinates: List[Tuple[float, float, UUID]], 
        num_depots: int,
        max_iterations: int = 100
    ) -> Tuple[List[DepotLocation], List[OrderCluster], KMeans]:
        """
        Perform k-means clustering on order coordinates
        Returns depot locations, order clusters, and fitted k-means model
        """
        try:
            # Prepare coordinate data for clustering
            coord_array = np.array([[coord[0], coord[1]] for coord in coordinates])
            
            # Perform k-means clustering
            kmeans = KMeans(
                n_clusters=num_depots,
                max_iter=max_iterations,
                random_state=42,
                n_init=10
            )
            cluster_labels = kmeans.fit_predict(coord_array)
            
            # Create depot locations from cluster centers
            depots = []
            for i, center in enumerate(kmeans.cluster_centers_):
                depot = DepotLocation(
                    id=i,
                    lat=float(center[0]),
                    lon=float(center[1]),
                    capacity=None  # Will be calculated based on assigned orders
                )
                depots.append(depot)
            
            # Create order clusters
            clusters = []
            for cluster_id in range(num_depots):
                # Find orders in this cluster
                cluster_mask = cluster_labels == cluster_id
                cluster_orders = [coordinates[i] for i in range(len(coordinates)) if cluster_mask[i]]
                
                if not cluster_orders:
                    continue
                
                # Calculate cluster metrics
                center_coord = (depots[cluster_id].lat, depots[cluster_id].lon)
                distances = [
                    geodesic(center_coord, (order[0], order[1])).kilometers
                    for order in cluster_orders
                ]
                
                cluster = OrderCluster(
                    cluster_id=cluster_id,
                    center_lat=depots[cluster_id].lat,
                    center_lon=depots[cluster_id].lon,
                    order_count=len(cluster_orders),
                    order_ids=[order[2] for order in cluster_orders],
                    avg_distance_to_center=float(np.mean(distances))
                )
                clusters.append(cluster)
            
            logger.info(f"K-means clustering completed: {num_depots} depots, {len(clusters)} clusters")
            return depots, clusters, kmeans
            
        except Exception as e:
            logger.error(f"Error in k-means clustering: {e}")
            raise
    
    def calculate_cost_metrics(
        self, 
        depots: List[DepotLocation], 
        clusters: List[OrderCluster],
        cost_per_km: float,
        depot_fixed_cost: float
    ) -> Dict[str, float]:
        """
        Calculate cost and optimization metrics for the depot configuration
        """
        try:
            # Calculate total delivery distance
            total_distance = sum(
                cluster.avg_distance_to_center * 2 * cluster.order_count  # Round trip
                for cluster in clusters
            )
            
            # Calculate costs
            delivery_cost = total_distance * cost_per_km
            fixed_cost = len(depots) * depot_fixed_cost
            total_cost = delivery_cost + fixed_cost
            
            # Calculate metrics
            total_orders = sum(cluster.order_count for cluster in clusters)
            avg_delivery_distance = total_distance / total_orders if total_orders > 0 else 0
            
            metrics = {
                "total_distance_km": float(total_distance),
                "delivery_cost": float(delivery_cost),
                "fixed_depot_cost": float(fixed_cost),
                "total_annual_cost": float(total_cost),
                "avg_delivery_distance_km": float(avg_delivery_distance),
                "total_orders": float(total_orders),
                "cost_per_order": float(total_cost / total_orders) if total_orders > 0 else 0,
                "depot_utilization": float(total_orders / len(depots)) if len(depots) > 0 else 0
            }
            
            logger.info(f"Cost analysis completed: ${total_cost:,.2f} total annual cost")
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculating cost metrics: {e}")
            raise

    def analyze_depot_siting(
        self,
        request: SitingAnalysisRequest,
        scenario_id: Optional[UUID] = None,
    ) -> Tuple[SitingAnalysisResult, Optional[KMeans]]:
        """
        Main analysis method that orchestrates the depot siting optimization
        Returns analysis result and the fitted k-means model
        """
        try:
            logger.info(f"Starting depot siting analysis for {request.num_depots} depots")
            
            # Step 1: Get order coordinates
            coordinates = self.get_order_coordinates()
            if len(coordinates) < request.num_depots:
                raise ValueError(f"Not enough orders ({len(coordinates)}) for {request.num_depots} depots")
            
            # Step 2: Perform clustering
            depots, clusters, kmeans_model = self.perform_kmeans_clustering(
                coordinates, 
                request.num_depots,
                request.max_iterations
            )
            
            # Step 3: Calculate costs and metrics
            metrics = self.calculate_cost_metrics(
                depots, 
                clusters,
                request.cost_per_km,
                request.depot_fixed_cost
            )
            
            # Step 4: Create analysis result
            result = SitingAnalysisResult(
                scenario_id=scenario_id or uuid4(),
                num_depots=request.num_depots,
                depots=depots,
                clusters=clusters,
                analysis_metrics=metrics,
                total_cost=metrics["total_annual_cost"],
                total_distance=metrics["total_distance_km"],
                avg_delivery_distance=metrics["avg_delivery_distance_km"]
            )
            
            logger.info(f"Depot siting analysis completed successfully")
            return result, kmeans_model
            
        except Exception as e:
            logger.error(f"Error in depot siting analysis: {e}")
            raise
    
    def analyze_depot_coverage(self, depots: List[DepotLocation]) -> List[DepotCoverageAnalysis]:
        """
        Analyze coverage and efficiency metrics for each depot
        """
        try:
            coordinates = self.get_order_coordinates()
            coverage_analyses = []
            
            for depot in depots:
                depot_coord = (depot.lat, depot.lon)
                
                # Calculate distances to all orders
                distances = [
                    geodesic(depot_coord, (coord[0], coord[1])).kilometers
                    for coord in coordinates
                ]
                
                # Find orders within reasonable coverage (e.g., closest 1/n of orders)
                n_orders_per_depot = len(coordinates) // len(depots)
                sorted_distances = sorted(distances)
                coverage_radius = sorted_distances[min(n_orders_per_depot, len(sorted_distances) - 1)]
                
                # Count covered orders
                covered_orders = sum(1 for d in distances if d <= coverage_radius)
                avg_distance = np.mean([d for d in distances if d <= coverage_radius]) if covered_orders > 0 else 0
                max_distance = max([d for d in distances if d <= coverage_radius]) if covered_orders > 0 else 0
                
                coverage = DepotCoverageAnalysis(
                    depot_id=depot.id,
                    lat=depot.lat,
                    lon=depot.lon,
                    coverage_radius_km=float(coverage_radius),
                    orders_covered=covered_orders,
                    avg_distance_to_orders=float(avg_distance),
                    max_distance_to_orders=float(max_distance)
                )
                coverage_analyses.append(coverage)
            
            logger.info(f"Coverage analysis completed for {len(depots)} depots")
            return coverage_analyses
            
        except Exception as e:
            logger.error(f"Error in coverage analysis: {e}")
            raise

    def create_scenario(self, scenario_data: SitingScenarioCreate) -> SitingScenario:
        """
        Create a new siting scenario in the database
        """
        try:
            scenario = SitingScenario(
                name=scenario_data.name,
                params=scenario_data.analysis_params.model_dump()
            )
            
            self.db.add(scenario)
            self.db.commit()
            self.db.refresh(scenario)
            
            logger.info(f"Created siting scenario: {scenario.id}")
            return scenario
            
        except Exception as e:
            logger.error(f"Error creating scenario: {e}")
            self.db.rollback()
            raise

    def save_analysis_result_simple(
        self, 
        scenario_id: UUID, 
        analysis_result: SitingAnalysisResult,
        kmeans_model: Optional[KMeans] = None
    ) -> List[Depot]:
        """
        Persist depots for the scenario by REPLACING existing rows.
        """
        try:
            # NEW: replace behavior
            self.db.execute(delete(Depot).where(Depot.scenario_id == scenario_id))
            self.db.flush()

            for depot in analysis_result.depots:
                geom = WKTElement(f'POINT({depot.lon} {depot.lat})', srid=4326)
                self.db.add(Depot(
                    scenario_id=scenario_id,
                    geom=geom,
                    label=f"Depot {depot.id}",   # or f"Depot {depot.id + 1}"
                    capacity=depot.capacity
                ))

            self.db.commit()

            rows = self.db.execute(
                select(Depot)
                .where(Depot.scenario_id == scenario_id)
                .order_by(Depot.label)
            ).scalars().all()
            return list(rows)

        except Exception:
            self.db.rollback()
            raise

    def get_scenario(self, scenario_id: UUID) -> Optional[SitingScenario]:
        """
        Retrieve a siting scenario by ID
        """
        try:
            query = select(SitingScenario).where(SitingScenario.id == scenario_id)
            result = self.db.execute(query)
            scenario = result.scalar_one_or_none()
            
            if scenario:
                logger.info(f"Retrieved scenario: {scenario_id}")
            
            return scenario
            
        except Exception as e:
            logger.error(f"Error retrieving scenario {scenario_id}: {e}")
            raise

    def get_scenario_result(self, scenario_id: UUID):
        """Deprecated: result entity removed; use get_scenario_depots() instead."""
        return None

    def get_scenario_depots(self, scenario_id: UUID) -> List[Depot]:
        """Return all depots attached to a scenario (no result indirection)."""
        try:
            result = self.db.execute(
                select(Depot).where(Depot.scenario_id == scenario_id).order_by(Depot.label)
            )
            depots = result.scalars().all()
            logger.info(f"Retrieved {len(depots)} depots for scenario: {scenario_id}")
            return list(depots)
        except Exception as e:
            logger.error(f"Error retrieving depots for scenario {scenario_id}: {e}")
            raise

    def list_scenarios(self, limit: int = 100) -> List[SitingScenario]:
        """
        List all siting scenarios
        """
        try:
            query = (
                select(SitingScenario)
                .order_by(SitingScenario.created_at.desc())
                .limit(limit)
            )
            result = self.db.execute(query)
            scenarios = result.scalars().all()
            
            logger.info(f"Retrieved {len(scenarios)} scenarios")
            return list(scenarios)
            
        except Exception as e:
            logger.error(f"Error listing scenarios: {e}")
            raise

    def analyze_and_save(self, scenario_data: SitingScenarioCreate) -> Tuple[SitingScenario, List[Depot]]:
        """
        Complete workflow: create scenario, run analysis, and save results
        Uses simplified save method for better performance
        """
        try:
            # Create the scenario
            scenario = self.create_scenario(scenario_data)
            
            # Run the analysis
            analysis_result, kmeans_model = self.analyze_depot_siting(scenario_data.analysis_params, scenario.id)

            # Save depots directly to the scenario
            saved_depots = self.save_analysis_result_simple(
                scenario.id, 
                analysis_result,
                kmeans_model
            )
            
            logger.info(f"Complete analysis and save workflow completed for scenario: {scenario.id}")
            return scenario, saved_depots

        except Exception as e:
            logger.error(f"Error in analyze_and_save workflow: {e}")
            raise
