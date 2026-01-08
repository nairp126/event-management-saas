"""
Ticket generation background worker.

This module handles async ticket generation, QR code creation,
PDF generation, and ticket delivery.
"""

import os
import io
import json
import uuid
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from PIL import Image, ImageDraw, ImageFont
import qrcode
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib.colors import black, white, blue
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from app.workers.celery_app import celery_app, log_task_execution, retry_on_exception
from app.config.database import get_db
from app.models.ticket import Ticket, TicketTemplate, TicketStatus
from app.models.event import Event, Attendee
from app.services.s3_service import S3Service
from app.services.email_service import EmailService
from app.utils.encryption import encrypt_data, generate_security_hash


@celery_app.task(bind=True, name="generate_ticket")
@log_task_execution
@retry_on_exception(max_retries=3, countdown=60)
def generate_ticket(self, attendee_id: str, event_id: str, template_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Generate a single ticket for an attendee.
    
    Args:
        attendee_id: Attendee UUID
        event_id: Event UUID
        template_id: Optional template ID for custom design
        
    Returns:
        Dict with ticket generation results
    """
    db = next(get_db())
    s3_service = S3Service()
    
    try:
        # Get attendee and event
        attendee = db.query(Attendee).filter(Attendee.id == attendee_id).first()
        event = db.query(Event).filter(Event.id == event_id).first()
        
        if not attendee or not event:
            raise ValueError("Attendee or Event not found")
        
        # Check if ticket already exists
        existing_ticket = db.query(Ticket).filter(
            Ticket.attendee_id == attendee_id,
            Ticket.event_id == event_id,
            Ticket.is_active == True
        ).first()
        
        if existing_ticket:
            return {
                "success": True,
                "ticket_id": str(existing_ticket.id),
                "message": "Ticket already exists",
                "existing": True
            }
        
        # Generate ticket number
        ticket_number = Ticket.generate_ticket_number(event.id)
        
        # Create ticket record
        ticket = Ticket(
            event_id=event.id,
            attendee_id=attendee.id,
            tenant_id=event.tenant_id,
            ticket_number=ticket_number,
            ticket_type="general",
            status=TicketStatus.PENDING,
            max_uses=1,
            valid_from=event.start_datetime,
            valid_until=event.end_datetime,
            generated_at=datetime.utcnow(),
            generated_by=None,  # System generated
            delivery_method="email"
        )
        
        # Generate security hash
        ticket.security_hash = generate_security_hash(
            f"{ticket.id}{ticket.ticket_number}{event.id}{attendee.id}"
        )
        
        # Generate QR code data
        qr_data = {
            "ticket_id": str(ticket.id),
            "ticket_number": ticket_number,
            "event_id": str(event.id),
            "attendee_id": str(attendee.id),
            "security_hash": ticket.security_hash,
            "generated_at": ticket.generated_at.isoformat()
        }
        ticket.qr_code_data = json.dumps(qr_data)
        
        # Save ticket to database
        db.add(ticket)
        db.commit()
        db.refresh(ticket)
        
        # Generate QR code image
        qr_code_url = await _generate_qr_code_image(ticket, s3_service)
        ticket.qr_code_url = qr_code_url
        
        # Generate PDF ticket
        pdf_url = await _generate_pdf_ticket(ticket, attendee, event, template_id, s3_service)
        ticket.pdf_url = pdf_url
        ticket.pdf_generated_at = datetime.utcnow()
        
        # Update ticket status
        ticket.status = TicketStatus.ACTIVE
        
        db.commit()
        
        # Schedule email delivery
        from app.workers.email_worker import send_ticket_email
        send_ticket_email.delay(str(ticket.id))
        
        return {
            "success": True,
            "ticket_id": str(ticket.id),
            "ticket_number": ticket_number,
            "qr_code_url": qr_code_url,
            "pdf_url": pdf_url,
            "message": "Ticket generated successfully"
        }
        
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="generate_bulk_tickets")
@log_task_execution
@retry_on_exception(max_retries=2, countdown=120)
def generate_bulk_tickets(
    self, 
    event_id: str, 
    attendee_ids: List[str], 
    template_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Generate tickets for multiple attendees.
    
    Args:
        event_id: Event UUID
        attendee_ids: List of attendee UUIDs
        template_id: Optional template ID
        
    Returns:
        Dict with bulk generation results
    """
    results = {
        "success": True,
        "total_requested": len(attendee_ids),
        "successful": 0,
        "failed": 0,
        "errors": [],
        "ticket_ids": []
    }
    
    # Process in batches to avoid memory issues
    batch_size = 10
    batches = [attendee_ids[i:i + batch_size] for i in range(0, len(attendee_ids), batch_size)]
    
    for batch in batches:
        # Create subtasks for each batch
        batch_tasks = []
        for attendee_id in batch:
            task = generate_ticket.delay(attendee_id, event_id, template_id)
            batch_tasks.append((attendee_id, task))
        
        # Wait for batch completion
        for attendee_id, task in batch_tasks:
            try:
                result = task.get(timeout=300)  # 5 minute timeout
                if result["success"]:
                    results["successful"] += 1
                    results["ticket_ids"].append(result["ticket_id"])
                else:
                    results["failed"] += 1
                    results["errors"].append({
                        "attendee_id": attendee_id,
                        "error": result.get("message", "Unknown error")
                    })
            except Exception as e:
                results["failed"] += 1
                results["errors"].append({
                    "attendee_id": attendee_id,
                    "error": str(e)
                })
    
    results["success"] = results["failed"] == 0
    return results


@celery_app.task(bind=True, name="regenerate_ticket")
@log_task_execution
@retry_on_exception(max_retries=2, countdown=60)
def regenerate_ticket(self, ticket_id: str, reason: str = "manual_regeneration") -> Dict[str, Any]:
    """
    Regenerate an existing ticket (new QR code and PDF).
    
    Args:
        ticket_id: Ticket UUID
        reason: Reason for regeneration
        
    Returns:
        Dict with regeneration results
    """
    db = next(get_db())
    s3_service = S3Service()
    
    try:
        # Get ticket and related data
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            raise ValueError("Ticket not found")
        
        attendee = db.query(Attendee).filter(Attendee.id == ticket.attendee_id).first()
        event = db.query(Event).filter(Event.id == ticket.event_id).first()
        
        # Generate new security hash
        ticket.security_hash = generate_security_hash(
            f"{ticket.id}{ticket.ticket_number}{event.id}{attendee.id}{datetime.utcnow().isoformat()}"
        )
        
        # Update QR code data
        qr_data = json.loads(ticket.qr_code_data)
        qr_data["security_hash"] = ticket.security_hash
        qr_data["regenerated_at"] = datetime.utcnow().isoformat()
        qr_data["regeneration_reason"] = reason
        ticket.qr_code_data = json.dumps(qr_data)
        
        # Generate new QR code image
        qr_code_url = await _generate_qr_code_image(ticket, s3_service)
        ticket.qr_code_url = qr_code_url
        
        # Generate new PDF
        pdf_url = await _generate_pdf_ticket(ticket, attendee, event, None, s3_service)
        ticket.pdf_url = pdf_url
        ticket.pdf_generated_at = datetime.utcnow()
        
        # Add to validation logs
        if not ticket.validation_logs:
            ticket.validation_logs = []
        
        ticket.validation_logs.append({
            "timestamp": datetime.utcnow().isoformat(),
            "action": "regenerated",
            "reason": reason,
            "old_security_hash": qr_data.get("old_hash"),
            "new_security_hash": ticket.security_hash
        })
        
        db.commit()
        
        return {
            "success": True,
            "ticket_id": str(ticket.id),
            "qr_code_url": qr_code_url,
            "pdf_url": pdf_url,
            "message": "Ticket regenerated successfully"
        }
        
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="expire_old_tickets")
@log_task_execution
def expire_old_tickets(self) -> Dict[str, Any]:
    """
    Periodic task to expire old/unused tickets.
    
    Returns:
        Dict with expiration results
    """
    db = next(get_db())
    
    try:
        # Find tickets that should be expired
        now = datetime.utcnow()
        expired_tickets = db.query(Ticket).filter(
            Ticket.valid_until < now,
            Ticket.status.in_([TicketStatus.ACTIVE, TicketStatus.PENDING]),
            Ticket.is_active == True
        ).all()
        
        expired_count = 0
        for ticket in expired_tickets:
            ticket.expire_ticket()
            expired_count += 1
        
        db.commit()
        
        return {
            "success": True,
            "expired_count": expired_count,
            "message": f"Expired {expired_count} tickets"
        }
        
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


