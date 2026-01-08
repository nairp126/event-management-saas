"""
Event and Attendee models for the Event Management SaaS.

This module defines models for events, attendee management, and registration.
"""

import uuid
from datetime import datetime, date
from typing import Optional, List, Dict, Any
from enum import Enum
from decimal import Decimal

from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, ForeignKey, Numeric, Date, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session

from .base import BaseModel, TenantMixin, SlugMixin, PyJson
from .user import User
from .organization import Organization


class EventStatus(str, Enum):
    """Event status enumeration."""
    DRAFT = "draft"
    PUBLISHED = "published"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class EventType(str, Enum):
    """Event type enumeration."""
    CONFERENCE = "conference"
    WORKSHOP = "workshop"
    SEMINAR = "seminar"
    MEETING = "meeting"
    TRAINING = "training"
    WEBINAR = "webinar"
    SOCIAL = "social"
    OTHER = "other"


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


class Event(BaseModel, TenantMixin, SlugMixin):
    """
    Event model for managing events and conferences.
    
    Each event belongs to an organization and can have multiple attendees.
    """
    
    __tablename__ = "events"
    
    # Basic Information
    name = Column(
        String(200),
        nullable=False,
        doc="Event name/title"
    )
    
    description = Column(
        Text,
        nullable=True,
        doc="Event description"
    )
    
    short_description = Column(
        String(500),
        nullable=True,
        doc="Short event description for listings"
    )
    
    event_type = Column(
        SQLEnum(EventType),
        default=EventType.OTHER,
        nullable=False,
        doc="Type of event"
    )
    
    status = Column(
        SQLEnum(EventStatus),
        default=EventStatus.DRAFT,
        nullable=False,
        doc="Current event status"
    )
    
    # Date and Time
    start_datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="Event start date and time"
    )
    
    end_datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="Event end date and time"
    )
    
    timezone = Column(
        String(50),
        default="UTC",
        nullable=False,
        doc="Event timezone"
    )
    
    registration_start_date = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When registration opens"
    )
    
    registration_end_date = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When registration closes"
    )
    
    # Location
    is_virtual = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether event is virtual/online"
    )
    
    venue_name = Column(
        String(200),
        nullable=True,
        doc="Venue name"
    )
    
    venue_address = Column(
        Text,
        nullable=True,
        doc="Venue address"
    )
    
    venue_city = Column(
        String(100),
        nullable=True,
        doc="Venue city"
    )
    
    venue_state = Column(
        String(100),
        nullable=True,
        doc="Venue state/province"
    )
    
    venue_country = Column(
        String(2),
        nullable=True,
        doc="Venue country code"
    )
    
    venue_postal_code = Column(
        String(20),
        nullable=True,
        doc="Venue postal code"
    )
    
    virtual_meeting_url = Column(
        String(500),
        nullable=True,
        doc="Virtual meeting URL (Zoom, Teams, etc.)"
    )
    
    virtual_meeting_id = Column(
        String(100),
        nullable=True,
        doc="Virtual meeting ID"
    )
    
    virtual_meeting_password = Column(
        String(100),
        nullable=True,
        doc="Virtual meeting password"
    )
    
    # Capacity and Limits
    max_attendees = Column(
        Integer,
        nullable=True,
        doc="Maximum number of attendees (null = unlimited)"
    )
    
    current_attendee_count = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Current number of registered attendees"
    )
    
    waitlist_enabled = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether waitlist is enabled when event is full"
    )
    
    max_waitlist = Column(
        Integer,
        nullable=True,
        doc="Maximum waitlist size"
    )
    
    # Registration Settings
    requires_approval = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether registrations require approval"
    )
    
    allow_guest_registration = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Allow registration without account"
    )
    
    registration_fields = Column(
        PyJson,
        nullable=True,
        doc="Custom registration form fields"
    )
    
    # Pricing
    is_free = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether event is free"
    )
    
    price = Column(
        Numeric(10, 2),
        nullable=True,
        doc="Event price"
    )
    
    currency = Column(
        String(3),
        default="USD",
        nullable=False,
        doc="Currency code (ISO 4217)"
    )
    
    # Content and Media
    banner_image_url = Column(
        String(500),
        nullable=True,
        doc="Event banner image URL"
    )
    
    thumbnail_image_url = Column(
        String(500),
        nullable=True,
        doc="Event thumbnail image URL"
    )
    
    agenda = Column(
        PyJson,
        nullable=True,
        doc="Event agenda/schedule"
    )
    
    speakers = Column(
        PyJson,
        nullable=True,
        doc="Event speakers information"
    )
    
    tags = Column(
        PyJson,
        nullable=True,
        doc="Event tags for categorization"
    )
    
    # Settings and Preferences
    settings = Column(
        PyJson,
        nullable=True,
        doc="Event-specific settings"
    )
    
    email_templates = Column(
        PyJson,
        nullable=True,
        doc="Custom email templates for this event"
    )
    
    # QR Code and Check-in
    qr_code_enabled = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether QR codes are enabled for check-in"
    )
    
    check_in_enabled = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether check-in is enabled"
    )
    
    check_out_enabled = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether check-out is enabled"
    )
    
    # Relationships
    organization = relationship("Organization", back_populates="events")
    attendees = relationship("Attendee", back_populates="event", cascade="all, delete-orphan")
    tickets = relationship("Ticket", back_populates="event", cascade="all, delete-orphan")
    attendance_records = relationship("AttendanceRecord", back_populates="event", cascade="all, delete-orphan")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_event_tenant_status', 'tenant_id', 'status'),
        Index('idx_event_start_date', 'start_datetime'),
        Index('idx_event_registration_dates', 'registration_start_date', 'registration_end_date'),
    )
    
    def __repr__(self) -> str:
        return f"<Event(name='{self.name}', status='{self.status}')>"
    
    @property
    def is_registration_open(self) -> bool:
        """Check if registration is currently open."""
        now = datetime.utcnow()
        
        # Check if registration period is defined
        if self.registration_start_date and now < self.registration_start_date:
            return False
        
        if self.registration_end_date and now > self.registration_end_date:
            return False
        
        # Check event status
        if self.status not in [EventStatus.PUBLISHED, EventStatus.ACTIVE]:
            return False
        
        # Check if event has already ended
        if now > self.end_datetime:
            return False
        
        return True
    
    @property
    def is_full(self) -> bool:
        """Check if event is at capacity."""
        if self.max_attendees is None:
            return False
        return self.current_attendee_count >= self.max_attendees
    
    @property
    def has_started(self) -> bool:
        """Check if event has started."""
        return datetime.utcnow() >= self.start_datetime
    
    @property
    def has_ended(self) -> bool:
        """Check if event has ended."""
        return datetime.utcnow() >= self.end_datetime
    
    @property
    def duration_minutes(self) -> int:
        """Get event duration in minutes."""
        return int((self.end_datetime - self.start_datetime).total_seconds() / 60)
    
    @property
    def available_spots(self) -> Optional[int]:
        """Get number of available spots."""
        if self.max_attendees is None:
            return None
        return max(0, self.max_attendees - self.current_attendee_count)
    
    def can_register(self) -> tuple[bool, str]:
        """
        Check if registration is allowed.
        
        Returns:
            tuple[bool, str]: (can_register, reason_if_not)
        """
        if not self.is_registration_open:
            return False, "Registration is not currently open"
        
        if self.is_full and not self.waitlist_enabled:
            return False, "Event is full and waitlist is not available"
        
        return True, ""
    
    def get_registration_stats(self) -> Dict[str, Any]:
        """Get registration statistics."""
        return {
            "total_registered": self.current_attendee_count,
            "max_attendees": self.max_attendees,
            "available_spots": self.available_spots,
            "is_full": self.is_full,
            "waitlist_enabled": self.waitlist_enabled,
            "registration_open": self.is_registration_open
        }

