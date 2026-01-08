"""Email service for sending transactional emails via AWS SES."""

import logging
import boto3
from typing import Dict, List, Optional, Any
from botocore.exceptions import ClientError
from jinja2 import Environment, FileSystemLoader, select_autoescape
import os
from datetime import datetime

from app.config.settings import settings
from app.core.exceptions import BusinessLogicException
from .base import BaseService

logger = logging.getLogger(__name__)

class EmailService(BaseService):
    """Service for sending emails via AWS SES."""
    
    def __init__(self, db_session=None):
        super().__init__(db_session)
        
        # Initialize AWS SES client
        if settings.AWS_REGION:
            self.ses_client = boto3.client(
                'ses',
                region_name=settings.SES_REGION or settings.AWS_REGION
            )
        else:
            self.ses_client = None
            logger.warning("AWS SES client not configured")
        
        # Initialize Jinja2 template environment
        template_dir = os.path.join(os.path.dirname(__file__), '..', 'templates', 'email')
        if os.path.exists(template_dir):
            self.jinja_env = Environment(
                loader=FileSystemLoader(template_dir),
                autoescape=select_autoescape(['html', 'xml'])
            )
        else:
            self.jinja_env = None
            logger.warning("Email templates directory not found")
    
    def send_email(
        self,
        to_addresses: List[str],
        subject: str,
        html_content: str,
        text_content: str = None,
        from_address: str = None,
        reply_to_addresses: List[str] = None,
        cc_addresses: List[str] = None,
        bcc_addresses: List[str] = None
    ) -> bool:
        """Send email via AWS SES."""
        if not self.ses_client:
            logger.error("SES client not configured")
            return False
        
        try:
            from_address = from_address or settings.DEFAULT_FROM_EMAIL
            
            # Prepare destination
            destination = {'ToAddresses': to_addresses}
            if cc_addresses:
                destination['CcAddresses'] = cc_addresses
            if bcc_addresses:
                destination['BccAddresses'] = bcc_addresses
            
            # Prepare message
            message = {
                'Subject': {
                    'Data': subject,
                    'Charset': 'UTF-8'
                },
                'Body': {
                    'Html': {
                        'Data': html_content,
                        'Charset': 'UTF-8'
                    }
                }
            }
            
            if text_content:
                message['Body']['Text'] = {
                    'Data': text_content,
                    'Charset': 'UTF-8'
                }
            
            # Send email
            response = self.ses_client.send_email(
                Source=from_address,
                Destination=destination,
                Message=message,
                ReplyToAddresses=reply_to_addresses or []
            )
            
            message_id = response.get('MessageId')
            logger.info(f"Email sent successfully. MessageId: {message_id}")
            return True
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            logger.error(f"SES error ({error_code}): {e.response['Error']['Message']}")
            return False
        except Exception as e:
            logger.error(f"Email sending error: {e}")
            return False
    
    def render_template(self, template_name: str, context: Dict[str, Any]) -> tuple[str, str]:
        """Render email template with context data."""
        if not self.jinja_env:
            raise BusinessLogicException("Email templates not configured")
        
        try:
            # Render HTML template
            html_template = self.jinja_env.get_template(f"{template_name}.html")
            html_content = html_template.render(context)
            
            # Try to render text template (optional)
            text_content = None
            try:
                text_template = self.jinja_env.get_template(f"{template_name}.txt")
                text_content = text_template.render(context)
            except Exception:
                # Text template is optional
                pass
            
            return html_content, text_content
            
        except Exception as e:
            logger.error(f"Template rendering error: {e}")
            raise BusinessLogicException(f"Failed to render email template: {template_name}")
    
    def send_welcome_email(self, user_email: str, user_name: str, organization_name: str) -> bool:
        """Send welcome email to new user."""
        try:
            context = {
                'user_name': user_name,
                'organization_name': organization_name,
                'login_url': f"{settings.FRONTEND_URL}/login",
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('welcome', context)
            
            return self.send_email(
                to_addresses=[user_email],
                subject=f"Welcome to {organization_name} - Event Management",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending welcome email: {e}")
            return False
    
    def send_event_invitation(
        self,
        attendee_email: str,
        attendee_name: str,
        event_title: str,
        event_details: Dict[str, Any],
        registration_url: str
    ) -> bool:
        """Send event invitation email."""
        try:
            context = {
                'attendee_name': attendee_name,
                'event_title': event_title,
                'event_details': event_details,
                'registration_url': registration_url,
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('event_invitation', context)
            
            return self.send_email(
                to_addresses=[attendee_email],
                subject=f"You're Invited: {event_title}",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending event invitation: {e}")
            return False
    
    def send_ticket_email(
        self,
        attendee_email: str,
        attendee_name: str,
        event_title: str,
        ticket_data: Dict[str, Any],
        qr_code_url: str = None
    ) -> bool:
        """Send ticket email with QR code."""
        try:
            context = {
                'attendee_name': attendee_name,
                'event_title': event_title,
                'ticket_data': ticket_data,
                'qr_code_url': qr_code_url,
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('ticket', context)
            
            return self.send_email(
                to_addresses=[attendee_email],
                subject=f"Your Ticket for {event_title}",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending ticket email: {e}")
            return False
    
    def send_event_reminder(
        self,
        attendee_email: str,
        attendee_name: str,
        event_title: str,
        event_details: Dict[str, Any],
        reminder_type: str = "24h"  # 24h, 1h, etc.
    ) -> bool:
        """Send event reminder email."""
        try:
            context = {
                'attendee_name': attendee_name,
                'event_title': event_title,
                'event_details': event_details,
                'reminder_type': reminder_type,
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('event_reminder', context)
            
            subject_prefix = {
                '24h': 'Tomorrow: ',
                '1h': 'Starting Soon: ',
                'now': 'Starting Now: '
            }.get(reminder_type, 'Reminder: ')
            
            return self.send_email(
                to_addresses=[attendee_email],
                subject=f"{subject_prefix}{event_title}",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending event reminder: {e}")
            return False
    
    def send_registration_confirmation(
        self,
        attendee_email: str,
        attendee_name: str,
        event_title: str,
        event_details: Dict[str, Any],
        registration_status: str = "confirmed"
    ) -> bool:
        """Send registration confirmation email."""
        try:
            context = {
                'attendee_name': attendee_name,
                'event_title': event_title,
                'event_details': event_details,
                'registration_status': registration_status,
                'year': datetime.now().year
            }
            
            template_name = 'registration_confirmation'
            if registration_status == "pending":
                template_name = 'registration_pending'
            elif registration_status == "waitlisted":
                template_name = 'registration_waitlisted'
            
            html_content, text_content = self.render_template(template_name, context)
            
            subject_map = {
                'confirmed': f'Registration Confirmed: {event_title}',
                'pending': f'Registration Pending: {event_title}',
                'waitlisted': f'Waitlisted: {event_title}',
                'approved': f'Registration Approved: {event_title}'
            }
            
            return self.send_email(
                to_addresses=[attendee_email],
                subject=subject_map.get(registration_status, f'Registration Update: {event_title}'),
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending registration confirmation: {e}")
            return False
    
    def send_event_update(
        self,
        attendee_emails: List[str],
        event_title: str,
        update_message: str,
        event_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Send event update email to multiple attendees."""
        results = {
            'successful': [],
            'failed': [],
            'total_sent': 0,
            'total_failed': 0
        }
        
        try:
            context = {
                'event_title': event_title,
                'update_message': update_message,
                'event_details': event_details,
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('event_update', context)
            
            # Send to attendees in batches (SES has sending limits)
            batch_size = 50
            for i in range(0, len(attendee_emails), batch_size):
                batch = attendee_emails[i:i + batch_size]
                
                success = self.send_email(
                    to_addresses=[],  # Use BCC for bulk emails
                    bcc_addresses=batch,
                    subject=f"Event Update: {event_title}",
                    html_content=html_content,
                    text_content=text_content
                )
                
                if success:
                    results['successful'].extend(batch)
                    results['total_sent'] += len(batch)
                else:
                    results['failed'].extend(batch)
                    results['total_failed'] += len(batch)
            
            return results
            
        except Exception as e:
            logger.error(f"Error sending event update emails: {e}")
            return {
                'successful': [],
                'failed': attendee_emails,
                'total_sent': 0,
                'total_failed': len(attendee_emails)
            }
    
    def send_password_reset(
        self,
        user_email: str,
        user_name: str,
        reset_token: str
    ) -> bool:
        """Send password reset email."""
        try:
            reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"
            
            context = {
                'user_name': user_name,
                'reset_url': reset_url,
                'expiry_hours': 24,  # Token expiry time
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('password_reset', context)
            
            return self.send_email(
                to_addresses=[user_email],
                subject="Password Reset Request",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending password reset email: {e}")
            return False
    
    def send_user_invitation(
        self,
        invitee_email: str,
        inviter_name: str,
        organization_name: str,
        invitation_token: str,
        role: str = "user"
    ) -> bool:
        """Send user invitation email."""
        try:
            invitation_url = f"{settings.FRONTEND_URL}/accept-invitation?token={invitation_token}"
            
            context = {
                'invitee_email': invitee_email,
                'inviter_name': inviter_name,
                'organization_name': organization_name,
                'invitation_url': invitation_url,
                'role': role,
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('user_invitation', context)
            
            return self.send_email(
                to_addresses=[invitee_email],
                subject=f"Invitation to join {organization_name}",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending user invitation: {e}")
            return False
    
    def send_report_email(
        self,
        recipient_email: str,
        recipient_name: str,
        report_title: str,
        report_url: str,
        report_type: str = "general"
    ) -> bool:
        """Send report email with download link."""
        try:
            context = {
                'recipient_name': recipient_name,
                'report_title': report_title,
                'report_url': report_url,
                'report_type': report_type,
                'year': datetime.now().year
            }
            
            html_content, text_content = self.render_template('report', context)
            
            return self.send_email(
                to_addresses=[recipient_email],
                subject=f"Report Ready: {report_title}",
                html_content=html_content,
                text_content=text_content
            )
            
        except Exception as e:
            logger.error(f"Error sending report email: {e}")
            return False
    
    def verify_email_address(self, email_address: str) -> bool:
        """Verify email address with SES (for sending)."""
        if not self.ses_client:
            return False
        
        try:
            self.ses_client.verify_email_identity(EmailAddress=email_address)
            logger.info(f"Email verification initiated for {email_address}")
            return True
            
        except ClientError as e:
            logger.error(f"Email verification error: {e}")
            return False
    
    def get_sending_statistics(self) -> Dict[str, Any]:
        """Get SES sending statistics."""
        if not self.ses_client:
            return {}
        
        try:
            response = self.ses_client.get_send_statistics()
            return {
                'send_data_points': response.get('SendDataPoints', []),
                'last_updated': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Error getting sending statistics: {e}")
            return {}
    
    def check_sending_quota(self) -> Dict[str, Any]:
        """Check SES sending quota and rate."""
        if not self.ses_client:
            return {}
        
        try:
            response = self.ses_client.get_send_quota()
            return {
                'max_24_hour': response.get('Max24HourSend', 0),
                'max_send_rate': response.get('MaxSendRate', 0),
                'sent_last_24h': response.get('SentLast24Hours', 0)
            }
            
        except Exception as e:
            logger.error(f"Error checking sending quota: {e}")
            return {}
    
    def create_email_template(
        self,
        template_name: str,
        subject: str,
        html_content: str,
        text_content: str = None
    ) -> bool:
        """Create SES email template."""
        if not self.ses_client:
            return False
        
        try:
            template_data = {
                'TemplateName': template_name,
                'Subject': subject,
                'HtmlPart': html_content
            }
            
            if text_content:
                template_data['TextPart'] = text_content
            
            self.ses_client.create_template(Template=template_data)
            logger.info(f"Created SES template: {template_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating SES template: {e}")
            return False