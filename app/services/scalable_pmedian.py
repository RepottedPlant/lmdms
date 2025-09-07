"""
Scalable P-Median Optimization Service
Handles million+ entry datasets with advanced optimization techniques
"""
import logging
import numpy as np
from uuid import UUID, uuid4
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, text
from sklearn.cluster import MiniBatchKMeans
from sklearn.preprocessing import StandardScaler
from geopy.distance import geodesic
import asyncio
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import multiprocessing as mp
from functools import partial
import pickle
import gc

from app.models.core import Order
from app.schemas.siting import (
    SitingAnalysisRequest, 
    SitingAnalysisResult, 
    DepotLocation, 
    OrderCluster,
)

logger = logging.getLogger(__name__)


class ScalablePMedianService:
    """Scalable P-Median optimization for million+ datasets"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
        self.max_workers = min(mp.cpu_count(), 8)  # Limit CPU usage
    
    def get_order_data_chunked(self, chunk_size: int = 50000) -> List[Tuple[float, float, UUID, datetime]]:
        """
        Fetch order data in chunks to handle large datasets efficiently
        """
        try:
            logger.info("Fetching order data with chunked approach")
            
            # First get total count using a simpler approach
            count_query = select(Order.id).where(
                Order.lat.isnot(None),
                Order.lon.isnot(None),
                Order.ts.isnot(None)
            )
            
            count_result = self.db.execute(count_query)
            total_count = len(count_result.fetchall())
            logger.info(f"Total orders to process: {total_count:,}")
            
            all_orders = []
            for offset in range(0, total_count, chunk_size):
                query = select(Order.id, Order.lat, Order.lon, Order.ts).where(
                    Order.lat.isnot(None),
                    Order.lon.isnot(None),
                    Order.ts.isnot(None)
                ).offset(offset).limit(chunk_size)
                
                result = self.db.execute(query)
                chunk_orders = result.fetchall()
                
                chunk_coordinates = [
                    (float(order.lat), float(order.lon), order.id, order.ts)
                    for order in chunk_orders
                ]
                all_orders.extend(chunk_coordinates)
                
                logger.info(f"Processed chunk {offset//chunk_size + 1}: {len(chunk_coordinates)} orders")
                
                # Force garbage collection after each chunk
                gc.collect()
            
            logger.info(f"Total orders loaded: {len(all_orders):,}")
            return all_orders
            
        except Exception as e:
            logger.error(f"Error fetching chunked order data: {e}")
            raise
    
    def hierarchical_sampling(self, coordinates: np.ndarray, timestamps: List[datetime], 
                            target_size: int = 10000) -> Tuple[np.ndarray, List[datetime], np.ndarray]:
        """
        Use hierarchical sampling to reduce dataset size while preserving spatial distribution
        """
        try:
            if len(coordinates) <= target_size:
                return coordinates, timestamps, np.arange(len(coordinates))
            
            logger.info(f"Applying hierarchical sampling: {len(coordinates):,} -> {target_size:,}")
            
            # Stage 1: Geographic binning
            lat_bins = 20
            lon_bins = 20
            
            lat_edges = np.linspace(coordinates[:, 0].min(), coordinates[:, 0].max(), lat_bins + 1)
            lon_edges = np.linspace(coordinates[:, 1].min(), coordinates[:, 1].max(), lon_bins + 1)
            
            # Assign points to bins
            lat_indices = np.digitize(coordinates[:, 0], lat_edges) - 1
            lon_indices = np.digitize(coordinates[:, 1], lon_edges) - 1
            
            # Sample from each bin proportionally
            sampled_indices = []
            samples_per_bin = target_size // (lat_bins * lon_bins)
            
            for i in range(lat_bins):
                for j in range(lon_bins):
                    bin_mask = (lat_indices == i) & (lon_indices == j)
                    bin_indices = np.where(bin_mask)[0]
                    
                    if len(bin_indices) > 0:
                        # Sample with time-based weighting
                        bin_timestamps = [timestamps[idx] for idx in bin_indices]
                        max_time = max(bin_timestamps)
                        time_weights = np.array([
                            np.exp(-0.1 * (max_time - ts).days) for ts in bin_timestamps
                        ])
                        time_weights = time_weights / time_weights.sum()
                        
                        n_samples = min(samples_per_bin, len(bin_indices))
                        if n_samples > 0:
                            selected = np.random.choice(
                                bin_indices, n_samples, replace=False, p=time_weights
                            )
                            sampled_indices.extend(selected)
            
            # Add random sampling to reach target size
            remaining_needed = target_size - len(sampled_indices)
            if remaining_needed > 0:
                excluded_indices = np.setdiff1d(np.arange(len(coordinates)), sampled_indices)
                if len(excluded_indices) > 0:
                    additional = np.random.choice(
                        excluded_indices, 
                        min(remaining_needed, len(excluded_indices)), 
                        replace=False
                    )
                    sampled_indices.extend(additional)
            
            sampled_indices = np.array(sampled_indices[:target_size])
            
            sampled_coords = coordinates[sampled_indices]
            sampled_timestamps = [timestamps[i] for i in sampled_indices]
            
            logger.info(f"Hierarchical sampling completed: {len(sampled_coords):,} points selected")
            return sampled_coords, sampled_timestamps, sampled_indices
            
        except Exception as e:
            logger.error(f"Error in hierarchical sampling: {e}")
            raise
    
    def parallel_distance_matrix(self, coords1: np.ndarray, coords2: np.ndarray) -> np.ndarray:
        """
        Compute distance matrix in parallel chunks
        """
        def compute_distance_chunk(args):
            start_idx, end_idx, coords1_chunk, coords2_full = args
            chunk_distances = np.zeros((end_idx - start_idx, len(coords2_full)))
            
            for i, coord1 in enumerate(coords1_chunk):
                for j, coord2 in enumerate(coords2_full):
                    chunk_distances[i, j] = geodesic(
                        (coord1[0], coord1[1]), 
                        (coord2[0], coord2[1])
                    ).kilometers
            
            return start_idx, chunk_distances
        
        try:
            n_coords1 = len(coords1)
            chunk_size = max(100, n_coords1 // self.max_workers)
            
            # Prepare chunks
            chunks = []
            for start_idx in range(0, n_coords1, chunk_size):
                end_idx = min(start_idx + chunk_size, n_coords1)
                chunks.append((
                    start_idx, 
                    end_idx, 
                    coords1[start_idx:end_idx], 
                    coords2
                ))
            
            distance_matrix = np.zeros((n_coords1, len(coords2)))
            
            # Process chunks in parallel
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = [executor.submit(compute_distance_chunk, chunk) for chunk in chunks]
                
                for future in futures:
                    start_idx, chunk_distances = future.result()
                    end_idx = start_idx + len(chunk_distances)
                    distance_matrix[start_idx:end_idx] = chunk_distances
            
            return distance_matrix
            
        except Exception as e:
            logger.error(f"Error computing parallel distance matrix: {e}")
            raise
    
    def iterative_pmedian_optimization(self, coordinates: np.ndarray, num_depots: int, 
                                     weights: np.ndarray, max_iterations: int = 50) -> Tuple[np.ndarray, np.ndarray]:
        """
        Iterative P-Median optimization with convergence checking
        """
        try:
            logger.info(f"Starting iterative P-Median optimization for {num_depots} depots")
            
            # Initialize with K-means++ style seeding
            n_points = len(coordinates)
            depot_indices = []
            
            # First depot: random selection
            first_depot = np.random.randint(0, n_points)
            depot_indices.append(first_depot)
            
            # Subsequent depots: farthest from existing depots
            for _ in range(1, num_depots):
                distances_to_depots = np.full(n_points, np.inf)
                
                for point_idx in range(n_points):
                    min_dist_to_depot = np.inf
                    for depot_idx in depot_indices:
                        dist = geodesic(
                            (coordinates[point_idx][0], coordinates[point_idx][1]),
                            (coordinates[depot_idx][0], coordinates[depot_idx][1])
                        ).kilometers
                        min_dist_to_depot = min(min_dist_to_depot, dist)
                    distances_to_depots[point_idx] = min_dist_to_depot
                
                # Select point with maximum distance to nearest depot
                next_depot = np.argmax(distances_to_depots)
                depot_indices.append(next_depot)
            
            current_depots = coordinates[depot_indices]
            best_cost = np.inf
            no_improvement_count = 0
            
            for iteration in range(max_iterations):
                # Assign points to nearest depots
                assignments = np.zeros(n_points, dtype=int)
                
                for point_idx in range(n_points):
                    min_dist = np.inf
                    best_depot = 0
                    
                    for depot_idx, depot_coord in enumerate(current_depots):
                        dist = geodesic(
                            (coordinates[point_idx][0], coordinates[point_idx][1]),
                            (depot_coord[0], depot_coord[1])
                        ).kilometers
                        
                        if dist < min_dist:
                            min_dist = dist
                            best_depot = depot_idx
                    
                    assignments[point_idx] = best_depot
                
                # Update depot locations (weighted centroids)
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
                
                # Calculate total cost
                total_cost = 0
                for point_idx in range(n_points):
                    depot_coord = new_depots[assignments[point_idx]]
                    dist = geodesic(
                        (coordinates[point_idx][0], coordinates[point_idx][1]),
                        (depot_coord[0], depot_coord[1])
                    ).kilometers
                    total_cost += dist * weights[point_idx]
                
                # Check for improvement
                if total_cost < best_cost:
                    best_cost = total_cost
                    current_depots = new_depots.copy()
                    no_improvement_count = 0
                else:
                    no_improvement_count += 1
                
                # Early convergence
                if no_improvement_count >= 5:
                    logger.info(f"P-Median converged after {iteration + 1} iterations")
                    break
                
                if iteration % 10 == 0:
                    logger.info(f"P-Median iteration {iteration + 1}: cost = {total_cost:.2f}")
            
            # Final assignment
            final_assignments = np.zeros(n_points, dtype=int)
            for point_idx in range(n_points):
                min_dist = np.inf
                best_depot = 0
                
                for depot_idx, depot_coord in enumerate(current_depots):
                    dist = geodesic(
                        (coordinates[point_idx][0], coordinates[point_idx][1]),
                        (depot_coord[0], depot_coord[1])
                    ).kilometers
                    
                    if dist < min_dist:
                        min_dist = dist
                        best_depot = depot_idx
                
                final_assignments[point_idx] = best_depot
            
            logger.info(f"P-Median optimization completed: final cost = {best_cost:.2f}")
            return current_depots, final_assignments
            
        except Exception as e:
            logger.error(f"Error in iterative P-Median optimization: {e}")
            raise
    
    def scalable_pmedian_analysis(self, request: SitingAnalysisRequest, 
                                use_time_weighting: bool = True,
                                remove_outliers: bool = True,
                                contamination: float = 0.02,
                                sampling_size: int = 10000,
                                scenario_id: Optional[UUID] = None) -> SitingAnalysisResult:
        """
        Scalable P-Median analysis for large datasets
        """
        try:
            logger.info(f"Starting scalable P-Median analysis for {request.num_depots} depots")
            
            # Get order data with chunked approach
            order_data = self.get_order_data_chunked()
            if len(order_data) < request.num_depots:
                raise ValueError(f"Not enough orders ({len(order_data):,}) for {request.num_depots} depots")
            
            # Extract data
            coordinates = np.array([(item[0], item[1]) for item in order_data])
            timestamps = [item[3] for item in order_data]
            order_ids = [item[2] for item in order_data]
            
            logger.info(f"Processing {len(coordinates):,} orders")
            
            # Apply hierarchical sampling for large datasets
            if len(coordinates) > sampling_size:
                sampled_coords, sampled_timestamps, sample_indices = self.hierarchical_sampling(
                    coordinates, timestamps, sampling_size
                )
                logger.info(f"Using sampled dataset: {len(sampled_coords):,} points")
            else:
                sampled_coords = coordinates
                sampled_timestamps = timestamps
                sample_indices = np.arange(len(coordinates))
            
            # Remove outliers from sampled data
            if remove_outliers:
                inlier_mask = self.remove_outliers_statistical(sampled_coords, contamination)
                sampled_coords = sampled_coords[inlier_mask]
                sampled_timestamps = [sampled_timestamps[i] for i, mask in enumerate(inlier_mask) if mask]
                sample_indices = sample_indices[inlier_mask]
                logger.info(f"After outlier removal: {len(sampled_coords):,} points")
            
            # Calculate weights
            if use_time_weighting:
                weights = self.calculate_delivery_weights(sampled_timestamps)
            else:
                weights = np.ones(len(sampled_coords))
            
            # Run P-Median optimization on sampled data
            depot_centers, sample_assignments = self.iterative_pmedian_optimization(
                sampled_coords, request.num_depots, weights, request.max_iterations
            )
            
            # Assign ALL original points to optimized depots
            logger.info("Assigning all original points to optimized depots...")
            all_assignments = np.zeros(len(coordinates), dtype=int)
            
            # Process in chunks to avoid memory issues
            chunk_size = 10000
            for start_idx in range(0, len(coordinates), chunk_size):
                end_idx = min(start_idx + chunk_size, len(coordinates))
                chunk_coords = coordinates[start_idx:end_idx]
                
                for i, coord in enumerate(chunk_coords):
                    min_dist = np.inf
                    best_depot = 0
                    
                    for depot_idx, depot_coord in enumerate(depot_centers):
                        dist = geodesic(
                            (coord[0], coord[1]),
                            (depot_coord[0], depot_coord[1])
                        ).kilometers
                        
                        if dist < min_dist:
                            min_dist = dist
                            best_depot = depot_idx
                    
                    all_assignments[start_idx + i] = best_depot
                
                if (start_idx // chunk_size) % 10 == 0:
                    logger.info(f"Assigned chunk {start_idx//chunk_size + 1}/{(len(coordinates) + chunk_size - 1)//chunk_size}")
            
            # Create results using all original data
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
            
            # Calculate comprehensive metrics
            metrics = self.calculate_scalable_metrics(
                depots, clusters, request.cost_per_km, request.depot_fixed_cost, all_weights
            )
            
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
            
            logger.info(f"Scalable P-Median analysis completed: ${result.total_cost:,.2f} total cost")
            return result
            
        except Exception as e:
            logger.error(f"Error in scalable P-Median analysis: {e}")
            raise
    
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
    
    def calculate_delivery_weights(self, timestamps: List[datetime], decay_factor: float = 0.1) -> np.ndarray:
        """Calculate time-based weights"""
        try:
            if not timestamps:
                return np.array([])
            
            max_time = max(timestamps)
            time_diffs = np.array([(max_time - ts).days for ts in timestamps])
            weights = np.exp(-decay_factor * time_diffs)
            
            return weights
            
        except Exception as e:
            logger.error(f"Error calculating delivery weights: {e}")
            return np.ones(len(timestamps))
    
    def calculate_scalable_metrics(self, depots: List[DepotLocation], 
                                 clusters: List[OrderCluster],
                                 cost_per_km: float, depot_fixed_cost: float,
                                 weights: np.ndarray) -> Dict[str, float]:
        """Calculate comprehensive metrics for scalable analysis"""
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
            
            # Advanced metrics
            max_cluster_distance = max([cluster.avg_distance_to_center for cluster in clusters]) if clusters else 0
            min_cluster_distance = min([cluster.avg_distance_to_center for cluster in clusters]) if clusters else 0
            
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
                "max_cluster_distance": float(max_cluster_distance),
                "min_cluster_distance": float(min_cluster_distance),
                "distance_variance": float(np.var([cluster.avg_distance_to_center for cluster in clusters])) if clusters else 0,
                "optimization_version": 2.0  # Scalable P-Median version
            }
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculating scalable metrics: {e}")
            raise
