"""
Depot Siting API Endpoints
Provides REST API for depot location optimization and analysis
"""
import logging
from typing import List, Dict, Any
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, get_async_db
from app.services.siting import DepotSitingService
from app.services.enhanced_siting import EnhancedDepotSitingService
from app.services.fast_enhanced_siting import FastEnhancedDepotSitingService
from app.services.scalable_pmedian import ScalablePMedianService
from app.services.fixed_scalable_pmedian import FixedScalablePMedianService
from app.services.async_optimization import TaskStatus
from app.services.simple_async import simple_optimization_manager
from app.services.warehouse_calculator import warehouse_calculator
from app.services.dataset_import import dataset_import_service
from app.services.vehicle_recommendations import VehicleRecommendationService
from app.schemas.siting import (
    SitingAnalysisRequest,
    SitingAnalysisResult,
    DepotCoverageAnalysis,
    SitingScenarioCreate,
    SitingScenarioResponse,
    SitingComparisonRequest,
    SitingComparisonResult,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=SitingAnalysisResult, status_code=status.HTTP_200_OK)
async def analyze_depot_siting(
    request: SitingAnalysisRequest,
    db: Session = Depends(get_db)
) -> SitingAnalysisResult:
    """
    Perform depot location optimization analysis (stateless).
    """
    try:
        logger.info(f"Starting depot siting analysis: {request.num_depots} depots")
        siting_service = DepotSitingService(db)
        result, _ = siting_service.analyze_depot_siting(request)
        logger.info(f"Analysis completed: ${result.total_cost:,.2f} total cost")
        return result
    except ValueError as e:
        logger.error(f"Validation error in depot siting: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error in depot siting analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during depot siting analysis")


@router.post("/analyze-enhanced", response_model=SitingAnalysisResult, status_code=status.HTTP_200_OK)
async def enhanced_depot_siting_analysis(
    request: SitingAnalysisRequest,
    use_time_weighting: bool = Query(True, description="Use time-based weighting for recency"),
    remove_outliers: bool = Query(True, description="Remove spatial outliers using Isolation Forest"),
    contamination: float = Query(0.02, ge=0.001, le=0.1, description="Outlier contamination rate"),
    use_pmedian: bool = Query(True, description="Use P-Median optimization for depot placement"),
    db: Session = Depends(get_db)
) -> SitingAnalysisResult:
    """
    Enhanced depot location optimization with advanced features.
    """
    try:
        logger.info(f"Starting enhanced depot siting analysis: {request.num_depots} depots")
        enhanced_service = EnhancedDepotSitingService(db)
        result = enhanced_service.enhanced_analyze_depot_siting(
            request=request,
            use_time_weighting=use_time_weighting,
            remove_outliers=remove_outliers,
            contamination=contamination,
            use_pmedian=use_pmedian,
        )
        logger.info(f"Enhanced analysis completed: ${result.total_cost:,.2f} total cost")
        return result
    except ValueError as e:
        logger.error(f"Validation error in enhanced depot siting: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error in enhanced depot siting analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during enhanced depot siting analysis")


@router.post("/analyze-fast", response_model=SitingAnalysisResult, status_code=status.HTTP_200_OK)
async def fast_enhanced_depot_siting_analysis(
    request: SitingAnalysisRequest,
    use_time_weighting: bool = Query(True, description="Use time-based weighting for recency"),
    remove_outliers: bool = Query(True, description="Remove spatial outliers using statistical methods"),
    contamination: float = Query(0.02, ge=0.001, le=0.1, description="Outlier contamination rate"),
    db: Session = Depends(get_db)
) -> SitingAnalysisResult:
    """
    Fast enhanced depot location optimization for production use.
    """
    try:
        logger.info(f"Starting fast enhanced depot siting analysis: {request.num_depots} depots")
        fast_service = FastEnhancedDepotSitingService(db)
        result = fast_service.fast_analyze_depot_siting(
            request=request,
            use_time_weighting=use_time_weighting,
            remove_outliers=remove_outliers,
            contamination=contamination,
        )
        logger.info(f"Fast analysis completed: ${result.total_cost:,.2f} total cost")
        return result
    except ValueError as e:
        logger.error(f"Validation error in fast depot siting: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error in fast depot siting analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during fast depot siting analysis")


