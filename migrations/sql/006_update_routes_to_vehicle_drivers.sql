-- Migration 006: Update routes table to reference vehicle_drivers instead of vehicles
-- This migration updates the foreign key relationship from the old vehicles table
-- to the new unified vehicle_drivers table

BEGIN;

-- Step 1: Check if the old vehicles table has any data that hasn't been migrated
DO $$
BEGIN
    -- If vehicles table exists and has data not in vehicle_drivers, migrate it first
    IF EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'vehicles') THEN
        -- Migrate any remaining vehicles that aren't in vehicle_drivers
        INSERT INTO vehicle_drivers (
            vehicle_name, license_plate, vehicle_type, capacity_weight, capacity_volume,
            driver_name, driver_phone, shift_start, shift_end, is_active, created_at
        )
        SELECT 
            v.name as vehicle_name,
            v.license_plate,
            'van' as vehicle_type,  -- Default to van since old table doesn't have vehicle_type
            v.capacity_weight,
            v.capacity_volume,
            'Driver ' || v.name as driver_name, -- Generate driver name
            '000-000-0000' as driver_phone,     -- Default phone
            v.shift_start::TIME,
            v.shift_end::TIME,
            COALESCE(v.is_active, true),
            v.created_at
        FROM vehicles v
        WHERE NOT EXISTS (
            SELECT 1 FROM vehicle_drivers vd 
            WHERE vd.license_plate = v.license_plate
               OR vd.vehicle_name = v.name
        );
        
        RAISE NOTICE 'Migrated remaining vehicles to vehicle_drivers';
    END IF;
END $$;

-- Step 2: Add a temporary mapping table for route migration
CREATE TEMP TABLE vehicle_mapping AS
SELECT 
    v.id as old_vehicle_id,
    vd.id as new_vehicle_driver_id
FROM vehicles v
JOIN vehicle_drivers vd ON (
    vd.license_plate = v.license_plate 
    OR vd.vehicle_name = v.name
)
WHERE EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'vehicles');

-- Step 3: Add new vehicle_driver_id column to routes
ALTER TABLE routes ADD COLUMN IF NOT EXISTS vehicle_driver_id UUID;

-- Step 4: Populate the new column with mapped values
UPDATE routes 
SET vehicle_driver_id = vm.new_vehicle_driver_id
FROM vehicle_mapping vm
WHERE routes.vehicle_id = vm.old_vehicle_id;

-- Step 5: For any routes that couldn't be mapped, use the first available vehicle_driver
UPDATE routes 
SET vehicle_driver_id = (SELECT id FROM vehicle_drivers LIMIT 1)
WHERE vehicle_driver_id IS NULL;

-- Step 6: Make the new column NOT NULL
ALTER TABLE routes ALTER COLUMN vehicle_driver_id SET NOT NULL;

-- Step 7: Drop the old foreign key constraint
ALTER TABLE routes DROP CONSTRAINT IF EXISTS routes_vehicle_id_fkey;

-- Step 8: Add the new foreign key constraint
ALTER TABLE routes ADD CONSTRAINT routes_vehicle_driver_id_fkey 
    FOREIGN KEY (vehicle_driver_id) REFERENCES vehicle_drivers(id);

-- Step 9: Drop the old vehicle_id column
ALTER TABLE routes DROP COLUMN IF EXISTS vehicle_id;

-- Step 10: Create index for the new foreign key
CREATE INDEX IF NOT EXISTS idx_routes_vehicle_driver_id ON routes(vehicle_driver_id);

-- Step 11: Update the VehicleDriver model relationship (this will be handled in code)
-- The routes relationship in vehicle_drivers table will now work correctly

COMMIT;

-- Log the completion
DO $$
BEGIN
    RAISE NOTICE '✅ Migration 006 completed: Routes table now references vehicle_drivers';
    RAISE NOTICE '📊 Route count: %', (SELECT COUNT(*) FROM routes);
    RAISE NOTICE '🚛 Vehicle-driver count: %', (SELECT COUNT(*) FROM vehicle_drivers);
END $$;
