# app module
"""
Event Management SaaS Application Package

A comprehensive SaaS platform for event management with QR code attendance tracking.
"""

__version__ = "1.0.0"
__author__ = "Event Management SaaS Team"
__email__ = "team@eventmanagement.com"
__description__ = "Multi-tenant Event Management SaaS with QR Code Attendance Tracking"

# Application metadata
APP_NAME = "Event Management SaaS"
APP_VERSION = __version__
API_VERSION = "v1"

# Feature flags
FEATURES = {
    "QR_CODE_TICKETS": True,
    "REAL_TIME_ATTENDANCE": True,
    "EMAIL_NOTIFICATIONS": True,
    "FILE_UPLOADS": True,
    "ANALYTICS_REPORTS": True,
    "MULTI_TENANT": True,
    "AWS_INTEGRATION": True,
    "BACKGROUND_JOBS": True
}