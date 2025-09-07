-- Migration 005: Merge drivers and vehicles into unified entity and add vehicle recommendations
-- This migration consolidates drivers and vehicles into a single operational unit
-- and adds vehicle recommendation functionality based on daily volume statistics

BEGIN;

-- Step 1: Create new unified vehicle_drivers table
CREATE TABLE IF NOT EXISTS vehicle_drivers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Vehicle information
    vehicle_name VARCHAR(255) NOT NULL,
    license_plate VARCHAR(50) UNIQUE,
    vehicle_type VARCHAR(50) NOT NULL DEFAULT 'van', -- van, truck, motorcycle
    capacity_weight FLOAT NOT NULL,
    capacity_volume FLOAT,
    
    -- Driver information  
    driver_name VARCHAR(255) NOT NULL,
    driver_phone VARCHAR(50) NOT NULL,
    driver_email VARCHAR(255),
    license_number VARCHAR(100),
    
    -- Operational details
    shift_start TIME NOT NULL DEFAULT '08:00:00',
    shift_end TIME NOT NULL DEFAULT '18:00:00',
    hourly_rate FLOAT DEFAULT 15.0,
    fuel_cost_per_km FLOAT DEFAULT 0.12,
    
    -- Status and tracking
    is_active BOOLEAN DEFAULT true,
    current_location_lat FLOAT,
    current_location_lon FLOAT,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Step 2: Create function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Step 3: Add trigger for updated_at
CREATE TRIGGER update_vehicle_drivers_updated_at 
    BEFORE UPDATE ON vehicle_drivers 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Step 4: Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_vehicle_drivers_active ON vehicle_drivers(is_active);
CREATE INDEX IF NOT EXISTS idx_vehicle_drivers_type ON vehicle_drivers(vehicle_type);
CREATE INDEX IF NOT EXISTS idx_vehicle_drivers_capacity ON vehicle_drivers(capacity_weight);
CREATE INDEX IF NOT EXISTS idx_vehicle_drivers_location ON vehicle_drivers(current_location_lat, current_location_lon);

-- Step 5: Migrate existing data from vehicles table (if it exists)
DO $$
BEGIN
    IF EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'vehicles') THEN
        INSERT INTO vehicle_drivers (
            vehicle_name, license_plate, capacity_weight, capacity_volume,
            driver_name, driver_phone, shift_start, shift_end, is_active, created_at
        )
        SELECT 
            v.name as vehicle_name,
            v.license_plate,
            v.capacity_weight,
            v.capacity_volume,
            COALESCE(d.name, 'Driver ' || v.name) as driver_name,
            COALESCE(d.phone, '000-000-0000') as driver_phone,
            v.shift_start::TIME,
            v.shift_end::TIME,
            v.is_active,
            v.created_at
        FROM vehicles v
        LEFT JOIN drivers d ON v.id = d.id -- Assuming some relationship exists
        WHERE NOT EXISTS (
            SELECT 1 FROM vehicle_drivers vd 
            WHERE vd.license_plate = v.license_plate
        );
    END IF;
END $$;

-- Step 6: Create vehicle recommendation statistics table
CREATE TABLE IF NOT EXISTS depot_vehicle_recommendations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    depot_lat FLOAT NOT NULL,
    depot_lon FLOAT NOT NULL,
    city_id INT,
    
    -- Daily statistics
    avg_daily_orders FLOAT NOT NULL DEFAULT 0,
    avg_daily_weight FLOAT NOT NULL DEFAULT 0,
    avg_daily_volume FLOAT NOT NULL DEFAULT 0,
    peak_daily_orders INT NOT NULL DEFAULT 0,
    
    -- Vehicle recommendations
    recommended_vehicles_total INT NOT NULL DEFAULT 1,
    recommended_vans INT NOT NULL DEFAULT 0,
    recommended_trucks INT NOT NULL DEFAULT 0,
    recommended_motorcycles INT NOT NULL DEFAULT 0,
    
    -- Capacity utilization factors
    weight_utilization_factor FLOAT DEFAULT 0.8, -- Use 80% of capacity
    volume_utilization_factor FLOAT DEFAULT 0.75, -- Use 75% of capacity
    time_efficiency_factor FLOAT DEFAULT 0.9,     -- 90% time efficiency
    
    -- Cost estimates
    estimated_daily_cost FLOAT DEFAULT 0,
    cost_per_delivery FLOAT DEFAULT 0,
    
    -- Analysis metadata
    analysis_date DATE DEFAULT CURRENT_DATE,
    data_period_days INT DEFAULT 30,
    confidence_score FLOAT DEFAULT 0.5,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Step 7: Add trigger for depot recommendations updated_at
CREATE TRIGGER update_depot_vehicle_recommendations_updated_at 
    BEFORE UPDATE ON depot_vehicle_recommendations 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Step 8: Create indexes for depot recommendations
CREATE INDEX IF NOT EXISTS idx_depot_recommendations_location ON depot_vehicle_recommendations(depot_lat, depot_lon);
CREATE INDEX IF NOT EXISTS idx_depot_recommendations_city ON depot_vehicle_recommendations(city_id);
CREATE INDEX IF NOT EXISTS idx_depot_recommendations_date ON depot_vehicle_recommendations(analysis_date);

