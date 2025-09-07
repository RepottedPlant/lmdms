# 001-foundation-setup.md

## What we added

### Project Structure
- **FastAPI Application**: Complete project structure with proper module organization
  - `app/` - Main application directory
  - `app/core/` - Core configuration modules
  - `app/api/v1/` - API version 1 with endpoints structure
  - `app/models/` - Database models (base, core, siting, routing)
  - `migrations/` - Custom SQL migration system

### Configuration
- **Environment Management**: Pydantic-based settings with `.env` support
- **Custom Ports**: Using non-standard ports to avoid conflicts:
  - API: 8001 (instead of 8000)
  - PostgreSQL: 5433 (instead of 5432)
  - Redis: 6380 (instead of 6379)

### Advanced Analytics (WarehouseCalculator v2.0)
- **Adaptive Silhouette Scoring**: 4-tier algorithm for optimal cluster validation
  - Exact calculation for small datasets (≤1,000 orders)
  - Spatial sampling for medium datasets (1,000-10,000 orders)
  - k-NN approximation for large datasets (10,000-50,000 orders) 
  - Centroid fallback for very large datasets (>50,000 orders)
- **Geographic Accuracy**: Proper Haversine distance calculations in kilometers
- **Spatial Sampling**: Performance optimization for large datasets
- **Multi-City Support**: City-specific analytics with PostGIS geography
- **Algorithm Selection**: Multiple methods (adaptive_silhouette, hybrid, elbow, gap_statistic)

### Database Infrastructure
- **PostgreSQL + PostGIS**: Running in Docker container
- **Docker Compose**: Database orchestration with proper networking
- **Custom Migration System**: SQL-based migration system (replaced Alembic)
- **Database Models**: Core operational tables defined:
  - `drivers` - Driver information and credentials
  - `vehicles` - Fleet management with capacity constraints
  - `orders` - Delivery orders with geospatial data
  - `notifications` - Communication system
  - `siting_scenarios` - Depot optimization scenarios

### API Foundation
- **FastAPI App**: Running on port 8001 with auto-documentation
- **Health Checks**: Basic monitoring endpoint (`/healthz`)
- **CORS**: Configured for development
- **API Documentation**: Available at `/docs` and `/redoc`
- **Endpoint Structure**: Placeholder endpoints for orders, vehicles, drivers

## What exists so far

### Modules
- ✅ Core configuration system (`app.core.config`)
- ✅ Database connection and session management (`app.models.base`)
- ✅ API router structure (`app.api.v1.router`)
- ✅ Basic endpoint stubs (orders, vehicles, drivers)

### Tables (Ready to Create)
- ✅ `drivers` - Driver management
- ✅ `vehicles` - Fleet information
- ✅ `orders` - Delivery orders with PostGIS geometry
- ✅ `notifications` - Alert system
- ✅ `siting_scenarios` - Optimization scenarios

### Endpoints/Services
- ✅ `GET /healthz` - Health check
- ✅ `GET /api/v1/` - API information
- 🚧 `GET /api/v1/orders` - Orders listing (stub)
- 🚧 `GET /api/v1/vehicles` - Vehicle management (stub)
- 🚧 `GET /api/v1/drivers` - Driver management (stub)

### Infrastructure
- ✅ PostgreSQL + PostGIS (Docker)
- ✅ Custom SQL migrations
- ✅ FastAPI application server
- ✅ Environment configuration

## What's next (ordered checklist)

### Step 3: Database Migration & Data Ingestion
1. [ ] Run initial migration to create tables
2. [ ] Create CLI tool for data ingestion (`app.cli.ingest_orders`)
3. [ ] Load Jilin CSV data into orders table
4. [ ] Add data validation and error handling
5. [ ] Test data integrity

### Step 4: Data Mapping Tool
1. [ ] Create schema-agnostic mapping module (`app.mapping`)
2. [ ] Auto-detection for lat/lon/date columns
3. [ ] Template system for column mapping
4. [ ] CSV to demand_points conversion
5. [ ] Weight defaulting and validation

### Step 5: Basic API Implementation
1. [ ] Implement actual CRUD operations for orders
2. [ ] Add proper Pydantic schemas
3. [ ] Database dependency injection
4. [ ] Error handling and validation
5. [ ] Pagination and filtering

### Step 6: Depot Siting (Headless)
1. [ ] OSRM integration for distance matrices
2. [ ] P-median and P-center algorithms
3. [ ] Facility location optimization
4. [ ] Results storage in database
5. [ ] KPI calculation and storage

## Decisions & assumptions

### Technical Stack
- **FastAPI**: Chosen for modern Python API development with auto-documentation
- **PostgreSQL + PostGIS**: Required for geospatial operations and industry standard
- **Custom Migrations**: SQL-based migration system for better control and reliability
- **Docker**: For consistent development environment
- **Pydantic v2**: For modern data validation and serialization

### Port Configuration
- **API Port 8001**: Avoids conflict with common development servers
- **DB Port 5433**: Avoids conflict with local PostgreSQL installations
- **Redis Port 6380**: Avoids conflict with local Redis installations

### Database Design
- **UUID Primary Keys**: For better distributed system compatibility
- **Geography Type**: Using PostGIS Geography for accurate distance calculations
- **JSONB Fields**: For flexible metadata storage (params, payload, kpis)
- **Proper Indexing**: GiST indexes for spatial queries

### Development Approach
- **Incremental**: Build and test each component before moving to next
- **Testable**: Each step should be independently verifiable
- **No Containers Initially**: Direct development, containerize at the end

## Open questions

1. **Data Sources**: How to handle multiple cities' data formats consistently?
2. **OSRM Instance**: Use public OSRM or set up local instance for production?
3. **Optimization Algorithms**: Which specific facility location algorithms to implement first?
4. **Frontend Technology**: React + Leaflet vs MapLibre GL for mapping?
5. **Authentication**: What level of security needed for the API?
6. **Scalability**: Database partitioning strategy for large datasets?
7. **Real-time Updates**: WebSocket vs polling for live tracking?

## Testing Status

### Manual Testing Completed
- ✅ FastAPI server starts successfully
- ✅ Health check endpoint responds correctly
- ✅ API documentation accessible
- ✅ Database container starts and accepts connections
- ✅ Custom migration system operational

### Next Testing Priorities
1. Database table creation
2. Data ingestion pipeline
3. API endpoint functionality
4. Geospatial query performance
