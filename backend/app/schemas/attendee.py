"""
Attendee Pydantic schemas for request/response models.

This module defines all the Pydantic models for attendee management,
# amazonq-ignore-next-line
including registration, check-in/out, and attendance tracking.
"""

from dataclasses import field
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, EmailStr, Field, field_validator, validator
from enum import Enum
from decimal import Decimal


class RegistrationStatus(str, Enum):
    """Registration status enumeration."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    WAITLIST = "waitlist"
    NO_SHOW = "no_show"


class AttendanceStatus(str, Enum):
    """Attendance status enumeration."""
    NOT_ATTENDED = "not_attended"
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"
    PARTIAL = "partial"


class PaymentStatus(str, Enum):
    """Payment status enumeration."""
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


class RegistrationSource(str, Enum):
    """Registration source enumeration."""
    WEB = "web"
    API = "api"
    IMPORT = "import"
    ADMIN = "admin"
    MOBILE = "mobile"


# Base schemas
class AttendeeBase(BaseModel):
    """Base attendee schema with common fields."""
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    email: EmailStr = Field(..., description="Email address")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    
    # Organization info
    company: Optional[str] = Field(None, max_length=200, description="Company/Organization")
    job_title: Optional[str] = Field(None, max_length=200, description="Job title")
    
    # Special requirements
    dietary_requirements: Optional[str] = Field(None, description="Dietary requirements")
    accessibility_requirements: Optional[str] = Field(None, description="Accessibility needs")
    special_requests: Optional[str] = Field(None, description="Special requests")
    
    # Communication preferences
    email_notifications_enabled: bool = Field(True, description="Receive email notifications")
    sms_notifications_enabled: bool = Field(False, description="Receive SMS notifications")
    
    
    @field_validator('phone', mode='after')
    def validate_phone(cls, v):
        if v:
            # Basic phone number validation (remove non-digits and check length)
            digits_only = ''.join(filter(str.isdigit, v))
            if len(digits_only) < 10:
                raise ValueError('Phone number must contain at least 10 digits')
        return v


class AttendeeCreate(AttendeeBase):
    """Schema for creating a new attendee."""
    custom_fields: Optional[Dict[str, Any]] = Field(None, description="Custom registration fields")
    registration_source: RegistrationSource = RegistrationSource.WEB
    referrer: Optional[str] = Field(None, max_length=200, description="Referrer information")
    notes: Optional[str] = Field(None, description="Internal notes")
    tags: Optional[List[str]] = Field(None, description="Attendee tags")
    
    class Config:
        json_schema_extra = {
            "example": {
                "first_name": "John",
                "last_name": "Doe",
                "email": "john.doe@example.com",
                "phone": "+1-555-123-4567",
                "company": "Acme Corp",
                "job_title": "Software Engineer",
                "dietary_requirements": "Vegetarian",
                "accessibility_requirements": "Wheelchair accessible seating",
                "special_requests": "Prefer front row seating",
                "email_notifications_enabled": True,
                "sms_notifications_enabled": False,
                "custom_fields": {
                    "t_shirt_size": "Large",
                    "experience_level": "Intermediate",
                    "interests": ["AI", "Web Development"]
                },
                "registration_source": "web",
                "referrer": "Google search",
                "tags": ["VIP", "Speaker"]
            }
        }


class AttendeeUpdate(BaseModel):
    """Schema for updating attendee information."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=20)
    
    # Organization info
    company: Optional[str] = Field(None, max_length=200)
    job_title: Optional[str] = Field(None, max_length=200)
    
    # Requirements
    dietary_requirements: Optional[str] = None
    accessibility_requirements: Optional[str] = None
    special_requests: Optional[str] = None
    
    # Communication
    email_notifications_enabled: Optional[bool] = None
    sms_notifications_enabled: Optional[bool] = None
    
    # Custom fields and metadata
    custom_fields: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    
    # Status updates
    registration_status: Optional[RegistrationStatus] = None
    attendance_status: Optional[AttendanceStatus] = None


