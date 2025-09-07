"""
Simple Database Migration System - Alternative to Alembic
"""
import os
import psycopg2
from pathlib import Path
from typing import List
import logging
from app.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MigrationManager:
    def __init__(self):
        self.settings = get_settings()
        self.migrations_dir = Path(__file__).parent / "sql"
        self.migrations_dir.mkdir(exist_ok=True)
        
    def get_connection(self):
        """Get database connection"""
        # Parse the DATABASE_URL
        url = self.settings.database_url
        # postgresql://postgres:password@localhost:5433/delivery_opt
        parts = url.replace('postgresql://', '').split('/')
        db_name = parts[1]
        auth_host = parts[0].split('@')
        host_port = auth_host[1].split(':')
        user_pass = auth_host[0].split(':')
        
        return psycopg2.connect(
            host=host_port[0],
            port=int(host_port[1]),
            database=db_name,
            user=user_pass[0],
            password=user_pass[1]
        )
    
    def create_migration_table(self):
        """Create the migration tracking table"""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS migrations (
                        id SERIAL PRIMARY KEY,
                        filename VARCHAR(255) UNIQUE NOT NULL,
                        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                conn.commit()
                logger.info("Migration tracking table ready")
    
    def get_applied_migrations(self) -> List[str]:
        """Get list of applied migrations"""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT filename FROM migrations ORDER BY id;")
                return [row[0] for row in cur.fetchall()]
    
    def get_pending_migrations(self) -> List[Path]:
        """Get list of pending migrations"""
        applied = set(self.get_applied_migrations())
        all_migrations = sorted(self.migrations_dir.glob("*.sql"))
        return [m for m in all_migrations if m.name not in applied]
    
    def apply_migration(self, migration_file: Path):
        """Apply a single migration"""
        logger.info(f"Applying migration: {migration_file.name}")
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                # Read and execute the migration
                sql = migration_file.read_text()
                cur.execute(sql)
                
                # Record that it was applied
                cur.execute(
                    "INSERT INTO migrations (filename) VALUES (%s);",
                    (migration_file.name,)
                )
                conn.commit()
                logger.info(f"✅ Applied: {migration_file.name}")
    
    def migrate(self):
        """Apply all pending migrations"""
        self.create_migration_table()
        
        pending = self.get_pending_migrations()
        if not pending:
            logger.info("No pending migrations")
            return
        
        logger.info(f"Found {len(pending)} pending migrations")
        for migration in pending:
            try:
                self.apply_migration(migration)
            except Exception as e:
                logger.error(f"❌ Failed to apply {migration.name}: {e}")
                raise
        
        logger.info("🎉 All migrations applied successfully!")
    
    def status(self):
        """Show migration status"""
        self.create_migration_table()
        
        applied = self.get_applied_migrations()
        pending = self.get_pending_migrations()
        
        print(f"\n📊 Migration Status:")
        print(f"Applied: {len(applied)}")
        print(f"Pending: {len(pending)}")
        
        if applied:
            print(f"\n✅ Applied migrations:")
            for migration in applied:
                print(f"  - {migration}")
        
        if pending:
            print(f"\n⏳ Pending migrations:")
            for migration in pending:
                print(f"  - {migration.name}")


if __name__ == "__main__":
    import sys
    
    manager = MigrationManager()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "migrate":
            manager.migrate()
        elif command == "status":
            manager.status()
        else:
            print("Usage: python migrations/migrate.py [migrate|status]")
    else:
        manager.status()
