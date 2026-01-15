"""
User management service layer.

This module provides business logic for user management, authentication,
organization membership, and user-related operations.
"""

import uuid
import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func

from app.services.base import BaseService
from app.models.user import User, OrganizationUser, UserRole
from app.models.organization import Organization
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserProfile, UserSummary, UserActivity
from app.core.exceptions import *
from app.core.auth import auth_manager
from app.config.settings import get_settings

settings = get_settings()


class UserService(BaseService[User, UserCreate, UserUpdate]):
    """Service for user management operations."""
    
    def __init__(self, db: Session):
        super().__init__(db, User)
    
    def get_user_by_id(self, user_id: uuid.UUID) -> Optional[UserResponse]:
        """
        Get user by ID with full details.
        
        Args:
            user_id: User ID
            
        Returns:
            Optional[UserResponse]: User details or None
        """
        user = self.get(user_id)
        if not user:
            return None
        
        return self._convert_to_response(user)
    
    def get_user_by_cognito_id(self, cognito_user_id: str) -> Optional[User]:
        """
        Get user by Cognito user ID.
        
        Args:
            cognito_user_id: Cognito user ID (sub claim)
            
        Returns:
            Optional[User]: User record or None
        """
        try:
            return self.db.query(User).filter(
                User.cognito_user_id == cognito_user_id,
                User.is_active == True
            ).first()
        except Exception as e:
            self.logger.error(f"Error getting user by Cognito ID {cognito_user_id}: {e}")
            raise DatabaseException("get_user_by_cognito_id", str(e))
    
    def get_user_by_email(self, email: str, include_inactive: bool = False) -> Optional[User]:
        """
        Get user by email address.
        
        Args:
            email: Email address
            include_inactive: Whether to include inactive users
            
        Returns:
            Optional[User]: User record or None
        """
        try:
            query = self.db.query(User).filter(User.email == email.lower())
            
            if not include_inactive:
                query = query.filter(User.is_active == True)
                
            return query.first()
        except Exception as e:
            self.logger.error(f"Error getting user by email {email}: {e}")
            raise DatabaseException("get_user_by_email", str(e))
    
    def create_user(
        self,
        user_data: Dict[str, Any],
        tenant_id: Optional[uuid.UUID] = None,
        created_by: Optional[uuid.UUID] = None
    ) -> UserResponse:
        """
        Create a new user.
        
        Args:
            user_data: User creation data
            tenant_id: Organization ID (for automatic membership)
            created_by: User ID who created this user
            
        Returns:
            UserResponse: Created user details
        """
        try:
            # Check if user already exists
            existing_user = self.get_user_by_email(user_data["email"])
            if existing_user:
                raise DuplicateValueException("email", user_data["email"])
            
            # Create user record
            user = self.create(user_data, created_by=created_by)
            
            # Add to organization if tenant_id provided
            if tenant_id:
                self._add_user_to_organization(
                    user_id=user.id,
                    organization_id=tenant_id,
                    role=UserRole.USER,
                    added_by=created_by
                )
            
            self.logger.info(f"Created user {user.email} with ID {user.id}")
            return self._convert_to_response(user)
        
        except Exception as e:
            self.logger.error(f"Error creating user: {e}")
            raise
    
    def update_user(
        self,
        user_id: uuid.UUID,
        user_data: Dict[str, Any],
        updated_by: Optional[uuid.UUID] = None
    ) -> UserResponse:
        """
        Update user information.
        
        Args:
            user_id: User ID to update
            user_data: Update data
            updated_by: User ID who made the update
            
        Returns:
            UserResponse: Updated user details
        """
        user = self.update(user_id, user_data, updated_by=updated_by)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Sync with Cognito if profile fields changed
        profile_fields = ["first_name", "last_name", "phone_number"]
        if any(field in user_data for field in profile_fields):
            self._sync_with_cognito(user)
        
        return self._convert_to_response(user)
    
    def deactivate_user(self, user_id: uuid.UUID) -> bool:
        """
        Deactivate a user account.
        
        Args:
            user_id: User ID to deactivate
            
        Returns:
            bool: True if successful
        """
        success = self.delete(user_id, hard_delete=False)
        
        if success:
            # Deactivate organization memberships
            self.db.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id
            ).update({"is_active": False})
            self.db.commit()
        
        return success
    
    def get_user_profile(self, user: User) -> UserProfile:
        """
        Get complete user profile with organization memberships.
        
        Args:
            user: User record
            
        Returns:
            UserProfile: Complete user profile
        """
        # Get organization memberships
        memberships = self.db.query(OrganizationUser).options(
            joinedload(OrganizationUser.organization),
            joinedload(OrganizationUser.user)
        ).filter(
            OrganizationUser.user_id == user.id,
            OrganizationUser.is_active == True
        ).all()
        
        # Convert memberships to response format
        org_memberships = [
            self._convert_membership_to_response(membership)
            for membership in memberships
        ]
        
        # Construct UserProfile directly with all fields from user + organizations
        # This avoids trying to set fields on an immutable Pydantic model
        from app.schemas.user import UserProfile
        profile = UserProfile(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone_number=user.phone_number,
            cognito_user_id=user.cognito_user_id,
            email_verified=user.email_verified,
            phone_verified=user.phone_verified,
            avatar_url=user.avatar_url,
            bio=user.bio,
            timezone=user.timezone,
            locale=user.locale,
            is_email_notifications_enabled=user.is_email_notifications_enabled,
            is_sms_notifications_enabled=user.is_sms_notifications_enabled,
            last_login_at=user.last_login_at,
            mfa_enabled=user.mfa_enabled,
            created_at=user.created_at,
            updated_at=user.updated_at,
            is_active=user.is_active,
            organizations=org_memberships
        )
        
        return profile
    
    def get_organization_user(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> Optional[UserResponse]:
        """
        Get user details within organization context.
        
        Args:
            user_id: User ID
            tenant_id: Organization ID
            
        Returns:
            Optional[UserResponse]: User details if user belongs to organization
        """
        # Check if user belongs to organization
        membership = self.db.query(OrganizationUser).filter(
            OrganizationUser.user_id == user_id,
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True
        ).first()
        
        if not membership:
            return None
        
        user = self.get(user_id)
        if not user:
            return None
        
        return self._convert_to_response(user)
    
    def get_user_organizations(
        self,
        user_id: uuid.UUID
    ) -> List[Dict[str, Any]]:
        """
        Get all organizations a user belongs to.
        
        Args:
            user_id: User ID
            
        Returns:
            List[Dict[str, Any]]: List of organization memberships
        """
        memberships = self.db.query(OrganizationUser).options(
            joinedload(OrganizationUser.organization),
            joinedload(OrganizationUser.user)
        ).filter(
            OrganizationUser.user_id == user_id,
            OrganizationUser.is_active == True
        ).all()
        
        return [
            self._convert_membership_to_response(membership)
            for membership in memberships
        ]
    
    def get_user_permissions(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> Dict[str, Any]:
        """
        Get user's permissions in an organization.
        
        Args:
            user_id: User ID
            tenant_id: Organization ID
            
        Returns:
            Dict[str, Any]: User permissions and role information
        """
        membership = self.db.query(OrganizationUser).filter(
            OrganizationUser.user_id == user_id,
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True
        ).first()
        
        if not membership:
            return {}
        
        # Get role-based permissions
        role_permissions = self._get_role_permissions(membership.role)
        
        # Get custom permissions
        custom_permissions = []
        if membership.permissions:
            try:
                custom_permissions = json.loads(membership.permissions)
            except (json.JSONDecodeError, TypeError):
                pass
        
        # Combine permissions
        all_permissions = list(set(role_permissions + custom_permissions))
        
        return {
            "role": membership.role,
            "permissions": custom_permissions,
            "computed_permissions": all_permissions
        }
    
    def get_user_activity(
        self,
        user_id: uuid.UUID,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get user activity summary.
        
        Args:
            user_id: User ID
            days: Number of days to look back
            
        Returns:
            Dict[str, Any]: Activity summary
        """
        start_date = datetime.utcnow() - timedelta(days=days)
        
        user = self.get(user_id)
        if not user:
            return {}
        
        # Get basic activity metrics
        # Note: These would be joined with actual activity tables when available
        activity = {
            "user_id": str(user_id),
            "last_login": user.last_login_at.isoformat() if user.last_login_at else None,
            "organizations_count": len(self.get_user_organizations(user_id)),
            "period_days": days,
            "events_created": 0,  # Would join with Event table
            "attendees_managed": 0,  # Would join with Attendee table
            "reports_generated": 0,  # Would join with Report table
            "last_activity": user.updated_at.isoformat()
        }
        
        return activity
    
    def update_last_login(
        self,
        user_id: uuid.UUID,
        ip_address: Optional[str] = None
    ) -> bool:
        """
        Update user's last login information.
        
        Args:
            user_id: User ID
            ip_address: Login IP address
            
        Returns:
            bool: True if successful
        """
        update_data = {
            "last_login_at": datetime.utcnow()
        }
        
        if ip_address:
            update_data["last_login_ip"] = ip_address
        
        user = self.update(user_id, update_data)
        return user is not None
    
    def _add_user_to_organization(
        self,
        user_id: uuid.UUID,
        organization_id: uuid.UUID,
        role: UserRole = UserRole.USER,
        added_by: Optional[uuid.UUID] = None
    ) -> OrganizationUser:
        """
        Add user to organization with specified role.
        
        Args:
            user_id: User ID
            organization_id: Organization ID
            role: User role in organization
            added_by: User ID who added this membership
            
        Returns:
            OrganizationUser: Created membership record
        """
        try:
            # Check if membership already exists
            existing = self.db.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id,
                OrganizationUser.organization_id == organization_id
            ).first()
            
            if existing:
                if existing.is_active:
                    raise ValidationException("User is already a member of this organization")
                else:
                    # Reactivate membership
                    existing.is_active = True
                    existing.role = role
                    existing.joined_at = datetime.utcnow()
                    self.db.commit()
                    return existing
            
            # Create new membership
            membership = OrganizationUser(
                user_id=user_id,
                organization_id=organization_id,
                role=role,
                invited_by=added_by,
                invited_at=datetime.utcnow(),
                joined_at=datetime.utcnow(),
                created_by=added_by
            )
            
            self.db.add(membership)
            self.db.commit()
            self.db.refresh(membership)
            
            return membership
        
        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error adding user to organization: {e}")
            raise
    
    def _sync_with_cognito(self, user: User) -> bool:
        """
        Sync user profile changes with AWS Cognito.
        
        Args:
            user: User record
            
        Returns:
            bool: True if successful
        """
        try:
            attributes = {
                "given_name": user.first_name,
                "family_name": user.last_name,
                "phone_number": user.phone_number
            }
            
            # Remove None values
            attributes = {k: v for k, v in attributes.items() if v}
            
            success = auth_manager.update_user_attributes(
                user_id=user.cognito_user_id,
                attributes=attributes
            )
            
            if success:
                self.logger.info(f"Synced user {user.id} with Cognito")
            else:
                self.logger.warning(f"Failed to sync user {user.id} with Cognito")
            
            return success
        
        except Exception as e:
            self.logger.error(f"Error syncing user {user.id} with Cognito: {e}")
            return False
    
    def _get_role_permissions(self, role: UserRole) -> List[str]:
        """
        Get permissions for a user role.
        
        Args:
            role: User role
            
        Returns:
            List[str]: List of permissions
        """
        permissions_map = {
            UserRole.OWNER: [
                "events:create", "events:read", "events:update", "events:delete",
                "attendees:create", "attendees:read", "attendees:update", "attendees:delete",
                "tickets:create", "tickets:read", "tickets:update", "tickets:delete", "tickets:scan",
                "users:create", "users:read", "users:update", "users:delete",
                "organizations:read", "organizations:update",
                "reports:read", "reports:create", "reports:delete"
            ],
            UserRole.ADMIN: [
                "events:create", "events:read", "events:update", "events:delete",
                "attendees:create", "attendees:read", "attendees:update", "attendees:delete",
                "tickets:create", "tickets:read", "tickets:update", "tickets:scan",
                "users:create", "users:read", "users:update",
                "reports:read", "reports:create"
            ],
            UserRole.MANAGER: [
                "events:create", "events:read", "events:update",
                "attendees:create", "attendees:read", "attendees:update",
                "tickets:create", "tickets:read", "tickets:update", "tickets:scan",
                "reports:read"
            ],
            UserRole.STAFF: [
                "events:read",
                "attendees:read", "attendees:update",
                "tickets:read", "tickets:scan"
            ],
            UserRole.USER: [
                "events:read",
                "attendees:read",
                "tickets:read"
            ]
        }
        
        return permissions_map.get(role, [])
    
    def _convert_to_response(self, user: User) -> UserResponse:
        """
        Convert User model to UserResponse schema.
        
        Args:
            user: User model instance
            
        Returns:
            UserResponse: User response schema
        """
        return UserResponse(
            id=user.id,
            cognito_user_id=user.cognito_user_id,
            email=user.email,
            email_verified=user.email_verified,
            first_name=user.first_name,
            last_name=user.last_name,
            phone_number=user.phone_number,
            phone_verified=user.phone_verified,
            avatar_url=user.avatar_url,
            bio=user.bio,
            timezone=user.timezone,
            locale=user.locale,
            is_email_notifications_enabled=user.is_email_notifications_enabled,
            is_sms_notifications_enabled=user.is_sms_notifications_enabled,
            last_login_at=user.last_login_at,
            mfa_enabled=user.mfa_enabled,
            created_at=user.created_at,
            updated_at=user.updated_at,
            is_active=user.is_active
        )
    
    def _convert_to_summary(self, user: User) -> UserSummary:
        """
        Convert User model to UserSummary schema.
        
        Args:
            user: User model instance
            
        Returns:
            UserSummary: User summary schema
        """
        return UserSummary(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            avatar_url=user.avatar_url,
            last_login_at=user.last_login_at,
            created_at=user.created_at
        )
    
    def _convert_membership_to_response(self, membership: OrganizationUser) -> Dict[str, Any]:
        """
        Convert OrganizationUser to membership response.
        
        Args:
            membership: OrganizationUser model instance
            
        Returns:
            Dict[str, Any]: Membership response data
        """
        return {
            "id": membership.id,
            "user_id": membership.user_id,
            "organization_id": membership.organization_id,
            "role": membership.role,
            "user": self._convert_to_summary(membership.user),
            "organization": {
                "id": membership.organization.id,
                "name": membership.organization.name,
                "slug": membership.organization.slug,
                "subscription_tier": membership.organization.subscription_tier
            } if membership.organization else None,
            "invited_by": membership.invited_by,
            "invited_at": membership.invited_at,
            "joined_at": membership.joined_at,
            "is_active": membership.is_active,
            "created_at": membership.created_at
        }
    
    # Analytics and Reporting Methods
    def get_organization_user_analytics(
        self,
        tenant_id: uuid.UUID,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get user analytics for an organization.
        
        Args:
            tenant_id: Organization ID
            days: Number of days for analytics
            
        Returns:
            Dict[str, Any]: User analytics data
        """
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Get basic counts
        total_users = self.db.query(OrganizationUser).filter(
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True
        ).count()
        
        new_users_period = self.db.query(OrganizationUser).filter(
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True,
            OrganizationUser.joined_at >= start_date
        ).count()
        
        # Get role distribution
        role_distribution = self.db.query(
            OrganizationUser.role,
            func.count(OrganizationUser.id).label('count')
        ).filter(
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True
        ).group_by(OrganizationUser.role).all()
        
        # Get recent activity
        recent_logins = self.db.query(User).join(OrganizationUser).filter(
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True,
            User.last_login_at >= start_date
        ).count()
        
        return {
            "total_users": total_users,
            "new_users_period": new_users_period,
            "recent_active_users": recent_logins,
            "role_distribution": {
                str(role): count for role, count in role_distribution
            },
            "period_days": days,
            "generated_at": datetime.utcnow().isoformat()
        }
    
    def get_recent_user_activity(
        self,
        tenant_id: uuid.UUID,
        days: int = 7,
        limit: int = 20
    ) -> List[UserActivity]:
        """
        Get recent user activity in organization.
        
        Args:
            tenant_id: Organization ID
            days: Number of days to look back
            limit: Maximum number of users to return
            
        Returns:
            List[UserActivity]: Recent user activities
        """
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Get users with recent activity
        users_activity = self.db.query(User, OrganizationUser).join(
            OrganizationUser, User.id == OrganizationUser.user_id
        ).filter(
            OrganizationUser.organization_id == tenant_id,
            OrganizationUser.is_active == True,
            or_(
                User.last_login_at >= start_date,
                User.updated_at >= start_date
            )
        ).order_by(
            func.coalesce(User.last_login_at, User.updated_at).desc()
        ).limit(limit).all()
        
        activities = []
        for user, membership in users_activity:
            activity = UserActivity(
                user=self._convert_to_summary(user),
                last_login_at=user.last_login_at,
                events_created=0,  # Would join with Event table
                attendees_managed=0,  # Would join with Attendee table
                last_activity=max(
                    user.last_login_at or datetime.min,
                    user.updated_at
                ),
                role_in_organization=membership.role
            )
            activities.append(activity)
        
        return activities
    
    def export_users(
        self,
        tenant_id: uuid.UUID,
        format: str = "csv",
        include_inactive: bool = False,
        exported_by: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Export users data for an organization.
        
        Args:
            tenant_id: Organization ID
            format: Export format (csv, xlsx)
            include_inactive: Include inactive users
            exported_by: User ID who requested the export
            
        Returns:
            Dict[str, Any]: Export result with download URL
        """
        try:
            # Get users data
            query = self.db.query(User, OrganizationUser).join(
                OrganizationUser, User.id == OrganizationUser.user_id
            ).filter(
                OrganizationUser.organization_id == tenant_id
            )
            
            if not include_inactive:
                query = query.filter(
                    User.is_active == True,
                    OrganizationUser.is_active == True
                )
            
            users_data = query.all()
            
            # Convert to export format
            export_data = []
            for user, membership in users_data:
                export_data.append({
                    "ID": str(user.id),
                    "Email": user.email,
                    "First Name": user.first_name,
                    "Last Name": user.last_name,
                    "Phone": user.phone_number or "",
                    "Role": membership.role,
                    "Joined Date": membership.joined_at.isoformat() if membership.joined_at else "",
                    "Last Login": user.last_login_at.isoformat() if user.last_login_at else "",
                    "Status": "Active" if user.is_active else "Inactive",
                    "Created Date": user.created_at.isoformat()
                })
            
            # Generate export file (implementation would depend on your file service)
            filename = f"users_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.{format}"
            
            # This would be implemented by your file service
            # For now, return placeholder data
            return {
                "download_url": f"https://example.com/exports/{filename}",
                "expires_at": (datetime.utcnow() + timedelta(hours=24)).isoformat(),
                "file_size": len(str(export_data)),
                "record_count": len(export_data),
                "format": format,
                "generated_at": datetime.utcnow().isoformat()
            }
        
        except Exception as e:
            self.logger.error(f"Error exporting users: {e}")
            raise