from fastapi import APIRouter, Depends, HTTPException, status, Header, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
import logging
import uuid
import boto3

from app.config.database import get_db
from app.config.settings import settings
from app.services.organization import OrganizationService
from app.services.user import UserService
from app.models.user import UserRole, User

router = APIRouter()
logger = logging.getLogger(__name__)

class TenantProvisionRequest(BaseModel):
    user_id: str
    email: EmailStr
    first_name: str
    last_name: str

class TenantProvisionResponse(BaseModel):
    organization_id: str
    tenant_id: str # same as org_id
    user_id: str
    role: str
    message: str

def verify_internal_token(x_internal_token: str = Header(...)):
    if x_internal_token != settings.INTERNAL_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal token"
        )

@router.post("/provision-tenant", response_model=TenantProvisionResponse)
def provision_tenant(
    request: TenantProvisionRequest,
    db: Session = Depends(get_db),
    token: str = Depends(verify_internal_token)
):
    """
    Internal endpoint to provision a tenant for a new user.
    triggered by PostConfirmation Lambda.
    """
    logger.info(f"Received provision request for {request.email} ({request.user_id})")
    
    try:
        user_uuid = uuid.UUID(request.user_id)
        
        # 1. Create Organization (if not exists)
        # Use a default name based on user name
        org_name = f"{request.first_name}'s Organization"
        
        org_service = OrganizationService(db)
        user_service = UserService(db)
        
        # Check if user already exists
        existing_user = user_service.get_user_by_id(user_uuid)
        
        org_id = None
        
        if existing_user:
            # Check if has org
            memberships = user_service.get_user_organizations(user_uuid)
            if memberships:
                org_id = memberships[0].organization_id
                logger.info(f"User already has organization: {org_id}")
                return TenantProvisionResponse(
                    organization_id=str(org_id),
                    tenant_id=str(org_id),
                    user_id=str(user_uuid),
                    role="owner", # Assumption
                    message="User already provisioned"
                )

        # Create Org
        # We need a way to create org without a strict 'current_user' dependency if possible
        # Or mock one. OrganizationService usually takes 'created_by' as UUID string.
        
        # If user doesn't exist in DB, create them first? 
        # Usually OrganizationService.create_organization creates the user link?
        # Let's look at OrganizationService.create_organization
        
        # We might need to manually construct the DB objects to avoid complex dependency injection chains
        # or circular logic if Service expects a full User object.
        
        # Simpler: Create User in DB first
        if not existing_user:
            user_data = {
                "id": user_uuid,
                "email": request.email,
                "first_name": request.first_name,
                "last_name": request.last_name,
                "is_active": True,
                "cognito_user_id": request.user_id
            }
            existing_user = user_service.create_user(user_data)
            logger.info(f"Created user {user_uuid} in DB")

        # Now Create Org
        from app.schemas.user import OrganizationCreate
        org_create = OrganizationCreate(
            name=org_name,
            description=f"Personal organization for {request.first_name} {request.last_name}"
        )
        
        org = org_service.create_organization(
            organization_data=org_create.dict(),
            owner_id=user_uuid
        )
        logger.info(f"Created organization {org.id}")
        org_id = org.id
        
        # Attempt to update Cognito from here if we have permissions
        # This keeps logic centralized.
        if settings.COGNITO_USER_POOL_ID:
            try:
                client = boto3.client('cognito-idp', region_name=settings.COGNITO_REGION)
                client.admin_update_user_attributes(
                    UserPoolId=settings.COGNITO_USER_POOL_ID,
                    Username=request.user_id,
                    UserAttributes=[
                        {'Name': 'custom:tenant_id', 'Value': str(org_id)},
                        {'Name': 'custom:user_role', 'Value': 'owner'}
                    ]
                )
                logger.info("Updated Cognito attributes")
            except Exception as e:
                logger.error(f"Failed to update Cognito from Backend: {e}")
                # Don't fail the request, but log it. Lambda might handle it or we retry.
        
        return TenantProvisionResponse(
            organization_id=str(org_id),
            tenant_id=str(org_id),
            user_id=str(user_uuid),
            role="owner",
            message="Provisioned successfully"
        )
        
    except Exception as e:
        logger.error(f"Provisioning failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