async def _generate_qr_code_image(ticket: Ticket, s3_service: S3Service) -> str:
    """
    Generate QR code image and upload to S3.
    
    Args:
        ticket: Ticket instance
        s3_service: S3 service instance
        
    Returns:
        S3 URL of the QR code image
    """
    # Create QR code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(ticket.qr_code_data)
    qr.make(fit=True)
    
    # Create image
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to bytes
    img_buffer = io.BytesIO()
    img.save(img_buffer, format='PNG')
    img_buffer.seek(0)
    
    # Upload to S3
    s3_key = f"tickets/qr-codes/{ticket.id}.png"
    s3_url = await s3_service.upload_file(
        file_obj=img_buffer,
        key=s3_key,
        content_type="image/png"
    )
    
    return s3_url


async def _generate_pdf_ticket(
    ticket: Ticket,
    attendee: Attendee,
    event: Event,
    template_id: Optional[str],
    s3_service: S3Service
) -> str:
    """
    Generate PDF ticket and upload to S3.
    
    Args:
        ticket: Ticket instance
        attendee: Attendee instance
        event: Event instance
        template_id: Optional template ID
        s3_service: S3 service instance
        
    Returns:
        S3 URL of the PDF ticket
    """
    # Create PDF buffer
    pdf_buffer = io.BytesIO()
    
    # Create PDF document
    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18
    )
    
    # Get styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        alignment=1  # Center alignment
    )
    
    # Build PDF content
    story = []
    
    # Event title
    story.append(Paragraph(event.name, title_style))
    story.append(Spacer(1, 20))
    
    # Event details table
    event_data = [
        ['Event Details', ''],
        ['Date & Time', f"{event.start_datetime.strftime('%B %d, %Y at %I:%M %p')}"],
        ['Duration', f"{event.duration_minutes} minutes"],
        ['Location', event.venue_name or 'Virtual Event'],
    ]
    
    if event.venue_address:
        event_data.append(['Address', event.venue_address])
    
    if event.virtual_meeting_url:
        event_data.append(['Meeting Link', event.virtual_meeting_url])
    
    event_table = Table(event_data, colWidths=[2*inch, 4*inch])
    event_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), blue),
        ('TEXTCOLOR', (0, 0), (0, -1), white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, black)
    ]))
    
    story.append(event_table)
    story.append(Spacer(1, 30))
    
    # Attendee details
    attendee_data = [
        ['Attendee Information', ''],
        ['Name', attendee.full_name],
        ['Email', attendee.email],
        ['Ticket Number', ticket.ticket_number],
        ['Registration Date', attendee.registration_date.strftime('%B %d, %Y')],
    ]
    
    if attendee.company:
        attendee_data.append(['Company', attendee.company])
    
    attendee_table = Table(attendee_data, colWidths=[2*inch, 4*inch])
    attendee_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), blue),
        ('TEXTCOLOR', (0, 0), (0, -1), white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, black)
    ]))
    
    story.append(attendee_table)
    story.append(Spacer(1, 30))
    
    # QR Code section
    story.append(Paragraph("Your QR Code Ticket", styles['Heading2']))
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "Present this QR code at the event entrance for quick check-in:",
        styles['Normal']
    ))
    story.append(Spacer(1, 20))
    
    # Generate QR code for PDF
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=6,
        border=4,
    )
    qr.add_data(ticket.qr_code_data)
    qr.make(fit=True)
    
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_buffer = io.BytesIO()
    qr_img.save(qr_buffer, format='PNG')
    qr_buffer.seek(0)
    
    # Add QR code to PDF (this would require additional ReportLab image handling)
    story.append(Spacer(1, 20))
    
    # Instructions
    story.append(Paragraph("Instructions:", styles['Heading3']))
    instructions = [
        "1. Arrive at the event venue 15 minutes before the scheduled time",
        "2. Present this QR code to event staff for scanning",
        "3. Keep this ticket with you throughout the event",
        "4. Contact event organizers if you have any questions"
    ]
    
    for instruction in instructions:
        story.append(Paragraph(instruction, styles['Normal']))
    
    story.append(Spacer(1, 30))
    
    # Footer
    story.append(Paragraph(
        f"Generated on {datetime.utcnow().strftime('%B %d, %Y at %I:%M %p UTC')}",
        styles['Normal']
    ))
    
    # Build PDF
    doc.build(story)
    pdf_buffer.seek(0)
    
    # Upload to S3
    s3_key = f"tickets/pdfs/{ticket.id}.pdf"
    s3_url = await s3_service.upload_file(
        file_obj=pdf_buffer,
        key=s3_key,
        content_type="application/pdf"
    )
    
    return s3_url