class AttendeeResponse(AttendeeBase):
    """Schema for attendee API responses."""
    id: str
    event_id: str
    
    # Registration details
    registration_status: RegistrationStatus
    registration_date: datetime
    confirmation_date: Optional[datetime]
    confirmation_token: Optional[str]
    
    # Custom fields and metadata
    custom_fields: Optional[Dict[str, Any]]
    registration_source: RegistrationSource
    referrer: Optional[str]
    notes: Optional[str]
    tags: Optional[List[str]]
    
    # Payment information
    registration_fee_paid: Decimal
    payment_status: PaymentStatus
    payment_reference: Optional[str]
    
    # Check-in information
    attendance_status: AttendanceStatus
    checked_in_at: Optional[datetime]
    checked_in_by: Optional[str]
    checked_out_at: Optional[datetime]
    checked_out_by: Optional[str]
    
    # Tickets
    ticket_number: Optional[str]
    qr_code_data: Optional[str]
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    is_active: bool
    
    # Computed properties
    full_name: str
    initials: str
    is_confirmed: bool
    is_checked_in: bool
    has_paid: bool
    
    class Config:
        from_attributes = True


class AttendeeSummary(BaseModel):
    """Lightweight attendee summary for listings."""
    id: str
    full_name: str
    email: EmailStr
    company: Optional[str]
    registration_status: RegistrationStatus
    attendance_status: AttendanceStatus
    registration_date: datetime
    ticket_number: Optional[str]
    
    class Config:
        from_attributes = True


# Bulk operations schemas
class AttendeeBulkCreate(BaseModel):
    """Schema for bulk attendee creation."""
    attendees: List[AttendeeCreate] = Field(..., min_items=1, max_items=500)
    send_confirmation_emails: bool = True
    auto_approve: bool = False
    default_status: RegistrationStatus = RegistrationStatus.PENDING
    
    class Config:
        json_schema_extra = {
            "example": {
                "attendees": [
                    {
                        "first_name": "John",
                        "last_name": "Doe", 
                        "email": "john@example.com",
                        "company": "Acme Corp"
                    },
                    {
                        "first_name": "Jane",
                        "last_name": "Smith",
                        "email": "jane@example.com",
                        "company": "Beta Inc"
                    }
                ],
                "send_confirmation_emails": True,
                "auto_approve": True,
                "default_status": "confirmed"
            }
        }


class AttendeeBulkUpdate(BaseModel):
    """Schema for bulk attendee updates."""
    attendee_ids: List[str] = Field(..., min_items=1, max_items=100)
    updates: AttendeeUpdate
    
    class Config:
        json_schema_extra = {
            "example": {
                "attendee_ids": [
                    "123e4567-e89b-12d3-a456-426614174000",
                    "987fcdeb-51a2-43d7-8765-123456789abc"
                ],
                "updates": {
                    "registration_status": "confirmed",
                    "tags": ["Early Bird"]
                }
            }
        }


class AttendeeBulkDelete(BaseModel):
    """Schema for bulk attendee deletion."""
    attendee_ids: List[str] = Field(..., min_items=1, max_items=100)
    send_cancellation_emails: bool = True
    reason: Optional[str] = Field(None, max_length=500)


# Check-in/out schemas
class AttendeeCheckIn(BaseModel):
    """Schema for attendee check-in."""
    check_in_method: str = Field("manual", description="Check-in method")
    location: Optional[str] = Field(None, description="Check-in location")
    notes: Optional[str] = Field(None, description="Check-in notes")
    device_info: Optional[Dict[str, Any]] = Field(None, description="Device information")
    
    class Config:
        json_schema_extra = {
            "example": {
                "check_in_method": "qr_code",
                "location": "Main Entrance",
                "notes": "VIP guest",
                "device_info": {
                    "device_type": "mobile",
                    "app_version": "1.2.3"
                }
            }
        }


