"""
Custom middleware for the Event Management SaaS application.

This module contains middleware for logging, rate limiting, tenant context,
security headers, and request/response processing.
"""

import time
import uuid
import logging
from typing import Callable, Optional, Dict, Any
from contextvars import ContextVar

from fastapi import Request, Response, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.config.settings import get_settings
from app.config.database import cache_manager

settings = get_settings()
logger = logging.getLogger(__name__)

# Context variables for request tracking
request_id_contextvar: ContextVar[str] = ContextVar('request_id', default='')
tenant_id_contextvar: ContextVar[Optional[str]] = ContextVar('tenant_id', default=None)
user_id_contextvar: ContextVar[Optional[str]] = ContextVar('user_id', default=None)


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for request/response logging and tracking.
    """
    
    def __init__(self, app: ASGIApp, logger_name: str = "access"):
        super().__init__(app)
        self.logger = logging.getLogger(logger_name)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Generate unique request ID
        request_id = str(uuid.uuid4())
        request_id_contextvar.set(request_id)
        
        # DEBUG: Log dispatch start
        print(f"DEBUG: Middleware Dispatch Start: {request.method} {request.url}", flush=True)
        
        # Start timing
        start_time = time.time()
        
        # Log request start - wrap ALL header access in try-catch to prevent crashes
        client_ip = "unknown"
        user_agent = ""
        log_headers = {}
        
        try:
            # Extract request information (can crash on malformed headers)
            client_ip = self._get_client_ip(request)
            user_agent = request.headers.get("user-agent", "")
            
            # Prepare headers for logging (truncate sensitive/large headers)
            if settings.DEBUG:
                for k, v in request.headers.items():
                    if k.lower() in ["authorization", "cookie"] and len(v) > 100:
                        log_headers[k] = v[:100] + "..."
                    else:
                        log_headers[k] = v

            # Log request start
            self.logger.info(
                "Request started",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "url": str(request.url),
                    "client_ip": client_ip,
                    "user_agent": user_agent,
                    "headers": log_headers
                }
            )
        except Exception as e:
            # Fallback logging if something goes wrong, ensuring request doesn't fail
            print(f"Error logging request start: {e}")
        
        try:
            # Process request
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = str(process_time)
            
            # Log successful response
            self.logger.info(
                "Request completed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "url": str(request.url),
                    "status_code": response.status_code,
                    "process_time": process_time,
                    "client_ip": client_ip
                }
            )
            
            return response
            
        except Exception as e:
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log error
            print(f"DEBUG: Middleware Exception Caught: {str(e)}", flush=True)
            import traceback
            traceback.print_exc()
            
            self.logger.error(
                "Request failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "url": str(request.url),
                    "error": str(e),
                    "process_time": process_time,
                    "client_ip": client_ip
                },
                exc_info=True
            )
            
            # Return error response with CORS headers to prevent browser blocking
            origin = request.headers.get("origin", "")
            cors_headers = {"X-Request-ID": request_id}
            
            # Add CORS headers if origin is allowed
            # Add CORS headers if origin is allowed
            if origin and (origin in settings.CORS_ORIGINS or "*" in settings.CORS_ORIGINS):
                cors_headers["Access-Control-Allow-Origin"] = origin
                cors_headers["Access-Control-Allow-Credentials"] = "true"
            
            return JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "type": "internal_server_error",
                        "message": "An unexpected error occurred",
                        "request_id": request_id,
                        "timestamp": time.time()
                    }
                },
                headers=cors_headers
            )
    
    def _get_client_ip(self, request: Request) -> str:
        """
        Get client IP address considering proxy headers.
        
        Args:
            request: FastAPI request object
            
        Returns:
            str: Client IP address
        """
        # Check for X-Forwarded-For header (ALB/proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        # Check for X-Real-IP header
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct client IP
        return request.client.host if request.client else "unknown"


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware for multi-tenant context management.
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Extract tenant information from various sources
        tenant_id = await self._extract_tenant_id(request)
        
        # Set tenant context
        tenant_id_contextvar.set(tenant_id)
        
        # Add tenant info to request state
        request.state.tenant_id = tenant_id
        
        try:
            response = await call_next(request)
            
            # Add tenant info to response headers (if present)
            if tenant_id:
                response.headers["X-Tenant-ID"] = tenant_id
            
            return response
            
        except Exception:
            # Clear tenant context on error
            tenant_id_contextvar.set(None)
            raise
    
    async def _extract_tenant_id(self, request: Request) -> Optional[str]:
        """
        Extract tenant ID from request.
        
        Args:
            request: FastAPI request object
            
        Returns:
            Optional[str]: Tenant ID if found
        """
        # Try to get from subdomain
        host = request.headers.get("host", "")
        if "." in host:
            subdomain = host.split(".")[0]
            if subdomain and subdomain not in ["www", "api", "app"]:
                return subdomain
        
        # Try to get from custom header
        tenant_header = request.headers.get("X-Tenant-ID")
        if tenant_header:
            return tenant_header
        
        # Try to get from query parameter
        tenant_query = request.query_params.get("tenant")
        if tenant_query:
            return tenant_query
        
        # Try to get from JWT token (if present)
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            try:
                token = auth_header.split(" ")[1]
                # You could decode token here to get tenant info
                # For now, we'll let the auth system handle this
                pass
            except Exception:
                pass
        
        return None


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware for API rate limiting.
    """
    
    def __init__(self, app: ASGIApp, requests_per_minute: int = None):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute or settings.RATE_LIMIT_REQUESTS
        self.window_size = settings.RATE_LIMIT_WINDOW  # seconds
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)
        
        # Get client identifier
        client_id = self._get_client_identifier(request)
        
        # Check rate limit
        is_allowed, retry_after = await self._check_rate_limit(client_id)
        
        if not is_allowed:
            # Add CORS headers to rate limit response
            origin = request.headers.get("origin", "")
            allowed_origins = ["http://localhost:3000", "http://localhost:3001", "http://localhost:5173"]
            
            response_headers = {
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(self.requests_per_minute),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(time.time() + retry_after))
            }
            
            # Add CORS headers if origin is allowed
            if origin and (origin in settings.CORS_ORIGINS or "*" in settings.CORS_ORIGINS):
                response_headers["Access-Control-Allow-Origin"] = origin
                response_headers["Access-Control-Allow-Credentials"] = "true"
            
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "type": "rate_limit_exceeded",
                        "message": "Too many requests",
                        "retry_after": retry_after
                    }
                },
                headers=response_headers
            )
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers to successful responses
        remaining = await self._get_remaining_requests(client_id)
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        
        return response
    
    def _get_client_identifier(self, request: Request) -> str:
        """
        Get unique client identifier for rate limiting.
        
        Args:
            request: FastAPI request object
            
        Returns:
            str: Client identifier
        """
        # Try to get authenticated user ID first
        auth_header = request.headers.get("authorization")
        if auth_header:
            try:
                # This would typically extract user ID from token
                # For now, use a simple approach
                return f"user:{auth_header[:20]}"  # Simple hash of auth header
            except Exception:
                pass
        
        # Fallback to IP address
        client_ip = request.headers.get("X-Forwarded-For", request.client.host)
        if "," in client_ip:
            client_ip = client_ip.split(",")[0].strip()
        
        return f"ip:{client_ip}"
    
    async def _check_rate_limit(self, client_id: str) -> tuple[bool, int]:
        """
        Check if client has exceeded rate limit.
        
        Args:
            client_id: Client identifier
            
        Returns:
            tuple[bool, int]: (is_allowed, retry_after_seconds)
        """
        try:
            current_time = int(time.time())
            window_start = current_time - self.window_size
            
            # Redis key for rate limiting
            key = f"rate_limit:{client_id}"
            
            # Get current request count
            current_count = await cache_manager.get(key)
            current_count = int(current_count) if current_count else 0
            
            if current_count >= self.requests_per_minute:
                # Rate limit exceeded
                return False, self.window_size
            
            # Increment counter
            await cache_manager.increment(key)
            
            # Set expiration if this is the first request in the window
            if current_count == 0:
                await cache_manager.set(key, "1", expire=self.window_size)
            
            return True, 0
            
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            # Allow request if rate limiting fails
            return True, 0
    
    async def _get_remaining_requests(self, client_id: str) -> int:
        """
        Get remaining requests for client.
        
        Args:
            client_id: Client identifier
            
        Returns:
            int: Remaining requests
        """
        try:
            key = f"rate_limit:{client_id}"
            current_count = await cache_manager.get(key)
            current_count = int(current_count) if current_count else 0
            return max(0, self.requests_per_minute - current_count)
        except Exception:
            return self.requests_per_minute


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware for adding security headers to responses.
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        
        # Add security headers
        security_headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Content-Security-Policy": self._get_csp_header(),
            "Permissions-Policy": self._get_permissions_policy(),
            "Strict-Transport-Security": "max-age=31536000; includeSubDomains" if not settings.DEBUG else "",
        }
        
        for header, value in security_headers.items():
            if value:  # Only add non-empty headers
                response.headers[header] = value
        
        return response
    
    def _get_csp_header(self) -> str:
        """
        Get Content Security Policy header value.
        
        Returns:
            str: CSP header value
        """
        if settings.DEBUG:
            # More permissive CSP for development
            return (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https:; "
                "font-src 'self' https:; "
                "connect-src 'self' https:; "
                "media-src 'self'; "
                "object-src 'none'; "
                "frame-ancestors 'none';"
            )
        else:
            # Strict CSP for production
            return (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self'; "
                "img-src 'self' data: https:; "
                "font-src 'self'; "
                "connect-src 'self' https:; "
                "media-src 'self'; "
                "object-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self';"
            )
    
    def _get_permissions_policy(self) -> str:
        """
        Get Permissions Policy header value.
        
        Returns:
            str: Permissions policy header value
        """
        return (
            "camera=(), "
            "microphone=(), "
            "geolocation=(), "
            "interest-cohort=(), "
            "payment=(), "
            "usb=(), "
            "magnetometer=(), "
            "gyroscope=(), "
            "accelerometer=()"
        )