@router.post("/analyze-scalable", response_model=SitingAnalysisResult, status_code=status.HTTP_200_OK)
async def scalable_pmedian_depot_analysis(
    request: SitingAnalysisRequest,
    use_time_weighting: bool = Query(True, description="Use time-based weighting for recency"),
    remove_outliers: bool = Query(True, description="Remove spatial outliers using statistical methods"),
    contamination: float = Query(0.02, ge=0.001, le=0.1, description="Outlier contamination rate"),
    sampling_size: int = Query(10000, ge=1000, le=50000, description="Sample size for large datasets"),
    db: Session = Depends(get_db)
) -> SitingAnalysisResult:
    """
    Scalable P-Median optimization for very large datasets.
    """
    try:
        logger.info(f"Starting scalable P-Median analysis: {request.num_depots} depots")
        fixed_service = FixedScalablePMedianService(db)
        result = fixed_service.fixed_scalable_pmedian_analysis(
            request=request,
            use_time_weighting=use_time_weighting,
            remove_outliers=remove_outliers,
            contamination=contamination,
            sampling_size=sampling_size,
        )
        logger.info(f"Scalable P-Median analysis completed: ${result.total_cost:,.2f} total cost")
        return result
    except ValueError as e:
        logger.error(f"Validation error in scalable P-Median analysis: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error in scalable P-Median analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during scalable P-Median analysis")


