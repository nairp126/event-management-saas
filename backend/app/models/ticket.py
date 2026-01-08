"""
Ticket and QR Code models for the Event Management SaaS.

This module defines models for ticket generation, QR codes, and ticket validation.
"""

import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from enum import Enum

from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, ForeignKey, Enum as SQLEnum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session

from .base import BaseModel, TenantMixin, PyJson


class TicketStatus(str, Enum):
    """Ticket status enumeration."""
    PENDING = "pending"
    ACTIVE = "active"
    USED = "used"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    INVALID = "invalid"


class TicketType(str, Enum):
    """Ticket type enumeration."""
    GENERAL = "general"
    VIP = "vip"
    EARLY_BIRD = "early_bird"
    STUDENT = "student"
    SENIOR = "senior"
    PRESS = "press"
    SPEAKER = "speaker"
    STAFF = "staff"
    COMPLIMENTARY = "complimentary"


class DeliveryMethod(str, Enum):
    """Ticket delivery method enumeration."""
    EMAIL = "email"
    SMS = "sms"
    DOWNLOAD = "download"
    PRINT = "print"
    MOBILE_APP = "mobile_app"


class Ticket(BaseModel, TenantMixin):
    """
    Ticket model for event access and QR code generation.
    
    Each ticket is linked to an attendee and event, containing QR codes for check-in.
    """
    
    __tablename__ = "tickets"
    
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
    
    # Ticket Identification
    ticket_number = Column(
        String(50),
        unique=True,
        nullable=False,
        index=True,
        doc="Unique ticket number/identifier"
    )
    
    barcode = Column(
        String(100),
        unique=True,
        nullable=True,
        doc="Barcode value (alternative to QR code)"
    )
    
    # Ticket Details
    ticket_type = Column(
        SQLEnum(TicketType),
        default=TicketType.GENERAL,
        nullable=False,
        doc="Type of ticket"
    )
    
    status = Column(
        SQLEnum(TicketStatus),
        default=TicketStatus.PENDING,
        nullable=False,
        doc="Current ticket status"
    )
    
    # QR Code Information
    qr_code_data = Column(
        Text,
        nullable=False,
        doc="QR code data content"
    )
    
    qr_code_url = Column(
        String(500),
        nullable=True,
        doc="URL to generated QR code image"
    )
    
    qr_code_format = Column(
        String(10),
        default="PNG",
        nullable=False,
        doc="QR code image format"
    )
    
    # Validity and Usage
    valid_from = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Ticket valid from date/time"
    )
    
    valid_until = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Ticket valid until date/time"
    )
    
    max_uses = Column(
        Integer,
        default=1,
        nullable=False,
        doc="Maximum number of times ticket can be used"
    )
    
    use_count = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Number of times ticket has been used"
    )
    
    first_used_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When ticket was first used"
    )
    
    last_used_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When ticket was last used"
    )
    
    # Access Control
    access_zones = Column(
        PyJson,
        nullable=True,
        doc="Zones/areas this ticket provides access to"
    )
    
    special_permissions = Column(
        PyJson,
        nullable=True,
        doc="Special permissions or access rights"
    )
    
    # Generation and Delivery
    generated_at = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
        doc="When ticket was generated"
    )
    
    generated_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="User ID who generated the ticket"
    )
    
    delivery_method = Column(
        SQLEnum(DeliveryMethod),
        default=DeliveryMethod.EMAIL,
        nullable=False,
        doc="How ticket was/will be delivered"
    )
    
    delivered_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When ticket was delivered"
    )
    
    delivery_status = Column(
        String(20),
        default="pending",
        nullable=False,
        doc="Delivery status (pending, sent, delivered, failed)"
    )
    
    delivery_reference = Column(
        String(100),
        nullable=True,
        doc="Delivery reference (email ID, SMS ID, etc.)"
    )
    
    # PDF and File Information
    pdf_url = Column(
        String(500),
        nullable=True,
        doc="URL to generated PDF ticket"
    )
    
    pdf_generated_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When PDF was generated"
    )
    
    file_size = Column(
        Integer,
        nullable=True,
        doc="Size of generated ticket files in bytes"
    )
    
    # Security and Validation
    security_hash = Column(
        String(64),
        nullable=True,
        doc="Security hash for ticket validation"
    )
    
    encryption_key = Column(
        String(100),
        nullable=True,
        doc="Encryption key for sensitive ticket data"
    )
    
    # Validation Logs
    validation_logs = Column(
        PyJson,
        nullable=True,
        doc="Log of validation attempts and results"
    )
    
    # Customization
    custom_data = Column(
        PyJson,
        nullable=True,
        doc="Custom data specific to this ticket"
    )
    
    design_template = Column(
        String(100),
        default="default",
        nullable=False,
        doc="Design template used for ticket generation"
    )
    
    # Notes and Comments
    notes = Column(
        Text,
        nullable=True,
        doc="Internal notes about the ticket"
    )
    
    # Relationships
    event = relationship("Event", back_populates="tickets")
    attendee = relationship("Attendee", back_populates="tickets")
    scan_logs = relationship("TicketScanLog", back_populates="ticket", cascade="all, delete-orphan")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_ticket_event', 'event_id'),
        Index('idx_ticket_attendee', 'attendee_id'),
        Index('idx_ticket_status', 'status'),
        Index('idx_ticket_valid_dates', 'valid_from', 'valid_until'),
        Index('idx_ticket_qr_hash', 'security_hash'),
    )
    
    def __repr__(self) -> str:
        return f"<Ticket(number='{self.ticket_number}', status='{self.status}')>"
    
    @property
    def is_valid(self) -> bool:
        """Check if ticket is currently valid."""
        now = datetime.utcnow()
        
        # Check status
        if self.status not in [TicketStatus.ACTIVE, TicketStatus.PENDING]:
            return False
        
        # Check validity dates
        if self.valid_from and now < self.valid_from:
            return False
        
        if self.valid_until and now > self.valid_until:
            return False
        
        # Check usage limits
        if self.use_count >= self.max_uses:
            return False
        
        return True
    
    @property
    def is_expired(self) -> bool:
        """Check if ticket has expired."""
        if not self.valid_until:
            return False
        
        return datetime.utcnow() > self.valid_until
    
    @property
    def is_used_up(self) -> bool:
        """Check if ticket has reached maximum uses."""
        return self.use_count >= self.max_uses
    
    @property
    def remaining_uses(self) -> int:
        """Get number of remaining uses."""
        return max(0, self.max_uses - self.use_count)
    
    def can_be_used(self) -> tuple[bool, str]:
        """
        Check if ticket can be used right now.
        
        Returns:
            tuple[bool, str]: (can_use, reason_if_not)
        """
        if not self.is_valid:
            if self.status == TicketStatus.USED:
                return False, "Ticket has already been used"
            elif self.status == TicketStatus.EXPIRED:
                return False, "Ticket has expired"
            elif self.status == TicketStatus.CANCELLED:
                return False, "Ticket has been cancelled"
            elif self.status == TicketStatus.INVALID:
                return False, "Ticket is invalid"
            elif self.is_expired:
                return False, "Ticket has expired"
            elif self.is_used_up:
                return False, "Ticket has reached maximum uses"
            else:
                return False, "Ticket is not valid"
        
        return True, ""
    
    def activate(self) -> None:
        """Activate the ticket."""
        self.status = TicketStatus.ACTIVE
        if not self.valid_from:
            self.valid_from = datetime.utcnow()
    
    def use_ticket(self, used_by: Optional[uuid.UUID] = None, location: Optional[str] = None) -> bool:
        """
        Use the ticket (for check-in).
        
        Args:
            used_by: User ID who used the ticket
            location: Location where ticket was used
            
        Returns:
            bool: Whether ticket was successfully used
        """
        can_use, reason = self.can_be_used()
        if not can_use:
            return False
        
        self.use_count += 1
        self.last_used_at = datetime.utcnow()
        
        if self.use_count == 1:
            self.first_used_at = self.last_used_at
        
        # Update status if max uses reached
        if self.use_count >= self.max_uses:
            self.status = TicketStatus.USED
        
        # Log the usage
        self._log_usage(used_by, location)
        
        return True
    
    def cancel_ticket(self, reason: Optional[str] = None) -> None:
        """Cancel the ticket."""
        self.status = TicketStatus.CANCELLED
        if reason:
            self.notes = f"{self.notes or ''}\nCancelled: {reason}".strip()
    
    def expire_ticket(self) -> None:
        """Mark ticket as expired."""
        self.status = TicketStatus.EXPIRED
    
    def generate_qr_code_data(self) -> str:
        """Generate QR code data for this ticket."""
        import json
        import hashlib
        
        # Create QR code data
        qr_data = {
            "ticket_id": str(self.id),
            "ticket_number": self.ticket_number,
            "event_id": str(self.event_id),
            "attendee_id": str(self.attendee_id),
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
            "security_hash": self.security_hash
        }
        
        return json.dumps(qr_data, sort_keys=True)
    
    def generate_security_hash(self) -> str:
        """Generate security hash for ticket validation."""
        import hashlib
        
        # Create hash from ticket data
        hash_data = f"{self.id}{self.ticket_number}{self.event_id}{self.attendee_id}{self.generated_at}"
        return hashlib.sha256(hash_data.encode()).hexdigest()
    
    def validate_security_hash(self, provided_hash: str) -> bool:
        """Validate security hash."""
        return self.security_hash == provided_hash
    
    def _log_usage(self, used_by: Optional[uuid.UUID], location: Optional[str]) -> None:
        """Log ticket usage."""
        if not self.validation_logs:
            self.validation_logs = []
        
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "action": "used",
            "used_by": str(used_by) if used_by else None,
            "location": location,
            "use_count": self.use_count
        }
        
        self.validation_logs.append(log_entry)
    
    @classmethod
    def generate_ticket_number(cls, event_id: uuid.UUID) -> str:
        """Generate unique ticket number."""
        import random
        import string
        
        # Format: TKT-EVENTPREFIX-YYYYMMDD-XXXXX
        date_part = datetime.now().strftime("%Y%m%d")
        event_prefix = str(event_id)[:8].upper()
        random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        
        return f"TKT-{event_prefix}-{date_part}-{random_part}"


