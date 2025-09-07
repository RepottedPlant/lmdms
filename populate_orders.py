#!/usr/bin/env python3
"""
Script to populate orders with random customer data (weight, volume, customer name, address, phone)
This script updates existing orders in the database with realistic random data.
"""

import asyncio
import random
import uuid
from typing import List
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from faker import Faker

# Import your database and models
from app.db.database import async_session_maker
from app.models.core import Order

# Initialize Faker for generating realistic data
fake = Faker()

# Define realistic weight and volume ranges for different package types
PACKAGE_TYPES = {
    'small_envelope': {'weight': (0.1, 0.5), 'volume': (0.001, 0.005)},    # Documents, letters
    'small_package': {'weight': (0.5, 2.0), 'volume': (0.005, 0.02)},     # Books, small items
    'medium_package': {'weight': (2.0, 10.0), 'volume': (0.02, 0.1)},     # Clothing, electronics
    'large_package': {'weight': (10.0, 30.0), 'volume': (0.1, 0.5)},      # Household items
    'bulk_item': {'weight': (30.0, 100.0), 'volume': (0.5, 2.0)},         # Furniture parts, appliances
}

# Package type distribution (probability weights)
PACKAGE_DISTRIBUTION = {
    'small_envelope': 0.25,
    'small_package': 0.35,
    'medium_package': 0.25,
    'large_package': 0.12,
    'bulk_item': 0.03,
}

def generate_random_package_data():
    """Generate random weight and volume based on realistic package types"""
    # Choose package type based on distribution
    package_type = random.choices(
        list(PACKAGE_DISTRIBUTION.keys()),
        weights=list(PACKAGE_DISTRIBUTION.values())
    )[0]
    
    # Get weight and volume ranges for the chosen package type
    weight_range = PACKAGE_TYPES[package_type]['weight']
    volume_range = PACKAGE_TYPES[package_type]['volume']
    
    # Generate random values within the ranges
    weight = round(random.uniform(*weight_range), 2)
    volume = round(random.uniform(*volume_range), 4)
    
    return weight, volume

def generate_customer_data():
    """Generate realistic customer data"""
    customer_name = fake.name()
    # Generate address with city, state, and postal code
    address = f"{fake.street_address()}, {fake.city()}, {fake.state_abbr()} {fake.zipcode()}"
    # Generate phone number in a common format
    phone = fake.phone_number()
    
    return customer_name, address, phone

async def update_orders_with_random_data(batch_size: int = 1000, max_orders: int = None):
    """
    Update existing orders with random customer data
    
    Args:
        batch_size: Number of orders to process in each batch
        max_orders: Maximum number of orders to update (None for all)
    """
    async with async_session_maker() as session:
        try:
            # Get total count of orders
            count_query = select(Order.id)
            result = await session.execute(count_query)
            total_orders = len(result.scalars().all())
            
            print(f"Found {total_orders} orders in database")
            
            if max_orders:
                total_orders = min(total_orders, max_orders)
                print(f"Limiting update to {total_orders} orders")
            
            # Process orders in batches
            updated_count = 0
            for offset in range(0, total_orders, batch_size):
                # Fetch batch of orders
                query = select(Order.id).offset(offset).limit(batch_size)
                result = await session.execute(query)
                order_ids = result.scalars().all()
                
                if not order_ids:
                    break
                
                print(f"Processing batch {offset//batch_size + 1}: orders {offset+1}-{min(offset+batch_size, total_orders)}")
                
                # Generate updates for this batch
                updates = []
                for order_id in order_ids:
                    weight, volume = generate_random_package_data()
                    customer_name, address, phone = generate_customer_data()
                    
                    updates.append({
                        'id': order_id,
                        'weight': weight,
                        'volume': volume,
                        'customer_name': customer_name,
                        'address': address,
                        'phone': phone
                    })
                
                # Bulk update using SQLAlchemy's bulk_update_mappings
                await session.execute(
                    update(Order),
                    updates
                )
                
                updated_count += len(updates)
                print(f"Updated {len(updates)} orders in this batch (Total: {updated_count})")
                
                # Commit after each batch
                await session.commit()
            
            print(f"\n✅ Successfully updated {updated_count} orders with random customer data!")
            
        except Exception as e:
            print(f"❌ Error updating orders: {e}")
            await session.rollback()
            raise

