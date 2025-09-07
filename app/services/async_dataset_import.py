"""
Async Dataset Import Service
Enhanced with background processing and better error handling
"""

import asyncio
import pandas as pd
import logging
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import text
from app.models.core import Order
from app.core.config import get_settings

logger = logging.getLogger(__name__)

class AsyncDatasetImportService:
    """Async service for importing large CSV datasets with background processing"""
    
    def __init__(self):
        settings = get_settings()
        # Convert sync database URL to async
        async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
        
        self.async_engine = create_async_engine(
            async_url,
            echo=settings.database_echo,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20
        )
        
        self.AsyncSessionLocal = async_sessionmaker(
            self.async_engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
    
    async def validate_csv_content(self, file_path: str) -> Dict[str, Any]:
        """Validate CSV file structure and content"""
        try:
            # Read CSV asynchronously (using thread pool)
            loop = asyncio.get_event_loop()
            df = await loop.run_in_executor(None, pd.read_csv, file_path)
            
            required_columns = ['lat', 'lng']
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                return {
                    "valid": False,
                    "error": f"Missing required columns: {missing_columns}",
                    "available_columns": list(df.columns)
                }
            
            # Check for data quality issues
            null_coords = df[['lat', 'lng']].isnull().any(axis=1).sum()
            total_rows = len(df)
            
            # Convert sample data to handle numpy types
            sample_df = df.head(3)
            sample_data = []
            for _, row in sample_df.iterrows():
                record = {}
                for col in sample_df.columns:
                    value = row[col]
                    # Convert numpy types to Python native types
                    if pd.isna(value):
                        record[col] = None
                    elif hasattr(value, 'item'):  # numpy scalar
                        record[col] = value.item()
                    else:
                        record[col] = value
                sample_data.append(record)
            
            return {
                "valid": True,
                "total_rows": int(total_rows),
                "null_coordinates": int(null_coords),
                "columns": list(df.columns),
                "sample_data": sample_data
            }
            
        except Exception as e:
            logger.error(f"CSV validation error: {e}")
            return {
                "valid": False,
                "error": str(e)
            }
    
    async def import_csv_data_async(
        self,
        file_path: str,
        clear_existing: bool = True,
        batch_size: int = 500,
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Import CSV data asynchronously with progress tracking
        """
        try:
            # Load CSV in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            df = await loop.run_in_executor(None, pd.read_csv, file_path)
            
            logger.info(f"Starting async import of {len(df)} records")
            
            async with self.AsyncSessionLocal() as db:
                # Clear existing data if requested
                if clear_existing:
                    await db.execute(text("DELETE FROM orders"))
                    await db.commit()
                    logger.info("Existing orders cleared")
                
                # Process in batches
                total_imported = 0
                total_skipped = 0
                all_errors = []
                
                total_batches = (len(df) + batch_size - 1) // batch_size
                
                for batch_idx in range(0, len(df), batch_size):
                    batch_df = df.iloc[batch_idx:batch_idx + batch_size].copy()
                    
                    # Report progress
                    current_batch = batch_idx // batch_size + 1
                    if progress_callback:
                        await progress_callback(current_batch, total_batches, total_imported)
                    
                    # Import batch
                    batch_result = await self._import_batch_async(db, batch_df, batch_idx)
                    
                    total_imported += batch_result["imported"]
                    total_skipped += batch_result["skipped"]
                    all_errors.extend(batch_result["errors"])
                    
                    # Commit after each batch
                    await db.commit()
                    
                    # Small delay to prevent overwhelming the database
                    await asyncio.sleep(0.01)
                
                logger.info(f"Async import completed: {total_imported} imported, {total_skipped} skipped")
                
                # Auto-detect cities for imported orders
                if total_imported > 0:
                    logger.info("Starting city detection for imported orders...")
                    await self._auto_detect_cities_async(db)
                
                return {
                    "imported": total_imported,
                    "skipped": total_skipped,
                    "errors": all_errors,
                    "total_records": len(df),
                    "success_rate": (total_imported / len(df)) * 100 if len(df) > 0 else 0
                }
                
        except Exception as e:
            logger.error(f"Async import error: {e}")
            return {
                "imported": 0,
                "skipped": 0,
                "errors": [f"Import failed: {str(e)}"],
                "total_records": 0,
                "success_rate": 0
            }
    
    async def _import_batch_async(
        self,
        db: AsyncSession,
        batch_df: pd.DataFrame,
        batch_start_idx: int
    ) -> Dict[str, Any]:
        """Import a batch of records asynchronously"""
        try:
            orders_to_insert = []
            skipped_count = 0
            batch_errors = []
            
            for idx, row in batch_df.iterrows():
                try:
                    # Validate coordinates
                    if pd.isna(row['lat']) or pd.isna(row['lng']):
                        skipped_count += 1
                        continue
                    
                    # Handle timestamp conversion
                    timestamp_value = datetime.utcnow()
                    
                    # Try to get timestamp from various columns
                    for ts_col in ['delivery_timestamp', 'delivery_timestamp_str', 
                                 'pickup_timestamp', 'pickup_timestamp_str']:
                        if ts_col in row and pd.notna(row[ts_col]):
                            try:
                                if isinstance(row[ts_col], str):
                                    timestamp_value = pd.to_datetime(row[ts_col])
                                else:
                                    timestamp_value = row[ts_col]
                                break
                            except:
                                continue
                    
                    # Create order object
                    # Get city name from data if available
                    city_name = "Unknown"
                    if 'city' in row and row['city']:
                        city_name = str(row['city']).strip()
                    elif 'region' in row and row['region']:
                        city_name = str(row['region']).strip()
                    
                    order = Order(
                        ts=timestamp_value,
                        lat=float(row['lat']),
                        lon=float(row['lng']),
                        geom=f"POINT({row['lng']} {row['lat']})",
                        detected_city=city_name
                    )
                    
                    orders_to_insert.append(order)
                    
                except Exception as e:
                    row_number = int(idx) if isinstance(idx, (int, float)) else batch_start_idx
                    batch_errors.append(f"Row {row_number}: {str(e)}")
                    skipped_count += 1
            
            # Bulk insert using async session
            if orders_to_insert:
                db.add_all(orders_to_insert)
                await db.flush()  # Flush to get any constraint violations
            
            return {
                "imported": len(orders_to_insert),
                "skipped": skipped_count,
                "errors": batch_errors
            }
            
        except Exception as e:
            await db.rollback()
            logger.warning(f"Batch import failed, trying individual records: {e}")
            
            # Fallback to individual record processing
            return await self._import_batch_individually_async(db, batch_df, batch_start_idx)
    
    async def _import_batch_individually_async(
        self,
        db: AsyncSession,
        batch_df: pd.DataFrame,
        batch_start_idx: int
    ) -> Dict[str, Any]:
        """Import records individually when batch import fails"""
        individual_imported = 0
        individual_skipped = 0
        individual_errors = []
        
        for idx, row in batch_df.iterrows():
            try:
                row_number = int(idx) if isinstance(idx, (int, float)) else batch_start_idx
                result = await self._import_single_record_async(db, row, row_number)
                individual_imported += result["imported"]
                individual_skipped += result["skipped"]
                individual_errors.extend(result["errors"])
                
                # Commit each record individually for isolation
                await db.commit()
                
            except Exception as e:
                await db.rollback()
                row_number = int(idx) if isinstance(idx, (int, float)) else batch_start_idx
                individual_errors.append(f"Individual record {row_number}: {str(e)}")
                individual_skipped += 1
        
        return {
            "imported": individual_imported,
            "skipped": individual_skipped,
            "errors": individual_errors
        }
    
    async def _import_single_record_async(
        self,
        db: AsyncSession,
        row: pd.Series,
        row_idx: int
    ) -> Dict[str, Any]:
        """Import a single record with its own transaction"""
        try:
            # Validate coordinates
            if pd.isna(row['lat']) or pd.isna(row['lng']):
                return {
                    "imported": 0,
                    "skipped": 1,
                    "errors": [f"Invalid coordinates in row {row_idx}"]
                }
            
            # Handle timestamp conversion
            timestamp_value = datetime.utcnow()
            
            for ts_col in ['delivery_timestamp', 'delivery_timestamp_str', 
                         'pickup_timestamp', 'pickup_timestamp_str']:
                if ts_col in row and pd.notna(row[ts_col]):
                    try:
                        if isinstance(row[ts_col], str):
                            timestamp_value = pd.to_datetime(row[ts_col])
                        else:
                            timestamp_value = row[ts_col]
                        break
                    except:
                        continue
            
            # Create order
            # Get city name from data if available
            city_name = "Unknown"
            if 'city' in row and row['city']:
                city_name = str(row['city']).strip()
            elif 'region' in row and row['region']:
                city_name = str(row['region']).strip()
            
            order = Order(
                ts=timestamp_value,
                lat=float(row['lat']),
                lon=float(row['lng']),
                geom=f"POINT({row['lng']} {row['lat']})",
                detected_city=city_name
            )
            
            db.add(order)
            await db.flush()
            
            return {
                "imported": 1,
                "skipped": 0,
                "errors": []
            }
            
        except Exception as e:
            await db.rollback()
            return {
                "imported": 0,
                "skipped": 1,
                "errors": [f"Row {row_idx} import error: {str(e)}"]
            }
    
    async def get_import_status(self) -> Dict[str, Any]:
        """Get current database status"""
        try:
            async with self.AsyncSessionLocal() as db:
                # Count total orders
                result = await db.execute(text("SELECT COUNT(*) as count FROM orders"))
                total_orders = result.scalar()
                
                # Get recent orders
                recent_result = await db.execute(
                    text("SELECT COUNT(*) as count FROM orders WHERE ts >= NOW() - INTERVAL '1 hour'")
                )
                recent_orders = recent_result.scalar()
                
                return {
                    "total_orders": total_orders,
                    "recent_orders": recent_orders,
                    "status": "healthy"
                }
                
        except Exception as e:
            logger.error(f"Status check error: {e}")
            return {
                "total_orders": 0,
                "recent_orders": 0,
                "status": f"error: {str(e)}"
            }
    
    async def _auto_detect_cities_async(self, db: AsyncSession) -> None:
        """Match detected_city names to actual city_id from cities table"""
        try:
            # First, try to match detected_city names to existing cities
            match_query = text("""
                UPDATE orders 
                SET city_id = c.id
                FROM cities c
                WHERE orders.city_id IS NULL 
                AND LOWER(orders.detected_city) = LOWER(c.name)
                AND orders.detected_city IS NOT NULL
                AND orders.detected_city != 'Unknown'
            """)
            
            result = await db.execute(match_query)
            
            # For orders that still don't have city_id, try geographic detection
            geo_detect_query = text("""
                UPDATE orders 
                SET city_id = subquery.city_id,
                    detected_city = subquery.city_name
                FROM (
                    SELECT 
                        o.id as order_id,
                        d.city_id,
                        d.city_name
                    FROM orders o
                    CROSS JOIN LATERAL detect_city_from_coordinates(o.lat, o.lon) d
                    WHERE o.city_id IS NULL 
                    AND (o.detected_city = 'Unknown' OR o.detected_city IS NULL)
                    AND d.confidence > 0.5
                ) subquery
                WHERE orders.id = subquery.order_id
            """)
            
            await db.execute(geo_detect_query)
            await db.commit()
            
            logger.info("City matching and detection completed for imported orders")
            
        except Exception as e:
            logger.error(f"City detection error: {e}")
            await db.rollback()
    
    async def close(self):
        """Close async engine"""
        await self.async_engine.dispose()
