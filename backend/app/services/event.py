"""
Event management service layer.

This module provides business logic for event management, registration handling,
attendee management, and event-related operations.
"""

import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from decimal import Decimal
import re
import asyncio

from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, desc, asc

from app.services.base import BaseService
from app.models.event import Event, EventStatus, EventType
from app.models.attendee import Attendee, RegistrationStatus, AttendanceStatus
from app.models.attendance import AttendanceRecord
from app.models.organization import Organization
from app.schemas.event import *
from app.core.exceptions import *
from app.config.settings import get_settings

settings = get_settings()


class EventService(BaseService[Event, EventCreate, EventUpdate]):
    """Service for event management operations."""
    
    def __init__(self, db: Session):
        super().__init__(db, Event)
    
    def can_create_event(self, tenant_id: uuid.UUID) -> tuple[bool, str]:
        """
        Check if organization can create more events.
        
        Args:
            tenant_id: Organization ID
            
        Returns:
            tuple[bool, str]: (can_create, reason_if_not)
        """
        try:
            # Get organization limits
            organization = self.db.query(Organization).filter(
                Organization.id == tenant_id,
                Organization.is_active == True
            ).first()
            
            if not organization:
                return False, "Organization not found"
            
            # Check subscription status
            if organization.subscription_status not in ["active", "trial"]:
                return False, "Subscription is not active"
            
            # Check trial expiry
            if organization.subscription_status == "trial" and organization.trial_ends_at:
                if datetime.utcnow() > organization.trial_ends_at:
                    return False, "Trial period has expired"
            
            # Check event limits (unlimited = -1)
            if organization.max_events > 0:
                current_events = organization.current_events_count
                if current_events >= organization.max_events:
                    return False, f"Event limit reached ({current_events}/{organization.max_events})"
            
            return True, ""
        
        except Exception as e:
            self.logger.error(f"Error checking event creation limits: {e}")
            return False, "Error checking limits"
    
    async def create_event(
        self,
        event_data: Dict[str, Any],
        tenant_id: uuid.UUID,
        created_by: uuid.UUID
    ) -> EventResponse:
        """
        Create a new event.
        
        Args:
            event_data: Event creation data
            tenant_id: Organization ID
            created_by: User ID who created the event
            
        Returns:
            EventResponse: Created event details
        """
        try:
            # Check if organization can create more events
            can_create, reason = await self.can_create_event(tenant_id)
            if not can_create:
                raise BusinessLogicException(f"Cannot create event: {reason}")
            
            # Generate slug from name
            slug = self._generate_slug(event_data["name"])
            event_data["slug"] = slug
            
            # Set default status
            if "status" not in event_data:
                event_data["status"] = EventStatus.DRAFT
            
            # Validate event dates
            self._validate_event_dates(event_data)
            
            # Create event
            event = await self.create(event_data, tenant_id=tenant_id, created_by=created_by)
            
            # Update organization event count
            await self._update_organization_event_count(tenant_id)
            
            self.logger.info(f"Created event {event.name} with ID {event.id}")
            return self._convert_to_response(event)
        
        except Exception as e:
            self.logger.error(f"Error creating event: {e}")
            raise
    
    def get_events(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        status: Optional[EventStatus] = None,
        event_type: Optional[EventType] = None,
        is_virtual: Optional[bool] = None,
        upcoming_only: bool = False,
        created_by: Optional[uuid.UUID] = None
    ) -> PaginatedEvents:
        """
        Get events with filtering and pagination.
        
        Args:
            tenant_id: Organization ID
            page: Page number
            size: Page size
            search: Search term
            status: Filter by status
            event_type: Filter by event type
            is_virtual: Filter by virtual/in-person
            upcoming_only: Show only upcoming events
            created_by: Filter by creator
            
        Returns:
            PaginatedEvents: Paginated event list
        """
        try:
            # Build query
            query = self.db.query(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            )
            
            # Apply filters
            if search:
                search_term = f"%{search}%"
                query = query.filter(
                    or_(
                        Event.name.ilike(search_term),
                        Event.description.ilike(search_term),
                        Event.location.ilike(search_term)
                    )
                )
            
            if status:
                query = query.filter(Event.status == status)
            
            if event_type:
                query = query.filter(Event.event_type == event_type)
            
            if is_virtual is not None:
                query = query.filter(Event.is_virtual == is_virtual)
            
            if upcoming_only:
                query = query.filter(Event.start_date >= datetime.utcnow())
            
            if created_by:
                query = query.filter(Event.created_by == created_by)
            
            # Apply ordering
            query = query.order_by(desc(Event.start_date))
            
            # Get total count
            total = query.count()
            
            # Apply pagination
            offset = (page - 1) * size
            events = query.offset(offset).limit(size).all()
            
            # Convert to response format
            event_responses = [self._convert_to_response(event) for event in events]
            
            return PaginatedEvents(
                items=event_responses,
                total=total,
                page=page,
                size=size,
                pages=(total + size - 1) // size
            )
        
        except Exception as e:
            self.logger.error(f"Error getting events: {e}")
            raise
    
    async def get_event_by_id(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        include_stats: bool = False
    ) -> EventResponse:
        """
        Get event by ID with optional statistics.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            include_stats: Include event statistics
            
        Returns:
            EventResponse: Event details
        """
        try:
            query = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            )
            
            if include_stats:
                query = query.options(
                    joinedload(Event.attendees),
                    joinedload(Event.attendance_records)
                )
            
            event = query.first()
            if not event:
                raise NotFoundException("Event not found")
            
            response = self._convert_to_response(event)
            
            if include_stats:
                response.stats = await self._get_event_stats(event_id)
            
            return response
        
        except Exception as e:
            self.logger.error(f"Error getting event {event_id}: {e}")
            raise
    
    async def get_event_by_slug(
        self,
        slug: str,
        tenant_id: uuid.UUID,
        include_stats: bool = False
    ) -> EventResponse:
        """
        Get event by slug with optional statistics.
        
        Args:
            slug: Event slug
            tenant_id: Organization ID
            include_stats: Include event statistics
            
        Returns:
            EventResponse: Event details
        """
        try:
            query = self.db.query(Event).filter(
                Event.slug == slug,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            )
            
            if include_stats:
                query = query.options(
                    joinedload(Event.attendees),
                    joinedload(Event.attendance_records)
                )
            
            event = query.first()
            if not event:
                raise NotFoundException("Event not found")
            
            response = self._convert_to_response(event)
            
            if include_stats:
                response.stats = await self._get_event_stats(event.id)
            
            return response
        
        except Exception as e:
            self.logger.error(f"Error getting event by slug {slug}: {e}")
            raise
    
    async def update_event(
        self,
        event_id: uuid.UUID,
        event_data: Dict[str, Any],
        tenant_id: uuid.UUID,
        updated_by: uuid.UUID
    ) -> EventResponse:
        """
        Update an event.
        
        Args:
            event_id: Event ID
            event_data: Update data
            tenant_id: Organization ID
            updated_by: User ID who updated the event
            
        Returns:
            EventResponse: Updated event details
        """
        try:
            # Get existing event
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Check if event can be updated
            if not await self._can_update_event(event, event_data):
                raise BusinessLogicException("Event cannot be updated in current state")
            
            # Validate event dates if provided
            if "start_date" in event_data or "end_date" in event_data:
                date_data = event_data.copy()
                if "start_date" not in date_data:
                    date_data["start_date"] = event.start_date
                if "end_date" not in date_data:
                    date_data["end_date"] = event.end_date
                self._validate_event_dates(date_data)
            
            # Update slug if name changed
            if "name" in event_data and event_data["name"] != event.name:
                event_data["slug"] = self._generate_slug(event_data["name"])
            
            # Update event
            updated_event = await self.update(event_id, event_data, updated_by=updated_by)
            
            self.logger.info(f"Updated event {event.name} with ID {event_id}")
            return self._convert_to_response(updated_event)
        
        except Exception as e:
            self.logger.error(f"Error updating event {event_id}: {e}")
            raise
    
    async def delete_event(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        deleted_by: uuid.UUID
    ) -> bool:
        """
        Delete (soft delete) an event.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            deleted_by: User ID who deleted the event
            
        Returns:
            bool: Success status
        """
        try:
            # Get existing event
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Check if event can be deleted
            if not await self._can_delete_event(event):
                raise BusinessLogicException("Event cannot be deleted in current state")
            
            # Soft delete event
            await self.delete(event_id, deleted_by=deleted_by)
            
            # Update organization event count
            await self._update_organization_event_count(tenant_id)
            
            self.logger.info(f"Deleted event {event.name} with ID {event_id}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error deleting event {event_id}: {e}")
            raise
    
    async def publish_event(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        published_by: uuid.UUID
    ) -> EventResponse:
        """
        Publish an event (change status from draft to published).
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            published_by: User ID who published the event
            
        Returns:
            EventResponse: Updated event details
        """
        try:
            # Get event
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Validate event can be published
            validation_errors = await self._validate_event_for_publishing(event)
            if validation_errors:
                raise ValidationError(f"Event cannot be published: {', '.join(validation_errors)}")
            
            # Update status
            updated_event = await self.update(
                event_id,
                {"status": EventStatus.PUBLISHED, "published_at": datetime.utcnow()},
                updated_by=published_by
            )
            
            self.logger.info(f"Published event {event.name} with ID {event_id}")
            return self._convert_to_response(updated_event)
        
        except Exception as e:
            self.logger.error(f"Error publishing event {event_id}: {e}")
            raise
    
    async def cancel_event(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        cancelled_by: uuid.UUID,
        cancellation_reason: Optional[str] = None
    ) -> EventResponse:
        """
        Cancel an event.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            cancelled_by: User ID who cancelled the event
            cancellation_reason: Reason for cancellation
            
        Returns:
            EventResponse: Updated event details
        """
        try:
            # Get event
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Check if event can be cancelled
            if event.status == EventStatus.CANCELLED:
                raise BusinessLogicException("Event is already cancelled")
            
            if event.status == EventStatus.COMPLETED:
                raise BusinessLogicException("Cannot cancel a completed event")
            
            # Update status
            update_data = {
                "status": EventStatus.CANCELLED,
                "cancelled_at": datetime.utcnow()
            }
            if cancellation_reason:
                update_data["cancellation_reason"] = cancellation_reason
            
            updated_event = await self.update(event_id, update_data, updated_by=cancelled_by)
            
            # TODO: Send cancellation notifications to attendees
            
            self.logger.info(f"Cancelled event {event.name} with ID {event_id}")
            return self._convert_to_response(updated_event)
        
        except Exception as e:
            self.logger.error(f"Error cancelling event {event_id}: {e}")
            raise
    
    async def duplicate_event(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        new_name: Optional[str] = None,
        new_start_date: Optional[datetime] = None,
        new_end_date: Optional[datetime] = None
    ) -> EventResponse:
        """
        Duplicate an existing event.
        
        Args:
            event_id: Event ID to duplicate
            tenant_id: Organization ID
            created_by: User ID who created the duplicate
            new_name: New name for the duplicate (optional)
            new_start_date: New start date (optional)
            new_end_date: New end date (optional)
            
        Returns:
            EventResponse: Duplicated event details
        """
        try:
            # Get original event
            original_event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not original_event:
                raise NotFoundException("Event not found")
            
            # Check if organization can create more events
            can_create, reason = await self.can_create_event(tenant_id)
            if not can_create:
                raise BusinessLogicException(f"Cannot duplicate event: {reason}")
            
            # Prepare duplicate data
            duplicate_data = {
                "name": new_name or f"{original_event.name} (Copy)",
                "description": original_event.description,
                "event_type": original_event.event_type,
                "start_date": new_start_date or original_event.start_date,
                "end_date": new_end_date or original_event.end_date,
                "timezone": original_event.timezone,
                "location": original_event.location,
                "venue": original_event.venue,
                "address": original_event.address,
                "is_virtual": original_event.is_virtual,
                "virtual_url": original_event.virtual_url,
                "max_attendees": original_event.max_attendees,
                "registration_opens_at": original_event.registration_opens_at,
                "registration_closes_at": original_event.registration_closes_at,
                "requires_approval": original_event.requires_approval,
                "is_paid": original_event.is_paid,
                "ticket_price": original_event.ticket_price,
                "currency": original_event.currency,
                "tags": original_event.tags,
                "settings": original_event.settings,
                "status": EventStatus.DRAFT
            }
            
            # Create duplicate
            duplicate_event = await self.create_event(duplicate_data, tenant_id, created_by)
            
            self.logger.info(f"Duplicated event {original_event.name} to {duplicate_event.name}")
            return duplicate_event
        
        except Exception as e:
            self.logger.error(f"Error duplicating event {event_id}: {e}")
            raise
    
    # Private helper methods
    def _generate_slug(self, name: str) -> str:
        """Generate URL-safe slug from event name."""
        # Convert to lowercase and replace spaces with hyphens
        slug = re.sub(r'[^a-zA-Z0-9\s-]', '', name.lower())
        slug = re.sub(r'\s+', '-', slug).strip('-')
        
        # Ensure uniqueness by appending number if needed
        base_slug = slug
        counter = 1
        while self.db.query(Event).filter(Event.slug == slug, Event.is_active == True).first():
            slug = f"{base_slug}-{counter}"
            counter += 1
        
        return slug
    
    def _validate_event_dates(self, event_data: Dict[str, Any]) -> None:
        """Validate event dates."""
        start_date = event_data.get("start_date")
        end_date = event_data.get("end_date")
        
        if start_date and end_date:
            if end_date <= start_date:
                raise ValidationError("End date must be after start date")
        
        # Check registration dates if provided
        reg_opens = event_data.get("registration_opens_at")
        reg_closes = event_data.get("registration_closes_at")
        
        if reg_opens and start_date:
            if reg_opens >= start_date:
                raise ValidationError("Registration must open before event starts")
        
        if reg_closes and start_date:
            if reg_closes >= start_date:
                raise ValidationError("Registration must close before event starts")
        
        if reg_opens and reg_closes:
            if reg_closes <= reg_opens:
                raise ValidationError("Registration close date must be after open date")
    
    def _can_update_event(self, event: Event, update_data: Dict[str, Any]) -> bool:
        """Check if event can be updated."""
        # Cannot update cancelled or completed events (except to reopen)
        if event.status in [EventStatus.CANCELLED, EventStatus.COMPLETED]:
            if "status" not in update_data:
                return False
        
        # Cannot change certain fields for published events with attendees
        if event.status == EventStatus.PUBLISHED:
            attendee_count = self.db.query(Attendee).filter(
                Attendee.event_id == event.id,
                Attendee.status == RegistrationStatus.CONFIRMED
            ).count()
            
            if attendee_count > 0:
                restricted_fields = ["max_attendees", "ticket_price", "is_paid"]
                if any(field in update_data for field in restricted_fields):
                    return False
        
        return True
    
    def _can_delete_event(self, event: Event) -> bool:
        """Check if event can be deleted."""
        # Cannot delete published events with confirmed attendees
        if event.status == EventStatus.PUBLISHED:
            attendee_count = self.db.query(Attendee).filter(
                Attendee.event_id == event.id,
                Attendee.status == RegistrationStatus.CONFIRMED
            ).count()
            
            if attendee_count > 0:
                return False
        
        # Cannot delete completed events
        if event.status == EventStatus.COMPLETED:
            return False
        
        return True
    
    def _validate_event_for_publishing(self, event: Event) -> List[str]:
        """Validate event before publishing."""
        errors = []
        
        if not event.name:
            errors.append("Event name is required")
        
        if not event.start_date:
            errors.append("Start date is required")
        
        if not event.end_date:
            errors.append("End date is required")
        
        if event.start_date and event.start_date <= datetime.utcnow():
            errors.append("Cannot publish events that have already started")
        
        if not event.is_virtual and not event.location:
            errors.append("Location is required for in-person events")
        
        if event.is_virtual and not event.virtual_url:
            errors.append("Virtual URL is required for virtual events")
        
        if event.is_paid and not event.ticket_price:
            errors.append("Ticket price is required for paid events")
        
        return errors
    
    async def _get_event_stats(self, event_id: uuid.UUID) -> EventStats:
        """Get event statistics."""
        try:
            # Get attendee statistics
            attendee_stats = self.db.query(
                Attendee.status,
                func.count(Attendee.id).label('count')
            ).filter(
                Attendee.event_id == event_id
            ).group_by(Attendee.status).all()
            
            stats_dict = {status: count for status, count in attendee_stats}
            
            # Get attendance statistics
            attendance_stats = self.db.query(
                AttendanceRecord.status,
                func.count(AttendanceRecord.id).label('count')
            ).filter(
                AttendanceRecord.event_id == event_id
            ).group_by(AttendanceRecord.status).all()
            
            attendance_dict = {status: count for status, count in attendance_stats}
            
            # Get check-in times
            checkins_by_hour = self.db.query(
                func.extract('hour', AttendanceRecord.checked_in_at).label('hour'),
                func.count(AttendanceRecord.id).label('count')
            ).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.status == AttendanceStatus.CHECKED_IN
            ).group_by(func.extract('hour', AttendanceRecord.checked_in_at)).all()
            
            checkin_times = {int(hour): count for hour, count in checkins_by_hour}
            
            return EventStats(
                total_registered=stats_dict.get(RegistrationStatus.CONFIRMED, 0) + stats_dict.get(RegistrationStatus.PENDING, 0),
                confirmed_attendees=stats_dict.get(RegistrationStatus.CONFIRMED, 0),
                pending_approvals=stats_dict.get(RegistrationStatus.PENDING, 0),
                cancelled_registrations=stats_dict.get(RegistrationStatus.CANCELLED, 0),
                checked_in=attendance_dict.get(AttendanceStatus.CHECKED_IN, 0),
                no_shows=attendance_dict.get(AttendanceStatus.NO_SHOW, 0),
                checkin_times=checkin_times,
                attendance_rate=round(
                    (attendance_dict.get(AttendanceStatus.CHECKED_IN, 0) / 
                     max(stats_dict.get(RegistrationStatus.CONFIRMED, 0), 1)) * 100, 2
                )
            )
        
        except Exception as e:
            self.logger.error(f"Error getting event stats for {event_id}: {e}")
            return EventStats()
    
    def _update_organization_event_count(self, tenant_id: uuid.UUID) -> None:
        """Update organization's current event count."""
        try:
            active_events_count = self.db.query(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True,
                Event.status.in_([EventStatus.DRAFT, EventStatus.PUBLISHED, EventStatus.ONGOING])
            ).count()
            
            self.db.query(Organization).filter(
                Organization.id == tenant_id
            ).update({"current_events_count": active_events_count})
            
            self.db.commit()
        
        except Exception as e:
            self.logger.error(f"Error updating organization event count: {e}")
            self.db.rollback()
    
    def _convert_to_response(self, event: Event) -> EventResponse:
        """Convert Event model to EventResponse."""
        return EventResponse(
            id=event.id,
            name=event.name,
            slug=event.slug,
            description=event.description,
            event_type=event.event_type,
            status=event.status,
            start_date=event.start_date,
            end_date=event.end_date,
            timezone=event.timezone,
            location=event.location,
            venue=event.venue,
            address=event.address,
            is_virtual=event.is_virtual,
            virtual_url=event.virtual_url,
            max_attendees=event.max_attendees,
            registration_opens_at=event.registration_opens_at,
            registration_closes_at=event.registration_closes_at,
            requires_approval=event.requires_approval,
            is_paid=event.is_paid,
            ticket_price=event.ticket_price,
            currency=event.currency,
            tags=event.tags or [],
            settings=event.settings or {},
            published_at=event.published_at,
            cancelled_at=event.cancelled_at,
            cancellation_reason=event.cancellation_reason,
            created_at=event.created_at,
            updated_at=event.updated_at,
            created_by=event.created_by,
            tenant_id=event.tenant_id
        )


