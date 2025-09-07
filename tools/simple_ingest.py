"""
Simple Data Ingestion Tool for Delivery Optimization System
Uses standard library only, no pandas dependency
"""
import csv
import psycopg2
import logging
from datetime import datetime
import argparse
import sys
from pathlib import Path

# Add the parent directory to the path to import app modules
sys.path.append(str(Path(__file__).parent.parent))
from app.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleDataIngestor:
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
    
    def parse_timestamp(self, timestamp_str):
        """Parse timestamp string to datetime"""
        try:
            return datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            logger.warning(f"Could not parse timestamp: {timestamp_str}")
            return datetime.now()
    
    def load_jilin_data(self, csv_path: str, limit=None):
        """Load Jilin delivery data from CSV"""
        logger.info(f"Loading Jilin data from: {csv_path}")
        
        records_processed = 0
        records_inserted = 0
        
        with open(csv_path, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            
            with self.get_connection() as conn:
                with conn.cursor() as cur:
                    for row in reader:
                        if limit and records_processed >= limit:
                            break
                            
                        try:
                            # Parse CSV data and map to database schema
                            # CSV columns: order_id, region_id, city, courier_id, lng, lat, aoi_id, aoi_type, 
                            #              accept_time, accept_gps_time, accept_gps_lng, accept_gps_lat,
                            #              delivery_time, delivery_gps_time, delivery_gps_lng, delivery_gps_lat,
                            #              ds, delivery_timestamp_str, delivery_timestamp, pickup_timestamp_str, pickup_timestamp
                            
                            # Map to our orders table schema
                            lat = float(row['lat'])  # Delivery destination latitude
                            lon = float(row['lng'])  # Delivery destination longitude  
                            delivery_time = self.parse_timestamp(row['delivery_timestamp'])  # Use delivery timestamp as main timestamp
                            
                            # Create address from city and coordinates (since no address field in CSV)
                            city = row.get('city', '').strip()
                            address = f"{city}, {lat:.6f}, {lon:.6f}" if city else f"{lat:.6f}, {lon:.6f}"
                            
                            # Create comprehensive notes with all CSV metadata
                            notes = {
                                'source_order_id': row['order_id'],
                                'courier_id': row.get('courier_id'),
                                'region_id': row.get('region_id'),
                                'city': city,
                                'aoi_id': row.get('aoi_id'),
                                'aoi_type': row.get('aoi_type'),
                                'accept_time': row.get('accept_time'),
                                'delivery_time': row.get('delivery_time'),
                                'pickup_timestamp': row.get('pickup_timestamp'),
                                'accept_gps_coords': f"{row.get('accept_gps_lng', '')},{row.get('accept_gps_lat', '')}" if row.get('accept_gps_lng') else None,
                                'delivery_gps_coords': f"{row.get('delivery_gps_lng', '')},{row.get('delivery_gps_lat', '')}" if row.get('delivery_gps_lng') else None
                            }
                            
                            # Remove empty values from notes
                            notes = {k: v for k, v in notes.items() if v and str(v).strip()}
                            
                            # Insert order with proper mapping (let database generate UUID and timestamps)
                            cur.execute("""
                                INSERT INTO orders (ts, lat, lon, geom, address, notes) 
                                VALUES (%s, %s, %s, ST_GeogFromText('POINT(%s %s)'), %s, %s)
                            """, (delivery_time, lat, lon, lon, lat, address, str(notes).replace("'", '"')))
                            
                            records_inserted += 1
                            
                            if records_inserted % 100 == 0:
                                logger.info(f"Inserted {records_inserted} records...")
                                conn.commit()  # Commit every 100 records
                        
                        except Exception as e:
                            logger.warning(f"Error processing record {records_processed}: {e}")
                        
                        records_processed += 1
                    
                    conn.commit()  # Final commit
                    logger.info(f"✅ Successfully inserted {records_inserted} out of {records_processed} records")
    
    def get_data_stats(self):
        """Get statistics about loaded data"""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Count total orders
                cur.execute("SELECT COUNT(*) FROM orders;")
                result = cur.fetchone()
                total_count = result[0] if result else 0
                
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
                if date_range and date_range[0] and date_range[1]:
                    print(f"Date Range: {date_range[0]} to {date_range[1]}")
                if spatial_extent and spatial_extent[0]:
                    print(f"Lat Range: {spatial_extent[0]:.6f} to {spatial_extent[1]:.6f}")
                    print(f"Lon Range: {spatial_extent[2]:.6f} to {spatial_extent[3]:.6f}")


def main():
    parser = argparse.ArgumentParser(description='Simple Data Ingestion Tool')
    parser.add_argument('action', choices=['load', 'clear', 'stats'], 
                       help='Action to perform')
    parser.add_argument('--file', type=str, 
                       help='CSV file to load (for load action)')
    parser.add_argument('--limit', type=int, 
                       help='Limit number of records to load (for testing)')
    
    args = parser.parse_args()
    
    ingestor = SimpleDataIngestor()
    
    if args.action == 'clear':
        ingestor.clear_orders()
    elif args.action == 'stats':
        ingestor.get_data_stats()
    elif args.action == 'load':
        if not args.file:
            print("Error: --file is required for load action")
            return
        ingestor.load_jilin_data(args.file, args.limit)
    
if __name__ == "__main__":
    main()
