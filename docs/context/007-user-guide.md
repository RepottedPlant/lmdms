# 007-user-guide.md

## User Guide - Delivery Optimization System

### Introduction

The Delivery Optimization System is a comprehensive platform for optimizing warehouse locations and managing delivery operations. This guide covers how to use both the web dashboard and API services.

## Getting Started

### System Requirements

- **Browser:** Chrome, Firefox, Safari, or Edge (latest versions)
- **Internet Connection:** Required for map features
- **File Formats:** CSV files for data import
- **Data Size:** Supports files up to 500MB

### Accessing the System

1. **Web Dashboard:** Open `http://localhost:8501` in your browser
2. **API Documentation:** Available at `http://localhost:8001/docs`
3. **Database Access:** PostgreSQL on port `5433` (admin only)

## Web Dashboard Guide

### Dashboard Overview

The dashboard has 7 main tabs:

1. **Home:** System overview and quick statistics
2. **Orders:** View and manage delivery orders
3. **Depot Analysis:** Warehouse optimization tools
4. **Visualization:** Interactive maps and charts
5. **Coverage Analysis:** Service area evaluation
6. **Import Data:** CSV file upload and processing
7. **Async Import:** Background data processing

### Tab 1: Home

**Purpose:** System overview and quick access to key metrics

**Features:**
- Total orders count
- Recent activity summary
- System health status
- Quick navigation links

**How to Use:**
1. View current system statistics
2. Check recent import status
3. Access quick links to other features

### Tab 2: Orders

**Purpose:** Browse and search delivery orders

**Features:**
- Paginated order listing
- Search by location (latitude/longitude)
- Proximity filtering (radius in km)
- Order details view

**How to Use:**
1. Browse orders using pagination controls
2. Enter coordinates to search nearby orders
3. Set radius for proximity search
4. View individual order details

**Search Example:**
```
Latitude: 43.8506
Longitude: 126.5722
Radius: 5 km
```

### Tab 3: Depot Analysis (WarehouseCalculator v2.0)

**Purpose:** Optimize warehouse locations using advanced algorithms

**Features:**
- Adaptive silhouette scoring for optimal cluster validation
- Geographic accuracy with proper km² calculations
- Spatial sampling for large datasets
- Multiple algorithm selection methods
- Performance metrics with confidence scoring

**How to Use:**

#### Quick Analysis
1. Click "Get Optimal Depot Count" for automatic recommendation
2. Review suggested number of warehouses
3. View cost and coverage estimates with silhouette score

#### Advanced Analysis
1. Set number of depots (1-10)
2. Choose algorithm method:
   - **Adaptive Silhouette:** Recommended for best accuracy
   - **Hybrid:** Adaptive silhouette with elbow fallback
   - **Elbow:** Traditional method for comparison
   - **Gap Statistic:** Alternative cluster validation
3. Adjust cost parameters:
   - **Cost per km:** Transportation cost (default: 0.5)
   - **Fixed cost per depot:** Warehouse setup cost (default: 5000)
   - **Time per km:** Delivery time factor (default: 2.0)
4. Configure spatial sampling:
   - **Use Spatial Sampling:** Enable for large datasets
   - **Max Sample Size:** Maximum orders for analysis
5. Click "Analyze Depot Placement"
6. Review optimization results

**Algorithm Performance Indicators:**

**Silhouette Score Interpretation:**
- **0.7-1.0:** Excellent clustering (high confidence)
- **0.5-0.7:** Good clustering (medium confidence)  
- **0.2-0.5:** Weak clustering (low confidence)
- **< 0.2:** Poor clustering (very low confidence)

**Confidence Levels:**
- **High (>0.7):** Recommended for deployment
- **Medium (0.5-0.7):** Good for most scenarios
- **Low (0.2-0.5):** Consider alternative configurations
- **Very Low (<0.2):** Not recommended

**Advanced Metrics:**
- **Execution Time:** Algorithm performance timing
- **Sample Size Used:** Orders analyzed (with spatial sampling)
- **Coverage Area km²:** Total service area in square kilometers
- **Average Distance km:** Geographic distance calculations

