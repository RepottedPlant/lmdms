"""
Order service layer - business logic for order operations
"""
from typing import List, Optional, Tuple
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import text, func, and_
from datetime import datetime
import json

from app.models.core import Order
from app.schemas.orders import OrderCreate, OrderUpdate, OrderSearchParams


class OrderService:
    """Service class for order operations"""
    
    @staticmethod
    def get_orders(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        search_params: Optional[OrderSearchParams] = None
    ) -> Tuple[List[Order], int]:
        """
        Get orders with optional filtering and pagination
        Returns (orders, total_count)
        """
        query = db.query(Order)
        
        # Apply filters if search params provided
        if search_params:
            if search_params.start_date:
                query = query.filter(Order.ts >= search_params.start_date)
            if search_params.end_date:
                query = query.filter(Order.ts <= search_params.end_date)
                
            # Geospatial search - find orders within radius
            if all([search_params.lat, search_params.lon, search_params.radius_km]):
                # Use PostGIS to find orders within radius (in meters)
                radius_meters = search_params.radius_km * 1000
                query = query.filter(
                    text(f"ST_DWithin(geom, ST_GeogFromText('POINT({search_params.lon} {search_params.lat})'), :radius)")
                ).params(radius=radius_meters)
        
        # Get total count before pagination
        total = query.count()
        
        # Apply pagination and ordering
        orders = query.order_by(Order.ts.desc()).offset(skip).limit(limit).all()
        
        return orders, total
    
    @staticmethod
    def get_order_by_id(db: Session, order_id: UUID) -> Optional[Order]:
        """Get a single order by ID"""
        return db.query(Order).filter(Order.id == order_id).first()
    
    @staticmethod
    def create_order(db: Session, order_data: OrderCreate) -> Order:
        """Create a new order"""
        # Create the order object
        db_order = Order(
            ts=order_data.ts,
            lat=order_data.lat,
            lon=order_data.lon,
            weight=order_data.weight,
            volume=order_data.volume,
            address=order_data.address,
            customer_name=order_data.customer_name,
            phone=order_data.phone,
            notes=order_data.notes
        )
        
        # Add to session
        db.add(db_order)
        db.flush()  # Flush to get the ID before setting geometry
        
        # Update geometry using PostGIS
        db.execute(
            text("UPDATE orders SET geom = ST_GeogFromText('POINT(' || :lon || ' ' || :lat || ')') WHERE id = :order_id"),
            {"order_id": str(db_order.id), "lon": order_data.lon, "lat": order_data.lat}
        )
        
        db.commit()
        db.refresh(db_order)
        return db_order
    
    @staticmethod
    def update_order(db: Session, order_id: UUID, order_data: OrderUpdate) -> Optional[Order]:
        """Update an existing order"""
        db_order = db.query(Order).filter(Order.id == order_id).first()
        if not db_order:
            return None
        
        # Update only provided fields
        update_data = order_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_order, field, value)
        
        # If lat/lon updated, update geometry
        if 'lat' in update_data or 'lon' in update_data:
            db.execute(
                text("UPDATE orders SET geom = ST_GeogFromText('POINT(' || :lon || ' ' || :lat || ')') WHERE id = :order_id"),
                {"order_id": str(order_id), "lon": db_order.lon, "lat": db_order.lat}
            )
        
        db.commit()
        db.refresh(db_order)
        return db_order
    
    @staticmethod
    def delete_order(db: Session, order_id: UUID) -> bool:
        """Delete an order"""
        db_order = db.query(Order).filter(Order.id == order_id).first()
        if not db_order:
            return False
        
        db.delete(db_order)
        db.commit()
        return True
    
    @staticmethod
    def get_orders_within_radius(
        db: Session,
        center_lat: float,
        center_lon: float,
        radius_km: float,
        limit: int = 100
    ) -> List[Order]:
        """Get orders within a specific radius of a point"""
        radius_meters = radius_km * 1000
        
        # Use PostGIS ST_DWithin for efficient spatial query
        query = db.query(Order).filter(
            text("ST_DWithin(geom, ST_GeogFromText('POINT(' || :lon || ' ' || :lat || ')'), :radius)")
        ).params(lat=center_lat, lon=center_lon, radius=radius_meters).order_by(Order.ts.desc()).limit(limit)
        
        return query.all()
    
    @staticmethod
    def get_geospatial_stats(db: Session) -> dict:
        """Get comprehensive statistics about the orders including vehicle recommendation data"""
        from sqlalchemy import func, text
        
        # Basic counts and date range
        total_count = db.query(Order).count()
        
        if total_count == 0:
            return {
                "total_orders": 0,
                "date_range": {"min": None, "max": None},
                "geographic_bounds": {"min_lat": 0, "max_lat": 0, "min_lon": 0, "max_lon": 0},
                "avg_weight_kg": None,
                "avg_volume_m3": None,
                "weight_std_dev": None,
                "volume_std_dev": None,
                "orders_per_day": None,
                "peak_day_orders": None,
                "min_day_orders": None,
                "total_weight_kg": None,
                "total_volume_m3": None
            }
        
        # Date range
        date_stats = db.query(
            func.min(Order.ts).label('min_date'),
            func.max(Order.ts).label('max_date')
        ).first()
        
        # Geographic bounds
        geo_stats = db.query(
            func.min(Order.lat).label('min_lat'),
            func.max(Order.lat).label('max_lat'),
            func.min(Order.lon).label('min_lon'),
            func.max(Order.lon).label('max_lon')
        ).first()
        
        # Weight and volume statistics
        weight_volume_stats = db.query(
            func.avg(Order.weight).label('avg_weight'),
            func.avg(Order.volume).label('avg_volume'),
            func.stddev(Order.weight).label('weight_std'),
            func.stddev(Order.volume).label('volume_std'),
            func.sum(Order.weight).label('total_weight'),
            func.sum(Order.volume).label('total_volume')
        ).filter(
            Order.weight.isnot(None),
            Order.volume.isnot(None)
        ).first()
        
        # Daily order statistics
        daily_stats = None
        orders_per_day = None
        peak_day_orders = None
        min_day_orders = None
        
        if date_stats and date_stats.min_date and date_stats.max_date:
            # Calculate daily order counts
            daily_counts = db.query(
                func.date(Order.ts).label('order_date'),
                func.count(Order.id).label('daily_count')
            ).filter(
                Order.ts.isnot(None)
            ).group_by(
                func.date(Order.ts)
            ).subquery()
            
            # Get daily statistics
            daily_stats = db.query(
                func.avg(daily_counts.c.daily_count).label('avg_per_day'),
                func.max(daily_counts.c.daily_count).label('max_per_day'),
                func.min(daily_counts.c.daily_count).label('min_per_day')
            ).first()
            
            if daily_stats:
                orders_per_day = float(daily_stats.avg_per_day) if daily_stats.avg_per_day else None
                peak_day_orders = int(daily_stats.max_per_day) if daily_stats.max_per_day else None
                min_day_orders = int(daily_stats.min_per_day) if daily_stats.min_per_day else None
        
        # Prepare result with all statistics
        result = {
            "total_orders": total_count,
            "date_range": {
                "min": date_stats.min_date if date_stats else None,
                "max": date_stats.max_date if date_stats else None
            },
            "geographic_bounds": {
                "min_lat": float(geo_stats.min_lat) if geo_stats and geo_stats.min_lat else 0,
                "max_lat": float(geo_stats.max_lat) if geo_stats and geo_stats.max_lat else 0,
                "min_lon": float(geo_stats.min_lon) if geo_stats and geo_stats.min_lon else 0,
                "max_lon": float(geo_stats.max_lon) if geo_stats and geo_stats.max_lon else 0
            },
            "orders_per_day": orders_per_day,
            "peak_day_orders": peak_day_orders,
            "min_day_orders": min_day_orders
        }
        
        # Add weight and volume statistics if available
        if weight_volume_stats:
            result.update({
                "avg_weight_kg": float(weight_volume_stats.avg_weight) if weight_volume_stats.avg_weight else None,
                "avg_volume_m3": float(weight_volume_stats.avg_volume) if weight_volume_stats.avg_volume else None,
                "weight_std_dev": float(weight_volume_stats.weight_std) if weight_volume_stats.weight_std else None,
                "volume_std_dev": float(weight_volume_stats.volume_std) if weight_volume_stats.volume_std else None,
                "total_weight_kg": float(weight_volume_stats.total_weight) if weight_volume_stats.total_weight else None,
                "total_volume_m3": float(weight_volume_stats.total_volume) if weight_volume_stats.total_volume else None
            })
        else:
            result.update({
                "avg_weight_kg": None,
                "avg_volume_m3": None,
                "weight_std_dev": None,
                "volume_std_dev": None,
                "total_weight_kg": None,
                "total_volume_m3": None
            })
        
        # Add weight and volume distributions for enhanced vehicle recommendations
        weight_distribution = OrderService.get_weight_distribution(db)
        volume_distribution = OrderService.get_volume_distribution(db)
        
        result.update({
            "weight_distribution": weight_distribution,
            "volume_distribution": volume_distribution
        })
        
        return result

    @staticmethod
    def get_weight_distribution(db: Session) -> dict:
        """Get weight distribution histogram for vehicle capacity planning"""
        from sqlalchemy import func, text
        
        # Define weight bins (in kg)
        weight_bins = [
            (0, 2), (2, 5), (5, 10), (10, 15), (15, 20), (20, 30), (30, 50), (50, float('inf'))
        ]
        
        distribution = {}
        total_orders = 0
        
        for min_weight, max_weight in weight_bins:
            if max_weight == float('inf'):
                count = db.query(Order).filter(
                    Order.weight >= min_weight,
                    Order.weight.isnot(None)
                ).count()
                bin_label = f"{min_weight}+ kg"
            else:
                count = db.query(Order).filter(
                    Order.weight >= min_weight,
                    Order.weight < max_weight,
                    Order.weight.isnot(None)
                ).count()
                bin_label = f"{min_weight}-{max_weight} kg"
            
            distribution[bin_label] = count
            total_orders += count
        
        # Calculate percentages
        percentages = {}
        for bin_label, count in distribution.items():
            percentages[bin_label] = (count / total_orders * 100) if total_orders > 0 else 0
        
        # Get weight percentiles for vehicle sizing
        weight_percentiles = {}
        if total_orders > 0:
            for percentile in [25, 50, 75, 90, 95]:
                # Calculate percentile using PostgreSQL
                result = db.execute(
                    text("SELECT percentile_cont(:p) WITHIN GROUP (ORDER BY weight) FROM orders WHERE weight IS NOT NULL"),
                    {"p": percentile / 100.0}
                ).scalar()
                weight_percentiles[f"p{percentile}"] = float(result) if result else None
        
        return {
            "bins": distribution,
            "percentages": percentages,
            "percentiles": weight_percentiles,
            "total_orders": total_orders
        }

    @staticmethod
    def get_volume_distribution(db: Session) -> dict:
        """Get volume distribution histogram for vehicle capacity planning"""
        from sqlalchemy import func, text
        
        # Define volume bins (in m³)
        volume_bins = [
            (0, 0.01), (0.01, 0.05), (0.05, 0.1), (0.1, 0.2), (0.2, 0.5), (0.5, 1.0), (1.0, float('inf'))
        ]
        
        distribution = {}
        total_orders = 0
        
        for min_volume, max_volume in volume_bins:
            if max_volume == float('inf'):
                count = db.query(Order).filter(
                    Order.volume >= min_volume,
                    Order.volume.isnot(None)
                ).count()
                bin_label = f"{min_volume}+ m³"
            else:
                count = db.query(Order).filter(
                    Order.volume >= min_volume,
                    Order.volume < max_volume,
                    Order.volume.isnot(None)
                ).count()
                bin_label = f"{min_volume}-{max_volume} m³"
            
            distribution[bin_label] = count
            total_orders += count
        
        # Calculate percentages
        percentages = {}
        for bin_label, count in distribution.items():
            percentages[bin_label] = (count / total_orders * 100) if total_orders > 0 else 0
        
        # Get volume percentiles for vehicle sizing
        volume_percentiles = {}
        if total_orders > 0:
            for percentile in [25, 50, 75, 90, 95]:
                # Calculate percentile using PostgreSQL
                result = db.execute(
                    text("SELECT percentile_cont(:p) WITHIN GROUP (ORDER BY volume) FROM orders WHERE volume IS NOT NULL"),
                    {"p": percentile / 100.0}
                ).scalar()
                volume_percentiles[f"p{percentile}"] = float(result) if result else None
        
        return {
            "bins": distribution,
            "percentages": percentages,
            "percentiles": volume_percentiles,
            "total_orders": total_orders
        }
