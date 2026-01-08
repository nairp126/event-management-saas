"""
Attendee model separated from event models.

This module contains the Attendee model for event registration management.
"""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from decimal import Decimal

from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, ForeignKey, Numeric, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session
from .base import BaseModel, TenantMixin, PyJson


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


class Attendee(BaseModel, TenantMixin):
    """
    Attendee model for event registration and management.
    
    Stores attendee information and registration details.
    """
    
    __tablename__ = "attendees"
 
    # Event Reference
    event_id = Column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Event ID"
    )
    
    # Personal Information
    first_name = Column(
        String(100),
        nullable=False,
        doc="Attendee first name"
    )
    
    last_name = Column(
        String(100),
        nullable=False,
        doc="Attendee last name"
    )
    
    email = Column(
        String(255),
        nullable=False,
        index=True,
        doc="Attendee email address"
    )
    
    phone = Column(
        String(20),
        nullable=True,
        doc="Attendee phone number"
    )
    
    # Organization/Company Info
    company = Column(
        String(200),
        nullable=True,
        doc="Attendee company/organization"
    )
    
    job_title = Column(
        String(200),
        nullable=True,
        doc="Attendee job title"
    )
    
    # Registration Details
    registration_status = Column(
        SQLEnum(RegistrationStatus),
        default=RegistrationStatus.PENDING,
        nullable=False,
        doc="Registration status"
    )
    
    registration_date = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
        doc="Registration timestamp"
    )
    
    confirmation_date = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Confirmation timestamp"
    )
    
    confirmation_token = Column(
        String(100),
        nullable=True,
        doc="Email confirmation token"
    )
    
    # Custom Fields
    custom_fields = Column(
        PyJson,
        nullable=True,
        doc="Custom registration form responses"
    )
    
    # Dietary and Accessibility
    dietary_requirements = Column(
        Text,
        nullable=True,
        doc="Dietary requirements or restrictions"
    )
    
    accessibility_requirements = Column(
        Text,
        nullable=True,
        doc="Accessibility requirements"
    )
    
    special_requests = Column(
        Text,
        nullable=True,
        doc="Special requests or notes"
    )
    
    # Registration Source
    registration_source = Column(
        String(50),
        default="web",
        nullable=False,
        doc="How attendee registered (web, api, import, etc.)"
    )
    
    referrer = Column(
        String(200),
        nullable=True,
        doc="Referrer information"
    )
    
    # Payment Information
    registration_fee_paid = Column(
        Numeric(10, 2),
        default=0.00,
        nullable=False,
        doc="Registration fee paid"
    )
    
    payment_status = Column(
        String(20),
        default="pending",
        nullable=False,
        doc="Payment status"
    )
    
    payment_reference = Column(
        String(100),
        nullable=True,
        doc="Payment reference/transaction ID"
    )
    
    # Check-in Information
    attendance_status = Column(
        SQLEnum(AttendanceStatus),
        default=AttendanceStatus.NOT_ATTENDED,
        nullable=False,
        doc="Attendance status"
    )
    
    checked_in_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Check-in timestamp"
    )
    
    checked_in_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="User ID who performed check-in"
    )
    
    checked_out_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Check-out timestamp"
    )
    
    checked_out_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="User ID who performed check-out"
    )
    
    # Tickets and QR Codes
    ticket_number = Column(
        String(20),
        nullable=True,
        unique=True,
        doc="Unique ticket number"
    )
    
    qr_code_data = Column(
        String(500),
        nullable=True,
        doc="QR code data/content"
    )
    
    # Communication Preferences
    email_notifications_enabled = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether to send email notifications"
    )
    
    sms_notifications_enabled = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether to send SMS notifications"
    )
    
    # Administrative
    notes = Column(
        Text,
        nullable=True,
        doc="Internal notes about attendee"
    )
    
    tags = Column(
        PyJson,
        nullable=True,
        doc="Attendee tags for categorization"
    )
    
    # Relationships
    event = relationship("Event", back_populates="attendees")
    tickets = relationship("Ticket", back_populates="attendee")
    attendance_records = relationship("AttendanceRecord", back_populates="attendee")
    
    # Constraints and Indexes
    __table_args__ = (
        UniqueConstraint('event_id', 'email', name='unique_attendee_per_event'),
        Index('idx_attendee_event', 'event_id'),
        Index('idx_attendee_email', 'email'),
        Index('idx_attendee_status', 'registration_status'),
        Index('idx_attendee_ticket', 'ticket_number'),
        {"extend_existing": True},
    )
    
    def __repr__(self) -> str:
        return f"<Attendee(name='{self.full_name}', email='{self.email}')>"
    
    @property
    def full_name(self) -> str:
        """Get attendee's full name."""
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def initials(self) -> str:
        """Get attendee's initials."""
        return f"{self.first_name[0] if self.first_name else ''}{self.last_name[0] if self.last_name else ''}".upper()
    
    @property
    def is_confirmed(self) -> bool:
        """Check if attendee registration is confirmed."""
        return self.registration_status == RegistrationStatus.CONFIRMED
    
    @property
    def is_checked_in(self) -> bool:
        """Check if attendee is checked in."""
        return self.attendance_status in [AttendanceStatus.CHECKED_IN, AttendanceStatus.CHECKED_OUT]
    
    @property
    def has_paid(self) -> bool:
        """Check if attendee has paid registration fee."""
        return self.payment_status in ["paid", "completed"]
