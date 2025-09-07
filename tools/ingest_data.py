"""
Data Ingestion Tool for Delivery Optimization System

This tool loads delivery order data from CSV files into the PostgreSQL database.
Supports the LaDe-D dataset format with proper geospatial data handling.
"""
import os
import pandas as pd
import psycopg2
from pathlib import Path
import logging
from datetime import datetime
import argparse
import sys

# Add the parent directory to the path to import app modules
sys.path.append(str(Path(__file__).parent.parent))
from app.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataIngestor:
    def __init__(self):
        self.settings = get_settings()
        
    def get_connection(self):
        """Get database connection"""
        # Parse the DATABASE_URL
        url = self.settings.database_url
        # postgresql://postgres:password@localhost:5433/delivery_opt
        parts = url.replace('postgresql://', '').split('/')
        db_name = parts[1]
        auth_host = parts[0].split('@')
        host_port = auth_host[1].split(':')
        user_pass = auth_host[0].split(':')
        
        return psycopg2.connect(
            host=host_port[0],
            port=int(host_port[1]),
            database=db_name,
            user=user_pass[0],
            password=user_pass[1]
        )
    
    def clear_orders(self):
        """Clear existing orders data"""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM orders;")
                conn.commit()
                logger.info("✅ Cleared existing orders data")
    
    def load_jilin_data(self, csv_path: str, limit: int = None):
        """Load Jilin delivery data from CSV"""
        logger.info(f"Loading Jilin data from: {csv_path}")
        
        # Read CSV
        df = pd.read_csv(csv_path)
        if limit:
            df = df.head(limit)
            logger.info(f"Limited to first {limit} records")
        
        logger.info(f"Found {len(df)} records to process")
        
        # Prepare data for insertion
        records = []
        for _, row in df.iterrows():
            # Convert timestamp strings to datetime objects
            delivery_time = pd.to_datetime(row['delivery_timestamp'])
            
            record = {
                'order_id': str(row['order_id']),
                'ts': delivery_time,
                'lat': float(row['lat']),
                'lon': float(row['lng']),
                'courier_id': str(row['courier_id']) if pd.notna(row['courier_id']) else None,
                'region_id': int(row['region_id']) if pd.notna(row['region_id']) else None,
                'city': row['city'],
                'aoi_id': int(row['aoi_id']) if pd.notna(row['aoi_id']) else None,
                'aoi_type': int(row['aoi_type']) if pd.notna(row['aoi_type']) else None
            }
            records.append(record)
        
        # Insert data
        self.insert_orders(records)
    
    def insert_orders(self, records):
        """Insert order records into database"""
        logger.info(f"Inserting {len(records)} orders...")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Insert records batch by batch
                batch_size = 1000
                total_inserted = 0
                
                for i in range(0, len(records), batch_size):
                    batch = records[i:i + batch_size]
                    
                    # Prepare batch insert
                    insert_sql = """
                        INSERT INTO orders (
                            ts, lat, lon, geom, notes
                        ) VALUES %s
                    """
                    
                    values = []
                    for record in batch:
                        # Create PostGIS point geometry
                        geom_value = f"ST_GeogFromText('POINT({record['lon']} {record['lat']})')"
                        
                        # Create notes with metadata
                        notes = {
                            'order_id': record['order_id'],
                            'courier_id': record['courier_id'],
                            'region_id': record['region_id'],
                            'city': record['city'],
                            'aoi_id': record['aoi_id'],
                            'aoi_type': record['aoi_type']
                        }
                        
                        values.append((
                            record['ts'],
                            record['lat'],
                            record['lon'],
                            geom_value,
                            str(notes).replace("'", '"')  # Convert to JSON-like string
                        ))
                    
                    # Execute batch insert with proper geometry handling
                    for value in values:
                        cur.execute("""
                            INSERT INTO orders (ts, lat, lon, geom, notes) 
                            VALUES (%s, %s, %s, ST_GeogFromText('POINT(%s %s)'), %s)
                        """, (value[0], value[1], value[2], value[2], value[1], value[4]))
                    
                    total_inserted += len(batch)
                    logger.info(f"Inserted {total_inserted}/{len(records)} records...")
                
                conn.commit()
                logger.info(f"✅ Successfully inserted {total_inserted} orders")
    
    def get_data_stats(self):
        """Get statistics about loaded data"""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Count total orders
                cur.execute("SELECT COUNT(*) FROM orders;")
                total_count = cur.fetchone()[0]
                
                # Get date range
                cur.execute("SELECT MIN(ts), MAX(ts) FROM orders;")
                date_range = cur.fetchone()
                
                # Get spatial extent
                cur.execute("""
                    SELECT 
                        MIN(lat) as min_lat, MAX(lat) as max_lat,
                        MIN(lon) as min_lon, MAX(lon) as max_lon
                    FROM orders;
                """)
                spatial_extent = cur.fetchone()
                
                print(f"\n📊 Data Statistics:")
                print(f"Total Orders: {total_count:,}")
                if date_range[0] and date_range[1]:
                    print(f"Date Range: {date_range[0]} to {date_range[1]}")
                if spatial_extent[0]:
                    print(f"Lat Range: {spatial_extent[0]:.6f} to {spatial_extent[1]:.6f}")
                    print(f"Lon Range: {spatial_extent[2]:.6f} to {spatial_extent[3]:.6f}")


def main():
    parser = argparse.ArgumentParser(description='Data Ingestion Tool')
    parser.add_argument('action', choices=['load', 'clear', 'stats'], 
                       help='Action to perform')
    parser.add_argument('--file', type=str, 
                       help='CSV file to load (for load action)')
    parser.add_argument('--limit', type=int, 
                       help='Limit number of records to load (for testing)')
    
    args = parser.parse_args()
    
    ingestor = DataIngestor()
    
    if args.action == 'clear':
        ingestor.clear_orders()
    elif args.action == 'stats':
        ingestor.get_data_stats()
    elif args.action == 'load':
        if not args.file:
            print("Error: --file is required for load action")
            return
        if not os.path.exists(args.file):
            print(f"Error: File not found: {args.file}")
            return
        ingestor.load_jilin_data(args.file, args.limit)
    
if __name__ == "__main__":
    main()
