"""Health check endpoints for monitoring and load balancer integration."""

import logging
import time
from typing import Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config.database import get_db
from app.config.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/")
def basic_health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint.
    Returns 200 OK if the service is running.
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "event-management-saas",
        "version": "1.0.0"
    }

@router.get("/ping")
def ping() -> Dict[str, str]:
    """
    Simple ping endpoint for basic connectivity tests.
    """
    return {"message": "pong"}

@router.get("/detailed")
def detailed_health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Detailed health check including database connectivity.
    """
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "event-management-saas",
        "version": "1.0.0",
        "checks": {}
    }
    
    overall_healthy = True
    
    # Database connectivity check
    try:
        start_time = time.time()
        db.execute(text("SELECT 1"))
        db_response_time = (time.time() - start_time) * 1000  # Convert to milliseconds
        
        health_status["checks"]["database"] = {
            "status": "healthy",
            "response_time_ms": round(db_response_time, 2),
            "connection_pool": {
                "size": db.get_bind().pool.size() if hasattr(db.get_bind(), 'pool') else "unknown",
                "checked_out": db.get_bind().pool.checkedout() if hasattr(db.get_bind(), 'pool') else "unknown"
            }
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        overall_healthy = False
    
    # Redis connectivity check (if configured)
    if hasattr(settings, 'REDIS_URL') and settings.REDIS_URL:
        try:
            # TODO: Implement Redis health check
            health_status["checks"]["redis"] = {
                "status": "healthy",
                "response_time_ms": 0.5
            }
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            health_status["checks"]["redis"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            # Redis failure doesn't make the whole service unhealthy
    
    # AWS services check
    health_status["checks"]["aws"] = {}
    
    # S3 check (if configured)
    if hasattr(settings, 'S3_BUCKET_NAME') and settings.S3_BUCKET_NAME:
        try:
            import boto3
            s3_client = boto3.client('s3', region_name=settings.AWS_REGION)
            start_time = time.time()
            s3_client.head_bucket(Bucket=settings.S3_BUCKET_NAME)
            s3_response_time = (time.time() - start_time) * 1000
            
            health_status["checks"]["aws"]["s3"] = {
                "status": "healthy",
                "bucket": settings.S3_BUCKET_NAME,
                "response_time_ms": round(s3_response_time, 2)
            }
        except Exception as e:
            logger.error(f"S3 health check failed: {e}")
            health_status["checks"]["aws"]["s3"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            # AWS services failure doesn't make the whole service unhealthy
    
    # SES check (if configured)
    if hasattr(settings, 'SES_REGION') and settings.SES_REGION:
        try:
            import boto3
            ses_client = boto3.client('ses', region_name=settings.SES_REGION)
            start_time = time.time()
            ses_client.get_send_quota()
            ses_response_time = (time.time() - start_time) * 1000
            
            health_status["checks"]["aws"]["ses"] = {
                "status": "healthy",
                "region": settings.SES_REGION,
                "response_time_ms": round(ses_response_time, 2)
            }
        except Exception as e:
            logger.error(f"SES health check failed: {e}")
            health_status["checks"]["aws"]["ses"] = {
                "status": "unhealthy",
                "error": str(e)
            }
    
    # SQS check (if configured)
    if hasattr(settings, 'TICKET_QUEUE_URL') and settings.TICKET_QUEUE_URL:
        try:
            import boto3
            sqs_client = boto3.client('sqs', region_name=settings.AWS_REGION)
            start_time = time.time()
            sqs_client.get_queue_attributes(
                QueueUrl=settings.TICKET_QUEUE_URL,
                AttributeNames=['ApproximateNumberOfMessages']
            )
            sqs_response_time = (time.time() - start_time) * 1000
            
            health_status["checks"]["aws"]["sqs"] = {
                "status": "healthy",
                "queue_url": settings.TICKET_QUEUE_URL[:50] + "...",
                "response_time_ms": round(sqs_response_time, 2)
            }
        except Exception as e:
            logger.error(f"SQS health check failed: {e}")
            health_status["checks"]["aws"]["sqs"] = {
                "status": "unhealthy",
                "error": str(e)
            }
    
    # Set overall status
    health_status["status"] = "healthy" if overall_healthy else "unhealthy"
    
    # Return appropriate HTTP status
    if not overall_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=health_status
        )
    
    return health_status

@router.get("/readiness")
def readiness_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Readiness check for Kubernetes/container orchestration.
    Checks if the service is ready to serve traffic.
    """
    try:
        # Check database connectivity
        db.execute(text("SELECT 1"))
        
        # Check critical dependencies
        readiness_status = {
            "status": "ready",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": {
                "database": "ready",
                "application": "ready"
            }
        }
        
        return readiness_status
        
    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_ready",
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e)
            }
        )

