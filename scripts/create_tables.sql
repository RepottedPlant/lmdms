-- Create all delivery optimization tables manually
-- Complete schema based on Alembic structure

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Drivers table
CREATE TABLE IF NOT EXISTS drivers (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(50) NOT NULL,
    email VARCHAR(255),
    license_number VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Vehicles table
CREATE TABLE IF NOT EXISTS vehicles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    license_plate VARCHAR(50),
    capacity_weight DOUBLE PRECISION NOT NULL,
    capacity_volume DOUBLE PRECISION,
    shift_start TIMESTAMP NOT NULL,
    shift_end TIMESTAMP NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Orders table with PostGIS geometry
CREATE TABLE IF NOT EXISTS orders (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ts TIMESTAMP NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    weight DOUBLE PRECISION,
    volume DOUBLE PRECISION,
    address TEXT,
    customer_name VARCHAR(255),
    phone VARCHAR(50),
    notes TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for orders
CREATE INDEX IF NOT EXISTS idx_orders_geom ON orders USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_orders_ts ON orders (ts);

-- Notifications table
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    channel VARCHAR(50) NOT NULL,
    recipient VARCHAR(255) NOT NULL,
    template VARCHAR(255) NOT NULL,
    payload JSON,
    status VARCHAR(50) DEFAULT 'pending',
    sent_at TIMESTAMP,
    error_message TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for notifications
CREATE INDEX IF NOT EXISTS idx_notifications_created_at ON notifications (created_at);
CREATE INDEX IF NOT EXISTS idx_notifications_status ON notifications (status);

-- Siting scenarios table
CREATE TABLE IF NOT EXISTS siting_scenarios (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    params JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Candidate sites table
CREATE TABLE IF NOT EXISTS candidate_sites (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NOT NULL,
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    source VARCHAR(255),
    source_meta JSON,
    FOREIGN KEY (scenario_id) REFERENCES siting_scenarios(id)
);

-- Create indexes for candidate sites
CREATE INDEX IF NOT EXISTS idx_candidate_sites_geom ON candidate_sites USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_candidate_sites_scenario ON candidate_sites (scenario_id);

-- Demand points table
CREATE TABLE IF NOT EXISTS demand_points (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NOT NULL,
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    weight DOUBLE PRECISION,
    source VARCHAR(255),
    source_meta JSON,
    FOREIGN KEY (scenario_id) REFERENCES siting_scenarios(id)
);

-- Create indexes for demand points
CREATE INDEX IF NOT EXISTS idx_demand_points_geom ON demand_points USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_demand_points_scenario ON demand_points (scenario_id);

-- Siting results table
CREATE TABLE IF NOT EXISTS siting_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NOT NULL,
    model VARCHAR(100) NOT NULL,
    p INTEGER NOT NULL,
    runtime_ms INTEGER,
    optimality_gap DOUBLE PRECISION,
    matrix_meta JSON,
    kpis JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scenario_id) REFERENCES siting_scenarios(id)
);

-- Create indexes for siting results
CREATE INDEX IF NOT EXISTS idx_siting_results_created_at ON siting_results (created_at);
CREATE INDEX IF NOT EXISTS idx_siting_results_scenario ON siting_results (scenario_id);

-- Depots table
CREATE TABLE IF NOT EXISTS depots (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NOT NULL,
    result_id UUID NOT NULL,
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    label VARCHAR(255),
    capacity DOUBLE PRECISION,
    FOREIGN KEY (result_id) REFERENCES siting_results(id),
    FOREIGN KEY (scenario_id) REFERENCES siting_scenarios(id)
);

-- Create indexes for depots
CREATE INDEX IF NOT EXISTS idx_depots_geom ON depots USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_depots_result ON depots (result_id);

-- Assignments table
CREATE TABLE IF NOT EXISTS assignments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    result_id UUID NOT NULL,
    demand_point_id UUID NOT NULL,
    depot_id UUID NOT NULL,
    cost_time_s INTEGER,
    cost_dist_m DOUBLE PRECISION,
    FOREIGN KEY (demand_point_id) REFERENCES demand_points(id),
    FOREIGN KEY (depot_id) REFERENCES depots(id),
    FOREIGN KEY (result_id) REFERENCES siting_results(id)
);

-- Create indexes for assignments
CREATE INDEX IF NOT EXISTS idx_assignments_depot ON assignments (depot_id);
CREATE INDEX IF NOT EXISTS idx_assignments_result ON assignments (result_id);

-- Routes table
CREATE TABLE IF NOT EXISTS routes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NOT NULL,
    vehicle_id UUID NOT NULL,
    depot_id UUID,
    kpis JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (depot_id) REFERENCES depots(id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id)
);

-- Route stops table
CREATE TABLE IF NOT EXISTS route_stops (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    route_id UUID NOT NULL,
    order_id UUID NOT NULL,
    seq INTEGER NOT NULL,
    eta_ts TIMESTAMP,
    service_min INTEGER,
    status VARCHAR(50),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (route_id) REFERENCES routes(id)
);

-- Create indexes for route stops
CREATE INDEX IF NOT EXISTS idx_route_stops_route_seq ON route_stops (route_id, seq);

-- Telemetry table
CREATE TABLE IF NOT EXISTS telemetry (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    driver_id UUID NOT NULL,
    ts TIMESTAMP NOT NULL,
    geom GEOGRAPHY(POINT, 4326) NOT NULL,
    speed DOUBLE PRECISION,
    battery INTEGER,
    heading DOUBLE PRECISION,
    accuracy DOUBLE PRECISION,
    FOREIGN KEY (driver_id) REFERENCES drivers(id)
);

-- Create indexes for telemetry
CREATE INDEX IF NOT EXISTS idx_telemetry_driver_ts ON telemetry (driver_id, ts);
CREATE INDEX IF NOT EXISTS idx_telemetry_geom ON telemetry USING GIST (geom);

-- POD (Proof of Delivery) table
CREATE TABLE IF NOT EXISTS pod (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    order_id UUID NOT NULL,
    ts TIMESTAMP NOT NULL,
    type VARCHAR(50) NOT NULL,
    url TEXT,
    lat DOUBLE PRECISION,
    lon DOUBLE PRECISION,
    geom GEOGRAPHY(POINT, 4326),
    notes TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES orders(id)
);

-- Create indexes for POD
CREATE INDEX IF NOT EXISTS idx_pod_geom ON pod USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_pod_order_ts ON pod (order_id, ts);

-- Migrations tracking table
CREATE TABLE IF NOT EXISTS migrations (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL UNIQUE,
    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Add comment to track migration system
COMMENT ON TABLE migrations IS 'Custom migration tracking system - replaced Alembic on 2025-08-29';
