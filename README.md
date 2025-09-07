# 🚚 Delivery Optimization System

> **Complete end-to-end logistics optimization platform with AI-powered depot siting and interactive visualization**

![System Status](https://img.shields.io/badge/Status-Fully%20Operational-brightgreen)
![Backend](https://img.shields.io/badge/Backend-FastAPI-009688)
![Frontend](https://img.shields.io/badge/Frontend-Streamlit-FF6B6B)
![Database](https://img.shields.io/badge/Database-PostgreSQL%2BPostGIS-336791)
![AI](https://img.shields.io/badge/AI-K--means%20Clustering-4CAF50)

## 🚀 Quick Start

### Start the System
```bash
# 1. Start Backend API (Terminal 1)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

# 2. Start Dashboard (Terminal 2)
cd dashboard && streamlit run main.py --server.port 8501
```

### Access Points
- **📊 Interactive Dashboard**: http://localhost:8501
- **📖 API Documentation**: http://localhost:8001/docs
- **🗄️ Database Admin**: pgAdmin on port 5050

## ✨ Features

### 🎯 AI-Powered Depot Optimization
- **K-means Clustering**: Machine learning algorithm for optimal depot placement
- **Real Geographic Data**: 1000+ delivery orders from Jilin, China
- **Cost Optimization**: Configurable delivery and fixed costs
- **Performance**: Sub-2-second optimization analysis

### 📊 Interactive Dashboard
- **Real-time Optimization**: Live depot placement analysis
- **Interactive Maps**: Folium-powered geographic visualization  
- **Analytics Charts**: Plotly charts for performance metrics
- **Export Features**: JSON/CSV download capabilities

### 🌐 Complete REST API
- **Orders Management**: Full CRUD with geospatial search
- **Depot Optimization**: Analysis, coverage, and recommendations
- **OpenAPI Documentation**: Auto-generated API docs
- **Spatial Queries**: PostGIS-powered geographic operations

## Setup

1. **Install dependencies**:
   ```bash
   pip install -e .
   ```

2. **Database setup**:
   - Install PostgreSQL with PostGIS extension
   - Create database: `delivery_opt`
   - Update DATABASE_URL in `.env`

3. **Environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

4. **Run migrations**:
   ```bash
   python migrations/migrate.py migrate
   ```

5. **Start the API**:
   ```bash
   python -m app.main
   ```

## Database Management

**pgAdmin Access**:
- URL: <http://localhost:5050>
- Email: admin@delivery-opt.com
- Password: admin

The database server is pre-configured in pgAdmin as "Delivery Optimization DB".

**Direct Database Access**:
```bash
# Using psql
psql -h localhost -p 5433 -U postgres -d delivery_opt

# Using Docker
docker exec -it delivery_opt_db psql -U postgres -d delivery_opt
```

## Ports Used

- API: 8001 (instead of default 8000)
- Database: 5433 (instead of default 5432)
- pgAdmin: 5050 (database management UI)
- Redis: 6380 (instead of default 6379)

## Development

Run in development mode:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

## API Documentation

Once running, visit:

- **Swagger UI**: <http://localhost:8001/docs>
- **ReDoc**: <http://localhost:8001/redoc>
- **pgAdmin**: <http://localhost:5050> (admin@delivery-opt.com / admin123)
"# lmdms-fyp-project" 
