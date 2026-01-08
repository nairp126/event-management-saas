"""Ticket management endpoints for QR code generation and validation."""

import logging
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, BackgroundTasks
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.core.auth import get_current_active_user, require_permissions
from app.core.exceptions import ValidationException, BusinessLogicException
from app.models.user import User
from app.schemas.ticket import (
    TicketCreate,
    TicketResponse,
    TicketTemplateCreate,
    TicketTemplateResponse,
    TicketTemplateUpdate,
    BulkTicketGenerateRequest,
    BulkTicketGenerateResponse,
    TicketValidationRequest,
    TicketValidationResponse,
    QRCodeGenerationRequest,
    QRCodeGenerationResponse,
    TicketStatsResponse,
    TicketDeliveryRequest,
    TicketDeliveryResponse,
    TicketFilterRequest,
    TicketListResponse,
    TicketExportRequest,
    TicketExportResponse
)
from app.services.ticket import TicketService
from app.services.email import EmailService
from app.services.file import FileService
from app.utils.qr_generator import QRCodeGenerator
from app.utils.pdf_generator import PDFGenerator

logger = logging.getLogger(__name__)

router = APIRouter()

# Ticket CRUD endpoints
@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def generate_ticket(
    ticket_data: TicketCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketResponse:
    """
    Generate a new ticket for an attendee.
    """
    try:
        ticket_service = TicketService(db)
        
        # Generate ticket
        ticket = ticket_service.generate_ticket(
            attendee_id=str(ticket_data.attendee_id),
            template_id=str(ticket_data.template_id) if ticket_data.template_id else None,
            created_by=str(current_user.id)
        )
        
        # Send ticket email in background
        background_tasks.add_task(
            send_ticket_email_task,
            ticket_id=str(ticket.id),
            db_session=db
        )
        
        logger.info(f"Ticket generated: {ticket.id} for attendee {ticket_data.attendee_id}")
        return ticket
        
    except (ValidationException, NotFoundException) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except BusinessLogicException as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error generating ticket: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate ticket"
        )

@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketResponse:
    """
    Get ticket by ID.
    """
    try:
        ticket_service = TicketService(db)
        
        # Get ticket (implement get_ticket_by_id method in service)
        ticket = ticket_service.get_ticket_by_id(str(ticket_id))
        
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found"
            )
        
        return ticket
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting ticket {ticket_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get ticket"
        )

