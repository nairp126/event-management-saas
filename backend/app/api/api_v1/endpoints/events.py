"""
Event management API endpoints.

This module provides REST API endpoints for event creation, management,
attendee registration, and event analytics.
"""

import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status as http_status, Path, Body, BackgroundTasks
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_permissions, PermissionChecker, CurrentUser
from app.core.exceptions import *
from app.db.session import get_db
from app.models.event import Event, EventStatus, EventType
from app.schemas.event import *
from app.schemas.user import SuccessResponse, CreatedResponse, UpdatedResponse, DeletedResponse, BulkOperationResponse
from app.services.event import EventService, AttendeeService

router = APIRouter()


@router.get("/", response_model=PaginatedEvents)
def get_events(
    current_user: CurrentUser = Depends(PermissionChecker(["events:read"])),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search by name or description"),
    status: Optional[EventStatus] = Query(None, description="Filter by status"),
    event_type: Optional[EventType] = Query(None, description="Filter by event type"),
    is_virtual: Optional[bool] = Query(None, description="Filter virtual/in-person events"),
    upcoming_only: bool = Query(False, description="Show only upcoming events"),
    my_events_only: bool = Query(False, description="Show only events created by current user")
) -> PaginatedEvents:
    """
    Get events with pagination and filtering.
    
    Requires: events:read permission
    """
    print(f"DEBUG: Entering get_events page={page} size={size}", flush=True)
    try:
        if not current_user.tenant_id:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Tenant access required"
            )
    
        try:
            tenant_uuid = uuid.UUID(current_user.tenant_id)
        except ValueError:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid tenant ID format: {current_user.tenant_id}"
            )
            
        creator_uuid = None
        if my_events_only:
            try:
                creator_uuid = uuid.UUID(current_user.id)
            except ValueError:
                raise HTTPException(
                    status_code=http_status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid user ID format: {current_user.id}"
                )
        
        event_service = EventService(db)
        events = event_service.get_events(
            tenant_id=tenant_uuid,
            page=page,
            size=size,
            search=search,
            status=status,
            event_type=event_type,
            is_virtual=is_virtual,
            upcoming_only=upcoming_only,
            created_by=creator_uuid
        )
        
        return events

    except Exception as e:
        print(f"DEBUG: Error in get_events: {str(e)}", flush=True)
        import traceback
        traceback.print_exc()
        raise e

@router.post("/", response_model=CreatedResponse)
def create_event(
    background_tasks: BackgroundTasks,
    event_create: EventCreate,
    current_user: CurrentUser = Depends(PermissionChecker(["events:create"])),
    db: Session = Depends(get_db)
) -> CreatedResponse:
    """
    Create a new event.
    
    Requires: events:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    # Check organization limits
    can_create, reason =  event_service.can_create_event(
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_create:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail=reason
        )
    
    new_event =  event_service.create_event(
        event_data=event_create.dict(),
        tenant_id=uuid.UUID(current_user.tenant_id),
        created_by=uuid.UUID(current_user.id)
    )
    
    # Schedule background tasks
    background_tasks.add_task(
        event_service.generate_event_assets,
        event_id=new_event.id
    )
    
    return CreatedResponse(
        message="Event created successfully",
        id=new_event.id
    )


@router.post("/quick", response_model=CreatedResponse)
def quick_create_event(
    quick_event: QuickEventCreate,
    current_user: CurrentUser = Depends(PermissionChecker(["events:create"])),
    db: Session = Depends(get_db)
) -> CreatedResponse:
    """
    Quick create event with minimal required fields.
    
    Requires: events:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    # Check organization limits
    can_create, reason =  event_service.can_create_event(
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_create:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail=reason
        )
    
    # Convert quick event to full event data
    event_data = {
        "name": quick_event.name,
        "start_datetime": quick_event.start_datetime,
        "end_datetime": quick_event.end_datetime,
        "is_virtual": quick_event.is_virtual,
        "venue_name": quick_event.venue_name,
        "max_attendees": quick_event.max_attendees,
        "event_type": EventType.OTHER,
        "status": EventStatus.DRAFT
    }
    
    new_event =  event_service.create_event(
        event_data=event_data,
        tenant_id=uuid.UUID(current_user.tenant_id),
        created_by=uuid.UUID(current_user.id)
    )
    
    return CreatedResponse(
        message="Event created successfully",
        id=new_event.id
    )


