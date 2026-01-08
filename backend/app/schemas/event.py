"""
Pydantic schemas for Event and Attendee API endpoints.

This module defines request/response models for event management and attendee operations.
"""

import uuid
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Union
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, EmailStr, validator, root_validator,model_validator,field_validator

from app.models.event import EventStatus, EventType, RegistrationStatus, AttendanceStatus
from app.schemas.user import BaseSchema


# Enums for new features
class ExportFormat(str, Enum):
    """Export format enumeration."""
    CSV = "csv"
    EXCEL = "excel"
    PDF = "pdf"
    JSON = "json"


class ReportType(str, Enum):
    """Report type enumeration."""
    REGISTRATION_SUMMARY = "registration_summary"
    ATTENDANCE_REPORT = "attendance_report"
    CHECK_IN_LOG = "check_in_log"
    REVENUE_REPORT = "revenue_report"
    CUSTOM_FIELDS_REPORT = "custom_fields_report"
    EVENT_ANALYTICS = "event_analytics"


class AnalyticsMetric(str, Enum):
    """Analytics metric enumeration."""
    REGISTRATIONS = "registrations"
    ATTENDANCE = "attendance"
    REVENUE = "revenue"
    ENGAGEMENT = "engagement"
    DEMOGRAPHICS = "demographics"
    CONVERSION = "conversion"


class TimeRange(str, Enum):
    """Time range enumeration for analytics."""
    TODAY = "today"
    YESTERDAY = "yesterday"
    THIS_WEEK = "this_week"
    LAST_WEEK = "last_week"
    THIS_MONTH = "this_month"
    LAST_MONTH = "last_month"
    THIS_QUARTER = "this_quarter"
    LAST_QUARTER = "last_quarter"
    THIS_YEAR = "this_year"
    LAST_YEAR = "last_year"
    CUSTOM = "custom"


# Event Schemas
class EventBase(BaseSchema):
    """Base event schema."""
    name: str = Field(..., min_length=1, max_length=200, description="Event name")
    description: Optional[str] = Field(None, description="Event description")
    short_description: Optional[str] = Field(None, max_length=500, description="Short description")
    event_type: EventType = Field(EventType.OTHER, description="Type of event")
    
    # Date and time
    start_datetime: datetime = Field(..., description="Event start date and time")
    end_datetime: datetime = Field(..., description="Event end date and time")
    timezone: str = Field("UTC", max_length=50, description="Event timezone")
    
    # Registration period
    registration_start_date: Optional[datetime] = Field(None, description="Registration opens")
    registration_end_date: Optional[datetime] = Field(None, description="Registration closes")
    
    
    @field_validator('end_datetime', mode='after')
    def validate_end_after_start(cls, v, values):
        if 'start_datetime' in values and v <= values['start_datetime']:
            raise ValueError('End datetime must be after start datetime')
        return v
    
    
    @field_validator('registration_end_date', mode='after')
    def validate_registration_end(cls, v, values):
        if v and 'start_datetime' in values and v > values['start_datetime']:
            raise ValueError('Registration must close before event starts')
        return v


class EventLocation(BaseSchema):
    """Event location schema."""
    is_virtual: bool = Field(False, description="Whether event is virtual")
    venue_name: Optional[str] = Field(None, max_length=200, description="Venue name")
    venue_address: Optional[str] = Field(None, description="Venue address")
    venue_city: Optional[str] = Field(None, max_length=100, description="City")
    venue_state: Optional[str] = Field(None, max_length=100, description="State/Province")
    venue_country: Optional[str] = Field(None, max_length=2, description="Country code")
    venue_postal_code: Optional[str] = Field(None, max_length=20, description="Postal code")
    
    # Virtual meeting details
    virtual_meeting_url: Optional[str] = Field(None, max_length=500, description="Meeting URL")
    virtual_meeting_id: Optional[str] = Field(None, max_length=100, description="Meeting ID")
    virtual_meeting_password: Optional[str] = Field(None, max_length=100, description="Meeting password")


class EventCapacity(BaseSchema):
    """Event capacity schema."""
    max_attendees: Optional[int] = Field(None, ge=1, description="Maximum attendees (null = unlimited)")
    waitlist_enabled: bool = Field(False, description="Enable waitlist when full")
    max_waitlist: Optional[int] = Field(None, ge=0, description="Maximum waitlist size")


class EventRegistration(BaseSchema):
    """Event registration settings schema."""
    requires_approval: bool = Field(False, description="Require approval for registration")
    allow_guest_registration: bool = Field(True, description="Allow registration without account")
    registration_fields: Optional[Dict[str, Any]] = Field(None, description="Custom registration fields")


class EventPricing(BaseSchema):
    """Event pricing schema."""
    is_free: bool = Field(True, description="Whether event is free")
    price: Optional[Decimal] = Field(None, ge=0, description="Event price")
    currency: str = Field("USD", max_length=3, description="Currency code")
    
    @model_validator(mode="after")
    def validate_pricing(cls, values):
        is_free = values.get('is_free', True)
        price = values.get('price')
        
        if not is_free and (price is None or price <= 0):
            raise ValueError('Price must be provided and greater than 0 for paid events')
        
        if is_free:
            values['price'] = None
        
        return values


class EventSettings(BaseSchema):
    """Event settings schema."""
    qr_code_enabled: bool = Field(True, description="Enable QR codes for check-in")
    check_in_enabled: bool = Field(True, description="Enable check-in functionality")
    check_out_enabled: bool = Field(False, description="Enable check-out functionality")
    
    # Custom settings
    email_templates: Optional[Dict[str, Any]] = Field(None, description="Custom email templates")
    settings: Optional[Dict[str, Any]] = Field(None, description="Additional settings")