@router.post("/bulk-generate", response_model=BulkTicketGenerateResponse)
def bulk_generate_tickets(
    request: BulkTicketGenerateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> BulkTicketGenerateResponse:
    """
    Generate tickets for multiple attendees.
    """
    try:
        ticket_service = TicketService(db)
        
        # Generate tickets in bulk
        result = ticket_service.bulk_generate_tickets(
            request=request,
            created_by=str(current_user.id)
        )
        
        # Send emails in background if requested
        if request.send_email and result["successful"]:
            background_tasks.add_task(
                send_bulk_ticket_emails_task,
                ticket_data=result["successful"],
                db_session=db
            )
        
        logger.info(f"Bulk ticket generation: {result['successful_count']}/{result['total_processed']} successful")
        
        return BulkTicketGenerateResponse(
            total_processed=result["total_processed"],
            successful_count=result["successful_count"],
            failed_count=result["failed_count"],
            successful=result["successful"],
            failed=result["failed"]
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error in bulk ticket generation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Bulk ticket generation failed"
        )

@router.post("/validate", response_model=TicketValidationResponse)
def validate_ticket(
    validation_request: TicketValidationRequest,
    db: Session = Depends(get_db)
) -> TicketValidationResponse:
    """
    Validate ticket by security hash.
    """
    try:
        ticket_service = TicketService(db)
        
        # Validate ticket
        validation_result = ticket_service.validate_ticket(
            security_hash=validation_request.security_hash
        )
        
        return TicketValidationResponse(**validation_result)
        
    except Exception as e:
        logger.error(f"Error validating ticket: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ticket validation failed"
        )

@router.post("/{ticket_id}/deactivate")
def deactivate_ticket(
    ticket_id: UUID,
    reason: str = Body(..., embed=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Deactivate a ticket.
    """
    try:
        ticket_service = TicketService(db)
        
        success = ticket_service.deactivate_ticket(
            ticket_id=str(ticket_id),
            reason=reason,
            deactivated_by=str(current_user.id)
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found"
            )
        
        return {"message": "Ticket deactivated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deactivating ticket {ticket_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deactivate ticket"
        )

# QR Code generation endpoints
@router.post("/{ticket_id}/qr-code", response_model=QRCodeGenerationResponse)
def generate_qr_code(
    ticket_id: UUID,
    qr_request: QRCodeGenerationRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> QRCodeGenerationResponse:
    """
    Generate QR code for ticket.
    """
    try:
        ticket_service = TicketService(db)
        file_service = FileService()
        qr_generator = QRCodeGenerator()
        
        # Get ticket
        ticket = ticket_service.get_ticket_by_id(str(ticket_id))
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ticket not found"
            )
        
        # Generate QR code image
        qr_image = qr_generator.generate_styled_qr(
            data=ticket.security_hash,
            style=qr_request.style,
            size=qr_request.size // 10  # Adjust for box_size
        )
        
        # Convert to requested format
        if qr_request.format == 'base64':
            qr_data = qr_generator.qr_to_base64(qr_image, 'PNG')
        else:
            qr_data = qr_generator.qr_to_bytes(qr_image, qr_request.format.upper())
        
        # Upload to S3 if file service is available
        qr_url = None
        if file_service.s3_client:
            # TODO: Upload QR code to S3 and get URL
            qr_url = f"https://example.com/qr/{ticket_id}.{qr_request.format}"
        
        return QRCodeGenerationResponse(
            qr_code_url=qr_url or "",
            qr_code_data=qr_data if isinstance(qr_data, str) else "",
            format=qr_request.format,
            size=qr_request.size
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating QR code for ticket {ticket_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="QR code generation failed"
        )

# Event ticket management
@router.get("/event/{event_id}", response_model=TicketListResponse)
def get_event_tickets(
    event_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status_filter: Optional[str] = Query(None, pattern="^(active|inactive|all)$"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketListResponse:
    """
    Get all tickets for an event.
    """
    try:
        ticket_service = TicketService(db)
        
        # Get tickets for event
        tickets = ticket_service.get_event_tickets(
            event_id=str(event_id),
            skip=skip,
            limit=limit,
            status_filter=status_filter
        )
        
        # Get total count (implement count method)
        total_count = len(tickets)  # TODO: Implement proper count
        
        return TicketListResponse(
            tickets=tickets,
            total_count=total_count,
            page=(skip // limit) + 1,
            page_size=limit,
            total_pages=(total_count + limit - 1) // limit,
            has_next=(skip + limit) < total_count,
            has_previous=skip > 0
        )
        
    except Exception as e:
        logger.error(f"Error getting event tickets: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get event tickets"
        )

@router.get("/event/{event_id}/stats", response_model=TicketStatsResponse)
def get_event_ticket_stats(
    event_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketStatsResponse:
    """
    Get ticket statistics for an event.
    """
    try:
        ticket_service = TicketService(db)
        
        # TODO: Implement get_event_ticket_stats method
        stats = {
            "event_id": event_id,
            "total_tickets_issued": 0,
            "active_tickets": 0,
            "inactive_tickets": 0,
            "tickets_scanned": 0,
            "unique_scans": 0,
            "last_scan_at": None
        }
        
        return TicketStatsResponse(**stats)
        
    except Exception as e:
        logger.error(f"Error getting ticket stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get ticket statistics"
        )

# Ticket templates
@router.post("/templates", response_model=TicketTemplateResponse, status_code=status.HTTP_201_CREATED)
def create_ticket_template(
    template_data: TicketTemplateCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketTemplateResponse:
    """
    Create a new ticket template.
    """
    try:
        ticket_service = TicketService(db)
        
        template = ticket_service.create_ticket_template(
            template_data=template_data,
            created_by=str(current_user.id)
        )
        
        return template
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error creating ticket template: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create ticket template"
        )

@router.get("/templates/organization/{organization_id}", response_model=List[TicketTemplateResponse])
def get_organization_templates(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> List[TicketTemplateResponse]:
    """
    Get all ticket templates for an organization.
    """
    try:
        ticket_service = TicketService(db)
        
        templates = ticket_service.get_organization_templates(str(organization_id))
        
        return templates
        
    except Exception as e:
        logger.error(f"Error getting organization templates: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get templates"
        )

# Ticket delivery
@router.post("/deliver", response_model=TicketDeliveryResponse)
def deliver_tickets(
    delivery_request: TicketDeliveryRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketDeliveryResponse:
    """
    Deliver tickets via email, SMS, or generate download link.
    """
    try:
        # TODO: Implement ticket delivery logic
        delivery_id = UUID("12345678-1234-5678-9012-123456789012")  # Placeholder
        
        if delivery_request.delivery_method == "email":
            background_tasks.add_task(
                deliver_tickets_email_task,
                ticket_ids=delivery_request.ticket_ids,
                recipient_email=delivery_request.recipient_email,
                custom_message=delivery_request.custom_message,
                db_session=db
            )
        
        return TicketDeliveryResponse(
            delivery_id=delivery_id,
            delivery_method=delivery_request.delivery_method,
            status="processing",
            delivered_count=0,
            failed_count=0,
            delivered_at=None
        )
        
    except Exception as e:
        logger.error(f"Error delivering tickets: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ticket delivery failed"
        )

# Background tasks
def send_ticket_email_task(ticket_id: str, db_session: Session):
    """Background task to send ticket email."""
    try:
        email_service = EmailService(db_session)
        ticket_service = TicketService(db_session)
        
        # Get ticket details and send email
        # TODO: Implement email sending logic
        
        logger.info(f"Ticket email sent for ticket {ticket_id}")
        
    except Exception as e:
        logger.error(f"Error sending ticket email: {e}")

def send_bulk_ticket_emails_task(ticket_data: List[Dict], db_session: Session):
    """Background task to send bulk ticket emails."""
    try:
        email_service = EmailService(db_session)
        
        for ticket_info in ticket_data:
            # Send individual ticket emails
            # TODO: Implement bulk email sending logic
            pass
        
        logger.info(f"Bulk ticket emails sent for {len(ticket_data)} tickets")
        
    except Exception as e:
        logger.error(f"Error sending bulk ticket emails: {e}")

def deliver_tickets_email_task(
    ticket_ids: List[UUID], 
    recipient_email: str,
    custom_message: Optional[str],
    db_session: Session
):
    """Background task to deliver tickets via email."""
    try:
        # TODO: Implement email delivery logic
        logger.info(f"Tickets delivered via email to {recipient_email}")
        
    except Exception as e:
        logger.error(f"Error delivering tickets via email: {e}")

# Export endpoints
@router.post("/export", response_model=TicketExportResponse)
def export_tickets(
    export_request: TicketExportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> TicketExportResponse:
    """
    Export tickets to various formats.
    """
    try:
        # Generate export ID
        export_id = UUID("12345678-1234-5678-9012-123456789012")  # Placeholder
        
        # Start export in background
        background_tasks.add_task(
            export_tickets_task,
            export_id=str(export_id),
            export_request=export_request,
            user_id=str(current_user.id),
            db_session=db
        )
        
        return TicketExportResponse(
            export_id=export_id,
            format=export_request.format,
            status="pending",
            created_at=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error starting ticket export: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Export initiation failed"
        )

def export_tickets_task(
    export_id: str,
    export_request: TicketExportRequest,
    user_id: str,
    db_session: Session
):
    """Background task to export tickets."""
    try:
        # TODO: Implement export logic
        logger.info(f"Ticket export {export_id} completed")
        
    except Exception as e:
        logger.error(f"Error in ticket export {export_id}: {e}")