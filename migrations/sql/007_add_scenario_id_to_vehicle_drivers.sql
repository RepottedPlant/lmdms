-- Migration 007: Add scenario_id to vehicle_drivers and set up foreign key

BEGIN;

-- Step 1: Add scenario_id column
ALTER TABLE vehicle_drivers
ADD COLUMN IF NOT EXISTS scenario_id UUID REFERENCES siting_scenarios(id);

-- Step 2: (Optional) Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_vehicle_drivers_scenario_id ON vehicle_drivers(scenario_id);

COMMIT;

-- Log completion
DO $$
BEGIN
    RAISE NOTICE '✅ Migration 007 completed: scenario_id added to vehicle_drivers';
END $$;