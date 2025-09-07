"""
Warehouse Recommendation Calculator
Calculates optimal number of warehouses based on data analysis
"""
import math
import logging
from typing import Dict, Any, Tuple, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import func, text
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from sklearn.utils import resample
from sklearn.neighbors import BallTree

from app.db.session import get_db
from app.models.core import Order

logger = logging.getLogger(__name__)

class WarehouseCalculator:
    """Calculate recommended number of warehouses for a region"""
    
    def __init__(self):
        self.min_warehouses = 1
        self.max_warehouses = 12
    
    def calculate_recommended_warehouses(
        self,
        db: Session,
        method: str = "auto"
    ) -> Dict[str, Any]:
        """
        Calculate recommended number of warehouses using multiple methods
        
        Args:
            db: Database session
            method: Calculation method ('auto', 'elbow', 'density', 'coverage', 'hybrid')
        
        Returns:
            Dict with recommendation results
        """
        try:
            # Get order statistics
            order_stats = self._get_order_statistics(db)
            
            if order_stats['total_orders'] == 0:
                return {
                    "recommended_warehouses": 1,
                    "method_used": "default",
                    "confidence": 0.0,
                    "analysis": {
                        "total_orders": 0,
                        "error": "No orders found in database"
                    }
                }
            
            # Choose method based on dataset size if auto
            if method == "auto":
                method = self._choose_optimal_method(order_stats['total_orders'])
            
            # Calculate using the selected method
            if method == "elbow":
                result = self._elbow_method(db, order_stats)
            elif method == "adaptive_silhouette":
                result = self._adaptive_silhouette_method(db, order_stats)
            elif method == "density":
                result = self._density_method(db, order_stats)
            elif method == "coverage":
                result = self._coverage_method(db, order_stats)
            elif method == "hybrid":
                result = self._hybrid_method(db, order_stats)
            else:
                result = self._hybrid_method(db, order_stats)  # Default to hybrid
            
            # Add general statistics
            result.update({
                "method_used": method,
                "analysis": {
                    **order_stats,
                    "optimization_potential": self._assess_optimization_potential(order_stats),
                    "complexity_level": self._assess_complexity_level(order_stats['total_orders'])
                }
            })
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating warehouse recommendations: {e}")
            return {
                "recommended_warehouses": 2,
                "method_used": "fallback",
                "confidence": 0.0,
                "analysis": {
                    "error": str(e)
                }
            }
    
    def _get_order_statistics(self, db: Session) -> Dict[str, Any]:
        """Get comprehensive order statistics"""
        try:
            # Basic counts
            total_orders = db.query(func.count(Order.id)).scalar() or 0
            
            if total_orders == 0:
                return {"total_orders": 0}
            
            # Geographic bounds
            bounds_query = db.query(
                func.min(Order.lat).label('min_lat'),
                func.max(Order.lat).label('max_lat'),
                func.min(Order.lon).label('min_lng'),
                func.max(Order.lon).label('max_lng'),
                func.avg(Order.lat).label('center_lat'),
                func.avg(Order.lon).label('center_lng')
            ).first()
            
            if not bounds_query or bounds_query.min_lat is None:
                return {"total_orders": total_orders, "error": "No valid coordinates found"}
            
            # Calculate geographic area in km² using proper geodesic calculations
            lat_range = bounds_query.max_lat - bounds_query.min_lat
            lng_range = bounds_query.max_lng - bounds_query.min_lng
            
            # Calculate actual geographic area in km²
            # Use Haversine for the four corners to get approximate area
            center_lat = bounds_query.center_lat
            
            # Calculate width (longitude) at the center latitude
            width_km = self._haversine_distance(
                center_lat, bounds_query.min_lng, 
                center_lat, bounds_query.max_lng
            )
            
            # Calculate height (latitude) 
            height_km = self._haversine_distance(
                bounds_query.min_lat, bounds_query.center_lng,
                bounds_query.max_lat, bounds_query.center_lng
            )
            
            geographic_area = width_km * height_km  # km²
            
            # Calculate density (orders per km²)
            density = total_orders / geographic_area if geographic_area > 0 else 0
            
            # Sample points for dispersion calculation using spatial sampling
            sample_size = min(1000, total_orders)
            sample_orders = self._spatial_sample_orders(db, sample_size)
            
            # Calculate average distance from center
            center_lat, center_lng = bounds_query.center_lat, bounds_query.center_lng
            distances = []
            for order in sample_orders:
                dist = self._haversine_distance(
                    center_lat, center_lng, order.lat, order.lon
                )
                distances.append(dist)
            
            avg_distance_from_center = np.mean(distances) if distances else 0
            std_distance_from_center = np.std(distances) if distances else 0
            
            return {
                "total_orders": total_orders,
                "geographic_area": geographic_area,
                "lat_range": lat_range,
                "lng_range": lng_range,
                "density": density,
                "center_lat": center_lat,
                "center_lng": center_lng,
                "avg_distance_from_center": avg_distance_from_center,
                "std_distance_from_center": std_distance_from_center,
                "bounds": {
                    "min_lat": bounds_query.min_lat,
                    "max_lat": bounds_query.max_lat,
                    "min_lng": bounds_query.min_lng,
                    "max_lng": bounds_query.max_lng
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting order statistics: {e}")
            return {"total_orders": 0, "error": str(e)}
    
    def _spatial_sample_orders(self, db: Session, sample_size: int, city_id: Optional[int] = None):
        """
        Get a spatially representative sample of orders instead of using biased LIMIT
        
        Args:
            db: Database session
            sample_size: Number of samples to return
            city_id: Optional city filter
            
        Returns:
            List of sampled order objects
        """
        try:
            # Build base query
            query = db.query(Order.lat, Order.lon, Order.id)
            
            if city_id is not None:
                query = query.filter(Order.city_id == city_id)
            
            # Get total count
            total_count = query.count()
            
            if total_count <= sample_size:
                # Return all if we have fewer than requested
                return query.all()
            
            # Calculate sampling ratio
            sampling_ratio = sample_size / total_count
            
            # Use SQL TABLESAMPLE for large datasets (PostgreSQL specific)
            # This gives more spatially representative sampling than LIMIT
            if total_count > 50000:
                # For very large datasets, use TABLESAMPLE BERNOULLI
                sample_percent = max(0.1, min(99.9, sampling_ratio * 100))
                raw_query = f"""
                    SELECT lat, lon, id 
                    FROM orders TABLESAMPLE BERNOULLI({sample_percent})
                    {f'WHERE city_id = {city_id}' if city_id else ''}
                    LIMIT {sample_size}
                """
                result = db.execute(text(raw_query)).fetchall()
                return result
            else:
                # For medium datasets, use random ORDER BY
                return query.order_by(func.random()).limit(sample_size).all()
                
        except Exception as e:
            logger.warning(f"Spatial sampling failed, falling back to simple random: {e}")
            # Fallback to simple random sampling
            query = db.query(Order.lat, Order.lon, Order.id)
            if city_id is not None:
                query = query.filter(Order.city_id == city_id)
            return query.order_by(func.random()).limit(sample_size).all()
    
    def _adaptive_silhouette_score(
        self,
        coords: np.ndarray,
        labels: np.ndarray,
        sample_size: int = 10000,
        k_neighbors: int = 100,
        random_state: int = 42,
        cluster_centers: Optional[np.ndarray] = None
    ) -> float:
        """
        Calculates the silhouette score adaptively based on the dataset size.
        Implemented from the Jupyter notebook analysis.

        This function selects one of four methods to compute the silhouette score:
        1. Exact: For small datasets (N <= sample_size), computes the exact score.
        2. Subsample: For medium datasets, computes the score on a random subsample.
        3. k-NN Approximation: For large datasets, approximates the score using a k-NN graph.
        4. Centroid Fallback: For very large datasets, computes the score on cluster centroids.

        Args:
            coords: The coordinate data (N, D) in a projected space (e.g., meters).
            labels: The cluster labels for each point (N,).
            sample_size: The threshold and sample size for approximate calculations.
            k_neighbors: The number of neighbors for the k-NN approximation method.
            random_state: Seed for reproducibility of subsampling.
            cluster_centers: Optional cluster centers for the centroid fallback method.

        Returns:
            The computed silhouette score as a float.
            
        Raises:
            ValueError: If `cluster_centers` is None when the dataset is too large for other methods.
        """
        n_samples = coords.shape[0]
        unique_labels = np.unique(labels)
        
        if len(unique_labels) < 2:
            logger.warning("Cannot compute silhouette score for a single cluster. Returning 0.")
            return 0.0

        # --- Method 1: Exact Score ---
        if n_samples <= sample_size:
            logger.info(f"Using exact silhouette score for {n_samples} samples.")
            return float(silhouette_score(coords, labels, random_state=random_state))

        # --- Method 2: Subsample Score ---
        elif n_samples <= 10 * sample_size:
            logger.info(f"Using subsampled silhouette score for {n_samples} samples (sample_size={sample_size}).")
            try:
                # Create indices for stratified sampling
                indices = np.arange(n_samples)
                sampled_indices = resample(
                    indices, n_samples=sample_size, random_state=random_state, stratify=labels
                )
                sub_coords = coords[sampled_indices]
                sub_labels = labels[sampled_indices]
                return float(silhouette_score(sub_coords, sub_labels, random_state=random_state))
            except ValueError:
                # If stratify fails, do without stratification
                indices = np.arange(n_samples)
                sampled_indices = resample(
                    indices, n_samples=sample_size, random_state=random_state
                )
                sub_coords = coords[sampled_indices]
                sub_labels = labels[sampled_indices]
                return float(silhouette_score(sub_coords, sub_labels, random_state=random_state))

        # --- Method 3: k-NN Approximation ---
        elif n_samples <= 50 * sample_size:
            logger.info(f"Using k-NN approximate silhouette score for {n_samples} samples (k={k_neighbors}).")
            # Build a k-NN graph to find neighbors efficiently
            tree = BallTree(coords)
            # Query for k+1 neighbors because the point itself is included
            distances, indices = tree.query(coords, k=min(k_neighbors + 1, n_samples))

            sil_scores = np.zeros(n_samples)
            for i in range(n_samples):
                # Neighbors (excluding the point itself)
                neighbor_indices = indices[i, 1:]
                neighbor_labels = labels[neighbor_indices]
                neighbor_distances = distances[i, 1:]

                # a(i): mean distance to other points in the same cluster
                own_cluster_mask = (neighbor_labels == labels[i])
                a_i = np.mean(neighbor_distances[own_cluster_mask]) if np.any(own_cluster_mask) else 0

                # b(i): mean distance to points in the *nearest* other cluster
                b_i = np.inf
                for label in unique_labels:
                    if label != labels[i]:
                        other_cluster_mask = (neighbor_labels == label)
                        if np.any(other_cluster_mask):
                            mean_dist = float(np.mean(neighbor_distances[other_cluster_mask]))
                            b_i = min(b_i, mean_dist)
                
                # If b_i is still infinity, it means no other clusters were found in the neighborhood
                if b_i == np.inf:
                    b_i = 0.0 # Or handle as a special case, but 0 is reasonable

                # Silhouette score for point i
                a_i_float = float(a_i)
                b_i_float = float(b_i)
                if max(a_i_float, b_i_float) > 0:
                    sil_scores[i] = (b_i_float - a_i_float) / max(a_i_float, b_i_float)
            
            return float(np.mean(sil_scores))

        # --- Method 4: Centroid Fallback ---
        else:
            logger.info(f"Using centroid-based silhouette score for very large dataset ({n_samples} samples).")
            if cluster_centers is None:
                raise ValueError(
                    "cluster_centers must be provided for datasets with > 50 * sample_size samples."
                )
            
            # The labels for centers are just their indices
            center_labels = np.arange(len(cluster_centers))
            if len(np.unique(center_labels)) < 2:
                 return 0.0
            return float(silhouette_score(cluster_centers, center_labels))
    
    def _choose_optimal_method(self, total_orders: int) -> str:
        """Choose the best calculation method based on dataset size"""
        if total_orders < 100:
            return "coverage"  # Simple coverage method for very small datasets
        elif total_orders < 1000:
            return "hybrid"    # Hybrid for small datasets (combines methods)
        else:
            return "adaptive_silhouette"  # Adaptive silhouette for all larger datasets
    
    def _elbow_method(self, db: Session, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Use elbow method to find optimal number of clusters"""
        try:
            # Sample data for clustering (performance optimization)
            sample_size = min(2000, stats['total_orders'])
            sample_orders = db.query(Order.lat, Order.lon)\
                             .limit(sample_size).all()
            
            if len(sample_orders) < 10:
                return {"recommended_warehouses": 1, "confidence": 0.5}
            
            # Prepare data
            X = np.array([[order.lat, order.lon] for order in sample_orders])
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            # Calculate inertia for different k values
            k_range = range(1, min(self.max_warehouses + 1, len(sample_orders) // 10 + 1))
            inertias = []
            
            for k in k_range:
                kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                kmeans.fit(X_scaled)
                inertias.append(kmeans.inertia_)
            
            # Find elbow point
            optimal_k = self._find_elbow_point(inertias)
            optimal_k = max(self.min_warehouses, min(optimal_k, self.max_warehouses))
            
            # Calculate confidence based on elbow distinctness
            confidence = self._calculate_elbow_confidence(inertias, optimal_k - 1)
            
            return {
                "recommended_warehouses": int(optimal_k),
                "confidence": float(confidence),
                "method_details": {
                    "sample_size": int(sample_size),
                    "inertias": [float(i) for i in inertias],
                    "k_range": [int(k) for k in k_range]
                }
            }
            
        except Exception as e:
            logger.error(f"Error in elbow method: {e}")
            return {"recommended_warehouses": 2, "confidence": 0.0}
    
    def _adaptive_silhouette_method(self, db: Session, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Use adaptive silhouette method to find optimal number of clusters"""
        try:
            # Use spatial sampling instead of biased limit
            sample_size = min(5000, stats['total_orders'])
            sample_orders = self._spatial_sample_orders(db, sample_size)
            
            if len(sample_orders) < 10:
                return {"recommended_warehouses": 1, "confidence": 0.5}
            
            # Convert to numpy array for clustering
            # Handle both tuple and object results from spatial sampling
            if hasattr(sample_orders[0], 'lat'):
                # Result objects
                X = np.array([[order.lat, order.lon] for order in sample_orders])
            else:
                # Tuple results
                X = np.array([[order[0], order[1]] for order in sample_orders])
            
            # Transform to meters for accurate distance calculations
            from pyproj import Transformer
            transformer = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
            coords_m = np.array([transformer.transform(lon, lat) for lat, lon in X])
            
            # Test different k values with adaptive silhouette scoring
            k_range = range(2, min(self.max_warehouses + 1, len(sample_orders) // 10 + 1))
            silhouette_scores = []
            cluster_centers_list = []
            
            for k in k_range:
                kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
                labels = kmeans.fit_predict(coords_m)
                
                # Use our adaptive silhouette score
                score = self._adaptive_silhouette_score(
                    coords_m, labels, cluster_centers=kmeans.cluster_centers_
                )
                silhouette_scores.append(score)
                cluster_centers_list.append(kmeans.cluster_centers_)
            
            # Find optimal k
            optimal_k_idx = np.argmax(silhouette_scores)
            optimal_k = k_range[optimal_k_idx]
            optimal_k = max(self.min_warehouses, min(optimal_k, self.max_warehouses))
            
            # Calculate confidence based on silhouette score quality
            max_score = silhouette_scores[optimal_k_idx]
            confidence = min(0.95, max(0.3, (max_score + 1) / 2))  # Scale from [-1,1] to [0.3,0.95]
            
            return {
                "recommended_warehouses": int(optimal_k),
                "confidence": float(confidence),
                "method_details": {
                    "sample_size": int(sample_size),
                    "silhouette_scores": [float(s) for s in silhouette_scores],
                    "k_range": [int(k) for k in k_range],
                    "max_silhouette_score": float(max_score),
                    "used_metric_coordinates": True
                }
            }
            
        except Exception as e:
            logger.error(f"Error in adaptive silhouette method: {e}")
            return {"recommended_warehouses": 2, "confidence": 0.0}
    
    def _density_method(self, db: Session, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate warehouses based on order density"""
        try:
            density = stats.get('density', 0)
            geographic_area = stats.get('geographic_area', 0)
            total_orders = stats.get('total_orders', 0)
            
            if geographic_area == 0:
                return {"recommended_warehouses": 1, "confidence": 0.5}
            
            # Base calculation: one warehouse per X orders and Y area
            orders_per_warehouse = max(500, total_orders * 0.1)  # At least 500 orders per warehouse
            area_per_warehouse = max(0.01, geographic_area * 0.2)  # Reasonable coverage area
            
            warehouses_by_orders = max(1, int(total_orders / orders_per_warehouse))
            warehouses_by_area = max(1, int(geographic_area / area_per_warehouse))
            
            # Take the geometric mean for balance
            recommended = int(math.sqrt(warehouses_by_orders * warehouses_by_area))
            recommended = max(self.min_warehouses, min(recommended, self.max_warehouses))
            
            # Confidence based on density consistency
            confidence = min(0.9, density / 1000) if density > 0 else 0.5
            
            return {
                "recommended_warehouses": recommended,
                "confidence": confidence,
                "method_details": {
                    "orders_per_warehouse": orders_per_warehouse,
                    "area_per_warehouse": area_per_warehouse,
                    "warehouses_by_orders": warehouses_by_orders,
                    "warehouses_by_area": warehouses_by_area
                }
            }
            
        except Exception as e:
            logger.error(f"Error in density method: {e}")
            return {"recommended_warehouses": 2, "confidence": 0.0}
    
    def _coverage_method(self, db: Session, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate warehouses based on coverage requirements"""
        try:
            avg_distance = stats.get('avg_distance_from_center', 0)
            std_distance = stats.get('std_distance_from_center', 0)
            total_orders = stats.get('total_orders', 0)
            
            # Ideal coverage radius (in km)
            ideal_radius = 5.0  # 5km ideal delivery radius
            
            # Calculate effective radius based on order distribution
            effective_radius = avg_distance + (std_distance * 0.5)
            
            if effective_radius == 0:
                return {"recommended_warehouses": 1, "confidence": 0.5}
            
            # Number of warehouses needed for coverage
            coverage_ratio = effective_radius / ideal_radius
            recommended = max(1, int(coverage_ratio ** 0.8))  # Square root relationship
            
            # Adjust for order volume
            if total_orders > 10000:
                recommended = int(recommended * 1.2)
            elif total_orders < 1000:
                recommended = max(1, int(recommended * 0.8))
            
            recommended = max(self.min_warehouses, min(recommended, self.max_warehouses))
            
            # Confidence based on distribution uniformity
            uniformity = 1 - (std_distance / avg_distance) if avg_distance > 0 else 0.5
            confidence = max(0.3, min(0.9, uniformity))
            
            return {
                "recommended_warehouses": recommended,
                "confidence": confidence,
                "method_details": {
                    "ideal_radius": ideal_radius,
                    "effective_radius": effective_radius,
                    "coverage_ratio": coverage_ratio,
                    "uniformity": uniformity
                }
            }
            
        except Exception as e:
            logger.error(f"Error in coverage method: {e}")
            return {"recommended_warehouses": 2, "confidence": 0.0}
    
    def _hybrid_method(self, db: Session, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Combine multiple methods for robust recommendation using adaptive silhouette as primary"""
        try:
            # Get recommendations from all methods
            adaptive_silhouette_result = self._adaptive_silhouette_method(db, stats)
            density_result = self._density_method(db, stats)
            coverage_result = self._coverage_method(db, stats)
            
            # Weight the recommendations - prioritize adaptive silhouette
            weights = {
                'adaptive_silhouette': 0.6,  # Higher weight for adaptive silhouette
                'density': 0.2,
                'coverage': 0.2
            }
            
            weighted_sum = (
                adaptive_silhouette_result['recommended_warehouses'] * weights['adaptive_silhouette'] +
                density_result['recommended_warehouses'] * weights['density'] +
                coverage_result['recommended_warehouses'] * weights['coverage']
            )
            
            recommended = int(round(weighted_sum))
            recommended = max(self.min_warehouses, min(recommended, self.max_warehouses))
            
            # Average confidence, but prioritize adaptive silhouette confidence
            confidence = (
                adaptive_silhouette_result['confidence'] * weights['adaptive_silhouette'] +
                density_result['confidence'] * weights['density'] +
                coverage_result['confidence'] * weights['coverage']
            )
            
            return {
                "recommended_warehouses": int(recommended),
                "confidence": float(confidence),
                "method_details": {
                    "adaptive_silhouette_recommendation": int(adaptive_silhouette_result['recommended_warehouses']),
                    "density_recommendation": int(density_result['recommended_warehouses']),
                    "coverage_recommendation": int(coverage_result['recommended_warehouses']),
                    "weights": weights,
                    "weighted_sum": float(weighted_sum),
                    "primary_method": "adaptive_silhouette"
                }
            }
            
        except Exception as e:
            logger.error(f"Error in hybrid method: {e}")
            return {"recommended_warehouses": 2, "confidence": 0.0}
    
    def _find_elbow_point(self, inertias: list) -> int:
        """Find the elbow point in the inertia curve"""
        if len(inertias) < 3:
            return 1
        
        # Calculate second derivative (rate of change of rate of change)
        diffs = np.diff(inertias)
        diffs2 = np.diff(diffs)
        
        # Find the point where the second derivative is maximum
        elbow_idx = int(np.argmax(diffs2)) + 2  # +2 because of Double diff
        return min(elbow_idx, len(inertias))
    
    def _calculate_elbow_confidence(self, inertias: list, elbow_idx: int) -> float:
        """Calculate confidence in elbow point selection"""
        if len(inertias) < 3 or elbow_idx < 1:
            return 0.5
        
        # Calculate relative improvement at elbow point
        if elbow_idx < len(inertias) - 1:
            before_diff = inertias[elbow_idx - 1] - inertias[elbow_idx]
            after_diff = inertias[elbow_idx] - inertias[elbow_idx + 1]
            
            if after_diff > 0:
                ratio = before_diff / after_diff
                confidence = min(0.95, max(0.3, ratio / 5))  # Scale to 0.3-0.95
            else:
                confidence = 0.7
        else:
            confidence = 0.6
        
        return confidence
    
    def _assess_optimization_potential(self, stats: Dict[str, Any]) -> str:
        """Assess the potential for optimization"""
        total_orders = stats.get('total_orders', 0)
        density = stats.get('density', 0)
        std_distance = stats.get('std_distance_from_center', 0)
        avg_distance = stats.get('avg_distance_from_center', 0)
        
        # Score based on different factors
        volume_score = min(1.0, total_orders / 10000)  # More orders = more potential
        density_score = min(1.0, density / 1000)       # Higher density = more potential
        
        # Distribution score (more spread = more potential for optimization)
        distribution_score = 0.5
        if avg_distance > 0:
            coefficient_of_variation = std_distance / avg_distance
            distribution_score = min(1.0, coefficient_of_variation / 0.5)
        
        overall_score = (volume_score + density_score + distribution_score) / 3
        
        if overall_score > 0.7:
            return "high"
        elif overall_score > 0.4:
            return "medium"
        else:
            return "low"
    
    def _assess_complexity_level(self, total_orders: int) -> str:
        """Assess the complexity level of the optimization problem"""
        if total_orders < 1000:
            return "simple"
        elif total_orders < 10000:
            return "moderate"
        elif total_orders < 50000:
            return "complex"
        else:
            return "very_complex"
    
    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate the great circle distance between two points on Earth"""
        R = 6371  # Earth's radius in kilometers
        
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return R * c

# Global instance
warehouse_calculator = WarehouseCalculator()
