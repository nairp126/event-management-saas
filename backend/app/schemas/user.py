"""
Pydantic schemas for User and Organization API endpoints.

This module defines request/response models for user management and organization operations.
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum

from pydantic import BaseModel, Field, EmailStr, field_validator , model_validator

from app.models.organization import SubscriptionTier, OrganizationStatus
from app.models.user import UserRole


# Base Schemas
class BaseSchema(BaseModel):
    """Base schema with common configuration."""
    
    class Config:
        from_attributes = True
        use_enum_values = True
        populate_by_name = True


# Authentication Schemas
class UserLogin(BaseSchema):
    """Schema for user login request."""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password")
    remember_me: Optional[bool] = Field(False, description="Remember login session")
    device_info: Optional[Dict[str, str]] = Field(None, description="Device information for security")
    
   
    @field_validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        return v


class TokenResponse(BaseSchema):
    """Schema for authentication token response."""
    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field("bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiration time in seconds")
    refresh_token: Optional[str] = Field(None, description="Refresh token for token renewal")
    scope: Optional[str] = Field(None, description="Token scope/permissions")
    
    # User information
    user: "UserResponse"
    
    # Current organization context
    current_organization: Optional["OrganizationSummary"] = None
    
    # User's organizations
    organizations: List["OrganizationSummary"] = []


class RefreshTokenRequest(BaseSchema):
    """Schema for token refresh request."""
    refresh_token: str = Field(..., description="Valid refresh token")
    grant_type: str = Field("refresh_token", description="OAuth2 grant type")
    
    
    @field_validator('grant_type')
    def validate_grant_type(cls, v):
        if v != "refresh_token":
            raise ValueError('grant_type must be "refresh_token"')
        return v


class UserRegistration(BaseSchema):
    """Schema for user registration."""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password")
    confirm_password: str = Field(..., min_length=8, description="Password confirmation")
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    phone_number: Optional[str] = Field(None, max_length=20, description="Phone number")
    
    # Optional profile fields
    timezone: Optional[str] = Field("UTC", max_length=50)
    locale: Optional[str] = Field("en", max_length=10)
    
    # Terms and marketing
    accept_terms: bool = Field(..., description="Must accept terms of service")
    accept_privacy: bool = Field(..., description="Must accept privacy policy")
    marketing_emails: Optional[bool] = Field(True, description="Opt-in for marketing emails")
    
    # Organization creation (optional)
    create_organization: Optional[bool] = Field(False, description="Create organization during signup")
    organization_name: Optional[str] = Field(None, max_length=200, description="Organization name if creating")
    
    # Invitation token (if registering via invitation)
    invitation_token: Optional[str] = Field(None, description="Invitation token")
    
   
    @field_validator('confirm_password')
    def passwords_match(cls, v, values):
        if 'password' in values and v != values['password']:
            raise ValueError('Passwords do not match')
        return v
    
  
    @field_validator('accept_terms')
    def must_accept_terms(cls, v):
        if not v:
            raise ValueError('Must accept terms of service')
        return v
    
   
    @field_validator('accept_privacy')
    def must_accept_privacy(cls, v):
        if not v:
            raise ValueError('Must accept privacy policy')
        return v
    
    @model_validator(mode='before')
    def validate_organization_creation(cls, info):
        create_org = info.data.get('create_organization', False)
        org_name = info.data.get('organization_name')
        
        if create_org and not org_name:
            raise ValueError('Organization name is required when creating organization')
        
        return values


class PasswordReset(BaseSchema):
    """Schema for password reset request."""
    email: EmailStr = Field(..., description="User email address")
    reset_url: Optional[str] = Field(None, description="Custom reset URL template")


class PasswordResetConfirm(BaseSchema):
    """Schema for password reset confirmation."""
    token: str = Field(..., description="Password reset token")
    new_password: str = Field(..., min_length=8, description="New password")
    confirm_password: str = Field(..., min_length=8, description="Password confirmation")
    

    @field_validator('confirm_password')
    def passwords_match(cls, v, values):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v


class ChangePassword(BaseSchema):
    """Schema for changing password."""
    current_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=8, description="New password")
    confirm_password: str = Field(..., min_length=8, description="Password confirmation")
    
   
    @field_validator('confirm_password')
    def passwords_match(cls, v, values):
        if 'new_password' in values and v != values['new_password']:
            raise ValueError('Passwords do not match')
        return v


# Organization Schemas
class OrganizationBase(BaseSchema):
    """Base organization schema."""
    name: str = Field(..., min_length=1, max_length=200, description="Organization name")
    display_name: Optional[str] = Field(None, max_length=200, description="Display name")
    description: Optional[str] = Field(None, description="Organization description")
    email: Optional[EmailStr] = Field(None, description="Contact email")
    phone: Optional[str] = Field(None, max_length=20, description="Contact phone")
    website: Optional[str] = Field(None, max_length=255, description="Website URL")


class OrganizationCreate(OrganizationBase):
    """Schema for creating an organization."""
    subscription_tier: Optional[SubscriptionTier] = Field(SubscriptionTier.FREE, description="Subscription tier")
    
    # Address fields
    address_line1: Optional[str] = Field(None, max_length=255)
    address_line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    country: Optional[str] = Field(None, max_length=2, description="Country code (ISO 3166-1)")
    
    # Settings
    timezone: Optional[str] = Field("UTC", max_length=50)
    brand_color: Optional[str] = Field(None, max_length=7, description="Brand color hex code")
    
   
    @field_validator('brand_color')
    def validate_brand_color(cls, v):
        if v and not v.startswith('#'):
            raise ValueError('Brand color must be a hex color code starting with #')
        if v and len(v) != 7:
            raise ValueError('Brand color must be exactly 7 characters (#RRGGBB)')
        return v
    
    
    @field_validator('country')
    def validate_country(cls, v):
        if v and len(v) != 2:
            raise ValueError('Country code must be exactly 2 characters (ISO 3166-1)')
        return v.upper() if v else v


class OrganizationUpdate(BaseSchema):
    """Schema for updating an organization."""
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
    
    # Settings
    timezone: Optional[str] = Field(None, max_length=50)
    brand_color: Optional[str] = Field(None, max_length=7)
    
    # Business settings
    max_events: Optional[int] = Field(None, ge=0)
    max_attendees_per_event: Optional[int] = Field(None, ge=0)
    max_users: Optional[int] = Field(None, ge=0)


class OrganizationResponse(OrganizationBase):
    """Schema for organization response."""
    id: uuid.UUID
    slug: str
    subscription_tier: SubscriptionTier
    subscription_status: OrganizationStatus
    subscription_expires_at: Optional[datetime]
    trial_ends_at: Optional[datetime]
    
    # Usage stats
    current_events_count: int
    current_users_count: int
    max_events: int
    max_attendees_per_event: int
    max_users: int
    
    # Address
    address_line1: Optional[str]
    address_line2: Optional[str]
    city: Optional[str]
    state: Optional[str]
    postal_code: Optional[str]
    country: Optional[str]
    
    # Branding
    logo_url: Optional[str]
    brand_color: Optional[str]
    timezone: str
    
    # Audit fields
    created_at: datetime
    updated_at: datetime
    is_active: bool


class OrganizationSummary(BaseSchema):
    """Simplified organization schema for listings."""
    id: uuid.UUID
    name: str
    display_name: Optional[str]
    slug: str
    subscription_tier: SubscriptionTier
    subscription_status: OrganizationStatus
    logo_url: Optional[str]
    current_events_count: int
    created_at: datetime


# User Schemas
class UserBase(BaseSchema):
    """Base user schema."""
    email: EmailStr = Field(..., description="User email address")
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    phone_number: Optional[str] = Field(None, max_length=20, description="Phone number")


class UserCreate(UserBase):
    """Schema for creating a user."""
    timezone: Optional[str] = Field("UTC", max_length=50)
    locale: Optional[str] = Field("en", max_length=10)
    bio: Optional[str] = None
    
    # Notification preferences
    is_email_notifications_enabled: Optional[bool] = True
    is_sms_notifications_enabled: Optional[bool] = False


class UserUpdate(BaseSchema):
    """Schema for updating a user."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    phone_number: Optional[str] = Field(None, max_length=20)
    bio: Optional[str] = None
    avatar_url: Optional[str] = Field(None, max_length=500)
    timezone: Optional[str] = Field(None, max_length=50)
    locale: Optional[str] = Field(None, max_length=10)
    
    # Notification preferences
    is_email_notifications_enabled: Optional[bool] = None
    is_sms_notifications_enabled: Optional[bool] = None

    @field_validator('bio')
    def sanitize_bio(cls, v):
        if v:
            import bleach
            return bleach.clean(v, tags=[], attributes={}, strip=True)
        return v



