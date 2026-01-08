"""Pydantic schemas for ticket management."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field,field_validator 
from uuid import UUID

# Base schemas
class TicketBase(BaseModel):
    """Base ticket schema."""
    ticket_type: str = Field(..., description="Type of ticket (general, vip, etc.)")
    valid_from: Optional[datetime] = Field(None, description="Ticket valid from datetime")
    valid_until: Optional[datetime] = Field(None, description="Ticket valid until datetime")

class TicketCreate(TicketBase):
    """Schema for creating a new ticket."""
    attendee_id: UUID = Field(..., description="ID of the attendee")
    template_id: Optional[UUID] = Field(None, description="ID of the ticket template")

class TicketUpdate(BaseModel):
    """Schema for updating a ticket."""
    is_active: Optional[bool] = Field(None, description="Whether ticket is active")
    valid_from: Optional[datetime] = Field(None, description="Ticket valid from datetime")
    valid_until: Optional[datetime] = Field(None, description="Ticket valid until datetime")

class TicketResponse(TicketBase):
    """Schema for ticket response."""
    id: UUID = Field(..., description="Ticket ID")
    attendee_id: UUID = Field(..., description="Attendee ID")
    event_id: UUID = Field(..., description="Event ID")
    ticket_number: str = Field(..., description="Unique ticket number")
    security_hash: str = Field(..., description="Security hash for QR code")
    qr_code_data: str = Field(..., description="QR code data")
    issued_at: datetime = Field(..., description="Ticket issue datetime")
    is_active: bool = Field(..., description="Whether ticket is active")
    
    # Related data
    attendee_name: Optional[str] = Field(None, description="Attendee full name")
    attendee_email: Optional[str] = Field(None, description="Attendee email")
    event_title: Optional[str] = Field(None, description="Event title")
    event_start: Optional[datetime] = Field(None, description="Event start datetime")
    event_location: Optional[str] = Field(None, description="Event location")
    template_name: Optional[str] = Field(None, description="Ticket template name")
    
    class Config:
        from_attributes = True
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat() if v else None
        }

# Ticket Template schemas
class TicketTemplateBase(BaseModel):
    """Base ticket template schema."""
    name: str = Field(..., min_length=1, max_length=100, description="Template name")
    description: Optional[str] = Field(None, max_length=500, description="Template description")
    design_config: Dict[str, Any] = Field(default_factory=dict, description="Template design configuration")
    is_default: bool = Field(False, description="Whether this is the default template")

class TicketTemplateCreate(TicketTemplateBase):
    """Schema for creating a ticket template."""
    organization_id: UUID = Field(..., description="Organization ID")

class TicketTemplateUpdate(BaseModel):
    """Schema for updating a ticket template."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    design_config: Optional[Dict[str, Any]] = None
    is_default: Optional[bool] = None
    is_active: Optional[bool] = None

class TicketTemplateResponse(TicketTemplateBase):
    """Schema for ticket template response."""
    id: UUID = Field(..., description="Template ID")
    organization_id: UUID = Field(..., description="Organization ID")
    is_active: bool = Field(..., description="Whether template is active")
    created_at: datetime = Field(..., description="Creation datetime")
    
    class Config:
        from_attributes = True
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat()
        }

# Ticket Scan Log schemas
class TicketScanLogCreate(BaseModel):
    """Schema for creating a ticket scan log entry."""
    ticket_id: UUID = Field(..., description="Ticket ID")
    scan_type: str = Field(..., description="Type of scan (check_in, check_out, validation)")
    location: Optional[str] = Field(None, max_length=200, description="Scan location")
    notes: Optional[str] = Field(None, max_length=500, description="Scan notes")
    
    
    @field_validator('scan_type', mode='after')
    def validate_scan_type(cls, v):
        allowed_types = ['check_in', 'check_out', 'validation', 'verification']
        if v not in allowed_types:
            raise ValueError(f'Scan type must be one of: {allowed_types}')
        return v

class TicketScanLogResponse(BaseModel):
    """Schema for ticket scan log response."""
    id: UUID = Field(..., description="Scan log ID")
    ticket_id: UUID = Field(..., description="Ticket ID")
    scanned_at: datetime = Field(..., description="Scan datetime")
    scan_type: str = Field(..., description="Type of scan")
    location: Optional[str] = Field(None, description="Scan location")
    scanned_by: Optional[UUID] = Field(None, description="ID of user who performed scan")
    is_valid: bool = Field(..., description="Whether scan was valid")
    notes: Optional[str] = Field(None, description="Scan notes")
    
    class Config:
        from_attributes = True
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat()
        }

# Bulk operations schemas
class BulkTicketGenerateRequest(BaseModel):
    """Schema for bulk ticket generation request."""
    attendee_ids: List[UUID] = Field(..., min_items=1, max_items=1000, description="List of attendee IDs")
    template_id: Optional[UUID] = Field(None, description="Ticket template ID")
    send_email: bool = Field(True, description="Whether to send tickets via email")
    
   
    @field_validator('attendee_ids', mode='after')
    def validate_attendee_ids(cls, v):
        if len(set(v)) != len(v):
            raise ValueError('Duplicate attendee IDs are not allowed')
        return v