@router.get("/{event_id}", response_model=EventResponse)
def get_event(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["events:read"])),
    db: Session = Depends(get_db)
) -> EventResponse:
    """
    Get event by ID.
    
    Requires: events:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    event =  event_service.get_event_by_id(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not event:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )
    
    return event


@router.put("/{event_id}", response_model=EventResponse)
def update_event(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),
    event_update: EventUpdate = Body(..., description="Event update data"),
    
    current_user: CurrentUser = Depends(PermissionChecker(["events:update"])),
    db: Session = Depends(get_db)
) -> EventResponse:
    """
    Update event by ID.
    
    Requires: events:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    # Check if event exists
    existing_event =  event_service.get_event_by_id(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not existing_event:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )
    
    # Check if event can be updated
    can_update, reason =  event_service.can_update_event(event_id)
    if not can_update:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=reason
        )
    
    updated_event =  event_service.update_event(
        event_id=event_id,
        event_data=event_update.dict(exclude_unset=True),
        updated_by=uuid.UUID(current_user.id)
    )
    
    # Schedule background tasks if significant changes were made
    significant_changes = any([
        event_update.start_datetime,
        event_update.end_datetime,
        event_update.venue_name,
        event_update.is_virtual,
        event_update.status
    ])
    
    if significant_changes:
        background_tasks.add_task(
            event_service.notify_attendees_of_changes,
            event_id=event_id,
            changes=event_update.dict(exclude_unset=True)
        )
    
    return updated_event


@router.delete("/{event_id}")
def delete_event(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),

    current_user: CurrentUser = Depends(PermissionChecker(["events:delete"])),
    db: Session = Depends(get_db)
) -> DeletedResponse:
    """
    Delete event by ID.
    
    Requires: events:delete permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    # Check if event can be deleted
    can_delete, reason =  event_service.can_delete_event(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_delete:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=reason
        )
    
    # Get attendee count for notification
    attendee_count =  event_service.get_attendee_count(event_id)
    
    event_service.delete_event(
        event_id=event_id,
        deleted_by=uuid.UUID(current_user.id)
    )
    
    # Notify attendees if there were any
    if attendee_count > 0:
        background_tasks.add_task(
            event_service.notify_attendees_of_cancellation,
            event_id=event_id
        )
    
    return DeletedResponse(message="Event deleted successfully")


@router.post("/{event_id}/duplicate", response_model=CreatedResponse)
def duplicate_event(
    event_id: uuid.UUID = Path(..., description="Event ID to duplicate"),
    duplicate_data: EventDuplicate = Body(..., description="Duplication settings"),
    current_user: CurrentUser = Depends(PermissionChecker(["events:create"])),
    db: Session = Depends(get_db)
) -> CreatedResponse:
    """
    Duplicate an existing event.
    
    Requires: events:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    # Check organization limits
    can_create, reason =  event_service.can_create_event(
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_create:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail=reason
        )
    
    new_event =  event_service.duplicate_event(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        duplicate_data=duplicate_data.dict(),
        created_by=uuid.UUID(current_user.id)
    )
    
    return CreatedResponse(
        message="Event duplicated successfully",
        id=new_event.id
    )


# Event status management
@router.patch("/{event_id}/publish")
def publish_event(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),
    
    current_user: CurrentUser = Depends(PermissionChecker(["events:update"])),
    db: Session = Depends(get_db)
) -> UpdatedResponse:
    """
    Publish event (make it visible and allow registrations).
    
    Requires: events:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    can_publish, reason =  event_service.can_publish_event(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_publish:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=reason
        )
    
    event_service.publish_event(
        event_id=event_id,
        published_by=uuid.UUID(current_user.id)
    )
    
    # Generate tickets and assets
    background_tasks.add_task(
        event_service.prepare_event_for_publishing,
        event_id=event_id
    )
    
    return UpdatedResponse(message="Event published successfully")


@router.patch("/{event_id}/cancel")
def cancel_event(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),
    cancellation_reason: str = Body(..., embed=True, description="Reason for cancellation"),

    current_user: CurrentUser = Depends(PermissionChecker(["events:update"])),
    db: Session = Depends(get_db)
) -> UpdatedResponse:
    """
    Cancel an event.
    
    Requires: events:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    can_cancel, reason =  event_service.can_cancel_event(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_cancel:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=reason
        )
    
    event_service.cancel_event(
        event_id=event_id,
        reason=cancellation_reason,
        cancelled_by=uuid.UUID(current_user.id)
    )
    
    # Notify all attendees
    background_tasks.add_task(
        event_service.notify_attendees_of_cancellation,
        event_id=event_id,
        reason=cancellation_reason
    )
    
    return UpdatedResponse(message="Event cancelled successfully")


