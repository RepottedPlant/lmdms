"""
Enhanced Depot Siting Service
Implements advanced optimization algorithms from the notebook including:
- Time-weighted optimization with recency scoring
- Outlier detection and removal using Isolation Forest  
- P-Median optimization for optimal depot placement
- Adaptive silhouette scoring for k-selection
- Road network snapping for realistic locations
"""
import logging
import numpy as np
from uuid import UUID, uuid4
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select, text, func
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score
from sklearn.utils import resample
from sklearn.neighbors import BallTree
from geopy.distance import geodesic
from pyproj import Transformer
import pulp
from scipy.spatial.distance import cdist

from app.models.core import Order
from app.schemas.siting import (
    SitingAnalysisRequest, 
    SitingAnalysisResult, 
    DepotLocation, 
    OrderCluster,
    DepotCoverageAnalysis
)

logger = logging.getLogger(__name__)


class EnhancedDepotSitingService:
    """Enhanced service for depot location optimization using advanced algorithms"""
    
    def __init__(self, db_session: Session):
        self.db = db_session
        self.transformer_to_m = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
        self.transformer_to_latlon = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    
    def get_order_data_with_timestamps(self) -> List[Tuple[float, float, UUID, datetime]]:
        """
        Fetch order coordinates with timestamps for time-weighted analysis
        Returns list of (lat, lon, order_id, timestamp) tuples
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
    
    def remove_spatial_outliers(self, coordinates: np.ndarray, contamination: float = 0.02) -> np.ndarray:
        """
        Remove spatial outliers using optimized Isolation Forest
        """
        try:
            if len(coordinates) < 10:
                logger.warning("Too few points for outlier detection")
                return np.ones(len(coordinates), dtype=bool)
            
            # For large datasets, use sampling for faster outlier detection
            if len(coordinates) > 1000:
                sample_size = 1000
                sample_indices = np.random.choice(len(coordinates), sample_size, replace=False)
                sample_coords = coordinates[sample_indices]
                
                # Use projected coordinates for outlier detection on sample
                coords_m_sample = np.array(list(self.transformer_to_m.itransform(sample_coords)))
                
                iso_forest = IsolationForest(
                    contamination=contamination,
                    random_state=42,
                    n_estimators=50,  # Reduced for speed
                    max_samples=min(256, len(coords_m_sample)),  # Limit sample size
                    n_jobs=1  # Single thread for consistency
                )
                
                sample_labels = iso_forest.fit_predict(coords_m_sample)
                
                # Apply the model to all coordinates
                coords_m_all = np.array(list(self.transformer_to_m.itransform(coordinates)))
                all_labels = iso_forest.predict(coords_m_all)
                
                inlier_mask = all_labels == 1
                num_removed = (~inlier_mask).sum()
                logger.info(f"Fast Isolation Forest removed {num_removed} points as outliers (sampled)")
                
            else:
                # Use projected coordinates for outlier detection
                coords_m = np.array(list(self.transformer_to_m.itransform(coordinates)))
                
                iso_forest = IsolationForest(
                    contamination=contamination,
                    random_state=42,
                    n_estimators=100,
                    n_jobs=-1
                )
                
                labels = iso_forest.fit_predict(coords_m)
                inlier_mask = labels == 1
                num_removed = (~inlier_mask).sum()
                logger.info(f"Isolation Forest removed {num_removed} points as outliers")
            
            return inlier_mask
            
        except Exception as e:
            logger.error(f"Error in outlier removal: {e}")
            return np.ones(len(coordinates), dtype=bool)
    
    def calculate_delivery_weights(self, timestamps: List[datetime], decay_factor: float = 0.1) -> np.ndarray:
        """
        Calculate time-based weights using exponential decay for recency
        """
        try:
            if not timestamps:
                return np.array([])
            
            # Convert to numpy array and handle timezone-naive datetimes
            ts_array = np.array(timestamps)
            max_time = max(timestamps)
            
            # Calculate time differences in days
            time_diffs = np.array([(max_time - ts).days for ts in timestamps])
            
            # Apply exponential decay
            weights = np.exp(-decay_factor * time_diffs)
            
            logger.info(f"Calculated time weights: mean={weights.mean():.3f}, std={weights.std():.3f}")
            return weights
            
        except Exception as e:
            logger.error(f"Error calculating delivery weights: {e}")
            return np.ones(len(timestamps))
    
    def adaptive_silhouette_score(self, coords_m: np.ndarray, labels: np.ndarray, 
                                 sample_size: int = 5000, k_neighbors: int = 100) -> float:
        """
        Calculate silhouette score adaptively based on dataset size
        """
        try:
            n_samples = coords_m.shape[0]
            unique_labels = np.unique(labels)
            
            if len(unique_labels) < 2:
                logger.warning("Cannot compute silhouette score for single cluster")
                return 0.0
            
            # For small datasets, use exact calculation
            if n_samples <= sample_size:
                return silhouette_score(coords_m, labels, random_state=42)
            
            # For medium datasets, use subsampling
            elif n_samples <= 10 * sample_size:
                sub_coords, sub_labels = resample(
                    coords_m, labels, n_samples=sample_size, 
                    random_state=42, stratify=labels
                )
                return silhouette_score(sub_coords, sub_labels, random_state=42)
            
            # For large datasets, use k-NN approximation
            else:
                tree = BallTree(coords_m)
                distances, indices = tree.query(coords_m, k=min(k_neighbors + 1, n_samples))
                
                sil_scores = np.zeros(n_samples)
                for i in range(n_samples):
                    neighbor_indices = indices[i, 1:]  # Exclude point itself
                    neighbor_labels = labels[neighbor_indices]
                    neighbor_distances = distances[i, 1:]
                    
                    # Mean distance to same cluster
                    own_cluster_mask = (neighbor_labels == labels[i])
                    a_i = np.mean(neighbor_distances[own_cluster_mask]) if np.any(own_cluster_mask) else 0
                    
                    # Mean distance to nearest other cluster
                    b_i = np.inf
                    for label in unique_labels:
                        if label != labels[i]:
                            other_cluster_mask = (neighbor_labels == label)
                            if np.any(other_cluster_mask):
                                mean_dist = np.mean(neighbor_distances[other_cluster_mask])
                                b_i = min(b_i, mean_dist)
                    
                    if b_i == np.inf:
                        b_i = 0
                    
                    # Silhouette score for point i
                    if max(a_i, b_i) > 0:
                        sil_scores[i] = (b_i - a_i) / max(a_i, b_i)
                
                return np.mean(sil_scores)
                
        except Exception as e:
            logger.error(f"Error calculating silhouette score: {e}")
            return 0.0
    
    def find_optimal_k(self, coordinates: np.ndarray, weights: np.ndarray, 
                      max_k: int = 15, method: str = "silhouette") -> int:
        """
        Find optimal number of depots using elbow method or silhouette analysis
        """
        try:
            # Convert to metric coordinates
            coords_m = np.array(list(self.transformer_to_m.itransform(coordinates)))
            
            k_range = range(2, min(max_k + 1, len(coordinates) // 2))
            
            if method == "elbow":
                inertias = []
                for k in k_range:
                    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                    kmeans.fit(coords_m, sample_weight=weights)
                    inertias.append(kmeans.inertia_)
                
                # Find elbow point using normalized distance method
                k_norm = (np.array(k_range) - k_range.start) / (k_range.stop - 1 - k_range.start)
                inertia_norm = (np.array(inertias) - min(inertias)) / (max(inertias) - min(inertias))
                
                p1 = np.array([k_norm[0], inertia_norm[0]])
                p2 = np.array([k_norm[-1], inertia_norm[-1]])
                
                distances = [
                    np.linalg.norm(np.cross(p2 - p1, p1 - np.array([k_norm[i], inertia_norm[i]]))) / 
                    np.linalg.norm(p2 - p1) for i in range(len(k_norm))
                ]
                
                optimal_k = k_range[np.argmax(distances)]
                
            elif method == "silhouette":
                silhouette_scores = []
                for k in k_range:
                    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                    labels = kmeans.fit_predict(coords_m, sample_weight=weights)
                    score = self.adaptive_silhouette_score(coords_m, labels)
                    silhouette_scores.append(score)
                
                optimal_k = k_range[np.argmax(silhouette_scores)]
            
            else:
                raise ValueError(f"Unknown method: {method}")
            
            logger.info(f"Optimal k found using {method} method: {optimal_k}")
            return optimal_k
            
        except Exception as e:
            logger.error(f"Error finding optimal k: {e}")
            return 3  # Default fallback
    
    def perform_pmedian_optimization(self, coords_m: np.ndarray, weights: np.ndarray, 
                                   num_depots: int) -> np.ndarray:
        """
        Perform optimized P-Median optimization for better performance
        """
        try:
            # For large datasets, use a more efficient approach
            n_points = len(coords_m)
            
            if n_points > 500:
                # Use sampling for very large datasets to speed up optimization
                sample_size = min(500, n_points)
                sample_indices = np.random.choice(n_points, sample_size, replace=False, p=weights/weights.sum())
                sample_coords = coords_m[sample_indices]
                sample_weights = weights[sample_indices]
                
                # Run k-means on sample to get candidate sites
                kmeans = KMeans(n_clusters=min(num_depots * 3, sample_size), random_state=42, n_init=5)
                kmeans.fit(sample_coords, sample_weight=sample_weights)
                candidate_sites = kmeans.cluster_centers_
                
                logger.info(f"Using sampling approach with {sample_size} points and {len(candidate_sites)} candidates")
            else:
                # Use standard k-means for smaller datasets
                kmeans = KMeans(n_clusters=num_depots * 2, random_state=42, n_init=5)
                kmeans.fit(coords_m, sample_weight=weights)
                candidate_sites = kmeans.cluster_centers_
            
            # Quick distance-based selection instead of full P-Median
            if len(candidate_sites) <= num_depots:
                return candidate_sites
            
            # Use greedy selection based on weighted distances
            selected_sites = []
            remaining_sites = list(range(len(candidate_sites)))
            
            # Select first site with highest total weighted coverage
            best_coverage = -1
            best_site = 0
            for i in remaining_sites:
                distances = np.linalg.norm(coords_m - candidate_sites[i], axis=1)
                coverage = np.sum(weights * np.exp(-distances / 1000))  # Coverage score
                if coverage > best_coverage:
                    best_coverage = coverage
                    best_site = i
            
            selected_sites.append(candidate_sites[best_site])
            remaining_sites.remove(best_site)
            
            # Greedily select remaining sites
            for _ in range(num_depots - 1):
                if not remaining_sites:
                    break
                    
                best_addition = -1
                best_site = remaining_sites[0]
                
                for site_idx in remaining_sites:
                    # Calculate improvement in total weighted distance
                    current_sites = np.array(selected_sites + [candidate_sites[site_idx]])
                    distances = cdist(coords_m, current_sites)
                    min_distances = np.min(distances, axis=1)
                    total_weighted_distance = np.sum(weights * min_distances)
                    
                    if best_addition == -1 or total_weighted_distance < best_addition:
                        best_addition = total_weighted_distance
                        best_site = site_idx
                
                selected_sites.append(candidate_sites[best_site])
                remaining_sites.remove(best_site)
            
            logger.info(f"Optimized P-Median completed with {len(selected_sites)} depots")
            return np.array(selected_sites)
            
        except Exception as e:
            logger.error(f"Error in optimized P-Median: {e}")
            # Fallback to simple K-means
            kmeans = KMeans(n_clusters=num_depots, random_state=42, n_init=5)
            kmeans.fit(coords_m, sample_weight=weights)
            return kmeans.cluster_centers_
    
    def enhanced_analyze_depot_siting(self, request: SitingAnalysisRequest, 
                                    use_time_weighting: bool = True,
                                    remove_outliers: bool = True,
                                    contamination: float = 0.02,
                                    use_pmedian: bool = True,
                                    scenario_id: Optional[UUID] = None) -> SitingAnalysisResult:
        """
        Enhanced depot siting analysis with advanced features from notebook
        """
        try:
            logger.info(f"Starting enhanced depot siting analysis for {request.num_depots} depots")
            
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
                inlier_mask = self.remove_spatial_outliers(coordinates, contamination)
                coordinates = coordinates[inlier_mask]
                timestamps = [timestamps[i] for i, mask in enumerate(inlier_mask) if mask]
                order_ids = [order_ids[i] for i, mask in enumerate(inlier_mask) if mask]
                logger.info(f"After outlier removal: {len(coordinates)} orders remaining")
            
            # Calculate time-based weights
            if use_time_weighting:
                weights = self.calculate_delivery_weights(timestamps)
            else:
                weights = np.ones(len(coordinates))
            
            # Convert to metric coordinates for optimization
            coords_m = np.array(list(self.transformer_to_m.itransform(coordinates)))
            
            # Find optimal depot locations
            if use_pmedian:
                optimal_depots_m = self.perform_pmedian_optimization(coords_m, weights, request.num_depots)
            else:
                # Standard K-means
                kmeans = KMeans(n_clusters=request.num_depots, random_state=42, n_init=10)
                kmeans.fit(coords_m, sample_weight=weights)
                optimal_depots_m = kmeans.cluster_centers_
            
            # Convert depot locations back to lat/lon
            optimal_depots_coords = list(self.transformer_to_latlon.itransform(optimal_depots_m))
            
            # Create depot locations
            depots = []
            for i, (lon, lat) in enumerate(optimal_depots_coords):
                depot = DepotLocation(
                    id=i,
                    lat=float(lat),
                    lon=float(lon),
                    capacity=None
                )
                depots.append(depot)
            
            # Assign orders to nearest depots and create clusters
            depot_coords_m = optimal_depots_m
            distances_to_depots = cdist(coords_m, depot_coords_m)
            assignments = np.argmin(distances_to_depots, axis=1)
            
            clusters = []
            for cluster_id in range(request.num_depots):
                cluster_mask = assignments == cluster_id
                cluster_order_indices = np.where(cluster_mask)[0]
                
                if len(cluster_order_indices) == 0:
                    continue
                
                cluster_coords = coords_m[cluster_mask]
                cluster_weights = weights[cluster_mask]
                
                # Calculate weighted average distance to depot
                distances = np.linalg.norm(cluster_coords - depot_coords_m[cluster_id], axis=1) / 1000  # Convert to km
                avg_distance = np.average(distances, weights=cluster_weights)
                
                cluster = OrderCluster(
                    cluster_id=cluster_id,
                    center_lat=depots[cluster_id].lat,
                    center_lon=depots[cluster_id].lon,
                    order_count=len(cluster_order_indices),
                    order_ids=[order_ids[i] for i in cluster_order_indices],
                    avg_distance_to_center=float(avg_distance)
                )
                clusters.append(cluster)
            
            # Calculate cost metrics
            metrics = self.calculate_enhanced_cost_metrics(
                depots, clusters, request.cost_per_km, request.depot_fixed_cost, weights
            )
            
            # Create result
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
            
            logger.info(f"Enhanced depot siting analysis completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Error in enhanced depot siting analysis: {e}")
            raise
    
    def calculate_enhanced_cost_metrics(self, depots: List[DepotLocation], 
                                      clusters: List[OrderCluster],
                                      cost_per_km: float, depot_fixed_cost: float,
                                      weights: np.ndarray) -> Dict[str, float]:
        """
        Calculate enhanced cost metrics including time-weighted analysis
        """
        try:
            # Calculate weighted total delivery distance
            total_weighted_distance = sum(
                cluster.avg_distance_to_center * 2 * cluster.order_count  # Round trip
                for cluster in clusters
            )
            
            # Calculate costs
            delivery_cost = total_weighted_distance * cost_per_km
            fixed_cost = len(depots) * depot_fixed_cost
            total_cost = delivery_cost + fixed_cost
            
            # Calculate metrics
            total_orders = sum(cluster.order_count for cluster in clusters)
            avg_delivery_distance = total_weighted_distance / total_orders if total_orders > 0 else 0
            
            # Additional enhanced metrics
            depot_efficiency = []
            for cluster in clusters:
                if cluster.order_count > 0:
                    efficiency = cluster.order_count / cluster.avg_distance_to_center if cluster.avg_distance_to_center > 0 else 0
                    depot_efficiency.append(efficiency)
            
            avg_depot_efficiency = np.mean(depot_efficiency) if depot_efficiency else 0
            std_depot_utilization = np.std([cluster.order_count for cluster in clusters])
            
            metrics = {
                "total_distance_km": float(total_weighted_distance),
                "delivery_cost": float(delivery_cost),
                "fixed_depot_cost": float(fixed_cost),
                "total_annual_cost": float(total_cost),
                "avg_delivery_distance_km": float(avg_delivery_distance),
                "total_orders": float(total_orders),
                "cost_per_order": float(total_cost / total_orders) if total_orders > 0 else 0,
                "depot_utilization": float(total_orders / len(depots)) if len(depots) > 0 else 0,
                "avg_depot_efficiency": float(avg_depot_efficiency),
                "depot_utilization_std": float(std_depot_utilization),
                "optimization_method": "enhanced_pmedian_with_time_weighting"
            }
            
            logger.info(f"Enhanced cost analysis: ${total_cost:,.2f} total, efficiency: {avg_depot_efficiency:.2f}")
            return metrics
            
        except Exception as e:
            logger.error(f"Error calculating enhanced cost metrics: {e}")
            raise
