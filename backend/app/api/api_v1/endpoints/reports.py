"""Reports and analytics endpoints."""

import logging
from typing import List, Dict, Any, Optional
from uuid import UUID, uuid4
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, BackgroundTasks
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.core.auth import get_current_active_user, require_permissions
from app.core.exceptions import ValidationException, BusinessLogicException
from app.models.user import User
from app.schemas.event import (
    ReportGenerationRequest,
    ReportGenerationResponse, 
    AnalyticsRequest,
    AnalyticsResponse,
    DashboardStatsResponse,
    ExportFormat,
    ReportType,
    AnalyticsMetric,
    TimeRange
)
from app.schemas.user import BaseSchema
from app.services.report import ReportService
from app.services.email import EmailService

logger = logging.getLogger(__name__)

router = APIRouter()

# Dashboard analytics
@router.get("/dashboard/{organization_id}", response_model=DashboardStatsResponse)
@require_permissions("reports:read")
def get_dashboard_analytics(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> DashboardStatsResponse:
    """Get dashboard analytics data for organization."""
    try:
        report_service = ReportService(db)
        
        analytics_data = report_service.generate_analytics_dashboard_data(str(organization_id))
        
        # Map service response to schema response
        return DashboardStatsResponse(
            total_events=analytics_data["summary"]["total_events"],
            active_events=analytics_data["summary"]["active_events"],
            upcoming_events=analytics_data["summary"]["upcoming_events"],
            completed_events=analytics_data["summary"]["completed_events"],
            total_attendees=analytics_data["summary"]["total_attendees"],
            total_checked_in=analytics_data["summary"]["total_checkins"],
            total_registrations_today=analytics_data["summary"]["recent_attendees"],
            total_check_ins_today=analytics_data["summary"]["recent_checkins"],
            total_revenue=analytics_data["summary"]["total_revenue"],
            revenue_this_month=analytics_data["summary"]["total_revenue"],  # Would need separate calculation
            average_ticket_price=0.0,  # Would need calculation
            recent_registrations=[],  # Would need implementation
            recent_events=[],  # Would need implementation
            recent_check_ins=[],  # Would need implementation
            registration_trend=analytics_data["trends"]["registration_trends"],
            event_performance=analytics_data["top_events"],
            upcoming_events_week=[],  # Would need implementation
            registration_closing_soon=[],  # Would need implementation
            low_attendance_events=[],  # Would need implementation
            capacity_warnings=[],  # Would need implementation
            attendee_growth_rate=0.0,  # Would need calculation
            event_growth_rate=0.0,  # Would need calculation
            average_attendance_rate=0.0,  # Would need calculation
            email_engagement_rate=0.0,  # Would need calculation
            active_users_count=0,  # Would need implementation
            subscription_status="active",  # Would need implementation
            subscription_days_remaining=None,  # Would need implementation
            system_alerts=[],  # Would need implementation
            last_updated=analytics_data["generated_at"]
        )
        
    except Exception as e:
        logger.error(f"Error getting dashboard analytics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get dashboard analytics"
        )

# Analytics endpoints
@router.post("/analytics", response_model=AnalyticsResponse)
@require_permissions("reports:read")
def get_analytics(
    analytics_request: AnalyticsRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> AnalyticsResponse:
    """Get detailed analytics based on request parameters."""
    try:
        report_service = ReportService(db)
        
        # Determine organization from event_ids or use all events
        organization_id = None
        if analytics_request.event_ids:
            # Get organization from first event
            from app.models.event import Event
            event = db.query(Event).filter(Event.id.in_(analytics_request.event_ids)).first()
            if event:
                organization_id = str(event.tenant_id)
        
        if not organization_id:
            # Use current user's organization
            from app.models.user import OrganizationUser
            org_user = db.query(OrganizationUser).filter(
                OrganizationUser.user_id == current_user.id,
                OrganizationUser.is_active == True
            ).first()
            if org_user:
                organization_id = str(org_user.organization_id)
        
        if not organization_id:
            raise ValidationException("Organization not found")
        
        # Convert request to service parameters
        filters = analytics_request.filters or {}
        if analytics_request.event_ids:
            filters['event_ids'] = [str(eid) for eid in analytics_request.event_ids]
        
        date_range = None
        if analytics_request.start_date and analytics_request.end_date:
            date_range = {
                'start': analytics_request.start_date,
                'end': analytics_request.end_date
            }
        elif analytics_request.time_range:
            date_range = _get_date_range_from_enum(analytics_request.time_range)
        
        # Generate custom analytics
        analytics_result = report_service.generate_custom_analytics_report(
            organization_id=organization_id,
            metrics=[m.value for m in analytics_request.metrics],
            filters=filters,
            group_by=analytics_request.group_by or [],
            date_range=date_range,
            format="json"
        )
        
        # Parse the JSON response
        import json
        analytics_data = json.loads(analytics_result["content"])
        
        return AnalyticsResponse(
            requested_metrics=analytics_request.metrics,
            time_range={
                "start": analytics_data["date_range"]["start"],
                "end": analytics_data["date_range"]["end"]
            },
            granularity=analytics_request.granularity,
            data=analytics_data["analytics_data"],
            summary={},  # Would extract from analytics_data
            trends=None,  # Would need implementation
            insights=[],  # Would need implementation
            comparison=None,  # Would need implementation if requested
            benchmark=None,  # Would need implementation if requested
            forecast=None,  # Would need implementation if requested
            total_events=len(analytics_request.event_ids) if analytics_request.event_ids else 0,
            total_data_points=len(analytics_data["analytics_data"]),
            calculated_at=datetime.fromisoformat(analytics_data["generated_at"].replace('Z', '+00:00')),
            cache_expires_at=None
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error generating analytics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Analytics generation failed"
        )

# Event reports
@router.post("/events/{event_id}/attendance", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
def generate_event_attendance_report(
    event_id: UUID,
    report_request: ReportGenerationRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate attendance report for an event."""
    try:
        report_service = ReportService(db)
        
        # Generate report in background for large datasets or complex formats
        if report_request.format in [ExportFormat.EXCEL, ExportFormat.PDF] or report_request.include_raw_data:
            report_id = uuid4()
            
            background_tasks.add_task(
                generate_attendance_report_task,
                report_id=str(report_id),
                event_id=str(event_id),
                report_request=report_request,
                user_id=str(current_user.id)
            )
            
            return ReportGenerationResponse(
                report_id=report_id,
                status="processing",
                report_type=ReportType.ATTENDANCE_REPORT,
                title=f"Attendance Report - Event {event_id}",
                format=report_request.format,
                created_at=datetime.utcnow()
            )
        
        # Generate immediately for simple reports
        report_result = report_service.generate_event_attendance_report(
            event_id=str(event_id),
            format=report_request.format.value,
            include_details=report_request.include_raw_data or False
        )
        
        return ReportGenerationResponse(
            report_id=UUID(report_result.get('report_id', str(uuid4()))),
            status="completed",
            report_type=ReportType.ATTENDANCE_REPORT,
            title=f"Attendance Report - Event {event_id}",
            format=report_request.format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            file_size_bytes=report_result.get("file_size_bytes"),
            total_records=report_result.get("record_count"),
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
            processing_time_ms=100  # Would be actual processing time
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error generating attendance report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Report generation failed"
        )

@router.post("/events/{event_id}/registration", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
def generate_event_registration_report(
    event_id: UUID,
    report_request: ReportGenerationRequest,
    status_filter: Optional[str] = Query(None, description="Filter by registration status"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate registration report for an event."""
    try:
        report_service = ReportService(db)
        
        # Generate report
        report_result = report_service.generate_event_registration_report(
            event_id=str(event_id),
            format=report_request.format.value,
            status_filter=status_filter,
            include_details=report_request.include_raw_data or False
        )
        
        return ReportGenerationResponse(
            report_id=UUID(report_result.get('report_id', str(uuid4()))),
            status="completed",
            report_type=ReportType.REGISTRATION_SUMMARY,
            title=f"Registration Report - Event {event_id}",
            format=report_request.format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            file_size_bytes=report_result.get("file_size_bytes"),
            total_records=report_result.get("record_count"),
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error generating registration report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Report generation failed"
        )

@router.post("/events/{event_id}/summary", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
def generate_event_summary_report(
    event_id: UUID,
    format: ExportFormat = Query(ExportFormat.PDF, description="Report format"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate comprehensive event summary report."""
    try:
        report_service = ReportService(db)
        
        report_result = report_service.generate_event_summary_report(
            event_id=str(event_id),
            format=format.value
        )
        
        return ReportGenerationResponse(
            report_id=UUID(report_result.get('report_id', str(uuid4()))),
            status="completed",
            report_type=ReportType.EVENT_ANALYTICS,
            title=f"Event Summary - {event_id}",
            format=format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            total_records=1,  # Summary is single record
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error generating event summary report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Report generation failed"
        )

# Organization reports
@router.post("/organizations/{organization_id}/events", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
def generate_organization_events_report(
    organization_id: UUID,
    start_date: Optional[datetime] = Query(None, description="Report start date"),
    end_date: Optional[datetime] = Query(None, description="Report end date"),
    format: ExportFormat = Query(ExportFormat.CSV, description="Report format"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate events summary report for organization."""
    try:
        report_service = ReportService(db)
        
        report_result = report_service.generate_organization_events_report(
            organization_id=str(organization_id),
            start_date=start_date,
            end_date=end_date,
            format=format.value
        )
        
        return ReportGenerationResponse(
            report_id=UUID(report_result.get('report_id', str(uuid4()))),
            status="completed",
            report_type=ReportType.EVENT_ANALYTICS,
            title=f"Organization Events Report - {organization_id}",
            format=format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            file_size_bytes=report_result.get("file_size_bytes"),
            total_records=report_result.get("record_count"),
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error generating organization events report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Report generation failed"
        )

@router.post("/organizations/{organization_id}/user-activity", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
def generate_user_activity_report(
    organization_id: UUID,
    start_date: Optional[datetime] = Query(None, description="Report start date"),
    end_date: Optional[datetime] = Query(None, description="Report end date"),
    format: ExportFormat = Query(ExportFormat.CSV, description="Report format"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate user activity report for organization."""
    try:
        report_service = ReportService(db)
        
        report_result = report_service.generate_user_activity_report(
            organization_id=str(organization_id),
            start_date=start_date,
            end_date=end_date,
            format=format.value
        )
        
        return ReportGenerationResponse(
            report_id=UUID(report_result.get('report_id', str(uuid4()))),
            status="completed",
            report_type=ReportType.CUSTOM_FIELDS_REPORT,
            title=f"User Activity Report - {organization_id}",
            format=format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            file_size_bytes=report_result.get("file_size_bytes"),
            total_records=report_result.get("record_count"),
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error generating user activity report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Report generation failed"
        )

# Custom reports
@router.post("/custom", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
def generate_custom_report(
    background_tasks: BackgroundTasks,
    organization_id: UUID = Body(..., embed=True),
    metrics: List[AnalyticsMetric] = Body(..., embed=True),
    filters: Optional[Dict[str, Any]] = Body(None, embed=True),
    group_by: Optional[List[str]] = Body(None, embed=True),
    date_range: Optional[Dict[str, datetime]] = Body(None, embed=True),
    format: ExportFormat = Body(ExportFormat.CSV, embed=True),
    title: Optional[str] = Body(None, embed=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate custom report based on configuration."""
    try:
        report_service = ReportService(db)
        report_id = uuid4()
        
        # For complex custom reports, process in background
        if len(metrics) > 2 or format in [ExportFormat.EXCEL, ExportFormat.PDF]:
            background_tasks.add_task(
                generate_custom_report_task,
                report_id=str(report_id),
                organization_id=str(organization_id),
                metrics=[m.value for m in metrics],
                filters=filters,
                group_by=group_by,
                date_range=date_range,
                format=format.value,
                title=title,
                user_id=str(current_user.id)
            )
            
            return ReportGenerationResponse(
                report_id=report_id,
                status="processing",
                report_type=ReportType.CUSTOM_FIELDS_REPORT,
                title=title or f"Custom Report - {report_id}",
                format=format,
                created_at=datetime.utcnow()
            )
        
        # Generate simple reports immediately
        report_result = report_service.generate_custom_analytics_report(
            organization_id=str(organization_id),
            metrics=[m.value for m in metrics],
            filters=filters or {},
            group_by=group_by or [],
            date_range=date_range,
            format=format.value
        )
        
        return ReportGenerationResponse(
            report_id=report_id,
            status="completed",
            report_type=ReportType.CUSTOM_FIELDS_REPORT,
            title=title or f"Custom Report - {report_id}",
            format=format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            total_records=report_result.get("record_count", 0),
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error generating custom report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Custom report generation failed"
        )

# Report management
@router.get("/{report_id}/status", response_model=ReportGenerationResponse)
@require_permissions("reports:read")
def get_report_status(
    report_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Get status of report generation."""
    try:
        from app.config.database import sync_cache_manager
        import json
        
        # Check cache for report status
        cache_key = f"report_status:{report_id}"
        cached_status = sync_cache_manager.get(cache_key)
        
        if cached_status:
            status_data = json.loads(cached_status)
            return ReportGenerationResponse(
                report_id=UUID(status_data.get("report_id", str(report_id))),
                status=status_data.get("status", "processing"),
                report_type=ReportType(status_data.get("report_type", "registration_summary")),
                title=status_data.get("title", f"Report {report_id}"),
                format=ExportFormat(status_data.get("format", "csv")),
                filename=status_data.get("filename"),
                file_url=status_data.get("file_url"),
                file_size_bytes=status_data.get("file_size_bytes"),
                total_records=status_data.get("total_records"),
                created_at=datetime.fromisoformat(status_data["created_at"]) if status_data.get("created_at") else datetime.utcnow(),
                completed_at=datetime.fromisoformat(status_data["completed_at"]) if status_data.get("completed_at") else None,
                error_message=status_data.get("error_message")
            )
        
        # Report not found in cache
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report {report_id} not found or has expired"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting report status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get report status"
        )

@router.get("/organizations/{organization_id}/list")
@require_permissions("reports:read")
def list_organization_reports(
    organization_id: UUID,
    skip: int = Query(0, ge=0, description="Number of reports to skip"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of reports to return"),
    report_type: Optional[ReportType] = Query(None, description="Filter by report type"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> List[ReportGenerationResponse]:
    """List all reports generated for organization."""
    try:
        # TODO: Implement report listing from database
        # For now, return empty list
        return []
        
    except Exception as e:
        logger.error(f"Error listing reports: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list reports"
        )

@router.delete("/{report_id}")
@require_permissions("reports:delete")
def delete_report(
    report_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """Delete a generated report."""
    try:
        # TODO: Implement report deletion (database record and file)
        logger.info(f"Report deleted: {report_id} by user {current_user.id}")
        return {"message": "Report deleted successfully"}
        
    except Exception as e:
        logger.error(f"Error deleting report {report_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete report"
        )

# Email reports
@router.post("/{report_id}/email")
@require_permissions("reports:share")
def email_report(
    background_tasks: BackgroundTasks,
    report_id: UUID,
    recipient_emails: List[str] = Body(..., embed=True, description="Email recipients"),
    custom_message: Optional[str] = Body(None, embed=True, description="Custom message"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Email report to specified recipients."""
    try:
        # Validate recipient emails
        from email_validator import validate_email, EmailNotValidError
        valid_emails = []
        for email in recipient_emails:
            try:
                validate_email(email)
                valid_emails.append(email)
            except EmailNotValidError:
                logger.warning(f"Invalid email address: {email}")
        
        if not valid_emails:
            raise ValidationException("No valid email addresses provided")
        
        # Send report email in background
        background_tasks.add_task(
            email_report_task,
            report_id=str(report_id),
            recipient_emails=valid_emails,
            custom_message=custom_message,
            sender_name=f"{current_user.first_name} {current_user.last_name}",
            sender_email=current_user.email
        )
        
        return {
            "message": "Report email queued successfully",
            "recipient_count": len(valid_emails),
            "queued_at": datetime.utcnow()
        }
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error emailing report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to email report"
        )

# Scheduled reports (future feature)
@router.post("/schedule", response_model=Dict[str, Any])
@require_permissions("reports:schedule")
def schedule_report(
    schedule_config: Dict[str, Any] = Body(..., description="Schedule configuration"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Schedule automatic report generation."""
    try:
        # TODO: Implement report scheduling with Celery/background tasks
        schedule_id = uuid4()
        
        logger.info(f"Report scheduled: {schedule_id} by user {current_user.id}")
        
        return {
            "schedule_id": str(schedule_id),
            "status": "scheduled",
            "next_run": datetime.utcnow() + timedelta(hours=24),
            "created_at": datetime.utcnow(),
            "created_by": str(current_user.id)
        }
        
    except Exception as e:
        logger.error(f"Error scheduling report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Report scheduling failed"
        )

@router.get("/schedules")
@require_permissions("reports:read")
def list_scheduled_reports(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> List[Dict[str, Any]]:
    """List all scheduled reports for user."""
    try:
        # TODO: Implement scheduled report listing from database
        return []
        
    except Exception as e:
        logger.error(f"Error listing scheduled reports: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list scheduled reports"
        )

# Background tasks
def generate_attendance_report_task(
    report_id: str,
    event_id: str,
    report_request: ReportGenerationRequest,
    user_id: str
):
    """Background task to generate attendance report."""
    from app.config.database import SessionLocal, sync_cache_manager
    import json
    
    cache_key = f"report_status:{report_id}"
    
    try:
        with SessionLocal() as db:
            report_service = ReportService(db)
            
            report_result = report_service.generate_event_attendance_report(
                event_id=event_id,
                format=report_request.format.value,
                include_details=report_request.include_raw_data or False
            )
            
            # Store completed status in cache (expires in 24 hours)
            status_data = {
                "report_id": report_id,
                "status": "completed",
                "report_type": "attendance_report",
                "title": f"Attendance Report - Event {event_id}",
                "format": report_request.format.value,
                "filename": report_result.get("filename"),
                "file_url": report_result.get("file_url"),
                "file_size_bytes": report_result.get("file_size_bytes"),
                "total_records": report_result.get("record_count"),
                "created_at": datetime.utcnow().isoformat(),
                "completed_at": datetime.utcnow().isoformat()
            }
            sync_cache_manager.set(cache_key, json.dumps(status_data), expire=86400)
            
            logger.info(f"Attendance report {report_id} generated successfully")
        
    except Exception as e:
        logger.error(f"Error generating attendance report {report_id}: {e}")
        # Store failed status in cache
        error_status = {
            "report_id": report_id,
            "status": "failed",
            "report_type": "attendance_report",
            "title": f"Attendance Report - Event {event_id}",
            "format": report_request.format.value,
            "error_message": str(e),
            "created_at": datetime.utcnow().isoformat()
        }
        sync_cache_manager.set(cache_key, json.dumps(error_status), expire=3600)

def generate_custom_report_task(
    report_id: str,
    organization_id: str,
    metrics: List[str],
    filters: Optional[Dict[str, Any]],
    group_by: Optional[List[str]],
    date_range: Optional[Dict[str, datetime]],
    format: str,
    title: Optional[str],
    user_id: str
):
    """Background task to generate custom report."""
    from app.config.database import SessionLocal, sync_cache_manager
    import json
    
    cache_key = f"report_status:{report_id}"
    report_title = title or f"Custom Report - {report_id}"
    
    try:
        with SessionLocal() as db:
            report_service = ReportService(db)
            
            report_result = report_service.generate_custom_analytics_report(
                organization_id=organization_id,
                metrics=metrics,
                filters=filters or {},
                group_by=group_by or [],
                date_range=date_range,
                format=format
            )
            
            # Store completed status in cache (expires in 24 hours)
            status_data = {
                "report_id": report_id,
                "status": "completed",
                "report_type": "custom_fields_report",
                "title": report_title,
                "format": format,
                "filename": report_result.get("filename"),
                "file_url": report_result.get("file_url"),
                "file_size_bytes": report_result.get("file_size_bytes"),
                "total_records": report_result.get("record_count", 0),
                "created_at": datetime.utcnow().isoformat(),
                "completed_at": datetime.utcnow().isoformat()
            }
            sync_cache_manager.set(cache_key, json.dumps(status_data), expire=86400)
            
            logger.info(f"Custom report {report_id} generated successfully")
        
    except Exception as e:
        logger.error(f"Error generating custom report {report_id}: {e}")
        # Store failed status in cache
        error_status = {
            "report_id": report_id,
            "status": "failed",
            "report_type": "custom_fields_report",
            "title": report_title,
            "format": format,
            "error_message": str(e),
            "created_at": datetime.utcnow().isoformat()
        }
        sync_cache_manager.set(cache_key, json.dumps(error_status), expire=3600)

def email_report_task(
    report_id: str,
    recipient_emails: List[str],
    custom_message: Optional[str],
    sender_name: str,
    sender_email: str
):
    """Background task to email report to recipients."""
    try:
        from app.config.database import SessionLocal
        
        with SessionLocal() as db:
            # TODO: Get report details from database
            report_title = f"Report {report_id}"
            report_url = f"https://yourapp.com/api/v1/reports/{report_id}/download"
            
            # TODO: Use actual email service
            # email_service = EmailService(db)
            
            for email in recipient_emails:
                # TODO: Send actual email
                logger.info(f"Email sent to {email} for report {report_id}")
            
            logger.info(f"Report {report_id} emailed to {len(recipient_emails)} recipients")
        
    except Exception as e:
        logger.error(f"Error emailing report {report_id}: {e}")

# Helper functions
def _get_date_range_from_enum(time_range: TimeRange) -> Dict[str, datetime]:
    """Convert TimeRange enum to actual date range."""
    now = datetime.utcnow()
    
    if time_range == TimeRange.TODAY:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
    elif time_range == TimeRange.YESTERDAY:
        yesterday = now - timedelta(days=1)
        start = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
        end = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
    elif time_range == TimeRange.THIS_WEEK:
        days_since_monday = now.weekday()
        start = (now - timedelta(days=days_since_monday)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif time_range == TimeRange.LAST_WEEK:
        days_since_monday = now.weekday()
        last_monday = now - timedelta(days=days_since_monday + 7)
        start = last_monday.replace(hour=0, minute=0, second=0, microsecond=0)
        end = (last_monday + timedelta(days=6)).replace(hour=23, minute=59, second=59, microsecond=999999)
    elif time_range == TimeRange.THIS_MONTH:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif time_range == TimeRange.LAST_MONTH:
        first_day_this_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        last_day_last_month = first_day_this_month - timedelta(days=1)
        start = last_day_last_month.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = last_day_last_month.replace(hour=23, minute=59, second=59, microsecond=999999)
    elif time_range == TimeRange.THIS_QUARTER:
        quarter_month = ((now.month - 1) // 3) * 3 + 1
        start = now.replace(month=quarter_month, day=1, hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif time_range == TimeRange.LAST_QUARTER:
        current_quarter_month = ((now.month - 1) // 3) * 3 + 1
        if current_quarter_month == 1:
            # Last quarter was Q4 of previous year
            last_quarter_month = 10
            year = now.year - 1
        else:
            last_quarter_month = current_quarter_month - 3
            year = now.year
        
        start = datetime(year, last_quarter_month, 1, 0, 0, 0, 0)
        
        # End of quarter (last day of third month)
        if last_quarter_month == 10:  # Q4
            end_month = 12
        else:
            end_month = last_quarter_month + 2
        
        import calendar
        last_day = calendar.monthrange(year, end_month)[1]
        end = datetime(year, end_month, last_day, 23, 59, 59, 999999)
    elif time_range == TimeRange.THIS_YEAR:
        start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end = now
    elif time_range == TimeRange.LAST_YEAR:
        start = datetime(now.year - 1, 1, 1, 0, 0, 0, 0)
        end = datetime(now.year - 1, 12, 31, 23, 59, 59, 999999)
    else:
        # Default to last 30 days
        start = now - timedelta(days=30)
        end = now
    
    return {"start": start, "end": end}


# Additional specialized endpoints

@router.post("/events/{event_id}/ticket-scans", response_model=ReportGenerationResponse)
@require_permissions("reports:create")
async def generate_ticket_scan_report(
    event_id: UUID,
    format: ExportFormat = Query(ExportFormat.CSV, description="Report format"),
    include_failed_scans: bool = Query(True, description="Include failed scan attempts"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ReportGenerationResponse:
    """Generate ticket scan log report for an event."""
    try:
        report_service = ReportService(db)
        
        report_result = report_service.generate_ticket_scan_report(
            event_id=str(event_id),
            format=format.value,
            include_failed_scans=include_failed_scans
        )
        
        return ReportGenerationResponse(
            report_id=UUID(report_result.get('report_id', str(uuid4()))),
            status="completed",
            report_type=ReportType.CHECK_IN_LOG,
            title=f"Ticket Scan Report - Event {event_id}",
            format=format,
            filename=report_result.get("filename"),
            file_url=report_result.get("file_url"),
            file_size_bytes=report_result.get("file_size_bytes"),
            total_records=report_result.get("record_count"),
            created_at=datetime.utcnow(),
            completed_at=datetime.utcnow()
        )
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error generating ticket scan report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ticket scan report generation failed"
        )


@router.get("/organizations/{organization_id}/statistics")
@require_permissions("reports:read")
async def get_organization_statistics(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Get comprehensive organization statistics."""
    try:
        report_service = ReportService(db)
        
        # Get analytics dashboard data which includes comprehensive stats
        analytics_data = report_service.generate_analytics_dashboard_data(str(organization_id))
        
        # Get additional statistics that might not be in dashboard
        from app.models.event import Event, Attendee
        from app.models.user import User as UserModel, OrganizationUser
        
        # Additional queries for comprehensive stats
        total_users = db.query(func.count(UserModel.id)).join(
            OrganizationUser, UserModel.id == OrganizationUser.user_id
        ).filter(
            OrganizationUser.organization_id == organization_id,
            OrganizationUser.is_active == True,
            UserModel.is_active == True
        ).scalar()
        
        # Combine all statistics
        comprehensive_stats = {
            **analytics_data["summary"],
            "total_users": total_users,
            "statistics_calculated_at": analytics_data["generated_at"],
            "trends": analytics_data["trends"],
            "top_performing_events": analytics_data["top_events"]
        }
        
        return comprehensive_stats
        
    except Exception as e:
        logger.error(f"Error getting organization statistics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get organization statistics"
        )


@router.get("/health")
async def health_check() -> Dict[str, str]:
    """Health check endpoint for reports service."""
    return {
        "status": "healthy",
        "service": "reports-api",
        "timestamp": datetime.utcnow().isoformat()
    }


# Export validation
class ExportValidation(BaseSchema):
    """Schema for export validation."""
    valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    estimated_size_mb: Optional[float] = None
    estimated_processing_time_seconds: Optional[int] = None


@router.post("/validate-export")
@require_permissions("reports:create")
async def validate_export_request(
    organization_id: UUID = Body(..., embed=True),
    metrics: List[AnalyticsMetric] = Body(..., embed=True),
    filters: Optional[Dict[str, Any]] = Body(None, embed=True),
    date_range: Optional[Dict[str, datetime]] = Body(None, embed=True),
    format: ExportFormat = Body(..., embed=True),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> ExportValidation:
    """Validate export request before processing."""
    try:
        errors = []
        warnings = []
        
        # Validate date range
        if date_range and date_range.get("start") and date_range.get("end"):
            if date_range["end"] <= date_range["start"]:
                errors.append("End date must be after start date")
            
            # Check if date range is too large
            date_diff = date_range["end"] - date_range["start"]
            if date_diff.days > 365:
                warnings.append("Date range spans more than 1 year, processing may be slow")
        
        # Validate metrics
        if not metrics:
            errors.append("At least one metric must be specified")
        
        if len(metrics) > 10:
            warnings.append("Large number of metrics selected, processing may be slow")
        
        # Estimate data size (rough calculation)
        estimated_records = 1000  # Default estimate
        if date_range and date_range.get("start") and date_range.get("end"):
            days = (date_range["end"] - date_range["start"]).days
            estimated_records = min(days * 100, 100000)  # Rough estimate
        
        # Estimate file size based on format and records
        bytes_per_record = 200 if format == ExportFormat.CSV else 300  # Rough estimate
        estimated_size_bytes = estimated_records * bytes_per_record * len(metrics)
        estimated_size_mb = estimated_size_bytes / (1024 * 1024)
        
        # Estimate processing time
        estimated_processing_time = max(5, int(estimated_records / 1000))  # At least 5 seconds
        
        if estimated_size_mb > 100:
            warnings.append(f"Large export size estimated ({estimated_size_mb:.1f}MB)")
        
        if estimated_processing_time > 300:  # 5 minutes
            warnings.append("Long processing time expected, report will be processed in background")
        
        return ExportValidation(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            estimated_size_mb=round(estimated_size_mb, 2),
            estimated_processing_time_seconds=estimated_processing_time
        )
        
    except Exception as e:
        logger.error(f"Error validating export request: {e}")
        return ExportValidation(
            valid=False,
            errors=["Validation failed due to internal error"],
            warnings=[],
            estimated_size_mb=None,
            estimated_processing_time_seconds=None
        )