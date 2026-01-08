"""
Celery application setup and configuration for background task processing.

This module configures Celery for handling async tasks like ticket generation,
email sending, and other background operations.

File: app/workers/celery_app.py
"""

import os
from typing import Any, Dict, List
from celery import Celery
from kombu import Queue

from app.config.settings import get_settings

# Get application settings
settings = get_settings()

# Create Celery instance
celery_app = Celery(
    "attendance_saas_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.workers.ticket_worker",
        "app.workers.email_worker",
        "app.workers.report_worker",
        "app.workers.notification_worker"
    ]
)


# Celery configuration
class CeleryConfig:
    """Celery configuration settings."""
    
    # Broker settings
    broker_url = settings.CELERY_BROKER_URL
    result_backend = settings.CELERY_RESULT_BACKEND
    
    # Task settings
    task_serializer = "json"
    accept_content = ["json"]
    result_serializer = "json"
    timezone = "UTC"
    enable_utc = True
    
    # Worker settings
    worker_prefetch_multiplier = 4
    worker_max_tasks_per_child = 1000
    worker_disable_rate_limits = False
    
    # Task execution settings
    task_acks_late = True
    task_reject_on_worker_lost = True
    task_default_retry_delay = 60  # 1 minute
    task_max_retries = 3
    
    # Queue configuration
    task_routes = {
        # High priority tasks
        "app.workers.ticket_worker.generate_ticket": {"queue": "high_priority"},
        "app.workers.ticket_worker.generate_bulk_tickets": {"queue": "high_priority"},
        "app.workers.ticket_worker.regenerate_ticket": {"queue": "high_priority"},
        "app.workers.ticket_worker.validate_ticket_qr": {"queue": "high_priority"},
        "app.workers.ticket_worker.use_ticket": {"queue": "high_priority"},
        
        # Email tasks
        "app.workers.email_worker.send_email": {"queue": "emails"},
        "app.workers.email_worker.send_bulk_emails": {"queue": "emails"},
        "app.workers.email_worker.send_confirmation_email": {"queue": "emails"},
        "app.workers.email_worker.send_invitation_email": {"queue": "emails"},
        "app.workers.email_worker.send_ticket_email": {"queue": "emails"},
        "app.workers.email_worker.send_event_reminder": {"queue": "emails"},
        "app.workers.email_worker.send_attendee_notification": {"queue": "emails"},
        
        # Report generation (can be slower)
        "app.workers.report_worker.generate_attendance_report": {"queue": "reports"},
        "app.workers.report_worker.export_attendees": {"queue": "reports"},
        "app.workers.report_worker.generate_event_analytics": {"queue": "reports"},
        
        # Notifications
        "app.workers.notification_worker.send_notification": {"queue": "notifications"},
        "app.workers.notification_worker.send_bulk_notifications": {"queue": "notifications"},
        "app.workers.notification_worker.send_event_reminders": {"queue": "notifications"},
        
        # Maintenance tasks
        "app.workers.maintenance_worker.cleanup_old_results": {"queue": "maintenance"},
        "app.workers.maintenance_worker.cleanup_expired_tokens": {"queue": "maintenance"},
        "app.workers.maintenance_worker.update_subscription_status": {"queue": "maintenance"},
    }
    
    # Queue definitions
    task_queues = [
        Queue("default", routing_key="default"),
        Queue("high_priority", routing_key="high_priority"),
        Queue("emails", routing_key="emails"),
        Queue("reports", routing_key="reports"),
        Queue("notifications", routing_key="notifications"),
        Queue("maintenance", routing_key="maintenance"),
    ]
    
    # Default queue
    task_default_queue = "default"
    task_default_routing_key = "default"
    
    # Result settings
    result_expires = 3600  # 1 hour
    result_persistent = True
    
    # Monitoring
    worker_send_task_events = True
    task_send_sent_event = True
    
    # Error handling
    task_annotations = {
        "*": {
            "rate_limit": "100/m",  # Global rate limit
        },
        "app.workers.email_worker.send_email": {
            "rate_limit": "30/m",  # Email rate limit (AWS SES limits)
            "retry_kwargs": {"max_retries": 5, "countdown": 300}  # 5 min delay
        },
        "app.workers.email_worker.send_bulk_emails": {
            "rate_limit": "10/m",  # Bulk email rate limit
            "retry_kwargs": {"max_retries": 3, "countdown": 600}  # 10 min delay
        },
        "app.workers.ticket_worker.generate_ticket": {
            "rate_limit": "50/m",
            "retry_kwargs": {"max_retries": 3, "countdown": 60}
        },
        "app.workers.ticket_worker.generate_bulk_tickets": {
            "rate_limit": "5/m",  # Bulk operations are slower
            "retry_kwargs": {"max_retries": 2, "countdown": 300}
        },
        "app.workers.report_worker.*": {
            "rate_limit": "20/m",
            "retry_kwargs": {"max_retries": 2, "countdown": 180}
        }
    }
    
    # Security
    worker_hijack_root_logger = False
    worker_log_color = False
    
    # Serialization security
    task_serializer = 'json'
    result_serializer = 'json'
    accept_content = ['json']  # Ignore other content
    
    # Timezone
    timezone = 'UTC'
    enable_utc = True


