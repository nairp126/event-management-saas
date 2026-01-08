"""
Custom exception classes for the Event Management SaaS application.

This module defines application-specific exceptions with proper error codes,
messages, and context for better error handling and debugging.
"""

from typing import Any, Dict, List, Optional, Union


class BaseCustomException(Exception):
    """Base class for all custom exceptions."""
    
    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        status_code: int = 500
    ):
        self.message = message
        self.error_code = error_code or self.__class__.__name__.lower()
        self.context = context or {}
        self.status_code = status_code
        super().__init__(self.message)


class CustomHTTPException(BaseCustomException):
    """Custom HTTP exception with structured error information."""
    
    def __init__(
        self,
        status_code: int,
        detail: str,
        error_type: Optional[str] = None,
        error_code: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ):
        self.status_code = status_code
        self.detail = detail
        self.error_type = error_type or "http_error"
        super().__init__(
            message=detail,
            error_code=error_code,
            context=context,
            status_code=status_code
        )


# Authentication and Authorization Exceptions
class AuthenticationException(BaseCustomException):
    """Raised when authentication fails."""
    
    def __init__(self, message: str = "Authentication failed", **kwargs):
        super().__init__(message, status_code=401, **kwargs)


class AuthorizationException(BaseCustomException):
    """Raised when authorization fails."""
    
    def __init__(self, message: str = "Authorization failed", **kwargs):
        super().__init__(message, status_code=403, **kwargs)


class TokenExpiredException(AuthenticationException):
    """Raised when JWT token has expired."""
    
    def __init__(self, message: str = "Token has expired", **kwargs):
        super().__init__(message, error_code="token_expired", **kwargs)


class InvalidTokenException(AuthenticationException):
    """Raised when JWT token is invalid."""
    
    def __init__(self, message: str = "Invalid token", **kwargs):
        super().__init__(message, error_code="invalid_token", **kwargs)


class InsufficientPermissionsException(AuthorizationException):
    """Raised when user lacks required permissions."""
    
    def __init__(self, required_permissions: List[str], **kwargs):
        message = f"Insufficient permissions. Required: {required_permissions}"
        super().__init__(
            message, 
            error_code="insufficient_permissions",
            context={"required_permissions": required_permissions},
            **kwargs
        )


# Multi-tenancy Exceptions
class TenantException(BaseCustomException):
    """Base exception for tenant-related errors."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(message, status_code=400, **kwargs)


class TenantNotFoundException(TenantException):
    """Raised when tenant is not found."""
    
    def __init__(self, tenant_id: str, **kwargs):
        message = f"Tenant not found: {tenant_id}"
        super().__init__(
            message,
            error_code="tenant_not_found",
            context={"tenant_id": tenant_id},
            **kwargs
        )


class TenantAccessDeniedException(TenantException):
    """Raised when user doesn't have access to tenant."""
    
    def __init__(self, tenant_id: str, user_id: str, **kwargs):
        message = f"Access denied to tenant {tenant_id} for user {user_id}"
        super().__init__(
            message,
            error_code="tenant_access_denied",
            context={"tenant_id": tenant_id, "user_id": user_id},
            status_code=403,
            **kwargs
        )


class TenantLimitExceededException(TenantException):
    """Raised when tenant exceeds usage limits."""
    
    def __init__(self, limit_type: str, current: int, maximum: int, **kwargs):
        message = f"Tenant limit exceeded for {limit_type}: {current}/{maximum}"
        super().__init__(
            message,
            error_code="tenant_limit_exceeded",
            context={
                "limit_type": limit_type,
                "current_usage": current,
                "maximum_allowed": maximum
            },
            **kwargs
        )


# Validation Exceptions
class ValidationException(BaseCustomException):
    """Raised when data validation fails."""
    
    def __init__(
        self,
        message: str = "Validation failed",
        errors: Optional[List[Dict[str, Any]]] = None,
        **kwargs
    ):
        self.errors = errors or []
        super().__init__(
            message,
            error_code="validation_error",
            context={"validation_errors": self.errors},
            status_code=422,
            **kwargs
        )


class RequiredFieldException(ValidationException):
    """Raised when required field is missing."""
    
    def __init__(self, field_name: str, **kwargs):
        message = f"Required field missing: {field_name}"
        errors = [{"field": field_name, "message": "This field is required"}]
        super().__init__(message, errors=errors, **kwargs)


class InvalidFieldValueException(ValidationException):
    """Raised when field has invalid value."""
    
    def __init__(self, field_name: str, value: Any, expected: str, **kwargs):
        message = f"Invalid value for field {field_name}: {value}. Expected: {expected}"
        errors = [{
            "field": field_name,
            "value": str(value),
            "message": f"Expected: {expected}"
        }]
        super().__init__(message, errors=errors, **kwargs)


class DuplicateValueException(ValidationException):
    """Raised when duplicate value is found where uniqueness is required."""
    
    def __init__(self, field_name: str, value: Any, **kwargs):
        message = f"Duplicate value for field {field_name}: {value}"
        errors = [{
            "field": field_name,
            "value": str(value),
            "message": "This value already exists"
        }]
        super().__init__(message, errors=errors, **kwargs)


