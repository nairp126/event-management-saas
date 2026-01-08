"""Organization management endpoints."""

import logging
from typing import List, Dict, Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, BackgroundTasks
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.core.auth import get_current_active_user, require_permissions
from app.core.exceptions import ValidationException, BusinessLogicException
from app.models.user import User
from app.schemas.user import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    OrganizationUserCreate,
    OrganizationUserResponse,
    OrganizationUserUpdate,
    UserInvitationRequest,
    UserInvitationResponse,
    OrganizationStatsResponse,
    BulkUserInviteRequest,
    BulkUserInviteResponse
)
from app.services.organization import OrganizationService
from app.services.user import UserService
from app.services.email import EmailService

logger = logging.getLogger(__name__)

router = APIRouter()

# Organization CRUD
@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    organization_data: OrganizationCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> OrganizationResponse:
    """
    Create a new organization.
    """
    try:
        org_service = OrganizationService(db)
        
        organization = org_service.create_organization(
            organization_data=organization_data,
            created_by=str(current_user.id)
        )
        
        logger.info(f"Organization created: {organization.id} by user {current_user.id}")
        return organization
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error creating organization: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create organization"
        )

@router.get("/{organization_id}", response_model=OrganizationResponse)
def get_organization(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> OrganizationResponse:
    """
    Get organization by ID.
    """
    try:
        org_service = OrganizationService(db)
        
        # Check user has access to organization
        organization = org_service.get_organization_for_user(
            organization_id=str(organization_id),
            user_id=str(current_user.id)
        )
        
        if not organization:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found or access denied"
            )
        
        return organization
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting organization {organization_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get organization"
        )

@router.put("/{organization_id}", response_model=OrganizationResponse)
@require_permissions("organization.update")
def update_organization(
    organization_id: UUID,
    organization_data: OrganizationUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> OrganizationResponse:
    """
    Update organization information.
    """
    try:
        org_service = OrganizationService(db)
        
        organization = org_service.update_organization(
            organization_id=str(organization_id),
            organization_data=organization_data,
            updated_by=str(current_user.id)
        )
        
        if not organization:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found"
            )
        
        logger.info(f"Organization updated: {organization_id} by user {current_user.id}")
        return organization
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating organization {organization_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update organization"
        )

