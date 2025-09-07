# Shared helpers/payloads for endpoint tests
from datetime import date, datetime
import uuid

API = "/api/v1"

def city_payload() -> dict:
    return {
        "name": f"Testopolis-{uuid.uuid4().hex[:6]}",
        "country": "Sri Lanka",
        "region": "Western",
        "timezone": "Asia/Colombo",
        "currency": "LKR",
        "center_lat": 6.9271,
        "center_lon": 79.8612,
        "population": 100000,
        "area_sq_km": 10.5,
        "is_active": True,
    }

def order_payload() -> dict:
    return {
        "ts": datetime.utcnow().isoformat(),
        "lat": 6.9271,
        "lon": 79.8612,
        "weight": 3.2,
        "volume": 0.05,
        "address": "123 Test Street",
        "customer_name": "Jane Doe",
        "phone": "+94-771234567",
        "notes": "Leave at door",
    }

def vehicle_driver_payload() -> dict:
    return {
        "vehicle_name": f"Van-{uuid.uuid4().hex[:4]}",
        "vehicle_type": "van",
        "capacity_weight": 900.0,
        "capacity_volume": 8.0,
        "driver_name": "John Driver",
        "driver_phone": "+94-771234567",
        "shift_start": "08:00:00",
        "shift_end": "18:00:00",
        "is_active": True,
    }

def siting_request(num=2) -> dict:
    return {
        "num_depots": num,
        "max_iterations": 100,
        "algorithm": "kmeans",
        "cost_per_km": 0.5,
        "time_per_km": 1.5,
        "depot_fixed_cost": 10000,
    }

def scenario_payload() -> dict:
    return {
        "name": f"Scenario-{uuid.uuid4().hex[:6]}",
        "description": "Smoke test scenario",
        "analysis_params": siting_request(2),
    }

def vrp_optimize_payload() -> dict:
    return {
        "scenario_id": str(uuid.uuid4()),
        "city_id": 1,
        "date": date.today().isoformat(),
        "vehicle_driver_ids": [],
        "service_time": 300,
        "max_distance": 50_000,
        "max_duration": 14_400,
    }