class UserResponse(UserBase):
    """Schema for user response."""
    id: uuid.UUID
    cognito_user_id: str
    email_verified: bool
    phone_verified: bool
    avatar_url: Optional[str]
    bio: Optional[str]
    timezone: str
    locale: str
    
    # Notification preferences
    is_email_notifications_enabled: bool
    is_sms_notifications_enabled: bool
    
    # Account status
    last_login_at: Optional[datetime]
    mfa_enabled: bool
    
    # Audit fields
    created_at: datetime
    updated_at: datetime
    is_active: bool


class UserSummary(BaseSchema):
    """Simplified user schema for listings."""
    id: uuid.UUID
    email: EmailStr
    first_name: str
    last_name: str
    avatar_url: Optional[str]
    last_login_at: Optional[datetime]
    created_at: datetime


class UserProfile(UserResponse):
    """Extended user profile with organization memberships."""
    organizations: List["OrganizationMembershipResponse"] = []


# Organization User/Membership Schemas
class OrganizationUserBase(BaseSchema):
    """Base organization user schema."""
    role: UserRole = Field(UserRole.USER, description="User role in organization")


class OrganizationUserCreate(OrganizationUserBase):
    """Schema for adding user to organization."""
    user_id: Optional[uuid.UUID] = Field(None, description="Existing user ID")
    email: Optional[EmailStr] = Field(None, description="Email to invite (if user doesn't exist)")
    
    @model_validator(mode="before")
    def validate_user_or_email(cls, info):
        user_id = info.data.get('user_id')
        email = info.data.get('email')
        
        if not user_id and not email:
            raise ValueError('Either user_id or email must be provided')
        
        if user_id and email:
            raise ValueError('Provide either user_id or email, not both')
        
        return values