class CORSPreflightMiddleware(BaseHTTPMiddleware):
    """
    Enhanced CORS middleware for handling preflight requests.
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Handle preflight requests
        if request.method == "OPTIONS":
            return await self._handle_preflight(request)
        
        # Process normal request
        response = await call_next(request)
        
        # Add CORS headers to response
        origin = request.headers.get("origin")
        if origin and self._is_allowed_origin(origin):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Expose-Headers"] = (
                "X-Total-Count, X-Page-Count, X-Request-ID, X-Process-Time"
            )
        
        return response
    
    async def _handle_preflight(self, request: Request) -> Response:
        """
        Handle CORS preflight requests.
        
        Args:
            request: FastAPI request object
            
        Returns:
            Response: Preflight response
        """
        origin = request.headers.get("origin")
        
        if not origin or not self._is_allowed_origin(origin):
            return Response(status_code=403)
        
        # Get requested method and headers
        requested_method = request.headers.get("access-control-request-method")
        requested_headers = request.headers.get("access-control-request-headers", "")
        
        headers = {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, PATCH, OPTIONS",
            "Access-Control-Allow-Headers": (
                "Accept, Accept-Language, Content-Language, Content-Type, "
                "Authorization, X-Requested-With, X-Tenant-ID"
            ),
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Max-Age": "86400",  # 24 hours
        }
        
        # Add requested headers if they're safe
        if requested_headers:
            safe_headers = [
                h.strip() for h in requested_headers.split(",")
                if h.strip().lower() not in ["cookie", "set-cookie"]
            ]
            if safe_headers:
                headers["Access-Control-Allow-Headers"] += f", {', '.join(safe_headers)}"
        
        return Response(status_code=200, headers=headers)
    
    def _is_allowed_origin(self, origin: str) -> bool:
        """
        Check if origin is allowed.
        
        Args:
            origin: Request origin
            
        Returns:
            bool: True if allowed
        """
        if "*" in settings.CORS_ORIGINS:
            return True
        
        return origin in settings.CORS_ORIGINS


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """
    Middleware for request validation and sanitization.
    """
    
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10MB
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Validate content length
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.MAX_CONTENT_LENGTH:
            return JSONResponse(
                status_code=413,
                content={
                    "error": {
                        "type": "payload_too_large",
                        "message": f"Request payload too large. Maximum size is {self.MAX_CONTENT_LENGTH} bytes"
                    }
                }
            )
        
        # Validate content type for POST/PUT requests
        if request.method in ["POST", "PUT", "PATCH"]:
            content_type = request.headers.get("content-type", "")
            if not self._is_valid_content_type(content_type):
                return JSONResponse(
                    status_code=415,
                    content={
                        "error": {
                            "type": "unsupported_media_type",
                            "message": "Unsupported media type"
                        }
                    }
                )
        
        # Process request
        response = await call_next(request)
        return response
    
    def _is_valid_content_type(self, content_type: str) -> bool:
        """
        Check if content type is valid.
        
        Args:
            content_type: Content type header value
            
        Returns:
            bool: True if valid
        """
        allowed_types = [
            "application/json",
            "application/x-www-form-urlencoded",
            "multipart/form-data",
            "text/plain",
            "application/octet-stream"
        ]
        
        # Extract main content type (ignore parameters like charset)
        main_type = content_type.split(";")[0].strip().lower()
        return main_type in allowed_types


class HealthCheckMiddleware(BaseHTTPMiddleware):
    """
    Middleware for health check optimization.
    """
    
    HEALTH_PATHS = {"/health", "/ready", "/metrics"}
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Fast path for health checks
        if request.url.path in self.HEALTH_PATHS:
            # Skip expensive middleware for health checks
            request.state.is_health_check = True
        
        return await call_next(request)


# Utility functions for middleware
def get_request_id() -> str:
    """
    Get current request ID from context.
    
    Returns:
        str: Request ID
    """
    return request_id_contextvar.get()


def get_tenant_id() -> Optional[str]:
    """
    Get current tenant ID from context.
    
    Returns:
        Optional[str]: Tenant ID
    """
    return tenant_id_contextvar.get()


def get_user_id() -> Optional[str]:
    """
    Get current user ID from context.
    
    Returns:
        Optional[str]: User ID
    """
    return user_id_contextvar.get()


def set_user_context(user_id: str) -> None:
    """
    Set user context.
    
    Args:
        user_id: User ID to set in context
    """
    user_id_contextvar.set(user_id)


# Request context manager
class RequestContext:
    """
    Context manager for request-scoped data.
    """
    
    def __init__(self):
        self.data: Dict[str, Any] = {}
    
    def set(self, key: str, value: Any) -> None:
        """Set context value."""
        self.data[key] = value
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get context value."""
        return self.data.get(key, default)
    
    def clear(self) -> None:
        """Clear all context data."""
        self.data.clear()


# Global request context
request_context = RequestContext()