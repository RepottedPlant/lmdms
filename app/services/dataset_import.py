"""
Dataset Import Service
Handles CSV dataset import and database operations
"""
import pandas as pd
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text, func
import uuid
from datetime import datetime
import io

from app.db.session import get_async_db
from app.models.core import Order

logger = logging.getLogger(__name__)

class DatasetImportService:
    """Service for importing CSV datasets into the database"""
    
    def __init__(self):
        self.required_columns = ['order_id', 'lng', 'lat']
        self.optional_columns = [
            'region_id', 'city', 'courier_id', 'aoi_id', 'aoi_type',
            'delivery_timestamp', 'pickup_timestamp', 'delivery_timestamp_str',
            'pickup_timestamp_str', 'accept_time', 'delivery_time'
        ]
    
    def validate_csv_structure(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Validate CSV structure and content
        
        Args:
            df: Pandas DataFrame from CSV
            
        Returns:
            Dict with validation results
        """
        try:
            validation_result = {
                "valid": True,
                "errors": [],
                "warnings": [],
                "info": {
                    "total_rows": len(df),
                    "total_columns": len(df.columns),
                    "columns": list(df.columns)
                }
            }
            
            # Check required columns
            missing_required = []
            for col in self.required_columns:
                if col not in df.columns:
                    missing_required.append(col)
            
            if missing_required:
                validation_result["valid"] = False
                validation_result["errors"].append(
                    f"Missing required columns: {', '.join(missing_required)}"
                )
                return validation_result
            
            # Check data types and values
            # Validate coordinates
            if 'lat' in df.columns:
                invalid_lat = df[(df['lat'] < -90) | (df['lat'] > 90)].index
                if len(invalid_lat) > 0:
                    validation_result["errors"].append(
                        f"Invalid latitude values found in {len(invalid_lat)} rows"
                    )
                    validation_result["valid"] = False
            
            if 'lng' in df.columns:
                invalid_lng = df[(df['lng'] < -180) | (df['lng'] > 180)].index
                if len(invalid_lng) > 0:
                    validation_result["errors"].append(
                        f"Invalid longitude values found in {len(invalid_lng)} rows"
                    )
                    validation_result["valid"] = False
            
            # Check for duplicate order_ids
            if 'order_id' in df.columns:
                duplicates = df[df.duplicated('order_id', keep=False)]
                if len(duplicates) > 0:
                    validation_result["warnings"].append(
                        f"Found {len(duplicates)} duplicate order_ids - duplicates will be skipped"
                    )
            
            # Check for null values in critical columns
            for col in self.required_columns:
                if col in df.columns:
                    null_count = df[col].isnull().sum()
                    if null_count > 0:
                        validation_result["warnings"].append(
                            f"Found {null_count} null values in {col} - these rows will be skipped"
                        )
            
            # Data quality checks
            if len(df) == 0:
                validation_result["valid"] = False
                validation_result["errors"].append("CSV file is empty")
            
            if len(df) > 100000:
                validation_result["warnings"].append(
                    f"Large dataset ({len(df):,} rows) - import may take several minutes"
                )
            
            # Geographic bounds check
            if validation_result["valid"] and 'lat' in df.columns and 'lng' in df.columns:
                lat_range = df['lat'].max() - df['lat'].min()
                lng_range = df['lng'].max() - df['lng'].min()
                
                # Calculate proper geographic area in km² using Haversine distance
                from geopy.distance import geodesic
                min_lat = float(df['lat'].min())
                max_lat = float(df['lat'].max())
                min_lng = float(df['lng'].min())
                max_lng = float(df['lng'].max())
                center_lat = (min_lat + max_lat) / 2
                center_lng = (min_lng + max_lng) / 2
                
                # Calculate width (longitude) at the center latitude
                width_km = geodesic(
                    (center_lat, min_lng), 
                    (center_lat, max_lng)
                ).kilometers
                
                # Calculate height (latitude) 
                height_km = geodesic(
                    (min_lat, center_lng),
                    (max_lat, center_lng)
                ).kilometers
                
                geographic_area = width_km * height_km  # km²
                
                validation_result["info"]["geographic_bounds"] = {
                    "lat_min": min_lat,
                    "lat_max": max_lat,
                    "lng_min": min_lng,
                    "lng_max": max_lng,
                    "lat_range": float(lat_range),
                    "lng_range": float(lng_range),
                    "geographic_area": geographic_area
                }
                
                if lat_range > 50 or lng_range > 50:
                    validation_result["warnings"].append(
                        "Very large geographic area detected - ensure coordinates are correct"
                    )
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Error validating CSV structure: {e}")
            return {
                "valid": False,
                "errors": [f"Validation error: {str(e)}"],
                "warnings": [],
                "info": {}
            }
    
    def clear_existing_data(self, db: Session) -> Dict[str, Any]:
        """
        Clear all existing delivery orders from database
        
        Args:
            db: Database session
            
        Returns:
            Dict with operation results
        """
        try:
            # Get count before deletion
            count_before = db.query(Order).count()
            
            # Delete all records
            db.execute(text("DELETE FROM orders"))
            db.commit()
            
            # Reset auto-increment (PostgreSQL)
            try:
                db.execute(text("ALTER SEQUENCE orders_id_seq RESTART WITH 1"))
                db.commit()
            except Exception:
                # Fallback for other databases or if sequence doesn't exist
                pass
            
            logger.info(f"Cleared {count_before} existing delivery orders")
            
            return {
                "success": True,
                "records_cleared": count_before,
                "message": f"Successfully cleared {count_before:,} existing records"
            }
            
        except Exception as e:
            logger.error(f"Error clearing existing data: {e}")
            db.rollback()
            return {
                "success": False,
                "records_cleared": 0,
                "error": str(e)
            }
    
    def import_csv_data(
        self,
        db: Session,
        df: pd.DataFrame,
        clear_existing: bool = True,
        batch_size: int = 1000
    ) -> Dict[str, Any]:
        """
        Import CSV data into database
        
        Args:
            db: Database session
            df: Pandas DataFrame with validated data
            clear_existing: Whether to clear existing data first
            batch_size: Number of records to process per batch
            
        Returns:
            Dict with import results
        """
        try:
            import_result = {
                "success": False,
                "records_imported": 0,
                "records_skipped": 0,
                "records_cleared": 0,
                "errors": [],
                "warnings": []
            }
            
            # Clear existing data if requested
            if clear_existing:
                clear_result = self.clear_existing_data(db)
                if clear_result["success"]:
                    import_result["records_cleared"] = clear_result["records_cleared"]
                else:
                    import_result["errors"].append(f"Failed to clear data: {clear_result.get('error')}")
                    return import_result
            
            # Prepare data
            df_clean = self._prepare_data_for_import(df)
            logger.info(f"Data preparation complete: {len(df_clean)} records ready for import (from {len(df)} original)")
            
            if len(df_clean) == 0:
                import_result["errors"].append("No valid records to import after data cleaning")
                return import_result
            
            # Import in batches with transaction safety
            total_records = len(df_clean)
            imported = 0
            skipped = 0
            
            for i in range(0, total_records, batch_size):
                batch_df = df_clean.iloc[i:i + batch_size]
                batch_number = i // batch_size + 1
                
                try:
                    batch_result = self._import_batch(db, batch_df)
                    
                    imported += batch_result["imported"]
                    skipped += batch_result["skipped"]
                    
                    if batch_result["errors"]:
                        import_result["warnings"].extend(batch_result["errors"])
                    
                    # Log progress for large imports
                    if total_records > 5000:
                        progress = (i + len(batch_df)) / total_records * 100
                        logger.info(f"Import progress: {progress:.1f}% ({imported:,} imported, {skipped:,} skipped)")
                        
                except Exception as e:
                    # If a batch fails completely, try to process records individually
                    logger.error(f"Batch {batch_number} failed at records {i}-{i+batch_size}: {e}")
                    db.rollback()
                    
                    # Try processing failed batch records individually
                    logger.info(f"Attempting individual record processing for batch {batch_number}")
                    individual_imported = 0
                    individual_skipped = 0
                    
                    for idx, row in batch_df.iterrows():
                        try:
                            # Create a fresh database session for each individual record
                            # to avoid transaction state issues
                            single_row_df = pd.DataFrame([row])
                            
                            # Process individual record with its own transaction
                            row_number = int(idx) if isinstance(idx, (int, float)) else 0
                            single_result = self._import_single_record(db, row, row_number)
                            individual_imported += single_result["imported"]
                            individual_skipped += single_result["skipped"]
                            
                        except Exception as single_error:
                            logger.warning(f"Individual record {idx} failed: {single_error}")
                            db.rollback()  # Ensure clean state for next record
                            individual_skipped += 1
                            continue
                    
                    imported += individual_imported
                    skipped += individual_skipped
                    
                    import_result["warnings"].append(
                        f"Batch {batch_number} failed, processed individually: "
                        f"{individual_imported} imported, {individual_skipped} skipped"
                    )
                    
                    logger.info(f"Batch {batch_number} recovery: {individual_imported} imported, {individual_skipped} skipped")
                    continue
            
            # No final commit needed as each batch commits itself
            
            import_result.update({
                "success": True,
                "records_imported": imported,
                "records_skipped": skipped,
                "total_processed": imported + skipped
            })
            
            logger.info(f"Import completed: {imported:,} imported, {skipped:,} skipped")
            
            return import_result
            
        except Exception as e:
            logger.error(f"Error importing CSV data: {e}")
            db.rollback()
            return {
                "success": False,
                "records_imported": 0,
                "records_skipped": 0,
                "records_cleared": 0,
                "errors": [str(e)],
                "warnings": []
            }
    
    def _prepare_data_for_import(self, df: pd.DataFrame) -> pd.DataFrame:
        """Prepare and clean data for import"""
        try:
            df_clean = df.copy()
            
            # Remove duplicates based on order_id
            if 'order_id' in df_clean.columns:
                initial_count = len(df_clean)
                df_clean = df_clean.drop_duplicates(subset=['order_id'], keep='first')
                if len(df_clean) < initial_count:
                    logger.info(f"Removed {initial_count - len(df_clean)} duplicate order_ids")
            
            # Remove rows with null required fields
            for col in self.required_columns:
                if col in df_clean.columns:
                    initial_count = len(df_clean)
                    df_clean = df_clean.dropna(subset=[col])
                    if len(df_clean) < initial_count:
                        logger.info(f"Removed {initial_count - len(df_clean)} rows with null {col}")
            
            # Validate coordinate ranges
            if 'lat' in df_clean.columns and 'lng' in df_clean.columns:
                initial_count = len(df_clean)
                df_clean = df_clean[
                    (df_clean['lat'] >= -90) & (df_clean['lat'] <= 90) &
                    (df_clean['lng'] >= -180) & (df_clean['lng'] <= 180)
                ]
                if len(df_clean) < initial_count:
                    logger.info(f"Removed {initial_count - len(df_clean)} rows with invalid coordinates")
            
            # Handle timestamp columns
            timestamp_columns = ['delivery_timestamp', 'pickup_timestamp']
            for col in timestamp_columns:
                if col in df_clean.columns:
                    df_clean[col] = pd.to_datetime(df_clean[col], errors='coerce')
            
            # Convert string timestamps if available
            if 'delivery_timestamp_str' in df_clean.columns and 'delivery_timestamp' not in df_clean.columns:
                df_clean['delivery_timestamp'] = pd.to_datetime(df_clean['delivery_timestamp_str'], errors='coerce')
            
            if 'pickup_timestamp_str' in df_clean.columns and 'pickup_timestamp' not in df_clean.columns:
                df_clean['pickup_timestamp'] = pd.to_datetime(df_clean['pickup_timestamp_str'], errors='coerce')
            
            # Ensure order_id is string
            if 'order_id' in df_clean.columns:
                df_clean['order_id'] = df_clean['order_id'].astype(str)
            
            # Fill missing optional fields with defaults
            if 'city' not in df_clean.columns:
                df_clean['city'] = 'Unknown'
            if 'region_id' not in df_clean.columns:
                df_clean['region_id'] = 0
                
            return df_clean
            
        except Exception as e:
            logger.error(f"Error preparing data: {e}")
            return pd.DataFrame()
    
    def _import_batch(self, db: Session, batch_df: pd.DataFrame) -> Dict[str, Any]:
        """Import a batch of records with proper transaction handling"""
        try:
            imported = 0
            skipped = 0
            errors = []
            
            logger.info(f"Processing batch with {len(batch_df)} records")
            
            # Prepare batch data for bulk insert
            orders_to_insert = []
            
            for idx, row in batch_df.iterrows():
                try:
                    # Validate row data
                    if pd.isna(row['lat']) or pd.isna(row['lng']):
                        errors.append(f"Invalid coordinates in row {idx}: lat={row['lat']}, lng={row['lng']}")
                        skipped += 1
                        continue
                    
                    # Handle timestamp conversion more safely
                    timestamp_value = datetime.utcnow()  # Default
                    
                    # Try to get timestamp from various columns
                    for ts_col in ['delivery_timestamp', 'delivery_timestamp_str', 'pickup_timestamp', 'pickup_timestamp_str']:
                        if ts_col in row and pd.notna(row[ts_col]):
                            try:
                                if isinstance(row[ts_col], str):
                                    timestamp_value = pd.to_datetime(row[ts_col])
                                else:
                                    timestamp_value = row[ts_col]
                                break
                            except:
                                continue
                    
                    # Create order data dictionary for bulk insert
                    order_data = {
                        'id': uuid.uuid4(),
                        'ts': timestamp_value,
                        'lat': float(row['lat']),
                        'lon': float(row['lng']),
                        'geom': f"POINT({row['lng']} {row['lat']})",
                        'weight': None,
                        'volume': None,
                        'address': None,
                        'customer_name': None,
                        'phone': None,
                        'notes': None,
                        'created_at': datetime.utcnow(),
                        'updated_at': datetime.utcnow()
                    }
                    
                    orders_to_insert.append(order_data)
                    imported += 1
                    
                except Exception as e:
                    errors.append(f"Error preparing row {idx}: {str(e)}")
                    skipped += 1
                    logger.warning(f"Failed to prepare row {idx}: {e}")
                    continue
            
            # Bulk insert using SQLAlchemy Core for better performance
            if orders_to_insert:
                try:
                    # Use bulk insert with better transaction handling
                    from sqlalchemy import insert
                    stmt = insert(Order.__table__).values(orders_to_insert)
                    result = db.execute(stmt)
                    db.commit()
                    logger.info(f"Successfully imported batch of {len(orders_to_insert)} records (prepared: {imported}, skipped: {skipped})")
                except Exception as e:
                    db.rollback()
                    logger.error(f"Batch insert failed with {len(orders_to_insert)} records: {e}")
                    return {
                        "imported": 0,
                        "skipped": len(batch_df),
                        "errors": [f"Batch import error: {str(e)}"]
                    }
            else:
                logger.warning(f"No records to insert in this batch (skipped: {skipped})")
                return {
                    "imported": 0,
                    "skipped": skipped,
                    "errors": errors
                }
            
            return {
                "imported": len(orders_to_insert),  # Use actual inserted count
                "skipped": skipped,
                "errors": errors
            }
            
        except Exception as e:
            db.rollback()
            logger.error(f"Batch processing error: {e}")
            return {
                "imported": 0,
                "skipped": len(batch_df),
                "errors": [f"Batch import error: {str(e)}"]
            }
    
    def _import_single_record(self, db: Session, row: pd.Series, row_idx: int) -> Dict[str, Any]:
        """Import a single record with its own transaction"""
        try:
            # Validate row data
            if pd.isna(row['lat']) or pd.isna(row['lng']):
                return {
                    "imported": 0,
                    "skipped": 1,
                    "errors": [f"Invalid coordinates in row {row_idx}"]
                }
            
            # Handle timestamp conversion safely
            timestamp_value = datetime.utcnow()  # Default
            
            # Try to get timestamp from various columns
            for ts_col in ['delivery_timestamp', 'delivery_timestamp_str', 'pickup_timestamp', 'pickup_timestamp_str']:
                if ts_col in row and pd.notna(row[ts_col]):
                    try:
                        if isinstance(row[ts_col], str):
                            timestamp_value = pd.to_datetime(row[ts_col])
                        else:
                            timestamp_value = row[ts_col]
                        break
                    except:
                        continue
            
            # Create the order
            order = Order(
                ts=timestamp_value,
                lat=float(row['lat']),
                lon=float(row['lng']),
                geom=f"POINT({row['lng']} {row['lat']})"
            )
            
            # Add and commit in its own transaction
            db.add(order)
            db.commit()
            
            return {
                "imported": 1,
                "skipped": 0,
                "errors": []
            }
            
        except Exception as e:
            db.rollback()
            logger.warning(f"Single record import failed for row {row_idx}: {e}")
            return {
                "imported": 0,
                "skipped": 1,
                "errors": [f"Row {row_idx} import error: {str(e)}"]
            }
    
    def get_import_status(self, db: Session) -> Dict[str, Any]:
        """Get current database status for import operations"""
        try:
            total_orders = db.query(Order).count()
            
            if total_orders > 0:
                # Get sample data
                sample = db.query(Order).limit(5).all()
                
                # Get date range
                date_query = db.query(
                    func.min(Order.ts),
                    func.max(Order.ts)
                ).first()
                
                # Get geographic bounds
                bounds_query = db.query(
                    func.min(Order.lat),
                    func.max(Order.lat),
                    func.min(Order.lon),
                    func.max(Order.lon)
                ).first()
                
                # Calculate proper geographic area in km²
                geographic_area = 0
                if bounds_query and bounds_query[0] is not None:
                    from geopy.distance import geodesic
                    min_lat = float(bounds_query[0])
                    max_lat = float(bounds_query[1])
                    min_lng = float(bounds_query[2])
                    max_lng = float(bounds_query[3])
                    center_lat = (min_lat + max_lat) / 2
                    center_lng = (min_lng + max_lng) / 2
                    
                    # Calculate width (longitude) at the center latitude
                    width_km = geodesic(
                        (center_lat, min_lng), 
                        (center_lat, max_lng)
                    ).kilometers
                    
                    # Calculate height (latitude) 
                    height_km = geodesic(
                        (min_lat, center_lng),
                        (max_lat, center_lng)
                    ).kilometers
                    
                    geographic_area = width_km * height_km  # km²

                return {
                    "total_orders": total_orders,
                    "has_data": True,
                    "date_range": {
                        "earliest": date_query[0].isoformat() if date_query and date_query[0] else None,
                        "latest": date_query[1].isoformat() if date_query and date_query[1] else None
                    },
                    "geographic_bounds": {
                        "lat_min": float(bounds_query[0]) if bounds_query and bounds_query[0] else None,
                        "lat_max": float(bounds_query[1]) if bounds_query and bounds_query[1] else None,
                        "lng_min": float(bounds_query[2]) if bounds_query and bounds_query[2] else None,
                        "lng_max": float(bounds_query[3]) if bounds_query and bounds_query[3] else None,
                        "geographic_area": geographic_area
                    },
                    "sample_data": [
                        {
                            "id": str(order.id),
                            "lat": order.lat,
                            "lon": order.lon,
                            "ts": order.ts.isoformat() if order.ts else None
                        } for order in sample
                    ]
                }
            else:
                return {
                    "total_orders": 0,
                    "has_data": False,
                    "message": "No data in database"
                }
                
        except Exception as e:
            logger.error(f"Error getting import status: {e}")
            return {
                "total_orders": 0,
                "has_data": False,
                "error": str(e)
            }

# Global instance
dataset_import_service = DatasetImportService()
