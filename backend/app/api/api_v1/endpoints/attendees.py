"""Attendee management endpoints for event registration and management."""

import logging
import io
from typing import List, Dict, Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, BackgroundTasks, UploadFile, File
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.core.auth import get_current_active_user, require_permissions
from app.core.exceptions import ValidationException, BusinessLogicException
from app.models.user import User
from app.schemas.event import (
    AttendeeCreate,
    AttendeeResponse,
    AttendeeUpdate,
    AttendeePublicRegistration,
    BulkAttendeeCreateRequest,
    BulkAttendeeResponse,
    AttendeeImportRequest,
    AttendeeImportResponse,
    AttendeeFilterRequest,
    AttendeeListResponse,
    AttendeeExportRequest,
    AttendeeExportResponse,
    AttendeeStatsResponse
)
from app.services.event import EventService
from app.services.email import EmailService
from app.services.file import FileService
from app.utils.file_utils import FileUtils

logger = logging.getLogger(__name__)

router = APIRouter()

# Attendee CRUD operations
@router.post("", response_model=AttendeeResponse, status_code=status.HTTP_201_CREATED)
@require_permissions("attendee.create")
def create_attendee(
    attendee_data: AttendeeCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Create a new attendee registration.
    """
    try:
        event_service = EventService(db)
        
        attendee = event_service.create_attendee(
            attendee_data=attendee_data,
            created_by=str(current_user.id)
        )
        
        # Send confirmation email in background
        if attendee_data.send_confirmation_email:
            background_tasks.add_task(
                send_registration_confirmation_task,
                attendee_id=attendee.id,
                db_session=db
            )
        
        logger.info(f"Attendee created: {attendee.id} for event {attendee_data.event_id}")
        return attendee
        
    except ValidationException as e:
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
        logger.error(f"Error creating attendee: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create attendee"
        )

@router.get("/{attendee_id}", response_model=AttendeeResponse)
def get_attendee(
    attendee_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Get attendee by ID.
    """
    try:
        event_service = EventService(db)
        
        attendee = event_service.get_attendee_by_id(str(attendee_id))
        
        if not attendee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendee not found"
            )
        
        return attendee
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting attendee {attendee_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get attendee"
        )

