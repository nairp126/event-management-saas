"""Authentication endpoints for JWT and Cognito integration."""

import logging
from datetime import timedelta
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status, Body
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import settings
from app.core.auth import get_current_user, get_current_active_user
from app.core.exceptions import AuthenticationException, ValidationException
from app.models.user import User
from app.schemas.user import (
    UserLogin,
    TokenResponse,
    RefreshTokenRequest,
    UserCreate,
    UserResponse,
    PasswordReset,
    PasswordResetConfirm,
    ChangePassword
)
from app.services.auth import AuthService
from app.services.user import UserService
from app.services.email import EmailService
from app.utils.encryption import token_encryption

logger = logging.getLogger(__name__)
security = HTTPBearer()

router = APIRouter()

@router.post("/login", response_model=TokenResponse)
def login(
    user_credentials: UserLogin,
    db: Session = Depends(get_db)
) -> TokenResponse:
    """
    Authenticate user and return JWT tokens.
    """
    try:
        auth_service = AuthService(db)
        
        # Authenticate user
        user = auth_service.authenticate_user(
            email=user_credentials.email,
            password=user_credentials.password
        )
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # Check if user is active
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Account is disabled",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        # Create tokens
        tokens = auth_service.create_user_tokens(
            user=user,
            organization_id=user_credentials.organization_id
        )
        
        logger.info(f"User {user.email} logged in successfully")
        return tokens
        
    except AuthenticationException as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )

@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    refresh_request: RefreshTokenRequest,
    db: Session = Depends(get_db)
) -> TokenResponse:
    """
    Refresh access token using refresh token.
    """
    try:
        auth_service = AuthService(db)
        
        # Create new tokens from refresh token
        tokens = auth_service.refresh_access_token(refresh_request.refresh_token)
        
        logger.info("Token refreshed successfully")
        return tokens
        
    except AuthenticationException as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )
    except Exception as e:
        logger.error(f"Token refresh error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed"
        )

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    user_data: UserCreate,
    organization_id: str = Body(..., embed=True),
    db: Session = Depends(get_db)
) -> UserResponse:
    """
    Register new user account.
    """
    try:
        auth_service = AuthService(db)
        
        # Register user (with Cognito if configured)
        if settings.COGNITO_USER_POOL_ID:
            user = auth_service.register_user_with_cognito(user_data, organization_id)
        else:
            # Local registration fallback
            user_service = UserService(db)
            user = user_service.create_user(user_data, organization_id)
        
        # Send welcome email
        email_service = EmailService()
        email_service.send_welcome_email(
            user_email=user.email,
            user_name=f"{user.first_name} {user.last_name}",
            organization_name="Your Organization"  # TODO: Get actual org name
        )
        
        logger.info(f"User {user.email} registered successfully")
        
        return UserResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            is_active=user.is_active,
            is_superuser=user.is_superuser,
            created_at=user.created_at
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

