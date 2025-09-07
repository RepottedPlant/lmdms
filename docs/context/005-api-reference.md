# 005-api-reference.md

## API Reference - Delivery Optimization System

### Base URL
```
http://localhost:8001/api/v1
```

### Authentication
Currently no authentication required for development environment.

## Core Endpoints

### Health Check

#### GET /health
System health status

**Response:**
```json
{
  "status": "ok",
  "service": "delivery-optimization"
}
```

## Orders Management

### GET /orders/
List orders with pagination and filtering

**Parameters:**
- `page` (int): Page number (default: 1)
- `size` (int): Items per page (default: 100, max: 1000)
- `lat` (float): Latitude for proximity search
- `lon` (float): Longitude for proximity search  
- `radius` (float): Search radius in kilometers

**Response:**
```json
{
  "items": [
    {
      "id": "uuid",
      "ts": "2023-05-15T10:30:00Z",
      "lat": 43.8506,
      "lon": 126.5722,
      "weight": 1.5,
      "address": "Jilin City, China"
    }
  ],
  "total": 31415,
  "page": 1,
  "size": 100,
  "pages": 315
}
```

### POST /orders/
Create new order

**Request Body:**
```json
{
  "ts": "2023-05-15T10:30:00Z",
  "lat": 43.8506,
  "lon": 126.5722,
  "weight": 1.5,
  "address": "Jilin City, China",
  "customer_name": "John Doe",
  "phone": "+86-138-0000-0000"
}
```

### GET /orders/{order_id}
Get specific order details

**Response:**
```json
{
  "id": "uuid",
  "ts": "2023-05-15T10:30:00Z",
  "lat": 43.8506,
  "lon": 126.5722,
  "weight": 1.5,
  "address": "Jilin City, China",
  "customer_name": "John Doe",
  "phone": "+86-138-0000-0000"
}
```

### GET /orders/stats
Order statistics and overview

**Response:**
```json
{
  "total_orders": 31415,
  "date_range": {
    "start": "2023-05-01T00:00:00Z",
    "end": "2023-10-31T23:59:59Z"
  },
  "geographic_bounds": {
    "min_lat": 43.837,
    "max_lat": 43.886,
    "min_lon": 126.545,
    "max_lon": 126.598
  },
  "weight_stats": {
    "total": 31415.0,
    "average": 1.0,
    "min": 1.0,
    "max": 1.0
  }
}
```

## Cities Analytics

### GET /cities/
List all available cities for analysis

**Response:**
```json
{
  "cities": [
    {
      "id": 1,
      "name": "Jilin",
      "country": "China",
      "total_orders": 31415,
      "geographic_bounds": {
        "min_lat": 43.837,
        "max_lat": 43.886,
        "min_lon": 126.545,
        "max_lon": 126.598
      }
    }
  ]
}
```

### GET /cities/{city_id}/orders
Get orders for specific city

**Parameters:**
- `page` (int): Page number (default: 1)
- `size` (int): Items per page (default: 100)

**Response:**
Same format as `/orders/` endpoint

### POST /cities/{city_id}/analyze
Warehouse optimization for specific city

**Request Body:**
Same as `/depot/analyze` endpoint

**Response:**
Same as `/depot/analyze` endpoint with city-specific results

## Depot Optimization

### POST /depot/analyze
Complete warehouse optimization analysis using WarehouseCalculator v2.0

**Request Body:**
```json
{
  "num_depots": 3,
  "cost_per_km": 0.5,
  "fixed_cost_per_depot": 5000,
  "time_per_km": 2.0,
  "max_iterations": 300,
  "random_state": 42,
  "selection_method": "adaptive_silhouette",
  "use_spatial_sampling": true,
  "max_sample_size": 10000
}
```

**Response:**
```json
{
  "optimization_id": "uuid",
  "num_depots": 3,
  "total_orders": 1000,
  "depot_locations": [
    {
      "depot_id": 1,
      "lat": 43.8506,
      "lon": 126.5722,
      "orders_assigned": 334
    }
  ],
  "performance_metrics": {
    "total_cost": 3250.75,
    "average_distance_km": 1.65,
    "cost_per_order": 3.25,
    "delivery_cost": 825.75,
    "fixed_cost": 2425.0,
    "total_coverage_area_km2": 125.4
  },
  "algorithm_analysis": {
    "selection_method": "adaptive_silhouette",
    "silhouette_score": 0.759,
    "confidence_level": "high",
    "spatial_sampling_used": true,
    "sample_size": 8500,
    "execution_time_seconds": 12.3
  },
  "coverage_analysis": {
    "orders_within_5km": 98.5,
    "orders_within_10km": 100.0,
    "average_distance_km": 1.65
  }
}
```

### GET /depot/quick-analysis
Simplified optimization with default parameters

**Parameters:**
- `num_depots` (int): Number of depots (default: 2)

**Response:**
Same as analyze endpoint with default parameters applied

### GET /depot/coverage
Coverage analysis for specific depot locations

**Parameters:**
- `depots` (string): JSON array of depot coordinates
  Example: `[{"lat": 43.85, "lon": 126.57}]`