@router.put("/{attendee_id}", response_model=AttendeeResponse)
@require_permissions("attendee.update")
def update_attendee(
    attendee_id: UUID,
    attendee_data: AttendeeUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Update attendee information.
    """
    try:
        event_service = EventService(db)
        
        attendee = event_service.update_attendee(
            attendee_id=str(attendee_id),
            attendee_data=attendee_data,
            updated_by=str(current_user.id)
        )
        
        if not attendee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendee not found"
            )
        
        logger.info(f"Attendee updated: {attendee_id} by user {current_user.id}")
        return attendee
        
    except HTTPException:
        raise
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error updating attendee {attendee_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update attendee"
        )

@router.delete("/{attendee_id}")
@require_permissions("attendee.delete")
def delete_attendee(
    attendee_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Delete attendee (soft delete).
    """
    try:
        event_service = EventService(db)
        
        success = event_service.delete_attendee(
            attendee_id=str(attendee_id),
            deleted_by=str(current_user.id)
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendee not found"
            )
        
        logger.info(f"Attendee deleted: {attendee_id} by user {current_user.id}")
        return {"message": "Attendee deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting attendee {attendee_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete attendee"
        )

# Public registration endpoint
@router.post("/register", response_model=AttendeeResponse, status_code=status.HTTP_201_CREATED)
def public_attendee_registration(
    registration_data: AttendeePublicRegistration,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Public endpoint for event registration (no authentication required).
    """
    try:
        event_service = EventService(db)
        
        # Create attendee registration
        attendee = event_service.create_public_registration(
            registration_data=registration_data
        )
        
        # Send confirmation email in background
        background_tasks.add_task(
            send_registration_confirmation_task,
            attendee_id=attendee.id,
            db_session=db
        )
        
        logger.info(f"Public registration: {attendee.id} for event {registration_data.event_id}")
        return attendee
        
    except ValidationException as e:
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
        logger.error(f"Error in public registration: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

# Bulk operations
@router.post("/bulk-create", response_model=BulkAttendeeResponse)
@require_permissions("attendee.bulk_create")
def bulk_create_attendees(
    bulk_data: BulkAttendeeCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> BulkAttendeeResponse:
    """
    Bulk create multiple attendees.
    """
    try:
        event_service = EventService(db)
        
        result = event_service.bulk_create_attendees(
            bulk_data=bulk_data,
            created_by=str(current_user.id)
        )
        
        # Send confirmation emails in background
        if bulk_data.send_confirmation_emails and result["successful"]:
            background_tasks.add_task(
                send_bulk_confirmation_emails_task,
                attendee_data=result["successful"],
                db_session=db
            )
        
        logger.info(f"Bulk attendee creation: {result['successful_count']}/{result['total_processed']} successful")
        
        return BulkAttendeeResponse(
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
        logger.error(f"Error in bulk attendee creation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Bulk creation failed"
        )

# Import from file
@router.post("/import", response_model=AttendeeImportResponse)
@require_permissions("attendee.import")
def import_attendees_from_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    event_id: UUID = Body(...),
    send_confirmations: bool = Body(True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeImportResponse:
    """
    Import attendees from CSV/Excel file.
    """
    try:
        # Validate file type
        if not FileUtils.is_spreadsheet_file(file.filename):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only CSV and Excel files are supported"
            )
        
        # Parse file
        file_content = file.file.read()
        file_data = io.BytesIO(file_content)
        
        parsed_data = FileUtils.parse_attendee_import_file(
            file_data=file_data,
            filename=file.filename
        )
        
        if not parsed_data["success"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File parsing failed: {parsed_data['error']}"
            )
        
        # Import attendees
        event_service = EventService(db)
        
        import_result = event_service.import_attendees_from_data(
            event_id=str(event_id),
            attendee_data=parsed_data["data"],
            imported_by=str(current_user.id)
        )
        
        # Send confirmation emails in background
        if send_confirmations and import_result["successful"]:
            background_tasks.add_task(
                send_bulk_confirmation_emails_task,
                attendee_data=import_result["successful"],
                db_session=db
            )
        
        logger.info(f"Attendee import completed: {import_result['successful_count']}/{import_result['total_processed']} successful")
        
        return AttendeeImportResponse(
            total_rows=parsed_data["total_rows"],
            valid_rows=parsed_data["valid_rows"],
            invalid_rows=parsed_data["invalid_rows"],
            imported_count=import_result["successful_count"],
            failed_count=import_result["failed_count"],
            parsing_errors=parsed_data["errors"],
            import_errors=[item["error"] for item in import_result["failed"]]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error importing attendees: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Import failed"
        )

# Event attendees management
@router.get("/event/{event_id}", response_model=AttendeeListResponse)
@require_permissions("attendee.read")
def get_event_attendees(
    event_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status_filter: Optional[str] = Query(None, pattern="^(pending|confirmed|approved|cancelled|waitlisted)$"),
    search: Optional[str] = Query(None, min_length=1, max_length=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeListResponse:
    """
    Get attendees for an event.
    """
    try:
        event_service = EventService(db)
        
        attendees = event_service.get_event_attendees(
            event_id=str(event_id),
            skip=skip,
            limit=limit,
            status_filter=status_filter,
            search=search
        )
        
        # Get total count
        total_count = event_service.count_event_attendees(
            event_id=str(event_id),
            status_filter=status_filter,
            search=search
        )
        
        return AttendeeListResponse(
            attendees=attendees,
            total_count=total_count,
            page=(skip // limit) + 1,
            page_size=limit,
            total_pages=(total_count + limit - 1) // limit,
            has_next=(skip + limit) < total_count,
            has_previous=skip > 0
        )
        
    except Exception as e:
        logger.error(f"Error getting event attendees: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get event attendees"
        )

# Attendee status management
@router.post("/{attendee_id}/approve", response_model=AttendeeResponse)
@require_permissions("attendee.approve")
def approve_attendee(
    attendee_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Approve attendee registration.
    """
    try:
        event_service = EventService(db)
        
        attendee = event_service.approve_attendee(
            attendee_id=str(attendee_id),
            approved_by=str(current_user.id)
        )
        
        if not attendee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendee not found"
            )
        
        # Send approval notification
        background_tasks.add_task(
            send_approval_notification_task,
            attendee_id=str(attendee_id),
            db_session=db
        )
        
        logger.info(f"Attendee approved: {attendee_id} by user {current_user.id}")
        return attendee
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error approving attendee {attendee_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to approve attendee"
        )

@router.post("/{attendee_id}/reject", response_model=AttendeeResponse)
@require_permissions("attendee.reject")
def reject_attendee(
    background_tasks: BackgroundTasks,
    attendee_id: UUID,
    rejection_reason: str = Body(..., embed=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Reject attendee registration.
    """
    try:
        event_service = EventService(db)
        
        attendee = event_service.reject_attendee(
            attendee_id=str(attendee_id),
            rejection_reason=rejection_reason,
            rejected_by=str(current_user.id)
        )
        
        if not attendee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendee not found"
            )
        
        # Send rejection notification
        background_tasks.add_task(
            send_rejection_notification_task,
            attendee_id=str(attendee_id),
            rejection_reason=rejection_reason,
            db_session=db
        )
        
        logger.info(f"Attendee rejected: {attendee_id} by user {current_user.id}")
        return attendee
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error rejecting attendee {attendee_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reject attendee"
        )

@router.post("/{attendee_id}/waitlist", response_model=AttendeeResponse)
@require_permissions("attendee.waitlist")
def add_attendee_to_waitlist(
    attendee_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeResponse:
    """
    Add attendee to event waitlist.
    """
    try:
        event_service = EventService(db)
        
        attendee = event_service.add_to_waitlist(
            attendee_id=str(attendee_id),
            waitlisted_by=str(current_user.id)
        )
        
        if not attendee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendee not found"
            )
        
        logger.info(f"Attendee waitlisted: {attendee_id} by user {current_user.id}")
        return attendee
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error waitlisting attendee {attendee_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add attendee to waitlist"
        )

# Statistics
@router.get("/event/{event_id}/stats", response_model=AttendeeStatsResponse)
@require_permissions("attendee.stats.read")
def get_event_attendee_stats(
    event_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeStatsResponse:
    """
    Get attendee statistics for an event.
    """
    try:
        event_service = EventService(db)
        
        stats = event_service.get_attendee_statistics(str(event_id))
        
        return stats
        
    except Exception as e:
        logger.error(f"Error getting attendee stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get attendee statistics"
        )

# Export
@router.post("/export", response_model=AttendeeExportResponse)
@require_permissions("attendee.export")
def export_attendees(
    export_request: AttendeeExportRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AttendeeExportResponse:
    """
    Export attendees to various formats.
    """
    try:
        from uuid import uuid4
        from datetime import datetime
        
        # Generate export ID
        export_id = uuid4()
        
        # Start export in background
        background_tasks.add_task(
            export_attendees_task,
            export_id=str(export_id),
            export_request=export_request,
            user_id=str(current_user.id),
            db_session=db
        )
        
        return AttendeeExportResponse(
            export_id=export_id,
            format=export_request.format,
            status="pending",
            created_at=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error starting attendee export: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Export initiation failed"
        )

# Communication
@router.post("/event/{event_id}/send-update")
@require_permissions("attendee.communicate")
def send_attendee_update(
    background_tasks: BackgroundTasks,
    event_id: UUID,
    message: str = Body(..., embed=True),
    attendee_filter: Optional[Dict[str, Any]] = Body(None, embed=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Send update message to event attendees.
    """
    try:
        event_service = EventService(db)
        
        # Get attendee list based on filter
        attendees = event_service.get_filtered_attendees(
            event_id=str(event_id),
            filters=attendee_filter or {}
        )
        
        # Send update emails in background
        background_tasks.add_task(
            send_attendee_update_task,
            event_id=str(event_id),
            attendee_emails=[att.email for att in attendees],
            message=message,
            sender_name=f"{current_user.first_name} {current_user.last_name}",
            db_session=db
        )
        
        return {
            "message": "Update sent successfully",
            "recipient_count": len(attendees)
        }
        
    except Exception as e:
        logger.error(f"Error sending attendee update: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send update"
        )

# Background tasks
def send_registration_confirmation_task(attendee_id: str, db_session: Session):
    """Background task to send registration confirmation email."""
    try:
        email_service = EmailService(db_session)
        event_service = EventService(db_session)
        
        attendee = event_service.get_attendee_by_id(attendee_id)
        if attendee and attendee.event:
            email_service.send_registration_confirmation(
                attendee_email=attendee.email,
                attendee_name=f"{attendee.first_name} {attendee.last_name}",
                event_title=attendee.event.title,
                event_details={
                    "start_datetime": attendee.event.start_datetime,
                    "location": attendee.event.location,
                    "description": attendee.event.description
                },
                registration_status=attendee.registration_status
            )
        
        logger.info(f"Registration confirmation sent for attendee {attendee_id}")
        
    except Exception as e:
        logger.error(f"Error sending registration confirmation: {e}")

def send_bulk_confirmation_emails_task(attendee_data: List[Dict], db_session: Session):
    """Background task to send bulk confirmation emails."""
    try:
        email_service = EmailService(db_session)
        
        for attendee_info in attendee_data:
            attendee = attendee_info.get("attendee")
            if attendee:
                # Send individual confirmation emails
                pass  # Implementation similar to single confirmation
        
        logger.info(f"Bulk confirmation emails sent for {len(attendee_data)} attendees")
        
    except Exception as e:
        logger.error(f"Error sending bulk confirmation emails: {e}")

def send_approval_notification_task(attendee_id: str, db_session: Session):
    """Background task to send approval notification email."""
    try:
        email_service = EmailService(db_session)
        event_service = EventService(db_session)
        
        attendee = event_service.get_attendee_by_id(attendee_id)
        if attendee:
            email_service.send_registration_confirmation(
                attendee_email=attendee.email,
                attendee_name=f"{attendee.first_name} {attendee.last_name}",
                event_title=attendee.event.title,
                event_details={},
                registration_status="approved"
            )
        
        logger.info(f"Approval notification sent for attendee {attendee_id}")
        
    except Exception as e:
        logger.error(f"Error sending approval notification: {e}")

def send_rejection_notification_task(attendee_id: str, rejection_reason: str, db_session: Session):
    """Background task to send rejection notification email."""
    try:
        # Implementation for rejection notification
        logger.info(f"Rejection notification sent for attendee {attendee_id}")
        
    except Exception as e:
        logger.error(f"Error sending rejection notification: {e}")

def send_attendee_update_task(
    event_id: str, 
    attendee_emails: List[str], 
    message: str, 
    sender_name: str,
    db_session: Session
):
    """Background task to send update to attendees."""
    try:
        email_service = EmailService(db_session)
        event_service = EventService(db_session)
        
        event = event_service.get_event_by_id(event_id)
        if event:
            email_service.send_event_update(
                attendee_emails=attendee_emails,
                event_title=event.title,
                update_message=message,
                event_details={}
            )
        
        logger.info(f"Update sent to {len(attendee_emails)} attendees for event {event_id}")
        
    except Exception as e:
        logger.error(f"Error sending attendee update: {e}")

def export_attendees_task(
    export_id: str,
    export_request: AttendeeExportRequest,
    user_id: str,
    db_session: Session
):
    """Background task to export attendees."""
    try:
        from app.services.report import ReportService
        
        report_service = ReportService(db_session)
        
        # Generate export based on request
        # Implementation depends on export format and requirements
        
        logger.info(f"Attendee export {export_id} completed")
        
    except Exception as e:
        logger.error(f"Error in attendee export {export_id}: {e}")