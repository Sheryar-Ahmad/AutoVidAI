"""
AutoVidAI Job Queue Module

Manages multiple video creation tasks with priority queuing,
background execution, and status tracking.
"""

import threading
import queue
import time
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass, field
from loguru import logger


# ─── ENUMS ────────────────────────────────────────────────────────────────────
class JobStatus(Enum):
    """Possible states for a job in the queue."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class JobPriority(Enum):
    """Priority levels for queue ordering."""
    LOW = 0
    NORMAL = 5
    HIGH = 10
    URGENT = 15


# ─── DATA CLASSES ─────────────────────────────────────────────────────────────
@dataclass
class JobResult:
    """Result data for a completed job."""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    completed_at: Optional[datetime] = None


@dataclass
class Job:
    """
    Represents a single video creation/upload task.
    
    Attributes:
        job_id: Unique identifier
        job_type: Type of job (create_video, upload_video, etc.)
        params: Parameters for the job
        priority: Priority level in queue
        status: Current status
        progress: Progress percentage (0-100)
        progress_message: Current status message
        created_at: When job was created
        started_at: When job started executing
        completed_at: When job finished
        result: Job result after completion
    """
    job_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    job_type: str = "create_video"
    params: Dict[str, Any] = field(default_factory=dict)
    priority: JobPriority = JobPriority.NORMAL
    status: JobStatus = JobStatus.PENDING
    progress: int = 0
    progress_message: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[JobResult] = None


# ─── JOB QUEUE ────────────────────────────────────────────────────────────────
class JobQueue:
    """
    Thread-safe job queue for managing multiple video creation tasks.
    
    Features:
    - Priority-based ordering
    - Configurable concurrency
    - Progress tracking per job
    - Pause/resume/cancel support
    - Status callbacks
    """
    
    def __init__(self, max_workers: int = 1) -> None:
        """
        Initialize the job queue.
        
        Args:
            max_workers: Maximum concurrent jobs (1 for most users)
        """
        self.max_workers = max_workers
        self._queue: queue.PriorityQueue = queue.PriorityQueue()
        self._jobs: Dict[str, Job] = {}
        self._lock = threading.Lock()
        self._active_jobs: Dict[str, threading.Thread] = {}
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        
        self.on_job_start: Optional[Callable[[Job], None]] = None
        self.on_job_progress: Optional[Callable[[Job, int, str], None]] = None
        self.on_job_complete: Optional[Callable[[Job, JobResult], None]] = None
        self.on_job_error: Optional[Callable[[Job, str], None]] = None
        
        logger.info(f"JobQueue initialized with {max_workers} worker(s)")
    
    def add_job(
        self,
        job_type: str,
        params: Dict[str, Any] = None,
        priority: JobPriority = JobPriority.NORMAL,
        execute_func: Optional[Callable] = None
    ) -> str:
        """
        Add a new job to the queue.
        
        Args:
            job_type: Type of job
            params: Job parameters
            priority: Priority level
            execute_func: Function to execute for this job
            
        Returns:
            job_id string
        """
        job = Job(
            job_type=job_type,
            params=params or {},
            priority=priority
        )
        
        # Store execute function reference
        if execute_func:
            job.params['_execute_func'] = execute_func
        
        with self._lock:
            self._jobs[job.job_id] = job
            # Priority queue: higher priority first, then older jobs first
            self._queue.put((
                -priority.value,  # Negative for highest-first ordering
                job.created_at.timestamp(),
                job.job_id
            ))
        
        logger.info(f"Job added: {job.job_id} ({job_type}) - Priority: {priority.name}")
        
        # Start worker if not running
        if not self._running:
            self.start()
        
        return job.job_id
    
    def start(self) -> None:
        """Start processing jobs in the queue."""
        if self._running:
            return
        
        self._running = True
        self._worker_thread = threading.Thread(
            target=self._process_queue,
            daemon=True,
            name="JobQueue-Worker"
        )
        self._worker_thread.start()
        logger.info("Job queue worker started")
    
    def stop(self) -> None:
        """Stop processing jobs."""
        self._running = False
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=5)
        logger.info("Job queue worker stopped")
    
    def pause(self) -> None:
        """Pause queue processing."""
        self._running = False
        logger.info("Job queue paused")
    
    def resume(self) -> None:
        """Resume queue processing."""
        self.start()
    
    def _process_queue(self) -> None:
        """Main worker loop that processes jobs from the queue."""
        while self._running:
            try:
                # Check if we can start new jobs
                with self._lock:
                    active_count = len(self._active_jobs)
                
                if active_count >= self.max_workers:
                    time.sleep(0.5)
                    continue
                
                # Get next job (non-blocking)
                try:
                    _, _, job_id = self._queue.get(timeout=1)
                except queue.Empty:
                    continue
                
                with self._lock:
                    if job_id not in self._jobs:
                        continue
                    job = self._jobs[job_id]
                    
                    # Skip cancelled jobs
                    if job.status == JobStatus.CANCELLED:
                        self._queue.task_done()
                        continue
                    
                    # Start the job
                    job.status = JobStatus.RUNNING
                    job.started_at = datetime.now()
                    job.progress = 0
                    job.progress_message = "Starting..."
                    
                    if self.on_job_start:
                        try:
                            self.on_job_start(job)
                        except Exception as e:
                            logger.error(f"on_job_start callback failed: {e}")
                
                # Execute in a worker thread
                worker = threading.Thread(
                    target=self._execute_job,
                    args=(job,),
                    daemon=True,
                    name=f"Job-{job.job_id}"
                )
                
                with self._lock:
                    self._active_jobs[job.job_id] = worker
                
                worker.start()
                
            except Exception as e:
                logger.error(f"Queue processing error: {e}")
                time.sleep(1)
    
    def _execute_job(self, job: Job) -> None:
        """Execute a single job in its own thread."""
        execute_func = job.params.pop('_execute_func', None)
        
        try:
            if execute_func:
                # Create progress callback for the job
                def progress_callback(percent: int, message: str = ""):
                    job.progress = min(percent, 100)
                    job.progress_message = message or f"Progress: {percent}%"
                    if self.on_job_progress:
                        try:
                            self.on_job_progress(job, percent, job.progress_message)
                        except Exception as e:
                            logger.error(f"Progress callback error: {e}")
                
                # Add callback to params
                job.params['progress_callback'] = progress_callback
                
                # Execute the job function
                result = execute_func(**job.params)
                
                if isinstance(result, JobResult):
                    job.result = result
                else:
                    job.result = JobResult(
                        success=True,
                        message="Job completed successfully",
                        data={"result": result} if result else {}
                    )
                
                job.status = JobStatus.COMPLETED
                job.progress = 100
                job.progress_message = "Complete!"
                
            else:
                job.result = JobResult(
                    success=False,
                    message="No execution function provided",
                    error="Missing execute_func"
                )
                job.status = JobStatus.FAILED
                
        except Exception as e:
            logger.error(f"Job {job.job_id} failed: {e}")
            job.result = JobResult(
                success=False,
                message=f"Job failed: {str(e)}",
                error=str(e)
            )
            job.status = JobStatus.FAILED
            
            if self.on_job_error:
                try:
                    self.on_job_error(job, str(e))
                except Exception as cb_err:
                    logger.error(f"Error callback failed: {cb_err}")
        
        finally:
            job.completed_at = datetime.now()
            
            # Notify completion
            if self.on_job_complete:
                try:
                    self.on_job_complete(job, job.result)
                except Exception as e:
                    logger.error(f"Complete callback error: {e}")
            
            # Clean up
            with self._lock:
                if job.job_id in self._active_jobs:
                    del self._active_jobs[job.job_id]
            
            self._queue.task_done()
    
    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a pending or running job.
        
        Args:
            job_id: ID of job to cancel
            
        Returns:
            True if job was cancelled
        """
        with self._lock:
            if job_id not in self._jobs:
                return False
            
            job = self._jobs[job_id]
            if job.status in (JobStatus.PENDING,):
                job.status = JobStatus.CANCELLED
                job.progress_message = "Cancelled"
                logger.info(f"Job {job_id} cancelled")
                return True
            elif job.status == JobStatus.RUNNING:
                job.status = JobStatus.CANCELLED
                job.progress_message = "Cancelling..."
                logger.info(f"Job {job_id} cancellation requested")
                return True
        
        return False
    
    def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID."""
        with self._lock:
            return self._jobs.get(job_id)
    
    def get_all_jobs(self) -> List[Job]:
        """Get all jobs in the queue."""
        with self._lock:
            return list(self._jobs.values())
    
    def get_active_jobs(self) -> List[Job]:
        """Get currently running jobs."""
        with self._lock:
            return [j for j in self._jobs.values() if j.status == JobStatus.RUNNING]
    
    def get_pending_jobs(self) -> List[Job]:
        """Get jobs waiting in queue."""
        with self._lock:
            return [j for j in self._jobs.values() if j.status == JobStatus.PENDING]
    
    def clear_completed(self) -> int:
        """Remove completed/failed/cancelled jobs from tracking. Returns count removed."""
        removed = 0
        with self._lock:
            to_remove = [
                jid for jid, job in self._jobs.items()
                if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED)
            ]
            for jid in to_remove:
                del self._jobs[jid]
                removed += 1
        
        logger.info(f"Cleared {removed} completed jobs")
        return removed
    
    def get_queue_size(self) -> int:
        """Get number of pending jobs."""
        return self._queue.qsize()
    
    def get_stats(self) -> Dict[str, int]:
        """Get queue statistics."""
        with self._lock:
            jobs = list(self._jobs.values())
            return {
                "total": len(jobs),
                "pending": sum(1 for j in jobs if j.status == JobStatus.PENDING),
                "running": sum(1 for j in jobs if j.status == JobStatus.RUNNING),
                "completed": sum(1 for j in jobs if j.status == JobStatus.COMPLETED),
                "failed": sum(1 for j in jobs if j.status == JobStatus.FAILED),
                "cancelled": sum(1 for j in jobs if j.status == JobStatus.CANCELLED)
            }


# ─── SELF-TEST ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("AutoVidAI Job Queue - Self Test")
    print("=" * 60)
    
    import random
    
    # Create queue
    jq = JobQueue(max_workers=2)
    
    # Define callbacks
    def on_start(job):
        print(f"  ▶ Started: {job.job_id} - {job.job_type}")
    
    def on_progress(job, percent, message):
        print(f"    📊 {job.job_id}: {percent}% - {message}")
    
    def on_complete(job, result):
        status = "✅" if result.success else "❌"
        print(f"  {status} Complete: {job.job_id} - {result.message}")
    
    def on_error(job, error):
        print(f"  ❌ Error: {job.job_id} - {error}")
    
    jq.on_job_start = on_start
    jq.on_job_progress = on_progress
    jq.on_job_complete = on_complete
    jq.on_job_error = on_error
    
    # Test job function
    def test_video_creation(topic: str = "", length: int = 5, progress_callback=None, **kwargs):
        """Simulate video creation."""
        for i in range(5):
            time.sleep(0.5)
            if progress_callback:
                progress_callback((i + 1) * 20, f"Step {i + 1} of 5...")
        return JobResult(
            success=True,
            message=f"Video created for '{topic}' ({length} min)",
            data={"video_path": f"/output/{topic.replace(' ', '_')}.mp4"}
        )
    
    # Add test jobs
    print("\n📋 Adding test jobs...")
    jq.add_job("create_video", {"topic": "Space Exploration", "length": 8}, 
               JobPriority.HIGH, test_video_creation)
    jq.add_job("create_video", {"topic": "Ancient Rome", "length": 5},
               JobPriority.NORMAL, test_video_creation)
    jq.add_job("create_video", {"topic": "AI Revolution", "length": 3},
               JobPriority.LOW, test_video_creation)
    
    # Wait for completion
    print("\n⏳ Processing jobs...")
    time.sleep(5)
    
    # Show stats
    stats = jq.get_stats()
    print(f"\n📊 Queue Stats: {stats}")
    
    jq.stop()
    print("\n✅ Job Queue test complete!")