class AttendeeCheckOut(BaseModel):
    """Schema for attendee check-out."""
    location: Optional[str] = Field(None, description="Check-out location")
    notes: Optional[str] = Field(None, description="Check-out notes")
    
    class Config:
        json_schema_extra = {
            "example": {
                "location": "Main Exit",
                "notes": "Event completed successfully"
            }
        }


class AttendeeBulkCheckIn(BaseModel):
    """Schema for bulk check-in operations."""
    attendee_ids: List[str] = Field(..., min_items=1, max_items=50)
    check_in_method: str = Field("manual", description="Check-in method")
    location: Optional[str] = Field(None, description="Check-in location")
    notes: Optional[str] = Field(None, description="Bulk check-in notes")
    
    class Config:
        json_schema_extra = {
            "example": {
                "attendee_ids": [
                    "123e4567-e89b-12d3-a456-426614174000",
                    "987fcdeb-51a2-43d7-8765-123456789abc"
                ],
                "check_in_method": "manual",
                "location": "Conference Room A",
                "notes": "Group check-in for workshop attendees"
            }
        }


# QR Code and tickets
class QRCodeScan(BaseModel):
    """Schema for QR code scan data."""
    qr_data: str = Field(..., description="QR code data content")
    scan_method: str = Field("qr_code", description="Scan method")
    device_info: Optional[Dict[str, Any]] = None
    location: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "qr_data": "{\"attendee_id\":\"123\",\"event_id\":\"456\",\"ticket_number\":\"TKT-001\"}",
                "scan_method": "camera",
                "device_info": {
                    "platform": "iOS",
                    "app_version": "1.0.0"
                },
                "location": "Main Entrance"
            }
        }


class QRCodeScanResult(BaseModel):
    """Schema for QR code scan results."""
    success: bool
    attendee: Optional[AttendeeResponse]
    message: str
    error_code: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "attendee": {
                    "id": "123e4567-e89b-12d3-a456-426614174000",
                    "full_name": "John Doe",
                    "email": "john@example.com",
                    "attendance_status": "checked_in"
                },
                "message": "Check-in successful",
                "error_code": None
            }
        }


# Analytics and reporting
class AttendeeStats(BaseModel):
    """Schema for attendee statistics."""
    total_attendees: int
    registered_attendees: int
    confirmed_attendees: int
    checked_in_attendees: int
    no_show_attendees: int
    waitlist_attendees: int
    cancelled_attendees: int
    
    # Check-in rates
    check_in_rate: float  # Percentage
    no_show_rate: float  # Percentage
    
    # Registration timeline
    registrations_by_day: Dict[str, int]  # Date string -> count
    check_ins_by_hour: Dict[str, int]  # Hour string -> count
    
    class Config:
        json_schema_extra = {
            "example": {
                "total_attendees": 150,
                "registered_attendees": 140,
                "confirmed_attendees": 135,
                "checked_in_attendees": 120,
                "no_show_attendees": 15,
                "waitlist_attendees": 10,
                "cancelled_attendees": 5,
                "check_in_rate": 88.89,
                "no_show_rate": 11.11,
                "registrations_by_day": {
                    "2023-12-01": 25,
                    "2023-12-02": 30,
                    "2023-12-03": 20
                },
                "check_ins_by_hour": {
                    "08:00": 15,
                    "09:00": 45,
                    "10:00": 35
                }
            }
        }


class AttendanceRecord(BaseModel):
    """Schema for attendance records."""
    id: str
    attendee_id: str
    event_id: str
    check_in_time: datetime
    check_out_time: Optional[datetime]
    checked_in_by: Optional[str]
    checked_out_by: Optional[str]
    check_in_method: str
    check_in_location: Optional[str]
    device_info: Optional[Dict[str, Any]]
    ip_address: Optional[str]
    notes: Optional[str]
    duration_minutes: Optional[int]
    is_still_present: bool
    
    class Config:
        from_attributes = True