class EventCreate(EventBase, EventLocation, EventCapacity, EventRegistration, EventPricing, EventSettings):
    """Schema for creating an event."""
    
    # Media
    banner_image_url: Optional[str] = Field(None, max_length=500, description="Banner image URL")
    thumbnail_image_url: Optional[str] = Field(None, max_length=500, description="Thumbnail URL")
    
    # Content
    agenda: Optional[List[Dict[str, Any]]] = Field(None, description="Event agenda")
    speakers: Optional[List[Dict[str, Any]]] = Field(None, description="Event speakers")
    tags: Optional[List[str]] = Field(None, description="Event tags")


class EventUpdate(BaseSchema):
    """Schema for updating an event."""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    short_description: Optional[str] = Field(None, max_length=500)
    event_type: Optional[EventType] = None
    status: Optional[EventStatus] = None
    
    # Date and time
    start_datetime: Optional[datetime] = None
    end_datetime: Optional[datetime] = None
    timezone: Optional[str] = Field(None, max_length=50)
    registration_start_date: Optional[datetime] = None
    registration_end_date: Optional[datetime] = None
    
    # Location
    is_virtual: Optional[bool] = None
    venue_name: Optional[str] = Field(None, max_length=200)
    venue_address: Optional[str] = None
    venue_city: Optional[str] = Field(None, max_length=100)
    venue_state: Optional[str] = Field(None, max_length=100)
    venue_country: Optional[str] = Field(None, max_length=2)
    venue_postal_code: Optional[str] = Field(None, max_length=20)
    virtual_meeting_url: Optional[str] = Field(None, max_length=500)
    virtual_meeting_id: Optional[str] = Field(None, max_length=100)
    virtual_meeting_password: Optional[str] = Field(None, max_length=100)
    
    # Capacity
    max_attendees: Optional[int] = Field(None, ge=1)
    waitlist_enabled: Optional[bool] = None
    max_waitlist: Optional[int] = Field(None, ge=0)
    
    # Registration
    requires_approval: Optional[bool] = None
    allow_guest_registration: Optional[bool] = None
    registration_fields: Optional[Dict[str, Any]] = None
    
    # Pricing
    is_free: Optional[bool] = None
    price: Optional[Decimal] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=3)
    
    # Media and content
    banner_image_url: Optional[str] = Field(None, max_length=500)
    thumbnail_image_url: Optional[str] = Field(None, max_length=500)
    agenda: Optional[List[Dict[str, Any]]] = None
    speakers: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[str]] = None
    
    # Settings
    qr_code_enabled: Optional[bool] = None
    check_in_enabled: Optional[bool] = None
    check_out_enabled: Optional[bool] = None
    settings: Optional[Dict[str, Any]] = None


class EventResponse(EventBase, EventLocation, EventCapacity, EventRegistration, EventPricing, EventSettings):
    """Schema for event response."""
    id: uuid.UUID
    slug: str
    tenant_id: uuid.UUID
    status: EventStatus
    
    # Current stats
    current_attendee_count: int
    
    # Media
    banner_image_url: Optional[str]
    thumbnail_image_url: Optional[str]
    
    # Content
    agenda: Optional[List[Dict[str, Any]]]
    speakers: Optional[List[Dict[str, Any]]]
    tags: Optional[List[str]]
    
    # Computed properties
    is_registration_open: bool = Field(..., description="Whether registration is open")
    is_full: bool = Field(..., description="Whether event is at capacity")
    has_started: bool = Field(..., description="Whether event has started")
    has_ended: bool = Field(..., description="Whether event has ended")
    duration_minutes: int = Field(..., description="Event duration in minutes")
    available_spots: Optional[int] = Field(..., description="Number of available spots")
    
    # Audit fields
    created_at: datetime
    updated_at: datetime
    created_by: Optional[uuid.UUID]
    is_active: bool


class EventSummary(BaseSchema):
    """Simplified event schema for listings."""
    id: uuid.UUID
    name: str
    slug: str
    event_type: EventType
    status: EventStatus
    start_datetime: datetime
    end_datetime: datetime
    is_virtual: bool
    venue_name: Optional[str]
    venue_city: Optional[str]
    current_attendee_count: int
    max_attendees: Optional[int]
    is_free: bool
    price: Optional[Decimal]
    currency: str
    thumbnail_image_url: Optional[str]
    created_at: datetime


class EventStats(BaseSchema):
    """Event statistics schema."""
    total_registered: int
    confirmed_attendees: int
    checked_in_attendees: int
    no_shows: int
    waitlist_count: int
    
    # Registration analytics
    registrations_by_day: List[Dict[str, Union[str, int]]]
    registrations_by_source: Dict[str, int]
    
    # Attendance analytics
    check_ins_by_hour: List[Dict[str, Union[str, int]]]
    average_check_in_time: Optional[str]
    
    # Revenue (if paid event)
    total_revenue: Decimal
    paid_registrations: int
    pending_payments: int


# Attendee Schemas
class AttendeeBase(BaseSchema):
    """Base attendee schema."""
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    email: EmailStr = Field(..., description="Email address")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    
    # Organization info
    company: Optional[str] = Field(None, max_length=200, description="Company/Organization")
    job_title: Optional[str] = Field(None, max_length=200, description="Job title")