class TicketScanLog(BaseModel, TenantMixin):
    """
    Log of ticket scan attempts and results.
    
    Records every attempt to scan/validate a ticket for audit purposes.
    """
    
    __tablename__ = "ticket_scan_logs"
    
    # References
    ticket_id = Column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Ticket ID"
    )
    
    event_id = Column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        doc="Event ID"
    )
    
    # Scan Details
    scanned_at = Column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False,
        doc="When ticket was scanned"
    )
    
    scanned_by = Column(
        UUID(as_uuid=True),
        nullable=True,
        doc="User ID who scanned the ticket"
    )
    
    # Scan Method and Device
    scan_method = Column(
        String(20),
        default="qr_code",
        nullable=False,
        doc="Scan method (qr_code, barcode, manual, nfc)"
    )
    
    device_info = Column(
        PyJson,
        nullable=True,
        doc="Information about scanning device"
    )
    
    app_version = Column(
        String(20),
        nullable=True,
        doc="App version used for scanning"
    )
    
    # Location and Context
    scan_location = Column(
        String(200),
        nullable=True,
        doc="Location where scan occurred"
    )
    
    ip_address = Column(
        String(45),
        nullable=True,
        doc="IP address of scanning device"
    )
    
    gps_latitude = Column(
        String(20),
        nullable=True,
        doc="GPS latitude of scan location"
    )
    
    gps_longitude = Column(
        String(20),
        nullable=True,
        doc="GPS longitude of scan location"
    )
    
    # Scan Result
    scan_result = Column(
        String(20),
        nullable=False,
        doc="Scan result (success, failed, invalid, expired, used)"
    )
    
    success = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether scan was successful"
    )
    
    error_message = Column(
        String(500),
        nullable=True,
        doc="Error message if scan failed"
    )
    
    # Raw Data
    raw_scan_data = Column(
        Text,
        nullable=True,
        doc="Raw data from QR/barcode scan"
    )
    
    processed_data = Column(
        PyJson,
        nullable=True,
        doc="Processed/parsed scan data"
    )
    
    # Additional Context
    notes = Column(
        Text,
        nullable=True,
        doc="Additional notes about the scan"
    )
    
    extra_metadata = Column(
        PyJson,
        nullable=True,
        doc="Additional metadata"
    )
    
    # Relationships
    ticket = relationship("Ticket", back_populates="scan_logs")
    
    # Indexes
    __table_args__ = (
        Index('idx_scan_log_ticket', 'ticket_id'),
        Index('idx_scan_log_event', 'event_id'),
        Index('idx_scan_log_time', 'scanned_at'),
        Index('idx_scan_log_result', 'scan_result'),
    )
    
    def __repr__(self) -> str:
        return f"<TicketScanLog(ticket_id='{self.ticket_id}', result='{self.scan_result}')>"
    
    @classmethod
    def log_scan_attempt(
        cls,
        db: Session,
        ticket: Ticket,
        scan_result: str,
        success: bool,
        scanned_by: Optional[uuid.UUID] = None,
        scan_method: str = "qr_code",
        location: Optional[str] = None,
        error_message: Optional[str] = None,
        raw_data: Optional[str] = None,
        device_info: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> "TicketScanLog":
        """
        Log a ticket scan attempt.
        
        Args:
            db: Database session
            ticket: Ticket that was scanned
            scan_result: Result of the scan
            success: Whether scan was successful
            scanned_by: User who performed the scan
            scan_method: Method used to scan
            location: Scan location
            error_message: Error message if failed
            raw_data: Raw scan data
            device_info: Device information
            **kwargs: Additional metadata
            
        Returns:
            TicketScanLog: Created log entry
        """
        scan_log = cls(
            ticket_id=ticket.id,
            event_id=ticket.event_id,
            tenant_id=ticket.tenant_id,
            scanned_by=scanned_by,
            scan_method=scan_method,
            scan_location=location,
            scan_result=scan_result,
            success=success,
            error_message=error_message,
            raw_scan_data=raw_data,
            device_info=device_info,
            extra_metadata=kwargs
        )
        
        db.add(scan_log)
        db.commit()
        db.refresh(scan_log)
        
        return scan_log


class TicketTemplate(BaseModel, TenantMixin):
    """
    Template for ticket design and generation.
    
    Defines the layout, styling, and content for generated tickets.
    """
    
    __tablename__ = "ticket_templates"
    
    # Template Information
    name = Column(
        String(200),
        nullable=False,
        doc="Template name"
    )
    
    description = Column(
        Text,
        nullable=True,
        doc="Template description"
    )
    
    # Template Type and Category
    template_type = Column(
        String(50),
        default="pdf",
        nullable=False,
        doc="Template type (pdf, email, sms, etc.)"
    )
    
    category = Column(
        String(50),
        default="general",
        nullable=False,
        doc="Template category"
    )
    
    # Design Configuration
    design_config = Column(
        PyJson,
        nullable=False,
        doc="Design configuration (colors, fonts, layout)"
    )
    
    # Template Content
    template_content = Column(
        Text,
        nullable=False,
        doc="Template content (HTML, JSON, etc.)"
    )
    
    # Default Settings
    is_default = Column(
        Boolean,
        default=False,
        nullable=False,
        doc="Whether this is the default template"
    )
    
    is_active = Column(
        Boolean,
        default=True,
        nullable=False,
        doc="Whether template is active"
    )
    
    # Usage Statistics
    usage_count = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Number of times template has been used"
    )
    
    last_used_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="When template was last used"
    )
    
    # Version Control
    version = Column(
        String(20),
        default="1.0",
        nullable=False,
        doc="Template version"
    )
    
    # Preview and Thumbnails
    preview_url = Column(
        String(500),
        nullable=True,
        doc="URL to template preview image"
    )
    
    thumbnail_url = Column(
        String(500),
        nullable=True,
        doc="URL to template thumbnail"
    )
    
    # Constraints
    __table_args__ = (
        Index('idx_template_tenant_type', 'tenant_id', 'template_type'),
        Index('idx_template_active', 'is_active'),
    )
    
    def __repr__(self) -> str:
        return f"<TicketTemplate(name='{self.name}', type='{self.template_type}')>"
    
    def increment_usage(self) -> None:
        """Increment usage count and update last used timestamp."""
        self.usage_count += 1
        self.last_used_at = datetime.utcnow()