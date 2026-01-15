"""
Authentication and authorization module.

This module handles JWT token validation, AWS Cognito integration,
and user authentication for the Event Management SaaS platform.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from urllib.request import urlopen
from functools import lru_cache

import jwt
from jwt import PyJWKClient
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
import boto3
from botocore.exceptions import ClientError

from app.config.settings import get_settings
from app.core.exceptions import AuthenticationException, AuthorizationException

settings = get_settings()
logger = logging.getLogger(__name__)

# Security scheme for FastAPI docs
security = HTTPBearer()

# JWT Configuration
ALGORITHM = "RS256"  # Cognito uses RS256
JWT_OPTIONS = {
    "verify_signature": True,
    "verify_exp": True,
    "verify_nbf": True,
    "verify_iss": True,
    "verify_aud": True,
    "require_exp": True,
    "require_iss": True,
    "require_nbf": False,
    "require_aud": False
}


class TokenPayload(BaseModel):
    """JWT token payload model."""
    sub: str = Field(..., description="User ID")
    email: Optional[str] = Field(None, description="User email")
    email_verified: bool = Field(default=False, description="Email verification status")
    iss: str = Field(..., description="Token issuer")
    aud: str = Field(..., description="Token audience")
    exp: int = Field(..., description="Expiration timestamp")
    iat: int = Field(..., description="Issued at timestamp")
    token_use: str = Field(..., description="Token use type (access/id)")
    
    # Cognito custom attributes
    custom_tenant_id: Optional[str] = Field(None, alias="custom:tenant_id")
    custom_user_role: Optional[str] = Field(None, alias="custom:user_role")
    custom_organization_name: Optional[str] = Field(None, alias="custom:organization_name")
    custom_subscription_tier: Optional[str] = Field(None, alias="custom:subscription_tier")
    
    # Standard attributes
    given_name: Optional[str] = Field(None, description="First name")
    family_name: Optional[str] = Field(None, description="Last name")
    phone_number: Optional[str] = Field(None, description="Phone number")


class CurrentUser(BaseModel):
    """Current authenticated user model."""
    id: str = Field(..., description="User ID from Cognito sub")
    email: Optional[str] = Field(None, description="User email")
    email_verified: bool = Field(default=False, description="Email verification status")
    first_name: Optional[str] = Field(None, description="First name")
    last_name: Optional[str] = Field(None, description="Last name")
    phone_number: Optional[str] = Field(None, description="Phone number")
    
    # Tenant information
    tenant_id: Optional[str] = Field(None, description="Organization/tenant ID")
    organization_name: Optional[str] = Field(None, description="Organization name")
    user_role: str = Field(default="user", description="User role in organization")
    subscription_tier: Optional[str] = Field(None, description="Subscription tier")
    
    # Authorization
    permissions: List[str] = Field(default_factory=list, description="User permissions")
    is_admin: bool = Field(default=False, description="Is organization admin")
    is_super_admin: bool = Field(default=False, description="Is platform super admin")
    
    @property
    def full_name(self) -> str:
        """Get user's full name."""
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name or self.last_name or self.email.split("@")[0]


class CognitoJWTValidator:
    """AWS Cognito JWT token validator."""
    
    def __init__(self):
        self.user_pool_id = settings.COGNITO_USER_POOL_ID
        self.app_client_id = settings.COGNITO_APP_CLIENT_ID
        self.region = settings.COGNITO_REGION
        
        if not all([self.user_pool_id, self.app_client_id, self.region]):
            logger.warning("Cognito configuration incomplete - some auth features may not work")
            return
        
        # Cognito issuer URL
        self.issuer = f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}"
        
        # JWKS URL for Cognito
        self.jwks_url = f"{self.issuer}/.well-known/jwks.json"
        
        # Initialize JWKS client
        self.jwks_client = PyJWKClient(self.jwks_url)
        
        logger.info(f"Cognito JWT validator initialized for pool {self.user_pool_id}")
    
    @lru_cache(maxsize=100)
    def get_signing_key(self, token: str) -> str:
        """
        Get the signing key for JWT verification.
        
        Args:
            token: JWT token
            
        Returns:
            str: Signing key
        """
        try:
            signing_key = self.jwks_client.get_signing_key_from_jwt(token)
            return signing_key.key
        except Exception as e:
            logger.error(f"Failed to get signing key: {e}")
            raise AuthenticationException("Invalid token signature")
    
    def validate_token(self, token: str, token_type: str = "access") -> TokenPayload:
        """
        Validate JWT token from Cognito.
        
        Args:
            token: JWT token string
            token_type: Type of token (access or id)
            
        Returns:
            TokenPayload: Validated token payload
            
        Raises:
            AuthenticationException: If token is invalid
        """
        try:
            # Get signing key
            signing_key = self.get_signing_key(token)
            
            # Decode and verify token
            payload = jwt.decode(
                token,
                signing_key,
                algorithms=[ALGORITHM],
                options=JWT_OPTIONS,
                issuer=self.issuer,
                audience=self.app_client_id
            )
            
            # Validate token use
            if payload.get("token_use") != token_type:
                raise AuthenticationException(f"Invalid token type. Expected {token_type}")
            
            # Create token payload model
            try:
                token_payload = TokenPayload(**payload)
            except Exception as e:
                logger.error(f"Token payload validation failed: {e}")
                raise AuthenticationException("Invalid token structure")
            
            logger.debug(f"Token validated successfully for user {token_payload.sub}")
            return token_payload
            
        except jwt.ExpiredSignatureError:
            raise AuthenticationException("Token has expired")
        except jwt.InvalidTokenError as e:
            logger.error(f"Invalid token: {e}")
            raise AuthenticationException("Invalid token")
        except AuthenticationException:
            raise
        except Exception as e:
            logger.error(f"Token validation error: {e}")
            raise AuthenticationException("Authentication failed")