**Key Metrics Explained:**
- **Total Cost:** Combined delivery and fixed costs
- **Cost per Order:** Average cost per delivery
- **Average Distance:** Mean distance from depot to orders
- **Coverage:** Percentage of orders within service radius

### Tab 4: Visualization

**Purpose:** Interactive maps and data visualization

**Features:**
- Order distribution map
- Depot location overlay
- Heatmap visualization
- Performance charts

**How to Use:**
1. View order distribution on interactive map
2. Toggle depot locations on/off
3. Adjust map zoom and pan
4. Analyze geographic patterns

**Map Controls:**
- **Zoom:** Mouse wheel or +/- buttons
- **Pan:** Click and drag
- **Layers:** Toggle overlays using controls
- **Reset:** Return to default view

### Tab 5: Coverage Analysis

**Purpose:** Evaluate service area coverage for depot locations

**Features:**
- Custom depot placement
- Coverage radius analysis
- Service level assessment
- Gap identification

**How to Use:**
1. Enter depot coordinates manually
2. Set coverage radius (5km, 10km, 15km)
3. View coverage statistics
4. Identify underserved areas

**Coverage Metrics:**
- **Orders within 5km:** High priority coverage
- **Orders within 10km:** Standard coverage  
- **Orders within 15km:** Extended coverage
- **Uncovered orders:** Areas needing additional depots

### Tab 6: Import Data

**Purpose:** Upload and process CSV files with delivery data

**Supported Formats:**
- CSV files with headers
- Latitude/longitude coordinates
- Optional timestamp and weight columns
- Maximum file size: 200MB (sync processing)

**Required Columns:**
- `lat` or `latitude`: Latitude coordinates
- `lng`, `lon`, or `longitude`: Longitude coordinates

**Optional Columns:**
- `delivery_timestamp` or `ts`: Delivery timestamp
- `weight`: Package weight
- `address`: Delivery address
- `customer_name`: Customer name
- `phone`: Contact number

**How to Use:**
1. Click "Choose File" and select CSV
2. Wait for file validation
3. Review data preview
4. Click "Import Data" to process
5. Monitor import progress

**Validation Checks:**
- File format verification
- Column mapping validation
- Coordinate range checking
- Data type validation

### Tab 7: Async Import

**Purpose:** Background processing for large CSV files (500MB+)

**Features:**
- Background job processing
- Real-time progress tracking
- Job status monitoring
- Error handling and recovery

**How to Use:**
1. Upload large CSV file
2. Configure import settings:
   - **Clear existing data:** Remove current orders
   - **Batch size:** Records per processing batch
3. Start background import
4. Monitor progress in real-time
5. View completion status

**Job Status Values:**
- **Started:** Job initiated
- **Running:** Processing in progress
- **Completed:** Successfully finished
- **Failed:** Error occurred

**Progress Tracking:**
- Percentage complete
- Records processed
- Current batch information
- Estimated time remaining

## Data Format Requirements

### CSV File Structure

#### Minimum Required Format
```csv
lat,lng
43.8506,126.5722
43.8520,126.5735
43.8489,126.5698
```

#### Full Format with Optional Fields
```csv
lat,lng,delivery_timestamp,weight,address,customer_name,phone
43.8506,126.5722,2023-05-15 10:30:00,1.5,Jilin City,John Doe,+86-138-0000-0000
43.8520,126.5735,2023-05-15 11:15:00,2.0,Downtown Jilin,Jane Smith,+86-139-1111-1111
```

### Data Validation Rules

**Coordinates:**
- Latitude: -90 to 90 degrees
- Longitude: -180 to 180 degrees
- Format: Decimal degrees (e.g., 43.8506)

**Timestamps:**
- Format: YYYY-MM-DD HH:MM:SS
- Timezone: Assumed UTC if not specified
- Alternative formats supported

**Weight:**
- Positive numbers only
- Units: Kilograms (assumed)
- Decimal values supported

**Phone Numbers:**
- International format recommended
- Country codes supported
- Validation performed but not required

## API Usage Guide

### Authentication

Currently no authentication required for development environment.
Production deployment will implement API key authentication.

### Base URL

```
http://localhost:8001/api/v1
```

### Common API Operations

#### Get System Health
```bash
curl http://localhost:8001/api/v1/health
```