@router.patch("/{event_id}/activate")
def activate_event(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["events:update"])),
    db: Session = Depends(get_db)
) -> UpdatedResponse:
    """
    Activate event (start check-in process).
    
    Requires: events:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    can_activate, reason =  event_service.can_activate_event(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not can_activate:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=reason
        )
    
    event_service.activate_event(
        event_id=event_id,
        activated_by=uuid.UUID(current_user.id)
    )
    
    return UpdatedResponse(message="Event activated successfully")


# Event analytics and statistics
@router.get("/{event_id}/stats", response_model=EventStats)
def get_event_stats(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["events:read"])),
    db: Session = Depends(get_db)
) -> EventStats:
    """
    Get detailed statistics for an event.
    
    Requires: events:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    # Verify event exists and belongs to organization
    event =  event_service.get_event_by_id(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not event:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Event not found"
        )
    
    stats =  event_service.get_event_statistics(event_id)
    return stats


@router.get("/{event_id}/analytics/registrations")
def get_registration_analytics(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["events:read"])),
    db: Session = Depends(get_db),
    days: int = Query(30, ge=1, le=365, description="Number of days for analytics")
) -> Dict[str, Any]:
    """
    Get registration analytics for an event.
    
    Requires: events:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    analytics =  event_service.get_registration_analytics(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        days=days
    )
    
    return analytics


@router.get("/{event_id}/analytics/attendance")
def get_attendance_analytics(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["events:read"])),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get attendance analytics for an event.
    
    Requires: events:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    analytics =  event_service.get_attendance_analytics(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    return analytics


# Event attendees endpoints
@router.get("/{event_id}/attendees", response_model=PaginatedAttendees)
def get_event_attendees(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["attendees:read"])),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search by name or email"),
    registration_status: Optional[RegistrationStatus] = Query(None, description="Filter by registration status"),
    attendance_status: Optional[AttendanceStatus] = Query(None, description="Filter by attendance status"),
    checked_in_only: bool = Query(False, description="Show only checked-in attendees")
) -> PaginatedAttendees:
    """
    Get attendees for an event.
    
    Requires: attendees:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    attendee_service = AttendeeService(db)
    attendees =  attendee_service.get_event_attendees(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        page=page,
        size=size,
        search=search,
        registration_status=registration_status,
        attendance_status=attendance_status,
        checked_in_only=checked_in_only
    )
    
    return attendees


@router.post("/{event_id}/register", response_model=RegistrationResponse)
def register_for_event(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),
    registration_data: EventRegistration = Body(..., description="Registration data"),
    
    db: Session = Depends(get_db)
) -> RegistrationResponse:
    """
    Register for an event (public endpoint).
    """
    attendee_service = AttendeeService(db)
    
    # Check if registration is allowed
    can_register, reason =  attendee_service.can_register_for_event(event_id)
    
    if not can_register:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=reason
        )
    
    registration_result =  attendee_service.register_attendee(
        event_id=event_id,
        registration_data=registration_data.dict()
    )
    
    # Send confirmation email
    if registration_result["attendee"]:
        background_tasks.add_task(
            attendee_service.send_registration_confirmation,
            attendee_id=registration_result["attendee"].id
        )
    
    return RegistrationResponse(**registration_result)


@router.post("/{event_id}/attendees", response_model=CreatedResponse)
def add_attendee(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),
    attendee_create: AttendeeCreate = Body(..., description="Attendee data"),
    
    current_user: CurrentUser = Depends(PermissionChecker(["attendees:create"])),
    db: Session = Depends(get_db)
) -> CreatedResponse:
    """
    Add attendee to event (admin function).
    
    Requires: attendees:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    attendee_service = AttendeeService(db)
    
    new_attendee =  attendee_service.add_attendee(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        attendee_data=attendee_create.dict(),
        added_by=uuid.UUID(current_user.id)
    )
    
    # Send welcome email
    background_tasks.add_task(
        attendee_service.send_attendee_welcome,
        attendee_id=new_attendee.id
    )
    
    return CreatedResponse(
        message="Attendee added successfully",
        id=new_attendee.id
    )


@router.post("/{event_id}/attendees/import", response_model=BulkOperationResponse)
def import_attendees(
    background_tasks: BackgroundTasks,
    event_id: uuid.UUID = Path(..., description="Event ID"),
    bulk_import: BulkAttendeeImport = Body(..., description="Bulk import data"),
    
    current_user: CurrentUser = Depends(PermissionChecker(["attendees:create"])),
    db: Session = Depends(get_db)
) -> BulkOperationResponse:
    """
    Bulk import attendees to event.
    
    Requires: attendees:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    attendee_service = AttendeeService(db)
    
    results =  attendee_service.bulk_import_attendees(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        attendees_data=bulk_import.attendees,
        send_emails=bulk_import.send_confirmation_emails,
        auto_approve=bulk_import.auto_approve,
        imported_by=uuid.UUID(current_user.id)
    )
    
    # Schedule background email sending
    if bulk_import.send_confirmation_emails and results["success_count"] > 0:
        background_tasks.add_task(
            attendee_service.send_bulk_confirmation_emails,
            attendee_ids=results["processed_ids"]
        )
    
    return BulkOperationResponse(**results)