# Apply configuration
celery_app.config_from_object(CeleryConfig)


# Task base class with common functionality
class BaseTask(celery_app.Task):
    """Base task class with common error handling and logging."""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """Called when task fails."""
        import logging
        logger = logging.getLogger(__name__)
        
        logger.error(
            f"Task {self.name} failed: {exc}",
            extra={
                "task_id": task_id,
                "task_name": self.name,
                "args": args,
                "kwargs": kwargs,
                "exception": str(exc),
                "traceback": str(einfo)
            }
        )
        
        # Could send alert to monitoring service here
        # self._send_failure_alert(task_id, exc)
    
    def on_retry(self, exc, task_id, args, kwargs, einfo):
        """Called when task is retried."""
        import logging
        logger = logging.getLogger(__name__)
        
        logger.warning(
            f"Retrying task {self.name}: {exc}",
            extra={
                "task_id": task_id,
                "task_name": self.name,
                "args": args,
                "kwargs": kwargs,
                "retry_count": self.request.retries,
                "max_retries": self.max_retries,
                "exception": str(exc)
            }
        )
    
    def on_success(self, retval, task_id, args, kwargs):
        """Called when task succeeds."""
        import logging
        logger = logging.getLogger(__name__)
        
        logger.info(
            f"Task {self.name} completed successfully",
            extra={
                "task_id": task_id,
                "task_name": self.name,
                "result_summary": str(retval)[:200] if retval else None,
                "execution_time": getattr(self.request, 'execution_time', None)
            }
        )


# Set base task class
celery_app.Task = BaseTask


# Celery beat schedule for periodic tasks
celery_app.conf.beat_schedule = {
    # Clean up old task results every day at 2 AM UTC
    "cleanup-old-results": {
        "task": "app.workers.maintenance_worker.cleanup_old_results",
        "schedule": 86400.0,  # 24 hours
        "options": {"queue": "maintenance"}
    },
    
    # Clean up expired tokens every 6 hours
    "cleanup-expired-tokens": {
        "task": "app.workers.maintenance_worker.cleanup_expired_tokens", 
        "schedule": 21600.0,  # 6 hours
        "options": {"queue": "maintenance"}
    },
    
    # Send daily stats email to admins at 8 AM UTC
    "daily-stats-email": {
        "task": "app.workers.email_worker.send_daily_stats",
        "schedule": 86400.0,
        "options": {"queue": "emails"}
    },
    
    # Check for expired tickets every hour
    "expire-old-tickets": {
        "task": "app.workers.ticket_worker.expire_old_tickets",
        "schedule": 3600.0,  # 1 hour
        "options": {"queue": "default"}
    },
    
    # Send event reminders - check every hour for events in next 24 hours
    "send-event-reminders": {
        "task": "app.workers.notification_worker.send_event_reminders",
        "schedule": 3600.0,  # Check every hour
        "options": {"queue": "notifications"}
    },
    
    # Update subscription statuses daily at 1 AM UTC
    "update-subscription-status": {
        "task": "app.workers.maintenance_worker.update_subscription_status",
        "schedule": 86400.0,
        "options": {"queue": "maintenance"}
    },
    
    # Generate weekly analytics reports on Sundays at 10 AM UTC
    "weekly-analytics-reports": {
        "task": "app.workers.report_worker.generate_weekly_analytics",
        "schedule": 604800.0,  # 7 days
        "options": {"queue": "reports"}
    }
}