class BulkTicketGenerateResponse(BaseModel):
    """Schema for bulk ticket generation response."""
    total_processed: int = Field(..., description="Total attendees processed")
    successful_count: int = Field(..., description="Number of successful generations")
    failed_count: int = Field(..., description="Number of failed generations")
    successful: List[Dict[str, Any]] = Field(default_factory=list, description="Successful generations")
    failed: List[Dict[str, Any]] = Field(default_factory=list, description="Failed generations")

# Ticket validation schemas
class TicketValidationRequest(BaseModel):
    """Schema for ticket validation request."""
    security_hash: str = Field(..., min_length=1, description="Ticket security hash")
    event_id: Optional[UUID] = Field(None, description="Event ID for validation context")

class TicketValidationResponse(BaseModel):
    """Schema for ticket validation response."""
    valid: bool = Field(..., description="Whether ticket is valid")
    reason: Optional[str] = Field(None, description="Reason if ticket is invalid")
    ticket: Optional[TicketResponse] = Field(None, description="Ticket information if valid")
    attendee: Optional[Dict[str, Any]] = Field(None, description="Attendee information if valid")
    event: Optional[Dict[str, Any]] = Field(None, description="Event information if valid")

# QR Code generation schemas
class QRCodeGenerationRequest(BaseModel):
    """Schema for QR code generation request."""
    ticket_id: UUID = Field(..., description="Ticket ID")
    style: str = Field("rounded", description="QR code style")
    size: int = Field(300, ge=100, le=1000, description="QR code size in pixels")
    include_logo: bool = Field(False, description="Whether to include logo")
    format: str = Field("png", description="Output format")
    
    
    @field_validator('style', mode='after')
    def validate_style(cls, v):
        allowed_styles = ['square', 'rounded', 'circle']
        if v not in allowed_styles:
            raise ValueError(f'Style must be one of: {allowed_styles}')
        return v
    
    
    @field_validator('format', mode='after')
    def validate_format(cls, v):
        allowed_formats = ['png', 'jpg', 'jpeg', 'svg', 'pdf']
        if v.lower() not in allowed_formats:
            raise ValueError(f'Format must be one of: {allowed_formats}')
        return v.lower()

class QRCodeGenerationResponse(BaseModel):
    """Schema for QR code generation response."""
    qr_code_url: str = Field(..., description="URL to access the QR code")
    qr_code_data: str = Field(..., description="Base64 encoded QR code data")
    format: str = Field(..., description="QR code format")
    size: int = Field(..., description="QR code size")
    expires_at: Optional[datetime] = Field(None, description="QR code expiration datetime")

# Ticket statistics schemas
class TicketStatsResponse(BaseModel):
    """Schema for ticket statistics response."""
    event_id: UUID = Field(..., description="Event ID")
    total_tickets_issued: int = Field(..., description="Total tickets issued")
    active_tickets: int = Field(..., description="Number of active tickets")
    inactive_tickets: int = Field(..., description="Number of inactive tickets")
    tickets_scanned: int = Field(..., description="Number of tickets scanned")
    unique_scans: int = Field(..., description="Number of unique ticket scans")
    last_scan_at: Optional[datetime] = Field(None, description="Last scan datetime")
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat() if v else None
        }

# Ticket delivery schemas
class TicketDeliveryRequest(BaseModel):
    """Schema for ticket delivery request."""
    ticket_ids: List[UUID] = Field(..., min_items=1, max_items=100, description="List of ticket IDs")
    delivery_method: str = Field(..., description="Delivery method")
    recipient_email: Optional[str] = Field(None, description="Recipient email for email delivery")
    recipient_phone: Optional[str] = Field(None, description="Recipient phone for SMS delivery")
    custom_message: Optional[str] = Field(None, max_length=500, description="Custom message to include")
    
    
    @field_validator('delivery_method', mode='after')
    def validate_delivery_method(cls, v):
        allowed_methods = ['email', 'sms', 'download']
        if v not in allowed_methods:
            raise ValueError(f'Delivery method must be one of: {allowed_methods}')
        return v
    
    
    @field_validator('recipient_email', mode='after')
    def validate_email(cls, v, info):
        if info.data.get('delivery_method') == 'email' and not v:
            raise ValueError('Recipient email is required for email delivery')
        if v and '@' not in v:
            raise ValueError('Invalid email format')
        return v

class TicketDeliveryResponse(BaseModel):
    """Schema for ticket delivery response."""
    delivery_id: UUID = Field(..., description="Delivery ID")
    delivery_method: str = Field(..., description="Delivery method used")
    status: str = Field(..., description="Delivery status")
    delivered_count: int = Field(..., description="Number of tickets delivered")
    failed_count: int = Field(..., description="Number of failed deliveries")
    delivered_at: datetime = Field(..., description="Delivery datetime")
    tracking_info: Optional[Dict[str, Any]] = Field(None, description="Delivery tracking information")
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat()
        }

