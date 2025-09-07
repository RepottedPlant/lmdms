#!/usr/bin/env python3
"""Debug script to check depot data persistence"""

import asyncio
import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from uuid import UUID

from app.models.siting import SitingScenario, SitingResult, Depot
from app.db.database import async_session_maker
from app.core.config import get_settings

async def debug_depot_data():
    """Debug depot data for all scenarios"""
    
    async with async_session_maker() as db:
        try:
            print("=== DEPOT DATA DEBUG ===\n")
            
            # Get all scenarios
            scenarios_query = select(SitingScenario).order_by(SitingScenario.created_at.desc())
            scenarios_result = await db.execute(scenarios_query)
            scenarios = scenarios_result.scalars().all()
            
            print(f"Found {len(scenarios)} total scenarios:\n")
            
            for scenario in scenarios:
                print(f"📁 Scenario: {scenario.name} (ID: {scenario.id})")
                print(f"   Created: {scenario.created_at}")
                
                # Get results for this scenario
                results_query = (
                    select(SitingResult)
                    .where(SitingResult.scenario_id == scenario.id)
                    .order_by(SitingResult.created_at.desc())
                )
                results_result = await db.execute(results_query)
                results = results_result.scalars().all()
                
                print(f"   📊 Results: {len(results)}")
                
                if results:
                    for i, result in enumerate(results):
                        print(f"      {i+1}. Result ID: {result.id}")
                        print(f"         Model: {result.model}, P: {result.p}")
                        print(f"         Created: {result.created_at}")
                        
                        # Get depots for this result
                        depots_query = (
                            select(Depot)
                            .where(Depot.result_id == result.id)
                            .order_by(Depot.label)
                        )
                        depots_result = await db.execute(depots_query)
                        depots = depots_result.scalars().all()
                        
                        print(f"         🏪 Depots: {len(depots)}")
                        for depot in depots:
                            print(f"            - {depot.label} (Capacity: {depot.capacity})")
                
                # Also check if there are any depots directly linked to scenario (shouldn't be any based on model)
                direct_depots_query = (
                    select(Depot)
                    .where(Depot.scenario_id == scenario.id)
                )
                direct_depots_result = await db.execute(direct_depots_query)
                direct_depots = direct_depots_result.scalars().all()
                
                print(f"   🏪 Direct depots (total): {len(direct_depots)}")
                print()
                
            # Check total depot count
            total_depots_query = select(Depot)
            total_depots_result = await db.execute(total_depots_query)
            total_depots = total_depots_result.scalars().all()
            
            print(f"🏪 TOTAL DEPOTS IN DATABASE: {len(total_depots)}\n")
            
            # Check if there are orphaned depots (depots without results)
            orphaned_query = text("""
                SELECT d.id, d.label, d.scenario_id, d.result_id
                FROM depots d
                LEFT JOIN siting_results sr ON d.result_id = sr.id
                WHERE sr.id IS NULL
            """)
            orphaned_result = await db.execute(orphaned_query)
            orphaned_depots = orphaned_result.fetchall()
            
            if orphaned_depots:
                print(f"⚠️  Found {len(orphaned_depots)} orphaned depots (depots without valid results):")
                for depot in orphaned_depots:
                    print(f"   - Depot {depot.id} ({depot.label}) - Result ID: {depot.result_id}")
            else:
                print("✅ No orphaned depots found")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            raise

if __name__ == "__main__":
    asyncio.run(debug_depot_data())
