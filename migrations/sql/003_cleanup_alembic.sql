-- 003_cleanup_alembic.sql
-- Remove legacy Alembic artifacts and ensure clean migration state

-- This migration documents the removal of Alembic from the system
-- Alembic files, dependencies, and database tables have been removed
-- The system now uses a custom SQL-based migration system

-- Drop alembic_version table if it exists (already done manually)
DROP TABLE IF EXISTS alembic_version;

-- Add a comment to track this cleanup
COMMENT ON TABLE migrations IS 'Custom migration tracking system - replaced Alembic on 2025-08-29';
