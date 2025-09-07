# 006-database-schema.md

## Database Schema - Delivery Optimization System

### Overview

PostgreSQL database with PostGIS spatial extension for geographic data processing.

**Database:** `delivery_optimization`  
**Port:** `5433`  
**Extensions:** PostGIS for spatial operations

## Table Definitions

### 1. orders

Primary table for delivery orders with spatial indexing.

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ts TIMESTAMP NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    weight NUMERIC(10,2) DEFAULT 1.0,
    address TEXT,
    customer_name VARCHAR(255),
    phone VARCHAR(20),
    location GEOMETRY(POINT, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Indexes:**
- `idx_orders_location_gist`: Spatial index on location (GIST)
- `idx_orders_ts`: B-tree index on timestamp
- `idx_orders_lat_lon`: Composite index on coordinates

**Constraints:**
- `lat` between -90 and 90
- `lon` between -180 and 180
- `weight` > 0

### 2. depots

Warehouse/depot locations for optimization analysis.

```sql
CREATE TABLE depots (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    address TEXT,
    capacity INTEGER DEFAULT 1000,
    operational_hours JSONB,
    location GEOMETRY(POINT, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);
```

**Indexes:**
- `idx_depots_location_gist`: Spatial index on location

### 3. optimization_results

Stores results from depot optimization analyses.

```sql
CREATE TABLE optimization_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    num_depots INTEGER NOT NULL,
    total_orders INTEGER NOT NULL,
    total_cost NUMERIC(12,2),
    delivery_cost NUMERIC(12,2),
    fixed_cost NUMERIC(12,2),
    average_distance NUMERIC(8,3),
    cost_per_order NUMERIC(8,2),
    algorithm_used VARCHAR(50),
    parameters JSONB,
    depot_locations JSONB,
    performance_metrics JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 4. depot_assignments

Maps orders to their assigned depots from optimization.

```sql
CREATE TABLE depot_assignments (
    id SERIAL PRIMARY KEY,
    optimization_id UUID REFERENCES optimization_results(id),
    order_id UUID REFERENCES orders(id),
    depot_id INTEGER,
    depot_lat DOUBLE PRECISION,
    depot_lon DOUBLE PRECISION,
    distance_km NUMERIC(8,3),
    estimated_time_minutes INTEGER,
    assignment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Indexes:**
- `idx_depot_assignments_optimization`: On optimization_id
- `idx_depot_assignments_order`: On order_id

### 5. import_jobs

Tracks async CSV import operations.

```sql
CREATE TABLE import_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    filename VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'started',
    total_rows INTEGER,
    imported_rows INTEGER DEFAULT 0,
    skipped_rows INTEGER DEFAULT 0,
    error_count INTEGER DEFAULT 0,
    progress_percent NUMERIC(5,2) DEFAULT 0,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    error_log JSONB,
    import_summary JSONB
);
```

### 6. delivery_routes

Planned delivery routes for orders.

```sql
CREATE TABLE delivery_routes (
    id SERIAL PRIMARY KEY,
    depot_id INTEGER REFERENCES depots(id),
    route_name VARCHAR(255),
    driver_id VARCHAR(100),
    planned_date DATE,
    status VARCHAR(20) DEFAULT 'planned',
    total_orders INTEGER,
    total_distance_km NUMERIC(8,2),
    estimated_duration_hours NUMERIC(5,2),
    route_geometry GEOMETRY(LINESTRING, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 7. route_stops

Individual stops within delivery routes.

```sql
CREATE TABLE route_stops (
    id SERIAL PRIMARY KEY,
    route_id INTEGER REFERENCES delivery_routes(id),
    order_id UUID REFERENCES orders(id),
    stop_sequence INTEGER NOT NULL,
    estimated_arrival TIME,
    actual_arrival TIME,
    delivery_status VARCHAR(20) DEFAULT 'pending',
    notes TEXT
);
```

### 8. vehicle_fleet

Fleet management for delivery vehicles.

```sql
CREATE TABLE vehicle_fleet (
    id SERIAL PRIMARY KEY,
    vehicle_id VARCHAR(50) UNIQUE NOT NULL,
    vehicle_type VARCHAR(50),
    capacity_kg NUMERIC(8,2),
    fuel_type VARCHAR(20),
    current_location GEOMETRY(POINT, 4326),
    status VARCHAR(20) DEFAULT 'available',
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 9. delivery_performance

Performance metrics for completed deliveries.

```sql
CREATE TABLE delivery_performance (
    id SERIAL PRIMARY KEY,
    order_id UUID REFERENCES orders(id),
    route_id INTEGER REFERENCES delivery_routes(id),
    planned_time TIMESTAMP,
    actual_delivery_time TIMESTAMP,
    delivery_duration_minutes INTEGER,
    distance_traveled_km NUMERIC(8,3),
    fuel_consumed_liters NUMERIC(6,2),
    customer_rating INTEGER CHECK (customer_rating BETWEEN 1 AND 5),
    delivery_notes TEXT,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 10. geographic_boundaries

Administrative boundaries for delivery areas.

```sql
CREATE TABLE geographic_boundaries (
    id SERIAL PRIMARY KEY,
    area_name VARCHAR(255) NOT NULL,
    area_type VARCHAR(50), -- 'city', 'district', 'zone'
    boundary_geometry GEOMETRY(POLYGON, 4326),
    population INTEGER,
    area_sq_km NUMERIC(10,2),
    service_level VARCHAR(20) DEFAULT 'standard',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 11. cost_parameters

Configurable cost parameters for optimization.

```sql
CREATE TABLE cost_parameters (
    id SERIAL PRIMARY KEY,
    parameter_name VARCHAR(100) UNIQUE NOT NULL,
    parameter_value NUMERIC(10,4),
    unit VARCHAR(20),
    description TEXT,
    effective_date DATE DEFAULT CURRENT_DATE,
    is_active BOOLEAN DEFAULT TRUE
);
```

### 12. customer_profiles

Customer information and preferences.

```sql
CREATE TABLE customer_profiles (
    id SERIAL PRIMARY KEY,
    customer_id VARCHAR(100) UNIQUE,
    name VARCHAR(255),
    phone VARCHAR(20),
    email VARCHAR(255),
    preferred_delivery_time JSONB,
    special_instructions TEXT,
    delivery_history_count INTEGER DEFAULT 0,
    average_rating NUMERIC(3,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 13. delivery_zones

Predefined delivery service zones.

```sql
CREATE TABLE delivery_zones (
    id SERIAL PRIMARY KEY,
    zone_name VARCHAR(100) NOT NULL,
    zone_code VARCHAR(20) UNIQUE,
    zone_geometry GEOMETRY(POLYGON, 4326),
    base_delivery_fee NUMERIC(8,2),
    express_delivery_fee NUMERIC(8,2),
    max_delivery_time_hours INTEGER DEFAULT 24,
    is_active BOOLEAN DEFAULT TRUE
);
```

### 14. system_logs

Application logs and audit trail.

```sql
CREATE TABLE system_logs (
    id SERIAL PRIMARY KEY,
    log_level VARCHAR(20) NOT NULL,
    module VARCHAR(100),
    message TEXT NOT NULL,
    additional_data JSONB,
    user_id VARCHAR(100),
    ip_address INET,
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 15. analytics_cache

Cached analytics results for performance.

```sql
CREATE TABLE analytics_cache (
    id SERIAL PRIMARY KEY,
    cache_key VARCHAR(255) UNIQUE NOT NULL,
    cache_data JSONB NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Spatial Indexes and Functions

### PostGIS Configuration

```sql
-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- Spatial reference system verification
SELECT postgis_version();
```

### Key Spatial Indexes

```sql
-- Orders location index
CREATE INDEX idx_orders_location_gist 
ON orders USING GIST (location);

-- Depots location index  
CREATE INDEX idx_depots_location_gist 
ON depots USING GIST (location);

-- Geographic boundaries index
CREATE INDEX idx_boundaries_geometry_gist 
ON geographic_boundaries USING GIST (boundary_geometry);
```

### Spatial Functions Used

- `ST_Distance_Sphere()`: Great circle distance calculation
- `ST_DWithin()`: Proximity queries
- `ST_Contains()`: Point-in-polygon queries
- `ST_MakePoint()`: Point geometry creation
- `ST_Transform()`: Coordinate system transformation

## Data Types and Formats

### Geographic Data

- **Coordinate System:** EPSG:4326 (WGS84)
- **Latitude Range:** -90 to 90 degrees
- **Longitude Range:** -180 to 180 degrees
- **Precision:** 6 decimal places (~1 meter accuracy)

### Timestamp Formats

- **Storage:** UTC timestamps
- **Format:** ISO 8601 (YYYY-MM-DD HH:MM:SS)
- **Import:** Flexible parsing with timezone detection

### JSONB Fields

Used for flexible schema storage:

- `operational_hours`: Depot operating schedules
- `parameters`: Optimization algorithm parameters
- `performance_metrics`: Detailed analytics data
- `error_log`: Import error details
- `preferred_delivery_time`: Customer preferences

## Performance Optimizations

### Index Strategy

1. **Spatial Indexes:** GIST indexes for all geometry columns
2. **Temporal Indexes:** B-tree indexes on timestamp columns
3. **Composite Indexes:** Multi-column indexes for frequent queries
4. **Partial Indexes:** Conditional indexes for active records

### Query Optimization

```sql
-- Example optimized distance query
SELECT o.id, o.lat, o.lon,
       ST_Distance_Sphere(
           ST_MakePoint(o.lon, o.lat),
           ST_MakePoint(126.57, 43.85)
       ) / 1000 as distance_km
FROM orders o
WHERE ST_DWithin(
    o.location,
    ST_MakePoint(126.57, 43.85)::geography,
    5000  -- 5km radius
)
ORDER BY distance_km
LIMIT 100;
```

### Maintenance Tasks

```sql
-- Update statistics
ANALYZE;

-- Rebuild spatial indexes if needed
REINDEX INDEX idx_orders_location_gist;

-- Vacuum for performance
VACUUM ANALYZE orders;
```

## Data Validation Rules

### Orders Table

- Coordinates must be valid (lat: -90 to 90, lon: -180 to 180)
- Weight must be positive
- Timestamp must be valid ISO format
- Phone numbers validated by application layer

### Import Validation

- Duplicate coordinate detection
- Outlier filtering for geographic bounds
- Data type validation for all columns
- Batch validation with rollback on errors

## Backup and Recovery

### Backup Strategy

```sql
-- Full database backup
pg_dump -h localhost -p 5433 -U postgres delivery_optimization > backup.sql

-- Schema only
pg_dump -h localhost -p 5433 -U postgres -s delivery_optimization > schema.sql

-- Data only
pg_dump -h localhost -p 5433 -U postgres -a delivery_optimization > data.sql
```

### Recovery Process

```sql
-- Restore full database
psql -h localhost -p 5433 -U postgres -d delivery_optimization < backup.sql

-- Restore with spatial data
psql -h localhost -p 5433 -U postgres -d delivery_optimization -c "CREATE EXTENSION postgis;" < backup.sql
```

## Security Considerations

### Access Control

- Database user roles with minimal privileges
- Application-level authentication and authorization
- Encrypted connections (SSL/TLS)
- Input sanitization and parameterized queries

### Data Privacy

- Customer PII protection
- Location data encryption at rest
- Audit logging for sensitive operations
- GDPR compliance for EU customers

## Performance Monitoring

### Key Metrics

- Query execution times
- Index usage statistics
- Database size and growth
- Connection pool utilization
- Spatial query performance

### Monitoring Queries

```sql
-- Check index usage
SELECT schemaname, tablename, indexname, idx_tup_read, idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_tup_read DESC;

-- Monitor query performance
SELECT query, calls, total_time, mean_time
FROM pg_stat_statements
ORDER BY mean_time DESC
LIMIT 10;
```