class AuthManager:
    """Authentication and authorization manager."""
    
    def __init__(self):
        self.jwt_validator = CognitoJWTValidator()
        self.cognito_client = self._create_cognito_client()
    
    def _create_cognito_client(self):
        """Create Cognito Identity Provider client."""
        try:
            return boto3.client("cognito-idp", region_name=settings.COGNITO_REGION)
        except Exception as e:
            logger.error(f"Failed to create Cognito client: {e}")
            return None
    
    def authenticate_token(self, token: str) -> CurrentUser:
        """
        Authenticate user from JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            CurrentUser: Authenticated user information
            
        Raises:
            AuthenticationException: If authentication fails
        """
        # Validate token
        token_payload = self.jwt_validator.validate_token(token, "id")
        
        # Create current user from token payload
        current_user = CurrentUser(
            id=token_payload.sub,
            email=token_payload.email,
            email_verified=token_payload.email_verified,
            first_name=token_payload.given_name,
            last_name=token_payload.family_name,
            phone_number=token_payload.phone_number,
            tenant_id=token_payload.custom_tenant_id,
            organization_name=token_payload.custom_organization_name,
            user_role=token_payload.custom_user_role or "user",
            subscription_tier=token_payload.custom_subscription_tier
        )
        
        # Set authorization flags
        current_user.is_admin = current_user.user_role in ["admin", "owner"]
        current_user.is_super_admin = current_user.user_role == "super_admin"
        
        # Load user permissions
        current_user.permissions = self._get_user_permissions(current_user)
        
        return current_user
    
    def _get_user_permissions(self, user: CurrentUser) -> List[str]:
        """
        Get user permissions based on role and tenant.
        
        Args:
            user: Current user
            
        Returns:
            List[str]: List of permissions
        """
        permissions = []
        
        # Base permissions for all authenticated users
        permissions.extend([
            # Profile
            "read:profile", "update:profile",
            
            # Events (colon naming)
            "events:read", "read:events",
            
            # Attendees (mixed naming)
            "read:attendance", "attendee.read", "attendee.stats.read", "attendees:read",
            
            # Legacy/Other
            "scan:tickets", "tickets:scan"
        ])
        
        # Role-based permissions
        if user.user_role in ["admin", "owner", "super_admin"]:
            permissions.extend([
                # Events
                "create:events", "update:events", "delete:events",
                "events:create", "events:update", "events:delete",
                
                # Attendees
                "manage:attendees",
                "attendee.create", "attendee.update", "attendee.delete", 
                "attendee.bulk_create", "attendee.import", 
                "attendee.approve", "attendee.reject", "attendee.waitlist",
                "attendee.export", "attendee.communicate",
                "attendees:create", "attendees:update", "attendees:delete",
                
                # Reports
                "view:reports", "view:system_metrics",
                "reports:read", "reports:create", "reports:delete", "reports:share", "reports:schedule",
                
                # Tickets
                "manage:tickets", "tickets:create", "tickets:update", "tickets:delete",
                
                # Users/Org
                "manage:users", "manage:organizations", "manage:system_settings",
                "organization.update", "organization.delete",
                "organization.users.read", "organization.users.create", 
                "organization.users.update", "organization.users.delete",
                "organization.users.invite", 
                "organization.stats.read", "organization.settings.read", "organization.settings.update"
            ])
        
        if user.user_role == "manager":
            permissions.extend([
                # Events
                "create:events", "update:events",
                "events:create", "events:update",
                
                # Attendees
                "manage:attendees",
                "attendee.create", "attendee.update", "attendee.delete",
                "attendee.approve", "attendee.reject", "attendee.waitlist",
                "attendees:create", "attendees:update", "attendees:delete",
                
                # Reports
                "view:reports",
                "reports:read", "reports:create", "reports:share",
                
                # Tickets
                "manage:tickets"
            ])
        
        if user.user_role == "staff":
            permissions.extend([
                "manage:attendees",
                "attendee.read", "attendee.check_in", 
                "scan:tickets", "tickets:scan"
            ])
        
        return list(set(permissions))  # Remove duplicates
    
    def get_user_info_from_cognito(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user information from Cognito.
        
        Args:
            user_id: User ID (sub from token)
            
        Returns:
            Optional[Dict[str, Any]]: User information or None
        """
        if not self.cognito_client:
            return None
        
        try:
            response = self.cognito_client.admin_get_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user_id
            )
            return response
        except ClientError as e:
            logger.error(f"Failed to get user info from Cognito: {e}")
            return None
    
    def update_user_attributes(self, user_id: str, attributes: Dict[str, str]) -> bool:
        """
        Update user attributes in Cognito.
        
        Args:
            user_id: User ID
            attributes: Attributes to update
            
        Returns:
            bool: True if successful
        """
        if not self.cognito_client:
            return False
        
        try:
            # Convert attributes to Cognito format
            cognito_attributes = [
                {"Name": key, "Value": value}
                for key, value in attributes.items()
            ]
            
            self.cognito_client.admin_update_user_attributes(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user_id,
                UserAttributes=cognito_attributes
            )
            
            logger.info(f"Updated attributes for user {user_id}")
            return True
            
        except ClientError as e:
            logger.error(f"Failed to update user attributes: {e}")
            return False


# Global auth manager instance
auth_manager = AuthManager()


# Authentication Dependencies



def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> CurrentUser:
    """
    FastAPI dependency to get current authenticated user.
    
    Args:
        credentials: HTTP authorization credentials
        
    Returns:
        CurrentUser: Current authenticated user
        
    Raises:
        HTTPException: If authentication fails
    """
    try:
        token = credentials.credentials
        current_user = auth_manager.authenticate_token(token)
        return current_user
    except AuthenticationException as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
def get_current_active_user(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """
    FastAPI dependency to get the current active user.
    Ensures the user is active (not disabled or deactivated).
    """
    # If you have a field like `is_active` in CurrentUser, check it here.
    # For now, assume all users returned by get_current_user are active.
    return current_user

def get_current_admin_user(
    current_user: CurrentUser = Depends(get_current_user)
) -> CurrentUser:
    """
    FastAPI dependency to get current admin user.
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        CurrentUser: Current admin user
        
    Raises:
        HTTPException: If user is not admin
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user


def get_current_super_admin_user(
    current_user: CurrentUser = Depends(get_current_user)
) -> CurrentUser:
    """
    FastAPI dependency to get current super admin user.
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        CurrentUser: Current super admin user
        
    Raises:
        HTTPException: If user is not super admin
    """
    if not current_user.is_super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin access required"
        )
    return current_user


    return current_user