class AttendeeService:
    """Service for attendee management operations."""
    
    def __init__(self, db: Session):
        self.db = db
        from app.config.logging import get_logger
        self.logger = get_logger(__name__)
    
    async def register_attendee(
        self,
        registration_data: AttendeePublicRegistration,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> AttendeeResponse:
        """
        Register an attendee for an event.
        
        Args:
            registration_data: Registration data
            event_id: Event ID
            tenant_id: Organization ID
            
        Returns:
            AttendeeResponse: Registration details
        """
        try:
            # Get event and validate
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Check if registration is open
            if not await self._is_registration_open(event):
                raise BusinessLogicException("Registration is not currently open")
            
            # Check if event is full
            if await self._is_event_full(event):
                raise BusinessLogicException("Event is full")
            
            # Check if attendee already registered
            existing = self.db.query(Attendee).filter(
                Attendee.event_id == event_id,
                Attendee.email == registration_data.email,
                Attendee.status != RegistrationStatus.CANCELLED
            ).first()
            
            if existing:
                raise BusinessLogicException("Attendee already registered for this event")
            
            # Create attendee record
            attendee_data = {
                "event_id": event_id,
                "email": registration_data.email,
                "first_name": registration_data.first_name,
                "last_name": registration_data.last_name,
                "phone": registration_data.phone,
                "organization": registration_data.organization,
                "job_title": registration_data.job_title,
                "dietary_requirements": registration_data.dietary_requirements,
                "accessibility_requirements": registration_data.accessibility_requirements,
                "emergency_contact": registration_data.emergency_contact,
                "custom_fields": registration_data.custom_fields or {},
                "status": RegistrationStatus.PENDING if event.requires_approval else RegistrationStatus.CONFIRMED,
                "registration_source": "direct",
                "tenant_id": tenant_id
            }
            
            attendee = Attendee(**attendee_data)
            self.db.add(attendee)
            self.db.commit()
            self.db.refresh(attendee)
            
            # TODO: Send confirmation/approval email
            # TODO: Generate QR code ticket if confirmed
            
            self.logger.info(f"Registered attendee {attendee.email} for event {event_id}")
            return self._convert_attendee_to_response(attendee)
        
        except Exception as e:
            self.logger.error(f"Error registering attendee: {e}")
            self.db.rollback()
            raise
    
    def _is_registration_open(self, event: Event) -> bool:
        """Check if registration is currently open for the event."""
        now = datetime.utcnow()
        
        # Event must be published
        if event.status != EventStatus.PUBLISHED:
            return False
        
        # Check if registration period is defined and current
        if event.registration_opens_at and now < event.registration_opens_at:
            return False
        
        if event.registration_closes_at and now > event.registration_closes_at:
            return False
        
        # Event must not have started yet
        if event.start_date and now >= event.start_date:
            return False
        
        return True
    
    def _is_event_full(self, event: Event) -> bool:
        """Check if event has reached maximum capacity."""
        if not event.max_attendees:
            return False
        
        confirmed_count = self.db.query(Attendee).filter(
            Attendee.event_id == event.id,
            Attendee.status == RegistrationStatus.CONFIRMED
        ).count()
        
        return confirmed_count >= event.max_attendees
    
    def get_attendees(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        page: int = 1,
        size: int = 20,
        search: Optional[str] = None,
        status: Optional[RegistrationStatus] = None,
        include_attendance: bool = False
    ) -> PaginatedAttendees:
        """
        Get attendees for an event with filtering and pagination.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            page: Page number
            size: Page size
            search: Search term
            status: Filter by registration status
            include_attendance: Include attendance records
            
        Returns:
            PaginatedAttendees: Paginated attendee list
        """
        try:
            # Verify event exists and belongs to tenant
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Build query
            query = self.db.query(Attendee).filter(
                Attendee.event_id == event_id
            )
            
            if include_attendance:
                query = query.options(joinedload(Attendee.attendance_record))
            
            # Apply filters
            if search:
                search_term = f"%{search}%"
                query = query.filter(
                    or_(
                        Attendee.first_name.ilike(search_term),
                        Attendee.last_name.ilike(search_term),
                        Attendee.email.ilike(search_term),
                        Attendee.organization.ilike(search_term)
                    )
                )
            
            if status:
                query = query.filter(Attendee.status == status)
            
            # Apply ordering
            query = query.order_by(asc(Attendee.first_name), asc(Attendee.last_name))
            
            # Get total count
            total = query.count()
            
            # Apply pagination
            offset = (page - 1) * size
            attendees = query.offset(offset).limit(size).all()
            
            # Convert to response format
            attendee_responses = [self._convert_attendee_to_response(attendee) for attendee in attendees]
            
            return PaginatedAttendees(
                items=attendee_responses,
                total=total,
                page=page,
                size=size,
                pages=(total + size - 1) // size
            )
        
        except Exception as e:
            self.logger.error(f"Error getting attendees for event {event_id}: {e}")
            raise
    
    def get_attendee(
        self,
        attendee_id: uuid.UUID,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        include_attendance: bool = False
    ) -> AttendeeResponse:
        """
        Get attendee details.
        
        Args:
            attendee_id: Attendee ID
            event_id: Event ID
            tenant_id: Organization ID
            include_attendance: Include attendance record
            
        Returns:
            AttendeeResponse: Attendee details
        """
        try:
            query = self.db.query(Attendee).filter(
                Attendee.id == attendee_id,
                Attendee.event_id == event_id
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            )
            
            if include_attendance:
                query = query.options(joinedload(Attendee.attendance_record))
            
            attendee = query.first()
            if not attendee:
                raise NotFoundException("Attendee not found")
            
            return self._convert_attendee_to_response(attendee)
        
        except Exception as e:
            self.logger.error(f"Error getting attendee {attendee_id}: {e}")
            raise
    
    def update_attendee(
        self,
        attendee_id: uuid.UUID,
        attendee_data: Dict[str, Any],
        event_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> AttendeeResponse:
        """
        Update attendee information.
        
        Args:
            attendee_id: Attendee ID
            attendee_data: Update data
            event_id: Event ID
            tenant_id: Organization ID
            
        Returns:
            AttendeeResponse: Updated attendee details
        """
        try:
            # Get attendee
            attendee = self.db.query(Attendee).filter(
                Attendee.id == attendee_id,
                Attendee.event_id == event_id
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not attendee:
                raise NotFoundException("Attendee not found")
            
            # Update attendee
            for field, value in attendee_data.items():
                if hasattr(attendee, field):
                    setattr(attendee, field, value)
            
            attendee.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(attendee)
            
            self.logger.info(f"Updated attendee {attendee_id}")
            return self._convert_attendee_to_response(attendee)
        
        except Exception as e:
            self.logger.error(f"Error updating attendee {attendee_id}: {e}")
            self.db.rollback()
            raise
    
    async def approve_attendee(
        self,
        attendee_id: uuid.UUID,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        approved_by: uuid.UUID
    ) -> AttendeeResponse:
        """
        Approve a pending attendee registration.
        
        Args:
            attendee_id: Attendee ID
            event_id: Event ID
            tenant_id: Organization ID
            approved_by: User ID who approved
            
        Returns:
            AttendeeResponse: Updated attendee details
        """
        try:
            # Get attendee
            attendee = self.db.query(Attendee).filter(
                Attendee.id == attendee_id,
                Attendee.event_id == event_id,
                Attendee.status == RegistrationStatus.PENDING
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not attendee:
                raise NotFoundException("Pending attendee not found")
            
            # Check if event is full
            event = attendee.event
            if await self._is_event_full(event):
                raise BusinessLogicException("Cannot approve - event is full")
            
            # Approve attendee
            attendee.status = RegistrationStatus.CONFIRMED
            attendee.approved_at = datetime.utcnow()
            attendee.approved_by = approved_by
            attendee.updated_at = datetime.utcnow()
            
            self.db.commit()
            self.db.refresh(attendee)
            
            # TODO: Send approval email
            # TODO: Generate QR code ticket
            
            self.logger.info(f"Approved attendee {attendee_id} for event {event_id}")
            return self._convert_attendee_to_response(attendee)
        
        except Exception as e:
            self.logger.error(f"Error approving attendee {attendee_id}: {e}")
            self.db.rollback()
            raise
    
    async def reject_attendee(
        self,
        attendee_id: uuid.UUID,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        rejected_by: uuid.UUID,
        rejection_reason: Optional[str] = None
    ) -> bool:
        """
        Reject a pending attendee registration.
        
        Args:
            attendee_id: Attendee ID
            event_id: Event ID
            tenant_id: Organization ID
            rejected_by: User ID who rejected
            rejection_reason: Reason for rejection
            
        Returns:
            bool: Success status
        """
        try:
            # Get attendee
            attendee = self.db.query(Attendee).filter(
                Attendee.id == attendee_id,
                Attendee.event_id == event_id,
                Attendee.status == RegistrationStatus.PENDING
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not attendee:
                raise NotFoundException("Pending attendee not found")
            
            # Reject attendee
            attendee.status = RegistrationStatus.REJECTED
            attendee.rejected_at = datetime.utcnow()
            attendee.rejected_by = rejected_by
            if rejection_reason:
                attendee.rejection_reason = rejection_reason
            attendee.updated_at = datetime.utcnow()
            
            self.db.commit()
            
            # TODO: Send rejection email
            
            self.logger.info(f"Rejected attendee {attendee_id} for event {event_id}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error rejecting attendee {attendee_id}: {e}")
            self.db.rollback()
            raise
    
    def cancel_registration(
        self,
        attendee_id: uuid.UUID,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        cancelled_by: Optional[uuid.UUID] = None,
        cancellation_reason: Optional[str] = None
    ) -> bool:
        """
        Cancel an attendee registration.
        
        Args:
            attendee_id: Attendee ID
            event_id: Event ID
            tenant_id: Organization ID
            cancelled_by: User ID who cancelled (optional for self-cancellation)
            cancellation_reason: Reason for cancellation
            
        Returns:
            bool: Success status
        """
        try:
            # Get attendee
            attendee = self.db.query(Attendee).filter(
                Attendee.id == attendee_id,
                Attendee.event_id == event_id,
                Attendee.status.in_([RegistrationStatus.CONFIRMED, RegistrationStatus.PENDING])
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not attendee:
                raise NotFoundException("Attendee registration not found")
            
            # Cancel registration
            attendee.status = RegistrationStatus.CANCELLED
            attendee.cancelled_at = datetime.utcnow()
            if cancelled_by:
                attendee.cancelled_by = cancelled_by
            if cancellation_reason:
                attendee.cancellation_reason = cancellation_reason
            attendee.updated_at = datetime.utcnow()
            
            self.db.commit()
            
            # TODO: Send cancellation confirmation email
            # TODO: Process refund if applicable
            
            self.logger.info(f"Cancelled registration for attendee {attendee_id}")
            return True
        
        except Exception as e:
            self.logger.error(f"Error cancelling registration for attendee {attendee_id}: {e}")
            self.db.rollback()
            raise
    
    def bulk_import_attendees(
        self,
        attendees_data: List[Dict[str, Any]],
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        imported_by: uuid.UUID
    ) -> BulkImportResult:
        """
        Import multiple attendees from CSV or similar source.
        
        Args:
            attendees_data: List of attendee data
            event_id: Event ID
            tenant_id: Organization ID
            imported_by: User ID who imported
            
        Returns:
            BulkImportResult: Import results
        """
        try:
            # Get event and validate
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            successful_imports = []
            failed_imports = []
            
            for idx, attendee_data in enumerate(attendees_data):
                try:
                    # Validate required fields
                    if not attendee_data.get("email"):
                        failed_imports.append({
                            "row": idx + 1,
                            "email": attendee_data.get("email", ""),
                            "error": "Email is required"
                        })
                        continue
                    
                    # Check for duplicates
                    existing = self.db.query(Attendee).filter(
                        Attendee.event_id == event_id,
                        Attendee.email == attendee_data["email"],
                        Attendee.status != RegistrationStatus.CANCELLED
                    ).first()
                    
                    if existing:
                        failed_imports.append({
                            "row": idx + 1,
                            "email": attendee_data["email"],
                            "error": "Already registered"
                        })
                        continue
                    
                    # Create attendee
                    attendee = Attendee(
                        event_id=event_id,
                        email=attendee_data["email"],
                        first_name=attendee_data.get("first_name", ""),
                        last_name=attendee_data.get("last_name", ""),
                        phone=attendee_data.get("phone"),
                        organization=attendee_data.get("organization"),
                        job_title=attendee_data.get("job_title"),
                        status=RegistrationStatus.CONFIRMED,  # Auto-confirm bulk imports
                        registration_source="bulk_import",
                        tenant_id=tenant_id,
                        created_by=imported_by
                    )
                    
                    self.db.add(attendee)
                    successful_imports.append(attendee_data["email"])
                
                except Exception as e:
                    failed_imports.append({
                        "row": idx + 1,
                        "email": attendee_data.get("email", ""),
                        "error": str(e)
                    })
            
            # Commit successful imports
            self.db.commit()
            
            result = BulkImportResult(
                total_processed=len(attendees_data),
                successful_imports=len(successful_imports),
                failed_imports=len(failed_imports),
                errors=failed_imports
            )
            
            self.logger.info(f"Bulk import completed for event {event_id}: {result.successful_imports} successful, {result.failed_imports} failed")
            return result
        
        except Exception as e:
            self.logger.error(f"Error in bulk import for event {event_id}: {e}")
            self.db.rollback()
            raise
    
    async def export_attendees(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        include_attendance: bool = False,
        format: str = "csv"
    ) -> bytes:
        """
        Export attendees to CSV or Excel format.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            include_attendance: Include attendance data
            format: Export format (csv, xlsx)
            
        Returns:
            bytes: Exported data
        """
        try:
            # Get attendees
            query = self.db.query(Attendee).filter(
                Attendee.event_id == event_id
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            )
            
            if include_attendance:
                query = query.options(joinedload(Attendee.attendance_record))
            
            attendees = query.all()
            
            if not attendees:
                raise NotFoundException("No attendees found")
            
            # Convert to export format
            if format.lower() == "csv":
                return await self._export_to_csv(attendees, include_attendance)
            elif format.lower() == "xlsx":
                return await self._export_to_excel(attendees, include_attendance)
            else:
                raise ValidationError("Unsupported export format")
        
        except Exception as e:
            self.logger.error(f"Error exporting attendees for event {event_id}: {e}")
            raise
    
    async def _export_to_csv(self, attendees: List[Attendee], include_attendance: bool) -> bytes:
        """Export attendees to CSV format."""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        headers = [
            "First Name", "Last Name", "Email", "Phone", "Organization", 
            "Job Title", "Status", "Registered At"
        ]
        
        if include_attendance:
            headers.extend(["Check-in Status", "Checked In At", "Checked Out At"])
        
        writer.writerow(headers)
        
        # Write data
        for attendee in attendees:
            row = [
                attendee.first_name,
                attendee.last_name,
                attendee.email,
                attendee.phone or "",
                attendee.organization or "",
                attendee.job_title or "",
                attendee.status.value,
                attendee.created_at.isoformat() if attendee.created_at else ""
            ]
            
            if include_attendance:
                if attendee.attendance_record:
                    row.extend([
                        attendee.attendance_record.status.value,
                        attendee.attendance_record.checked_in_at.isoformat() if attendee.attendance_record.checked_in_at else "",
                        attendee.attendance_record.checked_out_at.isoformat() if attendee.attendance_record.checked_out_at else ""
                    ])
                else:
                    row.extend(["", "", ""])
            
            writer.writerow(row)
        
        return output.getvalue().encode('utf-8')
    
    async def _export_to_excel(self, attendees: List[Attendee], include_attendance: bool) -> bytes:
        """Export attendees to Excel format."""
        import openpyxl
        from openpyxl.utils import get_column_letter
        import io
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Attendees"
        
        # Write headers
        headers = [
            "First Name", "Last Name", "Email", "Phone", "Organization", 
            "Job Title", "Status", "Registered At"
        ]
        
        if include_attendance:
            headers.extend(["Check-in Status", "Checked In At", "Checked Out At"])
        
        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        
        # Write data
        for row_idx, attendee in enumerate(attendees, 2):
            ws.cell(row=row_idx, column=1, value=attendee.first_name)
            ws.cell(row=row_idx, column=2, value=attendee.last_name)
            ws.cell(row=row_idx, column=3, value=attendee.email)
            ws.cell(row=row_idx, column=4, value=attendee.phone or "")
            ws.cell(row=row_idx, column=5, value=attendee.organization or "")
            ws.cell(row=row_idx, column=6, value=attendee.job_title or "")
            ws.cell(row=row_idx, column=7, value=attendee.status.value)
            ws.cell(row=row_idx, column=8, value=attendee.created_at)
            
            if include_attendance:
                col_offset = 8
                if attendee.attendance_record:
                    ws.cell(row=row_idx, column=col_offset + 1, value=attendee.attendance_record.status.value)
                    ws.cell(row=row_idx, column=col_offset + 2, value=attendee.attendance_record.checked_in_at)
                    ws.cell(row=row_idx, column=col_offset + 3, value=attendee.attendance_record.checked_out_at)
        
        # Auto-adjust column widths
        for column_cells in ws.columns:
            length = max(len(str(cell.value or "")) for cell in column_cells)
            ws.column_dimensions[get_column_letter(column_cells[0].column)].width = min(length + 2, 50)
        
        # Save to bytes
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output.read()
    
    def _convert_attendee_to_response(self, attendee: Attendee) -> AttendeeResponse:
        """Convert Attendee model to AttendeeResponse."""
        response_data = {
            "id": attendee.id,
            "event_id": attendee.event_id,
            "email": attendee.email,
            "first_name": attendee.first_name,
            "last_name": attendee.last_name,
            "phone": attendee.phone,
            "organization": attendee.organization,
            "job_title": attendee.job_title,
            "dietary_requirements": attendee.dietary_requirements,
            "accessibility_requirements": attendee.accessibility_requirements,
            "emergency_contact": attendee.emergency_contact,
            "custom_fields": attendee.custom_fields or {},
            "status": attendee.status,
            "registration_source": attendee.registration_source,
            "registered_at": attendee.created_at,
            "approved_at": attendee.approved_at,
            "rejected_at": attendee.rejected_at,
            "cancelled_at": attendee.cancelled_at,
            "qr_code": attendee.qr_code,
            "ticket_url": attendee.ticket_url
        }
        
        # Include attendance record if available
        if hasattr(attendee, 'attendance_record') and attendee.attendance_record:
            response_data["attendance"] = {
                "status": attendee.attendance_record.status,
                "checked_in_at": attendee.attendance_record.checked_in_at,
                "checked_out_at": attendee.attendance_record.checked_out_at,
                "check_in_method": attendee.attendance_record.check_in_method,
                "notes": attendee.attendance_record.notes
            }
        
        return AttendeeResponse(**response_data)


class AttendanceService:
    """Service for attendance tracking operations."""
    
    def __init__(self, db: Session):
        self.db = db
        from app.config.logging import get_logger
        self.logger = get_logger(__name__)
    
    async def check_in_attendee(
        self,
        attendee_id: Optional[uuid.UUID] = None,
        qr_code: Optional[str] = None,
        email: Optional[str] = None,
        event_id: uuid.UUID = None,
        tenant_id: uuid.UUID = None,
        check_in_method: str = "qr_scan",
        checked_in_by: Optional[uuid.UUID] = None,
        notes: Optional[str] = None
    ) -> AttendanceResponse:
        """
        Check in an attendee to an event.
        
        Args:
            attendee_id: Attendee ID (optional)
            qr_code: QR code for check-in (optional)
            email: Email for manual check-in (optional)
            event_id: Event ID
            tenant_id: Organization ID
            check_in_method: Method used for check-in
            checked_in_by: User ID who performed check-in
            notes: Optional notes
            
        Returns:
            AttendanceResponse: Check-in details
        """
        try:
            # Find attendee by one of the identifiers
            attendee = None
            
            if attendee_id:
                attendee = self.db.query(Attendee).filter(
                    Attendee.id == attendee_id,
                    Attendee.status == RegistrationStatus.CONFIRMED
                ).first()
            elif qr_code:
                attendee = self.db.query(Attendee).filter(
                    Attendee.qr_code == qr_code,
                    Attendee.status == RegistrationStatus.CONFIRMED
                ).first()
            elif email and event_id:
                attendee = self.db.query(Attendee).filter(
                    Attendee.email == email,
                    Attendee.event_id == event_id,
                    Attendee.status == RegistrationStatus.CONFIRMED
                ).first()
            
            if not attendee:
                raise NotFoundException("Attendee not found or not confirmed")
            
            # Verify event belongs to tenant
            if tenant_id and attendee.event.tenant_id != tenant_id:
                raise NotFoundException("Attendee not found")
            
            # Check if attendee is already checked in
            existing_record = self.db.query(AttendanceRecord).filter(
                AttendanceRecord.attendee_id == attendee.id,
                AttendanceRecord.event_id == attendee.event_id
            ).first()
            
            if existing_record and existing_record.status == AttendanceStatus.CHECKED_IN:
                raise BusinessLogicException("Attendee is already checked in")
            
            # Create or update attendance record
            now = datetime.utcnow()
            
            if existing_record:
                existing_record.status = AttendanceStatus.CHECKED_IN
                existing_record.checked_in_at = now
                existing_record.check_in_method = check_in_method
                existing_record.checked_in_by = checked_in_by
                if notes:
                    existing_record.notes = notes
                existing_record.updated_at = now
                attendance_record = existing_record
            else:
                attendance_record = AttendanceRecord(
                    event_id=attendee.event_id,
                    attendee_id=attendee.id,
                    status=AttendanceStatus.CHECKED_IN,
                    checked_in_at=now,
                    check_in_method=check_in_method,
                    checked_in_by=checked_in_by,
                    notes=notes,
                    tenant_id=attendee.event.tenant_id
                )
                self.db.add(attendance_record)
            
            self.db.commit()
            self.db.refresh(attendance_record)
            
            self.logger.info(f"Checked in attendee {attendee.id} for event {attendee.event_id}")
            return self._convert_attendance_to_response(attendance_record, attendee)
        
        except Exception as e:
            self.logger.error(f"Error checking in attendee: {e}")
            self.db.rollback()
            raise
    
    async def check_out_attendee(
        self,
        attendee_id: uuid.UUID,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        checked_out_by: Optional[uuid.UUID] = None,
        notes: Optional[str] = None
    ) -> AttendanceResponse:
        """
        Check out an attendee from an event.
        
        Args:
            attendee_id: Attendee ID
            event_id: Event ID
            tenant_id: Organization ID
            checked_out_by: User ID who performed check-out
            notes: Optional notes
            
        Returns:
            AttendanceResponse: Check-out details
        """
        try:
            # Get attendance record
            attendance_record = self.db.query(AttendanceRecord).filter(
                AttendanceRecord.attendee_id == attendee_id,
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.status == AttendanceStatus.CHECKED_IN
            ).join(Event).filter(
                Event.tenant_id == tenant_id
            ).first()
            
            if not attendance_record:
                raise NotFoundException("Check-in record not found")
            
            # Update attendance record
            now = datetime.utcnow()
            attendance_record.checked_out_at = now
            attendance_record.checked_out_by = checked_out_by
            if notes:
                existing_notes = attendance_record.notes or ""
                attendance_record.notes = f"{existing_notes}\nCheck-out: {notes}".strip()
            attendance_record.updated_at = now
            
            self.db.commit()
            self.db.refresh(attendance_record)
            
            # Get attendee for response
            attendee = self.db.query(Attendee).filter(Attendee.id == attendee_id).first()
            
            self.logger.info(f"Checked out attendee {attendee_id} from event {event_id}")
            return self._convert_attendance_to_response(attendance_record, attendee)
        
        except Exception as e:
            self.logger.error(f"Error checking out attendee: {e}")
            self.db.rollback()
            raise
    
    def get_attendance_records(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        page: int = 1,
        size: int = 20,
        status: Optional[AttendanceStatus] = None,
        search: Optional[str] = None
    ) -> PaginatedAttendanceRecords:
        """
        Get attendance records for an event.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            page: Page number
            size: Page size
            status: Filter by attendance status
            search: Search term
            
        Returns:
            PaginatedAttendanceRecords: Paginated attendance records
        """
        try:
            # Build query
            query = self.db.query(AttendanceRecord).filter(
                AttendanceRecord.event_id == event_id
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).join(Attendee).options(
                joinedload(AttendanceRecord.attendee)
            )
            
            # Apply filters
            if status:
                query = query.filter(AttendanceRecord.status == status)
            
            if search:
                search_term = f"%{search}%"
                query = query.filter(
                    or_(
                        Attendee.first_name.ilike(search_term),
                        Attendee.last_name.ilike(search_term),
                        Attendee.email.ilike(search_term)
                    )
                )
            
            # Apply ordering
            query = query.order_by(desc(AttendanceRecord.checked_in_at))
            
            # Get total count
            total = query.count()
            
            # Apply pagination
            offset = (page - 1) * size
            records = query.offset(offset).limit(size).all()
            
            # Convert to response format
            record_responses = [
                self._convert_attendance_to_response(record, record.attendee) 
                for record in records
            ]
            
            return PaginatedAttendanceRecords(
                items=record_responses,
                total=total,
                page=page,
                size=size,
                pages=(total + size - 1) // size
            )
        
        except Exception as e:
            self.logger.error(f"Error getting attendance records for event {event_id}: {e}")
            raise
    
    def mark_no_shows(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        marked_by: uuid.UUID
    ) -> int:
        """
        Mark all non-checked-in confirmed attendees as no-shows.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            marked_by: User ID who marked no-shows
            
        Returns:
            int: Number of attendees marked as no-show
        """
        try:
            # Verify event exists and belongs to tenant
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Get confirmed attendees who haven't checked in
            attendees_without_checkin = self.db.query(Attendee).filter(
                Attendee.event_id == event_id,
                Attendee.status == RegistrationStatus.CONFIRMED,
                ~Attendee.id.in_(
                    self.db.query(AttendanceRecord.attendee_id).filter(
                        AttendanceRecord.event_id == event_id,
                        AttendanceRecord.status == AttendanceStatus.CHECKED_IN
                    )
                )
            ).all()
            
            no_show_count = 0
            now = datetime.utcnow()
            
            for attendee in attendees_without_checkin:
                # Create no-show attendance record
                attendance_record = AttendanceRecord(
                    event_id=event_id,
                    attendee_id=attendee.id,
                    status=AttendanceStatus.NO_SHOW,
                    marked_as_no_show_at=now,
                    marked_as_no_show_by=marked_by,
                    tenant_id=tenant_id
                )
                self.db.add(attendance_record)
                no_show_count += 1
            
            self.db.commit()
            
            self.logger.info(f"Marked {no_show_count} attendees as no-show for event {event_id}")
            return no_show_count
        
        except Exception as e:
            self.logger.error(f"Error marking no-shows for event {event_id}: {e}")
            self.db.rollback()
            raise
    
    def get_attendance_statistics(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> AttendanceStatistics:
        """
        Get attendance statistics for an event.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            
        Returns:
            AttendanceStatistics: Attendance statistics
        """
        try:
            # Verify event exists
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Get total confirmed attendees
            total_confirmed = self.db.query(Attendee).filter(
                Attendee.event_id == event_id,
                Attendee.status == RegistrationStatus.CONFIRMED
            ).count()
            
            # Get attendance statistics
            attendance_stats = self.db.query(
                AttendanceRecord.status,
                func.count(AttendanceRecord.id).label('count')
            ).filter(
                AttendanceRecord.event_id == event_id
            ).group_by(AttendanceRecord.status).all()
            
            stats_dict = {status: count for status, count in attendance_stats}
            
            checked_in = stats_dict.get(AttendanceStatus.CHECKED_IN, 0)
            no_shows = stats_dict.get(AttendanceStatus.NO_SHOW, 0)
            
            # Calculate attendance rate
            attendance_rate = (checked_in / max(total_confirmed, 1)) * 100
            
            # Get hourly check-in distribution
            hourly_checkins = self.db.query(
                func.extract('hour', AttendanceRecord.checked_in_at).label('hour'),
                func.count(AttendanceRecord.id).label('count')
            ).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.status == AttendanceStatus.CHECKED_IN,
                AttendanceRecord.checked_in_at.isnot(None)
            ).group_by(func.extract('hour', AttendanceRecord.checked_in_at)).all()
            
            checkin_distribution = {int(hour): count for hour, count in hourly_checkins}
            
            # Get check-in methods distribution
            checkin_methods = self.db.query(
                AttendanceRecord.check_in_method,
                func.count(AttendanceRecord.id).label('count')
            ).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.status == AttendanceStatus.CHECKED_IN
            ).group_by(AttendanceRecord.check_in_method).all()
            
            method_distribution = {method: count for method, count in checkin_methods}
            
            return AttendanceStatistics(
                total_confirmed=total_confirmed,
                total_checked_in=checked_in,
                total_no_shows=no_shows,
                attendance_rate=round(attendance_rate, 2),
                checkin_distribution=checkin_distribution,
                method_distribution=method_distribution
            )
        
        except Exception as e:
            self.logger.error(f"Error getting attendance statistics for event {event_id}: {e}")
            raise
    
    async def export_attendance_report(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID,
        format: str = "csv"
    ) -> bytes:
        """
        Export attendance report for an event.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            format: Export format (csv, xlsx)
            
        Returns:
            bytes: Exported report data
        """
        try:
            # Get attendance records with attendee information
            records = self.db.query(AttendanceRecord).filter(
                AttendanceRecord.event_id == event_id
            ).join(Event).filter(
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).join(Attendee).options(
                joinedload(AttendanceRecord.attendee)
            ).all()
            
            if not records:
                raise NotFoundException("No attendance records found")
            
            # Convert to export format
            if format.lower() == "csv":
                return await self._export_attendance_to_csv(records)
            elif format.lower() == "xlsx":
                return await self._export_attendance_to_excel(records)
            else:
                raise ValidationError("Unsupported export format")
        
        except Exception as e:
            self.logger.error(f"Error exporting attendance report for event {event_id}: {e}")
            raise
    
    async def _export_attendance_to_csv(self, records: List[AttendanceRecord]) -> bytes:
        """Export attendance records to CSV format."""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        headers = [
            "First Name", "Last Name", "Email", "Organization", "Status",
            "Check-in Method", "Checked In At", "Checked Out At", 
            "Duration (minutes)", "Notes"
        ]
        writer.writerow(headers)
        
        # Write data
        for record in records:
            attendee = record.attendee
            duration = ""
            
            if record.checked_in_at and record.checked_out_at:
                delta = record.checked_out_at - record.checked_in_at
                duration = str(int(delta.total_seconds() / 60))
            
            row = [
                attendee.first_name,
                attendee.last_name,
                attendee.email,
                attendee.organization or "",
                record.status.value,
                record.check_in_method or "",
                record.checked_in_at.isoformat() if record.checked_in_at else "",
                record.checked_out_at.isoformat() if record.checked_out_at else "",
                duration,
                record.notes or ""
            ]
            writer.writerow(row)
        
        return output.getvalue().encode('utf-8')
    
    async def _export_attendance_to_excel(self, records: List[AttendanceRecord]) -> bytes:
        """Export attendance records to Excel format."""
        import openpyxl
        from openpyxl.utils import get_column_letter
        from openpyxl.styles import Font, PatternFill
        import io
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Attendance Report"
        
        # Style for headers
        header_font = Font(bold=True)
        header_fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
        
        # Write headers
        headers = [
            "First Name", "Last Name", "Email", "Organization", "Status",
            "Check-in Method", "Checked In At", "Checked Out At", 
            "Duration (minutes)", "Notes"
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
        
        # Write data
        for row_idx, record in enumerate(records, 2):
            attendee = record.attendee
            duration = ""
            
            if record.checked_in_at and record.checked_out_at:
                delta = record.checked_out_at - record.checked_in_at
                duration = int(delta.total_seconds() / 60)
            
            ws.cell(row=row_idx, column=1, value=attendee.first_name)
            ws.cell(row=row_idx, column=2, value=attendee.last_name)
            ws.cell(row=row_idx, column=3, value=attendee.email)
            ws.cell(row=row_idx, column=4, value=attendee.organization or "")
            ws.cell(row=row_idx, column=5, value=record.status.value)
            ws.cell(row=row_idx, column=6, value=record.check_in_method or "")
            ws.cell(row=row_idx, column=7, value=record.checked_in_at)
            ws.cell(row=row_idx, column=8, value=record.checked_out_at)
            ws.cell(row=row_idx, column=9, value=duration)
            ws.cell(row=row_idx, column=10, value=record.notes or "")
        
        # Auto-adjust column widths
        for column_cells in ws.columns:
            length = max(len(str(cell.value or "")) for cell in column_cells)
            ws.column_dimensions[get_column_letter(column_cells[0].column)].width = min(length + 2, 50)
        
        # Save to bytes
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output.read()
    
    def _convert_attendance_to_response(
        self, 
        record: AttendanceRecord, 
        attendee: Attendee
    ) -> AttendanceResponse:
        """Convert AttendanceRecord to AttendanceResponse."""
        duration_minutes = None
        if record.checked_in_at and record.checked_out_at:
            delta = record.checked_out_at - record.checked_in_at
            duration_minutes = int(delta.total_seconds() / 60)
        
        return AttendanceResponse(
            id=record.id,
            event_id=record.event_id,
            attendee_id=record.attendee_id,
            attendee_name=f"{attendee.first_name} {attendee.last_name}".strip(),
            attendee_email=attendee.email,
            status=record.status,
            check_in_method=record.check_in_method,
            checked_in_at=record.checked_in_at,
            checked_out_at=record.checked_out_at,
            duration_minutes=duration_minutes,
            notes=record.notes,
            checked_in_by=record.checked_in_by,
            checked_out_by=record.checked_out_by
        )


# Additional utility functions and classes

class EventAnalyticsService:
    """Service for event analytics and reporting."""
    
    def __init__(self, db: Session):
        self.db = db
        from app.config.logging import get_logger
        self.logger = get_logger(__name__)
    
    async def get_event_dashboard_data(
        self,
        event_id: uuid.UUID,
        tenant_id: uuid.UUID
    ) -> EventDashboardData:
        """
        Get comprehensive dashboard data for an event.
        
        Args:
            event_id: Event ID
            tenant_id: Organization ID
            
        Returns:
            EventDashboardData: Dashboard data
        """
        try:
            # Get event
            event = self.db.query(Event).filter(
                Event.id == event_id,
                Event.tenant_id == tenant_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Get registration statistics
            registration_stats = await self._get_registration_stats(event_id)
            
            # Get attendance statistics
            attendance_stats = await self._get_attendance_dashboard_stats(event_id)
            
            # Get revenue statistics (if paid event)
            revenue_stats = None
            if event.is_paid:
                revenue_stats = await self._get_revenue_stats(event_id)
            
            # Get recent activities
            recent_activities = await self._get_recent_activities(event_id)
            
            return EventDashboardData(
                event_id=event_id,
                event_name=event.name,
                event_status=event.status,
                registration_stats=registration_stats,
                attendance_stats=attendance_stats,
                revenue_stats=revenue_stats,
                recent_activities=recent_activities,
                generated_at=datetime.utcnow()
            )
        
        except Exception as e:
            self.logger.error(f"Error getting dashboard data for event {event_id}: {e}")
            raise
    
    async def _get_registration_stats(self, event_id: uuid.UUID) -> Dict[str, Any]:
        """Get registration statistics for dashboard."""
        stats = self.db.query(
            Attendee.status,
            func.count(Attendee.id).label('count')
        ).filter(
            Attendee.event_id == event_id
        ).group_by(Attendee.status).all()
        
        stats_dict = {status.value: count for status, count in stats}
        
        # Get registration trend (last 30 days)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        daily_registrations = self.db.query(
            func.date(Attendee.created_at).label('date'),
            func.count(Attendee.id).label('count')
        ).filter(
            Attendee.event_id == event_id,
            Attendee.created_at >= thirty_days_ago
        ).group_by(func.date(Attendee.created_at)).all()
        
        registration_trend = {str(date): count for date, count in daily_registrations}
        
        return {
            "total": sum(stats_dict.values()),
            "confirmed": stats_dict.get("confirmed", 0),
            "pending": stats_dict.get("pending", 0),
            "cancelled": stats_dict.get("cancelled", 0),
            "rejected": stats_dict.get("rejected", 0),
            "trend": registration_trend
        }
    
    async def _get_attendance_dashboard_stats(self, event_id: uuid.UUID) -> Dict[str, Any]:
        """Get attendance statistics for dashboard."""
        stats = self.db.query(
            AttendanceRecord.status,
            func.count(AttendanceRecord.id).label('count')
        ).filter(
            AttendanceRecord.event_id == event_id
        ).group_by(AttendanceRecord.status).all()
        
        stats_dict = {status.value: count for status, count in stats}
        
        # Get check-in trend (hourly for event day)
        hourly_checkins = self.db.query(
            func.extract('hour', AttendanceRecord.checked_in_at).label('hour'),
            func.count(AttendanceRecord.id).label('count')
        ).filter(
            AttendanceRecord.event_id == event_id,
            AttendanceRecord.status == AttendanceStatus.CHECKED_IN,
            AttendanceRecord.checked_in_at.isnot(None)
        ).group_by(func.extract('hour', AttendanceRecord.checked_in_at)).all()
        
        checkin_trend = {int(hour): count for hour, count in hourly_checkins}
        
        return {
            "checked_in": stats_dict.get("checked_in", 0),
            "no_shows": stats_dict.get("no_show", 0),
            "checkin_trend": checkin_trend
        }
    
    async def _get_revenue_stats(self, event_id: uuid.UUID) -> Dict[str, Any]:
        """Get revenue statistics for paid events."""
        # This would integrate with payment processing system
        # For now, return basic calculation based on confirmed attendees
        
        event = self.db.query(Event).filter(Event.id == event_id).first()
        if not event or not event.is_paid:
            return None
        
        confirmed_count = self.db.query(Attendee).filter(
            Attendee.event_id == event_id,
            Attendee.status == RegistrationStatus.CONFIRMED
        ).count()
        
        total_revenue = confirmed_count * (event.ticket_price or 0)
        
        return {
            "total_revenue": float(total_revenue),
            "tickets_sold": confirmed_count,
            "average_ticket_price": float(event.ticket_price or 0),
            "currency": event.currency
        }
    
    async def _get_recent_activities(self, event_id: uuid.UUID) -> List[Dict[str, Any]]:
        """Get recent activities for the event."""
        activities = []
        
        # Recent registrations
        recent_registrations = self.db.query(Attendee).filter(
            Attendee.event_id == event_id
        ).order_by(desc(Attendee.created_at)).limit(5).all()
        
        for attendee in recent_registrations:
            activities.append({
                "type": "registration",
                "description": f"{attendee.first_name} {attendee.last_name} registered",
                "timestamp": attendee.created_at,
                "user_email": attendee.email
            })
        
        # Recent check-ins
        recent_checkins = self.db.query(AttendanceRecord).filter(
            AttendanceRecord.event_id == event_id,
            AttendanceRecord.status == AttendanceStatus.CHECKED_IN
        ).join(Attendee).order_by(desc(AttendanceRecord.checked_in_at)).limit(5).all()
        
        for record in recent_checkins:
            activities.append({
                "type": "checkin",
                "description": f"{record.attendee.first_name} {record.attendee.last_name} checked in",
                "timestamp": record.checked_in_at,
                "user_email": record.attendee.email
            })
        
        # Sort by timestamp descending
        activities.sort(key=lambda x: x["timestamp"], reverse=True)
        return activities[:10]  # Return latest 10 activities


# Export all services for easy import
__all__ = [
    "EventService",
    "AttendeeService", 
    "AttendanceService",
    "EventAnalyticsService"
]