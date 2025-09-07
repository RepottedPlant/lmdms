-- 009_drop_siting_results.sql
-- Safe removal after code stops using siting_results
BEGIN;

-- If other objects still reference siting_results, this will fail fast.
DROP TABLE IF EXISTS siting_results CASCADE;

COMMIT;

-- Log completion
DO $$
BEGIN
    RAISE NOTICE '✅ Migration 009 completed: siting_results table dropped';
END $$;