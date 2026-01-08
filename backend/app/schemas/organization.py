"""
Organization Pydantic schemas for request/response models.

This module defines all the Pydantic models for organization management,
including creation, updates, user management, and API responses.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, EmailStr, Field, field_validator 
from enum import Enum

from .user import UserResponse, UserRole


class SubscriptionTier(str, Enum):
    """Subscription tier enumeration."""
    FREE = "free"
    BASIC = "basic" 
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"


class OrganizationStatus(str, Enum):
    """Organization status enumeration."""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    TRIAL = "trial"


# Base schemas
class OrganizationBase(BaseModel):
    """Base organization schema with common fields."""
    name: str = Field(..., min_length=1, max_length=200, description="Organization name")
    display_name: Optional[str] = Field(None, max_length=200, description="Display name")
    description: Optional[str] = Field(None, description="Organization description")
    email: Optional[EmailStr] = Field(None, description="Contact email")
    phone: Optional[str] = Field(None, max_length=20, description="Contact phone")
    website: Optional[str] = Field(None, max_length=255, description="Website URL")
    
    # Address fields
    address_line1: Optional[str] = Field(None, max_length=255)
    address_line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=2, description="Country code (ISO 3166-1)")
    
    # Branding
    logo_url: Optional[str] = Field(None, max_length=500)
    brand_color: Optional[str] = Field(None, pattern=r"^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$")
    timezone: str = Field("UTC", max_length=50)
    
    
    @field_validator('website')
    def validate_website(cls, v):
        if v and not v.startswith(('http://', 'https://')):
            return f'https://{v}'
        return v


class OrganizationCreate(OrganizationBase):
    """Schema for creating a new organization."""
    subscription_tier: SubscriptionTier = SubscriptionTier.FREE
    billing_email: Optional[EmailStr] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "Acme Corp",
                "display_name": "Acme Corporation",
                "description": "Leading provider of event solutions",
                "email": "contact@acme.com",
                "phone": "+1-555-123-4567",
                "website": "https://acme.com",
                "address_line1": "123 Business Ave",
                "city": "San Francisco",
                "state": "CA",
                "postal_code": "94105",
                "country": "US",
                "brand_color": "#FF5733",
                "timezone": "America/Los_Angeles"
            }
        }


class OrganizationUpdate(BaseModel):
    """Schema for updating organization information."""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    display_name: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=20)
    website: Optional[str] = Field(None, max_length=255)
    
    # Address fields
    address_line1: Optional[str] = Field(None, max_length=255)
    address_line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=2)
    
    # Branding
    logo_url: Optional[str] = Field(None, max_length=500)
    brand_color: Optional[str] = Field(None, pattern=r"^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$")
    timezone: Optional[str] = Field(None, max_length=50)
    
    # Settings
    settings: Optional[Dict[str, Any]] = None
    
    
    @field_validator('website', mode='after')
    def validate_website(cls, v):
        if v and not v.startswith(('http://', 'https://')):
            return f'https://{v}'
        return v


class OrganizationResponse(OrganizationBase):
    """Schema for organization API responses."""
    id: str
    slug: str
    subscription_tier: SubscriptionTier
    subscription_status: OrganizationStatus
    subscription_expires_at: Optional[datetime]
    trial_ends_at: Optional[datetime]
    
    # Usage stats
    max_events: int
    max_attendees_per_event: int
    max_users: int
    current_events_count: int
    current_users_count: int
    
    # Billing
    billing_email: Optional[EmailStr]
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    is_active: bool
    
    # Computed properties
    is_trial: bool
    trial_days_remaining: Optional[int]
    
    class Config:
        from_attributes = True


class OrganizationSummary(BaseModel):
    """Lightweight organization summary for listings."""
    id: str
    name: str
    display_name: Optional[str]
    slug: str
    subscription_tier: SubscriptionTier
    logo_url: Optional[str]
    current_events_count: int
    current_users_count: int
    
    class Config:
        from_attributes = True


# User management schemas
class OrganizationUserInvite(BaseModel):
    """Schema for inviting users to organization."""
    email: EmailStr = Field(..., description="Email of user to invite")
    role: UserRole = Field(..., description="Role to assign")
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    message: Optional[str] = Field(None, max_length=500, description="Custom invitation message")
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "john.doe@example.com",
                "role": "manager",
                "first_name": "John",
                "last_name": "Doe",
                "message": "Welcome to our team!"
            }
        }


class OrganizationUserBulkInvite(BaseModel):
    """Schema for bulk user invitations."""
    invitations: List[OrganizationUserInvite] = Field(..., min_items=1, max_items=50)
    default_role: UserRole = UserRole.USER
    send_welcome_email: bool = True
    
    class Config:
        json_schema_extra = {
            "example": {
                "invitations": [
                    {
                        "email": "john@example.com",
                        "role": "manager",
                        "first_name": "John",
                        "last_name": "Doe"
                    },
                    {
                        "email": "jane@example.com", 
                        "role": "staff",
                        "first_name": "Jane",
                        "last_name": "Smith"
                    }
                ],
                "default_role": "user",
                "send_welcome_email": True
            }
        }


class OrganizationUserUpdate(BaseModel):
    """Schema for updating organization user."""
    role: Optional[UserRole] = None
    permissions: Optional[List[str]] = None
    is_active: Optional[bool] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "role": "admin",
                "permissions": ["events:create", "users:invite"],
                "is_active": True
            }
        }


class OrganizationUserResponse(BaseModel):
    """Schema for organization user responses."""
    id: str
    user: UserResponse
    organization_id: str
    role: UserRole
    permissions: Optional[List[str]]
    
    # Invitation details
    invited_by: Optional[str]
    invited_at: datetime
    joined_at: Optional[datetime]
    invitation_token: Optional[str]
    
    # Status
    is_active: bool
    
    # Computed properties
    is_owner: bool
    is_admin: bool
    can_manage_events: bool
    can_manage_users: bool
    
    class Config:
        from_attributes = True


# Settings schemas
class OrganizationSettings(BaseModel):
    """Schema for organization settings."""
    # Notification settings
    email_notifications: bool = True
    sms_notifications: bool = False
    
    # Default event settings
    default_event_timezone: str = "UTC"
    default_registration_approval: bool = False
    default_waitlist_enabled: bool = False
    
    # Branding settings
    custom_css: Optional[str] = None
    favicon_url: Optional[str] = None
    
    # Integration settings
    google_analytics_id: Optional[str] = None
    facebook_pixel_id: Optional[str] = None
    
    # Security settings
    require_2fa: bool = False
    session_timeout_minutes: int = 480  # 8 hours
    
    class Config:
        json_schema_extra = {
            "example": {
                "email_notifications": True,
                "sms_notifications": False,
                "default_event_timezone": "America/New_York",
                "default_registration_approval": False,
                "require_2fa": True,
                "session_timeout_minutes": 240
            }
        }


class OrganizationSettingsUpdate(OrganizationSettings):
    """Schema for updating organization settings."""
    pass


# Analytics and stats schemas
class OrganizationStats(BaseModel):
    """Schema for organization statistics."""
    # Event stats
    total_events: int
    active_events: int
    completed_events: int
    upcoming_events: int
    
    # Attendee stats
    total_attendees: int
    checked_in_attendees: int
    no_show_attendees: int
    
    # User stats
    total_users: int
    active_users: int
    pending_invitations: int
    
    # Usage stats
    events_this_month: int
    attendees_this_month: int
    growth_rate: float  # Percentage
    
    # Subscription info
    subscription_tier: SubscriptionTier
    days_until_renewal: Optional[int]
    
    class Config:
        json_schema_extra = {
            "example": {
                "total_events": 25,
                "active_events": 3,
                "completed_events": 20,
                "upcoming_events": 2,
                "total_attendees": 1250,
                "checked_in_attendees": 1100,
                "no_show_attendees": 150,
                "total_users": 8,
                "active_users": 7,
                "pending_invitations": 2,
                "events_this_month": 5,
                "attendees_this_month": 300,
                "growth_rate": 15.5,
                "subscription_tier": "premium",
                "days_until_renewal": 25
            }
        }


class OrganizationUsage(BaseModel):
    """Schema for organization usage metrics."""
    period_start: datetime
    period_end: datetime
    
    # Usage counts
    events_created: int
    attendees_registered: int
    tickets_generated: int
    qr_scans: int
    
    # Limits and availability
    max_events: int
    max_attendees_per_event: int
    max_users: int
    
    available_events: int
    available_users: int
    
    # Usage percentages
    events_usage_percent: float
    users_usage_percent: float
    
    class Config:
        from_attributes = True


# Subscription management schemas
class SubscriptionUpdate(BaseModel):
    """Schema for updating subscription."""
    tier: SubscriptionTier
    billing_email: Optional[EmailStr] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "tier": "premium",
                "billing_email": "billing@acme.com"
            }
        }


class BillingInfo(BaseModel):
    """Schema for billing information."""
    billing_email: EmailStr
    stripe_customer_id: Optional[str]
    subscription_tier: SubscriptionTier
    subscription_status: OrganizationStatus
    subscription_expires_at: Optional[datetime]
    next_billing_date: Optional[datetime]
    
    class Config:
        from_attributes = True


# Response wrappers
class OrganizationListResponse(BaseModel):
    """Response schema for organization list endpoints."""
    organizations: List[OrganizationSummary]
    total: int
    page: int
    per_page: int
    pages: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "organizations": [
                    {
                        "id": "123e4567-e89b-12d3-a456-426614174000",
                        "name": "Acme Corp",
                        "display_name": "Acme Corporation",
                        "slug": "acme-corp",
                        "subscription_tier": "premium",
                        "logo_url": "https://example.com/logo.png",
                        "current_events_count": 15,
                        "current_users_count": 8
                    }
                ],
                "total": 1,
                "page": 1,
                "per_page": 20,
                "pages": 1
            }
        }


class OrganizationUserListResponse(BaseModel):
    """Response schema for organization user list endpoints."""
    users: List[OrganizationUserResponse]
    total: int
    page: int
    per_page: int
    pages: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "users": [],
                "total": 5,
                "page": 1,
                "per_page": 20,
                "pages": 1
            }
        }


# Feature limits schema
class FeatureLimits(BaseModel):
    """Schema for subscription feature limits."""
    max_events: int
    max_attendees_per_event: int
    max_users: int
    custom_branding: bool
    advanced_analytics: bool
    api_access: bool
    email_support: bool
    phone_support: bool
    
    class Config:
        json_schema_extra = {
            "example": {
                "max_events": 100,
                "max_attendees_per_event": 2000,
                "max_users": 50,
                "custom_branding": True,
                "advanced_analytics": True,
                "api_access": True,
                "email_support": True,
                "phone_support": False
            }
        }