# Helper functions for task management
def get_task_status(task_id: str) -> Dict[str, Any]:
    """
    Get status of a Celery task.
    
    Args:
        task_id: Task ID to check
        
    Returns:
        Dictionary with task status information
    """
    try:
        result = celery_app.AsyncResult(task_id)
        return {
            "task_id": task_id,
            "status": result.status,
            "result": result.result,
            "traceback": result.traceback,
            "date_done": result.date_done.isoformat() if result.date_done else None,
            "successful": result.successful(),
            "failed": result.failed(),
            "ready": result.ready()
        }
    except Exception as e:
        return {
            "task_id": task_id,
            "status": "ERROR",
            "error": str(e)
        }


def revoke_task(task_id: str, terminate: bool = False) -> bool:
    """
    Revoke (cancel) a Celery task.
    
    Args:
        task_id: Task ID to revoke
        terminate: Whether to terminate if already executing
        
    Returns:
        True if successful, False otherwise
    """
    try:
        celery_app.control.revoke(task_id, terminate=terminate)
        return True
    except Exception as e:
        import logging
        logging.error(f"Failed to revoke task {task_id}: {e}")
        return False


def get_active_tasks() -> List[Dict[str, Any]]:
    """
    Get list of currently active tasks.
    
    Returns:
        List of active task information
    """
    try:
        inspect = celery_app.control.inspect()
        active = inspect.active()
        
        if not active:
            return []
        
        tasks = []
        for worker, task_list in active.items():
            for task in task_list:
                tasks.append({
                    "worker": worker,
                    "task_id": task["id"],
                    "name": task["name"],
                    "args": task.get("args", []),
                    "kwargs": task.get("kwargs", {}),
                    "time_start": task.get("time_start"),
                    "hostname": task.get("hostname"),
                    "delivery_info": task.get("delivery_info", {})
                })
        
        return tasks
    except Exception as e:
        import logging
        logging.error(f"Failed to get active tasks: {e}")
        return []


def get_worker_stats() -> Dict[str, Any]:
    """
    Get Celery worker statistics.
    
    Returns:
        Dictionary with worker statistics
    """
    try:
        inspect = celery_app.control.inspect()
        stats = inspect.stats()
        
        if not stats:
            return {"workers": 0, "details": {}}
        
        # Process stats to make them more readable
        processed_stats = {}
        for worker, worker_stats in stats.items():
            processed_stats[worker] = {
                "status": "online",
                "processed_tasks": worker_stats.get("total", {}),
                "active_tasks": len(worker_stats.get("active", [])),
                "load_avg": worker_stats.get("rusage", {}).get("utime", 0),
                "memory_usage": worker_stats.get("rusage", {}).get("maxrss", 0)
            }
        
        return {
            "workers": len(stats),
            "details": processed_stats,
            "total_processed": sum(
                worker.get("processed_tasks", {}).get("total", 0) 
                for worker in processed_stats.values()
            ),
            "total_active": sum(
                worker.get("active_tasks", 0) 
                for worker in processed_stats.values()
            )
        }
    except Exception as e:
        import logging
        logging.error(f"Failed to get worker stats: {e}")
        return {"workers": 0, "details": {}, "error": str(e)}


def get_queue_lengths() -> Dict[str, int]:
    """
    Get the length of each queue.
    
    Returns:
        Dictionary mapping queue names to lengths
    """
    try:
        inspect = celery_app.control.inspect()
        active_queues = inspect.active_queues()
        
        if not active_queues:
            return {}
        
        # This is a simplified version - actual queue length monitoring
        # would require broker-specific implementations
        queue_info = {}
        for worker, queues in active_queues.items():
            for queue in queues:
                queue_name = queue['name']
                if queue_name not in queue_info:
                    queue_info[queue_name] = 0
                # This would need actual queue length from Redis/RabbitMQ
                queue_info[queue_name] += queue.get('messages', 0)
        
        return queue_info
    except Exception as e:
        import logging
        logging.error(f"Failed to get queue lengths: {e}")
        return {}