-- Step 9: Create function to calculate vehicle recommendations
CREATE OR REPLACE FUNCTION calculate_vehicle_recommendations(
    p_depot_lat FLOAT,
    p_depot_lon FLOAT,
    p_radius_km FLOAT DEFAULT 10.0,
    p_analysis_days INT DEFAULT 30
) RETURNS TABLE (
    total_vehicles INT,
    vans INT,
    trucks INT,
    motorcycles INT,
    avg_daily_orders FLOAT,
    avg_daily_weight FLOAT,
    avg_daily_volume FLOAT,
    estimated_cost FLOAT
) AS $$
DECLARE
    v_avg_orders FLOAT;
    v_avg_weight FLOAT;
    v_avg_volume FLOAT;
    v_peak_orders INT;
    v_total_vehicles INT;
    v_vans INT;
    v_trucks INT;
    v_motorcycles INT;
    v_estimated_cost FLOAT;
BEGIN
    -- Calculate statistics from orders within radius
    SELECT 
        AVG(daily_orders),
        AVG(daily_weight),
        AVG(daily_volume),
        MAX(daily_orders)
    INTO v_avg_orders, v_avg_weight, v_avg_volume, v_peak_orders
    FROM (
        SELECT 
            DATE(ts) as order_date,
            COUNT(*) as daily_orders,
            SUM(COALESCE(weight, 5.0)) as daily_weight, -- Default 5kg per order
            SUM(COALESCE(volume, 0.05)) as daily_volume  -- Default 0.05m³ per order
        FROM orders 
        WHERE ts >= CURRENT_DATE - INTERVAL '%s days'
        AND ST_DWithin(
            ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography,
            ST_SetSRID(ST_MakePoint(p_depot_lon, p_depot_lat), 4326)::geography,
            p_radius_km * 1000
        )
        GROUP BY DATE(ts)
    ) daily_stats;
    
    -- Handle null values
    v_avg_orders := COALESCE(v_avg_orders, 10);
    v_avg_weight := COALESCE(v_avg_weight, 50);
    v_avg_volume := COALESCE(v_avg_volume, 0.5);
    v_peak_orders := COALESCE(v_peak_orders, CEIL(v_avg_orders * 1.5));
    
    -- Calculate vehicle requirements based on capacity and efficiency
    -- Assume: Van (1500kg, 8m³), Truck (5000kg, 25m³), Motorcycle (50kg, 0.2m³)
    -- Use peak demand for sizing, with safety margin
    
    -- Calculate by weight capacity (primary constraint)
    v_trucks := CEIL((v_avg_weight * 1.2) / (5000 * 0.8)); -- 20% safety margin, 80% utilization
    v_vans := CEIL(((v_avg_weight * 1.2) - (v_trucks * 5000 * 0.8)) / (1500 * 0.8));
    v_motorcycles := CASE 
        WHEN v_avg_orders > (v_trucks + v_vans) * 15 THEN -- If more than 15 orders per vehicle
            CEIL((v_avg_orders - (v_trucks + v_vans) * 15) / 25) -- Motorcycles handle 25 small orders
        ELSE 0 
    END;
    
    -- Ensure minimum vehicles
    v_vans := GREATEST(v_vans, 0);
    v_trucks := GREATEST(v_trucks, 0);
    v_motorcycles := GREATEST(v_motorcycles, 0);
    
    -- Ensure at least one vehicle
    IF (v_vans + v_trucks + v_motorcycles) = 0 THEN
        v_vans := 1;
    END IF;
    
    v_total_vehicles := v_vans + v_trucks + v_motorcycles;
    
    -- Estimate daily cost (fuel + driver wages + vehicle depreciation)
    v_estimated_cost := 
        (v_vans * (120 + 50)) +        -- Van: $120 driver + $50 fuel/depreciation
        (v_trucks * (140 + 80)) +      -- Truck: $140 driver + $80 fuel/depreciation  
        (v_motorcycles * (100 + 20));  -- Motorcycle: $100 driver + $20 fuel/depreciation
    
    RETURN QUERY SELECT 
        v_total_vehicles,
        v_vans,
        v_trucks, 
        v_motorcycles,
        v_avg_orders,
        v_avg_weight,
        v_avg_volume,
        v_estimated_cost;
END;
$$ LANGUAGE plpgsql;

-- Step 10: Insert some sample vehicle-drivers for testing
INSERT INTO vehicle_drivers (
    vehicle_name, license_plate, vehicle_type, capacity_weight, capacity_volume,
    driver_name, driver_phone, shift_start, shift_end, is_active
) VALUES 
    ('Alpha Truck', 'TRK-001', 'truck', 5000.0, 25.0, 'John Smith', '+1-555-0101', '08:00', '18:00', true),
    ('Beta Van', 'VAN-001', 'van', 1500.0, 8.0, 'Sarah Johnson', '+1-555-0102', '07:30', '17:30', true),
    ('Gamma Van', 'VAN-002', 'van', 1500.0, 8.0, 'Mike Wilson', '+1-555-0103', '09:00', '19:00', true),
    ('Delta Truck', 'TRK-002', 'truck', 5000.0, 25.0, 'Emma Brown', '+1-555-0104', '06:00', '16:00', true),
    ('Epsilon Bike', 'BIKE-001', 'motorcycle', 50.0, 0.2, 'Alex Garcia', '+1-555-0105', '10:00', '20:00', true),
    ('Zeta Van (Maintenance)', 'VAN-003', 'van', 1200.0, 6.0, 'Chris Lee', '+1-555-0106', '08:00', '18:00', false)
ON CONFLICT (license_plate) DO NOTHING;

COMMIT;