@router.post("/analyze-async", status_code=status.HTTP_202_ACCEPTED)
async def start_async_optimization(
    request: SitingAnalysisRequest,
    use_time_weighting: bool = Query(True, description="Use time-based weighting for recency"),
    remove_outliers: bool = Query(True, description="Remove spatial outliers"),
    contamination: float = Query(0.02, ge=0.001, le=0.1, description="Outlier contamination rate"),
    sampling_size: int = Query(10000, ge=1000, le=50000, description="Sample size for large datasets"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Start asynchronous optimization (stateless).
    """
    try:
        logger.info(f"Starting simple async optimization: {request.num_depots} depots")
        task_id = simple_optimization_manager.start_optimization_task(
            request=request,
            db_session=db,
            use_time_weighting=use_time_weighting,
            remove_outliers=remove_outliers,
            contamination=contamination,
            sampling_size=sampling_size,
        )
        task_status = simple_optimization_manager.get_task_status(task_id)
        logger.info(f"Simple async optimization task started: {task_id}")
        return {
            "task_id": str(task_id),
            "message": "Optimization task started successfully",
            "status": task_status,
            "polling_endpoint": f"/api/v1/depot/tasks/{task_id}/status",
            "result_endpoint": f"/api/v1/depot/tasks/{task_id}/result",
        }
    except Exception as e:
        logger.error(f"Error starting async optimization: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to start optimization task")


@router.get("/tasks/{task_id}/status")
async def get_task_status(task_id: UUID) -> Dict[str, Any]:
    """Get the status and progress of an optimization task."""
    task_status = simple_optimization_manager.get_task_status(task_id)
    if not task_status:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Task {task_id} not found")
    return task_status


@router.get("/tasks/{task_id}/result", response_model=SitingAnalysisResult)
async def get_task_result(task_id: UUID) -> SitingAnalysisResult:
    """Get the result of a completed optimization task."""
    task_status = simple_optimization_manager.get_task_status(task_id)
    if not task_status:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Task {task_id} not found")

    if task_status["status"] == TaskStatus.RUNNING.value:
        raise HTTPException(status_code=status.HTTP_202_ACCEPTED, detail=f"Task {task_id} is still running. Progress: {task_status['progress']:.1%}")

    if task_status["status"] == TaskStatus.FAILED.value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Task {task_id} failed: {task_status.get('error_message', 'Unknown error')}")

    if task_status["status"] != TaskStatus.COMPLETED.value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Task {task_id} is not completed. Status: {task_status['status']}")

    result = simple_optimization_manager.get_task_result(task_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Result for task {task_id} not found")
    return result


# ----- Scenario + Async -----

@router.post("/scenarios/analyze-async", status_code=status.HTTP_202_ACCEPTED)
async def start_async_scenario_optimization(
    scenario_request: SitingScenarioCreate,
    use_time_weighting: bool = Query(True, description="Use time-based weighting for recency"),
    remove_outliers: bool = Query(True, description="Remove spatial outliers"),
    contamination: float = Query(0.02, ge=0.001, le=0.1, description="Outlier contamination rate"),
    sampling_size: int = Query(10000, ge=1000, le=50000, description="Sample size for large datasets"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Create a scenario and start async optimization (depots will be saved when done).
    """
    try:
        logger.info(f"Creating scenario and starting async optimization: {scenario_request.name}")
        service = DepotSitingService(db)
        scenario = service.create_scenario(scenario_request)

        analysis_params = scenario_request.analysis_params
        analysis_request = SitingAnalysisRequest(
            num_depots=analysis_params.num_depots,
            max_iterations=analysis_params.max_iterations,
            algorithm=analysis_params.algorithm,
            cost_per_km=analysis_params.cost_per_km,
            time_per_km=analysis_params.time_per_km,
            depot_fixed_cost=analysis_params.depot_fixed_cost,
        )

        # NOTE: if your task manager supports it, pass scenario_id to save on completion.
        task_id = simple_optimization_manager.start_optimization_task(
            request=analysis_request,
            db_session=db,
            use_time_weighting=use_time_weighting,
            remove_outliers=remove_outliers,
            contamination=contamination,
            sampling_size=sampling_size,
            # scenario_id=scenario.id,  # enable when supported by the manager
        )

        task_status = simple_optimization_manager.get_task_status(task_id)
        logger.info(f"Scenario created and async optimization started: scenario_id={scenario.id}, task_id={task_id}")

        return {
            "scenario_id": str(scenario.id),
            "task_id": str(task_id),
            "message": "Scenario created and optimization task started successfully",
            "status": task_status,
            "polling_endpoint": f"/api/v1/depot/tasks/{task_id}/status",
            "scenario_endpoint": f"/api/v1/depot/scenarios/{scenario.id}",
        }
    except ValueError as e:
        logger.error(f"Validation error in async scenario optimization: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error starting async scenario optimization: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to start async scenario optimization")


@router.post("/scenarios/{scenario_id}/analyze-async", status_code=status.HTTP_202_ACCEPTED)
async def start_async_existing_scenario_analysis(
    scenario_id: UUID,
    use_time_weighting: bool = Query(True, description="Use time-based weighting for recency"),
    remove_outliers: bool = Query(True, description="Remove spatial outliers"),
    contamination: float = Query(0.02, ge=0.001, le=0.1, description="Outlier contamination rate"),
    sampling_size: int = Query(10000, ge=1000, le=50000, description="Sample size for large datasets"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Start asynchronous analysis on an existing scenario."""
    try:
        logger.info(f"Starting async analysis on existing scenario: {scenario_id}")
        service = DepotSitingService(db)
        scenario = service.get_scenario(scenario_id)
        if not scenario:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Scenario {scenario_id} not found")

        params = scenario.params or {}
        analysis_request = SitingAnalysisRequest(
            num_depots=params.get("num_depots", 2),
            max_iterations=params.get("max_iterations", 100),
            algorithm=params.get("algorithm", "kmeans"),
            cost_per_km=params.get("cost_per_km", 0.5),
            time_per_km=params.get("time_per_km", 1.5),
            depot_fixed_cost=params.get("depot_fixed_cost", 10000),
        )

        task_id = simple_optimization_manager.start_optimization_task(
            request=analysis_request,
            db_session=db,
            use_time_weighting=use_time_weighting,
            remove_outliers=remove_outliers,
            contamination=contamination,
            sampling_size=sampling_size,
            # scenario_id=scenario_id,  # enable when supported
        )

        task_status = simple_optimization_manager.get_task_status(task_id)
        logger.info(f"Async analysis started on existing scenario: scenario_id={scenario_id}, task_id={task_id}")

        return {
            "scenario_id": str(scenario_id),
            "task_id": str(task_id),
            "message": "Async analysis started on existing scenario",
            "status": task_status,
            "polling_endpoint": f"/api/v1/depot/tasks/{task_id}/status",
            "scenario_endpoint": f"/api/v1/depot/scenarios/{scenario_id}",
        }
    except ValueError as e:
        logger.error(f"Validation error in async existing scenario analysis: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error starting async existing scenario analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to start async analysis on existing scenario")


@router.post("/tasks/{task_id}/save-to-scenario")
async def save_task_result_to_scenario(
    task_id: UUID,
    scenario_request: SitingScenarioCreate,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Save a completed async task result to a new scenario (depots→scenario)."""
    try:
        logger.info(f"Saving task result to new scenario: task_id={task_id}")

        task_status = simple_optimization_manager.get_task_status(task_id)
        if not task_status:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Task {task_id} not found")
        if task_status["status"] != TaskStatus.COMPLETED.value:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Task {task_id} is not completed. Status: {task_status['status']}")

        task_result = simple_optimization_manager.get_task_result(task_id)
        if not task_result:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Result for task {task_id} not found")

        service = DepotSitingService(db)
        scenario = service.create_scenario(scenario_request)

        # Ensure the result carries this scenario_id (required by schema)
        try:
            task_result = task_result.model_copy(update={"scenario_id": scenario.id})
        except AttributeError:
            # pydantic v1 fallback
            task_result = task_result.copy(update={"scenario_id": scenario.id})

        saved_depots = service.save_analysis_result_simple(
            scenario_id=scenario.id,
            analysis_result=task_result,
        )

        logger.info(f"Task result saved to scenario: scenario_id={scenario.id}, task_id={task_id}")
        return {
            "scenario_id": str(scenario.id),
            "task_id": str(task_id),
            "message": "Task result saved to new scenario successfully",
            "scenario_details": {
                "id": str(scenario.id),
                "name": scenario.name,
                "created_at": scenario.created_at.isoformat(),
                "params": scenario.params,
            },
            "depot_count": len(saved_depots),
        }
    except ValueError as e:
        logger.error(f"Validation error saving task to scenario: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Error saving task result to scenario: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to save task result to scenario")


@router.delete("/tasks/{task_id}")
async def cancel_task(task_id: UUID) -> Dict[str, Any]:
    """Cancel a running optimization task."""
    success = simple_optimization_manager.cancel_task(task_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Task {task_id} cannot be cancelled or does not exist")
    return {"message": f"Task {task_id} cancelled successfully"}


@router.get("/tasks")
async def list_tasks(limit: int = Query(20, ge=1, le=100)) -> List[Dict[str, Any]]:
    """List recent optimization tasks."""
    return simple_optimization_manager.list_tasks(limit)


@router.get("/coverage", response_model=List[DepotCoverageAnalysis], status_code=status.HTTP_200_OK)
async def analyze_depot_coverage(
    depot_coordinates: str = Query(..., description="Comma-separated depot coordinates: 'lat1,lon1;lat2,lon2;...'"),
    db: Session = Depends(get_db)
) -> List[DepotCoverageAnalysis]:
    """
    Analyze coverage metrics for specified depot locations.
    """
    try:
        depot_coords = []
        for i, coord_pair in enumerate(depot_coordinates.split(';')):
            if coord_pair.strip():
                lat_str, lon_str = coord_pair.split(',')
                lat, lon = float(lat_str.strip()), float(lon_str.strip())
                if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                    raise ValueError(f"Invalid coordinates: {lat}, {lon}")
                from app.schemas.siting import DepotLocation
                depot_coords.append(DepotLocation(id=i, lat=lat, lon=lon, capacity=None))

        if not depot_coords:
            raise ValueError("No valid depot coordinates provided")

        logger.info(f"Analyzing coverage for {len(depot_coords)} depots")
        siting_service = DepotSitingService(db)
        coverage_analysis = siting_service.analyze_depot_coverage(depot_coords)
        return coverage_analysis
    except ValueError as e:
        logger.error(f"Invalid depot coordinates: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid depot coordinates: {e}")
    except Exception as e:
        logger.error(f"Error in coverage analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during coverage analysis")


@router.get("/quick-analysis", response_model=SitingAnalysisResult, status_code=status.HTTP_200_OK)
async def quick_depot_analysis(
    num_depots: int = Query(..., ge=1, le=10, description="Number of depots (1-10)"),
    cost_per_km: float = Query(0.5, gt=0, description="Cost per kilometer"),
    db: Session = Depends(get_db)
) -> SitingAnalysisResult:
    """
    Quick depot siting analysis with default parameters (stateless).
    """
    try:
        request = SitingAnalysisRequest(
            num_depots=num_depots,
            cost_per_km=cost_per_km,
            max_iterations=100,
            algorithm="kmeans",
            time_per_km=1.5,
            depot_fixed_cost=10000,
        )
        logger.info(f"Quick analysis: {num_depots} depots, ${cost_per_km}/km")
        siting_service = DepotSitingService(db)
        result, _ = siting_service.analyze_depot_siting(request)
        return result
    except Exception as e:
        logger.error(f"Error in quick depot analysis: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error during quick analysis")


@router.get("/metrics/summary", status_code=status.HTTP_200_OK)
async def get_optimization_summary(db: Session = Depends(get_db)):
    """
    Get summary metrics for depot optimization potential.
    """
    try:
        from sqlalchemy import select, func
        from app.models.core import Order

        count_query = select(func.count(Order.id)).where(Order.lat.isnot(None), Order.lon.isnot(None))
        total_orders = db.scalar(count_query) or 0

        bounds_query = select(
            func.min(Order.lat).label('min_lat'),
            func.max(Order.lat).label('max_lat'),
            func.min(Order.lon).label('min_lon'),
            func.max(Order.lon).label('max_lon'),
        ).where(Order.lat.isnot(None), Order.lon.isnot(None))
        bounds = db.execute(bounds_query).fetchone()

        if bounds and bounds.min_lat is not None:
            from geopy.distance import geodesic
            center_lat = (bounds.min_lat + bounds.max_lat) / 2
            center_lon = (bounds.min_lon + bounds.max_lon) / 2
            width_km = geodesic((center_lat, bounds.min_lon), (center_lat, bounds.max_lon)).kilometers
            height_km = geodesic((bounds.min_lat, center_lon), (bounds.max_lat, center_lon)).kilometers
            geographic_area = width_km * height_km
            lat_range = float(bounds.max_lat - bounds.min_lat)
            lon_range = float(bounds.max_lon - bounds.min_lon)
        else:
            lat_range = lon_range = geographic_area = 0

        recommended_depots = max(1, min(8, int(total_orders / 150))) if total_orders > 0 else 1

        summary = {
            "total_orders": total_orders,
            "geographic_bounds": {
                "min_lat": float(bounds.min_lat) if bounds and bounds.min_lat is not None else None,
                "max_lat": float(bounds.max_lat) if bounds and bounds.max_lat is not None else None,
                "min_lon": float(bounds.min_lon) if bounds and bounds.min_lon is not None else None,
                "max_lon": float(bounds.max_lon) if bounds and bounds.max_lon is not None else None,
                "lat_range": lat_range,
                "lon_range": lon_range,
                "geographic_area": geographic_area,
            },
            "recommended_depots": recommended_depots,
            "optimization_potential": "high" if total_orders > 100 else "medium" if total_orders > 50 else "low",
            "analysis_ready": total_orders >= recommended_depots,
        }

        logger.info(f"Optimization summary: {total_orders} orders, {recommended_depots} recommended depots")
        return summary
    except Exception as e:
        logger.error(f"Error getting optimization summary: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error getting optimization summary")


@router.get("/warehouse-recommendation")
async def get_warehouse_recommendation(
    method: str = Query("auto", description="Calculation method: auto, elbow, density, coverage, hybrid"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Calculate recommended number of warehouses based on data analysis.
    """
    try:
        result = warehouse_calculator.calculate_recommended_warehouses(db, method)
        logger.info(f"Warehouse recommendation: {result['recommended_warehouses']} (method: {result['method_used']})")
        return result
    except Exception as e:
        logger.error(f"Error calculating warehouse recommendation: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error calculating warehouse recommendation: {str(e)}")


@router.get("/import-status")
async def get_import_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get current database status for import operations."""
    try:
        return dataset_import_service.get_import_status(db)
    except Exception as e:
        logger.error(f"Error getting import status: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error getting import status: {str(e)}")


@router.post("/validate-csv")
async def validate_csv_file(request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate CSV file structure and content.
    """
    try:
        import pandas as pd
        import io
        file_content = request.get('file_content', '')
        if not file_content:
            return {"valid": False, "errors": ["No file content provided"], "warnings": []}
        df = pd.read_csv(io.StringIO(file_content))
        validation_result = dataset_import_service.validate_csv_structure(df)
        logger.info(f"CSV validation: {validation_result['valid']} - {len(df)} rows")
        return validation_result
    except Exception as e:
        logger.error(f"Error validating CSV: {e}")
        return {"valid": False, "errors": [f"CSV parsing error: {str(e)}"], "warnings": [], "info": {}}


@router.post("/import-csv")
async def import_csv_dataset(
    request: Dict[str, Any],
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Import CSV dataset into database.
    """
    try:
        import pandas as pd
        import io

        file_content = request.get('file_content', '')
        clear_existing = request.get('clear_existing', True)
        batch_size = request.get('batch_size', 1000)

        if not file_content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No file content provided")

        df = pd.read_csv(io.StringIO(file_content))
        validation_result = dataset_import_service.validate_csv_structure(df)
        if not validation_result["valid"]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"CSV validation failed: {'; '.join(validation_result['errors'])}")

        import_result = dataset_import_service.import_csv_data(db=db, df=df, clear_existing=clear_existing, batch_size=batch_size)
        if import_result["success"]:
            logger.info(f"CSV import successful: {import_result['records_imported']} records")
        else:
            logger.error(f"CSV import failed: {import_result['errors']}")
        return import_result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error importing CSV: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Import error: {str(e)}")


@router.delete("/clear-data")
async def clear_all_data(
    confirm: bool = Query(False, description="Confirmation required to clear data"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Clear all delivery order data from database.
    """
    if not confirm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Confirmation required to clear data (set confirm=true)")
    try:
        result = dataset_import_service.clear_existing_data(db)
        if result["success"]:
            logger.info(f"Data cleared: {result['records_cleared']} records")
        else:
            logger.error(f"Failed to clear data: {result.get('error')}")
        return result
    except Exception as e:
        logger.error(f"Error clearing data: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error clearing data: {str(e)}")


# --- Database Persistence Endpoints ---

@router.post("/scenarios", response_model=SitingScenarioResponse, status_code=status.HTTP_201_CREATED)
async def create_scenario(
    scenario_data: SitingScenarioCreate,
    db: Session = Depends(get_db)
) -> SitingScenarioResponse:
    """
    Create a new siting scenario in the database.
    """
    try:
        logger.info(f"Creating new scenario: {scenario_data.name}")
        siting_service = DepotSitingService(db)
        scenario = siting_service.create_scenario(scenario_data)
        response = SitingScenarioResponse(
            id=scenario.id,
            name=scenario.name,
            description=getattr(scenario_data, 'description', None),
            params=scenario.params or {},
            results=None,
            created_at=scenario.created_at,
        )
        logger.info(f"Scenario created: {scenario.id}")
        return response
    except Exception as e:
        logger.error(f"Error creating scenario: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error creating scenario")


@router.post("/scenarios/{scenario_id}/analyze", response_model=SitingAnalysisResult, status_code=status.HTTP_200_OK)
async def analyze_and_save_scenario(
    scenario_id: UUID,
    db: Session = Depends(get_db)
) -> SitingAnalysisResult:
    """
    Run analysis for an existing scenario and save depots to the database.
    """
    try:
        logger.info(f"Running analysis for scenario: {scenario_id}")
        siting_service = DepotSitingService(db)
        scenario = siting_service.get_scenario(scenario_id)
        if not scenario:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Scenario {scenario_id} not found")

        if not scenario.params:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Scenario has no analysis parameters")

        analysis_params = SitingAnalysisRequest(**scenario.params)
        analysis_result, kmeans_model = siting_service.analyze_depot_siting(analysis_params, scenario_id=scenario_id)
        # Ensure result carries the scenario_id
        try:
            analysis_result = analysis_result.model_copy(update={"scenario_id": scenario_id})
        except AttributeError:
            analysis_result = analysis_result.copy(update={"scenario_id": scenario_id})

        _saved_depots = siting_service.save_analysis_result_simple(scenario_id, analysis_result, kmeans_model)
        logger.info(f"Analysis completed and saved for scenario: {scenario_id}")
        return analysis_result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing scenario {scenario_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error running scenario analysis")


@router.post("/scenarios/analyze-and-save", response_model=SitingScenarioResponse, status_code=status.HTTP_201_CREATED)
async def create_and_analyze_scenario(
    scenario_data: SitingScenarioCreate,
    db: Session = Depends(get_db)
) -> SitingScenarioResponse:
    """
    Create scenario, run analysis, save depots, and return scenario + results.
    """
    try:
        logger.info(f"Starting complete analyze-and-save workflow: {scenario_data.name}")
        siting_service = DepotSitingService(db)

        # 1) Create the scenario
        scenario = siting_service.create_scenario(scenario_data)

        # 2) Run analysis with the scenario's params
        analysis_result, kmeans_model = siting_service.analyze_depot_siting(scenario_data.analysis_params)

        # Ensure result carries the new scenario_id
        try:
            analysis_result = analysis_result.model_copy(update={"scenario_id": scenario.id})
        except AttributeError:
            analysis_result = analysis_result.copy(update={"scenario_id": scenario.id})

        # 3) Save depots directly to the scenario
        _saved_depots = siting_service.save_analysis_result_simple(scenario.id, analysis_result, kmeans_model)

        # 4) Build response
        response = SitingScenarioResponse(
            id=scenario.id,
            name=scenario.name,
            description=getattr(scenario_data, 'description', None),
            params=scenario.params or {},
            results=analysis_result,
            created_at=scenario.created_at,
        )

        logger.info(f"Complete workflow finished for scenario: {scenario.id}")
        return response
    except Exception as e:
        logger.error(f"Error in analyze-and-save workflow: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error in complete analyze-and-save workflow")


@router.get("/scenarios", response_model=List[SitingScenarioResponse], status_code=status.HTTP_200_OK)
async def list_scenarios(
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of scenarios to return"),
    db: Session = Depends(get_db)
) -> List[SitingScenarioResponse]:
    """List all siting scenarios."""
    try:
        logger.info(f"Listing scenarios (limit: {limit})")
        siting_service = DepotSitingService(db)
        scenarios = siting_service.list_scenarios(limit)

        responses = [
            SitingScenarioResponse(
                id=scenario.id,
                name=scenario.name,
                description=None,
                params=scenario.params or {},
                results=None,
                created_at=scenario.created_at,
            )
            for scenario in scenarios
        ]
        logger.info(f"Retrieved {len(responses)} scenarios")
        return responses
    except Exception as e:
        logger.error(f"Error listing scenarios: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error retrieving scenarios")


@router.get("/scenarios/{scenario_id}", response_model=SitingScenarioResponse, status_code=status.HTTP_200_OK)
async def get_scenario(
    scenario_id: UUID,
    include_results: bool = Query(True, description="Include analysis results in response"),
    db: Session = Depends(get_db)
) -> SitingScenarioResponse:
    """
    Get a specific scenario by ID. If include_results, derive results from current depots.
    """
    try:
        logger.info(f"Retrieving scenario: {scenario_id}")
        siting_service = DepotSitingService(db)
        scenario = siting_service.get_scenario(scenario_id)
        if not scenario:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Scenario {scenario_id} not found")

        results = None
        if include_results:
            try:
                depots = siting_service.get_scenario_depots(scenario_id)
                depot_locations = []
                for i, depot in enumerate(depots):
                    lat = lon = None
                    if depot.geom:
                        try:
                            geom_str = str(depot.geom)
                            if 'POINT(' in geom_str:
                                coords_part = geom_str.split('(')[1].split(')')[0]
                                parts = coords_part.strip().split()
                                if len(parts) >= 2:
                                    lon = float(parts[0]); lat = float(parts[1])
                            elif len(geom_str) > 16 and all(c in '0123456789abcdefABCDEF' for c in geom_str):
                                import struct
                                wkb_bytes = bytes.fromhex(geom_str)
                                if len(wkb_bytes) >= 21:
                                    endian = wkb_bytes[0]
                                    byte_order = '<' if endian == 1 else '>'
                                    x = struct.unpack(f'{byte_order}d', wkb_bytes[5:13])[0]
                                    y = struct.unpack(f'{byte_order}d', wkb_bytes[13:21])[0]
                                    lon, lat = x, y
                        except Exception as coord_e:
                            logger.warning(f"Could not parse coordinates for depot {depot.id}: {coord_e}")

                    if lat is not None and lon is not None:
                        from app.schemas.siting import DepotLocation
                        depot_locations.append(DepotLocation(id=i, lat=lat, lon=lon, capacity=depot.capacity))

                results = SitingAnalysisResult(
                    scenario_id=scenario.id,
                    num_depots=len(depot_locations),
                    depots=depot_locations,
                    clusters=[],
                    analysis_metrics={},
                    total_cost=0.0,
                    total_distance=0.0,
                    avg_delivery_distance=0.0,
                )
            except Exception as e:
                logger.warning(f"Could not derive results for scenario {scenario_id}: {e}")
                results = None

        response = SitingScenarioResponse(
            id=scenario.id,
            name=scenario.name,
            description=None,
            params=scenario.params or {},
            results=results,
            created_at=scenario.created_at,
        )
        logger.info(f"Retrieved scenario: {scenario_id}")
        return response
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving scenario {scenario_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error retrieving scenario")


@router.get("/scenarios/{scenario_id}/depots", status_code=status.HTTP_200_OK)
async def get_scenario_depots(
    scenario_id: UUID,
    db: Session = Depends(get_db)
) -> List[Dict[str, Any]]:
    """
    Get all depots for a specific scenario.
    """
    try:
        logger.info(f"Retrieving depots for scenario: {scenario_id}")
        siting_service = DepotSitingService(db)
        depots = siting_service.get_scenario_depots(scenario_id)

        depot_list = []
        for depot in depots:
            import struct
            lat = lon = None
            if depot.geom:
                try:
                    geom_str = str(depot.geom)
                    logger.debug(f"Parsing geometry for depot {depot.id}: {geom_str}")
                    if 'POINT(' in geom_str:
                        coords_part = geom_str.split('(')[1].split(')')[0]
                        coords = coords_part.strip().split()
                        if len(coords) >= 2:
                            lon = float(coords[0]); lat = float(coords[1])
                    elif len(geom_str) > 16 and all(c in '0123456789abcdefABCDEF' for c in geom_str):
                        wkb_bytes = bytes.fromhex(geom_str)
                        if len(wkb_bytes) >= 21:
                            endian = wkb_bytes[0]
                            byte_order = '<' if endian == 1 else '>'
                            x = struct.unpack(f'{byte_order}d', wkb_bytes[5:13])[0]
                            y = struct.unpack(f'{byte_order}d', wkb_bytes[13:21])[0]
                            lon, lat = x, y
                except (ValueError, IndexError, AttributeError, struct.error) as e:
                    geom_str_safe = str(depot.geom) if depot.geom else "None"
                    logger.warning(f"Could not parse geometry for depot {depot.id}: {e}, geom_str: {geom_str_safe}")
            else:
                logger.warning(f"No geometry data for depot {depot.id}")

            depot_list.append({
                "id": str(depot.id),
                "label": depot.label,
                "lat": lat,
                "lon": lon,
                "capacity": depot.capacity,
                "created_at": getattr(depot, "created_at", None),
            })

        logger.info(f"Retrieved {len(depot_list)} depots for scenario: {scenario_id}")
        return depot_list
    except Exception as e:
        logger.error(f"Error retrieving depots for scenario {scenario_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Error retrieving scenario depots")


# Vehicle Recommendation Endpoints
@router.get("/vehicle-recommendations")
async def get_vehicle_recommendations(
    depot_lat: float = Query(..., description="Depot latitude"),
    depot_lon: float = Query(..., description="Depot longitude"),
    radius_km: float = Query(10.0, description="Analysis radius in kilometers"),
    analysis_days: int = Query(30, description="Number of days to analyze"),
    city_id: int = Query(None, description="Optional city filter"),
    db: AsyncSession = Depends(get_async_db)
) -> Dict[str, Any]:
    """
    Get vehicle recommendations for a depot location.
    """
    try:
        service = VehicleRecommendationService()
        recommendations = await service.calculate_recommendations(
            db=db,
            depot_lat=depot_lat,
            depot_lon=depot_lon,
            radius_km=radius_km,
            analysis_days=analysis_days,
            city_id=city_id,
        )
        logger.info(f"Generated vehicle recommendations for depot at ({depot_lat}, {depot_lon})")
        return recommendations
    except Exception as e:
        logger.error(f"Error generating vehicle recommendations: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error generating vehicle recommendations: {str(e)}")


@router.post("/vehicle-recommendations/batch")
async def get_batch_vehicle_recommendations(
    depot_locations: List[Dict[str, float]],
    radius_km: float = Query(10.0, description="Analysis radius in kilometers"),
    analysis_days: int = Query(30, description="Number of days to analyze"),
    db: AsyncSession = Depends(get_async_db)
) -> List[Dict[str, Any]]:
    """
    Get vehicle recommendations for multiple depot locations.
    """
    try:
        service = VehicleRecommendationService()
        locations = [(loc["lat"], loc["lon"]) for loc in depot_locations]
        recommendations = await service.get_recommendations_for_depots(
            db=db,
            depot_locations=locations,
            radius_km=radius_km,
        )
        logger.info(f"Generated batch vehicle recommendations for {len(depot_locations)} depots")
        return recommendations
    except Exception as e:
        logger.error(f"Error generating batch vehicle recommendations: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error generating batch vehicle recommendations: {str(e)}")


@router.post("/vehicle-recommendations/save")
async def save_vehicle_recommendations(
    depot_lat: float = Query(..., description="Depot latitude"),
    depot_lon: float = Query(..., description="Depot longitude"),
    radius_km: float = Query(10.0, description="Analysis radius in kilometers"),
    analysis_days: int = Query(30, description="Number of days to analyze"),
    city_id: int = Query(None, description="Optional city filter"),
    db: AsyncSession = Depends(get_async_db)
) -> Dict[str, Any]:
    """
    Calculate and save vehicle recommendations for a depot location.
    """
    try:
        service = VehicleRecommendationService()
        recommendations = await service.calculate_recommendations(
            db=db,
            depot_lat=depot_lat,
            depot_lon=depot_lon,
            radius_km=radius_km,
            analysis_days=analysis_days,
            city_id=city_id,
        )
        saved_recommendation = await service.save_recommendation(
            db=db,
            depot_lat=depot_lat,
            depot_lon=depot_lon,
            recommendations=recommendations,
            city_id=city_id,
        )
        logger.info(f"Saved vehicle recommendations for depot at ({depot_lat}, {depot_lon})")
        return {
            "saved_id": str(saved_recommendation.id),
            "recommendations": recommendations,
            "message": "Vehicle recommendations calculated and saved successfully",
        }
    except Exception as e:
        logger.error(f"Error saving vehicle recommendations: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error saving vehicle recommendations: {str(e)}")
