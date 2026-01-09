"""
FastAPI main application module for Event Management SaaS.

This module sets up the FastAPI application with all necessary middleware,
routers, exception handlers, and startup/shutdown events.
"""

import logging
import time
from contextlib import asynccontextmanager
from typing import Dict, Any

import uvicorn
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.utils import get_openapi
from prometheus_fastapi_instrumentator import Instrumentator

from app.config.settings import get_settings
from app.config.logging import setup_logging
from app.core.middleware import (
    LoggingMiddleware,
    TenantMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware
)
from app.core.exceptions import (
    CustomHTTPException,
    ValidationException,
    AuthenticationException,
    AuthorizationException,
    TenantException
)
from app.api.api_v1.api import api_router
from app.db.session import engine, SessionLocal
from app.models import BaseModel
from sqlalchemy import select

# Get application settings
settings = get_settings()

# Set up logging
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager for startup and shutdown events.
    """
    # Startup
    logger.info("Starting up Event Management SaaS API...")
    
    # Create database tables (in production, use Alembic migrations)
    if settings.ENVIRONMENT == "development":
        logger.info("Creating database tables for development...")
        BaseModel.metadata.create_all(bind=engine)
    
    # Test database connection
    try:
        db = SessionLocal()
        db.execute(select(1))
        db.close()
        logger.info("Database connection successful")
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        # Don't raise - allow app to start, health check will report unhealthy
    
    # Initialize Redis connection
    try:
        from app.config.database import redis_client
        await redis_client.ping()
        logger.info("Redis connection successful")
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")
        # Redis is not critical for startup, so we continue
    
    logger.info("Startup completed successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Event Management SaaS API...")
    
    # Close Redis connection
    try:
        from app.config.database import redis_client
        await redis_client.close()
        logger.info("Redis connection closed")
    except Exception as e:
        logger.warning(f"Error closing Redis connection: {e}")
    
    logger.info("Shutdown completed")


def create_application() -> FastAPI:
    """
    Create and configure FastAPI application.
    
    Returns:
        FastAPI: Configured FastAPI application instance
    """
    
    # Create FastAPI app with custom OpenAPI schema
    app = FastAPI(
        title=settings.PROJECT_NAME,
        description=settings.PROJECT_DESCRIPTION,
        version=settings.VERSION,
        openapi_url=f"{settings.API_V1_STR}/openapi.json" if settings.DEBUG else None,
        docs_url=f"{settings.API_V1_STR}/docs" if settings.DEBUG else None,
        redoc_url=f"{settings.API_V1_STR}/redoc" if settings.DEBUG else None,
        lifespan=lifespan
    )
    
    # Set up middleware (order matters!)
    setup_middleware(app)
    
    # Set up exception handlers
    setup_exception_handlers(app)
    
    # Include API routers
    setup_routers(app)
    
    # Set up metrics
    if settings.ENABLE_METRICS:
        setup_metrics(app)
    
    return app


def setup_middleware(app: FastAPI) -> None:
    """Set up application middleware."""
    
    # Security headers middleware (should be first)
    app.add_middleware(SecurityHeadersMiddleware)
    
    # Trusted host middleware
    if settings.ALLOWED_HOSTS:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=settings.ALLOWED_HOSTS
        )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Total-Count", "X-Page-Count"]
    )
    
    # Rate limiting middleware
    app.add_middleware(RateLimitMiddleware)
    
    # Tenant context middleware
    app.add_middleware(TenantMiddleware)
    
    # Logging middleware (should be last)
    app.add_middleware(LoggingMiddleware)


def setup_exception_handlers(app: FastAPI) -> None:
    """Set up custom exception handlers."""
    
    @app.exception_handler(CustomHTTPException)
    async def custom_http_exception_handler(request: Request, exc: CustomHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "type": exc.error_type,
                    "message": exc.detail,
                    "code": exc.error_code,
                    "timestamp": time.time()
                }
            }
        )
    
    @app.exception_handler(ValidationException)
    async def validation_exception_handler(request: Request, exc: ValidationException):
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "type": "validation_error",
                    "message": "Validation failed",
                    "details": exc.errors,
                    "timestamp": time.time()
                }
            }
        )
    
    @app.exception_handler(AuthenticationException)
    async def auth_exception_handler(request: Request, exc: AuthenticationException):
        return JSONResponse(
            status_code=401,
            content={
                "error": {
                    "type": "authentication_error",
                    "message": exc.detail,
                    "timestamp": time.time()
                }
            }
        )
    
    @app.exception_handler(AuthorizationException)
    async def authz_exception_handler(request: Request, exc: AuthorizationException):
        return JSONResponse(
            status_code=403,
            content={
                "error": {
                    "type": "authorization_error",
                    "message": exc.detail,
                    "timestamp": time.time()
                }
            }
        )
    
    @app.exception_handler(TenantException)
    async def tenant_exception_handler(request: Request, exc: TenantException):
        return JSONResponse(
            status_code=400,
            content={
                "error": {
                    "type": "tenant_error",
                    "message": exc.detail,
                    "timestamp": time.time()
                }
            }
        )
    
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "type": "http_error",
                    "message": exc.detail,
                    "timestamp": time.time()
                }
            }
        )
    
    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "type": "internal_server_error",
                    "message": "An unexpected error occurred",
                    "timestamp": time.time()
                }
            }
        )


def setup_routers(app: FastAPI) -> None:
    """Set up API routers."""
    
    # Health check endpoint (outside of API versioning)
    # Health check endpoint (outside of API versioning)
    @app.get("/health", tags=["Health"])
    def health_check() -> Dict[str, Any]:
        """
        Health check endpoint for load balancer.
        
        Returns:
            Dict[str, Any]: Health status information
        """
        try:
            # Test database connection
            db = SessionLocal()
            db.execute(select(1))
            db.close()
            db_status = "healthy"
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            db_status = "unhealthy"
        
        try:
            # Test Redis connection
            from app.config.database import sync_redis_client
            if sync_redis_client:
                sync_redis_client.ping()
                redis_status = "healthy"
            else:
                redis_status = "unhealthy"
        except Exception as e:
            logger.warning(f"Redis health check failed: {e}")
            redis_status = "unhealthy"
        
        status = "healthy" if db_status == "healthy" else "unhealthy"
        
        return {
            "status": status,
            "version": settings.VERSION,
            "environment": settings.ENVIRONMENT,
            "services": {
                "database": db_status,
                "redis": redis_status
            },
            "timestamp": time.time()
        }
    
    # Readiness probe (more comprehensive check)
    # Readiness probe (more comprehensive check)
    @app.get("/ready", tags=["Health"])
    def readiness_check() -> Dict[str, Any]:
        """
        Readiness check endpoint with comprehensive service checks.
        
        Returns:
            Dict[str, Any]: Readiness status information
        """
        checks = {
            "database": False,
            "redis": False,
            "s3": False
        }
        
        # Database check
        try:
            db = SessionLocal()
            db.execute(select(1))
            db.close()
            checks["database"] = True
        except Exception:
            pass
        
        # Redis check
        try:
            from app.config.database import sync_redis_client
            if sync_redis_client:
                sync_redis_client.ping()
                checks["redis"] = True
        except Exception:
            pass
        
        # S3 check (optional)
        try:
            import boto3
            s3 = boto3.client('s3')
            s3.head_bucket(Bucket=settings.S3_STATIC_BUCKET)
            checks["s3"] = True
        except Exception:
            pass
        
        all_healthy = all(checks.values())
        
        return {
            "ready": all_healthy,
            "checks": checks,
            "timestamp": time.time()
        }
    
    # Include API v1 router
    app.include_router(api_router, prefix=settings.API_V1_STR)


def setup_metrics(app: FastAPI) -> None:
    """Set up Prometheus metrics."""
    instrumentator = Instrumentator(
        should_group_status_codes=False,
        should_ignore_untemplated=True,
        should_respect_env_var=True,
        should_instrument_requests_inprogress=True,
        excluded_handlers=[".*admin.*", "/metrics"],
        env_var_name="ENABLE_METRICS",
        inprogress_name="inprogress",
        inprogress_labels=True,
    )
    
    instrumentator.instrument(app).expose(app, endpoint="/metrics")


def custom_openapi():
    """Create custom OpenAPI schema with additional information."""
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description=settings.PROJECT_DESCRIPTION,
        routes=app.routes,
    )
    
    # Add custom information
    openapi_schema["info"]["contact"] = {
        "name": "API Support",
        "email": "support@yourdomain.com",
        "url": "https://yourdomain.com/support"
    }
    
    openapi_schema["info"]["license"] = {
        "name": "Proprietary",
        "url": "https://yourdomain.com/license"
    }
    
    # Add security schemes
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        },
        "CognitoAuth": {
            "type": "oauth2",
            "flows": {
                "authorizationCode": {
                    "authorizationUrl": f"https://{settings.COGNITO_DOMAIN}/oauth2/authorize",
                    "tokenUrl": f"https://{settings.COGNITO_DOMAIN}/oauth2/token",
                    "scopes": {
                        "openid": "OpenID Connect",
                        "profile": "User profile",
                        "email": "User email"
                    }
                }
            }
        }
    }
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


# Create the FastAPI application instance
app = create_application()
app.openapi = custom_openapi

# Development server configuration
if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info" if settings.DEBUG else "warning",
        access_log=settings.DEBUG
    )