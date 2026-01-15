"""
User and Organization models for the Event Management SaaS.

This module defines the core user management and multi-tenant organization models.
"""

import uuid
from datetime import datetime
from typing import Optional, List
from enum import Enum

from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, ForeignKey, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session

from .base import BaseModel, SlugMixin


class UserRole(str, Enum):
    """User role enumeration."""
    OWNER = "owner"              # Organization owner (full permissions)
    ADMIN = "admin"              # Organization admin (most permissions)
    MANAGER = "manager"          # Event manager (event-level permissions)
    STAFF = "staff"              # Staff member (limited permissions)
    USER = "user"                # Regular user (view-only permissions)


class User(BaseModel):
    """
    User model for authentication and user management.
    
    This model stores user information that syncs with AWS Cognito.
    """
    
    __tablename__ = "users"
    
    # Cognito Integration
    cognito_user_id = Column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
        doc="AWS Cognito user ID (sub claim from JWT)"
    )
    
    # Basic Information
    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
        doc="User email address"
    )
    
    email_verified = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether email is verified"
    )
    
    first_name = Column(
        String(100),
        nullable=False,
        doc="User first name"
    )
    
    last_name = Column(
        String(100),
        nullable=False,
        doc="User last name"
    )
    
    phone_number = Column(
        String(20),
        nullable=True,
        doc="User phone number"
    )
    
    phone_verified = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether phone is verified"
    )
    
    # Profile Information
    avatar_url = Column(
        String(500),
        nullable=True,
        doc="URL to user avatar image"
    )
    
    bio = Column(
        Text,
        nullable=True,
        doc="User bio/description"
    )
    
    timezone = Column(
        String(50),
        default="UTC",
        nullable=False,
        doc="User timezone"
    )
    
    locale = Column(
        String(10),
        default="en",
        nullable=False,
        doc="User locale/language preference"
    )
    
    # Account Status
    is_email_notifications_enabled = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether user wants email notifications"
    )
    
    is_sms_notifications_enabled = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether user wants SMS notifications"
    )
    
    last_login_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Last login timestamp"
    )
    
    last_login_ip = Column(
        String(45),
        nullable=True,
        doc="Last login IP address"
    )
    
    # Security
    mfa_enabled = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether MFA is enabled"
    )
    
    # Relationships
    organization_memberships = relationship(
        "OrganizationUser",
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="OrganizationUser.user_id"
    )
    
    def __repr__(self) -> str:
        return f"<User(email='{self.email}', name='{self.full_name}')>"
    
    @property
    def full_name(self) -> str:
        """Get user's full name."""
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def initials(self) -> str:
        """Get user's initials."""
        return f"{self.first_name[0] if self.first_name else ''}{self.last_name[0] if self.last_name else ''}".upper()
    
    def get_organizations(self, db: Session) -> List["Organization"]:
        """Get all organizations this user belongs to."""
        return [membership.organization for membership in self.organization_memberships if membership.is_active]
    
    def get_role_in_organization(self, organization_id: uuid.UUID) -> Optional[UserRole]:
        """Get user's role in a specific organization."""
        for membership in self.organization_memberships:
            if membership.organization_id == organization_id and membership.is_active:
                return membership.role
        return None
    
    def is_organization_member(self, organization_id: uuid.UUID) -> bool:
        """Check if user is a member of an organization."""
        return self.get_role_in_organization(organization_id) is not None
    
    def update_last_login(self, ip_address: Optional[str] = None) -> None:
        """Update last login information."""
        self.last_login_at = datetime.utcnow()
        if ip_address:
            self.last_login_ip = ip_address


class OrganizationUser(BaseModel):
    """
    Junction table for User-Organization many-to-many relationship.
    
    Defines user roles and permissions within organizations.
    """
    
    __tablename__ = "organization_users"
    
    # Foreign Keys
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        doc="User ID"
    )
    
    organization_id = Column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        doc="Organization ID"
    )
    
    # Role and Permissions
    role = Column(
        SQLEnum(UserRole),
        default=UserRole.USER,
        nullable=False,
        doc="User role in the organization"
    )
    
    # Invitation and Status
    invited_by = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id"),
        nullable=True,
        doc="User who sent the invitation"
    )
    
    invited_at = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
        doc="When the invitation was sent"
    )
    
    joined_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When the user accepted the invitation"
    )
    
    invitation_token = Column(
        String(100),
        nullable=True,
        doc="Invitation token for email invitations"
    )
    
    # Access Control
    permissions = Column(
        Text,
        nullable=True,
        doc="JSON array of specific permissions"
    )
    
    # Relationships
    user = relationship("User", back_populates="organization_memberships", foreign_keys=[user_id])
    organization = relationship("Organization", back_populates="users")
    inviter = relationship("User", foreign_keys=[invited_by])
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('user_id', 'organization_id', name='unique_user_organization'),
        Index('idx_org_user_org_id', 'organization_id'),
    )
    
    def __repr__(self) -> str:
        return f"<OrganizationUser(user_id='{self.user_id}', org_id='{self.organization_id}', role='{self.role}')>"
    
    @property
    def is_owner(self) -> bool:
        """Check if user is organization owner."""
        return self.role == UserRole.OWNER
    
    @property
    def is_admin(self) -> bool:
        """Check if user has admin privileges."""
        return self.role in [UserRole.OWNER, UserRole.ADMIN]
    
    @property
    def can_manage_events(self) -> bool:
        """Check if user can manage events."""
        return self.role in [UserRole.OWNER, UserRole.ADMIN, UserRole.MANAGER]
    
    @property
    def can_manage_users(self) -> bool:
        """Check if user can manage other users."""
        return self.role in [UserRole.OWNER, UserRole.ADMIN]
    
    def has_permission(self, permission: str) -> bool:
        """
        Check if user has a specific permission.
        
        Args:
            permission: Permission string to check
            
        Returns:
            bool: Whether user has the permission
        """
        import json
        
        # Role-based permissions
        role_permissions = {
            UserRole.OWNER: "*",  # All permissions
            UserRole.ADMIN: [
                "events:create", "events:read", "events:update", "events:delete",
                "attendees:create", "attendees:read", "attendees:update", "attendees:delete",
                "tickets:create", "tickets:read", "tickets:update", "tickets:delete",
                "reports:read", "users:create", "users:read", "users:update", "users:delete"
            ],
            UserRole.MANAGER: [
                "events:create", "events:read", "events:update",
                "attendees:create", "attendees:read", "attendees:update",
                "tickets:create", "tickets:read", "tickets:update",
                "reports:read"
            ],
            UserRole.STAFF: [
                "events:read", "attendees:read", "attendees:update",
                "tickets:read", "tickets:scan"
            ],
            UserRole.USER: [
                "events:read", "attendees:read", "tickets:read"
            ]
        }
        
        # Check role-based permissions
        role_perms = role_permissions.get(self.role, [])
        if role_perms == "*" or permission in role_perms:
            return True
        
        # Check custom permissions
        if self.permissions:
            try:
                custom_perms = json.loads(self.permissions)
                return permission in custom_perms
            except (json.JSONDecodeError, TypeError):
                pass
        
        return False
    
    def accept_invitation(self) -> None:
        """Mark invitation as accepted."""
        self.joined_at = datetime.utcnow()
        self.invitation_token = None