# Import and export schemas
class AttendeeImport(BaseModel):
    """Schema for attendee import data."""
    csv_data: str = Field(..., description="CSV data as string")
    has_headers: bool = Field(True, description="Whether CSV has header row")
    column_mapping: Dict[str, str] = Field(..., description="Column mapping")
    auto_approve: bool = Field(False, description="Auto-approve imported attendees")
    send_emails: bool = Field(True, description="Send confirmation emails")
    
    class Config:
        json_schema_extra = {
            "example": {
                "csv_data": "Name,Email,Company\nJohn Doe,john@example.com,Acme Corp",
                "has_headers": True,
                "column_mapping": {
                    "Name": "full_name",
                    "Email": "email",
                    "Company": "company"
                },
                "auto_approve": False,
                "send_emails": True
            }
        }


class AttendeeExport(BaseModel):
    """Schema for attendee export configuration."""
    format: str = Field("csv", regex="^(csv|excel|pdf)$", description="Export format")
    fields: List[str] = Field(..., description="Fields to include in export")
    filters: Optional[Dict[str, Any]] = Field(None, description="Filters to apply")
    include_custom_fields: bool = Field(True, description="Include custom fields")
    
    class Config:
        json_schema_extra = {
            "example": {
                "format": "csv",
                "fields": ["full_name", "email", "company", "registration_status", "attendance_status"],
                "filters": {
                    "registration_status": "confirmed",
                    "attendance_status": "checked_in"
                },
                "include_custom_fields": True
            }
        }


class AttendeeImportResult(BaseModel):
    """Schema for import operation results."""
    success: bool
    total_processed: int
    successful_imports: int
    failed_imports: int
    errors: List[Dict[str, Any]]
    imported_attendee_ids: List[str]
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "total_processed": 50,
                "successful_imports": 48,
                "failed_imports": 2,
                "errors": [
                    {
                        "row": 15,
                        "error": "Invalid email format",
                        "data": {"email": "invalid-email"}
                    }
                ],
                "imported_attendee_ids": ["123e4567-e89b-12d3-a456-426614174000"]
            }
        }


# Registration forms and custom fields
class CustomFieldDefinition(BaseModel):
    """Schema for custom field definitions."""
    key: str = Field(..., regex="^[a-zA-Z][a-zA-Z0-9_]*$", description="Field key")
    label: str = Field(..., min_length=1, max_length=100, description="Field label")
    field_type: str = Field(..., regex="^(text|email|phone|number|select|multiselect|checkbox|date|textarea)$")
    required: bool = Field(False, description="Whether field is required")
    options: Optional[List[str]] = Field(None, description="Options for select fields")
    placeholder: Optional[str] = Field(None, max_length=200, description="Placeholder text")
    validation_regex: Optional[str] = Field(None, description="Validation regex pattern")
    default_value: Optional[Union[str, int, bool, List[str]]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "key": "t_shirt_size",
                "label": "T-Shirt Size",
                "field_type": "select",
                "required": True,
                "options": ["XS", "S", "M", "L", "XL", "XXL"],
                "placeholder": "Select your size"
            }
        }


class RegistrationForm(BaseModel):
    """Schema for event registration forms."""
    event_id: str
    fields: List[CustomFieldDefinition]
    terms_and_conditions: Optional[str] = None
    privacy_policy: Optional[str] = None
    confirmation_message: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "event_id": "123e4567-e89b-12d3-a456-426614174000",
                "fields": [
                    {
                        "key": "experience_level",
                        "label": "Experience Level",
                        "field_type": "select",
                        "required": True,
                        "options": ["Beginner", "Intermediate", "Advanced"]
                    }
                ],
                "terms_and_conditions": "By registering, you agree to our terms...",
                "confirmation_message": "Thank you for registering!"
            }
        }


