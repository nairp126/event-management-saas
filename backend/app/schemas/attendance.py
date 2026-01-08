"""Pydantic schemas for attendance management."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator,field_validator
from uuid import UUID

# Base attendance record schemas
class AttendanceRecordBase(BaseModel):
    """Base attendance record schema."""
    check_in_method: str = Field(..., description="Method used for check-in")
    location: Optional[str] = Field(None, max_length=200, description="Check-in location")
    notes: Optional[str] = Field(None, max_length=500, description="Check-in notes")
    
    
    @field_validator('check_in_method', mode='after')
    def validate_check_in_method(cls, v):
        allowed_methods = ['qr_scan', 'manual', 'bulk_manual', 'self_checkin', 'nfc', 'rfid']
        if v not in allowed_methods:
            raise ValueError(f'Check-in method must be one of: {allowed_methods}')
        return v

class AttendanceRecordCreate(AttendanceRecordBase):
    """Schema for creating an attendance record."""
    event_id: UUID = Field(..., description="Event ID")
    attendee_id: Optional[UUID] = Field(None, description="Attendee ID (if known)")
    ticket_hash: Optional[str] = Field(None, description="Ticket security hash for QR scan")
    
  
    @field_validator('attendee_id','ticket_hash', mode='after')
    def validate_attendee_or_ticket(cls, v, info):
        if not info.data.get('attendee_id') and not info.data.get('ticket_hash'):
            raise ValueError('Either attendee_id or ticket_hash must be provided')
        return v

class AttendanceRecordUpdate(BaseModel):
    """Schema for updating an attendance record."""
    location: Optional[str] = Field(None, max_length=200)
    notes: Optional[str] = Field(None, max_length=500)
    check_out_location: Optional[str] = Field(None, max_length=200, description="Check-out location")
    check_out_notes: Optional[str] = Field(None, max_length=500, description="Check-out notes")

class AttendanceRecordResponse(AttendanceRecordBase):
    """Schema for attendance record response."""
    id: UUID = Field(..., description="Attendance record ID")
    event_id: UUID = Field(..., description="Event ID")
    attendee_id: UUID = Field(..., description="Attendee ID")
    checked_in_at: datetime = Field(..., description="Check-in datetime")
    checked_out_at: Optional[datetime] = Field(None, description="Check-out datetime")
    duration_minutes: Optional[int] = Field(None, description="Duration in minutes")
    check_out_location: Optional[str] = Field(None, description="Check-out location")
    check_out_notes: Optional[str] = Field(None, description="Check-out notes")
    checked_in_by: Optional[UUID] = Field(None, description="User who performed check-in")
    checked_out_by: Optional[UUID] = Field(None, description="User who performed check-out")
    
    # Related data
    attendee_name: Optional[str] = Field(None, description="Attendee full name")
    attendee_email: Optional[str] = Field(None, description="Attendee email")
    event_title: Optional[str] = Field(None, description="Event title")
    
    class Config:
        from_attributes = True
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat() if v else None
        }

# Bulk check-in schemas
class BulkCheckInRequest(BaseModel):
    """Schema for bulk check-in request."""
    attendee_ids: List[UUID] = Field(..., min_items=1, max_items=500, description="List of attendee IDs")
    location: Optional[str] = Field(None, max_length=200, description="Check-in location")
    notes: Optional[str] = Field(None, max_length=500, description="Check-in notes")
    
    @field_validator("attendee_ids", mode='after')
    def validate_unique_attendees(cls, v):
        if len(set(v)) != len(v):
            raise ValueError('Duplicate attendee IDs are not allowed')
        return v

class BulkCheckInResponse(BaseModel):
    """Schema for bulk check-in response."""
    total_processed: int = Field(..., description="Total attendees processed")
    successful_count: int = Field(..., description="Number of successful check-ins")
    failed_count: int = Field(..., description="Number of failed check-ins")
    successful: List[Dict[str, Any]] = Field(default_factory=list, description="Successful check-ins")
    failed: List[Dict[str, Any]] = Field(default_factory=list, description="Failed check-ins")

# Check-out schemas
class CheckOutRequest(BaseModel):
    """Schema for check-out request."""
    attendee_id: UUID = Field(..., description="Attendee ID")
    location: Optional[str] = Field(None, max_length=200, description="Check-out location")
    notes: Optional[str] = Field(None, max_length=500, description="Check-out notes")

class BulkCheckOutRequest(BaseModel):
    """Schema for bulk check-out request."""
    attendee_ids: List[UUID] = Field(..., min_items=1, max_items=500, description="List of attendee IDs")
    location: Optional[str] = Field(None, max_length=200, description="Check-out location")
    notes: Optional[str] = Field(None, max_length=500, description="Check-out notes")

# Attendance statistics schemas
class AttendanceStatsResponse(BaseModel):
    """Schema for attendance statistics response."""
    event_id: UUID = Field(..., description="Event ID")
    total_registered: int = Field(..., description="Total registered attendees")
    total_checked_in: int = Field(..., description="Total attendees who have checked in")
    currently_present: int = Field(..., description="Currently present attendees")
    total_checked_out: int = Field(..., description="Total attendees who have checked out")
    no_shows: int = Field(..., description="Number of no-shows")
    attendance_rate: float = Field(..., description="Attendance rate percentage")
    recent_checkins: int = Field(..., description="Recent check-ins (last 30 minutes)")
    
    class Config:
        json_encoders = {
            UUID: str
        }

class AttendanceBreakdownResponse(BaseModel):
    """Schema for detailed attendance breakdown."""
    by_ticket_type: Dict[str, int] = Field(default_factory=dict, description="Attendance by ticket type")
    by_registration_status: Dict[str, int] = Field(default_factory=dict, description="Attendance by registration status")
    by_check_in_method: Dict[str, int] = Field(default_factory=dict, description="Check-ins by method")
    by_hour: Dict[str, int] = Field(default_factory=dict, description="Check-ins by hour")
    average_duration_minutes: Optional[float] = Field(None, description="Average attendance duration")
    peak_attendance_time: Optional[datetime] = Field(None, description="Time of peak attendance")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

# Real-time attendance schemas
class RealTimeAttendanceResponse(BaseModel):
    """Schema for real-time attendance data."""
    event_id: UUID = Field(..., description="Event ID")
    current_attendees: int = Field(..., description="Current number of attendees present")
    total_today: int = Field(..., description="Total unique attendees today")
    last_checkin: Optional[datetime] = Field(None, description="Last check-in time")
    last_checkout: Optional[datetime] = Field(None, description="Last check-out time")
    capacity_percentage: Optional[float] = Field(None, description="Percentage of capacity filled")
    trending: str = Field(..., description="Attendance trend (increasing, decreasing, stable)")
    last_updated: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat() if v else None
        }

# Attendance validation schemas
class TicketValidationRequest(BaseModel):
    """Schema for validating ticket before check-in."""
    ticket_hash: str = Field(..., min_length=1, description="Ticket security hash")
    event_id: UUID = Field(..., description="Event ID")

class TicketValidationResponse(BaseModel):
    """Schema for ticket validation response."""
    valid: bool = Field(..., description="Whether ticket is valid for check-in")
    reason: Optional[str] = Field(None, description="Reason if ticket is invalid")
    attendee: Optional[Dict[str, Any]] = Field(None, description="Attendee information if valid")
    checked_in_at: Optional[datetime] = Field(None, description="Previous check-in time if already checked in")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

# Attendance reporting schemas
class AttendanceReportRequest(BaseModel):
    """Schema for attendance report generation request."""
    event_id: UUID = Field(..., description="Event ID")
    format: str = Field("csv", description="Report format")
    include_details: bool = Field(True, description="Whether to include detailed information")
    status_filter: Optional[str] = Field(None, description="Filter by attendance status")
    date_range: Optional[Dict[str, datetime]] = Field(None, description="Date range filter")
    
    
    @field_validator('format', mode='after')
    def validate_format(cls, v):
        allowed_formats = ['csv', 'excel', 'pdf', 'json']
        if v.lower() not in allowed_formats:
            raise ValueError(f'Format must be one of: {allowed_formats}')
        return v.lower()
    

    @field_validator('status_filter', mode='after')
    def validate_status_filter(cls, v):
        if v is not None:
            allowed_statuses = ['present', 'left', 'all']
            if v not in allowed_statuses:
                raise ValueError(f'Status filter must be one of: {allowed_statuses}')
        return v

class AttendanceReportResponse(BaseModel):
    """Schema for attendance report response."""
    report_id: UUID = Field(..., description="Report ID")
    event_id: UUID = Field(..., description="Event ID")
    format: str = Field(..., description="Report format")
    status: str = Field(..., description="Report generation status")
    file_url: Optional[str] = Field(None, description="Download URL when report is ready")
    record_count: Optional[int] = Field(None, description="Number of records in report")
    generated_at: datetime = Field(..., description="Report generation datetime")
    expires_at: Optional[datetime] = Field(None, description="Report expiration datetime")
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat() if v else None
        }

# Attendance filtering schemas
class AttendanceFilterRequest(BaseModel):
    """Schema for filtering attendance records."""
    event_id: Optional[UUID] = Field(None, description="Filter by event ID")
    attendee_id: Optional[UUID] = Field(None, description="Filter by attendee ID")
    check_in_method: Optional[str] = Field(None, description="Filter by check-in method")
    location: Optional[str] = Field(None, description="Filter by location")
    checked_in_after: Optional[datetime] = Field(None, description="Filter check-ins after this time")
    checked_in_before: Optional[datetime] = Field(None, description="Filter check-ins before this time")
    is_currently_present: Optional[bool] = Field(None, description="Filter by current presence")
    minimum_duration: Optional[int] = Field(None, description="Minimum duration in minutes")
    maximum_duration: Optional[int] = Field(None, description="Maximum duration in minutes")
    search_query: Optional[str] = Field(None, min_length=1, max_length=100, description="Search in attendee name or email")

class AttendanceListResponse(BaseModel):
    """Schema for paginated attendance list response."""
    attendance_records: List[AttendanceRecordResponse] = Field(default_factory=list, description="List of attendance records")
    total_count: int = Field(..., description="Total number of records matching filter")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_next: bool = Field(..., description="Whether there are more pages")
    has_previous: bool = Field(..., description="Whether there are previous pages")

# Analytics schemas
class AttendanceAnalyticsRequest(BaseModel):
    """Schema for attendance analytics request."""
    event_id: Optional[UUID] = Field(None, description="Event ID for analytics")
    organization_id: Optional[UUID] = Field(None, description="Organization ID for analytics")
    start_date: Optional[datetime] = Field(None, description="Start date for analytics period")
    end_date: Optional[datetime] = Field(None, description="End date for analytics period")
    group_by: str = Field("day", description="Group analytics by period")
    metrics: List[str] = Field(default_factory=lambda: ["checkins", "checkouts", "duration"], description="Metrics to include")
    
    
    @field_validator('group_by', mode='after')
    def validate_group_by(cls, v):
        allowed_values = ['hour', 'day', 'week', 'month']
        if v not in allowed_values:
            raise ValueError(f'Group by must be one of: {allowed_values}')
        return v
    
    @field_validator('metrics', mode='after')
    def validate_metrics(cls, v):
        allowed_metrics = ['checkins', 'checkouts', 'duration', 'unique_attendees', 'peak_times']
        invalid_metrics = [m for m in v if m not in allowed_metrics]
        if invalid_metrics:
            raise ValueError(f'Invalid metrics: {invalid_metrics}. Allowed: {allowed_metrics}')
        return v

class AttendanceAnalyticsResponse(BaseModel):
    """Schema for attendance analytics response."""
    period_data: List[Dict[str, Any]] = Field(default_factory=list, description="Analytics data by period")
    summary_metrics: Dict[str, Any] = Field(default_factory=dict, description="Summary metrics")
    patterns: Dict[str, Any] = Field(default_factory=dict, description="Attendance patterns")
    comparisons: Dict[str, Any] = Field(default_factory=dict, description="Period-over-period comparisons")
    generated_at: datetime = Field(..., description="Analytics generation datetime")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }

# Live updates schemas
class AttendanceUpdateNotification(BaseModel):
    """Schema for real-time attendance update notifications."""
    event_type: str = Field(..., description="Type of attendance event")
    event_id: UUID = Field(..., description="Event ID")
    attendee_id: UUID = Field(..., description="Attendee ID")
    attendance_record_id: UUID = Field(..., description="Attendance record ID")
    timestamp: datetime = Field(..., description="Event timestamp")
    data: Dict[str, Any] = Field(default_factory=dict, description="Additional event data")
    
    
    @field_validator('event_type', mode='after')
    def validate_event_type(cls, v):
        allowed_events = [
            'attendee_checked_in', 'attendee_checked_out', 'attendance_updated',
            'bulk_checkin_completed', 'attendance_milestone_reached'
        ]
        if v not in allowed_events:
            raise ValueError(f'Event type must be one of: {allowed_events}')
        return v
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat()
        }

# Error response schemas
class AttendanceErrorResponse(BaseModel):
    """Schema for attendance operation error responses."""
    error_code: str = Field(..., description="Error code")
    error_message: str = Field(..., description="Human-readable error message")
    field_errors: Optional[Dict[str, List[str]]] = Field(None, description="Field-specific errors")
    attendee_id: Optional[UUID] = Field(None, description="Related attendee ID")
    event_id: Optional[UUID] = Field(None, description="Related event ID")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Error timestamp")
    
    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat()
        }