#### List Orders
```bash
curl "http://localhost:8001/api/v1/orders/?page=1&size=10"
```

#### Get Order Statistics
```bash
curl http://localhost:8001/api/v1/orders/stats
```

#### Depot Optimization
```bash
curl -X POST "http://localhost:8001/api/v1/depot/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "num_depots": 3,
    "cost_per_km": 0.5,
    "fixed_cost_per_depot": 5000
  }'
```

#### Start Async Import
```bash
curl -X POST "http://localhost:8001/api/v1/async/import-csv-async" \
  -F "file=@dataset.csv" \
  -F "clear_existing=true"
```

#### Check Import Status
```bash
curl "http://localhost:8001/api/v1/async/import-status/{job_id}"
```

### Error Handling

**Common HTTP Status Codes:**
- `200`: Success
- `400`: Bad Request - Check parameters
- `404`: Not Found - Resource doesn't exist
- `422`: Validation Error - Invalid data format
- `500`: Server Error - Contact support

**Error Response Format:**
```json
{
  "detail": "Error description",
  "error_code": "VALIDATION_ERROR",
  "status_code": 400
}
```

## Troubleshooting

### Common Issues

#### File Upload Problems

**Issue:** "File too large" error
**Solution:** 
- Use Async Import tab for files >200MB
- Check file format and compression
- Split large files if necessary

**Issue:** "Invalid file format" error
**Solution:**
- Ensure CSV format with proper headers
- Check column names match requirements
- Verify coordinate format (decimal degrees)

#### Import Failures

**Issue:** Zero records imported
**Solution:**
- Check coordinate validity (-90 to 90 lat, -180 to 180 lon)
- Verify column mapping
- Review error messages in logs

**Issue:** Partial import (missing records)
**Solution:**
- Use Async Import for better error handling
- Check for duplicate coordinates
- Review data validation settings

#### Performance Issues

**Issue:** Slow optimization analysis
**Solution:**
- Reduce number of orders (use subset)
- Lower iteration count parameter
- Check system resources

**Issue:** Dashboard loading slowly
**Solution:**
- Clear browser cache
- Reduce map zoom level
- Check network connection

### Getting Help

#### Log Files Location
- Dashboard logs: Console (F12)
- API logs: Terminal output
- Database logs: PostgreSQL log directory

#### System Information
- Check system status on Home tab
- View API documentation at `/docs`
- Monitor resource usage

#### Support Contacts
- Technical issues: Check error logs
- Feature requests: Submit to development team
- Data problems: Validate CSV format

## Best Practices

### Data Import

1. **Validate data** before large imports
2. **Use Async Import** for files >200MB
3. **Monitor progress** during processing
4. **Keep backups** of original files
5. **Clean data** for optimal results

### Optimization Analysis

1. **Start with automatic** depot count recommendation
2. **Test different parameters** for sensitivity analysis  
3. **Consider geographic constraints** not captured in data
4. **Validate results** with business requirements
5. **Save analysis results** for comparison

### Performance

1. **Use pagination** when browsing large datasets
2. **Set appropriate radius** for proximity searches
3. **Monitor system resources** during heavy operations
4. **Regular database maintenance** for optimal performance

### Data Quality

1. **Consistent coordinate format** throughout dataset
2. **Valid timestamp formats** for temporal analysis
3. **Complete address information** when available
4. **Regular data validation** and cleaning

## Advanced Features

### Custom Analysis Parameters

**Cost Optimization:**
- Adjust transportation costs based on fuel prices
- Set fixed costs according to real estate costs
- Configure time factors for different vehicle types

**Geographic Constraints:**
- Consider road networks and traffic patterns
- Account for delivery time windows
- Include geographic barriers (rivers, mountains)

### Integration Options

**Database Access:**
- Direct PostgreSQL connection for advanced queries
- Export data in multiple formats
- Custom reporting and analytics

**API Integration:**
- Real-time order processing
- Automated optimization scheduling
- Third-party system integration

**Visualization:**
- Custom map layers and overlays
- Export charts and visualizations
- Integration with BI tools

This user guide provides comprehensive coverage of system features and usage patterns. For additional support or advanced configuration, consult the technical documentation or contact the development team.
