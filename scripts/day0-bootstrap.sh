#!/bin/bash
#####################################################################
# DAY 0 BOOTSTRAP SCRIPT - Run ONCE from local machine
# 
# This script bootstraps an empty AWS account for CDK deployment:
# 1. Creates production secrets in Secrets Manager
# 2. Bootstraps CDK with custom qualifier
# 3. Deploys Toolchain stack (OIDC + IAM Role)
#####################################################################

set -e  # Exit on error

# ===========================================
# CONFIGURATION - UPDATE THESE VALUES
# ===========================================
export AWS_ACCOUNT_ID="YOUR_ACCOUNT_ID"
export AWS_REGION="ap-south-1"
export GITHUB_ORG="YOUR_GITHUB_ORG"
export GITHUB_REPO="event-management-saas"
export CDK_QUALIFIER="hnb659fds"  # Default CDK qualifier
export APP_NAME="attendance-saas"
export ENV_NAME="prod"

# Database configuration
DB_USERNAME="attendance_admin"
DB_PASSWORD=$(openssl rand -base64 24 | tr -d '/+=')  # Generate secure password
DB_NAME="attendance_saas"

# ===========================================
# COLORS FOR OUTPUT
# ===========================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  Day 0 Bootstrap - Empty Account Setup${NC}"
echo -e "${GREEN}========================================${NC}"

# ===========================================
# STEP 1: Verify AWS Credentials
# ===========================================
echo -e "\n${YELLOW}[Step 1/5] Verifying AWS credentials...${NC}"
CALLER_IDENTITY=$(aws sts get-caller-identity --output json)
CURRENT_ACCOUNT=$(echo $CALLER_IDENTITY | jq -r '.Account')

if [ "$CURRENT_ACCOUNT" != "$AWS_ACCOUNT_ID" ]; then
    echo -e "${RED}ERROR: AWS account mismatch!${NC}"
    echo "Expected: $AWS_ACCOUNT_ID"
    echo "Got: $CURRENT_ACCOUNT"
    exit 1
fi
echo -e "${GREEN}✓ AWS credentials verified for account $CURRENT_ACCOUNT${NC}"

# ===========================================
# STEP 2: Create Production Secrets
# ===========================================
echo -e "\n${YELLOW}[Step 2/5] Creating production secrets in Secrets Manager...${NC}"

# Database credentials secret
DB_SECRET_NAME="/${APP_NAME}/${ENV_NAME}/database/credentials"
DB_SECRET_VALUE=$(cat <<EOF
{
    "username": "${DB_USERNAME}",
    "password": "${DB_PASSWORD}",
    "database": "${DB_NAME}",
    "host": "PENDING_RDS_ENDPOINT",
    "port": "5432"
}
EOF
)

# Check if secret exists, update or create
if aws secretsmanager describe-secret --secret-id "$DB_SECRET_NAME" --region $AWS_REGION 2>/dev/null; then
    echo "Updating existing secret: $DB_SECRET_NAME"
    aws secretsmanager update-secret \
        --secret-id "$DB_SECRET_NAME" \
        --secret-string "$DB_SECRET_VALUE" \
        --region $AWS_REGION
else
    echo "Creating new secret: $DB_SECRET_NAME"
    aws secretsmanager create-secret \
        --name "$DB_SECRET_NAME" \
        --description "Database credentials for ${APP_NAME} ${ENV_NAME}" \
        --secret-string "$DB_SECRET_VALUE" \
        --region $AWS_REGION
fi

# Application secrets
APP_SECRET_NAME="/${APP_NAME}/${ENV_NAME}/app/secrets"
JWT_SECRET=$(openssl rand -base64 32)
APP_SECRET_VALUE=$(cat <<EOF
{
    "jwt_secret": "${JWT_SECRET}",
    "api_key": "$(openssl rand -hex 32)"
}
EOF
)

