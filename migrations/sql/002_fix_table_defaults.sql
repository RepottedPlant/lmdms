-- 002_fix_table_defaults.sql
-- Fix default values for orders table columns

-- Add default values for required columns
ALTER TABLE orders ALTER COLUMN id SET DEFAULT uuid_generate_v4();
ALTER TABLE orders ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE orders ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;

-- Also fix other tables that might have the same issue
ALTER TABLE drivers ALTER COLUMN id SET DEFAULT uuid_generate_v4();
ALTER TABLE drivers ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE drivers ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE vehicles ALTER COLUMN id SET DEFAULT uuid_generate_v4();
ALTER TABLE vehicles ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE vehicles ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE notifications ALTER COLUMN id SET DEFAULT uuid_generate_v4();
ALTER TABLE notifications ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE notifications ALTER COLUMN updated_at SET DEFAULT CURRENT_TIMESTAMP;

ALTER TABLE siting_scenarios ALTER COLUMN id SET DEFAULT uuid_generate_v4();
ALTER TABLE siting_scenarios ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;