# Business Logic Exceptions
class BusinessLogicException(BaseCustomException):
    """Base exception for business logic errors."""
    
    def __init__(self, message: str, **kwargs):
        super().__init__(message, status_code=400, **kwargs)


class NotFoundException(BusinessLogicException):
    """Generic exception raised when a resource is not found."""
    
    def __init__(self, message: str = "Resource not found", resource_type: str = None, resource_id: str = None, **kwargs):
        context = {}
        if resource_type:
            context["resource_type"] = resource_type
        if resource_id:
            context["resource_id"] = resource_id
        super().__init__(
            message,
            error_code="not_found",
            context=context,
            status_code=404,
            **kwargs
        )


class EventNotFoundException(BusinessLogicException):
    """Raised when event is not found."""
    
    def __init__(self, event_id: Union[str, int], **kwargs):
        message = f"Event not found: {event_id}"
        super().__init__(
            message,
            error_code="event_not_found",
            context={"event_id": str(event_id)},
            status_code=404,
            **kwargs
        )


class EventClosedException(BusinessLogicException):
    """Raised when trying to modify a closed event."""
    
    def __init__(self, event_id: Union[str, int], **kwargs):
        message = f"Event is closed and cannot be modified: {event_id}"
        super().__init__(
            message,
            error_code="event_closed",
            context={"event_id": str(event_id)},
            **kwargs
        )


class AttendeeNotFoundException(BusinessLogicException):
    """Raised when attendee is not found."""
    
    def __init__(self, attendee_id: Union[str, int], **kwargs):
        message = f"Attendee not found: {attendee_id}"
        super().__init__(
            message,
            error_code="attendee_not_found",
            context={"attendee_id": str(attendee_id)},
            status_code=404,
            **kwargs
        )


class AttendeeAlreadyRegisteredException(BusinessLogicException):
    """Raised when attendee is already registered for an event."""
    
    def __init__(self, email: str, event_id: Union[str, int], **kwargs):
        message = f"Attendee {email} is already registered for event {event_id}"
        super().__init__(
            message,
            error_code="attendee_already_registered",
            context={"email": email, "event_id": str(event_id)},
            **kwargs
        )


class EventCapacityExceededException(BusinessLogicException):
    """Raised when event capacity is exceeded."""
    
    def __init__(self, event_id: Union[str, int], capacity: int, **kwargs):
        message = f"Event {event_id} has reached maximum capacity of {capacity}"
        super().__init__(
            message,
            error_code="event_capacity_exceeded",
            context={"event_id": str(event_id), "capacity": capacity},
            **kwargs
        )


class TicketNotFoundException(BusinessLogicException):
    """Raised when ticket is not found."""
    
    def __init__(self, ticket_id: str, **kwargs):
        message = f"Ticket not found: {ticket_id}"
        super().__init__(
            message,
            error_code="ticket_not_found",
            context={"ticket_id": ticket_id},
            status_code=404,
            **kwargs
        )


class TicketAlreadyUsedException(BusinessLogicException):
    """Raised when ticket has already been used."""
    
    def __init__(self, ticket_id: str, **kwargs):
        message = f"Ticket has already been used: {ticket_id}"
        super().__init__(
            message,
            error_code="ticket_already_used",
            context={"ticket_id": ticket_id},
            **kwargs
        )


class TicketExpiredException(BusinessLogicException):
    """Raised when ticket has expired."""
    
    def __init__(self, ticket_id: str, expired_at: str, **kwargs):
        message = f"Ticket has expired: {ticket_id} (expired at {expired_at})"
        super().__init__(
            message,
            error_code="ticket_expired",
            context={"ticket_id": ticket_id, "expired_at": expired_at},
            **kwargs
        )


# External Service Exceptions
class ExternalServiceException(BaseCustomException):
    """Base exception for external service errors."""
    
    def __init__(self, service_name: str, message: str, **kwargs):
        self.service_name = service_name
        full_message = f"{service_name} error: {message}"
        super().__init__(
            full_message,
            context={"service": service_name},
            status_code=502,
            **kwargs
        )


class AWSServiceException(ExternalServiceException):
    """Raised when AWS service call fails."""
    
    def __init__(self, service: str, operation: str, error: str, **kwargs):
        message = f"{operation} failed: {error}"
        super().__init__(
            service_name=f"AWS {service}",
            message=message,
            error_code="aws_service_error",
            context={"aws_service": service, "operation": operation, "error": error},
            **kwargs
        )


class S3Exception(AWSServiceException):
    """Raised when S3 operation fails."""
    
    def __init__(self, operation: str, bucket: str, key: str, error: str, **kwargs):
        super().__init__(
            service="S3",
            operation=operation,
            error=error,
            context={"bucket": bucket, "key": key},
            **kwargs
        )


