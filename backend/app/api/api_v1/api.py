"""Main API router that aggregates all endpoint routers."""

from fastapi import APIRouter
from app.api.api_v1.endpoints import (
    auth,
    users,
    organizations, 
    events,
    attendees,
    attendance,
    tickets,
    reports,
    health,
    internal
)

# Create main API router
api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"]
)

api_router.include_router(
    users.router,
    prefix="/users",
    tags=["User Management"]
)

api_router.include_router(
    organizations.router,
    prefix="/organizations",
    tags=["Organizations"]
)

api_router.include_router(
    events.router,
    prefix="/events", 
    tags=["Events"]
)

api_router.include_router(
    attendees.router,
    prefix="/attendees",
    tags=["Attendees"]
)

api_router.include_router(
    attendance.router,
    prefix="/attendance",
    tags=["Attendance Tracking"]
)

api_router.include_router(
    tickets.router,
    prefix="/tickets",
    tags=["Tickets"]
)

api_router.include_router(
    reports.router,
    prefix="/reports",
    tags=["Reports & Analytics"]
)

api_router.include_router(
    health.router,
    prefix="/health",
    tags=["Health Checks"]
)

api_router.include_router(
    internal.router,
    prefix="/internal",
    tags=["Internal Operations"]
)