@router.delete("/{organization_id}")
@require_permissions("organization.delete")
def delete_organization(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Delete organization (soft delete).
    """
    try:
        org_service = OrganizationService(db)
        
        success = org_service.delete_organization(
            organization_id=str(organization_id),
            deleted_by=str(current_user.id)
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found"
            )
        
        logger.info(f"Organization deleted: {organization_id} by user {current_user.id}")
        return {"message": "Organization deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting organization {organization_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete organization"
        )

# Organization users management
@router.get("/{organization_id}/users", response_model=List[OrganizationUserResponse])
@require_permissions("organization.users.read")
def get_organization_users(
    organization_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    role_filter: Optional[str] = Query(None),
    search: Optional[str] = Query(None, min_length=1, max_length=100),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> List[OrganizationUserResponse]:
    """
    Get users in organization.
    """
    try:
        org_service = OrganizationService(db)
        
        users = org_service.get_organization_users(
            organization_id=str(organization_id),
            skip=skip,
            limit=limit,
            role_filter=role_filter,
            search=search
        )
        
        return users
        
    except Exception as e:
        logger.error(f"Error getting organization users: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get organization users"
        )

@router.post("/{organization_id}/users", response_model=OrganizationUserResponse, status_code=status.HTTP_201_CREATED)
@require_permissions("organization.users.create")
def add_user_to_organization(
    organization_id: UUID,
    user_data: OrganizationUserCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> OrganizationUserResponse:
    """
    Add existing user to organization.
    """
    try:
        org_service = OrganizationService(db)
        
        org_user = org_service.add_user_to_organization(
            organization_id=str(organization_id),
            user_data=user_data,
            added_by=str(current_user.id)
        )
        
        logger.info(f"User {user_data.user_id} added to organization {organization_id}")
        return org_user
        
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
        logger.error(f"Error adding user to organization: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add user to organization"
        )

@router.put("/{organization_id}/users/{user_id}", response_model=OrganizationUserResponse)
@require_permissions("organization.users.update")
def update_organization_user(
    organization_id: UUID,
    user_id: UUID,
    user_data: OrganizationUserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> OrganizationUserResponse:
    """
    Update user role and permissions in organization.
    """
    try:
        org_service = OrganizationService(db)
        
        org_user = org_service.update_organization_user(
            organization_id=str(organization_id),
            user_id=str(user_id),
            user_data=user_data,
            updated_by=str(current_user.id)
        )
        
        if not org_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization user not found"
            )
        
        logger.info(f"Organization user updated: {user_id} in organization {organization_id}")
        return org_user
        
    except HTTPException:
        raise
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error updating organization user: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update organization user"
        )

@router.delete("/{organization_id}/users/{user_id}")
@require_permissions("organization.users.delete")
def remove_user_from_organization(
    organization_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, str]:
    """
    Remove user from organization.
    """
    try:
        org_service = OrganizationService(db)
        
        success = org_service.remove_user_from_organization(
            organization_id=str(organization_id),
            user_id=str(user_id),
            removed_by=str(current_user.id)
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization user not found"
            )
        
        logger.info(f"User {user_id} removed from organization {organization_id}")
        return {"message": "User removed from organization successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing user from organization: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to remove user from organization"
        )

# User invitations
@router.post("/{organization_id}/invitations", response_model=UserInvitationResponse, status_code=status.HTTP_201_CREATED)
@require_permissions("organization.users.invite")
def invite_user_to_organization(
    organization_id: UUID,
    invitation_data: UserInvitationRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> UserInvitationResponse:
    """
    Invite user to organization via email.
    """
    try:
        org_service = OrganizationService(db)
        email_service = EmailService()
        
        # Create invitation
        invitation = org_service.create_user_invitation(
            organization_id=str(organization_id),
            invitation_data=invitation_data,
            invited_by=str(current_user.id)
        )
        
        # Send invitation email in background
        background_tasks.add_task(
            send_invitation_email_task,
            invitation_id=invitation.id,
            organization_id=str(organization_id),
            inviter_name=f"{current_user.first_name} {current_user.last_name}",
            db_session=db
        )
        
        logger.info(f"User invitation sent: {invitation_data.email} to organization {organization_id}")
        return invitation
        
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
        logger.error(f"Error inviting user to organization: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to invite user"
        )

@router.post("/{organization_id}/invitations/bulk", response_model=BulkUserInviteResponse)
@require_permissions("organization.users.invite")
def bulk_invite_users_to_organization(
    organization_id: UUID,
    invite_data: BulkUserInviteRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> BulkUserInviteResponse:
    """
    Bulk invite multiple users to organization.
    """
    try:
        org_service = OrganizationService(db)
        
        result = org_service.bulk_invite_users(
            organization_id=str(organization_id),
            invite_data=invite_data,
            invited_by=str(current_user.id)
        )
        
        # Send invitation emails in background
        if result["successful"]:
            background_tasks.add_task(
                send_bulk_invitation_emails_task,
                invitations=result["successful"],
                organization_id=str(organization_id),
                inviter_name=f"{current_user.first_name} {current_user.last_name}",
                db_session=db
            )
        
        logger.info(f"Bulk user invitations: {result['successful_count']}/{result['total_processed']} successful")
        
        return BulkUserInviteResponse(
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
        logger.error(f"Error in bulk user invitation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Bulk invitation failed"
        )

@router.get("/{organization_id}/invitations")
@require_permissions("organization.users.read")
def get_organization_invitations(
    organization_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status_filter: Optional[str] = Query(None, pattern="^(pending|accepted|expired|cancelled)$"),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> List[UserInvitationResponse]:
    """
    Get organization invitations.
    """
    try:
        org_service = OrganizationService(db)
        
        invitations = org_service.get_organization_invitations(
            organization_id=str(organization_id),
            skip=skip,
            limit=limit,
            status_filter=status_filter
        )
        
        return invitations
        
    except Exception as e:
        logger.error(f"Error getting organization invitations: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get invitations"
        )

# Organization statistics
@router.get("/{organization_id}/stats", response_model=OrganizationStatsResponse)
@require_permissions("organization.stats.read")
def get_organization_stats(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> OrganizationStatsResponse:
    """
    Get organization statistics.
    """
    try:
        org_service = OrganizationService(db)
        
        stats = org_service.get_organization_statistics(str(organization_id))
        
        return stats
        
    except Exception as e:
        logger.error(f"Error getting organization stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get organization statistics"
        )

# Organization settings
@router.get("/{organization_id}/settings")
@require_permissions("organization.settings.read")
def get_organization_settings(
    organization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get organization settings.
    """
    try:
        org_service = OrganizationService(db)
        
        settings = org_service.get_organization_settings(str(organization_id))
        
        return settings
        
    except Exception as e:
        logger.error(f"Error getting organization settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get organization settings"
        )

@router.put("/{organization_id}/settings")
@require_permissions("organization.settings.update")
def update_organization_settings(
    organization_id: UUID,
    settings_data: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Update organization settings.
    """
    try:
        org_service = OrganizationService(db)
        
        settings = org_service.update_organization_settings(
            organization_id=str(organization_id),
            settings_data=settings_data,
            updated_by=str(current_user.id)
        )
        
        logger.info(f"Organization settings updated: {organization_id} by user {current_user.id}")
        return settings
        
    except ValidationException as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error updating organization settings: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update organization settings"
        )

# Background tasks
def send_invitation_email_task(
    invitation_id: str,
    organization_id: str,
    inviter_name: str,
    db_session: Session
):
    """Background task to send invitation email."""
    try:
        email_service = EmailService(db_session)
        org_service = OrganizationService(db_session)
        
        # Get invitation and organization details
        invitation = org_service.get_invitation_by_id(invitation_id)
        organization = org_service.get_organization_by_id(organization_id)
        
        if invitation and organization:
            # Send invitation email
            email_service.send_user_invitation(
                invitee_email=invitation.email,
                inviter_name=inviter_name,
                organization_name=organization.name,
                invitation_token=invitation.token,
                role=invitation.role
            )
        
        logger.info(f"Invitation email sent for invitation {invitation_id}")
        
    except Exception as e:
        logger.error(f"Error sending invitation email: {e}")

def send_bulk_invitation_emails_task(
    invitations: List[Dict],
    organization_id: str,
    inviter_name: str,
    db_session: Session
):
    """Background task to send bulk invitation emails."""
    try:
        email_service = EmailService(db_session)
        org_service = OrganizationService(db_session)
        
        organization = org_service.get_organization_by_id(organization_id)
        
        if organization:
            for invitation_data in invitations:
                invitation = invitation_data.get("invitation")
                if invitation:
                    email_service.send_user_invitation(
                        invitee_email=invitation.email,
                        inviter_name=inviter_name,
                        organization_name=organization.name,
                        invitation_token=invitation.token,
                        role=invitation.role
                    )
        
        logger.info(f"Bulk invitation emails sent for {len(invitations)} invitations")
        
    except Exception as e:
        logger.error(f"Error sending bulk invitation emails: {e}")