class AttendeeCreate(AttendeeBase):
    """Schema for creating/registering an attendee."""
    # Custom fields
    custom_fields: Optional[Dict[str, Any]] = Field(None, description="Custom registration responses")
    
    # Special requirements
    dietary_requirements: Optional[str] = Field(None, description="Dietary requirements")
    accessibility_requirements: Optional[str] = Field(None, description="Accessibility needs")
    special_requests: Optional[str] = Field(None, description="Special requests")
    
    # Communication preferences
    email_notifications_enabled: bool = Field(True, description="Email notifications")
    sms_notifications_enabled: bool = Field(False, description="SMS notifications")
    
    # Registration source
    registration_source: Optional[str] = Field("web", max_length=50, description="Registration source")
    referrer: Optional[str] = Field(None, max_length=200, description="Referrer information")


class AttendeePublicRegistration(AttendeeCreate):
    """Schema for public attendee registration (guest registration)."""
    # Terms and consent
    terms_accepted: bool = Field(..., description="Terms and conditions accepted")
    privacy_accepted: bool = Field(..., description="Privacy policy accepted")
    marketing_consent: bool = Field(False, description="Marketing communications consent")
    
    # GDPR and compliance
    data_processing_consent: bool = Field(..., description="Data processing consent")
    age_confirmation: bool = Field(..., description="Confirmation of minimum age")
    
    # Optional promotional code
    promotional_code: Optional[str] = Field(None, max_length=50, description="Promotional/discount code")
    
    # Additional guest registration fields
    emergency_contact_name: Optional[str] = Field(None, max_length=100, description="Emergency contact name")
    emergency_contact_phone: Optional[str] = Field(None, max_length=20, description="Emergency contact phone")
    
    # Waitlist preference (if event is full)
    join_waitlist_if_full: bool = Field(True, description="Join waitlist if event is full")
    
    
    @field_validator('terms_accepted', mode='after')
    def validate_terms_accepted(cls, v):
        if not v:
            raise ValueError('Terms and conditions must be accepted')
        return v
    
    
    @field_validator('privacy_accepted', mode='after')
    def validate_privacy_accepted(cls, v):
        if not v:
            raise ValueError('Privacy policy must be accepted')
        return v
    
    
    @field_validator('data_processing_consent', mode='after')
    def validate_data_processing_consent(cls, v):
        if not v:
            raise ValueError('Data processing consent must be given')
        return v
    
    
    @field_validator('age_confirmation', mode='after')
    def validate_age_confirmation(cls, v):
        if not v:
            raise ValueError('Age confirmation must be provided')
        return v


