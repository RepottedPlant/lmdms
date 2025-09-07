-- Migration: Add Multi-City Support
-- Version: 004
-- Description: Add cities table and multi-city support for delivery optimization

-- 1. Create cities/regions table
CREATE TABLE cities (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    country VARCHAR(100) NOT NULL,
    region VARCHAR(100),
    timezone VARCHAR(50) DEFAULT 'UTC',
    currency VARCHAR(10) DEFAULT 'USD',
    city_bounds GEOMETRY(POLYGON, 4326),
    population INTEGER,
    area_sq_km NUMERIC(10,2),
    city_center GEOMETRY(POINT, 4326),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Add constraint for unique city-country combination
    CONSTRAINT cities_name_country_unique UNIQUE(name, country)
);

-- Create spatial indexes for city bounds and center
CREATE INDEX idx_cities_bounds_gist ON cities USING GIST (city_bounds);
CREATE INDEX idx_cities_center_gist ON cities USING GIST (city_center);

-- 2. Add city_id to orders table
ALTER TABLE orders ADD COLUMN city_id INTEGER REFERENCES cities(id);
ALTER TABLE orders ADD COLUMN detected_city VARCHAR(100);

-- Create indexes for city-based queries on orders
CREATE INDEX idx_orders_city_id ON orders(city_id);
CREATE INDEX idx_orders_detected_city ON orders(detected_city);

-- 3. Add city_id to depots table
ALTER TABLE depots ADD COLUMN city_id INTEGER REFERENCES cities(id);
ALTER TABLE depots ADD COLUMN service_cities INTEGER[] DEFAULT '{}';

-- 4. Add city_id to siting_results table (not optimization_results)
ALTER TABLE siting_results ADD COLUMN city_id INTEGER REFERENCES cities(id);
ALTER TABLE siting_results ADD COLUMN city_name VARCHAR(100);

-- 5. Insert sample cities based on existing data
INSERT INTO cities (name, country, region, city_center, is_active) VALUES
('Jilin', 'China', 'Jilin Province', ST_MakePoint(126.5722, 43.8506), true),
('Shanghai', 'China', 'Shanghai Municipality', ST_MakePoint(121.4737, 31.2304), true),
('Hangzhou', 'China', 'Zhejiang Province', ST_MakePoint(120.1551, 30.2741), true),
('Chongqing', 'China', 'Chongqing Municipality', ST_MakePoint(106.5516, 29.5630), true),
('Yantai', 'China', 'Shandong Province', ST_MakePoint(121.3477, 37.4638), true);

-- 6. Create function to auto-detect city from coordinates
CREATE OR REPLACE FUNCTION detect_city_from_coordinates(lat DOUBLE PRECISION, lon DOUBLE PRECISION)
RETURNS TABLE(city_id INTEGER, city_name VARCHAR(100), confidence NUMERIC(3,2)) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        -- Calculate confidence based on distance from city center using geography
        CASE 
            WHEN ST_DWithin(
                ST_MakePoint(lon, lat)::geography,
                c.city_center::geography,
                50000  -- 50km in meters
            ) THEN 0.95  -- Within 50km = high confidence
            WHEN ST_DWithin(
                ST_MakePoint(lon, lat)::geography,
                c.city_center::geography,
                100000  -- 100km in meters
            ) THEN 0.75 -- Within 100km = medium confidence
            ELSE 0.50 -- Beyond 100km = low confidence
        END as confidence
    FROM cities c
    WHERE c.is_active = true
    ORDER BY ST_Distance(
        ST_MakePoint(lon, lat)::geography,
        c.city_center::geography
    )
    LIMIT 1;
END;
$$ LANGUAGE plpgsql;

-- 7. Update existing orders with city detection (only for high confidence matches)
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
    WHERE d.confidence > 0.70  -- Only assign if confidence > 70%
) subquery
WHERE orders.id = subquery.order_id;

-- 8. Create view for city statistics
CREATE OR REPLACE VIEW city_order_stats AS
SELECT 
    c.id as city_id,
    c.name as city_name,
    c.country,
    COUNT(o.id) as total_orders,
    COALESCE(AVG(o.weight), 0) as avg_weight,
    MIN(o.ts) as earliest_order,
    MAX(o.ts) as latest_order,
    ST_AsText(c.city_center) as city_center_wkt,
    -- Geographic bounds of orders in this city
    ST_AsText(ST_Envelope(ST_Collect(o.geom::geometry))) as order_bounds_wkt
FROM cities c
LEFT JOIN orders o ON c.id = o.city_id
GROUP BY c.id, c.name, c.country, c.city_center
ORDER BY total_orders DESC;

-- 9. Create additional performance indexes
CREATE INDEX idx_orders_city_geom ON orders(city_id, geom);
CREATE INDEX idx_depots_city_geom ON depots(city_id, geom);

-- 10. Add constraint to ensure data integrity
ALTER TABLE orders ADD CONSTRAINT check_orders_city_consistency 
    CHECK (city_id IS NOT NULL OR detected_city IS NOT NULL);

-- Add helpful comments
COMMENT ON TABLE cities IS 'Cities and regions for multi-city delivery optimization';
COMMENT ON COLUMN cities.city_bounds IS 'Polygon defining city administrative boundaries';
COMMENT ON COLUMN cities.city_center IS 'Central point of city for distance calculations';
COMMENT ON FUNCTION detect_city_from_coordinates IS 'Auto-detect city from lat/lon coordinates';
COMMENT ON VIEW city_order_stats IS 'City-wise order statistics and geographic information';