if aws secretsmanager describe-secret --secret-id "$APP_SECRET_NAME" --region $AWS_REGION 2>/dev/null; then
    echo "Updating existing secret: $APP_SECRET_NAME"
    aws secretsmanager update-secret \
        --secret-id "$APP_SECRET_NAME" \
        --secret-string "$APP_SECRET_VALUE" \
        --region $AWS_REGION
else
    echo "Creating new secret: $APP_SECRET_NAME"
    aws secretsmanager create-secret \
        --name "$APP_SECRET_NAME" \
        --description "Application secrets for ${APP_NAME} ${ENV_NAME}" \
        --secret-string "$APP_SECRET_VALUE" \
        --region $AWS_REGION
fi

echo -e "${GREEN}✓ Secrets created successfully${NC}"

# ===========================================
# STEP 3: Bootstrap CDK
# ===========================================
echo -e "\n${YELLOW}[Step 3/5] Bootstrapping CDK...${NC}"

cd "$(dirname "$0")/../cdk"

# Install CDK dependencies
pip install -r requirements.txt --quiet

# Bootstrap CDK (initial - no trust yet)
npx cdk bootstrap aws://${AWS_ACCOUNT_ID}/${AWS_REGION} \
    --qualifier ${CDK_QUALIFIER} \
    --cloudformation-execution-policies arn:aws:iam::aws:policy/AdministratorAccess

echo -e "${GREEN}✓ CDK bootstrapped successfully${NC}"

# ===========================================
# STEP 4: Deploy Toolchain Stack (OIDC)
# ===========================================
echo -e "\n${YELLOW}[Step 4/5] Deploying Toolchain Stack (GitHub OIDC)...${NC}"

# Update app.py with GitHub org/repo (using sed)
sed -i "s/YOUR_GITHUB_ORG/${GITHUB_ORG}/g" app.py
sed -i "s/event-management-saas/${GITHUB_REPO}/g" app.py

# Deploy ONLY the OIDC stack
npx cdk deploy ${APP_NAME}-github-oidc --require-approval never

# Get the role ARN
ROLE_ARN=$(aws cloudformation describe-stacks \
    --stack-name ${APP_NAME}-github-oidc \
    --query "Stacks[0].Outputs[?OutputKey=='DeployRoleArn'].OutputValue" \
    --output text \
    --region $AWS_REGION)

echo -e "${GREEN}✓ Toolchain stack deployed${NC}"
echo -e "${GREEN}  Deploy Role ARN: ${ROLE_ARN}${NC}"

# ===========================================
# STEP 5: Re-bootstrap with Trust
# ===========================================
echo -e "\n${YELLOW}[Step 5/5] Re-bootstrapping CDK with OIDC trust...${NC}"

npx cdk bootstrap aws://${AWS_ACCOUNT_ID}/${AWS_REGION} \
    --qualifier ${CDK_QUALIFIER} \
    --trust ${ROLE_ARN} \
    --trust-for-lookup ${ROLE_ARN} \
    --cloudformation-execution-policies arn:aws:iam::aws:policy/AdministratorAccess

echo -e "${GREEN}✓ CDK re-bootstrapped with trust${NC}"

# ===========================================
# FINAL OUTPUT
# ===========================================
echo -e "\n${GREEN}========================================${NC}"
echo -e "${GREEN}  Day 0 Bootstrap Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Add these to GitHub Secrets/Variables:"
echo -e "  ${YELLOW}Secret:${NC}   AWS_ROLE_ARN = ${ROLE_ARN}"
echo -e "  ${YELLOW}Variable:${NC} AWS_REGION = ${AWS_REGION}"
echo -e "  ${YELLOW}Variable:${NC} AWS_ACCOUNT_ID = ${AWS_ACCOUNT_ID}"
echo ""
echo -e "Database password (save securely):"
echo -e "  ${YELLOW}DB_PASSWORD:${NC} ${DB_PASSWORD}"
echo ""
echo -e "${GREEN}Next: Push to main branch to trigger Day 1 pipeline${NC}"