@celery_app.task(bind=True, name="validate_ticket_qr")
@log_task_execution
def validate_ticket_qr(self, qr_data: str, location: Optional[str] = None) -> Dict[str, Any]:
    """
    Validate a QR code scan and return ticket information.
    
    Args:
        qr_data: QR code data string
        location: Optional scan location
        
    Returns:
        Dict with validation results
    """
    db = next(get_db())
    
    try:
        # Parse QR data
        try:
            qr_json = json.loads(qr_data)
        except json.JSONDecodeError:
            return {
                "success": False,
                "error": "Invalid QR code format",
                "error_code": "INVALID_FORMAT"
            }
        
        # Get required fields
        ticket_id = qr_json.get("ticket_id")
        security_hash = qr_json.get("security_hash")
        
        if not ticket_id or not security_hash:
            return {
                "success": False,
                "error": "Missing required QR code data",
                "error_code": "MISSING_DATA"
            }
        
        # Get ticket
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return {
                "success": False,
                "error": "Ticket not found",
                "error_code": "TICKET_NOT_FOUND"
            }
        
        # Validate security hash
        if not ticket.validate_security_hash(security_hash):
            return {
                "success": False,
                "error": "Invalid ticket security code",
                "error_code": "INVALID_SECURITY"
            }
        
        # Check if ticket can be used
        can_use, reason = ticket.can_be_used()
        if not can_use:
            return {
                "success": False,
                "error": reason,
                "error_code": "CANNOT_USE",
                "ticket": {
                    "id": str(ticket.id),
                    "ticket_number": ticket.ticket_number,
                    "status": ticket.status.value,
                    "use_count": ticket.use_count,
                    "max_uses": ticket.max_uses
                }
            }
        
        # Get attendee and event info
        attendee = db.query(Attendee).filter(Attendee.id == ticket.attendee_id).first()
        event = db.query(Event).filter(Event.id == ticket.event_id).first()
        
        return {
            "success": True,
            "message": "Ticket is valid",
            "ticket": {
                "id": str(ticket.id),
                "ticket_number": ticket.ticket_number,
                "status": ticket.status.value,
                "use_count": ticket.use_count,
                "max_uses": ticket.max_uses,
                "remaining_uses": ticket.remaining_uses
            },
            "attendee": {
                "id": str(attendee.id),
                "full_name": attendee.full_name,
                "email": attendee.email,
                "company": attendee.company
            },
            "event": {
                "id": str(event.id),
                "name": event.name,
                "start_datetime": event.start_datetime.isoformat(),
                "venue_name": event.venue_name
            }
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": "Validation error occurred",
            "error_code": "VALIDATION_ERROR",
            "details": str(e)
        }
    finally:
        db.close()