@router.get("/me", response_model=UserResponse)
def get_current_user_info(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> UserResponse:
    """
    Get current user information from JWT token.
    """
    try:
        user_service = UserService(db)
        
        # Get fresh user data with organizations
        user_data = user_service.get_user_with_organizations(str(current_user.id))
        
        return UserResponse(
            id=current_user.id,
            email=current_user.email,
            first_name=current_user.first_name,
            last_name=current_user.last_name,
            is_active=current_user.is_active,
            is_superuser=current_user.is_superuser,
            created_at=current_user.created_at,
            organizations=user_data.get('organizations', [])
        )
        
    except Exception as e:
        logger.error(f"Error getting current user info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get user information"
        )

@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Logout user (invalidate tokens on client side).
    Note: JWT tokens are stateless, so we rely on client-side token removal.
    """
    try:
        # Log the logout event
        logger.info(f"User {current_user.email} logged out")
        
        # TODO: If using token blacklisting, add token to blacklist here
        
        return {"message": "Successfully logged out"}
        
    except Exception as e:
        logger.error(f"Logout error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout failed"
        )

@router.post("/password/reset-request")
def request_password_reset(
    request: PasswordReset,
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Request password reset email.
    For Cognito users, triggers Cognito forgot_password flow.
    For local users, generates a secure reset token.
    """
    try:
        user_service = UserService(db)
        email_service = EmailService()
        auth_service = AuthService(db)
        
        # Check if user exists
        user = user_service.get_user_by_email(request.email)
        
        if user and user.is_active:
            # Check if this is a Cognito user
            if user.cognito_user_id and auth_service.cognito_idp_client:
                # Use Cognito forgot password flow
                try:
                    auth_service.cognito_idp_client.forgot_password(
                        ClientId=settings.COGNITO_APP_CLIENT_ID,
                        Username=user.email
                    )
                    logger.info(f"Cognito password reset initiated for {request.email}")
                except Exception as cognito_error:
                    logger.error(f"Cognito forgot_password error: {cognito_error}")
                    # Fall through to standard response to prevent enumeration
            else:
                # Local user - generate signed reset token
                reset_token = token_encryption.create_secure_token(
                    data={"sub": str(user.id), "email": user.email, "type": "password_reset"},
                    ttl_seconds=3600  # 1 hour expiration
                )
                
                # Send password reset email
                email_service.send_password_reset(
                    user_email=user.email,
                    user_name=f"{user.first_name} {user.last_name}",
                    reset_token=reset_token
                )
                
                logger.info(f"Password reset requested for {request.email}")
        
        # Always return success to prevent user enumeration
        return {"message": "If the email exists, a password reset link has been sent"}
        
    except Exception as e:
        logger.error(f"Password reset request error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password reset request failed"
        )

@router.post("/password/reset-confirm")
def confirm_password_reset(
    request: PasswordResetConfirm,
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Confirm password reset with token/code.
    For Cognito users, uses confirm_forgot_password API.
    For local users, validates the secure token and updates password.
    """
    try:
        user_service = UserService(db)
        auth_service = AuthService(db)
        
        # Check if this is a Cognito confirmation code (6 digits)
        is_cognito_code = request.token.isdigit() and len(request.token) == 6
        
        if is_cognito_code and hasattr(request, 'email') and request.email:
            # Cognito confirmation flow
            if not auth_service.cognito_idp_client:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cognito not configured"
                )
            
            try:
                auth_service.cognito_idp_client.confirm_forgot_password(
                    ClientId=settings.COGNITO_APP_CLIENT_ID,
                    Username=request.email,
                    ConfirmationCode=request.token,
                    Password=request.new_password
                )
                logger.info(f"Cognito password reset completed for {request.email}")
                return {"message": "Password reset successfully"}
            except auth_service.cognito_idp_client.exceptions.CodeMismatchException:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired confirmation code"
                )
            except auth_service.cognito_idp_client.exceptions.ExpiredCodeException:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Confirmation code has expired"
                )
            except Exception as cognito_error:
                logger.error(f"Cognito confirm_forgot_password error: {cognito_error}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Password reset confirmation failed"
                )
        
        # Local user flow - validate secure token
        token_data, is_valid = token_encryption.validate_secure_token(request.token)
        
        if not is_valid or not token_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired reset token"
            )
        
        # Verify this is a password reset token
        if token_data.get("type") != "password_reset":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid token type"
            )
        
        user_id = token_data.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid token payload"
            )
        
        # Get user and update password
        user = user_service.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User not found"
            )
        
        # Verify user is active
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User account is disabled"
            )
        
        # Hash and set new password
        new_password_hash = auth_service.get_password_hash(request.new_password)
        user.password_hash = new_password_hash
        db.commit()
        
        logger.info(f"Password reset completed for user {user.email}")
        return {"message": "Password reset successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Password reset confirmation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password reset confirmation failed"
        )

@router.post("/password/change")
def change_password(
    request: ChangePassword,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Change user password (requires current password).
    """
    try:
        auth_service = AuthService(db)
        
        # Verify current password
        if not auth_service.verify_password(request.current_password, current_user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )
        
        # Update password
        new_password_hash = auth_service.get_password_hash(request.new_password)
        
        # Update user password in database
        current_user.password_hash = new_password_hash
        db.commit()
        
        logger.info(f"Password changed for user {current_user.email}")
        
        return {"message": "Password changed successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Password change error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password change failed"
        )

@router.get("/verify-token")
def verify_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Verify if current JWT token is valid.
    """
    try:
        return {
            "valid": True,
            "user_id": str(current_user.id),
            "email": current_user.email,
            "is_active": current_user.is_active
        }
        
    except Exception as e:
        logger.error(f"Token verification error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"}
        )

@router.get("/organizations")
def get_user_organizations(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get organizations that current user belongs to.
    """
    try:
        auth_service = AuthService(db)
        
        organizations = auth_service.get_user_organizations(str(current_user.id))
        
        return {
            "organizations": organizations,
            "total_count": len(organizations)
        }
        
    except Exception as e:
        logger.error(f"Error getting user organizations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get organizations"
        )

@router.post("/switch-organization")
def switch_organization(
    organization_id: str = Body(..., embed=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TokenResponse:
    """
    Switch to different organization context (generate new token).
    """
    try:
        auth_service = AuthService(db)
        
        # Verify user has access to organization
        user_orgs = auth_service.get_user_organizations(str(current_user.id))
        org_ids = [org["id"] for org in user_orgs]
        
        if organization_id not in org_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to organization"
            )
        
        # Create new tokens with organization context
        tokens = auth_service.create_user_tokens(
            user=current_user,
            organization_id=organization_id
        )
        
        logger.info(f"User {current_user.email} switched to organization {organization_id}")
        
        return tokens
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Organization switch error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to switch organization"
        )

@router.get("/permissions")
def get_user_permissions(
    organization_id: str = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get user permissions for specific organization.
    """
    try:
        auth_service = AuthService(db)
        
        if not organization_id:
            # Get permissions for all organizations
            organizations = auth_service.get_user_organizations(str(current_user.id))
            return {"organizations": organizations}
        
        # Get permissions for specific organization
        user_orgs = auth_service.get_user_organizations(str(current_user.id))
        org_data = next((org for org in user_orgs if org["id"] == organization_id), None)
        
        if not org_data:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to organization"
            )
        
        return {
            "organization_id": organization_id,
            "role": org_data["role"],
            "permissions": org_data["permissions"],
            "is_superuser": current_user.is_superuser
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user permissions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get permissions"
        )