# Email and communication schemas
class AttendeeEmail(BaseModel):
    """Schema for sending emails to attendees."""
    subject: str = Field(..., min_length=1, max_length=200, description="Email subject")
    message: str = Field(..., min_length=1, description="Email message")
    recipient_ids: Optional[List[str]] = Field(None, description="Specific attendee IDs")
    filters: Optional[Dict[str, Any]] = Field(None, description="Filters for recipients")
    send_to_all: bool = Field(False, description="Send to all event attendees")
    template_id: Optional[str] = Field(None, description="Email template ID")
    
    class Config:
        json_schema_extra = {
            "example": {
                "subject": "Event Update: Important Information",
                "message": "Dear attendees, we have an important update about the event...",
                "filters": {
                    "registration_status": "confirmed"
                },
                "send_to_all": False,
                "template_id": "event-update"
            }
        }


class AttendeeNotification(BaseModel):
    """Schema for attendee notifications."""
    type: str = Field(..., regex="^(email|sms|push)$", description="Notification type")
    title: str = Field(..., max_length=100, description="Notification title")
    message: str = Field(..., description="Notification message")
    scheduled_for: Optional[datetime] = Field(None, description="Schedule notification")
    recipient_ids: Optional[List[str]] = None
    filters: Optional[Dict[str, Any]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "email",
                "title": "Event Reminder",
                "message": "Don't forget about the event tomorrow at 9 AM!",
                "scheduled_for": "2023-12-15T08:00:00Z",
                "filters": {
                    "registration_status": "confirmed",
                    "attendance_status": "not_attended"
                }
            }
        }


# List and pagination schemas
class AttendeeListResponse(BaseModel):
    """Response schema for attendee list endpoints."""
    attendees: List[AttendeeSummary]
    total: int
    page: int
    per_page: int
    pages: int
    filters_applied: Optional[Dict[str, Any]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "attendees": [],
                "total": 150,
                "page": 1,
                "per_page": 20,
                "pages": 8,
                "filters_applied": {
                    "registration_status": "confirmed"
                }
            }
        }


class AttendeeSearchFilters(BaseModel):
    """Schema for attendee search and filtering."""
    search: Optional[str] = Field(None, description="Search term")
    registration_status: Optional[RegistrationStatus] = None
    attendance_status: Optional[AttendanceStatus] = None
    payment_status: Optional[PaymentStatus] = None
    company: Optional[str] = None
    tags: Optional[List[str]] = None
    registered_after: Optional[datetime] = None
    registered_before: Optional[datetime] = None
    checked_in_after: Optional[datetime] = None
    checked_in_before: Optional[datetime] = None
    has_dietary_requirements: Optional[bool] = None
    has_accessibility_requirements: Optional[bool] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "search": "john",
                "registration_status": "confirmed",
                "attendance_status": "checked_in",
                "company": "Acme",
                "tags": ["VIP", "Speaker"],
                "registered_after": "2023-12-01T00:00:00Z",
                "has_dietary_requirements": True
            }
        }


# Validation and confirmation schemas
class AttendeeConfirmation(BaseModel):
    """Schema for attendee confirmation."""
    confirmation_token: str = Field(..., description="Confirmation token from email")
    
    class Config:
        json_schema_extra = {
            "example": {
                "confirmation_token": "abc123def456ghi789"
            }
        }


class AttendeeResendConfirmation(BaseModel):
    """Schema for resending confirmation emails."""
    attendee_ids: List[str] = Field(..., min_items=1, max_items=50)
    custom_message: Optional[str] = Field(None, max_length=500)
    
    class Config:
        json_schema_extra = {
            "example": {
                "attendee_ids": ["123e4567-e89b-12d3-a456-426614174000"],
                "custom_message": "Please confirm your attendance by clicking the link below."
            }
        }