class AttendeeUpdate(BaseSchema):
    """Schema for updating an attendee."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=20)
    company: Optional[str] = Field(None, max_length=200)
    job_title: Optional[str] = Field(None, max_length=200)
    
    # Requirements
    dietary_requirements: Optional[str] = None
    accessibility_requirements: Optional[str] = None
    special_requests: Optional[str] = None
    
    # Preferences
    email_notifications_enabled: Optional[bool] = None
    sms_notifications_enabled: Optional[bool] = None
    
    # Status updates (admin only)
    registration_status: Optional[RegistrationStatus] = None
    attendance_status: Optional[AttendanceStatus] = None
    
    # Custom fields
    custom_fields: Optional[Dict[str, Any]] = None
    
    # Notes (admin only)
    notes: Optional[str] = None
    tags: Optional[List[str]] = None


class AttendeeResponse(AttendeeBase):
    """Schema for attendee response."""
    id: uuid.UUID
    event_id: uuid.UUID
    tenant_id: uuid.UUID
    
    # Registration details
    registration_status: RegistrationStatus
    registration_date: datetime
    confirmation_date: Optional[datetime]
    
    # Custom fields
    custom_fields: Optional[Dict[str, Any]]
    
    # Requirements
    dietary_requirements: Optional[str]
    accessibility_requirements: Optional[str]
    special_requests: Optional[str]
    
    # Registration info
    registration_source: str
    referrer: Optional[str]
    
    # Payment info
    registration_fee_paid: Decimal
    payment_status: str
    payment_reference: Optional[str]
    
    # Attendance
    attendance_status: AttendanceStatus
    checked_in_at: Optional[datetime]
    checked_out_at: Optional[datetime]
    
    # Ticket info
    ticket_number: Optional[str]
    qr_code_data: Optional[str]
    
    # Preferences
    email_notifications_enabled: bool
    sms_notifications_enabled: bool
    
    # Admin fields
    notes: Optional[str]
    tags: Optional[List[str]]
    
    # Computed properties
    full_name: str = Field(..., description="Full name")
    is_confirmed: bool = Field(..., description="Registration confirmed")
    is_checked_in: bool = Field(..., description="Attendee checked in")
    has_paid: bool = Field(..., description="Payment completed")
    
    # Audit fields
    created_at: datetime
    updated_at: datetime
    is_active: bool


class AttendeeSummary(BaseSchema):
    """Simplified attendee schema for listings."""
    id: uuid.UUID
    first_name: str
    last_name: str
    email: EmailStr
    company: Optional[str]
    registration_status: RegistrationStatus
    attendance_status: AttendanceStatus
    ticket_number: Optional[str]
    registration_date: datetime
    checked_in_at: Optional[datetime]


class AttendeeCheckIn(BaseSchema):
    """Schema for attendee check-in."""
    check_in_method: str = Field("manual", description="Check-in method")
    location: Optional[str] = Field(None, max_length=200, description="Check-in location")
    notes: Optional[str] = Field(None, description="Check-in notes")


class AttendeeCheckOut(BaseSchema):
    """Schema for attendee check-out."""
    location: Optional[str] = Field(None, max_length=200, description="Check-out location")
    notes: Optional[str] = Field(None, description="Check-out notes")


# Bulk Operations Schemas - Enhanced
class BulkAttendeeCreateRequest(BaseSchema):
    """Schema for bulk attendee creation."""
    attendees: List[AttendeeCreate] = Field(
        ..., 
        min_items=1, 
        max_items=1000, 
        description="List of attendees to create (max 1000)"
    )
    send_confirmation_emails: bool = Field(True, description="Send confirmation emails")
    auto_approve: bool = Field(False, description="Auto-approve registrations")
    default_registration_source: str = Field("bulk_import", description="Default registration source")
    skip_duplicates: bool = Field(True, description="Skip attendees with duplicate emails")
    update_existing: bool = Field(False, description="Update existing attendees instead of skipping")
    
    
    @field_validator('attendees', mode='after')
    def validate_unique_emails(cls, v):
        emails = [attendee.email.lower() for attendee in v]
        if len(emails) != len(set(emails)):
            raise ValueError('Duplicate email addresses found in attendee list')
        return v


# Alias for backward compatibility
BulkAttendeeImport = BulkAttendeeCreateRequest

# Import BulkCheckIn from attendance schemas
from app.schemas.attendance import BulkCheckInRequest
BulkCheckIn = BulkCheckInRequest


class BulkAttendeeResponse(BaseSchema):
    """Schema for bulk attendee operation response."""
    total_processed: int
    successful_count: int
    failed_count: int
    skipped_count: int
    updated_count: int
    
    # Detailed results
    successful: List[AttendeeResponse] = []
    failed: List[Dict[str, Any]] = []  # Contains email, error message, and original data
    skipped: List[Dict[str, Any]] = []  # Contains email and reason for skipping
    updated: List[AttendeeResponse] = []
    
    # Summary information
    processing_time_ms: int
    errors: List[str] = []
    warnings: List[str] = []
    
    # Statistics
    statistics: Dict[str, int] = {}  # Additional processing stats


class AttendeeImportRequest(BaseSchema):
    """Schema for attendee import from file."""
    file_format: ExportFormat = Field(..., description="File format (csv, excel, json)")
    mapping: Dict[str, str] = Field(..., description="Field mapping (csv_column -> attendee_field)")
    
    # Import options
    has_header: bool = Field(True, description="File has header row")
    skip_empty_rows: bool = Field(True, description="Skip empty rows")
    skip_duplicates: bool = Field(True, description="Skip duplicate emails")
    update_existing: bool = Field(False, description="Update existing attendees")
    
    # Processing options
    send_confirmation_emails: bool = Field(True, description="Send confirmation emails")
    auto_approve: bool = Field(False, description="Auto-approve registrations")
    default_registration_source: str = Field("file_import", description="Registration source")
    
    # Validation options
    validate_emails: bool = Field(True, description="Validate email formats")
    validate_phone_numbers: bool = Field(False, description="Validate phone number formats")
    validate_required_fields: bool = Field(True, description="Validate required fields")
    
    # Default values for missing fields
    default_values: Optional[Dict[str, Any]] = Field(None, description="Default values for missing fields")


class AttendeeImportResponse(BaseSchema):
    """Schema for attendee import response."""
    import_id: uuid.UUID = Field(..., description="Unique import ID for tracking")
    status: str = Field("completed", description="Import status")
    
    # File processing results
    total_rows_processed: int
    valid_rows: int
    invalid_rows: int
    
    # Attendee processing results
    attendees_created: int
    attendees_updated: int
    attendees_skipped: int
    attendees_failed: int
    
    # Detailed results
    successful_attendees: List[AttendeeSummary] = []
    failed_records: List[Dict[str, Any]] = []
    validation_errors: List[Dict[str, Any]] = []
    
    # Processing information
    processing_time_ms: int
    started_at: datetime
    completed_at: datetime
    
    # File information
    original_filename: Optional[str] = None
    file_size_bytes: Optional[int] = None
    
    # Summary and recommendations
    warnings: List[str] = []
    recommendations: List[str] = []


class AttendeeFilterRequest(BaseSchema):
    """Enhanced attendee filter request."""
    # Basic filters
    registration_status: Optional[RegistrationStatus] = None
    attendance_status: Optional[AttendanceStatus] = None
    payment_status: Optional[str] = None
    
    # Text search
    search_query: Optional[str] = Field(None, description="Search in name, email, company")
    email_contains: Optional[str] = Field(None, description="Email contains text")
    name_contains: Optional[str] = Field(None, description="Name contains text")
    company_contains: Optional[str] = Field(None, description="Company contains text")
    
    # Date filters
    registered_after: Optional[datetime] = None
    registered_before: Optional[datetime] = None
    checked_in_after: Optional[datetime] = None
    checked_in_before: Optional[datetime] = None
    
    # Boolean filters
    has_dietary_requirements: Optional[bool] = None
    has_accessibility_requirements: Optional[bool] = None
    has_special_requests: Optional[bool] = None
    email_notifications_enabled: Optional[bool] = None
    
    # List filters
    registration_sources: Optional[List[str]] = Field(None, description="Registration sources to include")
    companies: Optional[List[str]] = Field(None, description="Companies to include")
    tags: Optional[List[str]] = Field(None, description="Tags to include (any match)")
    tags_all: Optional[List[str]] = Field(None, description="Tags to include (all match)")
    
    # Custom field filters
    custom_field_filters: Optional[Dict[str, Any]] = Field(None, description="Custom field filters")
    
    # Sorting
    sort_by: Optional[str] = Field("registration_date", description="Field to sort by")
    sort_order: Optional[str] = Field("desc", description="Sort order (asc/desc)")
    
    # Pagination (inherited from base pagination, but included here for completeness)
    page: int = Field(1, ge=1, description="Page number")
    size: int = Field(50, ge=1, le=1000, description="Items per page")


class AttendeeListResponse(BaseSchema):
    """Enhanced attendee list response."""
    items: List[AttendeeSummary]
    total: int
    page: int
    size: int
    pages: int
    
    # Filter summary
    applied_filters: Dict[str, Any] = Field({}, description="Applied filters summary")
    
    # Statistics for current filter
    filter_stats: Dict[str, int] = Field({}, description="Statistics for filtered results")
    
    # Quick actions available
    available_actions: List[str] = Field([], description="Available bulk actions for current selection")


class AttendeeExportRequest(BaseSchema):
    """Schema for attendee export request."""
    format: ExportFormat = Field(ExportFormat.CSV, description="Export format")
    
    # Export scope
    export_all: bool = Field(True, description="Export all attendees vs filtered")
    attendee_ids: Optional[List[uuid.UUID]] = Field(None, description="Specific attendee IDs to export")
    
    # Apply filters (if not export_all)
    filters: Optional[AttendeeFilterRequest] = Field(None, description="Filters to apply")
    
    # Field selection
    include_fields: Optional[List[str]] = Field(None, description="Specific fields to include")
    exclude_fields: Optional[List[str]] = Field(None, description="Fields to exclude")
    include_custom_fields: bool = Field(True, description="Include custom registration fields")
    include_audit_fields: bool = Field(False, description="Include audit fields (created_at, etc.)")
    
    # Export options
    filename: Optional[str] = Field(None, description="Custom filename (without extension)")
    include_header: bool = Field(True, description="Include header row")
    date_format: str = Field("%Y-%m-%d %H:%M:%S", description="Date format string")
    
    # Grouping and sorting
    group_by: Optional[str] = Field(None, description="Group results by field")
    sort_by: str = Field("registration_date", description="Sort by field")
    sort_order: str = Field("asc", description="Sort order")
    
    # Email delivery options
    email_export: bool = Field(False, description="Email export file instead of download")
    recipient_email: Optional[EmailStr] = Field(None, description="Email recipient (if email_export=True)")


class AttendeeExportResponse(BaseSchema):
    """Schema for attendee export response."""
    export_id: uuid.UUID = Field(..., description="Unique export ID")
    status: str = Field("completed", description="Export status")
    
    # File information
    filename: str = Field(..., description="Generated filename")
    file_url: Optional[str] = Field(None, description="Download URL (if available)")
    file_size_bytes: int = Field(..., description="File size in bytes")
    format: ExportFormat = Field(..., description="Export format")
    
    # Export statistics
    total_records: int = Field(..., description="Total records exported")
    included_fields: List[str] = Field(..., description="Fields included in export")
    
    # Processing information
    processing_time_ms: int
    created_at: datetime
    expires_at: datetime = Field(..., description="When download link expires")
    
    # Email delivery (if applicable)
    email_sent: bool = Field(False, description="Whether export was emailed")
    recipient_email: Optional[str] = Field(None, description="Email recipient")


class AttendeeStatsResponse(BaseSchema):
    """Enhanced attendee statistics response."""
    # Basic counts
    total_attendees: int
    confirmed_attendees: int
    pending_attendees: int
    cancelled_attendees: int
    waitlisted_attendees: int
    
    # Attendance statistics
    checked_in_count: int
    checked_out_count: int
    no_show_count: int
    attendance_rate: float = Field(..., description="Percentage of confirmed attendees who checked in")
    
    # Registration trends
    registrations_by_day: List[Dict[str, Union[str, int]]] = []
    registrations_by_week: List[Dict[str, Union[str, int]]] = []
    registrations_by_source: Dict[str, int] = {}
    
    # Demographics
    attendees_by_company: List[Dict[str, Union[str, int]]] = []
    top_companies: List[Dict[str, Union[str, int]]] = []
    attendees_by_job_title: List[Dict[str, Union[str, int]]] = []
    
    # Geographic distribution (if available)
    attendees_by_country: Dict[str, int] = {}
    attendees_by_state: Dict[str, int] = {}
    attendees_by_city: Dict[str, int] = {}
    
    # Special requirements
    dietary_requirements_count: int
    accessibility_requirements_count: int
    special_requests_count: int
    
    # Communication preferences
    email_notifications_enabled_count: int
    sms_notifications_enabled_count: int
    
    # Payment statistics (if applicable)
    paid_attendees: int
    unpaid_attendees: int
    total_revenue: Decimal
    average_ticket_price: Decimal
    
    # Custom field statistics
    custom_field_stats: Dict[str, Any] = {}
    
    # Time-based analysis
    peak_registration_day: Optional[str] = Field(None, description="Day with most registrations")
    peak_registration_hour: Optional[str] = Field(None, description="Hour with most registrations")
    average_days_before_event: Optional[float] = Field(None, description="Average days between registration and event")
    
    # Engagement metrics
    email_open_rate: Optional[float] = Field(None, description="Email open rate percentage")
    email_click_rate: Optional[float] = Field(None, description="Email click rate percentage")
    
    # Updated timestamp
    calculated_at: datetime = Field(..., description="When statistics were calculated")


# Reports and Analytics Schemas
class ReportGenerationRequest(BaseSchema):
    """Schema for report generation request."""
    report_type: ReportType = Field(..., description="Type of report to generate")
    
    # Scope and filters
    event_ids: Optional[List[uuid.UUID]] = Field(None, description="Specific events to include")
    include_all_events: bool = Field(False, description="Include all organization events")
    
    # Date range
    date_range: Optional[TimeRange] = Field(None, description="Predefined date range")
    start_date: Optional[datetime] = Field(None, description="Custom start date")
    end_date: Optional[datetime] = Field(None, description="Custom end date")
    
    # Report customization
    format: ExportFormat = Field(ExportFormat.PDF, description="Report format")
    include_charts: bool = Field(True, description="Include charts and visualizations")
    include_raw_data: bool = Field(False, description="Include raw data tables")
    include_summary: bool = Field(True, description="Include executive summary")
    
    # Specific report options
    group_by: Optional[List[str]] = Field(None, description="Group data by fields")
    metrics: Optional[List[str]] = Field(None, description="Specific metrics to include")
    breakdown_by: Optional[str] = Field(None, description="Breakdown dimension")
    
    # Customization
    title: Optional[str] = Field(None, description="Custom report title")
    subtitle: Optional[str] = Field(None, description="Custom report subtitle")
    logo_url: Optional[str] = Field(None, description="Custom logo URL")
    brand_colors: Optional[Dict[str, str]] = Field(None, description="Custom brand colors")
    
    # Delivery options
    email_delivery: bool = Field(False, description="Email report instead of download")
    recipients: Optional[List[EmailStr]] = Field(None, description="Email recipients")
    schedule_delivery: Optional[datetime] = Field(None, description="Schedule report for later delivery")
    
    
    @field_validator('end_date', mode='after')
    def validate_date_range(cls, v, info):
        start_date = info.data.get('start_date')
        if start_date and v and v <= start_date:
            raise ValueError('End date must be after start date')
        return v


class ReportGenerationResponse(BaseSchema):
    """Schema for report generation response."""
    report_id: uuid.UUID = Field(..., description="Unique report ID")
    status: str = Field("processing", description="Report generation status")
    
    # Report information
    report_type: ReportType
    title: str
    format: ExportFormat
    
    # File information (when completed)
    filename: Optional[str] = None
    file_url: Optional[str] = None
    file_size_bytes: Optional[int] = None
    
    # Processing information
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    processing_time_ms: Optional[int] = None
    
    # Report metadata
    total_pages: Optional[int] = None
    total_records: Optional[int] = None
    included_events: List[uuid.UUID] = []
    
    # Delivery information
    email_sent: bool = False
    recipients: List[str] = []
    
    # Error information (if failed)
    error_message: Optional[str] = None
    retry_count: int = 0


class AnalyticsRequest(BaseSchema):
    """Schema for analytics data request."""
    metrics: List[AnalyticsMetric] = Field(..., description="Metrics to retrieve")
    
    # Scope
    event_ids: Optional[List[uuid.UUID]] = Field(None, description="Specific events to analyze")
    include_all_events: bool = Field(False, description="Include all organization events")
    
    # Time range
    time_range: Optional[TimeRange] = Field(None, description="Predefined time range")
    start_date: Optional[datetime] = Field(None, description="Custom start date")
    end_date: Optional[datetime] = Field(None, description="Custom end date")
    
    # Granularity
    granularity: str = Field("day", description="Data granularity (hour, day, week, month)")
    
    # Grouping and filtering
    group_by: Optional[List[str]] = Field(None, description="Group results by dimensions")
    filters: Optional[Dict[str, Any]] = Field(None, description="Additional filters")
    
    # Comparison
    compare_to_previous: bool = Field(False, description="Compare to previous period")
    benchmark_against: Optional[str] = Field(None, description="Benchmark comparison type")
    
    # Format options
    include_trends: bool = Field(True, description="Include trend analysis")
    include_forecasting: bool = Field(False, description="Include basic forecasting")
    include_percentiles: bool = Field(False, description="Include percentile analysis")


class AnalyticsResponse(BaseSchema):
    """Schema for analytics response."""
    # Request metadata
    requested_metrics: List[AnalyticsMetric]
    time_range: Dict[str, Any]
    granularity: str
    
    # Data points
    data: List[Dict[str, Any]] = Field(..., description="Analytics data points")
    
    # Summary statistics
    summary: Dict[str, Any] = Field(..., description="Summary statistics")
    
    # Trends and insights
    trends: Optional[Dict[str, Any]] = Field(None, description="Trend analysis")
    insights: List[str] = Field([], description="Key insights and observations")
    
    # Comparison data (if requested)
    comparison: Optional[Dict[str, Any]] = Field(None, description="Comparison to previous period")
    benchmark: Optional[Dict[str, Any]] = Field(None, description="Benchmark comparison")
    
    # Forecasting (if requested)
    forecast: Optional[List[Dict[str, Any]]] = Field(None, description="Forecast data points")
    
    # Metadata
    total_events: int
    total_data_points: int
    calculated_at: datetime
    cache_expires_at: Optional[datetime] = None


class DashboardStatsResponse(BaseSchema):
    """Schema for dashboard statistics response."""
    # Quick stats
    total_events: int
    active_events: int
    upcoming_events: int
    completed_events: int
    
    # Attendee stats
    total_attendees: int
    total_checked_in: int
    total_registrations_today: int
    total_check_ins_today: int
    
    # Revenue stats (if applicable)
    total_revenue: Decimal
    revenue_this_month: Decimal
    average_ticket_price: Decimal
    
    # Recent activity
    recent_registrations: List[Dict[str, Any]] = Field([], description="Recent registrations")
    recent_events: List[EventSummary] = Field([], description="Recently created events")
    recent_check_ins: List[Dict[str, Any]] = Field([], description="Recent check-ins")
    
    # Trending data
    registration_trend: List[Dict[str, Union[str, int]]] = Field([], description="Registration trend (last 30 days)")
    event_performance: List[Dict[str, Any]] = Field([], description="Top performing events")
    
    # Upcoming deadlines
    upcoming_events_week: List[EventSummary] = Field([], description="Events starting this week")
    registration_closing_soon: List[EventSummary] = Field([], description="Events with registration closing soon")
    
    # Alerts and notifications
    low_attendance_events: List[EventSummary] = Field([], description="Events with low registration")
    capacity_warnings: List[EventSummary] = Field([], description="Events nearing capacity")
    
    # Growth metrics
    attendee_growth_rate: float = Field(0.0, description="Monthly attendee growth rate percentage")
    event_growth_rate: float = Field(0.0, description="Monthly event creation growth rate percentage")
    
    # Engagement metrics
    average_attendance_rate: float = Field(0.0, description="Average attendance rate across all events")
    email_engagement_rate: float = Field(0.0, description="Average email engagement rate")
    
    # Organization health
    active_users_count: int = Field(0, description="Active users in the organization")
    subscription_status: str = Field("", description="Subscription status")
    subscription_days_remaining: Optional[int] = Field(None, description="Days until subscription expires")
    
    # System alerts
    system_alerts: List[Dict[str, Any]] = Field([], description="System alerts and warnings")
    
    # Last updated
    last_updated: datetime = Field(..., description="When dashboard data was last updated")


# Search and Filter Schemas - Enhanced
class EventFilter(BaseSchema):
    """Enhanced event filter schema."""
    status: Optional[EventStatus] = None
    event_type: Optional[EventType] = None
    is_virtual: Optional[bool] = None
    is_free: Optional[bool] = None
    
    # Date filters
    start_date_after: Optional[datetime] = None
    start_date_before: Optional[datetime] = None
    end_date_after: Optional[datetime] = None
    end_date_before: Optional[datetime] = None
    
    # Location filters
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    venue_name: Optional[str] = None
    
    # Capacity filters
    min_attendees: Optional[int] = Field(None, ge=0)
    max_attendees: Optional[int] = Field(None, ge=0)
    has_available_spots: Optional[bool] = None
    is_full: Optional[bool] = None
    
    # Content filters
    tags: Optional[List[str]] = None
    has_agenda: Optional[bool] = None
    has_speakers: Optional[bool] = None
    
    # Text search
    search_query: Optional[str] = Field(None, description="Search in name, description")
    
    # Creator filters
    created_by: Optional[uuid.UUID] = None
    created_after: Optional[datetime] = None
    created_before: Optional[datetime] = None


# API Response Schemas - Enhanced
class PaginatedEvents(BaseSchema):
    """Paginated events response."""
    items: List[EventSummary]
    total: int
    page: int
    size: int
    pages: int
    
    # Filter summary
    applied_filters: Dict[str, Any] = {}
    filter_stats: Dict[str, int] = {}


class PaginatedAttendees(BaseSchema):
    """Paginated attendees response."""
    items: List[AttendeeSummary]
    total: int
    page: int
    size: int
    pages: int
    
    # Filter summary
    applied_filters: Dict[str, Any] = {}
    filter_stats: Dict[str, int] = {}


# Registration Schemas - Enhanced
class PublicEventRegistration(AttendeePublicRegistration):
    """Schema for public event registration with event context."""
    # Event-specific fields
    session_preferences: Optional[List[str]] = Field(None, description="Preferred sessions/tracks")
    workshop_selections: Optional[List[str]] = Field(None, description="Selected workshops")
    networking_interests: Optional[List[str]] = Field(None, description="Networking interests")
    
    # Social sharing consent
    photo_consent: bool = Field(False, description="Consent for photography/video")
    social_media_consent: bool = Field(False, description="Consent for social media sharing")


class RegistrationResponse(BaseSchema):
    """Schema for registration response."""
    success: bool = True
    message: str
    attendee: AttendeeResponse
    requires_approval: bool
    confirmation_email_sent: bool
    payment_required: bool
    payment_url: Optional[str] = None
    
    # Waitlist information
    is_waitlisted: bool = False
    waitlist_position: Optional[int] = None
    
    # Next steps
    next_steps: List[str] = []
    calendar_invite_sent: bool = False


class RegistrationConfirmation(BaseSchema):
    """Schema for registration confirmation."""
    token: str = Field(..., description="Confirmation token")
    redirect_url: Optional[str] = Field(None, description="Redirect URL after confirmation")


# Quick Actions Schemas
class QuickEventCreate(BaseSchema):
    """Schema for quick event creation."""
    name: str = Field(..., min_length=1, max_length=200)
    start_datetime: datetime
    end_datetime: datetime
    is_virtual: bool = False
    venue_name: Optional[str] = Field(None, max_length=200)
    max_attendees: Optional[int] = Field(None, ge=1)


class EventDuplicate(BaseSchema):
    """Schema for duplicating an event."""
    new_name: str = Field(..., min_length=1, max_length=200)
    new_start_datetime: datetime
    new_end_datetime: datetime
    copy_attendees: bool = Field(False, description="Copy attendees from original event")
    copy_settings: bool = Field(True, description="Copy event settings")
    copy_content: bool = Field(True, description="Copy agenda, speakers, etc.")


# Bulk Operations for Events
class BulkEventUpdate(BaseSchema):
    """Schema for bulk event updates."""
    event_ids: List[uuid.UUID] = Field(..., max_items=100, description="Event IDs to update")
    status: Optional[EventStatus] = None
    tags: Optional[List[str]] = None
    settings: Optional[Dict[str, Any]] = None


class BulkEventResponse(BaseSchema):
    """Schema for bulk event operation response."""
    total_processed: int
    successful_count: int
    failed_count: int
    
    successful: List[uuid.UUID] = []
    failed: List[Dict[str, Any]] = []
    processing_time_ms: int


# Notification and Communication Schemas
class EventNotificationRequest(BaseSchema):
    """Schema for sending event notifications."""
    notification_type: str = Field(..., description="Type of notification")
    recipient_filter: Optional[AttendeeFilterRequest] = Field(None, description="Filter recipients")
    
    # Message content
    subject: str = Field(..., max_length=200, description="Email subject")
    message: str = Field(..., description="Message content")
    template_id: Optional[str] = Field(None, description="Email template ID")
    
    # Delivery options
    send_email: bool = Field(True, description="Send via email")
    send_sms: bool = Field(False, description="Send via SMS")
    schedule_delivery: Optional[datetime] = Field(None, description="Schedule for later delivery")
    
    # Personalization
    personalize: bool = Field(True, description="Personalize messages")
    include_event_details: bool = Field(True, description="Include event details")
    include_ticket_info: bool = Field(False, description="Include ticket information")


class EventNotificationResponse(BaseSchema):
    """Schema for event notification response."""
    notification_id: uuid.UUID
    status: str = "queued"
    
    # Recipients
    total_recipients: int
    email_recipients: int
    sms_recipients: int
    
    # Delivery tracking
    emails_sent: int = 0
    sms_sent: int = 0
    failed_deliveries: int = 0
    
    # Scheduling
    scheduled_for: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    
    created_at: datetime

class AttendanceResponse(BaseSchema):
    """Schema for attendance record response."""
    id: uuid.UUID = Field(..., description="Attendance record ID")
    event_id: uuid.UUID = Field(..., description="Event ID")
    attendee_id: uuid.UUID = Field(..., description="Attendee ID")
    attendee_name: str = Field(..., description="Attendee full name")
    attendee_email: str = Field(..., description="Attendee email")
    status: AttendanceStatus = Field(..., description="Attendance status")
    check_in_method: str = Field(..., description="Check-in method used")
    checked_in_at: Optional[datetime] = Field(None, description="Check-in timestamp")
    checked_out_at: Optional[datetime] = Field(None, description="Check-out timestamp")
    duration_minutes: Optional[int] = Field(None, description="Duration in minutes")
    notes: Optional[str] = Field(None, description="Attendance notes")
    checked_in_by: Optional[uuid.UUID] = Field(None, description="User who checked in attendee")
    checked_out_by: Optional[uuid.UUID] = Field(None, description="User who checked out attendee")


class PaginatedAttendanceRecords(BaseSchema):
    """Schema for paginated attendance records response."""
    items: List[AttendanceResponse] = Field(..., description="List of attendance records")
    total: int = Field(..., description="Total number of records")
    page: int = Field(..., description="Current page number")
    size: int = Field(..., description="Page size")
    pages: int = Field(..., description="Total number of pages")


class AttendanceStatistics(BaseSchema):
    """Schema for attendance statistics response."""
    total_confirmed: int = Field(..., description="Total confirmed attendees")
    total_checked_in: int = Field(..., description="Total checked-in attendees")
    total_no_shows: int = Field(..., description="Total no-shows")
    attendance_rate: float = Field(..., description="Attendance rate percentage")
    checkin_distribution: Dict[str, int] = Field(..., description="Check-in distribution by hour")
    method_distribution: Dict[str, int] = Field(..., description="Check-in method distribution")


class EventDashboardData(BaseSchema):
    """Schema for event dashboard data response."""
    event_id: uuid.UUID = Field(..., description="Event ID")
    event_name: str = Field(..., description="Event name")
    event_status: EventStatus = Field(..., description="Event status")
    registration_stats: Dict[str, Any] = Field(..., description="Registration statistics")
    attendance_stats: Optional[Dict[str, Any]] = Field(None, description="Attendance statistics")
    revenue_stats: Optional[Dict[str, Any]] = Field(None, description="Revenue statistics")
    recent_activities: List[Dict[str, Any]] = Field(default_factory=list, description="Recent activities")
    generated_at: datetime = Field(..., description="Data generation timestamp")


class BulkImportResult(BaseSchema):
    """Schema for bulk import operation results."""
    total_processed: int = Field(..., description="Total records processed")
    successful_count: int = Field(..., description="Number of successful imports")
    failed_count: int = Field(..., description="Number of failed imports")
    skipped_count: int = Field(0, description="Number of skipped records")
    
    # Detailed results
    successful: List[Dict[str, Any]] = Field(default_factory=list, description="Successfully imported records")
    failed: List[Dict[str, Any]] = Field(default_factory=list, description="Failed import records with errors")
    skipped: List[Dict[str, Any]] = Field(default_factory=list, description="Skipped records with reasons")
    
    # Processing information
    processing_time_ms: int = Field(..., description="Processing time in milliseconds")
    errors: List[str] = Field(default_factory=list, description="General processing errors")
    warnings: List[str] = Field(default_factory=list, description="Processing warnings")
    
    # Import metadata
    import_id: Optional[uuid.UUID] = Field(None, description="Unique import identifier")
    started_at: datetime = Field(..., description="Import start time")
    completed_at: datetime = Field(..., description="Import completion time")


class InvitationCreate(BaseModel):
    email: EmailStr
    role: str
    message: Optional[str] = None