async def verify_updates(sample_size: int = 10):
    """Verify that the updates were applied correctly by checking a sample of orders"""
    async with async_session_maker() as session:
        # Get a random sample of orders
        query = select(Order).limit(sample_size)
        result = await session.execute(query)
        orders = result.scalars().all()
        
        print(f"\n📊 Sample of updated orders:")
        print("-" * 120)
        print(f"{'ID':<36} {'Customer Name':<20} {'Weight':<8} {'Volume':<8} {'Phone':<15} {'Address':<30}")
        print("-" * 120)
        
        for order in orders:
            address_short = (order.address[:27] + "...") if order.address and len(order.address) > 30 else (order.address or "N/A")
            print(f"{str(order.id):<36} {(order.customer_name or 'N/A')[:19]:<20} {order.weight or 0:<8.2f} {order.volume or 0:<8.4f} {(order.phone or 'N/A')[:14]:<15} {address_short:<30}")

async def get_statistics():
    """Get statistics about the updated data"""
    async with async_session_maker() as session:
        # Get basic statistics
        query = select(
            Order.weight,
            Order.volume,
            Order.customer_name,
            Order.address,
            Order.phone
        ).where(Order.weight.isnot(None))
        
        result = await session.execute(query)
        orders = result.all()
        
        if not orders:
            print("No orders with weight data found")
            return
        
        weights = [o.weight for o in orders if o.weight]
        volumes = [o.volume for o in orders if o.volume]
        
        print(f"\n📈 Data Statistics:")
        print(f"Orders with data: {len(orders)}")
        print(f"Weight range: {min(weights):.2f}kg - {max(weights):.2f}kg (avg: {sum(weights)/len(weights):.2f}kg)")
        print(f"Volume range: {min(volumes):.4f}m³ - {max(volumes):.4f}m³ (avg: {sum(volumes)/len(volumes):.4f}m³)")
        print(f"Customer names populated: {sum(1 for o in orders if o.customer_name)}")
        print(f"Addresses populated: {sum(1 for o in orders if o.address)}")
        print(f"Phone numbers populated: {sum(1 for o in orders if o.phone)}")

async def main():
    """Main function to run the script"""
    print("🚀 Starting Order Data Population Script")
    print("=" * 60)
    
    # Ask user for confirmation
    try:
        response = input("This will update ALL orders in the database with random customer data. Continue? (y/N): ")
        if response.lower() != 'y':
            print("Operation cancelled.")
            return
        
        # Ask for optional limits
        max_orders = input("Enter maximum number of orders to update (press Enter for all): ").strip()
        max_orders = int(max_orders) if max_orders else None
        
        batch_size = input("Enter batch size (default 1000): ").strip()
        batch_size = int(batch_size) if batch_size else 1000
        
        print(f"\nConfiguration:")
        print(f"- Max orders: {'All' if max_orders is None else max_orders}")
        print(f"- Batch size: {batch_size}")
        print()
        
        # Run the update
        await update_orders_with_random_data(batch_size=batch_size, max_orders=max_orders)
        
        # Verify the updates
        await verify_updates(sample_size=10)
        
        # Show statistics
        await get_statistics()
        
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
    except Exception as e:
        print(f"\n❌ Script failed: {e}")
        raise

if __name__ == "__main__":
    # Install required package if not already installed
    try:
        import faker
    except ImportError:
        print("Installing required package: faker")
        import subprocess
        subprocess.check_call(["pip", "install", "faker"])
        from faker import Faker
        fake = Faker()
    
    # Run the script
    asyncio.run(main())