class OrganizationUserUpdate(BaseSchema):
    """Schema for updating organization user."""
    role: Optional[UserRole] = None
    permissions: Optional[List[str]] = Field(None, description="Custom permissions")


class OrganizationMembershipResponse(BaseSchema):
    """Schema for organization membership response."""
    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    role: UserRole
    
    # User information
    user: UserSummary
    
    # Invitation details
    invited_by: Optional[uuid.UUID]
    invited_at: datetime
    joined_at: Optional[datetime]
    
    # Status
    is_active: bool
    created_at: datetime


class OrganizationUserResponse(BaseSchema):
    """Schema for organization user response."""
    id: uuid.UUID
    organization_id: uuid.UUID
    role: UserRole
    permissions: Optional[List[str]]
    
    # User details
    user: UserSummary
    
    # Invitation details
    invited_by: Optional[uuid.UUID]
    invited_at: datetime
    joined_at: Optional[datetime]
    invitation_token: Optional[str]  # Only shown to admins
    
    # Status
    is_active: bool
    created_at: datetime


# Invitation Schemas - Enhanced
class UserInvitationRequest(BaseSchema):
    """Schema for creating user invitation."""
    email: EmailStr = Field(..., description="Email address to invite")
    role: UserRole = Field(UserRole.USER, description="Role to assign")
    first_name: Optional[str] = Field(None, max_length=100, description="Invitee's first name")
    last_name: Optional[str] = Field(None, max_length=100, description="Invitee's last name")
    message: Optional[str] = Field(None, max_length=500, description="Custom invitation message")
    expires_in_days: Optional[int] = Field(7, ge=1, le=30, description="Invitation expiry in days")
    send_email: Optional[bool] = Field(True, description="Send invitation email")
    custom_redirect_url: Optional[str] = Field(None, description="Custom redirect URL after acceptance")
    
   
    @field_validator('email')
    def validate_email_format(cls, v):
        # Additional email validation if needed
        return v.lower()


class UserInvitationResponse(BaseSchema):
    """Schema for invitation response."""
    id: uuid.UUID
    email: EmailStr
    role: UserRole
    first_name: Optional[str]
    last_name: Optional[str]
    message: Optional[str]
    
    # Invitation details
    invited_by: uuid.UUID
    inviter_name: str
    invited_at: datetime
    expires_at: datetime
    
    # Status
    is_accepted: bool = False
    accepted_at: Optional[datetime] = None
    is_expired: bool = False
    
    # Organization context
    organization: OrganizationSummary
    
    # Token (only shown to creators/admins)
    invitation_token: Optional[str] = None


