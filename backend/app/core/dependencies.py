"""FastAPI dependencies for dependency injection and request processing."""

import logging
from typing import Optional, Dict, Any, Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import settings
from app.core.auth import get_current_user, get_current_active_user
from app.core.exceptions import AuthenticationException, AuthorizationException
from app.models.user import User
from app.models.organization import Organization
from app.services.auth import AuthService

logger = logging.getLogger(__name__)
security = HTTPBearer()

# Organization context dependencies
async def get_organization_context(
    organization_id: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Optional[Organization]:
    """
    Get organization context from request or user's default organization.
    """
    try:
        if not organization_id:
            # Get user's first organization as default
            auth_service = AuthService(db)
            user_orgs = auth_service.get_user_organizations(str(current_user.id))
            if user_orgs:
                organization_id = user_orgs[0]["id"]
        
        if organization_id:
            organization = db.query(Organization).filter(
                Organization.id == organization_id,
                Organization.is_deleted == False
            ).first()
            
            if organization:
                # Verify user has access to this organization
                auth_service = AuthService(db)
                user_orgs = auth_service.get_user_organizations(str(current_user.id))
                org_ids = [org["id"] for org in user_orgs]
                
                if organization_id in org_ids:
                    return organization
                else:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied to organization"
                    )
        
        return None
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting organization context: {e}")
        return None

# Permission-based dependencies
def require_organization_permission(permission: str) -> Callable:
    """
    Dependency factory for organization-level permissions.
    """
    async def check_organization_permission(
        organization_id: str,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ) -> bool:
        try:
            auth_service = AuthService(db)
            
            # Check if user has permission in organization
            has_permission = auth_service.check_user_permission(
                user_id=str(current_user.id),
                organization_id=organization_id,
                required_permission=permission
            )
            
            if not has_permission:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permission denied: {permission}"
                )
            
            return True
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error checking organization permission: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Permission check failed"
            )
    
    return check_organization_permission

def require_role(required_roles: list) -> Callable:
    """
    Dependency factory for role-based access control.
    """
    async def check_user_role(
        organization_id: str,
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db)
    ) -> bool:
        try:
            auth_service = AuthService(db)
            user_orgs = auth_service.get_user_organizations(str(current_user.id))
            
            # Find user's role in the organization
            user_role = None
            for org in user_orgs:
                if org["id"] == organization_id:
                    user_role = org["role"]
                    break
            
            if not user_role or user_role not in required_roles:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Required role: {required_roles}. Current role: {user_role}"
                )
            
            return True
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error checking user role: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Role check failed"
            )
    
    return check_user_role

# Rate limiting dependency
class RateLimiter:
    """Rate limiting dependency."""
    
    def __init__(self, calls: int, period: int):
        self.calls = calls
        self.period = period
    
    async def __call__(
        self,
        request: Request,
        current_user: User = Depends(get_current_user),
    ) -> bool:
        """
        Check rate limit for user.
        TODO: Implement with Redis for production use.
        """
        # For now, just return True
        # In production, implement with Redis:
        # - Use user ID as key
        # - Track number of calls in time window
        # - Return 429 Too Many Requests if limit exceeded
        return True

# Pagination dependencies
class PaginationParams:
    """Pagination parameters dependency."""
    
    def __init__(
        self,
        skip: int = 0,
        limit: int = 100,
        max_limit: int = 1000
    ):
        if skip < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Skip must be non-negative"
            )
        
        if limit < 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Limit must be positive"
            )
        
        if limit > max_limit:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Limit cannot exceed {max_limit}"
            )
        
        self.skip = skip
        self.limit = limit

def get_pagination_params(
    skip: int = 0,
    limit: int = 100
) -> PaginationParams:
    """Get pagination parameters with validation."""
    return PaginationParams(skip=skip, limit=limit)

# Search and filtering dependencies
class SearchParams:
    """Search parameters dependency."""
    
    def __init__(
        self,
        search: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_order: str = "asc"
    ):
        if search and len(search) < 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Search query must be at least 1 character"
            )
        
        if search and len(search) > 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Search query cannot exceed 100 characters"
            )
        
        if sort_order not in ["asc", "desc"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Sort order must be 'asc' or 'desc'"
            )
        
        self.search = search
        self.sort_by = sort_by
        self.sort_order = sort_order

def get_search_params(
    search: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_order: str = "asc"
) -> SearchParams:
    """Get search parameters with validation."""
    return SearchParams(search=search, sort_by=sort_by, sort_order=sort_order)

