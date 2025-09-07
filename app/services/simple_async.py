"""
Simplified Async Optimization Manager
Fixed version with better error handling and simpler architecture
"""
import asyncio
import logging
from uuid import uuid4, UUID
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from enum import Enum
import pickle
import os
from sqlalchemy.orm import Session
import threading
import time

from app.services.fixed_scalable_pmedian import FixedScalablePMedianService
from app.schemas.siting import SitingAnalysisRequest, SitingAnalysisResult

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SimpleAsyncTask:
    """Simple async task representation"""
    
    def __init__(self, task_id: UUID, request: SitingAnalysisRequest, **kwargs):
        self.task_id = task_id
        self.request = request
        self.kwargs = kwargs
        self.status = TaskStatus.PENDING
        self.progress = 0.0
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.result: Optional[SitingAnalysisResult] = None
        self.error_message: Optional[str] = None
        self.estimated_completion: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary for API response"""
        return {
            "task_id": str(self.task_id),
            "status": self.status.value,
            "progress": self.progress,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "estimated_completion": self.estimated_completion.isoformat() if self.estimated_completion else None,
            "error_message": self.error_message,
            "num_depots": self.request.num_depots,
            "elapsed_time": (
                (self.end_time or datetime.utcnow()) - self.start_time
            ).total_seconds() if self.start_time else None
        }


class SimpleAsyncManager:
    """Simplified async optimization manager"""
    
    def __init__(self):
        self.tasks: Dict[UUID, SimpleAsyncTask] = {}
        self.results_cache_dir = "cache/async_results"
        self.max_concurrent_tasks = 2
        self.running_tasks = 0
        
        # Create cache directory
        os.makedirs(self.results_cache_dir, exist_ok=True)
    
    def start_optimization_task(self, request: SitingAnalysisRequest, 
                               db_session: Session, **kwargs) -> UUID:
        """Start a new optimization task using threading"""
        task_id = uuid4()
        task = SimpleAsyncTask(task_id, request, **kwargs)
        self.tasks[task_id] = task
        
        logger.info(f"Starting simple async task {task_id}")
        
        # Start the task in a separate thread
        thread = threading.Thread(
            target=self._run_optimization_thread,
            args=(task, db_session),
            daemon=True
        )
        thread.start()
        
        return task_id
    
    def _run_optimization_thread(self, task: SimpleAsyncTask, db_session: Session):
        """Run optimization in a separate thread"""
        try:
            if self.running_tasks >= self.max_concurrent_tasks:
                logger.info(f"Task {task.task_id} queued - too many concurrent tasks")
                while self.running_tasks >= self.max_concurrent_tasks:
                    time.sleep(5)
            
            self.running_tasks += 1
            task.status = TaskStatus.RUNNING
            task.start_time = datetime.utcnow()
            
            # Estimate completion
            estimated_minutes = 5 + task.request.num_depots * 2  # Simple estimation
            if task.start_time:
                task.estimated_completion = task.start_time + timedelta(minutes=estimated_minutes)
            
            logger.info(f"Running async task {task.task_id}")
            
            # Create fresh DB session for this thread
            from app.db.session import SessionLocal
            with SessionLocal() as thread_db:
                service = FixedScalablePMedianService(thread_db)
                
                # Update progress during phases
                task.progress = 0.1
                logger.info(f"Task {task.task_id}: Starting optimization...")
                
                task.progress = 0.3
                
                # Run the optimization
                result = service.fixed_scalable_pmedian_analysis(
                    request=task.request,
                    use_time_weighting=task.kwargs.get('use_time_weighting', True),
                    remove_outliers=task.kwargs.get('remove_outliers', True),
                    contamination=task.kwargs.get('contamination', 0.02),
                    sampling_size=task.kwargs.get('sampling_size', 10000)
                )
                
                task.progress = 0.9
                
                # Store result
                task.result = result
                task.status = TaskStatus.COMPLETED
                task.end_time = datetime.utcnow()
                task.progress = 1.0
                
                # Cache result
                self._cache_result(task)
                
                logger.info(f"Task {task.task_id} completed successfully")
                
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            task.end_time = datetime.utcnow()
            logger.error(f"Task {task.task_id} failed: {e}")
            
        finally:
            self.running_tasks -= 1
    
    def _cache_result(self, task: SimpleAsyncTask):
        """Cache the optimization result"""
        try:
            if task.result:
                cache_file = os.path.join(self.results_cache_dir, f"{task.task_id}.pkl")
                with open(cache_file, 'wb') as f:
                    # Convert to dict to avoid SQLAlchemy session issues
                    result_dict = task.result.dict()
                    pickle.dump(result_dict, f)
                logger.info(f"Cached result for task {task.task_id}")
        except Exception as e:
            logger.error(f"Error caching result for task {task.task_id}: {e}")
    
    def get_task_status(self, task_id: UUID) -> Optional[Dict[str, Any]]:
        """Get task status and progress"""
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        return task.to_dict()
    
    def get_task_result(self, task_id: UUID) -> Optional[SitingAnalysisResult]:
        """Get task result if completed"""
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        if task.status == TaskStatus.COMPLETED and task.result:
            return task.result
        
        # Try loading from cache
        try:
            cache_file = os.path.join(self.results_cache_dir, f"{task_id}.pkl")
            if os.path.exists(cache_file):
                with open(cache_file, 'rb') as f:
                    result_dict = pickle.load(f)
                    # Convert back to Pydantic model
                    return SitingAnalysisResult(**result_dict)
        except Exception as e:
            logger.error(f"Error loading cached result for task {task_id}: {e}")
        
        return None
    
    def cancel_task(self, task_id: UUID) -> bool:
        """Cancel a running task"""
        task = self.tasks.get(task_id)
        if not task:
            return False
        
        if task.status in [TaskStatus.PENDING, TaskStatus.RUNNING]:
            task.status = TaskStatus.CANCELLED
            task.end_time = datetime.utcnow()
            logger.info(f"Cancelled task {task_id}")
            return True
        
        return False
    
    def list_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List recent tasks"""
        tasks = list(self.tasks.values())
        # Sort by start time, most recent first
        tasks.sort(key=lambda t: t.start_time or datetime.min, reverse=True)
        return [task.to_dict() for task in tasks[:limit]]
    
    def cleanup_old_tasks(self, max_age_hours: int = 24):
        """Clean up old completed tasks"""
        cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)
        
        tasks_to_remove = []
        for task_id, task in self.tasks.items():
            if (task.end_time and task.end_time < cutoff_time and 
                task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]):
                tasks_to_remove.append(task_id)
        
        for task_id in tasks_to_remove:
            del self.tasks[task_id]
            # Remove cache file
            try:
                cache_file = os.path.join(self.results_cache_dir, f"{task_id}.pkl")
                if os.path.exists(cache_file):
                    os.remove(cache_file)
            except Exception as e:
                logger.error(f"Error removing cache file for task {task_id}: {e}")
        
        if tasks_to_remove:
            logger.info(f"Cleaned up {len(tasks_to_remove)} old tasks")


# Global simple task manager instance
simple_optimization_manager = SimpleAsyncManager()
