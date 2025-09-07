"""
Async API endpoints for dataset import
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Form
from fastapi.responses import JSONResponse
import tempfile
import os
import asyncio
import uuid
from typing import Dict, Any
from app.services.async_dataset_import import AsyncDatasetImportService
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

# Store for tracking background import jobs
import_jobs: Dict[str, Dict[str, Any]] = {}

@router.post("/validate-csv-async")
async def validate_csv_async(file: UploadFile = File(...)):
    """Validate CSV file asynchronously"""
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name
        
        try:
            # Validate using async service
            import_service = AsyncDatasetImportService()
            try:
                result = await import_service.validate_csv_content(temp_file_path)
                return JSONResponse(content=result)
            finally:
                await import_service.close()
                
        finally:
            # Clean up temp file
            os.unlink(temp_file_path)
            
    except Exception as e:
        logger.error(f"Async CSV validation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/import-csv-async")
async def import_csv_async(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    clear_existing: str = Form("true"),
    batch_size: str = Form("500")
):
    """Start CSV import as background task"""
    try:
        # Convert form data to proper types
        clear_existing_bool = clear_existing.lower() in ("true", "1", "yes", "on")
        batch_size_int = int(batch_size)
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name
        
        # Initialize job status
        import_jobs[job_id] = {
            "status": "started",
            "progress": 0,
            "imported": 0,
            "skipped": 0,
            "errors": [],
            "file_name": file.filename,
            "start_time": asyncio.get_event_loop().time()
        }
        
        # Start background import
        background_tasks.add_task(
            run_async_import,
            job_id,
            temp_file_path,
            clear_existing_bool,
            batch_size_int
        )
        
        return JSONResponse(content={
            "job_id": job_id,
            "status": "started",
            "message": f"Import job started for {file.filename}"
        })
        
    except Exception as e:
        logger.error(f"Failed to start async import: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/import-status/{job_id}")
async def get_import_status(job_id: str):
    """Get status of import job"""
    if job_id not in import_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job_info = import_jobs[job_id].copy()
    
    # Calculate elapsed time
    if "start_time" in job_info:
        elapsed = asyncio.get_event_loop().time() - job_info["start_time"]
        job_info["elapsed_seconds"] = round(elapsed, 2)
        del job_info["start_time"]  # Don't expose internal timestamp
    
    return JSONResponse(content=job_info)

@router.get("/database-status")
async def get_database_status():
    """Get current database status"""
    try:
        import_service = AsyncDatasetImportService()
        try:
            status = await import_service.get_import_status()
            return JSONResponse(content=status)
        finally:
            await import_service.close()
            
    except Exception as e:
        logger.error(f"Database status error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def update_job_progress(job_id: str, current_batch: int, total_batches: int, imported_so_far: int):
    """Update job progress"""
    if job_id in import_jobs:
        progress = (current_batch / total_batches) * 100 if total_batches > 0 else 0
        import_jobs[job_id].update({
            "progress": round(progress, 1),
            "current_batch": current_batch,
            "total_batches": total_batches,
            "imported": imported_so_far
        })

async def run_async_import(
    job_id: str,
    file_path: str,
    clear_existing: bool,
    batch_size: int
):
    """Run the actual import in background"""
    import_service = AsyncDatasetImportService()
    
    try:
        # Update status
        import_jobs[job_id]["status"] = "running"
        
        # Create progress callback that updates job status
        async def progress_callback(current_batch: int, total_batches: int, imported_so_far: int):
            await update_job_progress(job_id, current_batch, total_batches, imported_so_far)
        
        # Run import
        result = await import_service.import_csv_data_async(
            file_path=file_path,
            clear_existing=clear_existing,
            batch_size=batch_size,
            progress_callback=progress_callback
        )
        
        # Update final status
        import_jobs[job_id].update({
            "status": "completed",
            "progress": 100,
            "imported": result["imported"],
            "skipped": result["skipped"],
            "errors": result["errors"],
            "total_records": result["total_records"],
            "success_rate": result["success_rate"]
        })
        
        logger.info(f"Async import job {job_id} completed: {result['imported']} imported")
        
    except Exception as e:
        logger.error(f"Async import job {job_id} failed: {e}")
        import_jobs[job_id].update({
            "status": "failed",
            "error": str(e),
            "errors": [str(e)]
        })
        
    finally:
        # Clean up
        await import_service.close()
        if os.path.exists(file_path):
            os.unlink(file_path)

@router.delete("/clear-jobs")
@router.get("/clear-jobs")
async def clear_completed_jobs():
    """Clear completed/failed jobs from memory"""
    global import_jobs
    
    before_count = len(import_jobs)
    import_jobs = {
        job_id: job_info 
        for job_id, job_info in import_jobs.items() 
        if job_info.get("status") in ["started", "running"]
    }
    after_count = len(import_jobs)
    
    cleared = before_count - after_count
    
    return JSONResponse(content={
        "message": f"Cleared {cleared} completed jobs",
        "active_jobs": after_count
    })
