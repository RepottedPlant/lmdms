-- 008_consolidate_siting.sql
-- Purpose: Make depots scenario-centric and prepare to deprecate siting_results

BEGIN;

-- Ensure the scenarios table exists (paranoia check)
-- (No-op if already present)
CREATE TABLE IF NOT EXISTS siting_scenarios (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    params JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 1) Ensure depots has scenario_id
ALTER TABLE depots
    ADD COLUMN IF NOT EXISTS scenario_id UUID;

-- 2) Backfill depots.scenario_id from siting_results if both exist
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'siting_results')
       AND EXISTS (SELECT 1 FROM information_schema.columns
                   WHERE table_name = 'depots' AND column_name = 'result_id') THEN
        UPDATE depots d
        SET scenario_id = sr.scenario_id
        FROM siting_results sr
        WHERE d.result_id = sr.id
          AND d.scenario_id IS NULL;
    END IF;
END$$;

-- 3) Add FK and index (only after backfill, but allow nulls for now)
ALTER TABLE depots
    ADD CONSTRAINT depots_scenario_fk
        FOREIGN KEY (scenario_id) REFERENCES siting_scenarios(id)
    DEFERRABLE INITIALLY DEFERRED;

CREATE INDEX IF NOT EXISTS idx_depots_scenario_id ON depots(scenario_id);

-- 4) Drop old result link from depots if present
ALTER TABLE depots DROP CONSTRAINT IF EXISTS depots_result_id_fkey;
ALTER TABLE depots DROP COLUMN IF EXISTS result_id;


COMMIT;

-- Log completion
DO $$
BEGIN
    RAISE NOTICE '✅ Migration 008 completed: scenario_id added to depots';
END $$;