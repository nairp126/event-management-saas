"""Attendance tracking service for events."""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from sqlalchemy import and_, func, desc
from sqlalchemy.orm import joinedload

from app.config.settings import settings
from app.core.exceptions import ValidationException, BusinessLogicException
from app.models.event import Event
from app.models.attendee import Attendee
from app.models.attendance import AttendanceRecord
from app.models.ticket import Ticket, TicketScanLog
from app.models.user import User
from app.schemas.attendance import (
    AttendanceRecordCreate,
    AttendanceRecordResponse,
    BulkCheckInRequest,
    AttendanceStatsResponse
)
from .base import BaseService

logger = logging.getLogger(__name__)

class AttendanceService(BaseService):
    """Service for managing event attendance and check-ins."""
    
    def __init__(self, db_session):
        super().__init__(db_session)
    
    def check_in_attendee(
        self, 
        event_id: str, 
        attendee_id: str = None,
        ticket_hash: str = None,
        check_in_method: str = "qr_scan",
        location: str = None,
        notes: str = None,
        checked_in_by: str = None
    ) -> AttendanceRecordResponse:
        """Check in attendee to event."""
        try:
            # Get event
            event = self.db_session.query(Event).filter(
                Event.id == event_id,
                Event.is_deleted == False
            ).first()
            
            if not event:
                raise NotFoundException("Event not found")
            
            # Validate event is active and check-in is allowed
            if event.status != "published":
                raise ValidationException("Event is not active")
            
            now = datetime.utcnow()
            
            # Check if event has started (allow check-in 30 minutes early)
            if event.start_datetime and now < event.start_datetime - timedelta(minutes=30):
                raise ValidationException("Check-in not yet available for this event")
            
            # Check if event has ended (allow check-in up to 1 hour after end)
            if event.end_datetime and now > event.end_datetime + timedelta(hours=1):
                raise ValidationException("Check-in period has ended for this event")
            
            attendee = None
            
            # Find attendee by ticket hash or attendee ID
            if ticket_hash:
                ticket = self.db_session.query(Ticket).filter(
                    Ticket.security_hash == ticket_hash,
                    Ticket.is_active == True
                ).first()
                
                if not ticket:
                    raise ValidationException("Invalid or expired ticket")
                
                attendee = self.db_session.query(Attendee).filter(
                    Attendee.id == ticket.attendee_id
                ).first()
                
                # Log ticket scan
                scan_log = TicketScanLog(
                    ticket_id=ticket.id,
                    scanned_at=now,
                    scan_type="check_in",
                    location=location,
                    scanned_by=checked_in_by,
                    is_valid=True
                )
                self.db_session.add(scan_log)
                
            elif attendee_id:
                attendee = self.db_session.query(Attendee).filter(
                    Attendee.id == attendee_id,
                    Attendee.event_id == event_id,
                    Attendee.is_deleted == False
                ).first()
            else:
                raise ValidationException("Either attendee_id or ticket_hash must be provided")
            
            if not attendee:
                raise NotFoundException("Attendee not found")
            
            # Check if attendee is confirmed/approved
            if attendee.registration_status not in ["confirmed", "approved"]:
                raise ValidationException(f"Attendee registration status is {attendee.registration_status}")
            
            # Check if already checked in
            existing_attendance = self.db_session.query(AttendanceRecord).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.attendee_id == attendee.id,
                AttendanceRecord.checked_out_at.is_(None)  # Not checked out
            ).first()
            
            if existing_attendance:
                raise ValidationException("Attendee is already checked in")
            
            # Create attendance record
            attendance_record = AttendanceRecord(
                event_id=event_id,
                attendee_id=attendee.id,
                checked_in_at=now,
                check_in_method=check_in_method,
                location=location,
                notes=notes,
                checked_in_by=checked_in_by,
                created_by=checked_in_by
            )
            
            self.db_session.add(attendance_record)
            
            # Update attendee status
            attendee.attendance_status = "present"
            attendee.checked_in_at = now
            attendee.updated_by = checked_in_by
            
            self.db_session.commit()
            
            logger.info(f"Attendee {attendee.id} checked in to event {event_id}")
            
            return AttendanceRecordResponse(
                id=str(attendance_record.id),
                event_id=str(event_id),
                attendee_id=str(attendee.id),
                attendee_name=f"{attendee.first_name} {attendee.last_name}",
                attendee_email=attendee.email,
                checked_in_at=attendance_record.checked_in_at,
                check_in_method=attendance_record.check_in_method,
                location=attendance_record.location,
                notes=attendance_record.notes
            )
            
        except Exception as e:
            self.db_session.rollback()
            if isinstance(e, (ValidationException, NotFoundException, BusinessLogicException)):
                raise
            logger.error(f"Check-in error: {e}")
            raise BusinessLogicException("Failed to check in attendee")
    
    def check_out_attendee(
        self, 
        event_id: str, 
        attendee_id: str,
        location: str = None,
        notes: str = None,
        checked_out_by: str = None
    ) -> AttendanceRecordResponse:
        """Check out attendee from event."""
        try:
            # Find active attendance record
            attendance_record = self.db_session.query(AttendanceRecord).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.attendee_id == attendee_id,
                AttendanceRecord.checked_out_at.is_(None)
            ).first()
            
            if not attendance_record:
                raise NotFoundException("Active attendance record not found")
            
            # Update attendance record
            now = datetime.utcnow()
            attendance_record.checked_out_at = now
            attendance_record.check_out_location = location
            attendance_record.check_out_notes = notes
            attendance_record.checked_out_by = checked_out_by
            attendance_record.updated_by = checked_out_by
            
            # Calculate duration
            if attendance_record.checked_in_at:
                duration = now - attendance_record.checked_in_at
                attendance_record.duration_minutes = int(duration.total_seconds() / 60)
            
            # Update attendee status
            attendee = self.db_session.query(Attendee).filter(
                Attendee.id == attendee_id
            ).first()
            
            if attendee:
                attendee.attendance_status = "left"
                attendee.checked_out_at = now
                attendee.updated_by = checked_out_by
            
            self.db_session.commit()
            
            logger.info(f"Attendee {attendee_id} checked out from event {event_id}")
            
            return AttendanceRecordResponse(
                id=str(attendance_record.id),
                event_id=str(event_id),
                attendee_id=str(attendee_id),
                attendee_name=f"{attendee.first_name} {attendee.last_name}" if attendee else "",
                attendee_email=attendee.email if attendee else "",
                checked_in_at=attendance_record.checked_in_at,
                checked_out_at=attendance_record.checked_out_at,
                duration_minutes=attendance_record.duration_minutes,
                check_in_method=attendance_record.check_in_method,
                location=attendance_record.location,
                check_out_location=attendance_record.check_out_location,
                notes=attendance_record.notes,
                check_out_notes=attendance_record.check_out_notes
            )
            
        except Exception as e:
            self.db_session.rollback()
            if isinstance(e, (ValidationException, NotFoundException)):
                raise
            logger.error(f"Check-out error: {e}")
            raise BusinessLogicException("Failed to check out attendee")
    
    def bulk_check_in(
        self, 
        event_id: str, 
        request: BulkCheckInRequest,
        checked_in_by: str
    ) -> Dict[str, Any]:
        """Bulk check-in multiple attendees."""
        results = {
            "successful": [],
            "failed": [],
            "total_processed": len(request.attendee_ids),
            "successful_count": 0,
            "failed_count": 0
        }
        
        for attendee_id in request.attendee_ids:
            try:
                attendance_record = self.check_in_attendee(
                    event_id=event_id,
                    attendee_id=attendee_id,
                    check_in_method="bulk_manual",
                    location=request.location,
                    notes=request.notes,
                    checked_in_by=checked_in_by
                )
                
                results["successful"].append({
                    "attendee_id": attendee_id,
                    "attendance_record": attendance_record
                })
                results["successful_count"] += 1
                
            except Exception as e:
                results["failed"].append({
                    "attendee_id": attendee_id,
                    "error": str(e)
                })
                results["failed_count"] += 1
                logger.warning(f"Bulk check-in failed for attendee {attendee_id}: {e}")
        
        return results
    
    def get_event_attendance_stats(self, event_id: str) -> AttendanceStatsResponse:
        """Get attendance statistics for an event."""
        try:
            # Total registered attendees
            total_registered = self.db_session.query(func.count(Attendee.id)).filter(
                Attendee.event_id == event_id,
                Attendee.is_deleted == False,
                Attendee.registration_status.in_(["confirmed", "approved"])
            ).scalar()
            
            # Currently checked in (no check-out time)
            currently_present = self.db_session.query(func.count(AttendanceRecord.id)).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.checked_out_at.is_(None)
            ).scalar()
            
            # Total who have checked in at some point
            total_checked_in = self.db_session.query(func.count(func.distinct(AttendanceRecord.attendee_id))).filter(
                AttendanceRecord.event_id == event_id
            ).scalar()
            
            # Total who have left (checked out)
            total_checked_out = self.db_session.query(func.count(AttendanceRecord.id)).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.checked_out_at.isnot(None)
            ).scalar()
            
            # No shows (registered but never checked in)
            no_shows = total_registered - total_checked_in
            
            # Attendance rate
            attendance_rate = (total_checked_in / total_registered * 100) if total_registered > 0 else 0
            
            # Recent check-ins (last 30 minutes)
            thirty_minutes_ago = datetime.utcnow() - timedelta(minutes=30)
            recent_checkins = self.db_session.query(func.count(AttendanceRecord.id)).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.checked_in_at >= thirty_minutes_ago
            ).scalar()
            
            return AttendanceStatsResponse(
                event_id=str(event_id),
                total_registered=total_registered,
                total_checked_in=total_checked_in,
                currently_present=currently_present,
                total_checked_out=total_checked_out,
                no_shows=no_shows,
                attendance_rate=round(attendance_rate, 2),
                recent_checkins=recent_checkins
            )
            
        except Exception as e:
            logger.error(f"Error getting attendance stats: {e}")
            raise BusinessLogicException("Failed to get attendance statistics")
    
    def get_attendance_records(
        self, 
        event_id: str,
        skip: int = 0,
        limit: int = 100,
        status_filter: str = None
    ) -> List[AttendanceRecordResponse]:
        """Get attendance records for an event."""
        try:
            query = self.db_session.query(AttendanceRecord).filter(
                AttendanceRecord.event_id == event_id
            ).options(
                joinedload(AttendanceRecord.attendee)
            )
            
            # Apply status filter
            if status_filter == "present":
                query = query.filter(AttendanceRecord.checked_out_at.is_(None))
            elif status_filter == "left":
                query = query.filter(AttendanceRecord.checked_out_at.isnot(None))
            
            # Order by check-in time (most recent first)
            query = query.order_by(desc(AttendanceRecord.checked_in_at))
            
            # Apply pagination
            records = query.offset(skip).limit(limit).all()
            
            return [
                AttendanceRecordResponse(
                    id=str(record.id),
                    event_id=str(record.event_id),
                    attendee_id=str(record.attendee_id),
                    attendee_name=f"{record.attendee.first_name} {record.attendee.last_name}",
                    attendee_email=record.attendee.email,
                    checked_in_at=record.checked_in_at,
                    checked_out_at=record.checked_out_at,
                    duration_minutes=record.duration_minutes,
                    check_in_method=record.check_in_method,
                    location=record.location,
                    check_out_location=record.check_out_location,
                    notes=record.notes,
                    check_out_notes=record.check_out_notes
                )
                for record in records
            ]
            
        except Exception as e:
            logger.error(f"Error getting attendance records: {e}")
            raise BusinessLogicException("Failed to get attendance records")
    
    def get_attendee_attendance_history(self, attendee_id: str) -> List[AttendanceRecordResponse]:
        """Get attendance history for a specific attendee."""
        try:
            records = self.db_session.query(AttendanceRecord).filter(
                AttendanceRecord.attendee_id == attendee_id
            ).options(
                joinedload(AttendanceRecord.event),
                joinedload(AttendanceRecord.attendee)
            ).order_by(desc(AttendanceRecord.checked_in_at)).all()
            
            return [
                AttendanceRecordResponse(
                    id=str(record.id),
                    event_id=str(record.event_id),
                    event_title=record.event.title,
                    attendee_id=str(record.attendee_id),
                    attendee_name=f"{record.attendee.first_name} {record.attendee.last_name}",
                    attendee_email=record.attendee.email,
                    checked_in_at=record.checked_in_at,
                    checked_out_at=record.checked_out_at,
                    duration_minutes=record.duration_minutes,
                    check_in_method=record.check_in_method,
                    location=record.location,
                    check_out_location=record.check_out_location,
                    notes=record.notes,
                    check_out_notes=record.check_out_notes
                )
                for record in records
            ]
            
        except Exception as e:
            logger.error(f"Error getting attendee attendance history: {e}")
            raise BusinessLogicException("Failed to get attendance history")
    
    def validate_ticket_for_checkin(self, ticket_hash: str, event_id: str) -> Dict[str, Any]:
        """Validate ticket for check-in without actually checking in."""
        try:
            ticket = self.db_session.query(Ticket).filter(
                Ticket.security_hash == ticket_hash,
                Ticket.is_active == True
            ).options(
                joinedload(Ticket.attendee)
            ).first()
            
            if not ticket:
                return {
                    "valid": False,
                    "reason": "Invalid or expired ticket"
                }
            
            attendee = ticket.attendee
            if not attendee or attendee.event_id != event_id:
                return {
                    "valid": False,
                    "reason": "Ticket does not belong to this event"
                }
            
            if attendee.registration_status not in ["confirmed", "approved"]:
                return {
                    "valid": False,
                    "reason": f"Attendee registration status is {attendee.registration_status}"
                }
            
            # Check if already checked in
            existing_attendance = self.db_session.query(AttendanceRecord).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.attendee_id == attendee.id,
                AttendanceRecord.checked_out_at.is_(None)
            ).first()
            
            if existing_attendance:
                return {
                    "valid": False,
                    "reason": "Attendee is already checked in",
                    "checked_in_at": existing_attendance.checked_in_at
                }
            
            return {
                "valid": True,
                "attendee": {
                    "id": str(attendee.id),
                    "name": f"{attendee.first_name} {attendee.last_name}",
                    "email": attendee.email,
                    "registration_status": attendee.registration_status,
                    "ticket_type": attendee.ticket_type
                }
            }
            
        except Exception as e:
            logger.error(f"Ticket validation error: {e}")
            return {
                "valid": False,
                "reason": "Ticket validation failed"
            }
    
    def get_real_time_attendance_count(self, event_id: str) -> Dict[str, int]:
        """Get real-time attendance count for an event."""
        try:
            # Current attendees (checked in but not checked out)
            current_count = self.db_session.query(func.count(AttendanceRecord.id)).filter(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.checked_out_at.is_(None)
            ).scalar()
            
            # Total unique attendees who have checked in today
            today = datetime.utcnow().date()
            today_count = self.db_session.query(func.count(func.distinct(AttendanceRecord.attendee_id))).filter(
                AttendanceRecord.event_id == event_id,
                func.date(AttendanceRecord.checked_in_at) == today
            ).scalar()
            
            return {
                "current_attendees": current_count,
                "total_today": today_count,
                "last_updated": datetime.utcnow()
            }
            
        except Exception as e:
            logger.error(f"Error getting real-time attendance count: {e}")
            return {
                "current_attendees": 0,
                "total_today": 0,
                "last_updated": datetime.utcnow()
            }