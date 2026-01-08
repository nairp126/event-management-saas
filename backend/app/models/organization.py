"""
Organization model separated from user models.

This module contains the Organization model for multi-tenant SaaS functionality.
"""

import uuid
from datetime import datetime
from typing import Optional, List
from enum import Enum

from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, Session

from .base import BaseModel, SlugMixin


class SubscriptionTier(str, Enum):
    """Subscription tier enumeration."""
    FREE = "free"
    BASIC = "basic"
    PREMIUM = "premium"
    ENTERPRISE = "enterprise"


class OrganizationStatus(str, Enum):
    """Organization status enumeration."""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"
    TRIAL = "trial"


class Organization(BaseModel, SlugMixin):
    """
    Organization model for multi-tenant SaaS.
    
    Each organization represents a separate tenant with isolated data.
    """
    
    __tablename__ = "organizations"
    __table_args__ = {"extend_existing": True}
    # Basic Information
    name = Column(
        String(200),
        nullable=False,
        doc="Organization name"
    )
    
    display_name = Column(
        String(200),
        nullable=True,
        doc="Display name for the organization"
    )
    
    description = Column(
        Text,
        nullable=True,
        doc="Organization description"
    )
    
    # Contact Information
    email = Column(
        String(255),
        nullable=True,
        doc="Organization contact email"
    )
    
    phone = Column(
        String(20),
        nullable=True,
        doc="Organization contact phone"
    )
    
    website = Column(
        String(255),
        nullable=True,
        doc="Organization website URL"
    )
    
    # Address Information
    address_line1 = Column(
        String(255),
        nullable=True,
        doc="Address line 1"
    )
    
    address_line2 = Column(
        String(255),
        nullable=True,
        doc="Address line 2"
    )
    
    city = Column(
        String(100),
        nullable=True,
        doc="City"
    )
    
    state = Column(
        String(100),
        nullable=True,
        doc="State/Province"
    )
    
    postal_code = Column(
        String(20),
        nullable=True,
        doc="Postal/ZIP code"
    )
    
    country = Column(
        String(2),
        nullable=True,
        doc="Country code (ISO 3166-1 alpha-2)"
    )
    
    # Subscription Information
    subscription_tier = Column(
        SQLEnum(SubscriptionTier),
        default=SubscriptionTier.FREE,
        nullable=False,
        doc="Current subscription tier"
    )
    
    subscription_status = Column(
        SQLEnum(OrganizationStatus),
        default=OrganizationStatus.TRIAL,
        nullable=False,
        doc="Organization status"
    )
    
    subscription_expires_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Subscription expiration date"
    )
    
    trial_ends_at = Column(
        DateTime(timezone=True),
        nullable=True,
        doc="Trial period end date"
    )
    
    # Billing Information
    billing_email = Column(
        String(255),
        nullable=True,
        doc="Billing contact email"
    )
    
    stripe_customer_id = Column(
        String(100),
        nullable=True,
        doc="Stripe customer ID"
    )
    
    # Usage Limits and Stats
    max_events = Column(
        Integer,
        default=10,
        nullable=False,
        doc="Maximum number of events allowed"
    )
    
    max_attendees_per_event = Column(
        Integer,
        default=100,
        nullable=False,
        doc="Maximum attendees per event"
    )
    
    max_users = Column(
        Integer,
        default=5,
        nullable=False,
        doc="Maximum number of users in organization"
    )
    
    current_events_count = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Current number of active events"
    )
    
    current_users_count = Column(
        Integer,
        default=0,
        nullable=False,
        doc="Current number of users"
    )
    
    # Features and Settings
    settings = Column(
        Text,
        nullable=True,
        doc="JSON settings for organization customization"
    )
    
    logo_url = Column(
        String(500),
        nullable=True,
        doc="URL to organization logo"
    )
    
    brand_color = Column(
        String(7),
        nullable=True,
        doc="Brand color hex code (e.g., #FF5733)"
    )
    
    timezone = Column(
        String(50),
        default="UTC",
        nullable=False,
        doc="Organization timezone"
    )
    
    # Relationships
    users = relationship(
        "OrganizationUser",
        back_populates="organization",
        cascade="all, delete-orphan"
    )
    
    events = relationship(
        "Event",
        back_populates="organization",
        cascade="all, delete-orphan"
    )
    
    def __repr__(self) -> str:
        return f"<Organization(name='{self.name}', tier='{self.subscription_tier}')>"
    
    @property
    def is_trial(self) -> bool:
        """Check if organization is in trial period."""
        return self.subscription_status == OrganizationStatus.TRIAL
    
    @property
    def is_active(self) -> bool:
        """Check if organization is active."""
        return self.subscription_status == OrganizationStatus.ACTIVE
    
    @property
    def trial_days_remaining(self) -> Optional[int]:
        """Get number of trial days remaining."""
        if not self.trial_ends_at:
            return None
        
        days = (self.trial_ends_at - datetime.utcnow()).days
        return max(0, days)
    
    def can_create_event(self) -> bool:
        """Check if organization can create more events."""
        return self.current_events_count < self.max_events
    
    def can_add_user(self) -> bool:
        """Check if organization can add more users."""
        return self.current_users_count < self.max_users