# Tenant isolation dependency
async def get_tenant_context(
    current_user: User = Depends(get_current_active_user),
    organization_id: Optional[str] = None,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get tenant context for multi-tenant operations.
    """
    try:
        auth_service = AuthService(db)
        
        # Get user's organizations
        user_orgs = auth_service.get_user_organizations(str(current_user.id))
        
        # If specific organization requested, validate access
        if organization_id:
            org_ids = [org["id"] for org in user_orgs]
            if organization_id not in org_ids:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to organization"
                )
            
            # Get specific organization details
            current_org = next(
                (org for org in user_orgs if org["id"] == organization_id),
                None
            )
        else:
            # Use first organization as default
            current_org = user_orgs[0] if user_orgs else None
        
        return {
            "user_id": str(current_user.id),
            "user_organizations": user_orgs,
            "current_organization": current_org,
            "is_superuser": current_user.is_superuser
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting tenant context: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get tenant context"
        )

# File upload dependencies
class FileUploadParams:
    """File upload parameters and validation."""
    
    def __init__(
        self,
        max_size_mb: int = 10,
        allowed_extensions: Optional[list] = None
    ):
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.allowed_extensions = allowed_extensions or []

def get_image_upload_params() -> FileUploadParams:
    """Parameters for image file uploads."""
    return FileUploadParams(
        max_size_mb=5,
        allowed_extensions=['.jpg', '.jpeg', '.png', '.gif', '.webp']
    )

def get_document_upload_params() -> FileUploadParams:
    """Parameters for document file uploads."""
    return FileUploadParams(
        max_size_mb=10,
        allowed_extensions=['.pdf', '.doc', '.docx', '.csv', '.xlsx', '.xls']
    )

# API versioning dependencies
class APIVersion:
    """API version context."""
    
    def __init__(self, version: str = "v1"):
        self.version = version

async def get_api_version(request: Request) -> APIVersion:
    """Get API version from request."""
    # Extract version from URL path
    path_parts = request.url.path.split('/')
    version = "v1"  # default
    
    for part in path_parts:
        if part.startswith('v') and part[1:].isdigit():
            version = part
            break
    
    return APIVersion(version=version)

# Background task dependencies
class BackgroundTaskContext:
    """Context for background tasks."""
    
    def __init__(
        self,
        task_id: Optional[str] = None,
        user_id: Optional[str] = None,
        organization_id: Optional[str] = None
    ):
        self.task_id = task_id
        self.user_id = user_id
        self.organization_id = organization_id

async def get_background_task_context(
    current_user: User = Depends(get_current_active_user),
    organization_context: Optional[Organization] = Depends(get_organization_context)
) -> BackgroundTaskContext:
    """Get context for background tasks."""
    return BackgroundTaskContext(
        user_id=str(current_user.id),
        organization_id=str(organization_context.id) if organization_context else None
    )

# WebSocket dependencies
async def get_websocket_user(
    token: str,
    db: Session = Depends(get_db)
) -> Optional[User]:
    """
    Get user from WebSocket token.
    Used for WebSocket authentication.
    """
    try:
        auth_service = AuthService(db)
        payload = auth_service.verify_token(token)
        
        user_id = payload.get("user_id")
        if not user_id:
            return None
        
        user = db.query(User).filter(
            User.id == user_id,
            User.is_active == True,
            User.is_deleted == False
        ).first()
        
        return user
        
    except Exception as e:
        logger.error(f"WebSocket authentication failed: {e}")
        return None

# Request logging dependency
async def log_request(request: Request):
    """Log incoming requests for monitoring."""
    try:
        # Log basic request information
        logger.info(
            f"Request: {request.method} {request.url.path}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "query_params": str(request.query_params),
                "client_host": request.client.host if request.client else None,
                "user_agent": request.headers.get("user-agent")
            }
        )
    except Exception as e:
        logger.error(f"Request logging failed: {e}")

# Health check dependencies
async def get_health_check_context(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Get context for health checks."""
    return {
        "database_session": db,
        "timestamp": datetime.utcnow(),
        "service_name": "event-management-saas"
    }

# Common query filters
class DateRangeFilter:
    """Date range filtering dependency."""
    
    def __init__(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ):
        if start_date and end_date and start_date > end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Start date must be before end date"
            )
        
        self.start_date = start_date
        self.end_date = end_date

def get_date_range_filter(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None
) -> DateRangeFilter:
    """Get date range filter with validation."""
    return DateRangeFilter(start_date=start_date, end_date=end_date)