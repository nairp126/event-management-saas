# models module
"""Database models for Event Management SaaS."""


# app/models/__init__.py
from .base import BaseModel, TenantMixin, SlugMixin
from .user import User, UserRole
from .organization import Organization, OrganizationStatus, SubscriptionTier
#from .organization_user import OrganizationUser  # If you want to separate this too
from .event import Event, EventStatus, EventType
from .attendee import Attendee, RegistrationStatus, AttendanceStatus
from .attendance import AttendanceRecord
from .ticket import Ticket, TicketStatus, TicketType, TicketScanLog, TicketTemplate

__all__ = [
    "BaseModel",
    "TenantMixin", 
    "SlugMixin",
    "User",
    "UserRole",
    "Organization",
    "OrganizationStatus",
    "SubscriptionTier",
    "OrganizationUser",
    "Event",
    "EventStatus",
    "EventType",
    "Attendee",
    "RegistrationStatus",
    "AttendanceStatus",
    "AttendanceRecord",
    "Ticket",
    "TicketStatus",
    "TicketType",
    "TicketScanLog",
    "TicketTemplate"
]