@celery_app.task(bind=True, name="use_ticket")
@log_task_execution
def use_ticket(
    self, 
    ticket_id: str, 
    used_by: Optional[str] = None, 
    location: Optional[str] = None
) -> Dict[str, Any]:
    """
    Use a ticket (mark as checked in).
    
    Args:
        ticket_id: Ticket UUID
        used_by: User ID who used the ticket
        location: Location where ticket was used
        
    Returns:
        Dict with usage results
    """
    db = next(get_db())
    
    try:
        # Get ticket
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return {
                "success": False,
                "error": "Ticket not found",
                "error_code": "TICKET_NOT_FOUND"
            }
        
        # Use the ticket
        success = ticket.use_ticket(used_by, location)
        
        if success:
            # Update attendee status
            attendee = db.query(Attendee).filter(Attendee.id == ticket.attendee_id).first()
            if attendee:
                attendee.check_in(used_by)
            
            db.commit()
            
            return {
                "success": True,
                "message": "Ticket used successfully",
                "ticket": {
                    "id": str(ticket.id),
                    "ticket_number": ticket.ticket_number,
                    "use_count": ticket.use_count,
                    "remaining_uses": ticket.remaining_uses,
                    "last_used_at": ticket.last_used_at.isoformat() if ticket.last_used_at else None
                }
            }
        else:
            can_use, reason = ticket.can_be_used()
            return {
                "success": False,
                "error": reason,
                "error_code": "CANNOT_USE"
            }
            
    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": "Failed to use ticket",
            "error_code": "USE_ERROR",
            "details": str(e)
        }
    finally:
        db.close()