class InvitationAccept(BaseSchema):
    """Schema for accepting invitation."""
    token: str = Field(..., description="Invitation token")
    user_data: Optional[UserCreate] = Field(None, description="User registration data (if new user)")
    
    # If user already exists and is logged in, user_data is not needed
    accept_terms: bool = Field(..., description="Must accept terms of service")
    accept_privacy: bool = Field(..., description="Must accept privacy policy")
    
 
    @field_validator('accept_terms')
    def must_accept_terms(cls, v):
        if not v:
            raise ValueError('Must accept terms of service')
        return v
    
   
    @field_validator('accept_privacy')
    def must_accept_privacy(cls, v):
        if not v:
            raise ValueError('Must accept privacy policy')
        return v


# Bulk Operations Schemas - Enhanced
class BulkUserInviteRequest(BaseSchema):
    """Schema for bulk user invitations."""
    invitations: List[UserInvitationRequest] = Field(
        ..., 
        min_items=1, 
        max_items=50, 
        description="List of invitations (max 50)"
    )
    default_role: Optional[UserRole] = Field(UserRole.USER, description="Default role for all invitations")
    default_message: Optional[str] = Field(None, max_length=500, description="Default message for all invitations")
    expires_in_days: Optional[int] = Field(7, ge=1, le=30, description="Default expiry for all invitations")
    send_emails: bool = Field(True, description="Whether to send invitation emails")
    
   
    @field_validator('invitations')
    def validate_unique_emails(cls, v):
        emails = [inv.email.lower() for inv in v]
        if len(emails) != len(set(emails)):
            raise ValueError('Duplicate email addresses found in invitations')
        return v


class BulkUserInviteResponse(BaseSchema):
    """Schema for bulk user invitation response."""
    total_invitations: int
    successful_invitations: int
    failed_invitations: int
    
    # Detailed results
    successful: List[UserInvitationResponse] = []
    failed: List[Dict[str, Any]] = []  # Contains email and error message
    
    # Summary
    errors: List[str] = []
    processing_time_ms: int


class BulkUserUpdate(BaseSchema):
    """Schema for bulk user updates."""
    user_ids: List[uuid.UUID] = Field(..., max_items=100, description="List of user IDs (max 100)")
    role: Optional[UserRole] = None
    permissions: Optional[List[str]] = None


class BulkOperationResponse(BaseSchema):
    """Schema for bulk operation response."""
    success_count: int
    error_count: int
    errors: List[Dict[str, str]] = []
    processed_ids: List[uuid.UUID] = []


# Statistics and Analytics Schemas - Enhanced
class OrganizationStatsResponse(BaseSchema):
    """Enhanced organization statistics schema."""
    # Basic counts
    users_count: int
    events_count: int
    total_attendees: int
    active_events: int
    upcoming_events: int
    completed_events: int
    cancelled_events: int
    
    # Usage vs limits
    users_usage_percent: float = Field(..., ge=0, le=100)
    events_usage_percent: float = Field(..., ge=0, le=100)
    storage_usage_percent: Optional[float] = Field(None, ge=0, le=100)
    
    # Growth metrics
    new_users_this_month: int
    new_events_this_month: int
    new_attendees_this_month: int
    
    # Engagement metrics
    active_users_this_month: int
    events_created_this_month: int
    average_event_attendance: float
    
    # Financial metrics
    subscription_status: OrganizationStatus
    subscription_tier: SubscriptionTier
    trial_days_remaining: Optional[int]
    next_billing_date: Optional[datetime]
    
    # Feature usage
    features_used: List[str] = []
    api_calls_this_month: int = 0
    
    # Time-based analytics
    user_growth_trend: List[Dict[str, Any]] = []  # Monthly growth data
    event_creation_trend: List[Dict[str, Any]] = []  # Monthly event creation
    
    # Recent activity summary
    recent_signups: int = 0  # Last 7 days
    recent_events: int = 0   # Last 7 days
    recent_checkins: int = 0 # Last 7 days


class UserActivity(BaseSchema):
    """User activity schema."""
    user: UserSummary
    last_login_at: Optional[datetime]
    events_created: int
    attendees_managed: int
    last_activity: Optional[datetime]
    role_in_organization: UserRole
    
    # Additional activity metrics
    tickets_scanned: int = 0
    reports_generated: int = 0
    invitations_sent: int = 0
    login_count_this_month: int = 0


