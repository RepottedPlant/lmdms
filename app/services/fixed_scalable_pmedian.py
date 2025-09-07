"""
Fixed Scalable P-Median Service
Simplified version that works with existing database structure
"""
import logging
import numpy as np
from uuid import UUID, uuid4
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select
from sklearn.cluster import KMeans
from geopy.distance import geodesic
import gc

from app.models.core import Order
from app.schemas.siting import (
    SitingAnalysisRequest, 
    SitingAnalysisResult, 
    DepotLocation, 
    OrderCluster,
)

logger = logging.getLogger(__name__)


class FixedScalablePMedianService:
    """Fixed scalable P-Median optimization service"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    def get_all_order_data(self) -> List[Tuple[float, float, UUID, datetime]]:
        """
        Fetch all order data using the existing working pattern
        """
        try:
            logger.info("Fetching all order data")
            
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
            
            logger.info(f"Retrieved {len(coordinates):,} orders with valid coordinates")
            return coordinates
            
        except Exception as e:
            logger.error(f"Error fetching order data: {e}")
            raise
    
    def smart_sampling(self, coordinates: np.ndarray, timestamps: List[datetime], 
                      order_ids: List[UUID], target_size: int = 10000) -> Tuple[np.ndarray, List[datetime], List[UUID], np.ndarray]:
        """
        Smart sampling that preserves spatial and temporal distribution
        """
        try:
            if len(coordinates) <= target_size:
                return coordinates, timestamps, order_ids, np.arange(len(coordinates))
            
            logger.info(f"Smart sampling: {len(coordinates):,} -> {target_size:,}")
            
            # Calculate time weights for sampling
            max_time = max(timestamps)
            time_weights = np.array([
                np.exp(-0.1 * (max_time - ts).days) for ts in timestamps
            ])
            time_weights = time_weights / time_weights.sum()
            
            # Stratified sampling by geography
            n_strata = min(20, int(np.sqrt(target_size)))  # Create geographic strata
            
            lat_edges = np.linspace(coordinates[:, 0].min(), coordinates[:, 0].max(), n_strata + 1)
            lon_edges = np.linspace(coordinates[:, 1].min(), coordinates[:, 1].max(), n_strata + 1)
            
            sampled_indices = []
            samples_per_stratum = target_size // (n_strata * n_strata)
            
            for i in range(n_strata):
                for j in range(n_strata):
                    # Find points in this stratum
                    lat_mask = (coordinates[:, 0] >= lat_edges[i]) & (coordinates[:, 0] < lat_edges[i + 1])
                    lon_mask = (coordinates[:, 1] >= lon_edges[j]) & (coordinates[:, 1] < lon_edges[j + 1])
                    stratum_mask = lat_mask & lon_mask
                    stratum_indices = np.where(stratum_mask)[0]
                    
                    if len(stratum_indices) > 0:
                        n_samples = min(samples_per_stratum, len(stratum_indices))
                        if n_samples > 0:
                            # Weight-based sampling within stratum
                            stratum_weights = time_weights[stratum_indices]
                            stratum_weights = stratum_weights / stratum_weights.sum()
                            
                            selected = np.random.choice(
                                stratum_indices, n_samples, replace=False, p=stratum_weights
                            )
                            sampled_indices.extend(selected)
            
            # Fill remaining slots with random selection
            remaining = target_size - len(sampled_indices)
            if remaining > 0:
                excluded_indices = np.setdiff1d(np.arange(len(coordinates)), sampled_indices)
                if len(excluded_indices) > 0:
                    additional = np.random.choice(
                        excluded_indices, 
                        min(remaining, len(excluded_indices)), 
                        replace=False
                    )
                    sampled_indices.extend(additional)
            
            sampled_indices = np.array(sampled_indices[:target_size])
            
            sampled_coords = coordinates[sampled_indices]
            sampled_timestamps = [timestamps[i] for i in sampled_indices]
            sampled_order_ids = [order_ids[i] for i in sampled_indices]
            
            logger.info(f"Smart sampling completed: {len(sampled_coords):,} points selected")
            return sampled_coords, sampled_timestamps, sampled_order_ids, sampled_indices
            
        except Exception as e:
            logger.error(f"Error in smart sampling: {e}")
            raise
    
    def iterative_pmedian_simple(self, coordinates: np.ndarray, num_depots: int, 
                                weights: np.ndarray, max_iterations: int = 30) -> Tuple[np.ndarray, np.ndarray]:
        """
        Simplified iterative P-Median optimization
        """
        try:
            logger.info(f"Starting simplified P-Median optimization for {num_depots} depots")
            
            n_points = len(coordinates)
            
            # Initialize with weighted K-means for better starting positions
            kmeans = KMeans(n_clusters=num_depots, random_state=42, n_init=10)
            initial_labels = kmeans.fit_predict(coordinates, sample_weight=weights)
            current_depots = kmeans.cluster_centers_
            
            best_cost = float('inf')
            best_depots = current_depots.copy()
            no_improvement_count = 0
            
            for iteration in range(max_iterations):
                # Assign points to nearest depots
                assignments = np.zeros(n_points, dtype=int)
                total_cost = 0
                
                for point_idx in range(n_points):
                    min_cost = float('inf')
                    best_depot = 0
                    
                    for depot_idx, depot_coord in enumerate(current_depots):
                        distance = geodesic(
                            (coordinates[point_idx][0], coordinates[point_idx][1]),
                            (depot_coord[0], depot_coord[1])
                        ).kilometers
                        
                        cost = distance * weights[point_idx]
                        
                        if cost < min_cost:
                            min_cost = cost
                            best_depot = depot_idx
                    
                    assignments[point_idx] = best_depot
                    total_cost += min_cost
                
                # Update depot locations to weighted centroids
                new_depots = np.zeros_like(current_depots)
                
                for depot_idx in range(num_depots):
                    cluster_mask = assignments == depot_idx
                    cluster_points = coordinates[cluster_mask]
                    cluster_weights = weights[cluster_mask]
                    
                    if len(cluster_points) > 0 and cluster_weights.sum() > 0:
                        # Weighted centroid
                        new_depots[depot_idx] = np.average(cluster_points, axis=0, weights=cluster_weights)
                    else:
                        # Keep old position if no points assigned
                        new_depots[depot_idx] = current_depots[depot_idx]
                
                # Check for improvement
                if total_cost < best_cost:
                    best_cost = total_cost
                    best_depots = new_depots.copy()
                    current_depots = new_depots.copy()
                    no_improvement_count = 0
                else:
                    no_improvement_count += 1
                
                # Early convergence
                if no_improvement_count >= 3:
                    logger.info(f"P-Median converged after {iteration + 1} iterations")
                    break
                
                if iteration % 5 == 0:
                    logger.info(f"P-Median iteration {iteration + 1}: cost = {total_cost:.2f}")
            
            # Final assignment with best depots
            final_assignments = np.zeros(n_points, dtype=int)
            for point_idx in range(n_points):
                min_dist = float('inf')
                best_depot = 0
                
                for depot_idx, depot_coord in enumerate(best_depots):
                    dist = geodesic(
                        (coordinates[point_idx][0], coordinates[point_idx][1]),
                        (depot_coord[0], depot_coord[1])
                    ).kilometers
                    
                    if dist < min_dist:
                        min_dist = dist
                        best_depot = depot_idx
                
                final_assignments[point_idx] = best_depot
            
            logger.info(f"P-Median optimization completed: final cost = {best_cost:.2f}")
            return best_depots, final_assignments
            
        except Exception as e:
            logger.error(f"Error in simplified P-Median optimization: {e}")
            raise
    
    def assign_all_points_to_depots(self, all_coordinates: np.ndarray, 
                                   depot_centers: np.ndarray) -> np.ndarray:
        """
        Assign all original points to optimized depot locations
        """
        try:
            logger.info(f"Assigning {len(all_coordinates):,} points to {len(depot_centers)} depots")
            
            assignments = np.zeros(len(all_coordinates), dtype=int)
            
            # Process in batches to avoid memory issues
            batch_size = 5000
            for start_idx in range(0, len(all_coordinates), batch_size):
                end_idx = min(start_idx + batch_size, len(all_coordinates))
                batch_coords = all_coordinates[start_idx:end_idx]
                
                for i, coord in enumerate(batch_coords):
                    min_dist = float('inf')
                    best_depot = 0
                    
                    for depot_idx, depot_coord in enumerate(depot_centers):
                        dist = geodesic(
                            (coord[0], coord[1]),
                            (depot_coord[0], depot_coord[1])
                        ).kilometers
                        
                        if dist < min_dist:
                            min_dist = dist
                            best_depot = depot_idx
                    
                    assignments[start_idx + i] = best_depot
                
                if (start_idx // batch_size) % 10 == 0:
                    logger.info(f"Assigned batch {start_idx//batch_size + 1}/{(len(all_coordinates) + batch_size - 1)//batch_size}")
            
            return assignments
            
        except Exception as e:
            logger.error(f"Error assigning points to depots: {e}")
            raise
    
    def calculate_delivery_weights(self, timestamps: List[datetime], decay_factor: float = 0.1) -> np.ndarray:
        """Calculate time-based weights with exponential decay"""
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
    
    def remove_outliers_statistical(self, coordinates: np.ndarray, contamination: float = 0.02) -> np.ndarray:
        """Fast statistical outlier removal"""
        try:
            if len(coordinates) < 10:
                return np.ones(len(coordinates), dtype=bool)
            
            lat_coords = coordinates[:, 0]
            lon_coords = coordinates[:, 1]
            
            # Calculate z-scores
            lat_mean, lat_std = np.mean(lat_coords), np.std(lat_coords)
            lon_mean, lon_std = np.mean(lon_coords), np.std(lon_coords)
            
            if lat_std == 0 or lon_std == 0:
                return np.ones(len(coordinates), dtype=bool)
            
            lat_z_scores = np.abs((lat_coords - lat_mean) / lat_std)
            lon_z_scores = np.abs((lon_coords - lon_mean) / lon_std)
            
            # Combined distance measure
            distances_from_center = np.sqrt(lat_z_scores**2 + lon_z_scores**2)
            threshold_idx = int((1 - contamination) * len(distances_from_center))
            distance_threshold = np.partition(distances_from_center, threshold_idx)[threshold_idx]
            
            inlier_mask = distances_from_center <= distance_threshold
            logger.info(f"Statistical outlier removal: {(~inlier_mask).sum()} outliers removed")
            
            return inlier_mask
            
        except Exception as e:
            logger.error(f"Error in statistical outlier removal: {e}")
            return np.ones(len(coordinates), dtype=bool)
    
    def fixed_scalable_pmedian_analysis(self, request: SitingAnalysisRequest, 
                                      use_time_weighting: bool = True,
                                      remove_outliers: bool = True,
                                      contamination: float = 0.02,
                                      sampling_size: int = 10000,
                                      scenario_id: Optional[UUID] = None) -> SitingAnalysisResult:
        """
        Fixed scalable P-Median analysis that works with existing database
        """
        try:
            logger.info(f"Starting fixed scalable P-Median analysis for {request.num_depots} depots")
            
            # Get all order data using the working pattern
            order_data = self.get_all_order_data()
            if len(order_data) < request.num_depots:
                raise ValueError(f"Not enough orders ({len(order_data):,}) for {request.num_depots} depots")
            
            # Extract data
            coordinates = np.array([(item[0], item[1]) for item in order_data])
            timestamps = [item[3] for item in order_data]
            order_ids = [item[2] for item in order_data]
            
            logger.info(f"Processing {len(coordinates):,} orders")
            
            # Apply smart sampling for large datasets
            if len(coordinates) > sampling_size:
                sampled_coords, sampled_timestamps, sampled_order_ids, sample_indices = self.smart_sampling(
                    coordinates, timestamps, order_ids, sampling_size
                )
                logger.info(f"Using sampled dataset: {len(sampled_coords):,} points")
            else:
                sampled_coords = coordinates
                sampled_timestamps = timestamps
                sampled_order_ids = order_ids
                sample_indices = np.arange(len(coordinates))
            
            # Remove outliers from sampled data
            if remove_outliers:
                inlier_mask = self.remove_outliers_statistical(sampled_coords, contamination)
                sampled_coords = sampled_coords[inlier_mask]
                sampled_timestamps = [sampled_timestamps[i] for i, mask in enumerate(inlier_mask) if mask]
                sampled_order_ids = [sampled_order_ids[i] for i, mask in enumerate(inlier_mask) if mask]
                logger.info(f"After outlier removal: {len(sampled_coords):,} points")
            
            # Calculate weights
            if use_time_weighting:
                weights = self.calculate_delivery_weights(sampled_timestamps)
            else:
                weights = np.ones(len(sampled_coords))
            
            # Run P-Median optimization on sampled data
            depot_centers, sample_assignments = self.iterative_pmedian_simple(
                sampled_coords, request.num_depots, weights, request.max_iterations
            )
            
            # Assign ALL original points to optimized depots
            logger.info("Assigning all original points to optimized depots...")
            all_assignments = self.assign_all_points_to_depots(coordinates, depot_centers)
            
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
            
            # Create clusters using all data
            clusters = []
            all_weights = self.calculate_delivery_weights(timestamps) if use_time_weighting else np.ones(len(coordinates))
            
            for cluster_id in range(request.num_depots):
                cluster_mask = all_assignments == cluster_id
                cluster_indices = np.where(cluster_mask)[0]
                
                if len(cluster_indices) == 0:
                    continue
                
                cluster_coords = coordinates[cluster_mask]
                cluster_weights = all_weights[cluster_mask]
                
                # Calculate weighted average distance
                depot_coord = (depots[cluster_id].lat, depots[cluster_id].lon)
                distances = [
                    geodesic(depot_coord, (coord[0], coord[1])).kilometers
                    for coord in cluster_coords
                ]
                
                avg_distance = np.average(distances, weights=cluster_weights) if len(distances) > 0 else 0.0
                
                cluster = OrderCluster(
                    cluster_id=cluster_id,
                    center_lat=depots[cluster_id].lat,
                    center_lon=depots[cluster_id].lon,
                    order_count=len(cluster_indices),
                    order_ids=[order_ids[i] for i in cluster_indices],
                    avg_distance_to_center=float(avg_distance)
                )
                clusters.append(cluster)
            
            # Calculate metrics
            metrics = self.calculate_metrics(
                depots, clusters, request.cost_per_km, request.depot_fixed_cost
            )
            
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
            
            logger.info(f"Fixed scalable P-Median analysis completed: ${result.total_cost:,.2f} total cost")
            return result
            
        except Exception as e:
            logger.error(f"Error in fixed scalable P-Median analysis: {e}")
            raise
    
    def calculate_metrics(self, depots: List[DepotLocation], 
                         clusters: List[OrderCluster],
                         cost_per_km: float, depot_fixed_cost: float) -> Dict[str, float]:
        """Calculate comprehensive metrics"""
        try:
            # Calculate total delivery distance
            total_distance = sum(
                cluster.avg_distance_to_center * 2 * cluster.order_count
                for cluster in clusters
            )
            
            # Calculate costs
            delivery_cost = total_distance * cost_per_km
            fixed_cost = len(depots) * depot_fixed_cost
            total_cost = delivery_cost + fixed_cost
            
            # Calculate utilization metrics
            total_orders = sum(cluster.order_count for cluster in clusters)
            avg_delivery_distance = total_distance / total_orders if total_orders > 0 else 0
            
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
                "optimization_version": 3.0  # Fixed scalable version
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculating metrics: {e}")
            raise
