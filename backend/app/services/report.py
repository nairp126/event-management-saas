"""Report generation service for analytics and exports."""

import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from sqlalchemy import and_, func, desc, text, or_
from sqlalchemy.orm import joinedload
import io
import json
import uuid

from app.config.settings import settings
from app.core.exceptions import BusinessLogicException, ValidationException
from app.models.event import Event
from app.models.attendee import Attendee
from app.models.attendance import AttendanceRecord
from app.models.user import User, OrganizationUser
from app.models.organization import Organization
from app.models.ticket import Ticket, TicketScanLog
from .base import BaseService
from .file import FileService

logger = logging.getLogger(__name__)


class ReportService(BaseService):
    """Service for generating reports and analytics."""
    
    def __init__(self, db_session):
        super().__init__(db_session)
        self.file_service = FileService()
    
    # Event Reports
    def generate_event_registration_report(
        self,
        event_id: str,
        format: str = "csv",
        status_filter: str = None,
        include_details: bool = True
    ) -> Dict[str, Any]:
        """Generate registration report for an event."""
        try:
            # Get event details
            event = self.db_session.query(Event).filter(
                Event.id == event_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise ValidationException("Event not found")
            
            # Get attendees with filters
            query = self.db_session.query(Attendee).filter(
                Attendee.event_id == event_id,
                Attendee.is_active == True
            )
            
            if status_filter:
                query = query.filter(Attendee.registration_status == status_filter)
            
            attendees = query.order_by(Attendee.created_at).all()
            
            # Prepare data
            data = []
            for attendee in attendees:
                row = {
                    'Event Name': event.name,
                    'Event Date': event.start_datetime.strftime('%Y-%m-%d %H:%M') if event.start_datetime else '',
                    'Registration Date': attendee.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
                    'First Name': attendee.first_name,
                    'Last Name': attendee.last_name,
                    'Email': attendee.email,
                    'Phone': attendee.phone or '',
                    'Company': attendee.company or '',
                    'Job Title': attendee.job_title or '',
                    'Registration Status': attendee.registration_status,
                    'Attendance Status': attendee.attendance_status,
                    'Ticket Number': attendee.ticket_number or '',
                    'Registration Source': attendee.registration_source,
                    'Payment Status': attendee.payment_status,
                    'Amount Paid': float(attendee.registration_fee_paid) if attendee.registration_fee_paid else 0.0
                }
                
                if include_details:
                    row.update({
                        'Dietary Requirements': attendee.dietary_requirements or '',
                        'Accessibility Requirements': attendee.accessibility_requirements or '',
                        'Special Requests': attendee.special_requests or '',
                        'Email Notifications': 'Yes' if attendee.email_notifications_enabled else 'No',
                        'SMS Notifications': 'Yes' if attendee.sms_notifications_enabled else 'No',
                        'Referrer': attendee.referrer or '',
                        'Custom Fields': json.dumps(attendee.custom_fields) if attendee.custom_fields else '',
                        'Notes': attendee.notes or '',
                        'Tags': ', '.join(attendee.tags) if attendee.tags else ''
                    })
                
                # Add check-in information
                if attendee.checked_in_at:
                    row['Check-in Time'] = attendee.checked_in_at.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    row['Check-in Time'] = ''
                
                if attendee.checked_out_at:
                    row['Check-out Time'] = attendee.checked_out_at.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    row['Check-out Time'] = ''
                
                data.append(row)
            
            # Generate file
            if format.lower() == 'excel':
                return self._generate_excel_report(data, f"registration_report_{event_id}")
            else:
                return self._generate_csv_report(data, f"registration_report_{event_id}")
                
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"Error generating registration report: {e}")
            raise BusinessLogicException("Failed to generate registration report")
    
    def generate_event_attendance_report(
        self,
        event_id: str,
        format: str = "csv",
        include_details: bool = True
    ) -> Dict[str, Any]:
        """Generate detailed attendance report for an event."""
        try:
            # Get event details
            event = self.db_session.query(Event).filter(
                Event.id == event_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise ValidationException("Event not found")
            
            # Get attendance records with attendee details
            query = self.db_session.query(AttendanceRecord).join(
                Attendee, AttendanceRecord.attendee_id == Attendee.id
            ).filter(
                AttendanceRecord.event_id == event_id,
                Attendee.is_active == True
            ).order_by(AttendanceRecord.check_in_time)
            
            records = query.all()
            
            # Prepare data for export
            data = []
            for attendance_record in records:
                attendee = attendance_record.attendee
                
                # Calculate duration if both check-in and check-out exist
                duration_minutes = None
                if attendance_record.check_out_time:
                    duration = attendance_record.check_out_time - attendance_record.check_in_time
                    duration_minutes = int(duration.total_seconds() / 60)
                
                row = {
                    'Event Name': event.name,
                    'Event Date': event.start_datetime.strftime('%Y-%m-%d') if event.start_datetime else '',
                    'Attendee Name': f"{attendee.first_name} {attendee.last_name}",
                    'Email': attendee.email,
                    'Phone': attendee.phone or '',
                    'Company': attendee.company or '',
                    'Registration Status': attendee.registration_status,
                    'Ticket Number': attendee.ticket_number or '',
                    'Check-in Time': attendance_record.check_in_time.strftime('%Y-%m-%d %H:%M:%S'),
                    'Check-out Time': attendance_record.check_out_time.strftime('%Y-%m-%d %H:%M:%S') if attendance_record.check_out_time else '',
                    'Duration (minutes)': duration_minutes or '',
                    'Check-in Method': attendance_record.check_in_method,
                    'Check-in Location': attendance_record.check_in_location or '',
                    'Checked In By': attendance_record.checked_in_by or '',
                    'IP Address': attendance_record.ip_address or '',
                    'Notes': attendance_record.notes or ''
                }
                
                if include_details:
                    row.update({
                        'Job Title': attendee.job_title or '',
                        'Dietary Requirements': attendee.dietary_requirements or '',
                        'Accessibility Requirements': attendee.accessibility_requirements or '',
                        'Registration Date': attendee.registration_date.strftime('%Y-%m-%d %H:%M:%S'),
                        'Registration Source': attendee.registration_source,
                        'Device Info': json.dumps(attendance_record.device_info) if attendance_record.device_info else '',
                        'Metadata': json.dumps(attendance_record.metadata) if attendance_record.metadata else ''
                    })
                
                data.append(row)
            
            # Generate file
            if format.lower() == 'excel':
                return self._generate_excel_report(data, f"attendance_report_{event_id}")
            else:
                return self._generate_csv_report(data, f"attendance_report_{event_id}")
                
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"Error generating attendance report: {e}")
            raise BusinessLogicException("Failed to generate attendance report")
    
    def generate_event_summary_report(
        self,
        event_id: str,
        format: str = "pdf"
    ) -> Dict[str, Any]:
        """Generate comprehensive event summary report."""
        try:
            # Get event details
            event = self.db_session.query(Event).filter(
                Event.id == event_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise ValidationException("Event not found")
            
            # Calculate statistics
            stats = self._calculate_event_statistics(event_id)
            
            # Prepare summary data
            summary_data = {
                'Event Information': {
                    'Event Name': event.name,
                    'Event Type': event.event_type,
                    'Status': event.status,
                    'Start Date': event.start_datetime.strftime('%Y-%m-%d %H:%M') if event.start_datetime else '',
                    'End Date': event.end_datetime.strftime('%Y-%m-%d %H:%M') if event.end_datetime else '',
                    'Location': self._format_event_location(event),
                    'Capacity': event.max_attendees or 'Unlimited',
                    'Created Date': event.created_at.strftime('%Y-%m-%d')
                },
                'Registration Statistics': {
                    'Total Registered': stats['total_registered'],
                    'Confirmed Attendees': stats['confirmed_attendees'],
                    'Pending Approvals': stats['pending_attendees'],
                    'Cancelled Registrations': stats['cancelled_attendees'],
                    'Waitlisted': stats['waitlisted_attendees'],
                    'Registration Rate': f"{stats['registration_rate']:.1f}%" if stats.get('registration_rate') else 'N/A'
                },
                'Attendance Statistics': {
                    'Total Checked In': stats['checked_in_count'],
                    'Total Checked Out': stats['checked_out_count'],
                    'No Shows': stats['no_show_count'],
                    'Attendance Rate': f"{stats['attendance_rate']:.1f}%" if stats.get('attendance_rate') else 'N/A'
                },
                'Financial Summary': {
                    'Total Revenue': f"${stats['total_revenue']:.2f}" if stats.get('total_revenue') else '$0.00',
                    'Paid Registrations': stats.get('paid_registrations', 0),
                    'Pending Payments': stats.get('pending_payments', 0),
                    'Average Ticket Price': f"${stats['average_ticket_price']:.2f}" if stats.get('average_ticket_price') else '$0.00'
                }
            }
            
            # Convert to flat structure for CSV/Excel
            flat_data = []
            for section, data in summary_data.items():
                for key, value in data.items():
                    flat_data.append({
                        'Section': section,
                        'Metric': key,
                        'Value': str(value)
                    })
            
            if format.lower() == 'excel':
                return self._generate_excel_report(flat_data, f"event_summary_{event_id}")
            elif format.lower() == 'pdf':
                # For PDF, we'd need additional PDF generation logic
                # For now, return structured data that can be used by frontend
                return {
                    'format': 'json',
                    'filename': f"event_summary_{event_id}.json",
                    'content': json.dumps(summary_data, indent=2),
                    'data': summary_data,
                    'generated_at': datetime.utcnow()
                }
            else:
                return self._generate_csv_report(flat_data, f"event_summary_{event_id}")
                
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"Error generating event summary report: {e}")
            raise BusinessLogicException("Failed to generate event summary report")
    
    # Organization Reports
    def generate_organization_events_report(
        self,
        organization_id: str,
        start_date: datetime = None,
        end_date: datetime = None,
        format: str = "csv"
    ) -> Dict[str, Any]:
        """Generate organization events summary report."""
        try:
            # Default to last 6 months if no dates provided
            if not end_date:
                end_date = datetime.utcnow()
            if not start_date:
                start_date = end_date - timedelta(days=180)
            
            # Get events
            events = self.db_session.query(Event).filter(
                Event.tenant_id == organization_id,
                Event.is_active == True,
                Event.start_datetime >= start_date,
                Event.start_datetime <= end_date
            ).order_by(Event.start_datetime.desc()).all()
            
            data = []
            for event in events:
                # Get registration stats
                total_registered = self.db_session.query(func.count(Attendee.id)).filter(
                    Attendee.event_id == event.id,
                    Attendee.is_active == True
                ).scalar()
                
                confirmed_registered = self.db_session.query(func.count(Attendee.id)).filter(
                    Attendee.event_id == event.id,
                    Attendee.registration_status.in_(['confirmed', 'approved']),
                    Attendee.is_active == True
                ).scalar()
                
                # Get attendance stats
                total_attended = self.db_session.query(func.count(func.distinct(AttendanceRecord.attendee_id))).filter(
                    AttendanceRecord.event_id == event.id
                ).scalar()
                
                # Calculate rates
                registration_rate = (total_registered / event.max_attendees * 100) if event.max_attendees else 0
                attendance_rate = (total_attended / confirmed_registered * 100) if confirmed_registered > 0 else 0
                
                # Calculate revenue
                total_revenue = self.db_session.query(func.coalesce(func.sum(Attendee.registration_fee_paid), 0)).filter(
                    Attendee.event_id == event.id,
                    Attendee.payment_status == 'paid'
                ).scalar()
                
                row = {
                    'Event Name': event.name,
                    'Event Date': event.start_datetime.strftime('%Y-%m-%d %H:%M') if event.start_datetime else '',
                    'Event Type': event.event_type,
                    'Event Status': event.status,
                    'Location': self._format_event_location(event),
                    'Capacity': event.max_attendees or 'Unlimited',
                    'Total Registered': total_registered,
                    'Confirmed Registered': confirmed_registered,
                    'Total Attended': total_attended,
                    'Registration Rate (%)': round(registration_rate, 2),
                    'Attendance Rate (%)': round(attendance_rate, 2),
                    'Total Revenue': float(total_revenue) if total_revenue else 0.0,
                    'Is Free': 'Yes' if event.is_free else 'No',
                    'Price': float(event.price) if event.price else 0.0,
                    'Currency': event.currency,
                    'Created Date': event.created_at.strftime('%Y-%m-%d'),
                    'Registration Opens': event.registration_start_date.strftime('%Y-%m-%d %H:%M') if event.registration_start_date else '',
                    'Registration Closes': event.registration_end_date.strftime('%Y-%m-%d %H:%M') if event.registration_end_date else ''
                }
                data.append(row)
            
            if format.lower() == 'excel':
                return self._generate_excel_report(data, f"organization_events_{organization_id}")
            else:
                return self._generate_csv_report(data, f"organization_events_{organization_id}")
                
        except Exception as e:
            logger.error(f"Error generating organization events report: {e}")
            raise BusinessLogicException("Failed to generate organization events report")
    
    def generate_user_activity_report(
        self,
        organization_id: str,
        start_date: datetime = None,
        end_date: datetime = None,
        format: str = "csv"
    ) -> Dict[str, Any]:
        """Generate user activity report for organization."""
        try:
            if not end_date:
                end_date = datetime.utcnow()
            if not start_date:
                start_date = end_date - timedelta(days=30)
            
            # Get organization users
            users = self.db_session.query(User).join(
                OrganizationUser,
                OrganizationUser.user_id == User.id
            ).filter(
                OrganizationUser.organization_id == organization_id,
                OrganizationUser.is_active == True,
                User.is_active == True
            ).all()
            
            data = []
            for user in users:
                # Get user's organization role
                org_user = self.db_session.query(OrganizationUser).filter(
                    OrganizationUser.user_id == user.id,
                    OrganizationUser.organization_id == organization_id
                ).first()
                
                # Count events created
                events_created = self.db_session.query(func.count(Event.id)).filter(
                    Event.created_by == user.id,
                    Event.tenant_id == organization_id,
                    Event.created_at >= start_date,
                    Event.created_at <= end_date
                ).scalar()
                
                # Count attendees they've registered
                attendees_registered = self.db_session.query(func.count(Attendee.id)).filter(
                    Attendee.created_by == user.id,
                    Attendee.created_at >= start_date,
                    Attendee.created_at <= end_date
                ).scalar()
                
                # Count check-ins they've performed
                checkins_performed = self.db_session.query(func.count(AttendanceRecord.id)).filter(
                    AttendanceRecord.checked_in_by == user.id,
                    AttendanceRecord.check_in_time >= start_date,
                    AttendanceRecord.check_in_time <= end_date
                ).scalar()
                
                row = {
                    'User Name': f"{user.first_name} {user.last_name}",
                    'Email': user.email,
                    'Role': org_user.role if org_user else 'Unknown',
                    'Last Login': user.last_login_at.strftime('%Y-%m-%d %H:%M:%S') if user.last_login_at else 'Never',
                    'Account Status': 'Active' if user.is_active else 'Inactive',
                    'Email Verified': 'Yes' if user.email_verified else 'No',
                    'MFA Enabled': 'Yes' if user.mfa_enabled else 'No',
                    'Events Created': events_created,
                    'Attendees Registered': attendees_registered,
                    'Check-ins Performed': checkins_performed,
                    'Join Date': org_user.created_at.strftime('%Y-%m-%d') if org_user else '',
                    'Timezone': user.timezone,
                    'Locale': user.locale
                }
                data.append(row)
            
            if format.lower() == 'excel':
                return self._generate_excel_report(data, f"user_activity_{organization_id}")
            else:
                return self._generate_csv_report(data, f"user_activity_{organization_id}")
                
        except Exception as e:
            logger.error(f"Error generating user activity report: {e}")
            raise BusinessLogicException("Failed to generate user activity report")
    
    # Analytics and Dashboard Data
    def generate_analytics_dashboard_data(self, organization_id: str) -> Dict[str, Any]:
        """Generate analytics data for dashboard."""
        try:
            now = datetime.utcnow()
            thirty_days_ago = now - timedelta(days=30)
            
            # Total events
            total_events = self.db_session.query(func.count(Event.id)).filter(
                Event.tenant_id == organization_id,
                Event.is_active == True
            ).scalar()
            
            # Active events (published and not ended)
            active_events = self.db_session.query(func.count(Event.id)).filter(
                Event.tenant_id == organization_id,
                Event.status == 'published',
                Event.end_datetime > now,
                Event.is_active == True
            ).scalar()
            
            # Upcoming events (starting in next 7 days)
            upcoming_events = self.db_session.query(func.count(Event.id)).filter(
                Event.tenant_id == organization_id,
                Event.status == 'published',
                Event.start_datetime >= now,
                Event.start_datetime <= now + timedelta(days=7),
                Event.is_active == True
            ).scalar()
            
            # Completed events
            completed_events = self.db_session.query(func.count(Event.id)).filter(
                Event.tenant_id == organization_id,
                Event.status == 'completed',
                Event.is_active == True
            ).scalar()
            
            # Total attendees (all time)
            total_attendees = self.db_session.query(func.count(Attendee.id)).join(
                Event, Attendee.event_id == Event.id
            ).filter(
                Event.tenant_id == organization_id,
                Attendee.is_active == True
            ).scalar()
            
            # Recent attendees (last 30 days)
            recent_attendees = self.db_session.query(func.count(Attendee.id)).join(
                Event, Attendee.event_id == Event.id
            ).filter(
                Event.tenant_id == organization_id,
                Attendee.registration_date >= thirty_days_ago,
                Attendee.is_active == True
            ).scalar()
            
            # Total check-ins (all time)
            total_checkins = self.db_session.query(func.count(AttendanceRecord.id)).join(
                Event, AttendanceRecord.event_id == Event.id
            ).filter(
                Event.tenant_id == organization_id
            ).scalar()
            
            # Recent check-ins (last 30 days)
            recent_checkins = self.db_session.query(func.count(AttendanceRecord.id)).join(
                Event, AttendanceRecord.event_id == Event.id
            ).filter(
                Event.tenant_id == organization_id,
                AttendanceRecord.check_in_time >= thirty_days_ago
            ).scalar()
            
            # Event registration trends (last 7 days)
            registration_trends = []
            for i in range(7):
                date = now - timedelta(days=i)
                date_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
                date_end = date_start + timedelta(days=1)
                
                daily_registrations = self.db_session.query(func.count(Attendee.id)).join(
                    Event, Attendee.event_id == Event.id
                ).filter(
                    Event.tenant_id == organization_id,
                    Attendee.registration_date >= date_start,
                    Attendee.registration_date < date_end,
                    Attendee.is_active == True
                ).scalar()
                
                registration_trends.append({
                    'date': date_start.strftime('%Y-%m-%d'),
                    'registrations': daily_registrations
                })
            
            # Top events by attendance
            top_events = self.db_session.query(
                Event.name,
                Event.start_datetime,
                func.count(AttendanceRecord.id).label('attendance_count')
            ).join(
                AttendanceRecord, Event.id == AttendanceRecord.event_id
            ).filter(
                Event.tenant_id == organization_id,
                Event.is_active == True
            ).group_by(
                Event.id, Event.name, Event.start_datetime
            ).order_by(
                desc('attendance_count')
            ).limit(5).all()
            
            # Revenue statistics
            total_revenue = self.db_session.query(
                func.coalesce(func.sum(Attendee.registration_fee_paid), 0)
            ).join(
                Event, Attendee.event_id == Event.id
            ).filter(
                Event.tenant_id == organization_id,
                Attendee.payment_status == 'paid'
            ).scalar()
            
            return {
                'summary': {
                    'total_events': total_events,
                    'active_events': active_events,
                    'upcoming_events': upcoming_events,
                    'completed_events': completed_events,
                    'total_attendees': total_attendees,
                    'recent_attendees': recent_attendees,
                    'total_checkins': total_checkins,
                    'recent_checkins': recent_checkins,
                    'total_revenue': float(total_revenue) if total_revenue else 0.0
                },
                'trends': {
                    'registration_trends': list(reversed(registration_trends))
                },
                'top_events': [
                    {
                        'name': event.name,
                        'date': event.start_datetime.strftime('%Y-%m-%d') if event.start_datetime else '',
                        'attendance': event.attendance_count
                    }
                    for event in top_events
                ],
                'generated_at': now
            }
            
        except Exception as e:
            logger.error(f"Error generating analytics dashboard data: {e}")
            raise BusinessLogicException("Failed to generate analytics data")
    
    # Ticket and Scan Reports
    def generate_ticket_scan_report(
        self,
        event_id: str,
        format: str = "csv",
        include_failed_scans: bool = True
    ) -> Dict[str, Any]:
        """Generate ticket scan log report."""
        try:
            event = self.db_session.query(Event).filter(
                Event.id == event_id,
                Event.is_active == True
            ).first()
            
            if not event:
                raise ValidationException("Event not found")
            
            # Get scan logs
            query = self.db_session.query(TicketScanLog).filter(
                TicketScanLog.event_id == event_id
            )
            
            if not include_failed_scans:
                query = query.filter(TicketScanLog.success == True)
            
            scan_logs = query.order_by(TicketScanLog.scanned_at.desc()).all()
            
            data = []
            for log in scan_logs:
                # Get ticket and attendee info
                ticket = self.db_session.query(Ticket).filter(
                    Ticket.id == log.ticket_id
                ).first()
                
                attendee = None
                if ticket:
                    attendee = self.db_session.query(Attendee).filter(
                        Attendee.id == ticket.attendee_id
                    ).first()
                
                row = {
                    'Event Name': event.name,
                    'Scan Date': log.scanned_at.strftime('%Y-%m-%d %H:%M:%S'),
                    'Ticket ID': str(log.ticket_id),
                    'Attendee Name': f"{attendee.first_name} {attendee.last_name}" if attendee else 'Unknown',
                    'Attendee Email': attendee.email if attendee else 'Unknown',
                    'Scan Method': log.scan_method,
                    'Scan Location': log.scan_location or '',
                    'Scan Result': log.scan_result,
                    'Success': 'Yes' if log.success else 'No',
                    'Error Message': log.error_message or '',
                    'Scanned By': log.scanned_by or 'System',
                    'IP Address': log.ip_address or '',
                    'GPS Latitude': log.gps_latitude or '',
                    'GPS Longitude': log.gps_longitude or '',
                    'App Version': log.app_version or '',
                    'Raw Scan Data': log.raw_scan_data or '',
                    'Device Info': json.dumps(log.device_info) if log.device_info else '',
                    'Notes': log.notes or ''
                }
                data.append(row)
            
            if format.lower() == 'excel':
                return self._generate_excel_report(data, f"ticket_scan_report_{event_id}")
            else:
                return self._generate_csv_report(data, f"ticket_scan_report_{event_id}")
                
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"Error generating ticket scan report: {e}")
            raise BusinessLogicException("Failed to generate ticket scan report")
    
    # Helper Methods
    def _calculate_event_statistics(self, event_id: str) -> Dict[str, Any]:
        """Calculate comprehensive statistics for an event."""
        try:
            # Registration statistics
            total_registered = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.is_active == True
            ).scalar()
            
            confirmed_attendees = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.registration_status == 'confirmed',
                Attendee.is_active == True
            ).scalar()
            
            pending_attendees = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.registration_status == 'pending',
                Attendee.is_active == True
            ).scalar()
            
            cancelled_attendees = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.registration_status == 'cancelled',
                Attendee.is_active == True
            ).scalar()
            
            waitlisted_attendees = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.registration_status == 'waitlist',
                Attendee.is_active == True
            ).scalar()
            
            # Attendance statistics
            checked_in_count = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.attendance_status.in_(['checked_in', 'checked_out']),
                Attendee.is_active == True
            ).scalar()
            
            checked_out_count = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.attendance_status == 'checked_out',
                Attendee.is_active == True
            ).scalar()
            
            no_show_count = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.attendance_status == 'no_show',
                Attendee.is_active == True
            ).scalar()
            
            # Financial statistics
            total_revenue = self.db_session.query(
                func.coalesce(func.sum(Attendee.registration_fee_paid), 0)
            ).filter(
                Attendee.event_id == event_id,
                Attendee.payment_status == 'paid'
            ).scalar()
            
            paid_registrations = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.payment_status == 'paid',
                Attendee.is_active == True
            ).scalar()
            
            pending_payments = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.payment_status == 'pending',
                Attendee.is_active == True
            ).scalar()
            
            # Calculate rates
            event = self.db_session.query(Event).filter(Event.id == event_id).first()
            registration_rate = (total_registered / event.max_attendees * 100) if event and event.max_attendees else None
            attendance_rate = (checked_in_count / confirmed_attendees * 100) if confirmed_attendees > 0 else 0
            average_ticket_price = (float(total_revenue) / paid_registrations) if paid_registrations > 0 else 0
            
            return {
                'total_registered': total_registered,
                'confirmed_attendees': confirmed_attendees,
                'pending_attendees': pending_attendees,
                'cancelled_attendees': cancelled_attendees,
                'waitlisted_attendees': waitlisted_attendees,
                'checked_in_count': checked_in_count,
                'checked_out_count': checked_out_count,
                'no_show_count': no_show_count,
                'total_revenue': float(total_revenue) if total_revenue else 0.0,
                'paid_registrations': paid_registrations,
                'pending_payments': pending_payments,
                'registration_rate': registration_rate,
                'attendance_rate': attendance_rate,
                'average_ticket_price': average_ticket_price
            }
            
        except Exception as e:
            logger.error(f"Error calculating event statistics: {e}")
            return {}
    
    def _format_event_location(self, event: Event) -> str:
        """Format event location for display."""
        if event.is_virtual:
            return "Virtual Event"
        
        location_parts = []
        if event.venue_name:
            location_parts.append(event.venue_name)
        if event.venue_city:
            location_parts.append(event.venue_city)
        if event.venue_state:
            location_parts.append(event.venue_state)
        if event.venue_country:
            location_parts.append(event.venue_country)
        
        return ", ".join(location_parts) if location_parts else "Location TBD"
    
    def _generate_csv_report(self, data: List[Dict], filename: str) -> Dict[str, Any]:
        """Generate CSV report and upload to S3."""
        try:
            if not data:
                raise ValidationException("No data to export")
            
            # Create DataFrame
            df = pd.DataFrame(data)
            
            # Convert to CSV
            csv_buffer = io.StringIO()
            df.to_csv(csv_buffer, index=False, encoding='utf-8')
            csv_content = csv_buffer.getvalue()
            
            # Generate unique filename
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            unique_filename = f"{filename}_{timestamp}.csv"
            
            # Upload to S3 if available
            file_data = io.BytesIO(csv_content.encode('utf-8'))
            s3_key = f"reports/{unique_filename}"
            
            if hasattr(self.file_service, 's3_client') and self.file_service.s3_client:
                try:
                    file_url = self.file_service._upload_to_s3(
                        file_data,
                        s3_key,
                        'text/csv',
                        unique_filename
                    )
                    
                    return {
                        'report_id': str(uuid.uuid4()),
                        'format': 'csv',
                        'filename': unique_filename,
                        'file_url': file_url,
                        's3_key': s3_key,
                        'file_size_bytes': len(csv_content.encode('utf-8')),
                        'record_count': len(data),
                        'generated_at': datetime.utcnow(),
                        'status': 'completed'
                    }
                except Exception as s3_error:
                    logger.warning(f"S3 upload failed, returning content directly: {s3_error}")
                    # Fall back to returning content directly
                    pass
            
            # Return CSV content directly if S3 not available
            return {
                'report_id': str(uuid.uuid4()),
                'format': 'csv',
                'filename': unique_filename,
                'content': csv_content,
                'file_size_bytes': len(csv_content.encode('utf-8')),
                'record_count': len(data),
                'generated_at': datetime.utcnow(),
                'status': 'completed'
            }
                
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"Error generating CSV report: {e}")
            raise BusinessLogicException("Failed to generate CSV report")
    
    def _generate_excel_report(self, data: List[Dict], filename: str) -> Dict[str, Any]:
        """Generate Excel report and upload to S3."""
        try:
            if not data:
                raise ValidationException("No data to export")
            
            # Create DataFrame
            df = pd.DataFrame(data)
            
            # Convert to Excel
            excel_buffer = io.BytesIO()
            with pd.ExcelWriter(excel_buffer, engine='xlsxwriter') as writer:
                df.to_excel(writer, sheet_name='Report', index=False)
                
                # Get workbook and worksheet
                workbook = writer.book
                worksheet = writer.sheets['Report']
                
                # Add formatting
                header_format = workbook.add_format({
                    'bold': True,
                    'text_wrap': True,
                    'valign': 'top',
                    'fg_color': '#D7E4BC',
                    'border': 1
                })
                
                # Apply header formatting
                for col_num, value in enumerate(df.columns.values):
                    worksheet.write(0, col_num, value, header_format)
                
                # Auto-adjust column widths
                for i, col in enumerate(df.columns):
                    try:
                        column_len = max(df[col].astype(str).str.len().max(), len(col) + 2)
                        worksheet.set_column(i, i, min(column_len, 50))
                    except:
                        worksheet.set_column(i, i, 20)  # Default width
            
            excel_content = excel_buffer.getvalue()
            
            # Generate unique filename
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            unique_filename = f"{filename}_{timestamp}.xlsx"
            
            # Upload to S3 if available
            file_data = io.BytesIO(excel_content)
            s3_key = f"reports/{unique_filename}"
            
            if hasattr(self.file_service, 's3_client') and self.file_service.s3_client:
                try:
                    file_url = self.file_service._upload_to_s3(
                        file_data,
                        s3_key,
                        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                        unique_filename
                    )
                    
                    return {
                        'report_id': str(uuid.uuid4()),
                        'format': 'excel',
                        'filename': unique_filename,
                        'file_url': file_url,
                        's3_key': s3_key,
                        'file_size_bytes': len(excel_content),
                        'record_count': len(data),
                        'generated_at': datetime.utcnow(),
                        'status': 'completed'
                    }
                except Exception as s3_error:
                    logger.warning(f"S3 upload failed, returning content directly: {s3_error}")
                    # Fall back to returning content directly
                    pass
            
            # Return Excel content directly if S3 not available
            return {
                'report_id': str(uuid.uuid4()),
                'format': 'excel',
                'filename': unique_filename,
                'content': excel_content,
                'file_size_bytes': len(excel_content),
                'record_count': len(data),
                'generated_at': datetime.utcnow(),
                'status': 'completed'
            }
                
        except Exception as e:
            if isinstance(e, ValidationException):
                raise
            logger.error(f"Error generating Excel report: {e}")
            raise BusinessLogicException("Failed to generate Excel report")
    
    # Advanced Analytics Methods
    def generate_custom_analytics_report(
        self,
        organization_id: str,
        metrics: List[str],
        filters: Dict[str, Any] = None,
        group_by: List[str] = None,
        date_range: Dict[str, datetime] = None,
        format: str = "json"
    ) -> Dict[str, Any]:
        """Generate custom analytics report with flexible metrics and grouping."""
        try:
            filters = filters or {}
            group_by = group_by or []
            
            # Set default date range
            if not date_range:
                end_date = datetime.utcnow()
                start_date = end_date - timedelta(days=30)
                date_range = {'start': start_date, 'end': end_date}
            
            analytics_data = []
            
            # Process each metric
            for metric in metrics:
                if metric == "registrations":
                    data = self._get_registration_analytics(organization_id, date_range, filters, group_by)
                elif metric == "attendance":
                    data = self._get_attendance_analytics(organization_id, date_range, filters, group_by)
                elif metric == "revenue":
                    data = self._get_revenue_analytics(organization_id, date_range, filters, group_by)
                elif metric == "engagement":
                    data = self._get_engagement_analytics(organization_id, date_range, filters, group_by)
                else:
                    logger.warning(f"Unknown metric: {metric}")
                    continue
                
                analytics_data.append({
                    'metric': metric,
                    'data': data
                })
            
            result = {
                'organization_id': organization_id,
                'metrics': metrics,
                'date_range': {
                    'start': date_range['start'].isoformat(),
                    'end': date_range['end'].isoformat()
                },
                'filters': filters,
                'group_by': group_by,
                'analytics_data': analytics_data,
                'generated_at': datetime.utcnow()
            }
            
            if format.lower() == 'csv':
                # Flatten data for CSV export
                flat_data = self._flatten_analytics_data(analytics_data)
                return self._generate_csv_report(flat_data, f"custom_analytics_{organization_id}")
            elif format.lower() == 'excel':
                flat_data = self._flatten_analytics_data(analytics_data)
                return self._generate_excel_report(flat_data, f"custom_analytics_{organization_id}")
            else:
                return {
                    'format': 'json',
                    'filename': f"custom_analytics_{organization_id}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json",
                    'content': json.dumps(result, indent=2, default=str),
                    'data': result,
                    'generated_at': datetime.utcnow()
                }
                
        except Exception as e:
            logger.error(f"Error generating custom analytics report: {e}")
            raise BusinessLogicException("Failed to generate custom analytics report")
    
    def _get_registration_analytics(self, organization_id: str, date_range: Dict, filters: Dict, group_by: List) -> List[Dict]:
        """Get registration analytics data."""
        query = self.db_session.query(Attendee).join(
            Event, Attendee.event_id == Event.id
        ).filter(
            Event.tenant_id == organization_id,
            Attendee.registration_date >= date_range['start'],
            Attendee.registration_date <= date_range['end'],
            Attendee.is_active == True
        )
        
        # Apply filters
        if filters.get('event_type'):
            query = query.filter(Event.event_type == filters['event_type'])
        if filters.get('registration_status'):
            query = query.filter(Attendee.registration_status == filters['registration_status'])
        
        attendees = query.all()
        
        # Group data
        if 'date' in group_by:
            # Group by date
            grouped_data = {}
            for attendee in attendees:
                date_key = attendee.registration_date.strftime('%Y-%m-%d')
                if date_key not in grouped_data:
                    grouped_data[date_key] = 0
                grouped_data[date_key] += 1
            
            return [{'date': k, 'count': v} for k, v in grouped_data.items()]
        else:
            return [{'total_registrations': len(attendees)}]
    
    def _get_attendance_analytics(self, organization_id: str, date_range: Dict, filters: Dict, group_by: List) -> List[Dict]:
        """Get attendance analytics data."""
        query = self.db_session.query(AttendanceRecord).join(
            Event, AttendanceRecord.event_id == Event.id
        ).filter(
            Event.tenant_id == organization_id,
            AttendanceRecord.check_in_time >= date_range['start'],
            AttendanceRecord.check_in_time <= date_range['end']
        )
        
        # Apply filters
        if filters.get('event_type'):
            query = query.filter(Event.event_type == filters['event_type'])
        
        records = query.all()
        
        # Group data
        if 'date' in group_by:
            grouped_data = {}
            for record in records:
                date_key = record.check_in_time.strftime('%Y-%m-%d')
                if date_key not in grouped_data:
                    grouped_data[date_key] = 0
                grouped_data[date_key] += 1
            
            return [{'date': k, 'check_ins': v} for k, v in grouped_data.items()]
        else:
            return [{'total_check_ins': len(records)}]
    
    def _get_revenue_analytics(self, organization_id: str, date_range: Dict, filters: Dict, group_by: List) -> List[Dict]:
        """Get revenue analytics data."""
        query = self.db_session.query(Attendee).join(
            Event, Attendee.event_id == Event.id
        ).filter(
            Event.tenant_id == organization_id,
            Attendee.registration_date >= date_range['start'],
            Attendee.registration_date <= date_range['end'],
            Attendee.payment_status == 'paid',
            Attendee.is_active == True
        )
        
        # Apply filters
        if filters.get('event_type'):
            query = query.filter(Event.event_type == filters['event_type'])
        
        attendees = query.all()
        
        # Group data
        if 'date' in group_by:
            grouped_data = {}
            for attendee in attendees:
                date_key = attendee.registration_date.strftime('%Y-%m-%d')
                if date_key not in grouped_data:
                    grouped_data[date_key] = 0
                grouped_data[date_key] += float(attendee.registration_fee_paid or 0)
            
            return [{'date': k, 'revenue': v} for k, v in grouped_data.items()]
        else:
            total_revenue = sum(float(a.registration_fee_paid or 0) for a in attendees)
            return [{'total_revenue': total_revenue}]
    
    def _get_engagement_analytics(self, organization_id: str, date_range: Dict, filters: Dict, group_by: List) -> List[Dict]:
        """Get engagement analytics data."""
        # This would typically involve email open rates, click rates, etc.
        # For now, return basic engagement metrics
        
        # Get events with their attendance rates
        events = self.db_session.query(Event).filter(
            Event.tenant_id == organization_id,
            Event.start_datetime >= date_range['start'],
            Event.start_datetime <= date_range['end'],
            Event.is_active == True
        ).all()
        
        engagement_data = []
        for event in events:
            total_registered = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event.id,
                Attendee.registration_status == 'confirmed'
            ).scalar()
            
            total_attended = self.db_session.query(func.count(AttendanceRecord.id)).filter(
                AttendanceRecord.event_id == event.id
            ).scalar()
            
            engagement_rate = (total_attended / total_registered * 100) if total_registered > 0 else 0
            
            engagement_data.append({
                'event_name': event.name,
                'engagement_rate': engagement_rate,
                'total_registered': total_registered,
                'total_attended': total_attended
            })
        
        return engagement_data
    
    def _flatten_analytics_data(self, analytics_data: List[Dict]) -> List[Dict]:
        """Flatten analytics data for CSV/Excel export."""
        flat_data = []
        
        for metric_data in analytics_data:
            metric_name = metric_data['metric']
            data_points = metric_data['data']
            
            for point in data_points:
                row = {'metric': metric_name}
                row.update(point)
                flat_data.append(row)
        
        return flat_data