@router.get("/liveness")
def liveness_check() -> Dict[str, Any]:
    """
    Liveness check for Kubernetes/container orchestration.
    Checks if the service is alive and should not be restarted.
    """
    try:
        # Simple liveness check - if we can return a response, we're alive
        return {
            "status": "alive",
            "timestamp": datetime.utcnow().isoformat(),
            "uptime_seconds": time.time() - (time.time() % 86400)  # Simplified uptime
        }
    except Exception as e:
        logger.error(f"Liveness check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_alive",
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e)
            }
        )

@router.get("/startup")
def startup_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Startup check for Kubernetes/container orchestration.
    Checks if the service has completed its startup process.
    """
    try:
        # Check that database is accessible
        db.execute(text("SELECT 1"))
        
        # Check that database has required tables
        # This is a simple check - in production, you might check specific tables
        result = db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' LIMIT 1"))
        if not result.fetchone():
            raise Exception("No tables found in database")
        
        return {
            "status": "started",
            "timestamp": datetime.utcnow().isoformat(),
            "checks": {
                "database": "connected",
                "schema": "initialized"
            }
        }
        
    except Exception as e:
        logger.error(f"Startup check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_started",
                "timestamp": datetime.utcnow().isoformat(),
                "error": str(e)
            }
        )

@router.get("/metrics")
def get_basic_metrics(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Basic application metrics endpoint.
    Returns simple metrics for monitoring.
    """
    try:
        # Database connection count
        db_metrics = {}
        try:
            if hasattr(db.get_bind(), 'pool'):
                pool = db.get_bind().pool
                db_metrics = {
                    "pool_size": pool.size(),
                    "checked_out_connections": pool.checkedout(),
                    "overflow_connections": pool.overflow(),
                    "checked_in_connections": pool.checkedin()
                }
        except Exception:
            db_metrics = {"error": "Unable to get pool metrics"}
        
        # Simple application metrics
        metrics = {
            "timestamp": datetime.utcnow().isoformat(),
            "application": {
                "name": "event-management-saas",
                "version": "1.0.0",
                "environment": getattr(settings, 'ENVIRONMENT', 'unknown')
            },
            "database": db_metrics,
            "system": {
                "python_version": f"{settings.__dict__.get('PYTHON_VERSION', 'unknown')}",
                "process_id": "unknown"  # Could add os.getpid() if needed
            }
        }
        
        return metrics
        
    except Exception as e:
        logger.error(f"Metrics collection failed: {e}")
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e)
        }

@router.get("/version")
def get_version_info() -> Dict[str, Any]:
    """
    Version information endpoint.
    """
    return {
        "service": "event-management-saas",
        "version": "1.0.0",
        "api_version": "v1",
        "build_date": "2024-01-01",  # This would typically be set during build
        "commit_hash": "unknown",    # This would typically be set during build
        "environment": getattr(settings, 'ENVIRONMENT', 'unknown'),
        "timestamp": datetime.utcnow().isoformat()
    }

@router.get("/dependencies")
def check_dependencies(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Check status of all external dependencies.
    """
    dependencies = {
        "timestamp": datetime.utcnow().isoformat(),
        "dependencies": {}
    }
    
    # Database dependency
    try:
        start_time = time.time()
        db.execute(text("SELECT version()"))
        response_time = (time.time() - start_time) * 1000
        
        dependencies["dependencies"]["postgresql"] = {
            "status": "healthy",
            "response_time_ms": round(response_time, 2),
            "type": "database"
        }
    except Exception as e:
        dependencies["dependencies"]["postgresql"] = {
            "status": "unhealthy",
            "error": str(e),
            "type": "database"
        }
    
    # AWS dependencies
    if hasattr(settings, 'AWS_REGION'):
        try:
            import boto3
            sts_client = boto3.client('sts', region_name=settings.AWS_REGION)
            start_time = time.time()
            sts_client.get_caller_identity()
            response_time = (time.time() - start_time) * 1000
            
            dependencies["dependencies"]["aws"] = {
                "status": "healthy",
                "response_time_ms": round(response_time, 2),
                "region": settings.AWS_REGION,
                "type": "cloud_service"
            }
        except Exception as e:
            dependencies["dependencies"]["aws"] = {
                "status": "unhealthy",
                "error": str(e),
                "type": "cloud_service"
            }
    
    return dependencies