"""
Attendance tracking model separated from event models.

This module contains the AttendanceRecord model for detailed check-in/out tracking.
"""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum

from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session

from .base import BaseModel, TenantMixin, PyJson


class AttendanceRecord(BaseModel, TenantMixin):
    """
    Detailed attendance tracking for events.
    
    Records check-in/check-out times and additional attendance data.
    """
    
    __tablename__ = "attendance_records"
    
    # References
    event_id = Column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Event ID"
    )
    
    attendee_id = Column(
        UUID(as_uuid=True),
        ForeignKey("attendees.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Attendee ID"
    )
    
    # Attendance Details
    check_in_time = Column(
        DateTime(timezone=True),
        nullable=False,
        doc="Check-in timestamp"
    )
    
    check_out_time = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Check-out timestamp"
    )
    
    # Who performed the check-in/out
    checked_in_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="User ID who performed check-in"
    )
    
    checked_out_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="User ID who performed check-out"
    )
    
    # Method of check-in
    check_in_method = Column(
        String(20),
        default="manual",
        nullable=False,
        doc="Check-in method (qr_code, manual, nfc, etc.)"
    )
    
    # Location information
    check_in_location = Column(
        String(200),
        nullable=True,
        doc="Check-in location/station"
    )
    
    # Device information
    device_info = Column(
        PyJson,
        nullable=True,
        doc="Device information used for check-in"
    )
    
    # IP address for audit trail
    ip_address = Column(
        String(45),
        nullable=True,
        doc="IP address of check-in device"
    )
    
    # Additional metadata
    extra_metadata = Column(
        PyJson,
        nullable=True,
        doc="Additional metadata for the attendance record"
    )
    
    # Notes
    notes = Column(
        Text,
        nullable=True,
        doc="Notes about the attendance record"
    )
    
    # Relationships
    event = relationship("Event", back_populates="attendance_records")
    attendee = relationship("Attendee", back_populates="attendance_records")
    
    # Indexes
    __table_args__ = (
        Index('idx_attendance_event', 'event_id'),
        Index('idx_attendance_attendee', 'attendee_id'),
        Index('idx_attendance_checkin_time', 'check_in_time'),
        {"extend_existing": True},
    )
    
    def __repr__(self) -> str:
        return f"<AttendanceRecord(attendee_id='{self.attendee_id}', event_id='{self.event_id}')>"
    
    @property
    def duration_minutes(self) -> Optional[int]:
        """Get attendance duration in minutes."""
        if not self.check_out_time:
            return None
        
        duration = self.check_out_time - self.check_in_time
        return int(duration.total_seconds() / 60)
    
    @property
    def is_still_present(self) -> bool:
        """Check if attendee is still present (checked in but not out)."""
        return self.check_out_time is None

