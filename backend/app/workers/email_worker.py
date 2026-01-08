"""
Email sending background worker.

This module handles async email sending including ticket delivery,
notifications, confirmations, and bulk email operations.
"""

import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import boto3
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.workers.celery_app import celery_app, log_task_execution, retry_on_exception
from app.config.database import get_db
from app.config.settings import get_settings
from app.models.user import User, OrganizationUser
from app.models.organization import Organization
from app.models.event import Event
from app.models.attendee import Attendee
from app.models.ticket import Ticket
from app.services.s3_service import S3Service

settings = get_settings()

# Initialize SES client
ses_client = boto3.client(
    'ses',
    region_name=settings.AWS_REGION,
    aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
    aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY
)

# Initialize Jinja2 environment for email templates
template_env = Environment(
    loader=FileSystemLoader('app/templates/email'),
    autoescape=select_autoescape(['html', 'xml'])
)


@celery_app.task(bind=True, name="send_email")
@log_task_execution
@retry_on_exception(max_retries=3, countdown=60, exceptions=(Exception,))
def send_email(
    self,
    to_email: str,
    subject: str,
    html_content: str,
    text_content: Optional[str] = None,
    from_email: Optional[str] = None,
    from_name: Optional[str] = None,
    attachments: Optional[List[Dict[str, Any]]] = None,
    reply_to: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a single email using AWS SES.
    
    Args:
        to_email: Recipient email address
        subject: Email subject
        html_content: HTML email content
        text_content: Plain text content (optional)
        from_email: Sender email (defaults to system default)
        from_name: Sender name
        attachments: List of attachment dicts with 'filename', 'content', 'content_type'
        reply_to: Reply-to email address
        
    Returns:
        Dict with send results
    """
    try:
        # Set default sender
        if not from_email:
            from_email = settings.SES_FROM_EMAIL
        
        # Create message
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = f"{from_name} <{from_email}>" if from_name else from_email
        msg['To'] = to_email
        
        if reply_to:
            msg['Reply-To'] = reply_to
        
        # Add text content
        if text_content:
            text_part = MIMEText(text_content, 'plain', 'utf-8')
            msg.attach(text_part)
        
        # Add HTML content
        html_part = MIMEText(html_content, 'html', 'utf-8')
        msg.attach(html_part)
        
        # Add attachments
        if attachments:
            for attachment in attachments:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment['content'])
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {attachment["filename"]}'
                )
                msg.attach(part)
        
        # Send email
        response = ses_client.send_raw_email(
            Source=from_email,
            Destinations=[to_email],
            RawMessage={'Data': msg.as_string()}
        )
        
        return {
            "success": True,
            "message_id": response['MessageId'],
            "to_email": to_email,
            "subject": subject,
            "sent_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        # Log the error and re-raise for Celery retry logic
        import logging
        logging.error(f"Failed to send email to {to_email}: {str(e)}")
        raise e


@celery_app.task(bind=True, name="send_bulk_emails")
@log_task_execution
def send_bulk_emails(
    self,
    email_list: List[Dict[str, Any]],
    subject: str,
    html_template: str,
    text_template: Optional[str] = None,
    from_email: Optional[str] = None,
    from_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send bulk emails with personalized content.
    
    Args:
        email_list: List of email dicts with 'email' and 'context' keys
        subject: Email subject (can include template variables)
        html_template: HTML template string
        text_template: Text template string (optional)
        from_email: Sender email
        from_name: Sender name
        
    Returns:
        Dict with bulk send results
    """
    results = {
        "success": True,
        "total_requested": len(email_list),
        "successful": 0,
        "failed": 0,
        "errors": []
    }
    
    # Process emails in batches to respect SES limits
    batch_size = 10
    batches = [email_list[i:i + batch_size] for i in range(0, len(email_list), batch_size)]
    
    for batch in batches:
        # Create subtasks for each email
        email_tasks = []
        for email_data in batch:
            try:
                # Render templates with context
                context = email_data.get('context', {})
                
                # Render subject
                subject_template = template_env.from_string(subject)
                rendered_subject = subject_template.render(**context)
                
                # Render HTML content
                html_content_template = template_env.from_string(html_template)
                rendered_html = html_content_template.render(**context)
                
                # Render text content if provided
                rendered_text = None
                if text_template:
                    text_content_template = template_env.from_string(text_template)
                    rendered_text = text_content_template.render(**context)
                
                # Create email task
                task = send_email.delay(
                    to_email=email_data['email'],
                    subject=rendered_subject,
                    html_content=rendered_html,
                    text_content=rendered_text,
                    from_email=from_email,
                    from_name=from_name
                )
                email_tasks.append((email_data['email'], task))
                
            except Exception as e:
                results["failed"] += 1
                results["errors"].append({
                    "email": email_data.get('email', 'unknown'),
                    "error": str(e)
                })
        
        # Wait for batch completion
        for email, task in email_tasks:
            try:
                result = task.get(timeout=120)  # 2 minute timeout
                if result["success"]:
                    results["successful"] += 1
                else:
                    results["failed"] += 1
                    results["errors"].append({
                        "email": email,
                        "error": "Send failed"
                    })
            except Exception as e:
                results["failed"] += 1
                results["errors"].append({
                    "email": email,
                    "error": str(e)
                })
    
    results["success"] = results["failed"] == 0
    return results


@celery_app.task(bind=True, name="send_ticket_email")
@log_task_execution
@retry_on_exception(max_retries=3, countdown=60)
def send_ticket_email(self, ticket_id: str) -> Dict[str, Any]:
    """
    Send ticket email to attendee.
    
    Args:
        ticket_id: Ticket UUID
        
    Returns:
        Dict with send results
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
        organization = db.query(Organization).filter(Organization.id == event.tenant_id).first()
        
        if not attendee or not event or not organization:
            raise ValueError("Related data not found")
        
        # Prepare template context
        context = {
            'attendee_name': attendee.full_name,
            'attendee_email': attendee.email,
            'event_name': event.name,
            'event_description': event.description,
            'event_start': event.start_datetime,
            'event_end': event.end_datetime,
            'event_location': event.venue_name or 'Virtual Event',
            'event_address': event.venue_address,
            'ticket_number': ticket.ticket_number,
            'organization_name': organization.name,
            'organization_email': organization.email,
            'qr_code_url': ticket.qr_code_url,
            'calendar_link': _generate_calendar_link(event, attendee),
            'current_year': datetime.now().year
        }
        
        # Load and render email template
        template = template_env.get_template('ticket_delivery.html')
        html_content = template.render(**context)
        
        # Prepare attachments (PDF ticket)
        attachments = []
        if ticket.pdf_url:
            # Download PDF from S3
            pdf_content = s3_service.download_file_content(ticket.pdf_url)
            attachments.append({
                'filename': f'ticket_{ticket.ticket_number}.pdf',
                'content': pdf_content,
                'content_type': 'application/pdf'
            })
        
        # Send email
        result = send_email.apply(args=(
            attendee.email,
            f"Your ticket for {event.name}",
            html_content,
            None,  # text_content
            organization.email or settings.SES_FROM_EMAIL,
            organization.display_name or organization.name,
            attachments
        )).get()
        
        # Update ticket delivery status
        if result["success"]:
            ticket.delivered_at = datetime.utcnow()
            ticket.delivery_status = "delivered"
            ticket.delivery_reference = result["message_id"]
        else:
            ticket.delivery_status = "failed"
        
        db.commit()
        
        return result
        
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="send_confirmation_email")
@log_task_execution
@retry_on_exception(max_retries=3, countdown=60)
def send_confirmation_email(self, attendee_id: str) -> Dict[str, Any]:
    """
    Send registration confirmation email to attendee.
    
    Args:
        attendee_id: Attendee UUID
        
    Returns:
        Dict with send results
    """
    db = next(get_db())
    
    try:
        # Get attendee and related data
        attendee = db.query(Attendee).filter(Attendee.id == attendee_id).first()
        if not attendee:
            raise ValueError("Attendee not found")
        
        event = db.query(Event).filter(Event.id == attendee.event_id).first()
        organization = db.query(Organization).filter(Organization.id == event.tenant_id).first()
        
        # Generate confirmation token if not exists
        if not attendee.confirmation_token:
            import secrets
            attendee.confirmation_token = secrets.token_urlsafe(32)
            db.commit()
        
        # Prepare context
        context = {
            'attendee_name': attendee.full_name,
            'event_name': event.name,
            'event_description': event.description,
            'event_start': event.start_datetime,
            'event_location': event.venue_name or 'Virtual Event',
            'organization_name': organization.name,
            'confirmation_link': f"{settings.FRONTEND_URL}/confirm/{attendee.confirmation_token}",
            'event_details_link': f"{settings.FRONTEND_URL}/events/{event.id}",
            'current_year': datetime.now().year
        }
        
        # Load and render email template
        template = template_env.get_template('registration_confirmation.html')
        html_content = template.render(**context)
        
        # Send email
        result = send_email.apply(args=(
            attendee.email,
            f"Please confirm your registration for {event.name}",
            html_content,
            None,
            organization.email or settings.SES_FROM_EMAIL,
            organization.display_name or organization.name
        )).get()
        
        return result
        
    except Exception as e:
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="send_invitation_email")
@log_task_execution
@retry_on_exception(max_retries=3, countdown=60)
def send_invitation_email(self, organization_user_id: str, custom_message: Optional[str] = None) -> Dict[str, Any]:
    """
    Send organization invitation email.
    
    Args:
        organization_user_id: OrganizationUser UUID
        custom_message: Custom invitation message
        
    Returns:
        Dict with send results
    """
    db = next(get_db())
    
    try:
        # Get organization user and related data
        org_user = db.query(OrganizationUser).filter(OrganizationUser.id == organization_user_id).first()
        if not org_user:
            raise ValueError("Organization user not found")
        
        user = db.query(User).filter(User.id == org_user.user_id).first()
        organization = db.query(Organization).filter(Organization.id == org_user.organization_id).first()
        inviter = db.query(User).filter(User.id == org_user.invited_by).first() if org_user.invited_by else None
        
        # Generate invitation token if not exists
        if not org_user.invitation_token:
            import secrets
            org_user.invitation_token = secrets.token_urlsafe(32)
            db.commit()
        
        # Prepare context
        context = {
            'invitee_name': user.full_name if user else "New User",
            'invitee_email': user.email if user else "unknown@example.com",
            'inviter_name': inviter.full_name if inviter else "Team",
            'organization_name': organization.name,
            'organization_description': organization.description,
            'role': org_user.role.value.title(),
            'custom_message': custom_message,
            'invitation_link': f"{settings.FRONTEND_URL}/accept-invitation/{org_user.invitation_token}",
            'organization_link': f"{settings.FRONTEND_URL}/organizations/{organization.slug}",
            'current_year': datetime.now().year
        }
        
        # Load and render email template
        template = template_env.get_template('organization_invitation.html')
        html_content = template.render(**context)
        
        # Send email
        result = send_email.apply(args=(
            user.email if user else org_user.email,
            f"You're invited to join {organization.name}",
            html_content,
            None,
            organization.email or settings.SES_FROM_EMAIL,
            organization.display_name or organization.name
        )).get()
        
        return result
        
    except Exception as e:
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="send_event_reminder")
@log_task_execution
def send_event_reminder(self, event_id: str, hours_before: int = 24) -> Dict[str, Any]:
    """
    Send event reminder emails to confirmed attendees.
    
    Args:
        event_id: Event UUID
        hours_before: Hours before event to send reminder
        
    Returns:
        Dict with send results
    """
    db = next(get_db())
    
    try:
        # Get event and confirmed attendees
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise ValueError("Event not found")
        
        organization = db.query(Organization).filter(Organization.id == event.tenant_id).first()
        
        # Get confirmed attendees who haven't checked in yet
        attendees = db.query(Attendee).filter(
            Attendee.event_id == event.id,
            Attendee.registration_status == "confirmed",
            Attendee.attendance_status == "not_attended",
            Attendee.email_notifications_enabled == True
        ).all()
        
        if not attendees:
            return {
                "success": True,
                "message": "No attendees to remind",
                "count": 0
            }
        
        # Prepare email list for bulk sending
        email_list = []
        for attendee in attendees:
            context = {
                'attendee_name': attendee.full_name,
                'event_name': event.name,
                'event_description': event.description,
                'event_start': event.start_datetime,
                'event_end': event.end_datetime,
                'event_location': event.venue_name or 'Virtual Event',
                'event_address': event.venue_address,
                'virtual_meeting_url': event.virtual_meeting_url,
                'virtual_meeting_id': event.virtual_meeting_id,
                'hours_before': hours_before,
                'organization_name': organization.name,
                'calendar_link': _generate_calendar_link(event, attendee),
                'event_details_link': f"{settings.FRONTEND_URL}/events/{event.id}",
                'current_year': datetime.now().year
            }
            
            email_list.append({
                'email': attendee.email,
                'context': context
            })
        
        # Load email template
        template = template_env.get_template('event_reminder.html')
        html_template = template.source
        
        # Send bulk emails
        result = send_bulk_emails.apply(args=(
            email_list,
            f"Reminder: {{{{ event_name }}}} starts in {hours_before} hours",
            html_template,
            None,
            organization.email or settings.SES_FROM_EMAIL,
            organization.display_name or organization.name
        )).get()
        
        return {
            "success": result["success"],
            "message": f"Sent reminders to {result['successful']} attendees",
            "total_attendees": len(attendees),
            "successful": result["successful"],
            "failed": result["failed"],
            "errors": result["errors"]
        }
        
    except Exception as e:
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="send_daily_stats")
@log_task_execution
def send_daily_stats(self) -> Dict[str, Any]:
    """
    Send daily statistics email to organization admins.
    
    Returns:
        Dict with send results
    """
    db = next(get_db())
    
    try:
        # Get all active organizations
        organizations = db.query(Organization).filter(Organization.is_active == True).all()
        
        results = {
            "success": True,
            "organizations_processed": 0,
            "emails_sent": 0,
            "errors": []
        }
        
        for org in organizations:
            try:
                # Get organization stats for the past 24 hours
                yesterday = datetime.utcnow() - timedelta(days=1)
                
                # Get admin users
                admin_users = db.query(User).join(OrganizationUser).filter(
                    OrganizationUser.organization_id == org.id,
                    OrganizationUser.role.in_(['owner', 'admin']),
                    OrganizationUser.is_active == True,
                    User.is_email_notifications_enabled == True
                ).all()
                
                if not admin_users:
                    continue
                
                # Calculate stats
                events_today = db.query(Event).filter(
                    Event.tenant_id == org.id,
                    Event.created_at >= yesterday
                ).count()
                
                registrations_today = db.query(Attendee).join(Event).filter(
                    Event.tenant_id == org.id,
                    Attendee.registration_date >= yesterday
                ).count()
                
                checkins_today = db.query(Attendee).join(Event).filter(
                    Event.tenant_id == org.id,
                    Attendee.checked_in_at >= yesterday
                ).count()
                
                # Prepare context
                context = {
                    'organization_name': org.name,
                    'events_created_today': events_today,
                    'registrations_today': registrations_today,
                    'checkins_today': checkins_today,
                    'total_events': org.current_events_count,
                    'total_users': org.current_users_count,
                    'subscription_tier': org.subscription_tier.value.title(),
                    'dashboard_link': f"{settings.FRONTEND_URL}/dashboard",
                    'date': datetime.utcnow().strftime('%B %d, %Y'),
                    'current_year': datetime.now().year
                }
                
                # Only send if there's activity
                if events_today > 0 or registrations_today > 0 or checkins_today > 0:
                    # Load and render template
                    template = template_env.get_template('daily_stats.html')
                    html_content = template.render(**context)
                    
                    # Send to all admins
                    for admin in admin_users:
                        send_email.delay(
                            to_email=admin.email,
                            subject=f"Daily Activity Summary - {org.name}",
                            html_content=html_content,
                            from_email=settings.SES_FROM_EMAIL,
                            from_name="Event Management System"
                        )
                        results["emails_sent"] += 1
                
                results["organizations_processed"] += 1
                
            except Exception as e:
                results["errors"].append({
                    "organization_id": str(org.id),
                    "organization_name": org.name,
                    "error": str(e)
                })
        
        return results
        
    except Exception as e:
        raise e
    finally:
        db.close()


@celery_app.task(bind=True, name="send_attendee_notification")
@log_task_execution
def send_attendee_notification(
    self,
    event_id: str,
    subject: str,
    message: str,
    attendee_ids: Optional[List[str]] = None,
    filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Send notification to event attendees.
    
    Args:
        event_id: Event UUID
        subject: Email subject
        message: Email message
        attendee_ids: Specific attendee IDs (optional)
        filters: Attendee filters (optional)
        
    Returns:
        Dict with send results
    """
    db = next(get_db())
    
    try:
        # Get event and organization
        event = db.query(Event).filter(Event.id == event_id).first()
        if not event:
            raise ValueError("Event not found")
        
        organization = db.query(Organization).filter(Organization.id == event.tenant_id).first()
        
        # Build attendee query
        query = db.query(Attendee).filter(Attendee.event_id == event.id)
        
        # Apply specific attendee IDs filter
        if attendee_ids:
            query = query.filter(Attendee.id.in_(attendee_ids))
        
        # Apply other filters
        if filters:
            if 'registration_status' in filters:
                query = query.filter(Attendee.registration_status == filters['registration_status'])
            if 'attendance_status' in filters:
                query = query.filter(Attendee.attendance_status == filters['attendance_status'])
            if 'company' in filters:
                query = query.filter(Attendee.company.ilike(f"%{filters['company']}%"))
            if 'tags' in filters:
                # Assuming tags are stored as JSON array
                for tag in filters['tags']:
                    query = query.filter(Attendee.tags.contains(tag))
        
        # Only include attendees who want email notifications
        query = query.filter(Attendee.email_notifications_enabled == True)
        
        attendees = query.all()
        
        if not attendees:
            return {
                "success": True,
                "message": "No attendees match the criteria",
                "count": 0
            }
        
        # Prepare email list
        email_list = []
        for attendee in attendees:
            context = {
                'attendee_name': attendee.full_name,
                'event_name': event.name,
                'organization_name': organization.name,
                'message_content': message,
                'event_details_link': f"{settings.FRONTEND_URL}/events/{event.id}",
                'unsubscribe_link': f"{settings.FRONTEND_URL}/unsubscribe/{attendee.id}",
                'current_year': datetime.now().year
            }
            
            email_list.append({
                'email': attendee.email,
                'context': context
            })
        
        # Load template
        template = template_env.get_template('attendee_notification.html')
        html_template = template.source
        
        # Send bulk emails
        result = send_bulk_emails.apply(args=(
            email_list,
            subject,
            html_template,
            None,
            organization.email or settings.SES_FROM_EMAIL,
            organization.display_name or organization.name
        )).get()
        
        return {
            "success": result["success"],
            "message": f"Sent notifications to {result['successful']} attendees",
            "total_attendees": len(attendees),
            "successful": result["successful"],
            "failed": result["failed"],
            "errors": result["errors"]
        }
        
    except Exception as e:
        raise e
    finally:
        db.close()


def _generate_calendar_link(event: Event, attendee: Attendee) -> str:
    """
    Generate calendar (Google Calendar) link for event.
    
    Args:
        event: Event instance
        attendee: Attendee instance
        
    Returns:
        Google Calendar add link
    """
    import urllib.parse
    
    # Format dates for Google Calendar
    start_date = event.start_datetime.strftime('%Y%m%dT%H%M%SZ')
    end_date = event.end_datetime.strftime('%Y%m%dT%H%M%SZ')
    
    # Build event details
    details = f"Event: {event.name}\n"
    if event.description:
        details += f"Description: {event.description}\n"
    details += f"Attendee: {attendee.full_name} ({attendee.email})\n"
    if event.virtual_meeting_url:
        details += f"Meeting Link: {event.virtual_meeting_url}\n"
    
    # Build calendar URL
    params = {
        'action': 'TEMPLATE',
        'text': event.name,
        'dates': f"{start_date}/{end_date}",
        'details': details,
        'location': event.venue_name or 'Virtual Event',
        'sprop': 'website:eventmanagement.com'
    }
    
    base_url = "https://calendar.google.com/calendar/render"
    return f"{base_url}?{urllib.parse.urlencode(params)}"


# Email template verification task
@celery_app.task(bind=True, name="verify_email_templates")
@log_task_execution
def verify_email_templates(self) -> Dict[str, Any]:
    """
    Verify all email templates are accessible and valid.
    
    Returns:
        Dict with verification results
    """
    templates = [
        'ticket_delivery.html',
        'registration_confirmation.html',
        'organization_invitation.html',
        'event_reminder.html',
        'daily_stats.html',
        'attendee_notification.html'
    ]
    
    results = {
        "success": True,
        "templates_checked": len(templates),
        "valid_templates": 0,
        "invalid_templates": [],
        "errors": []
    }
    
    for template_name in templates:
        try:
            template = template_env.get_template(template_name)
            # Try to render with dummy data
            dummy_context = {
                'attendee_name': 'Test User',
                'event_name': 'Test Event',
                'organization_name': 'Test Org',
                'current_year': datetime.now().year
            }
            template.render(**dummy_context)
            results["valid_templates"] += 1
        except Exception as e:
            results["invalid_templates"].append(template_name)
            results["errors"].append({
                "template": template_name,
                "error": str(e)
            })
    
    if results["invalid_templates"]:
        results["success"] = False
    
    return results
