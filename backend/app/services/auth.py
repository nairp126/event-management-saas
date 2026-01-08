"""Authentication service for JWT and AWS Cognito integration."""

import logging
import boto3
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from jose import JWTError, jwt
from passlib.context import CryptContext
from botocore.exceptions import ClientError

from app.config.settings import settings
from app.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    ValidationException
)
from app.models.user import User, OrganizationUser
from app.models.organization import Organization
from app.schemas.user import UserCreate, UserLogin, TokenResponse
from .base import BaseService

logger = logging.getLogger(__name__)

class AuthService(BaseService):
    """Authentication and authorization service."""
    
    def __init__(self, db_session):
        super().__init__(db_session, User)
        self.pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        
        # AWS Cognito client
        if settings.AWS_REGION:
            self.cognito_client = boto3.client(
                'cognito-identity', 
                region_name=settings.AWS_REGION
            )
            self.cognito_idp_client = boto3.client(
                'cognito-idp',
                region_name=settings.AWS_REGION
            )
        else:
            self.cognito_client = None
            self.cognito_idp_client = None
    
    def create_access_token(self, data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT access token."""
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({"exp": expire, "iat": datetime.utcnow()})
        
        try:
            encoded_jwt = jwt.encode(
                to_encode, 
                settings.SECRET_KEY, 
                algorithm=settings.ALGORITHM
            )
            return encoded_jwt
        except JWTError as e:
            logger.error(f"Error creating access token: {e}")
            raise AuthenticationException("Could not create access token")
    
    def create_refresh_token(self, user_id: str) -> str:
        """Create JWT refresh token."""
        data = {
            "user_id": user_id,
            "token_type": "refresh"
        }
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        data.update({"exp": expire, "iat": datetime.utcnow()})
        
        try:
            refresh_token = jwt.encode(
                data,
                settings.SECRET_KEY,
                algorithm=settings.ALGORITHM
            )
            return refresh_token
        except JWTError as e:
            logger.error(f"Error creating refresh token: {e}")
            raise AuthenticationException("Could not create refresh token")
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify and decode JWT token."""
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM]
            )
            
            # Check if token is expired
            exp = payload.get("exp")
            if exp and datetime.fromtimestamp(exp) < datetime.utcnow():
                raise AuthenticationException("Token has expired")
            
            return payload
            
        except JWTError as e:
            logger.error(f"Token verification failed: {e}")
            raise AuthenticationException("Invalid token")
    
    def get_password_hash(self, password: str) -> str:
        """Hash password using bcrypt."""
        return self.pwd_context.hash(password)
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify password against hash."""
        return self.pwd_context.verify(plain_password, hashed_password)
    
    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """Authenticate user with email and password."""
        try:
            user = self.db_session.query(User).filter(
                User.email == email.lower(),
                User.is_active == True,
                User.is_deleted == False
            ).first()
            
            if not user:
                logger.warning(f"Authentication failed: User not found for email {email}")
                return None
            
            # For Cognito users, verify with Cognito
            if user.cognito_user_id and self.cognito_idp_client:
                return self._authenticate_with_cognito(email, password, user)
            
            # For local users, verify password hash
            if user.password_hash and self.verify_password(password, user.password_hash):
                logger.info(f"User {user.id} authenticated successfully")
                return user
            
            logger.warning(f"Authentication failed: Invalid password for user {email}")
            return None
            
        except Exception as e:
            logger.error(f"Authentication error for user {email}: {e}")
            return None
    
    def _authenticate_with_cognito(self, email: str, password: str, user: User) -> Optional[User]:
        """Authenticate user with AWS Cognito."""
        if not self.cognito_idp_client:
            logger.error("Cognito client not configured")
            return None
        
        try:
            response = self.cognito_idp_client.admin_initiate_auth(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                ClientId=settings.COGNITO_APP_CLIENT_ID,
                AuthFlow='ADMIN_NO_SRP_AUTH',
                AuthParameters={
                    'USERNAME': email,
                    'PASSWORD': password
                }
            )
            
            # Update user's last login
            user.last_login_at = datetime.utcnow()
            self.db_session.commit()
            
            return user
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            logger.warning(f"Cognito authentication failed for {email}: {error_code}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error during Cognito authentication: {e}")
            return None
    
    def create_user_tokens(self, user: User, organization_id: Optional[str] = None) -> TokenResponse:
        """Create access and refresh tokens for user."""
        # Get user's organizations and roles
        org_memberships = self.db_session.query(OrganizationUser).filter(
            OrganizationUser.user_id == user.id,
            OrganizationUser.is_active == True
        ).all()
        
        organizations = []
        for membership in org_memberships:
            org = self.db_session.query(Organization).filter(
                Organization.id == membership.organization_id
            ).first()
            if org:
                organizations.append({
                    "id": str(org.id),
                    "name": org.name,
                    "slug": org.slug,
                    "role": membership.role,
                    "permissions": membership.permissions or []
                })
        
        # Token payload
        token_data = {
            "user_id": str(user.id),
            "email": user.email,
            "organizations": organizations,
            "is_superuser": user.is_superuser,
            "token_type": "access"
        }
        
        # Add current organization context if provided
        if organization_id:
            current_org = next(
                (org for org in organizations if org["id"] == organization_id),
                None
            )
            if current_org:
                token_data["current_organization"] = current_org
        
        # Create tokens
        access_token = self.create_access_token(token_data)
        refresh_token = self.create_refresh_token(str(user.id))
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
    
    def refresh_access_token(self, refresh_token: str) -> TokenResponse:
        """Create new access token from refresh token."""
        try:
            payload = self.verify_token(refresh_token)
            
            if payload.get("token_type") != "refresh":
                raise AuthenticationException("Invalid refresh token type")
            
            user_id = payload.get("user_id")
            if not user_id:
                raise AuthenticationException("Invalid refresh token payload")
            
            # Get user
            user = self.db_session.query(User).filter(
                User.id == user_id,
                User.is_active == True,
                User.is_deleted == False
            ).first()
            
            if not user:
                raise AuthenticationException("User not found or inactive")
            
            # Create new tokens
            return self.create_user_tokens(user)
            
        except JWTError:
            raise AuthenticationException("Invalid refresh token")
    
    def register_user_with_cognito(self, user_data: UserCreate, organization_id: str) -> User:
        """Register new user with AWS Cognito."""
        if not self.cognito_idp_client:
            raise ValidationException("Cognito authentication not configured")
        
        try:
            # Create user in Cognito
            response = self.cognito_idp_client.admin_create_user(
                UserPoolId=settings.COGNITO_USER_POOL_ID,
                Username=user_data.email,
                UserAttributes=[
                    {'Name': 'email', 'Value': user_data.email},
                    {'Name': 'given_name', 'Value': user_data.first_name},
                    {'Name': 'family_name', 'Value': user_data.last_name or ''},
                    {'Name': 'email_verified', 'Value': 'true'}
                ],
                TemporaryPassword=user_data.password,
                MessageAction='SUPPRESS'  # Don't send welcome email
            )
            
            cognito_user_id = response['User']['Username']
            
            # Create user in local database
            user = User(
                email=user_data.email.lower(),
                first_name=user_data.first_name,
                last_name=user_data.last_name,
                cognito_user_id=cognito_user_id,
                is_active=True,
                created_by=user_data.created_by
            )
            
            self.db_session.add(user)
            self.db_session.flush()
            
            # Add user to organization
            org_user = OrganizationUser(
                organization_id=organization_id,
                user_id=user.id,
                role="user",
                is_active=True,
                created_by=user_data.created_by
            )
            
            self.db_session.add(org_user)
            self.db_session.commit()
            
            logger.info(f"User {user.email} registered successfully with Cognito")
            return user
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'UsernameExistsException':
                raise ValidationException("User already exists")
            else:
                logger.error(f"Cognito user creation failed: {e}")
                raise ValidationException(f"User registration failed: {error_code}")
        except Exception as e:
            logger.error(f"User registration error: {e}")
            self.db_session.rollback()
            raise ValidationException("User registration failed")
    
    def check_user_permission(
        self, 
        user_id: str, 
        organization_id: str, 
        required_permission: str
    ) -> bool:
        """Check if user has specific permission in organization."""
        try:
            org_user = self.db_session.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id,
                OrganizationUser.organization_id == organization_id,
                OrganizationUser.is_active == True
            ).first()
            
            if not org_user:
                return False
            
            # Owner and admin have all permissions
            if org_user.role in ["owner", "admin"]:
                return True
            
            # Check specific permissions
            permissions = org_user.permissions or []
            return required_permission in permissions
            
        except Exception as e:
            logger.error(f"Permission check error: {e}")
            return False
    
    def get_user_organizations(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all organizations user belongs to."""
        try:
            memberships = self.db_session.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id,
                OrganizationUser.is_active == True
            ).all()
            
            organizations = []
            for membership in memberships:
                org = self.db_session.query(Organization).filter(
                    Organization.id == membership.organization_id
                ).first()
                
                if org:
                    organizations.append({
                        "id": str(org.id),
                        "name": org.name,
                        "slug": org.slug,
                        "role": membership.role,
                        "permissions": membership.permissions or [],
                        "joined_at": membership.created_at
                    })
            
            return organizations
            
        except Exception as e:
            logger.error(f"Error getting user organizations: {e}")
            return []
    
    def revoke_user_access(self, user_id: str, organization_id: str) -> bool:
        """Revoke user access from organization."""
        try:
            org_user = self.db_session.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id,
                OrganizationUser.organization_id == organization_id
            ).first()
            
            if org_user:
                org_user.is_active = False
                org_user.updated_at = datetime.utcnow()
                self.db_session.commit()
                logger.info(f"Revoked access for user {user_id} from organization {organization_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error revoking user access: {e}")
            self.db_session.rollback()
            return False