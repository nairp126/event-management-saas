"""
User management API endpoints.

This module provides REST API endpoints for user management, profile operations,
and organization membership management.
"""

import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Body
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Body
from sqlalchemy.orm import Session
import logging

from app.core.auth import get_current_user, get_current_admin_user, require_permissions, CurrentUser, auth_manager
from app.core.exceptions import *
from app.db.session import get_db
from app.models.user import User, OrganizationUser, UserRole
from app.models.organization import Organization
from app.schemas.user import *
from app.services.user import UserService
from app.services.organization import OrganizationService
from app.schemas.organization import OrganizationUserBulkInvite
from app.schemas.organization import OrganizationUserBulkInvite

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Users"])


@router.get("/me", response_model=UserProfile)
def get_current_user_profile(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> UserProfile:
    """
    Get current user's profile with organization memberships.
    """
    user_service = UserService(db)
    user = user_service.get_user_by_id(uuid.UUID(current_user.id))
    
    if not user:
        # JIT Provisioning: Create user if they exist in Cognito but not in DB
        try:
            # Extract basic info from token
            user_id = uuid.UUID(current_user.id)
            email = current_user.email
            given_name = current_user.first_name
            family_name = current_user.last_name
            phone_number = current_user.phone_number
            email_verified = current_user.email_verified

            # If attributes missing (common with Access Tokens), fetch from Cognito
            if not email or not given_name or not family_name:
                try:
                    cognito_user = auth_manager.get_user_info_from_cognito(current_user.id)
                    attrs = {a['Name']: a['Value'] for a in cognito_user.get('UserAttributes', [])}
                    
                    if not email: email = attrs.get('email')
                    if not given_name: given_name = attrs.get('given_name')
                    if not family_name: family_name = attrs.get('family_name')
                    if not phone_number: phone_number = attrs.get('phone_number')
                    if attrs.get('email_verified') == 'true': email_verified = True
                except Exception as e:
                    # Log warning but continue with best effort
                    print(f"Failed to fetch user info from Cognito: {e}")

            # Safe defaults to satisfy DB constraints
            if not email:
                # Should ideally fail here, but let's try to proceed if we have a token
                # This might fail later with IntegrityError if email is unique/required
                pass 
                
            if not given_name: 
                given_name = email.split('@')[0] if email else "User"
            if not family_name: 
                family_name = "User"

            user_data = {
                "id": user_id,  # Sync DB ID with Cognito Sub
                "cognito_user_id": current_user.id,
                "email": email,
                "email_verified": email_verified,
                "first_name": given_name,
                "last_name": family_name,
                "phone_number": phone_number,
                "is_active": True
            }
            # Remove None values
            user_data = {k: v for k, v in user_data.items() if v is not None}
            
            # Check if user exists (possibly inactive/soft-deleted)
            existing_user = user_service.get_user_by_email(email, include_inactive=True)
            if existing_user:
                if not existing_user.is_active:
                    # Reactivate user
                    logger.info(f"Reactivating soft-deleted user {email}")
                    user = user_service.update_user(existing_user.id, {
                        "is_active": True,
                        "first_name": given_name,
                        "last_name": family_name,
                        "phone_number": phone_number,
                        "email_verified": email_verified
                    })
                    return user
                else:
                    # User exists and is active, but get_by_id failed. 
                    # This implies ID mismatch or race condition.
                    logger.warning(f"User {email} found by email but fetch by ID {user_id} failed.")
                    return user_service.get_user_profile(existing_user)
            
            user = user_service.create_user(user_data)
            return user

        except Exception as e:
            logger.error(f"JIT provisioning failed: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"JIT provisioning failed: {str(e)}"
            )
    
    return user_service.get_user_profile(user)


@router.put("/me", response_model=UserResponse)
def update_current_user_profile(
    user_update: UserUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> UserResponse:
    """
    Update current user's profile.
    """
    user_service = UserService(db)
    user = user_service.get_user_by_id(uuid.UUID(current_user.id))
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    updated_user = user_service.update_user(user.id, user_update.dict(exclude_unset=True))
    return updated_user


@router.delete("/me")
def deactivate_current_user(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> SuccessResponse:
    """
    Deactivate current user's account.
    """
    user_service = UserService(db)
    user_service.deactivate_user(uuid.UUID(current_user.id))
    
    return SuccessResponse(message="Account deactivated successfully")


@router.get("/me/organizations", response_model=List[OrganizationMembershipResponse])
def get_user_organizations(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> List[OrganizationMembershipResponse]:
    """
    Get current user's organization memberships.
    """
    user_service = UserService(db)
    memberships = user_service.get_user_organizations(uuid.UUID(current_user.id))
    return memberships


@router.get("/me/activity", response_model=Dict[str, Any])
def get_user_activity(
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
    days: int = Query(30, ge=1, le=365, description="Number of days to look back")
) -> Dict[str, Any]:
    """
    Get current user's activity summary.
    """
    user_service = UserService(db)
    activity = user_service.get_user_activity(uuid.UUID(current_user.id), days)
    return activity


# Organization-specific user endpoints
@router.get("/", response_model=PaginatedUsers)
def get_organization_users(
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search by name or email"),
    role: Optional[UserRole] = Query(None, description="Filter by role"),
    status: Optional[str] = Query(None, description="Filter by status")
) -> PaginatedUsers:
    """
    Get users in current organization with pagination and filtering.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    organization_service = OrganizationService(db)
    users = organization_service.get_organization_users(
        tenant_id=uuid.UUID(current_user.tenant_id),
        page=page,
        size=size,
        search=search,
        role=role,
        status=status
    )
    
    return users


@router.post("/", response_model=CreatedResponse)
def create_user(
    user_create: UserCreate,
    current_user: CurrentUser = Depends(require_permissions(["users:create"])),
    db: Session = Depends(get_db)
) -> CreatedResponse:
    """
    Create a new user in the organization.
    
    Requires: users:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    user_service = UserService(db)
    new_user = user_service.create_user(
        user_data=user_create.dict(),
        tenant_id=uuid.UUID(current_user.tenant_id),
        created_by=uuid.UUID(current_user.id)
    )
    
    return CreatedResponse(
        message="User created successfully",
        id=new_user.id
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: uuid.UUID = Path(..., description="User ID"),
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db)
) -> UserResponse:
    """
    Get user by ID.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    user_service = UserService(db)
    user = user_service.get_organization_user(
        user_id=user_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return user


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: uuid.UUID = Path(..., description="User ID"),
    user_update: UserUpdate = Body(..., description="User update data"),
    current_user: CurrentUser = Depends(require_permissions(["users:update"])),
    db: Session = Depends(get_db)
) -> UserResponse:
    """
    Update user by ID.
    
    Requires: users:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    # Check if user exists in organization
    user_service = UserService(db)
    existing_user = user_service.get_organization_user(
        user_id=user_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    if not existing_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    updated_user = user_service.update_user(
        user_id=user_id,
        user_data=user_update.dict(exclude_unset=True),
        updated_by=uuid.UUID(current_user.id)
    )
    
    return updated_user


@router.delete("/{user_id}")
def delete_user(
    user_id: uuid.UUID = Path(..., description="User ID"),
    current_user: CurrentUser = Depends(require_permissions(["users:delete"])),
    db: Session = Depends(get_db)
) -> DeletedResponse:
    """
    Delete (deactivate) user by ID.
    
    Requires: users:delete permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    # Prevent users from deleting themselves
    if str(user_id) == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    user_service = UserService(db)
    user_service.delete_organization_user(
        user_id=user_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        deleted_by=uuid.UUID(current_user.id)
    )
    
    return DeletedResponse(message="User deleted successfully")


# User role and permission management
@router.put("/{user_id}/role", response_model=UpdatedResponse)
def update_user_role(
    user_id: uuid.UUID = Path(..., description="User ID"),
    role_update: OrganizationUserUpdate = Body(..., description="Role update data"),
    current_user: CurrentUser = Depends(require_permissions(["users:update"])),
    db: Session = Depends(get_db)
) -> UpdatedResponse:
    """
    Update user's role in the organization.
    
    Requires: users:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    # Prevent users from changing their own role
    if str(user_id) == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot change your own role"
        )
    
    # Prevent non-owners from creating owners
    if role_update.role == UserRole.OWNER and current_user.user_role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owners can assign owner role"
        )
    
    organization_service = OrganizationService(db)
    organization_service.update_user_role(
        user_id=user_id,
        tenant_id=uuid.UUID(current_user.tenant_id),
        role=role_update.role,
        permissions=role_update.permissions,
        updated_by=uuid.UUID(current_user.id)
    )
    
    return UpdatedResponse(message="User role updated successfully")


@router.get("/{user_id}/permissions", response_model=Dict[str, Any])
def get_user_permissions(
    user_id: uuid.UUID = Path(..., description="User ID"),
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get user's permissions in the organization.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    user_service = UserService(db)
    permissions = user_service.get_user_permissions(
        user_id=user_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    return {
        "user_id": str(user_id),
        "role": permissions.get("role"),
        "permissions": permissions.get("permissions", []),
        "computed_permissions": permissions.get("computed_permissions", [])
    }


# User invitations
@router.post("/invite", response_model=CreatedResponse)
def invite_user(
    invitation: OrganizationUserBulkInvite,
    current_user: CurrentUser = Depends(require_permissions(["users:create"])),
    db: Session = Depends(get_db)
) -> CreatedResponse:
    """
    Invite a user to join the organization.
    
    Requires: users:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    # Prevent non-owners from inviting owners
    if invitation.role == UserRole.OWNER and current_user.user_role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only owners can invite other owners"
        )
    
    organization_service = OrganizationService(db)
    invitation_response = organization_service.invite_user(
        email=invitation.email,
        role=invitation.role,
        tenant_id=uuid.UUID(current_user.tenant_id),
        invited_by=uuid.UUID(current_user.id),
        custom_message=invitation.message
    )
    
    return CreatedResponse(
        message="User invitation sent successfully",
        id=invitation_response["invitation_id"]
    )


@router.post("/invite/bulk", response_model=BulkOperationResponse)
def bulk_invite_users(
    bulk_invite: OrganizationUserBulkInvite,
    current_user: CurrentUser = Depends(require_permissions(["users:create"])),
    db: Session = Depends(get_db)
) -> BulkOperationResponse:
    """
    Invite multiple users to join the organization.
    
    Requires: users:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    organization_service = OrganizationService(db)
    results = organization_service.bulk_invite_users(
        invitations=bulk_invite.invitations,
        tenant_id=uuid.UUID(current_user.tenant_id),
        invited_by=uuid.UUID(current_user.id),
        send_emails=bulk_invite.send_emails
    )
    
    return BulkOperationResponse(**results)


@router.get("/invitations", response_model=List[UserInvitationResponse])
def get_pending_invitations(
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db)
) -> List[UserInvitationResponse]:
    """
    Get pending invitations for the organization.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    organization_service = OrganizationService(db)
    invitations = organization_service.get_pending_invitations(
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    return invitations


@router.delete("/invitations/{invitation_id}")
def cancel_invitation(
    invitation_id: uuid.UUID = Path(..., description="Invitation ID"),
    current_user: CurrentUser = Depends(require_permissions(["users:delete"])),
    db: Session = Depends(get_db)
) -> DeletedResponse:
    """
    Cancel a pending invitation.
    
    Requires: users:delete permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    organization_service = OrganizationService(db)
    organization_service.cancel_invitation(
        invitation_id=invitation_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    return DeletedResponse(message="Invitation cancelled successfully")


@router.post("/invitations/{invitation_id}/resend")
def resend_invitation(
    invitation_id: uuid.UUID = Path(..., description="Invitation ID"),
    current_user: CurrentUser = Depends(require_permissions(["users:create"])),
    db: Session = Depends(get_db)
) -> SuccessResponse:
    """
    Resend an invitation email.
    
    Requires: users:create permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    organization_service = OrganizationService(db)
    organization_service.resend_invitation(
        invitation_id=invitation_id,
        tenant_id=uuid.UUID(current_user.tenant_id)
    )
    
    return SuccessResponse(message="Invitation resent successfully")


# Bulk operations
@router.patch("/bulk", response_model=BulkOperationResponse)
def bulk_update_users(
    bulk_update: BulkUserUpdate,
    current_user: CurrentUser = Depends(require_permissions(["users:update"])),
    db: Session = Depends(get_db)
) -> BulkOperationResponse:
    """
    Bulk update multiple users.
    
    Requires: users:update permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    # Prevent users from updating themselves in bulk operations
    current_user_id = uuid.UUID(current_user.id)
    if current_user_id in bulk_update.user_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot include your own account in bulk operations"
        )
    
    organization_service = OrganizationService(db)
    results = organization_service.bulk_update_users(
        user_ids=bulk_update.user_ids,
        tenant_id=uuid.UUID(current_user.tenant_id),
        role=bulk_update.role,
        permissions=bulk_update.permissions,
        updated_by=current_user_id
    )
    
    return BulkOperationResponse(**results)


@router.delete("/bulk")
def bulk_delete_users(
    user_ids: List[uuid.UUID] = Body(..., max_items=100, description="User IDs to delete (max 100)"),
    current_user: CurrentUser = Depends(require_permissions(["users:delete"])),
    db: Session = Depends(get_db)
) -> BulkOperationResponse:
    """
    Bulk delete multiple users.
    
    Requires: users:delete permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    # Prevent users from deleting themselves
    current_user_id = uuid.UUID(current_user.id)
    if current_user_id in user_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    organization_service = OrganizationService(db)
    results = organization_service.bulk_delete_users(
        user_ids=user_ids,
        tenant_id=uuid.UUID(current_user.tenant_id),
        deleted_by=current_user_id
    )
    
    return BulkOperationResponse(**results)


# User analytics and reporting
@router.get("/analytics/summary", response_model=Dict[str, Any])
def get_users_analytics_summary(
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db),
    days: int = Query(30, ge=1, le=365, description="Number of days for analytics")
) -> Dict[str, Any]:
    """
    Get user analytics summary for the organization.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    user_service = UserService(db)
    analytics = user_service.get_organization_user_analytics(
        tenant_id=uuid.UUID(current_user.tenant_id),
        days=days
    )
    
    return analytics


@router.get("/activity", response_model=List[UserActivity])
def get_users_activity(
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db),
    days: int = Query(7, ge=1, le=30, description="Number of days to look back"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of users to return")
) -> List[UserActivity]:
    """
    Get recent user activity in the organization.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    user_service = UserService(db)
    activity = user_service.get_recent_user_activity(
        tenant_id=uuid.UUID(current_user.tenant_id),
        days=days,
        limit=limit
    )
    
    return activity


# Export functionality
@router.get("/export", response_model=Dict[str, str])
def export_users(
    current_user: CurrentUser = Depends(require_permissions(["users:read"])),
    db: Session = Depends(get_db),
    format: str = Query("csv", description="Export format (csv, xlsx)"),
    include_inactive: bool = Query(False, description="Include inactive users")
) -> Dict[str, str]:
    """
    Export users data.
    
    Requires: users:read permission
    """
    if not current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant access required"
        )
    
    if format not in ["csv", "xlsx"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid format. Supported formats: csv, xlsx"
        )
    
    user_service = UserService(db)
    export_result = user_service.export_users(
        tenant_id=uuid.UUID(current_user.tenant_id),
        format=format,
        include_inactive=include_inactive,
        exported_by=uuid.UUID(current_user.id)
    )
    
    return {
        "download_url": export_result["download_url"],
        "expires_at": export_result["expires_at"],
        "file_size": export_result["file_size"],
        "record_count": export_result["record_count"]
    }