class PermissionChecker:
    """
    FastAPI dependency for permission-based authorization.
    Replaces incorrect usage of require_permissions decorator in Depends().
    """
    def __init__(self, required_permissions: List[str]):
        self.required_permissions = required_permissions

    def __call__(self, current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        print(f"DEBUG: PermissionChecker called for {self.required_permissions} with user {current_user.id}", flush=True)
        missing_permissions = set(self.required_permissions) - set(current_user.permissions)
        if missing_permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permissions: {list(missing_permissions)}"
            )
        print(f"DEBUG: PermissionChecker success for user {current_user.id}", flush=True)
        return current_user


def require_permissions(required_permissions: List[str]):
    """
    Decorator factory for permission-based authorization.
    
    Args:
        required_permissions: List of required permissions
        
    Returns:
        Decorator function
    """
    def decorator(func):
        """
        Decorator that wraps the endpoint function to check permissions.
        """
        def wrapper(*args, **kwargs):
            # Extract current_user from kwargs (it should be injected by FastAPI)
            current_user = kwargs.get('current_user')
            
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )
            
            # Check permissions
            missing_permissions = set(required_permissions) - set(current_user.permissions)
            
            if missing_permissions:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permissions: {list(missing_permissions)}"
                )
            
            # Call the original function
            return func(*args, **kwargs)
        
        return wrapper
    return decorator


def require_tenant_access(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """
    FastAPI dependency to ensure user has tenant access.
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        CurrentUser: Current user with tenant access
        
    Raises:
        HTTPException: If user has no tenant access
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    return current_user


# Utility Functions
def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """
    Create JWT access token (for testing or local auth).
    
    Args:
        data: Token payload data
        expires_delta: Token expiration time
        
    Returns:
        str: JWT token
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    
    return encoded_jwt


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against hash.
    
    Args:
        plain_password: Plain text password
        hashed_password: Hashed password
        
    Returns:
        bool: True if password matches
    """
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    Hash password.
    
    Args:
        password: Plain text password
        
    Returns:
        str: Hashed password
    """
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    return pwd_context.hash(password)