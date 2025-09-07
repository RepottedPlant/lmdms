# 004-deployment-guide.md

## Deployment Guide - Delivery Optimization System

### Prerequisites

#### System Requirements
- Python 3.11 or higher
- PostgreSQL 14+ with PostGIS extension
- 4GB RAM minimum (8GB recommended)
- 10GB disk space for database and application

#### Required Software
- Git for version control
- PostgreSQL with PostGIS extension
- Python package manager (pip)

#### WarehouseCalculator v2.0 Dependencies
- **scikit-learn 1.3+**: For adaptive silhouette scoring algorithms
- **pyproj 3.6+**: For accurate geographic coordinate transformations
- **geopy 2.3+**: For Haversine distance calculations
- **numpy 1.24+**: For spatial sampling and k-NN approximations

### Environment Setup

#### 1. Clone Repository
```bash
git clone <repository-url>
cd delivery-optimization-system
```

#### 2. Install Dependencies
```bash
pip install -e .
```

#### 3. Database Configuration
```bash
# Create PostgreSQL database
createdb -U postgres delivery_opt

# Enable PostGIS extension
psql -U postgres -d delivery_opt -c "CREATE EXTENSION postgis;"
```

#### 4. Environment Variables
Create `.env` file in project root:
```env
DATABASE_URL=postgresql://postgres:password@localhost:5433/delivery_opt
API_HOST=0.0.0.0
API_PORT=8001
API_RELOAD=true
DATABASE_ECHO=false
```

#### 5. Database Migration
```bash
python check_database_setup.py
```

### Production Deployment

#### Option 1: Docker Deployment (Recommended)
```bash
# Start all services
docker-compose up -d

# Verify services
docker-compose ps
```

#### Option 2: Manual Deployment
```bash
# Terminal 1: Start Backend API
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001

# Terminal 2: Start Dashboard
cd dashboard
streamlit run main.py --server.port 8501
```

### Service Configuration

#### Backend API (Port 8001)
- **Health Check**: `GET /health`
- **API Documentation**: `GET /docs`
- **Database Status**: `GET /api/v1/async/database-status`

#### Frontend Dashboard (Port 8501)
- **Main Interface**: http://localhost:8501
- **Auto-refresh**: Built-in for real-time updates
- **File Upload**: Supports up to 1GB CSV files

#### Database (Port 5433)
- **Direct Access**: `psql -h localhost -p 5433 -U postgres -d delivery_opt`
- **Admin Interface**: pgAdmin on port 5050
- **Connection String**: `postgresql://postgres:password@localhost:5433/delivery_opt`

### Monitoring and Maintenance

#### Health Checks
```bash
# API Health
curl http://localhost:8001/health

# Database Status
curl http://localhost:8001/api/v1/async/database-status

# Dashboard Status
curl http://localhost:8501/health
```

#### Log Monitoring
- **API Logs**: Check terminal output or configure logging
- **Database Logs**: PostgreSQL log files
- **Dashboard Logs**: Streamlit console output

#### Backup Procedures
```bash
# Database Backup
pg_dump -h localhost -p 5433 -U postgres delivery_opt > backup.sql

# Restore Database
psql -h localhost -p 5433 -U postgres delivery_opt < backup.sql
```

### Troubleshooting

#### Common Issues

**Database Connection Errors:**
- Verify PostgreSQL is running on port 5433
- Check credentials in `.env` file
- Ensure PostGIS extension is installed

**Import Failures:**
- Check CSV file format and encoding
- Verify required columns (lat, lng) are present
- Monitor async job status for detailed errors

**Performance Issues:**
- Check database indexes are created
- Monitor memory usage during large imports
- Consider batch size adjustment for imports

#### Performance Optimization

**Database Tuning:**
```sql
-- Increase shared buffers
ALTER SYSTEM SET shared_buffers = '256MB';

-- Optimize for spatial queries
ALTER SYSTEM SET effective_cache_size = '1GB';
```

**API Optimization:**
- Enable response compression
- Configure connection pooling
- Implement request rate limiting

### Scaling Considerations

#### Horizontal Scaling
- Load balancer for multiple API instances
- Read replicas for database queries
- Distributed file storage for CSV uploads

#### Vertical Scaling
- Increase server resources (CPU, RAM)
- Optimize database configuration
- Enable query result caching

### Security Configuration

#### API Security
- Enable HTTPS in production
- Implement authentication and authorization
- Configure CORS policies appropriately

#### Database Security
- Use strong passwords
- Enable SSL connections
- Restrict network access

#### File Upload Security
- Validate file types and sizes
- Scan uploads for malware
- Implement user quotas

### Maintenance Tasks

#### Regular Maintenance
- Database vacuum and analyze
- Log rotation and cleanup
- Application dependency updates
- Security patch installation

#### Monitoring Setup
- Application performance monitoring
- Database query performance
- Disk space and memory usage
- Error rate and response time tracking

### Disaster Recovery

#### Backup Strategy
- Daily automated database backups
- Application configuration backups
- User-uploaded file backups
- Test restore procedures regularly

#### Recovery Procedures
- Database point-in-time recovery
- Application rollback procedures
- Data consistency verification
- Service restoration validation
