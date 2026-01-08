"""Pydantic schemas for Event Management SaaS API."""

from .user import (
    UserCreate, UserResponse, UserUpdate, UserLogin,
    OrganizationCreate, OrganizationResponse, OrganizationUpdate,
    OrganizationUserCreate, OrganizationUserResponse, OrganizationUserUpdate,
    TokenResponse, RefreshTokenRequest,
    UserInvitationRequest, UserInvitationResponse,
    BulkUserInviteRequest, BulkUserInviteResponse,
    OrganizationStatsResponse
)



from .event import (
    EventCreate, EventResponse, EventUpdate,
    AttendeeCreate, AttendeeResponse, AttendeeUpdate, AttendeePublicRegistration,
    BulkAttendeeCreateRequest, BulkAttendeeResponse,
    AttendeeImportRequest, AttendeeImportResponse,
    AttendeeFilterRequest, AttendeeListResponse,
    AttendeeExportRequest, AttendeeExportResponse,
    AttendeeStatsResponse,
    ReportGenerationRequest, ReportGenerationResponse,
    AnalyticsRequest, AnalyticsResponse,
    DashboardStatsResponse,InvitationCreate,
)

from .ticket import (
    TicketCreate, TicketResponse, TicketUpdate,
    TicketTemplateCreate, TicketTemplateResponse, TicketTemplateUpdate,
    BulkTicketGenerateRequest, BulkTicketGenerateResponse,
    TicketValidationRequest, TicketValidationResponse,
    QRCodeGenerationRequest, QRCodeGenerationResponse,
    TicketStatsResponse,
    TicketDeliveryRequest, TicketDeliveryResponse,
    TicketFilterRequest, TicketListResponse,
    TicketExportRequest, TicketExportResponse
)

from .attendance import (
    AttendanceRecordCreate, AttendanceRecordResponse, AttendanceRecordUpdate,
    BulkCheckInRequest, BulkCheckInResponse,
    CheckOutRequest, BulkCheckOutRequest,
    AttendanceStatsResponse, AttendanceBreakdownResponse,
    RealTimeAttendanceResponse,
    TicketValidationRequest as AttendanceTicketValidationRequest,
    TicketValidationResponse as AttendanceTicketValidationResponse,
    AttendanceReportRequest, AttendanceReportResponse,
    AttendanceFilterRequest, AttendanceListResponse,
    AttendanceAnalyticsRequest, AttendanceAnalyticsResponse,
    AttendanceUpdateNotification,
)

# Export all schemas
__all__ = [
    # User schemas
    "UserCreate", "UserResponse", "UserUpdate", "UserLogin",
    "OrganizationCreate", "OrganizationResponse", "OrganizationUpdate",
    "OrganizationUserCreate", "OrganizationUserResponse", "OrganizationUserUpdate",
    "TokenResponse", "RefreshTokenRequest",
    "UserInvitationRequest", "UserInvitationResponse",
    "BulkUserInviteRequest", "BulkUserInviteResponse",
    "OrganizationStatsResponse",
    
    # Event schemas
    "EventCreate", "EventResponse", "EventUpdate",
    "AttendeeCreate", "AttendeeResponse", "AttendeeUpdate", "AttendeePublicRegistration",
    "BulkAttendeeCreateRequest", "BulkAttendeeResponse",
    "AttendeeImportRequest", "AttendeeImportResponse",
    "AttendeeFilterRequest", "AttendeeListResponse",
    "AttendeeExportRequest", "AttendeeExportResponse",
    "AttendeeStatsResponse",
    "ReportGenerationRequest", "ReportGenerationResponse",
    "AnalyticsRequest", "AnalyticsResponse",
    "DashboardStatsResponse",InvitationCreate,
    
    # Ticket schemas
    "TicketCreate", "TicketResponse", "TicketUpdate",
    "TicketTemplateCreate", "TicketTemplateResponse", "TicketTemplateUpdate",
    "BulkTicketGenerateRequest", "BulkTicketGenerateResponse",
    "TicketValidationRequest", "TicketValidationResponse",
    "QRCodeGenerationRequest", "QRCodeGenerationResponse",
    "TicketStatsResponse",
    "TicketDeliveryRequest", "TicketDeliveryResponse",
    "TicketFilterRequest", "TicketListResponse",
    "TicketExportRequest", "TicketExportResponse",
    
    # Attendance schemas
    "AttendanceRecordCreate", "AttendanceRecordResponse", "AttendanceRecordUpdate",
    "BulkCheckInRequest", "BulkCheckInResponse",
    "CheckOutRequest", "BulkCheckOutRequest",
    "AttendanceStatsResponse", "AttendanceBreakdownResponse",
    "RealTimeAttendanceResponse",
    "AttendanceTicketValidationRequest", "AttendanceTicketValidationResponse",
    "AttendanceReportRequest", "AttendanceReportResponse",
    "AttendanceFilterRequest", "AttendanceListResponse",
    "AttendanceAnalyticsRequest", "AttendanceAnalyticsResponse",
    "AttendanceUpdateNotification",
]