"""
Async Task Manager for Long-Running Optimizations
Handles million+ entry P-Median optimizations with progress tracking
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

from app.services.scalable_pmedian import ScalablePMedianService
from app.services.fixed_scalable_pmedian import FixedScalablePMedianService
from app.schemas.siting import SitingAnalysisRequest, SitingAnalysisResult

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OptimizationTask:
    """Represents a long-running optimization task"""
    
    def __init__(self, task_id: UUID, request: SitingAnalysisRequest, 
                 db_session: Session, **kwargs):
        self.task_id = task_id
        self.request = request
        self.db_session = db_session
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
            "dataset_size": getattr(self, 'dataset_size', None),
            "elapsed_time": (
                (self.end_time or datetime.utcnow()) - self.start_time
            ).total_seconds() if self.start_time else None
        }


class AsyncOptimizationManager:
    """Manages long-running optimization tasks"""
    
    def __init__(self):
        self.tasks: Dict[UUID, OptimizationTask] = {}
        self.results_cache_dir = "cache/optimization_results"
        self.max_concurrent_tasks = 3
        self.running_tasks = 0
        
        # Create cache directory
        os.makedirs(self.results_cache_dir, exist_ok=True)
    
    async def start_optimization_task(self, request: SitingAnalysisRequest, 
                                    db_session: Session, **kwargs) -> UUID:
        """Start a new optimization task"""
        task_id = uuid4()
        task = OptimizationTask(task_id, request, db_session, **kwargs)
        self.tasks[task_id] = task
        
        logger.info(f"Starting optimization task {task_id}")
        
        # Start the task in background
        asyncio.create_task(self._run_optimization_task(task))
        
        return task_id
    
    async def _run_optimization_task(self, task: OptimizationTask):
        """Run the optimization task with progress tracking"""
        try:
            if self.running_tasks >= self.max_concurrent_tasks:
                logger.info(f"Task {task.task_id} queued - too many concurrent tasks")
                while self.running_tasks >= self.max_concurrent_tasks:
                    await asyncio.sleep(5)
            
            self.running_tasks += 1
            task.status = TaskStatus.RUNNING
            task.start_time = datetime.utcnow()
            
            # Estimate completion time based on dataset size
            await self._estimate_completion_time(task)
            
            logger.info(f"Running optimization task {task.task_id}")
            
            # Create service and run optimization
            service = FixedScalablePMedianService(task.db_session)
            
            # Update progress during different phases
            task.progress = 0.1
            logger.info(f"Task {task.task_id}: Loading data...")
            
            # Run the actual optimization
            result = await asyncio.get_event_loop().run_in_executor(
                None, 
                self._run_scalable_optimization,
                service, 
                task
            )
            
            task.result = result
            task.status = TaskStatus.COMPLETED
            task.end_time = datetime.utcnow()
            task.progress = 1.0
            
            # Cache result
            await self._cache_result(task)
            
            logger.info(f"Task {task.task_id} completed successfully")
            
        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            task.end_time = datetime.utcnow()
            logger.error(f"Task {task.task_id} failed: {e}")
            
        finally:
            self.running_tasks -= 1
    
    def _run_scalable_optimization(self, service: FixedScalablePMedianService, 
                                 task: OptimizationTask) -> SitingAnalysisResult:
        """Run the scalable optimization with progress updates"""
        try:
            # Phase 1: Data loading (0.1 - 0.3)
            task.progress = 0.1
            
            # Phase 2: Preprocessing (0.3 - 0.5)
            logger.info(f"Task {task.task_id}: Preprocessing data...")
            task.progress = 0.5
            
            # Phase 3: P-Median optimization (0.5 - 0.9)
            logger.info(f"Task {task.task_id}: Running P-Median optimization...")
            result = service.fixed_scalable_pmedian_analysis(
                task.request,
                use_time_weighting=task.kwargs.get('use_time_weighting', True),
                remove_outliers=task.kwargs.get('remove_outliers', True),
                contamination=task.kwargs.get('contamination', 0.02),
                sampling_size=task.kwargs.get('sampling_size', 10000)
            )
            task.progress = 0.9
            
            # Phase 4: Final processing (0.9 - 1.0)
            logger.info(f"Task {task.task_id}: Finalizing results...")
            task.progress = 1.0
            
            return result
            
        except Exception as e:
            logger.error(f"Error in scalable optimization for task {task.task_id}: {e}")
            raise
    
    async def _estimate_completion_time(self, task: OptimizationTask):
        """Estimate completion time based on dataset size and complexity"""
        try:
            # Base time estimates (in minutes)
            base_time_per_depot = 2  # 2 minutes per depot
            base_time_per_1k_orders = 0.5  # 0.5 minutes per 1000 orders
            
            # Quick count estimation
            estimated_orders = 1000  # Default assumption
            
            estimated_minutes = (
                task.request.num_depots * base_time_per_depot +
                (estimated_orders / 1000) * base_time_per_1k_orders
            )
            
            # Add buffer for large datasets
            if estimated_orders > 100000:
                estimated_minutes *= 1.5
            elif estimated_orders > 500000:
                estimated_minutes *= 2.0
            elif estimated_orders > 1000000:
                estimated_minutes *= 3.0
            
            if task.start_time:
                task.estimated_completion = task.start_time + timedelta(minutes=estimated_minutes)
            
            logger.info(f"Task {task.task_id}: Estimated completion in {estimated_minutes:.1f} minutes")
            
        except Exception as e:
            logger.error(f"Error estimating completion time: {e}")
    
    async def _cache_result(self, task: OptimizationTask):
        """Cache the optimization result"""
        try:
            if task.result:
                cache_file = os.path.join(self.results_cache_dir, f"{task.task_id}.pkl")
                with open(cache_file, 'wb') as f:
                    pickle.dump(task.result, f)
                logger.info(f"Cached result for task {task.task_id}")
        except Exception as e:
            logger.error(f"Error caching result for task {task.task_id}: {e}")
    
    async def get_task_status(self, task_id: UUID) -> Optional[Dict[str, Any]]:
        """Get task status and progress"""
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        return task.to_dict()
    
    async def get_task_result(self, task_id: UUID) -> Optional[SitingAnalysisResult]:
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
                    return pickle.load(f)
        except Exception as e:
            logger.error(f"Error loading cached result for task {task_id}: {e}")
        
        return None
    
    async def cancel_task(self, task_id: UUID) -> bool:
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
    
    async def list_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List recent tasks"""
        tasks = list(self.tasks.values())
        # Sort by start time, most recent first
        tasks.sort(key=lambda t: t.start_time or datetime.min, reverse=True)
        return [task.to_dict() for task in tasks[:limit]]
    
    async def cleanup_old_tasks(self, max_age_hours: int = 24):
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


# Global task manager instance
optimization_manager = AsyncOptimizationManager()