# Check-in/Check-out endpoints
@router.post("/{event_id}/attendees/{attendee_id}/check-in")
def check_in_attendee(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    attendee_id: uuid.UUID = Path(..., description="Attendee ID"),
    check_in_data: AttendeeCheckIn = Body(..., description="Check-in data"),
    current_user: CurrentUser = Depends(PermissionChecker(["tickets:scan"])),
    db: Session = Depends(get_db)
) -> SuccessResponse:
    """
    Check in an attendee.
    
    Requires: tickets:scan permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    attendee_service = AttendeeService(db)
    
    success =  attendee_service.check_in_attendee(
        attendee_id=attendee_id,
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        check_in_data=check_in_data.dict(),
        checked_in_by=uuid.UUID(current_user.id)
    )
    
    if not success:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Check-in failed"
        )
    
    return SuccessResponse(message="Attendee checked in successfully")


@router.post("/{event_id}/attendees/{attendee_id}/check-out")
def check_out_attendee(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    attendee_id: uuid.UUID = Path(..., description="Attendee ID"),
    check_out_data: AttendeeCheckOut = Body(..., description="Check-out data"),
    current_user: CurrentUser = Depends(PermissionChecker(["tickets:scan"])),
    db: Session = Depends(get_db)
) -> SuccessResponse:
    """
    Check out an attendee.
    
    Requires: tickets:scan permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    attendee_service = AttendeeService(db)
    
    success =  attendee_service.check_out_attendee(
        attendee_id=attendee_id,
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        check_out_data=check_out_data.dict(),
        checked_out_by=uuid.UUID(current_user.id)
    )
    
    if not success:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Check-out failed"
        )
    
    return SuccessResponse(message="Attendee checked out successfully")


@router.post("/{event_id}/check-in/bulk", response_model=BulkOperationResponse)
def bulk_check_in(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    bulk_check_in: BulkCheckIn = Body(..., description="Bulk check-in data"),
    current_user: CurrentUser = Depends(PermissionChecker(["tickets:scan"])),
    db: Session = Depends(get_db)
) -> BulkOperationResponse:
    """
    Bulk check-in attendees.
    
    Requires: tickets:scan permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    attendee_service = AttendeeService(db)
    
    results =  attendee_service.bulk_check_in_attendees(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        attendee_ids=bulk_check_in.attendee_ids,
        check_in_method=bulk_check_in.check_in_method,
        location=bulk_check_in.location,
        checked_in_by=uuid.UUID(current_user.id)
    )
    
    return BulkOperationResponse(**results)


# Export and reporting
@router.get("/{event_id}/export/attendees")
def export_attendees(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["attendees:read"])),
    db: Session = Depends(get_db),
    format: str = Query("csv", description="Export format (csv, xlsx)"),
    include_custom_fields: bool = Query(True, description="Include custom fields"),
    status_filter: Optional[RegistrationStatus] = Query(None, description="Filter by status")
) -> Dict[str, str]:
    """
    Export event attendees.
    
    Requires: attendees:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    if format not in ["csv", "xlsx"]:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid format. Supported formats: csv, xlsx"
        )
    
    attendee_service = AttendeeService(db)
    
    export_result =  attendee_service.export_attendees(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        format=format,
        include_custom_fields=include_custom_fields,
        status_filter=status_filter,
        exported_by=uuid.UUID(current_user.id)
    )
    
    return {
        "download_url": export_result["download_url"],
        "expires_at": export_result["expires_at"],
        "file_size": export_result["file_size"],
        "record_count": export_result["record_count"]
    }


@router.get("/{event_id}/reports/summary")
def get_event_summary_report(
    event_id: uuid.UUID = Path(..., description="Event ID"),
    current_user: CurrentUser = Depends(PermissionChecker(["view:reports"])),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get comprehensive event summary report.
    
    Requires: view:reports permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    event_service = EventService(db)
    
    report =  event_service.generate_summary_report(
        event_id=event_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    return report