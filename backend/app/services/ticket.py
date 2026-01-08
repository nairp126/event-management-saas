"""Ticket generation and management service."""

import logging
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from sqlalchemy import and_, func
from sqlalchemy.orm import joinedload

from app.config.settings import settings
from app.core.exceptions import ValidationException, BusinessLogicException, NotFoundException
from app.models.event import Event
from app.models.attendee import Attendee
from app.models.ticket import Ticket, TicketScanLog, TicketTemplate
from app.schemas.ticket import (
    TicketCreate,
    TicketResponse,
    TicketTemplateCreate,
    TicketTemplateResponse,
    BulkTicketGenerateRequest
)
from .base import BaseService

logger = logging.getLogger(__name__)

class TicketService(BaseService):
    """Service for ticket generation and management."""
    
    def __init__(self, db_session):
        super().__init__(db_session)
    
    def generate_security_hash(self, attendee_id: str, event_id: str) -> str:
        """Generate secure hash for ticket."""
        # Create unique string combining multiple elements
        base_string = f"{attendee_id}:{event_id}:{datetime.utcnow().isoformat()}:{secrets.token_hex(16)}"
        
        # Generate SHA-256 hash
        hash_object = hashlib.sha256(base_string.encode())
        return hash_object.hexdigest()
    
    def generate_ticket(
        self, 
        attendee_id: str, 
        template_id: str = None,
        created_by: str = None
    ) -> TicketResponse:
        """Generate ticket for attendee."""
        try:
            # Get attendee with event info
            attendee = self.db_session.query(Attendee).filter(
                Attendee.id == attendee_id,
                Attendee.is_deleted == False
            ).options(
                joinedload(Attendee.event)
            ).first()
            
            if not attendee:
                raise NotFoundException("Attendee not found")
            
            if attendee.registration_status not in ["confirmed", "approved"]:
                raise ValidationException(f"Cannot generate ticket for attendee with status: {attendee.registration_status}")
            
            event = attendee.event
            if not event or event.is_deleted:
                raise NotFoundException("Event not found")
            
            # Check if ticket already exists
            existing_ticket = self.db_session.query(Ticket).filter(
                Ticket.attendee_id == attendee_id,
                Ticket.is_active == True
            ).first()
            
            if existing_ticket:
                logger.warning(f"Ticket already exists for attendee {attendee_id}")
                return self._format_ticket_response(existing_ticket, attendee, event)
            
            # Get ticket template
            template = None
            if template_id:
                template = self.db_session.query(TicketTemplate).filter(
                    TicketTemplate.id == template_id,
                    TicketTemplate.is_active == True
                ).first()
            else:
                # Get default template for event's organization
                template = self.db_session.query(TicketTemplate).filter(
                    TicketTemplate.organization_id == event.organization_id,
                    TicketTemplate.is_default == True,
                    TicketTemplate.is_active == True
                ).first()
            
            # Generate security hash
            security_hash = self.generate_security_hash(attendee_id, str(event.id))
            
            # Generate ticket number
            ticket_number = self._generate_ticket_number(event.id)
            
            # Create ticket
            ticket = Ticket(
                attendee_id=attendee_id,
                event_id=event.id,
                ticket_number=ticket_number,
                security_hash=security_hash,
                ticket_type=attendee.ticket_type or "general",
                template_id=template.id if template else None,
                qr_code_data=security_hash,  # QR contains the security hash
                issued_at=datetime.utcnow(),
                valid_from=event.start_datetime - timedelta(hours=1) if event.start_datetime else datetime.utcnow(),
                valid_until=event.end_datetime + timedelta(hours=2) if event.end_datetime else None,
                is_active=True,
                created_by=created_by
            )
            
            self.db_session.add(ticket)
            self.db_session.commit()
            
            logger.info(f"Generated ticket {ticket.ticket_number} for attendee {attendee_id}")
            
            return self._format_ticket_response(ticket, attendee, event, template)
            
        except Exception as e:
            self.db_session.rollback()
            if isinstance(e, (ValidationException, NotFoundException)):
                raise
            logger.error(f"Ticket generation error: {e}")
            raise BusinessLogicException("Failed to generate ticket")
    
    def _generate_ticket_number(self, event_id: str) -> str:
        """Generate unique ticket number for event."""
        # Get the next sequence number for this event
        last_ticket = self.db_session.query(Ticket).filter(
            Ticket.event_id == event_id
        ).order_by(Ticket.created_at.desc()).first()
        
        sequence = 1
        if last_ticket and last_ticket.ticket_number:
            # Extract sequence from last ticket number (format: EVT-XXXX-YYYY)
            try:
                parts = last_ticket.ticket_number.split('-')
                if len(parts) >= 3:
                    sequence = int(parts[-1]) + 1
            except (ValueError, IndexError):
                sequence = 1
        
        # Format: EVT-{first_8_chars_of_event_id}-{sequence:04d}
        event_short = str(event_id)[:8].upper()
        return f"EVT-{event_short}-{sequence:04d}"
    
    def _format_ticket_response(
        self, 
        ticket: Ticket, 
        attendee: Attendee, 
        event: Event,
        template: TicketTemplate = None
    ) -> TicketResponse:
        """Format ticket response."""
        return TicketResponse(
            id=str(ticket.id),
            attendee_id=str(ticket.attendee_id),
            event_id=str(ticket.event_id),
            ticket_number=ticket.ticket_number,
            security_hash=ticket.security_hash,
            ticket_type=ticket.ticket_type,
            qr_code_data=ticket.qr_code_data,
            issued_at=ticket.issued_at,
            valid_from=ticket.valid_from,
            valid_until=ticket.valid_until,
            is_active=ticket.is_active,
            attendee_name=f"{attendee.first_name} {attendee.last_name}",
            attendee_email=attendee.email,
            event_title=event.title,
            event_start=event.start_datetime,
            event_location=event.location,
            template_name=template.name if template else None
        )
    
    def bulk_generate_tickets(
        self,
        request: BulkTicketGenerateRequest,
        created_by: str
    ) -> Dict[str, Any]:
        """Generate tickets for multiple attendees."""
        results = {
            "successful": [],
            "failed": [],
            "total_processed": len(request.attendee_ids),
            "successful_count": 0,
            "failed_count": 0
        }
        
        for attendee_id in request.attendee_ids:
            try:
                ticket = self.generate_ticket(
                    attendee_id=attendee_id,
                    template_id=request.template_id,
                    created_by=created_by
                )
                
                results["successful"].append({
                    "attendee_id": attendee_id,
                    "ticket": ticket
                })
                results["successful_count"] += 1
                
            except Exception as e:
                results["failed"].append({
                    "attendee_id": attendee_id,
                    "error": str(e)
                })
                results["failed_count"] += 1
                logger.warning(f"Bulk ticket generation failed for attendee {attendee_id}: {e}")
        
        return results
    
    def validate_ticket(self, security_hash: str) -> Dict[str, Any]:
        """Validate ticket and return ticket info."""
        try:
            ticket = self.db_session.query(Ticket).filter(
                Ticket.security_hash == security_hash,
                Ticket.is_active == True
            ).options(
                joinedload(Ticket.attendee),
                joinedload(Ticket.event)
            ).first()
            
            if not ticket:
                return {
                    "valid": False,
                    "reason": "Ticket not found or inactive"
                }
            
            now = datetime.utcnow()
            
            # Check validity period
            if ticket.valid_from and now < ticket.valid_from:
                return {
                    "valid": False,
                    "reason": "Ticket not yet valid"
                }
            
            if ticket.valid_until and now > ticket.valid_until:
                return {
                    "valid": False,
                    "reason": "Ticket has expired"
                }
            
            # Check if event is active
            event = ticket.event
            if not event or event.is_deleted or event.status not in ["published"]:
                return {
                    "valid": False,
                    "reason": "Event is not active"
                }
            
            # Check attendee status
            attendee = ticket.attendee
            if not attendee or attendee.is_deleted:
                return {
                    "valid": False,
                    "reason": "Attendee record not found"
                }
            
            if attendee.registration_status not in ["confirmed", "approved"]:
                return {
                    "valid": False,
                    "reason": f"Attendee registration status: {attendee.registration_status}"
                }
            
            return {
                "valid": True,
                "ticket": self._format_ticket_response(ticket, attendee, event),
                "attendee": {
                    "id": str(attendee.id),
                    "name": f"{attendee.first_name} {attendee.last_name}",
                    "email": attendee.email,
                    "ticket_type": attendee.ticket_type
                },
                "event": {
                    "id": str(event.id),
                    "title": event.title,
                    "start_datetime": event.start_datetime,
                    "location": event.location
                }
            }
            
        except Exception as e:
            logger.error(f"Ticket validation error: {e}")
            return {
                "valid": False,
                "reason": "Ticket validation failed"
            }
    
    def log_ticket_scan(
        self,
        ticket_id: str,
        scan_type: str,
        location: str = None,
        scanned_by: str = None,
        is_valid: bool = True,
        notes: str = None
    ) -> None:
        """Log ticket scan event."""
        try:
            scan_log = TicketScanLog(
                ticket_id=ticket_id,
                scanned_at=datetime.utcnow(),
                scan_type=scan_type,  # check_in, check_out, validation
                location=location,
                scanned_by=scanned_by,
                is_valid=is_valid,
                notes=notes
            )
            
            self.db_session.add(scan_log)
            self.db_session.commit()
            
        except Exception as e:
            logger.error(f"Error logging ticket scan: {e}")
            self.db_session.rollback()
    
    def get_ticket_scan_history(self, ticket_id: str) -> List[Dict[str, Any]]:
        """Get scan history for a ticket."""
        try:
            scans = self.db_session.query(TicketScanLog).filter(
                TicketScanLog.ticket_id == ticket_id
            ).order_by(TicketScanLog.scanned_at.desc()).all()
            
            return [
                {
                    "id": str(scan.id),
                    "scanned_at": scan.scanned_at,
                    "scan_type": scan.scan_type,
                    "location": scan.location,
                    "scanned_by": scan.scanned_by,
                    "is_valid": scan.is_valid,
                    "notes": scan.notes
                }
                for scan in scans
            ]
            
        except Exception as e:
            logger.error(f"Error getting ticket scan history: {e}")
            return []
    
    def deactivate_ticket(self, ticket_id: str, reason: str = None, deactivated_by: str = None) -> bool:
        """Deactivate a ticket."""
        try:
            ticket = self.db_session.query(Ticket).filter(
                Ticket.id == ticket_id
            ).first()
            
            if not ticket:
                raise NotFoundException("Ticket not found")
            
            ticket.is_active = False
            ticket.deactivated_at = datetime.utcnow()
            ticket.deactivation_reason = reason
            ticket.updated_by = deactivated_by
            
            self.db_session.commit()
            
            logger.info(f"Deactivated ticket {ticket_id}. Reason: {reason}")
            return True
            
        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error deactivating ticket: {e}")
            return False
    
    def create_ticket_template(
        self,
        template_data: TicketTemplateCreate,
        created_by: str
    ) -> TicketTemplateResponse:
        """Create a new ticket template."""
        try:
            # If this is set as default, unset other default templates
            if template_data.is_default:
                self.db_session.query(TicketTemplate).filter(
                    TicketTemplate.organization_id == template_data.organization_id,
                    TicketTemplate.is_default == True
                ).update({"is_default": False})
            
            template = TicketTemplate(
                **template_data.dict(),
                created_by=created_by
            )
            
            self.db_session.add(template)
            self.db_session.commit()
            
            return TicketTemplateResponse(
                id=str(template.id),
                organization_id=str(template.organization_id),
                name=template.name,
                description=template.description,
                design_config=template.design_config,
                is_default=template.is_default,
                is_active=template.is_active,
                created_at=template.created_at
            )
            
        except Exception as e:
            self.db_session.rollback()
            logger.error(f"Error creating ticket template: {e}")
            raise BusinessLogicException("Failed to create ticket template")
    
    def get_organization_templates(self, organization_id: str) -> List[TicketTemplateResponse]:
        """Get all ticket templates for an organization."""
        try:
            templates = self.db_session.query(TicketTemplate).filter(
                TicketTemplate.organization_id == organization_id,
                TicketTemplate.is_active == True
            ).order_by(TicketTemplate.is_default.desc(), TicketTemplate.name).all()
            
            return [
                TicketTemplateResponse(
                    id=str(template.id),
                    organization_id=str(template.organization_id),
                    name=template.name,
                    description=template.description,
                    design_config=template.design_config,
                    is_default=template.is_default,
                    is_active=template.is_active,
                    created_at=template.created_at
                )
                for template in templates
            ]
            
        except Exception as e:
            logger.error(f"Error getting organization templates: {e}")
            return []
    
    def get_event_tickets(
        self,
        event_id: str,
        skip: int = 0,
        limit: int = 100,
        status_filter: str = None
    ) -> List[TicketResponse]:
        """Get tickets for an event."""
        try:
            query = self.db_session.query(Ticket).filter(
                Ticket.event_id == event_id
            ).options(
                joinedload(Ticket.attendee),
                joinedload(Ticket.event)
            )
            
            # Apply status filter
            if status_filter == "active":
                query = query.filter(Ticket.is_active == True)
            elif status_filter == "inactive":
                query = query.filter(Ticket.is_active == False)
            
            # Order by creation time
            query = query.order_by(Ticket.created_at.desc())
            
            # Apply pagination
            tickets = query.offset(skip).limit(limit).all()
            
            return [
                self._format_ticket_response(ticket, ticket.attendee, ticket.event)
                for ticket in tickets
            ]
            
        except Exception as e:
            logger.error(f"Error getting event tickets: {e}")
            return []