**Response:**
```json
{
  "depot_locations": [
    {
      "lat": 43.85,
      "lon": 126.57,
      "orders_within_5km": 450,
      "orders_within_10km": 650,
      "average_distance": 2.3
    }
  ],
  "overall_coverage": {
    "total_orders": 1000,
    "covered_orders": 950,
    "coverage_percentage": 95.0
  }
}
```

### GET /depot/metrics/summary
Dataset overview and optimization recommendations

**Response:**
```json
{
  "dataset_summary": {
    "total_orders": 31415,
    "geographic_area": "Jilin, China",
    "data_quality": "High",
    "coordinate_coverage": {
      "lat_range": [43.837, 43.886],
      "lon_range": [126.545, 126.598]
    }
  },
  "recommendations": {
    "optimal_depot_count": 3,
    "reasoning": "Based on order density and geographic distribution",
    "expected_cost_per_order": 2.85,
    "expected_coverage": 98.2
  }
}
```

## Async Dataset Import

### POST /async/validate-csv-async
Validate CSV file structure and content

**Request:**
- Multipart form data with CSV file

**Response:**
```json
{
  "valid": true,
  "total_rows": 31415,
  "null_coordinates": 0,
  "columns": ["lat", "lng", "delivery_timestamp"],
  "sample_data": [
    {
      "lat": 43.8506,
      "lng": 126.5722,
      "delivery_timestamp": "2023-05-15 10:30:00"
    }
  ]
}
```

### POST /async/import-csv-async
Start background CSV import job

**Request:**
- Multipart form data with CSV file
- `clear_existing` (bool): Clear existing data
- `batch_size` (int): Records per batch

**Response:**
```json
{
  "job_id": "uuid",
  "status": "started",
  "message": "Import job started for dataset.csv"
}
```

### GET /async/import-status/{job_id}
Get import job status and progress

**Response:**
```json
{
  "status": "running",
  "progress": 65.5,
  "imported": 20000,
  "skipped": 15,
  "current_batch": 41,
  "total_batches": 63,
  "elapsed_seconds": 125.3,
  "errors": []
}
```

**Status Values:**
- `started`: Job initiated
- `running`: Import in progress  
- `completed`: Import finished successfully
- `failed`: Import failed with errors

### GET /async/database-status
Current database status and health

**Response:**
```json
{
  "total_orders": 31415,
  "recent_orders": 0,
  "status": "healthy"
}
```

### GET /async/clear-jobs
Clear completed/failed jobs from memory

**Response:**
```json
{
  "message": "Cleared 5 completed jobs",
  "active_jobs": 2
}
```

## Error Responses

### Standard Error Format
```json
{
  "detail": "Error description",
  "error_code": "VALIDATION_ERROR",
  "status_code": 400
}
```

### Common Status Codes
- `200`: Success
- `400`: Bad Request - Invalid parameters
- `404`: Not Found - Resource doesn't exist
- `422`: Validation Error - Invalid data format
- `500`: Internal Server Error - Server issue

## Rate Limiting

Current implementation has no rate limiting for development environment.
Production deployment should implement appropriate rate limiting.

## Pagination

All list endpoints support pagination:
- `page`: Page number (1-based)
- `size`: Items per page (max 1000)

Response includes pagination metadata:
```json
{
  "items": [...],
  "total": 31415,
  "page": 1, 
  "size": 100,
  "pages": 315
}
```

## Algorithm Parameters

### Selection Methods

**Available Methods:**
- `hybrid`: Uses adaptive silhouette scoring with fallback to elbow method
- `adaptive_silhouette`: 4-tier adaptive silhouette scoring (default, recommended)
- `elbow`: Traditional elbow method for cluster validation
- `gap_statistic`: Gap statistic method for optimal cluster count

### Adaptive Silhouette Scoring

The WarehouseCalculator v2.0 uses a 4-tier adaptive approach:

1. **Exact Calculation** (n ≤ 1,000): Full silhouette computation
2. **Spatial Sampling** (1,000 < n ≤ 10,000): Random spatial sampling
3. **k-NN Approximation** (10,000 < n ≤ 50,000): k-nearest neighbors approximation
4. **Centroid Fallback** (n > 50,000): Distance to cluster centroids

**Algorithm Parameters:**
- `max_sample_size` (int): Maximum sample size for spatial sampling (default: 10000)
- `use_spatial_sampling` (bool): Enable spatial sampling optimization (default: true)
- `knn_neighbors` (int): Number of neighbors for k-NN approximation (default: 50)

### Geographic Accuracy

All distance calculations use proper geographic methods:
- **Haversine Distance**: Great-circle distance calculations in kilometers
- **Coordinate Projection**: UTM projection for accurate area calculations
- **Area Calculations**: Proper km² measurements instead of degree² approximations

## Geographic Data Format

All geographic coordinates use EPSG:4326 (WGS84):
- Latitude: -90 to 90 degrees
- Longitude: -180 to 180 degrees
- Format: Decimal degrees (e.g., 43.8506, 126.5722)

## Data Validation

### Order Validation
- `lat`, `lon`: Required, valid coordinates
- `ts`: Valid ISO 8601 timestamp
- `weight`: Positive number
- `phone`: Valid phone number format

### CSV Import Validation
- Required columns: `lat`, `lng` (or variations)
- Optional columns: timestamp, weight, address
- Automatic column detection and mapping
- Outlier detection and filtering
