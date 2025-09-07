"""
Fast Enhanced Depot Siting Service
Optimized version with better performance for production use
"""
import logging
import numpy as np
from uuid import UUID, uuid4
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from geopy.distance import geodesic

from app.models.core import Order
from app.schemas.siting import (
    SitingAnalysisRequest, 
    SitingAnalysisResult, 
    DepotLocation, 
    OrderCluster,
)

logger = logging.getLogger(__name__)


class FastEnhancedDepotSitingService:
    """Fast enhanced service for depot location optimization"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    def get_order_data_with_timestamps(self) -> List[Tuple[float, float, UUID, datetime]]:
        """
        Fetch order coordinates with timestamps for time-weighted analysis
        """
        try:
            query = select(Order.id, Order.lat, Order.lon, Order.ts).where(
                Order.lat.isnot(None),
                Order.lon.isnot(None),
                Order.ts.isnot(None)
            )
            result = self.db.execute(query)
            orders = result.fetchall()
            
            coordinates = [
                (float(order.lat), float(order.lon), order.id, order.ts)
                for order in orders
            ]
            
            logger.info(f"Retrieved {len(coordinates)} orders with valid coordinates and timestamps")
            return coordinates
            
        except Exception as e:
            logger.error(f"Error fetching order data: {e}")
            raise
    
    def remove_spatial_outliers_fast(self, coordinates: np.ndarray, contamination: float = 0.02) -> np.ndarray:
        """
        Fast outlier removal using simple statistical methods
        """
        try:
            if len(coordinates) < 10:
                return np.ones(len(coordinates), dtype=bool)
            
            # Use simple statistical outlier detection for speed
            lat_coords = coordinates[:, 0]
            lon_coords = coordinates[:, 1]
            
            # Calculate z-scores
            lat_mean, lat_std = np.mean(lat_coords), np.std(lat_coords)
            lon_mean, lon_std = np.mean(lon_coords), np.std(lon_coords)
            
            lat_z_scores = np.abs((lat_coords - lat_mean) / lat_std)
            lon_z_scores = np.abs((lon_coords - lon_mean) / lon_std)
            
            # Points with z-score > 3 are outliers
            outlier_threshold = 3.0
            inlier_mask = (lat_z_scores < outlier_threshold) & (lon_z_scores < outlier_threshold)
            
            # Also remove the most extreme points based on contamination rate
            if contamination > 0:
                distances_from_center = np.sqrt(lat_z_scores**2 + lon_z_scores**2)
                threshold_idx = int((1 - contamination) * len(distances_from_center))
                distance_threshold = np.partition(distances_from_center, threshold_idx)[threshold_idx]
                contamination_mask = distances_from_center <= distance_threshold
                inlier_mask = inlier_mask & contamination_mask
            
            num_removed = (~inlier_mask).sum()
            logger.info(f"Fast outlier detection removed {num_removed} points")
            
            return inlier_mask
            
        except Exception as e:
            logger.error(f"Error in fast outlier removal: {e}")
            return np.ones(len(coordinates), dtype=bool)
    
    def calculate_delivery_weights(self, timestamps: List[datetime], decay_factor: float = 0.1) -> np.ndarray:
        """
        Calculate time-based weights using exponential decay
        """
        try:
            if not timestamps:
                return np.array([])
            
            max_time = max(timestamps)
            time_diffs = np.array([(max_time - ts).days for ts in timestamps])
            weights = np.exp(-decay_factor * time_diffs)
            
            logger.info(f"Calculated time weights: mean={weights.mean():.3f}")
            return weights
            
        except Exception as e:
            logger.error(f"Error calculating delivery weights: {e}")
            return np.ones(len(timestamps))
    
    def fast_weighted_kmeans(self, coordinates: np.ndarray, weights: np.ndarray, 
                            num_depots: int, max_iterations: int = 50) -> Tuple[np.ndarray, np.ndarray]:
        """
        Fast weighted K-means clustering
        """
        try:
            # Use weighted sampling for large datasets
            if len(coordinates) > 500:
                sample_size = 500
                probabilities = weights / weights.sum()
                sample_indices = np.random.choice(len(coordinates), sample_size, replace=False, p=probabilities)
                sample_coords = coordinates[sample_indices]
                sample_weights = weights[sample_indices]
                
                logger.info(f"Using sampling: {sample_size} points for K-means")
                
                kmeans = KMeans(
                    n_clusters=num_depots, 
                    random_state=42, 
                    n_init=5,
                    max_iter=max_iterations
                )
                kmeans.fit(sample_coords, sample_weight=sample_weights)
                centers = kmeans.cluster_centers_
                
                # Assign all points to nearest centers
                distances = np.array([
                    [geodesic((coord[0], coord[1]), (center[0], center[1])).kilometers 
                     for center in centers]
                    for coord in coordinates
                ])
                labels = np.argmin(distances, axis=1)
                
            else:
                # Standard weighted K-means for smaller datasets
                kmeans = KMeans(
                    n_clusters=num_depots, 
                    random_state=42, 
                    n_init=10,
                    max_iter=max_iterations
                )
                labels = kmeans.fit_predict(coordinates, sample_weight=weights)
                centers = kmeans.cluster_centers_
            
            logger.info(f"Fast K-means completed for {num_depots} depots")
            return centers, labels
            
        except Exception as e:
            logger.error(f"Error in fast K-means: {e}")
            raise
    
    def fast_analyze_depot_siting(self, request: SitingAnalysisRequest, 
                                 use_time_weighting: bool = True,
                                 remove_outliers: bool = True,
                                 contamination: float = 0.02,
                                 scenario_id: Optional[UUID] = None) -> SitingAnalysisResult:
        """
        Fast enhanced depot siting analysis
        """
        try:
            logger.info(f"Starting fast enhanced depot siting analysis for {request.num_depots} depots")
            
            # Get order data with timestamps
            order_data = self.get_order_data_with_timestamps()
            if len(order_data) < request.num_depots:
                raise ValueError(f"Not enough orders ({len(order_data)}) for {request.num_depots} depots")
            
            # Extract coordinates and timestamps
            coordinates = np.array([(item[0], item[1]) for item in order_data])
            timestamps = [item[3] for item in order_data]
            order_ids = [item[2] for item in order_data]
            
            # Remove outliers if requested
            if remove_outliers:
                inlier_mask = self.remove_spatial_outliers_fast(coordinates, contamination)
                coordinates = coordinates[inlier_mask]
                timestamps = [timestamps[i] for i, mask in enumerate(inlier_mask) if mask]
                order_ids = [order_ids[i] for i, mask in enumerate(inlier_mask) if mask]
                logger.info(f"After outlier removal: {len(coordinates)} orders remaining")
            
            # Calculate time-based weights
            if use_time_weighting:
                weights = self.calculate_delivery_weights(timestamps)
            else:
                weights = np.ones(len(coordinates))
            
            # Perform fast weighted clustering
            depot_centers, assignments = self.fast_weighted_kmeans(
                coordinates, weights, request.num_depots, request.max_iterations
            )
            
            # Create depot locations
            depots = []
            for i, center in enumerate(depot_centers):
                depot = DepotLocation(
                    id=i,
                    lat=float(center[0]),
                    lon=float(center[1]),
                    capacity=None
                )
                depots.append(depot)
            
            # Create order clusters
            clusters = []
            for cluster_id in range(request.num_depots):
                cluster_mask = assignments == cluster_id
                cluster_indices = np.where(cluster_mask)[0]
                
                if len(cluster_indices) == 0:
                    continue
                
                cluster_coords = coordinates[cluster_mask]
                cluster_weights = weights[cluster_mask]
                
                # Calculate weighted average distance to depot
                depot_coord = (depots[cluster_id].lat, depots[cluster_id].lon)
                distances = [
                    geodesic(depot_coord, (coord[0], coord[1])).kilometers
                    for coord in cluster_coords
                ]
                
                if len(distances) > 0:
                    avg_distance = np.average(distances, weights=cluster_weights)
                else:
                    avg_distance = 0.0
                
                cluster = OrderCluster(
                    cluster_id=cluster_id,
                    center_lat=depots[cluster_id].lat,
                    center_lon=depots[cluster_id].lon,
                    order_count=len(cluster_indices),
                    order_ids=[order_ids[i] for i in cluster_indices],
                    avg_distance_to_center=float(avg_distance)
                )
                clusters.append(cluster)
            
            # Calculate cost metrics
            metrics = self.calculate_fast_cost_metrics(
                depots, clusters, request.cost_per_km, request.depot_fixed_cost, weights
            )
            
            # Create result
            result = SitingAnalysisResult(
                scenario_id=uuid4(),
                num_depots=request.num_depots,
                depots=depots,
                clusters=clusters,
                analysis_metrics=metrics,
                total_cost=metrics["total_annual_cost"],
                total_distance=metrics["total_distance_km"],
                avg_delivery_distance=metrics["avg_delivery_distance_km"]
            )
            
            logger.info(f"Fast enhanced depot siting analysis completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Error in fast enhanced depot siting analysis: {e}")
            raise
    
    def calculate_fast_cost_metrics(self, depots: List[DepotLocation], 
                                   clusters: List[OrderCluster],
                                   cost_per_km: float, depot_fixed_cost: float,
                                   weights: np.ndarray) -> Dict[str, float]:
        """
        Calculate cost metrics for fast analysis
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
            
            # Additional metrics
            depot_utilization_values = [cluster.order_count for cluster in clusters]
            avg_depot_utilization = np.mean(depot_utilization_values) if depot_utilization_values else 0
            std_depot_utilization = np.std(depot_utilization_values) if len(depot_utilization_values) > 1 else 0
            
            metrics = {
                "total_distance_km": float(total_distance),
                "delivery_cost": float(delivery_cost),
                "fixed_depot_cost": float(fixed_cost),
                "total_annual_cost": float(total_cost),
                "avg_delivery_distance_km": float(avg_delivery_distance),
                "total_orders": float(total_orders),
                "cost_per_order": float(total_cost / total_orders) if total_orders > 0 else 0,
                "depot_utilization": float(total_orders / len(depots)) if len(depots) > 0 else 0,
                "avg_depot_utilization": float(avg_depot_utilization),
                "depot_utilization_std": float(std_depot_utilization),
                "optimization_version": 1.0  # Fast enhanced version
            }
            
            logger.info(f"Fast cost analysis: ${total_cost:,.2f} total")
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculating fast cost metrics: {e}")
            raise
