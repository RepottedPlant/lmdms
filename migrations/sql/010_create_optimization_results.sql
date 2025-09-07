-- 010_create_optimization_results.sql
-- Purpose: Create optimization_results table used by routing/siting endpoints

BEGIN;

-- Ensure UUID support (matches earlier usage of uuid_generate_v4)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1) Create table
CREATE TABLE IF NOT EXISTS optimization_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scenario_id UUID NULL,
    optimization_type VARCHAR(50) NOT NULL,  -- 'routing', 'siting', 'combined'
    objective_value DOUBLE PRECISION NULL,
    total_cost DOUBLE PRECISION NULL,
    total_distance DOUBLE PRECISION NULL,
    total_time DOUBLE PRECISION NULL,
    parameters JSON NULL,
    metrics JSON NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,

    -- City support fields
    city_id INTEGER NULL,
    city_name VARCHAR(100) NULL
);

-- 2) Add FKs only if they don't already exist (no IF NOT EXISTS for constraints)
DO $$
BEGIN
    -- scenario_id -> siting_scenarios(id)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'siting_scenarios') THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.table_constraints
            WHERE constraint_name = 'optimization_results_scenario_fk'
              AND table_name = 'optimization_results'
        ) THEN
            ALTER TABLE optimization_results
                ADD CONSTRAINT optimization_results_scenario_fk
                FOREIGN KEY (scenario_id) REFERENCES siting_scenarios(id)
                DEFERRABLE INITIALLY DEFERRED;
        END IF;
    END IF;

    -- city_id -> cities(id)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'cities') THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.table_constraints
            WHERE constraint_name = 'optimization_results_city_fk'
              AND table_name = 'optimization_results'
        ) THEN
            ALTER TABLE optimization_results
                ADD CONSTRAINT optimization_results_city_fk
                FOREIGN KEY (city_id) REFERENCES cities(id)
                DEFERRABLE INITIALLY DEFERRED;
        END IF;
    END IF;
END$$;

-- 3) Indexes used by queries
CREATE INDEX IF NOT EXISTS idx_optimization_results_scenario ON optimization_results (scenario_id);
CREATE INDEX IF NOT EXISTS idx_optimization_results_city ON optimization_results (city_id);
CREATE INDEX IF NOT EXISTS idx_optimization_results_type_created ON optimization_results (optimization_type, created_at DESC);

COMMIT;

-- Log completion
DO $$
BEGIN
    RAISE NOTICE '✅ Migration 010 completed: optimization_results table ready';
END $$;