# Advanced filtering schemas
class TicketFilterRequest(BaseModel):
    """Schema for filtering tickets."""
    event_id: Optional[UUID] = Field(None, description="Filter by event ID")
    ticket_type: Optional[str] = Field(None, description="Filter by ticket type")
    is_active: Optional[bool] = Field(None, description="Filter by active status")
    issued_after: Optional[datetime] = Field(None, description="Filter tickets issued after this date")
    issued_before: Optional[datetime] = Field(None, description="Filter tickets issued before this date")
    attendee_email: Optional[str] = Field(None, description="Filter by attendee email")
    has_been_scanned: Optional[bool] = Field(None, description="Filter by whether ticket has been scanned")
    search_query: Optional[str] = Field(None, min_length=1, max_length=100, description="Search in ticket number, attendee name, or email")

class TicketListResponse(BaseModel):
    """Schema for paginated ticket list response."""
    tickets: List[TicketResponse] = Field(default_factory=list, description="List of tickets")
    total_count: int = Field(..., description="Total number of tickets matching filter")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_next: bool = Field(..., description="Whether there are more pages")
    has_previous: bool = Field(..., description="Whether there are previous pages")

# Export schemas
class TicketExportRequest(BaseModel):
    """Schema for ticket export request."""
    event_id: Optional[UUID] = Field(None, description="Event ID to export tickets for")
    format: str = Field("csv", description="Export format")
    filters: Optional[TicketFilterRequest] = Field(None, description="Filters to apply")
    include_qr_codes: bool = Field(False, description="Whether to include QR codes in export")
    include_scan_history: bool = Field(False, description="Whether to include scan history")
    
    
    @field_validator('format', mode='after')
    def validate_format(cls, v):
        allowed_formats = ['csv', 'excel', 'pdf', 'json']
        if v.lower() not in allowed_formats:
            raise ValueError(f'Format must be one of: {allowed_formats}')
        return v.lower()

class TicketExportResponse(BaseModel):
    """Schema for ticket export response."""
    export_id: UUID = Field(..., description="Export job ID")
    format: str = Field(..., description="Export format")
    status: str = Field(..., description="Export status (pending, processing, completed, failed)")
    file_url: Optional[str] = Field(None, description="Download URL when export is complete")
    total_tickets: Optional[int] = Field(None, description="Total number of tickets in export")
    created_at: datetime = Field(..., description="Export creation datetime")
    completed_at: Optional[datetime] = Field(None, description="Export completion datetime")
    error_message: Optional[str] = Field(None, description="Error message if export failed")
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat() if v else None
        }

# Ticket analytics schemas
class TicketAnalyticsRequest(BaseModel):
    """Schema for ticket analytics request."""
    event_id: Optional[UUID] = Field(None, description="Event ID for analytics")
    organization_id: Optional[UUID] = Field(None, description="Organization ID for analytics")
    start_date: Optional[datetime] = Field(None, description="Start date for analytics period")
    end_date: Optional[datetime] = Field(None, description="End date for analytics period")
    group_by: str = Field("day", description="Group analytics by period")
    
    
    @field_validator('group_by', mode='after')
    def validate_group_by(cls, v):
        allowed_values = ['hour', 'day', 'week', 'month']
        if v not in allowed_values:
            raise ValueError(f'Group by must be one of: {allowed_values}')
        return v

class TicketAnalyticsResponse(BaseModel):
    """Schema for ticket analytics response."""
    period_data: List[Dict[str, Any]] = Field(default_factory=list, description="Analytics data by period")
    summary: Dict[str, Any] = Field(default_factory=dict, description="Summary statistics")
    ticket_type_breakdown: Dict[str, int] = Field(default_factory=dict, description="Breakdown by ticket type")
    scan_pattern_analysis: Dict[str, Any] = Field(default_factory=dict, description="Scan pattern analysis")
    generated_at: datetime = Field(..., description="Analytics generation datetime")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# Error response schemas
class TicketErrorResponse(BaseModel):
    """Schema for ticket operation error responses."""
    error_code: str = Field(..., description="Error code")
    error_message: str = Field(..., description="Human-readable error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Error timestamp")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# Webhook schemas
class TicketWebhookPayload(BaseModel):
    """Schema for ticket-related webhook payloads."""
    event_type: str = Field(..., description="Type of ticket event")
    ticket_id: UUID = Field(..., description="Ticket ID")
    attendee_id: UUID = Field(..., description="Attendee ID")
    event_id: UUID = Field(..., description="Event ID")
    organization_id: UUID = Field(..., description="Organization ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")
    data: Dict[str, Any] = Field(default_factory=dict, description="Additional event data")
    
    
    @field_validator('event_type', mode='after')
    def validate_event_type(cls, v):
        allowed_events = [
            'ticket_generated', 'ticket_delivered', 'ticket_scanned',
            'ticket_validated', 'ticket_deactivated', 'ticket_reactivated'
        ]
        if v not in allowed_events:
            raise ValueError(f'Event type must be one of: {allowed_events}')
        return v
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat()
        }