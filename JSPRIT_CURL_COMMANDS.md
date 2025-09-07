# 🚀 Complete jsprit Service curl Commands

## 1. Health Check
```bash
curl -X GET http://localhost:8080/api/v1/vrp/health
```

## 2. Synchronous VRP Optimization (Get immediate results)
```bash
curl -X POST http://localhost:8080/api/v1/vrp/optimize/sync \
  -H "Content-Type: application/json" \
  -d '{
    "orders": [
      {
        "id": "order_1",
        "location": {
          "lat": 22.5726,
          "lng": 88.3639
        },
        "demand": {
          "weight": 5.0,
          "volume": 0.1
        },
        "service_time": 5.0,
        "time_windows": [
          {
            "start": 480,
            "end": 600
          }
        ]
      },
      {
        "id": "order_2", 
        "location": {
          "lat": 22.5800,
          "lng": 88.3700
        },
        "demand": {
          "weight": 8.0,
          "volume": 0.15
        },
        "service_time": 7.0,
        "time_windows": [
          {
            "start": 540,
            "end": 720
          }
        ]
      },
      {
        "id": "order_3",
        "location": {
          "lat": 22.5650,
          "lng": 88.3550
        },
        "demand": {
          "weight": 3.0,
          "volume": 0.08
        },
        "service_time": 4.0,
        "time_windows": [
          {
            "start": 600,
            "end": 780
          }
        ]
      }
    ],
    "depots": [
      {
        "id": "main_depot",
        "location": {
          "lat": 22.5726,
          "lng": 88.3639
        }
      }
    ],
    "vehicle_types": [
      {
        "type_id": "motorcycle",
        "capacity": {
          "weight": 30.0,
          "volume": 0.2
        },
        "fixed_cost": 50.0,
        "variable_cost": 0.8,
        "max_vehicles": 3,
        "working_hours": 8.0
      },
      {
        "type_id": "van",
        "capacity": {
          "weight": 1000.0,
          "volume": 5.0
        },
        "fixed_cost": 150.0,
        "variable_cost": 0.5,
        "max_vehicles": 2,
        "working_hours": 10.0
      }
    ],
    "constraints": {
      "max_route_time": 480.0,
      "fleet_size_type": "FINITE"
    },
    "optimization_config": {
      "max_iterations": 1000,
      "num_threads": 4,
      "time_limit_seconds": 30
    }
  }'
```

## 3. Asynchronous VRP Optimization (Get job ID, check status later)
```bash
# Start optimization job
curl -X POST http://localhost:8080/api/v1/vrp/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "orders": [
      {
        "id": "order_1",
        "location": {
          "lat": 22.5726,
          "lng": 88.3639
        },
        "demand": {
          "weight": 5.0,
          "volume": 0.1
        },
        "service_time": 5.0,
        "time_windows": [
          {
            "start": 480,
            "end": 600
          }
        ]
      }
    ],
    "depots": [
      {
        "id": "main_depot",
        "location": {
          "lat": 22.5726,
          "lng": 88.3639
        }
      }
    ],
    "vehicle_types": [
      {
        "type_id": "motorcycle",
        "capacity": {
          "weight": 30.0,
          "volume": 0.2
        },
        "fixed_cost": 50.0,
        "variable_cost": 0.8,
        "max_vehicles": 2,
        "working_hours": 8.0
      }
    ],
    "constraints": {
      "max_route_time": 480.0,
      "fleet_size_type": "FINITE"
    },
    "optimization_config": {
      "max_iterations": 1000,
      "num_threads": 4,
      "time_limit_seconds": 30
    }
  }'
```

## 4. Check Job Status (Use job ID from async response)
```bash
# Replace JOB_ID with the actual job ID returned from async call
curl -X GET http://localhost:8080/api/v1/vrp/jobs/JOB_ID
```

## Time Parameters Explanation

### **Time Windows (minutes from start of day)**
- `"start": 480` = 8:00 AM (480 minutes = 8 hours)
- `"end": 600` = 10:00 AM (600 minutes = 10 hours)
- `"start": 540` = 9:00 AM (540 minutes = 9 hours)
- `"end": 720` = 12:00 PM (720 minutes = 12 hours)

### **Working Hours**
- `"working_hours": 8.0` = 8-hour shift
- `"working_hours": 10.0` = 10-hour shift

### **Service Time**
- `"service_time": 5.0` = 5 minutes per delivery

### **Route Constraints**
- `"max_route_time": 480.0` = Maximum 8 hours per route

## Quick Test Commands

### Simple Test (Minimal payload):
```bash
curl -X POST http://localhost:8080/api/v1/vrp/optimize/sync \
  -H "Content-Type: application/json" \
  -d '{
    "orders": [
      {
        "id": "test_order",
        "location": {"lat": 22.5726, "lng": 88.3639},
        "demand": {"weight": 5.0}
      }
    ],
    "depots": [
      {
        "id": "test_depot",
        "location": {"lat": 22.5726, "lng": 88.3639}
      }
    ],
    "vehicle_types": [
      {
        "type_id": "test_vehicle",
        "capacity": {"weight": 100.0},
        "fixed_cost": 100.0,
        "variable_cost": 1.0
      }
    ]
  }'
```

### Expected Response Format:
```json
{
  "job_id": "uuid-string",
  "status": "COMPLETED",
  "routes": [
    {
      "vehicle_id": "vehicle_1",
      "vehicle_type": "motorcycle",
      "stops": [
        {
          "location_id": "order_1",
          "arrival_time": 490.0,
          "departure_time": 495.0,
          "service_time": 5.0
        }
      ],
      "distance": 12.5,
      "duration": 45.0,
      "cost": 125.0
    }
  ],
  "total_cost": 125.0,
  "total_distance": 12.5,
  "total_duration": 45.0,
  "unassigned_jobs": [],
  "computation_time": 2.3
}
```

## 🚀 Usage Tips

1. **Start with the simple test** to verify your service is working
2. **Use sync endpoint** for immediate results (recommended for testing)
3. **Use async endpoint** for large problems that take longer to solve
4. **Time values are in minutes** from start of day (00:00)
5. **Coordinates are in decimal degrees** (latitude, longitude)

Your jsprit service should be running on `http://localhost:8080` 🎯