class SQSException(AWSServiceException):
    """Raised when SQS operation fails."""
    
    def __init__(self, operation: str, queue_url: str, error: str, **kwargs):
        super().__init__(
            service="SQS",
            operation=operation,
            error=error,
            context={"queue_url": queue_url},
            **kwargs
        )


class SESException(AWSServiceException):
    """Raised when SES operation fails."""
    
    def __init__(self, operation: str, recipient: str, error: str, **kwargs):
        super().__init__(
            service="SES",
            operation=operation,
            error=error,
            context={"recipient": recipient},
            **kwargs
        )


class DatabaseException(ExternalServiceException):
    """Raised when database operation fails."""
    
    def __init__(self, operation: str, error: str, **kwargs):
        super().__init__(
            service_name="Database",
            message=f"{operation}: {error}",
            error_code="database_error",
            context={"operation": operation},
            **kwargs
        )


class RedisException(ExternalServiceException):
    """Raised when Redis operation fails."""
    
    def __init__(self, operation: str, error: str, **kwargs):
        super().__init__(
            service_name="Redis",
            message=f"{operation}: {error}",
            error_code="redis_error",
            context={"operation": operation},
            **kwargs
        )


# File and Upload Exceptions
class FileException(BaseCustomException):
    """Base exception for file-related errors."""
    
    def __init__(self, message: str, filename: Optional[str] = None, **kwargs):
        self.filename = filename
        context = kwargs.get("context", {})
        if filename:
            context["filename"] = filename
        super().__init__(message, context=context, status_code=400, **kwargs)


class FileTooLargeException(FileException):
    """Raised when uploaded file is too large."""
    
    def __init__(self, filename: str, size: int, max_size: int, **kwargs):
        message = f"File too large: {filename} ({size} bytes). Maximum size: {max_size} bytes"
        super().__init__(
            message,
            filename=filename,
            error_code="file_too_large",
            context={"file_size": size, "max_size": max_size},
            **kwargs
        )


class InvalidFileTypeException(FileException):
    """Raised when file type is not allowed."""
    
    def __init__(self, filename: str, file_type: str, allowed_types: List[str], **kwargs):
        message = f"Invalid file type: {filename} ({file_type}). Allowed types: {allowed_types}"
        super().__init__(
            message,
            filename=filename,
            error_code="invalid_file_type",
            context={"file_type": file_type, "allowed_types": allowed_types},
            **kwargs
        )


class FileProcessingException(FileException):
    """Raised when file processing fails."""
    
    def __init__(self, filename: str, operation: str, error: str, **kwargs):
        message = f"Failed to {operation} file {filename}: {error}"
        super().__init__(
            message,
            filename=filename,
            error_code="file_processing_error",
            context={"operation": operation, "error": error},
            **kwargs
        )


# Rate Limiting Exceptions
class RateLimitException(BaseCustomException):
    """Raised when rate limit is exceeded."""
    
    def __init__(self, retry_after: int, limit: int, **kwargs):
        message = f"Rate limit exceeded. Try again in {retry_after} seconds"
        super().__init__(
            message,
            error_code="rate_limit_exceeded",
            context={"retry_after": retry_after, "limit": limit},
            status_code=429,
            **kwargs
        )


# Configuration Exceptions
class ConfigurationException(BaseCustomException):
    """Raised when configuration is invalid or missing."""
    
    def __init__(self, config_key: str, message: str = None, **kwargs):
        default_message = f"Invalid or missing configuration: {config_key}"
        full_message = message or default_message
        super().__init__(
            full_message,
            error_code="configuration_error",
            context={"config_key": config_key},
            status_code=500,
            **kwargs
        )


# Utility functions for exception handling
def create_validation_error(field: str, message: str, value: Any = None) -> Dict[str, Any]:
    """
    Create a validation error dictionary.
    
    Args:
        field: Field name
        message: Error message
        value: Invalid value
        
    Returns:
        Dict[str, Any]: Validation error dictionary
    """
    error = {"field": field, "message": message}
    if value is not None:
        error["value"] = str(value)
    return error


def aggregate_validation_errors(errors: List[Dict[str, Any]]) -> ValidationException:
    """
    Create a ValidationException from multiple validation errors.
    
    Args:
        errors: List of validation error dictionaries
        
    Returns:
        ValidationException: Exception with aggregated errors
    """
    fields = [error.get("field", "unknown") for error in errors]
    message = f"Validation failed for fields: {', '.join(fields)}"
    return ValidationException(message, errors=errors)


def handle_database_error(error: Exception, operation: str) -> DatabaseException:
    """
    Convert database error to DatabaseException.
    
    Args:
        error: Original database error
        operation: Database operation that failed
        
    Returns:
        DatabaseException: Wrapped database exception
    """
    error_message = str(error)
    
    # Handle specific database errors
    if "duplicate key" in error_message.lower():
        return DatabaseException(operation, "Duplicate key constraint violation")
    elif "foreign key" in error_message.lower():
        return DatabaseException(operation, "Foreign key constraint violation")
    elif "not null" in error_message.lower():
        return DatabaseException(operation, "Not null constraint violation")
    else:
        return DatabaseException(operation, error_message)