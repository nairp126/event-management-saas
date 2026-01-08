"""
Organization management service layer.

This module provides business logic for organization management, user invitations,
subscription handling, and organization-related operations.
"""

import uuid
import secrets
import json
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func

from app.services.base import BaseService
from app.models.user import User, OrganizationUser, UserRole
from app.models.organization import Organization, SubscriptionTier, OrganizationStatus
from app.schemas.user import *
from app.core.exceptions import *
from app.services.user import UserService
from app.config.settings import get_settings
from app.schemas.organization import OrganizationUserBulkInvite

settings = get_settings()


class OrganizationService(BaseService[Organization, OrganizationCreate, OrganizationUpdate]):
    """Service for organization management operations."""
    
    def __init__(self, db: Session):
        super().__init__(db, Organization)
        self.user_service = UserService(db)
    
    def create_organization(
        self,
        organization_data: Dict[str, Any],
        owner_id: uuid.UUID
    ) -> OrganizationResponse:
        """
        Create a new organization with owner.
        
        Args:
            organization_data: Organization creation data
            owner_id: User ID who will be the owner
            
        Returns:
            OrganizationResponse: Created organization details
        """
        try:
            # Generate slug from name
            slug = self._generate_slug(organization_data["name"])
            organization_data["slug"] = slug
            
            # Set default limits based on subscription tier
            tier = organization_data.get("subscription_tier", SubscriptionTier.FREE)
            limits = self._get_subscription_limits(tier)
            
            organization_data.update({
                "max_events": limits["max_events"],
                "max_attendees_per_event": limits["max_attendees_per_event"],
                "max_users": limits["max_users"],
                "subscription_status": OrganizationStatus.TRIAL,
                "trial_ends_at": datetime.utcnow() + timedelta(days=14)  # 14-day trial
            })
            
            # Create organization
            organization = self.create(organization_data, created_by=owner_id)
            
            # Add owner to organization
            self._add_user_to_organization(
                user_id=owner_id,
                organization_id=organization.id,
                role=UserRole.OWNER,
                added_by=owner_id
            )
            
            # Update organization user count
            self._update_user_count(organization.id)
            
            self.logger.info(f"Created organization {organization.name} with ID {organization.id}")
            return self._convert_to_response(organization)
        
        except Exception as e:
            self.logger.error(f"Error creating organization: {e}")
            raise
    
    def get_organization_by_id(
        self,
        organization_id: uuid.UUID
    ) -> Optional[OrganizationResponse]:
        """
        Get organization by ID.
        
        Args:
            organization_id: Organization ID
            
        Returns:
            Optional[OrganizationResponse]: Organization details or None
        """
        organization = self.get(organization_id)
        if not organization:
            return None
        
        return self._convert_to_response(organization)
    
    def get_organization_by_slug(
        self,
        slug: str
    ) -> Optional[OrganizationResponse]:
        """
        Get organization by slug.
        
        Args:
            slug: Organization slug
            
        Returns:
            Optional[OrganizationResponse]: Organization details or None
        """
        try:
            organization = self.db.query(Organization).filter(
                Organization.slug == slug,
                Organization.is_active == True
            ).first()
            
            if not organization:
                return None
            
            return self._convert_to_response(organization)
        
        except Exception as e:
            self.logger.error(f"Error getting organization by slug {slug}: {e}")
            raise DatabaseException("get_organization_by_slug", str(e))
    
    def update_organization(
        self,
        organization_id: uuid.UUID,
        update_data: Dict[str, Any],
        updated_by: uuid.UUID
    ) -> OrganizationResponse:
        """
        Update organization information.
        
        Args:
            organization_id: Organization ID
            update_data: Update data
            updated_by: User ID who made the update
            
        Returns:
            OrganizationResponse: Updated organization details
        """
        # Check if name changed and regenerate slug
        if "name" in update_data:
            update_data["slug"] = self._generate_slug(update_data["name"])
        
        organization = self.update(organization_id, update_data, updated_by=updated_by)
        if not organization:
            raise HTTPException(status_code=404, detail="Organization not found")
        
        return self._convert_to_response(organization)
    
    def get_organization_users(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        role: Optional[UserRole] = None,
        status: Optional[str] = None
    ) -> PaginatedUsers:
        """
        Get organization users with pagination and filtering.
        
        Args:
            tenant_id: Organization ID
            page: Page number
            size: Page size
            search: Search term
            role: Filter by role
            status: Filter by status
            
        Returns:
            PaginatedUsers: Paginated user list
        """
        try:
            # Build base query
            query = self.db.query(User).join(OrganizationUser).filter(
                OrganizationUser.organization_id == tenant_id,
                OrganizationUser.is_active == True
            )
            
            # Apply filters
            if search:
                search_term = f"%{search}%"
                query = query.filter(
                    or_(
                        User.first_name.ilike(search_term),
                        User.last_name.ilike(search_term),
                        User.email.ilike(search_term)
                    )
                )
            
            if role:
                query = query.filter(OrganizationUser.role == role)
            
            if status == "active":
                query = query.filter(User.is_active == True)
            elif status == "inactive":
                query = query.filter(User.is_active == False)
            
            # Get total count
            total = query.count()
            
            # Get paginated results
            skip = (page - 1) * size
            users = query.order_by(User.created_at.desc()).offset(skip).limit(size).all()
            
            # Convert to response format
            user_summaries = [
                self.user_service._convert_to_summary(user) for user in users
            ]
            
            pages = (total + size - 1) // size
            
            return PaginatedUsers(
                items=user_summaries,
                total=total,
                page=page,
                size=size,
                pages=pages
            )
        
        except Exception as e:
            self.logger.error(f"Error getting organization users: {e}")
            raise DatabaseException("get_organization_users", str(e))
    
    def invite_user(
        self,
        email: str,
        role: UserRole,
        tenant_id: uuid.UUID,
        invited_by: uuid.UUID,
        custom_message: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Invite a user to join the organization.
        
        Args:
            email: Email address to invite
            role: Role to assign
            tenant_id: Organization ID
            invited_by: User ID who sent the invitation
            custom_message: Custom invitation message
            
        Returns:
            Dict[str, Any]: Invitation result
        """
    def bulk_invite_users(
        self,
        invitations: List[OrganizationUserBulkInvite],
        tenant_id: uuid.UUID,
        invited_by: uuid.UUID,
        send_emails: bool = True
    ) -> Dict[str, Any]:
        """
        Bulk invite multiple users to the organization.
        
        Args:
            invitations: List of invitations
            tenant_id: Organization ID
            invited_by: User ID who sent invitations
            send_emails: Whether to send invitation emails
            
        Returns:
            Dict[str, Any]: Bulk invitation results
        """
        results = {
            "success_count": 0,
            "error_count": 0,
            "errors": [],
            "processed_ids": []
        }
        
        try:
            for invitation in invitations:
                try:
                    result = self.invite_user(
                        email=invitation.email,
                        role=invitation.role,
                        tenant_id=tenant_id,
                        invited_by=invited_by,
                        custom_message=invitation.message
                    )
                    
                    results["success_count"] += 1
                    results["processed_ids"].append(result["invitation_id"])
                
                except Exception as e:
                    results["error_count"] += 1
                    results["errors"].append({
                        "email": invitation.email,
                        "error": str(e)
                    })
            
            return results
        
        except Exception as e:
            self.logger.error(f"Error in bulk invite: {e}")
            raise
    
    def accept_invitation(
        self,
        invitation_token: str,
        user_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Accept an organization invitation.
        
        Args:
            invitation_token: Invitation token
            user_data: User registration data (for new users)
            
        Returns:
            Dict[str, Any]: Acceptance result
        """
        try:
            # Find invitation
            membership = self.db.query(OrganizationUser).filter(
                OrganizationUser.invitation_token == invitation_token,
                OrganizationUser.joined_at.is_(None)
            ).first()
            
            if not membership:
                raise ValidationException("Invalid or expired invitation token")
            
            # Check if invitation is expired (30 days)
            if membership.invited_at < datetime.utcnow() - timedelta(days=30):
                raise ValidationException("Invitation has expired")
            
            user_id = membership.user_id
            
            # If no user_id, create new user
            if not user_id:
                if not user_data:
                    raise ValidationException("User registration data required")
                
                # Get invited email from metadata
                metadata = json.loads(membership.metadata_json or "{}")
                invited_email = metadata.get("invited_email")
                
                if not invited_email:
                    raise ValidationException("Invalid invitation data")
                
                # Create user
                user_data["email"] = invited_email
                user_response = self.user_service.create_user(user_data)
                user_id = user_response.id
                membership.user_id = user_id
            
            # Accept invitation
            membership.joined_at = datetime.utcnow()
            membership.invitation_token = None
            membership.is_active = True
            
            self.db.commit()
            
            # Update organization user count
            self._update_user_count(membership.organization_id)
            
            return {
                "user_id": user_id,
                "organization_id": membership.organization_id,
                "role": membership.role,
                "joined_at": membership.joined_at.isoformat()
            }
        
        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error accepting invitation: {e}")
            raise
    
    def get_pending_invitations(
        self,
        tenant_id: uuid.UUID
    ) -> List[UserInvitationResponse]:
        """
        Get pending invitations for an organization.
        
        Args:
            tenant_id: Organization ID
            
        Returns:
            List[InvitationResponse]: List of pending invitations
        """
        try:
            invitations = self.db.query(OrganizationUser).options(
                joinedload(OrganizationUser.organization)
            ).filter(
                OrganizationUser.organization_id == tenant_id,
                OrganizationUser.joined_at.is_(None),
                OrganizationUser.invitation_token.isnot(None)
            ).all()
            
            results = []
            for invitation in invitations:
                # Get email from user or metadata
                email = None
                if invitation.user_id:
                    user = self.user_service.get(invitation.user_id)
                    email = user.email if user else None
                else:
                    metadata = json.loads(invitation.metadata_json or "{}")
                    email = metadata.get("invited_email")
                
                if email:
                    results.append(InvitationResponse(
                        id=invitation.id,
                        email=email,
                        role=invitation.role,
                        invited_by=invitation.invited_by,
                        invited_at=invitation.invited_at,
                        invitation_token=invitation.invitation_token,
                        organization=OrganizationSummary(
                            id=invitation.organization.id,
                            name=invitation.organization.name,
                            display_name=invitation.organization.display_name,
                            slug=invitation.organization.slug,
                            subscription_tier=invitation.organization.subscription_tier,
                            subscription_status=invitation.organization.subscription_status,
                            logo_url=invitation.organization.logo_url,
                            current_events_count=invitation.organization.current_events_count,
                            created_at=invitation.organization.created_at
                        )
                    ))
            
            return results
        
        except Exception as e:
            self.logger.error(f"Error getting pending invitations: {e}")
            raise DatabaseException("get_pending_invitations", str(e))
    
    def cancel_invitation(
        self,
        invitation_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> bool:
        """
        Cancel a pending invitation.
        
        Args:
            invitation_id: Invitation ID
            tenant_id: Organization ID
            
        Returns:
            bool: True if cancelled successfully
        """
        try:
            invitation = self.db.query(OrganizationUser).filter(
                OrganizationUser.id == invitation_id,
                OrganizationUser.organization_id == tenant_id,
                OrganizationUser.joined_at.is_(None)
            ).first()
            
            if not invitation:
                return False
            
            # Delete the invitation
            self.db.delete(invitation)
            self.db.commit()
            
            return True
        
        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error cancelling invitation: {e}")
            raise DatabaseException("cancel_invitation", str(e))
    
    def resend_invitation(
        self,
        invitation_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> bool:
        """
        Resend an invitation email.
        
        Args:
            invitation_id: Invitation ID
            tenant_id: Organization ID
            
        Returns:
            bool: True if resent successfully
        """
        try:
            invitation = self.db.query(OrganizationUser).filter(
                OrganizationUser.id == invitation_id,
                OrganizationUser.organization_id == tenant_id,
                OrganizationUser.joined_at.is_(None)
            ).first()
            
            if not invitation:
                return False
            
            # Get email
            email = None
            if invitation.user_id:
                user = self.user_service.get(invitation.user_id)
                email = user.email if user else None
            else:
                metadata = json.loads(invitation.metadata_json or "{}")
                email = metadata.get("invited_email")
            
            if not email:
                return False
            
            # Update invitation timestamp
            invitation.invited_at = datetime.utcnow()
            self.db.commit()
            
            # Resend email
            self._send_invitation_email(
                email=email,
                invitation_token=invitation.invitation_token,
                organization_id=tenant_id,
                role=invitation.role
            )
            
            return True
        
        except Exception as e:
            self.logger.error(f"Error resending invitation: {e}")
            raise DatabaseException("resend_invitation", str(e))
    
    def update_user_role(
        self,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        role: UserRole,
        permissions: Optional[List[str]] = None,
        updated_by: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Update user's role in the organization.
        
        Args:
            user_id: User ID
            tenant_id: Organization ID
            role: New role
            permissions: Custom permissions
            updated_by: User ID who made the update
            
        Returns:
            bool: True if updated successfully
        """
        try:
            membership = self.db.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id,
                OrganizationUser.organization_id == tenant_id,
                OrganizationUser.is_active == True
            ).first()
            
            if not membership:
                return False
            
            # Update role and permissions
            membership.role = role
            if permissions:
                membership.permissions = json.dumps(permissions)
            
            if updated_by:
                membership.updated_by = updated_by
                membership.updated_at = datetime.utcnow()
            
            self.db.commit()
            return True
        
        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error updating user role: {e}")
            raise DatabaseException("update_user_role", str(e))
    
    def bulk_update_users(
        self,
        user_ids: List[uuid.UUID],
        tenant_id: uuid.UUID,
        role: Optional[UserRole] = None,
        permissions: Optional[List[str]] = None,
        updated_by: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Bulk update multiple users.
        
        Args:
            user_ids: List of user IDs
            tenant_id: Organization ID
            role: New role (if provided)
            permissions: New permissions (if provided)
            updated_by: User ID who made the updates
            
        Returns:
            Dict[str, Any]: Bulk update results
        """
        results = {
            "success_count": 0,
            "error_count": 0,
            "errors": [],
            "processed_ids": []
        }
        
        try:
            for user_id in user_ids:
                try:
                    success = self.update_user_role(
                        user_id=user_id,
                        tenant_id=tenant_id,
                        role=role,
                        permissions=permissions,
                        updated_by=updated_by
                    )
                    
                    if success:
                        results["success_count"] += 1
                        results["processed_ids"].append(user_id)
                    else:
                        results["error_count"] += 1
                        results["errors"].append({
                            "user_id": str(user_id),
                            "error": "User not found or not a member"
                        })
                
                except Exception as e:
                    results["error_count"] += 1
                    results["errors"].append({
                        "user_id": str(user_id),
                        "error": str(e)
                    })
            
            return results
        
        except Exception as e:
            self.logger.error(f"Error in bulk update users: {e}")
            raise
    
    def bulk_delete_users(
        self,
        user_ids: List[uuid.UUID],
        tenant_id: uuid.UUID,
        deleted_by: Optional[uuid.UUID] = None
    ) -> Dict[str, Any]:
        """
        Bulk remove users from organization.
        
        Args:
            user_ids: List of user IDs
            tenant_id: Organization ID
            deleted_by: User ID who performed the deletion
            
        Returns:
            Dict[str, Any]: Bulk deletion results
        """
        results = {
            "success_count": 0,
            "error_count": 0,
            "errors": [],
            "processed_ids": []
        }
        
        try:
            for user_id in user_ids:
                try:
                    success = self._remove_user_from_organization(
                        user_id=user_id,
                        organization_id=tenant_id,
                        removed_by=deleted_by
                    )
                    
                    if success:
                        results["success_count"] += 1
                        results["processed_ids"].append(user_id)
                    else:
                        results["error_count"] += 1
                        results["errors"].append({
                            "user_id": str(user_id),
                            "error": "User not found or not a member"
                        })
                
                except Exception as e:
                    results["error_count"] += 1
                    results["errors"].append({
                        "user_id": str(user_id),
                        "error": str(e)
                    })
            
            # Update organization user count
            self._update_user_count(tenant_id)
            
            return results
        
        except Exception as e:
            self.logger.error(f"Error in bulk delete users: {e}")
            raise
    
    def _add_user_to_organization(
        self,
        user_id: uuid.UUID,
        organization_id: uuid.UUID,
        role: UserRole,
        added_by: Optional[uuid.UUID] = None
    ) -> OrganizationUser:
        """
        Add user to organization with specified role.
        
        Args:
            user_id: User ID
            organization_id: Organization ID
            role: User role
            added_by: User ID who added this member
            
        Returns:
            OrganizationUser: Created membership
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
                    existing.updated_by = added_by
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
    
    def _remove_user_from_organization(
        self,
        user_id: uuid.UUID,
        organization_id: uuid.UUID,
        removed_by: Optional[uuid.UUID] = None
    ) -> bool:
        """
        Remove user from organization.
        
        Args:
            user_id: User ID
            organization_id: Organization ID
            removed_by: User ID who removed the member
            
        Returns:
            bool: True if removed successfully
        """
        try:
            membership = self.db.query(OrganizationUser).filter(
                OrganizationUser.user_id == user_id,
                OrganizationUser.organization_id == organization_id,
                OrganizationUser.is_active == True
            ).first()
            
            if not membership:
                return False
            
            # Soft delete membership
            membership.is_active = False
            membership.updated_by = removed_by
            membership.updated_at = datetime.utcnow()
            
            self.db.commit()
            return True
        
        except Exception as e:
            self.db.rollback()
            self.logger.error(f"Error removing user from organization: {e}")
            raise DatabaseException("remove_user_from_organization", str(e))
    
    def _update_user_count(self, organization_id: uuid.UUID) -> None:
        """
        Update organization's current user count.
        
        Args:
            organization_id: Organization ID
        """
        try:
            user_count = self.db.query(OrganizationUser).filter(
                OrganizationUser.organization_id == organization_id,
                OrganizationUser.is_active == True
            ).count()
            
            self.db.query(Organization).filter(
                Organization.id == organization_id
            ).update({"current_users_count": user_count})
            
            self.db.commit()
        
        except Exception as e:
            self.logger.error(f"Error updating user count: {e}")
            raise DatabaseException("update_user_count", str(e))
    
    def _send_invitation_email(
        self,
        email: str,
        invitation_token: str,
        organization_id: uuid.UUID,
        role: UserRole,
        custom_message: Optional[str] = None
    ) -> bool:
        """
        Send invitation email to user.
        
        Args:
            email: Recipient email
            invitation_token: Invitation token
            organization_id: Organization ID
            role: User role
            custom_message: Custom message
            
        Returns:
            bool: True if sent successfully
        """
        try:
            # This would be implemented by your email service
            # For now, just log the invitation
            self.logger.info(f"Sending invitation email to {email} for organization {organization_id}")
            
            # In a real implementation, you would:
            # 1. Get organization details
            # 2. Generate invitation URL with token
            # 3. Send email via SES or email service
            # 4. Return success/failure status
            
            return True
        
        except Exception as e:
            self.logger.error(f"Error sending invitation email: {e}")
            return False
    
    def _generate_slug(self, name: str) -> str:
        """
        Generate URL-friendly slug from organization name.
        
        Args:
            name: Organization name
            
        Returns:
            str: URL-friendly slug
        """
        import re
        from unidecode import unidecode
        
        # Convert to ASCII and lowercase
        slug = unidecode(name).lower()
        
        # Replace non-alphanumeric with hyphens
        slug = re.sub(r'[^a-z0-9]+', '-', slug)
        
        # Remove leading/trailing hyphens
        slug = slug.strip('-')
        
        # Truncate if too long
        slug = slug[:50]
        
        # Ensure uniqueness
        original_slug = slug
        counter = 1
        
        while self._slug_exists(slug):
            slug = f"{original_slug}-{counter}"
            counter += 1
        
        return slug
    
    def _slug_exists(self, slug: str) -> bool:
        """
        Check if slug already exists.
        
        Args:
            slug: Slug to check
            
        Returns:
            bool: True if exists
        """
        return self.db.query(Organization).filter(
            Organization.slug == slug,
            Organization.is_active == True
        ).first() is not None
    
    def _get_subscription_limits(self, tier: SubscriptionTier) -> Dict[str, int]:
        """
        Get subscription limits for a tier.
        
        Args:
            tier: Subscription tier
            
        Returns:
            Dict[str, int]: Subscription limits
        """
        limits = {
            SubscriptionTier.FREE: {
                "max_events": 5,
                "max_attendees_per_event": 50,
                "max_users": 2
            },
            SubscriptionTier.BASIC: {
                "max_events": 25,
                "max_attendees_per_event": 500,
                "max_users": 10
            },
            SubscriptionTier.PREMIUM: {
                "max_events": 100,
                "max_attendees_per_event": 2000,
                "max_users": 50
            },
            SubscriptionTier.ENTERPRISE: {
                "max_events": -1,  # Unlimited
                "max_attendees_per_event": -1,  # Unlimited
                "max_users": -1  # Unlimited
            }
        }
        
        return limits.get(tier, limits[SubscriptionTier.FREE])
    
    def _convert_to_response(self, organization: Organization) -> OrganizationResponse:
        """
        Convert Organization model to OrganizationResponse schema.
        
        Args:
            organization: Organization model instance
            
        Returns:
            OrganizationResponse: Organization response schema
        """
        return OrganizationResponse(
            id=organization.id,
            name=organization.name,
            display_name=organization.display_name,
            description=organization.description,
            email=organization.email,
            phone=organization.phone,
            website=organization.website,
            slug=organization.slug,
            subscription_tier=organization.subscription_tier,
            subscription_status=organization.subscription_status,
            subscription_expires_at=organization.subscription_expires_at,
            trial_ends_at=organization.trial_ends_at,
            current_events_count=organization.current_events_count,
            current_users_count=organization.current_users_count,
            max_events=organization.max_events,
            max_attendees_per_event=organization.max_attendees_per_event,
            max_users=organization.max_users,
            address_line1=organization.address_line1,
            address_line2=organization.address_line2,
            city=organization.city,
            state=organization.state,
            postal_code=organization.postal_code,
            country=organization.country,
            logo_url=organization.logo_url,
            brand_color=organization.brand_color,
            timezone=organization.timezone,
            created_at=organization.created_at,
            updated_at=organization.updated_at,
            is_active=organization.is_active
        )