# Task decorators for common patterns
def retry_on_exception(max_retries=3, countdown=60, exceptions=(Exception,)):
    """
    Decorator to automatically retry tasks on specific exceptions.
    
    Args:
        max_retries: Maximum number of retry attempts
        countdown: Delay between retries in seconds
        exceptions: Tuple of exceptions to retry on
        
    Returns:
        Decorated function
    """
    def decorator(func):
        def wrapper(self, *args, **kwargs):
            try:
                return func(self, *args, **kwargs)
            except exceptions as exc:
                if self.request.retries < max_retries:
                    raise self.retry(countdown=countdown, exc=exc)
                raise exc
        return wrapper
    return decorator


def log_task_execution(func):
    """
    Decorator to log task execution details.
    
    Args:
        func: Function to decorate
        
    Returns:
        Decorated function
    """
    def wrapper(self, *args, **kwargs):
        import logging
        import time
        
        logger = logging.getLogger(__name__)
        start_time = time.time()
        
        logger.info(
            f"Starting task {self.name}",
            extra={
                "task_id": self.request.id,
                "task_name": self.name,
                "args_count": len(args),
                "kwargs_keys": list(kwargs.keys()) if kwargs else []
            }
        )
        
        try:
            result = func(self, *args, **kwargs)
            execution_time = time.time() - start_time
            
            logger.info(
                f"Completed task {self.name} in {execution_time:.2f}s",
                extra={
                    "task_id": self.request.id,
                    "execution_time": execution_time,
                    "success": True
                }
            )
            
            return result
        except Exception as exc:
            execution_time = time.time() - start_time
            
            logger.error(
                f"Task {self.name} failed after {execution_time:.2f}s: {exc}",
                extra={
                    "task_id": self.request.id,
                    "execution_time": execution_time,
                    "success": False,
                    "exception": str(exc)
                }
            )
            raise
    
    return wrapper


# Health check function
def check_celery_health() -> Dict[str, Any]:
    """
    Check Celery broker and worker health.
    
    Returns:
        Dictionary with health check results
    """
    health_status = {
        "broker_healthy": False,
        "broker_error": None,
        "workers_healthy": False,
        "worker_count": 0,
        "active_tasks": 0,
        "failed_tasks": 0,
        "overall_healthy": False
    }
    
    # Check broker connection
    try:
        with celery_app.connection_or_acquire() as conn:
            conn.ensure_connection(max_retries=3, timeout=10)
        health_status["broker_healthy"] = True
    except Exception as e:
        health_status["broker_error"] = str(e)
    
    # Check workers
    try:
        inspect = celery_app.control.inspect()
        stats = inspect.stats()
        
        if stats:
            health_status["workers_healthy"] = True
            health_status["worker_count"] = len(stats)
            
            # Get active task count
            active = inspect.active()
            if active:
                health_status["active_tasks"] = sum(
                    len(tasks) for tasks in active.values()
                )
    except Exception as e:
        health_status["broker_error"] = health_status.get("broker_error", "") + f"; Worker check failed: {str(e)}"
    
    # Overall health
    health_status["overall_healthy"] = (
        health_status["broker_healthy"] and 
        health_status["workers_healthy"] and 
        health_status["worker_count"] > 0
    )
    
    return health_status


# Graceful shutdown handler
def graceful_shutdown():
    """Handle graceful shutdown of Celery workers."""
    import signal
    import sys
    
    def signal_handler(signum, frame):
        import logging
        logger = logging.getLogger(__name__)
        logger.info("Received shutdown signal, gracefully stopping workers...")
        
        # Stop accepting new tasks
        celery_app.control.cancel_consumer('default')
        celery_app.control.cancel_consumer('high_priority')
        celery_app.control.cancel_consumer('emails')
        celery_app.control.cancel_consumer('reports')
        celery_app.control.cancel_consumer('notifications')
        
        sys.exit(0)
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)


# Export the celery app instance and utilities
__all__ = [
    "celery_app",
    "get_task_status",
    "revoke_task",
    "get_active_tasks",
    "get_worker_stats",
    "get_queue_lengths",
    "check_celery_health",
    "retry_on_exception",
    "log_task_execution",
    "graceful_shutdown"
]