# Search and Filter Schemas
class OrganizationFilter(BaseSchema):
    """Organization filter schema."""
    subscription_tier: Optional[SubscriptionTier] = None
    subscription_status: Optional[OrganizationStatus] = None
    country: Optional[str] = None
    min_users: Optional[int] = Field(None, ge=0)
    max_users: Optional[int] = Field(None, ge=0)
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None


class UserFilter(BaseSchema):
    """User filter schema."""
    role: Optional[UserRole] = None
    email_verified: Optional[bool] = None
    mfa_enabled: Optional[bool] = None
    last_login_after: Optional[datetime] = None
    last_login_before: Optional[datetime] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None


# API Response Schemas
class PaginatedOrganizations(BaseSchema):
    """Paginated organizations response."""
    items: List[OrganizationSummary]
    total: int
    page: int
    size: int
    pages: int


class PaginatedUsers(BaseSchema):
    """Paginated users response."""
    items: List[UserSummary]
    total: int
    page: int
    size: int
    pages: int


class PaginatedOrganizationUsers(BaseSchema):
    """Paginated organization users response."""
    items: List[OrganizationUserResponse]
    total: int
    page: int
    size: int
    pages: int


class PaginatedInvitations(BaseSchema):
    """Paginated invitations response."""
    items: List[UserInvitationResponse]
    total: int
    page: int
    size: int
    pages: int


# Error Response Schemas
class ValidationError(BaseSchema):
    """Validation error schema."""
    field: str
    message: str
    value: Optional[str] = None


class ErrorResponse(BaseSchema):
    """API error response schema."""
    error: Dict[str, Any]
    
    class Config:
        json_schema_extra = {
            "example": {
                "error": {
                    "type": "validation_error",
                    "message": "Validation failed",
                    "details": [
                        {
                            "field": "email",
                            "message": "Invalid email format",
                            "value": "invalid-email"
                        }
                    ],
                    "timestamp": 1640995200.0
                }
            }
        }


# Success Response Schemas
class SuccessResponse(BaseSchema):
    """Success response schema."""
    success: bool = True
    message: str
    data: Optional[Dict[str, Any]] = None


class CreatedResponse(BaseSchema):
    """Created resource response schema."""
    success: bool = True
    message: str = "Resource created successfully"
    id: uuid.UUID


class UpdatedResponse(BaseSchema):
    """Updated resource response schema."""
    success: bool = True
    message: str = "Resource updated successfully"


class DeletedResponse(BaseSchema):
    """Deleted resource response schema."""
    success: bool = True
    message: str = "Resource deleted successfully"


# Email Verification and Account Management
class EmailVerificationRequest(BaseSchema):
    """Schema for requesting email verification."""
    email: Optional[EmailStr] = Field(None, description="Email to verify (uses current user's email if not provided)")


class EmailVerificationConfirm(BaseSchema):
    """Schema for confirming email verification."""
    token: str = Field(..., description="Email verification token")


class AccountDeactivationRequest(BaseSchema):
    """Schema for account deactivation request."""
    reason: Optional[str] = Field(None, max_length=500, description="Reason for deactivation")
    feedback: Optional[str] = Field(None, max_length=1000, description="Additional feedback")
    confirm: bool = Field(..., description="Confirmation of deactivation")
    
  
    @field_validator('confirm')
    def must_confirm(cls, v):
        if not v:
            raise ValueError('Must confirm account deactivation')
        return v


# 2FA / MFA Schemas
class MFASetupRequest(BaseSchema):
    """Schema for MFA setup request."""
    method: str = Field("totp", description="MFA method (totp, sms)")
    phone_number: Optional[str] = Field(None, description="Phone number for SMS MFA")


class MFASetupResponse(BaseSchema):
    """Schema for MFA setup response."""
    secret: Optional[str] = Field(None, description="TOTP secret (for TOTP method)")
    qr_code_url: Optional[str] = Field(None, description="QR code URL (for TOTP method)")
    backup_codes: List[str] = Field([], description="Backup codes")
    method: str


class MFAVerifyRequest(BaseSchema):
    """Schema for MFA verification."""
    code: str = Field(..., min_length=6, max_length=8, description="MFA verification code")
    method: Optional[str] = Field("totp", description="MFA method used")


# Forward reference resolution
TokenResponse.update_forward_refs()
OrganizationMembershipResponse.update_forward_refs()
UserProfile.update_forward_refs()