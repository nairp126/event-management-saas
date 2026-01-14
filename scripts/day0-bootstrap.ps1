###############################################################
# DAY 0 BOOTSTRAP SCRIPT - Run ONCE from local machine (PowerShell)
# 
# This script bootstraps an empty AWS account for CDK deployment
###############################################################

$ErrorActionPreference = "Stop"

# ===========================================
# CONFIGURATION - UPDATE THESE VALUES
# ===========================================
$AWS_ACCOUNT_ID = "115795545064"
# $AWS_ACCOUNT_ID = "120569617989"

$AWS_REGION = "ap-south-1"
$GITHUB_ORG = "nairp126"
$GITHUB_REPO = "event-management-saas"
$CDK_QUALIFIER = "hnb659fds"
$APP_NAME = "attendance-saas"
$ENV_NAME = "prod"

# Database configuration
$DB_USERNAME = "attendance_admin"
$DB_PASSWORD = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 24 | ForEach-Object {[char]$_})
$DB_NAME = "attendance_saas"

# Store original location and resolve CDK directory
$ORIGINAL_DIR = Get-Location
$CDK_DIR = Join-Path $PSScriptRoot "..\cdk" | Resolve-Path

# Disable AWS CLI pager
$env:AWS_PAGER = ""

Write-Host "========================================" -ForegroundColor Green
Write-Host "  Day 0 Bootstrap - Empty Account Setup" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

# ===========================================
# STEP 1: Verify AWS Credentials
# ===========================================
Write-Host "`n[Step 1/5] Verifying AWS credentials..." -ForegroundColor Yellow
$CALLER_IDENTITY = aws sts get-caller-identity --output json | ConvertFrom-Json
$CURRENT_ACCOUNT = $CALLER_IDENTITY.Account

if ($CURRENT_ACCOUNT -ne $AWS_ACCOUNT_ID) {
    Write-Host "ERROR: AWS account mismatch!" -ForegroundColor Red
    Write-Host "Expected: $AWS_ACCOUNT_ID"
    Write-Host "Got: $CURRENT_ACCOUNT"
    exit 1
}
Write-Host "OK: AWS credentials verified for account $CURRENT_ACCOUNT" -ForegroundColor Green

# ===========================================
# STEP 2: Create Production Secrets
# ===========================================
Write-Host "`n[Step 2/5] Creating production secrets in Secrets Manager..." -ForegroundColor Yellow

$DB_SECRET_NAME = "/$APP_NAME/$ENV_NAME/database/credentials"
$DB_SECRET_VALUE = @{
    username = $DB_USERNAME
    password = $DB_PASSWORD
    database = $DB_NAME
    host = "PENDING_RDS_ENDPOINT"
    port = "5432"
} | ConvertTo-Json -Compress

# Create database secret
$dbSecretExists = $false
try {
    $null = aws secretsmanager describe-secret --secret-id $DB_SECRET_NAME --region $AWS_REGION 2>$null
    $dbSecretExists = ($LASTEXITCODE -eq 0)
} catch {
    $dbSecretExists = $false
}

if ($dbSecretExists) {
    Write-Host "Updating existing secret: $DB_SECRET_NAME"
    aws secretsmanager update-secret --secret-id $DB_SECRET_NAME --secret-string $DB_SECRET_VALUE --region $AWS_REGION | Out-Null
} else {
    Write-Host "Creating new secret: $DB_SECRET_NAME"
    aws secretsmanager create-secret --name $DB_SECRET_NAME --description "Database credentials" --secret-string $DB_SECRET_VALUE --region $AWS_REGION | Out-Null
}

# Application secrets
$APP_SECRET_NAME = "/$APP_NAME/$ENV_NAME/app/secrets"
$JWT_SECRET = -join ((65..90) + (97..122) + (48..57) | Get-Random -Count 32 | ForEach-Object {[char]$_})
$APP_SECRET_VALUE = @{
    jwt_secret = $JWT_SECRET
    api_key = -join ((48..57) + (97..102) | Get-Random -Count 64 | ForEach-Object {[char]$_})
} | ConvertTo-Json -Compress

$appSecretExists = $false
try {
    $null = aws secretsmanager describe-secret --secret-id $APP_SECRET_NAME --region $AWS_REGION 2>$null
    $appSecretExists = ($LASTEXITCODE -eq 0)
} catch {
    $appSecretExists = $false
}

if ($appSecretExists) {
    Write-Host "Updating existing secret: $APP_SECRET_NAME"
    aws secretsmanager update-secret --secret-id $APP_SECRET_NAME --secret-string $APP_SECRET_VALUE --region $AWS_REGION | Out-Null
} else {
    Write-Host "Creating new secret: $APP_SECRET_NAME"
    aws secretsmanager create-secret --name $APP_SECRET_NAME --description "Application secrets" --secret-string $APP_SECRET_VALUE --region $AWS_REGION | Out-Null
}

Write-Host "OK: Secrets created successfully" -ForegroundColor Green

# ===========================================
# STEP 3: Bootstrap CDK
# ===========================================
Write-Host "`n[Step 3/5] Bootstrapping CDK..." -ForegroundColor Yellow

Write-Host "Changing to CDK directory: $CDK_DIR"
Set-Location $CDK_DIR

if (-not (Test-Path "requirements.txt")) {
    Write-Host "ERROR: requirements.txt not found in $CDK_DIR" -ForegroundColor Red
    Set-Location $ORIGINAL_DIR
    exit 1
}

pip install -r requirements.txt --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: pip install failed" -ForegroundColor Red
    Set-Location $ORIGINAL_DIR
    exit 1
}

npx cdk bootstrap "aws://$AWS_ACCOUNT_ID/$AWS_REGION" --qualifier $CDK_QUALIFIER --cloudformation-execution-policies arn:aws:iam::aws:policy/AdministratorAccess
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: CDK bootstrap failed" -ForegroundColor Red
    Set-Location $ORIGINAL_DIR
    exit 1
}

Write-Host "OK: CDK bootstrapped successfully" -ForegroundColor Green

# ===========================================
# STEP 4: Deploy Toolchain Stack
# ===========================================
Write-Host "`n[Step 4/5] Deploying Toolchain Stack (GitHub OIDC)..." -ForegroundColor Yellow

npx cdk deploy "$APP_NAME-github-oidc" --require-approval never
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: OIDC stack deployment failed" -ForegroundColor Red
    Set-Location $ORIGINAL_DIR
    exit 1
}

# Get role ARN
$ROLE_ARN = aws cloudformation describe-stacks --stack-name "$APP_NAME-github-oidc" --query "Stacks[0].Outputs[?OutputKey=='DeployRoleArn'].OutputValue" --output text --region $AWS_REGION

if ([string]::IsNullOrWhiteSpace($ROLE_ARN)) {
    Write-Host "ERROR: Could not retrieve role ARN from stack outputs" -ForegroundColor Red
    Set-Location $ORIGINAL_DIR
    exit 1
}

Write-Host "OK: Toolchain stack deployed" -ForegroundColor Green
Write-Host "  Deploy Role ARN: $ROLE_ARN" -ForegroundColor Green

# ===========================================
# STEP 5: Re-bootstrap with Trust
# ===========================================
Write-Host "`n[Step 5/5] Re-bootstrapping CDK with OIDC trust..." -ForegroundColor Yellow

npx cdk bootstrap "aws://$AWS_ACCOUNT_ID/$AWS_REGION" --qualifier $CDK_QUALIFIER --trust $ROLE_ARN --trust-for-lookup $ROLE_ARN --cloudformation-execution-policies arn:aws:iam::aws:policy/AdministratorAccess
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: CDK re-bootstrap with trust failed" -ForegroundColor Red
    Set-Location $ORIGINAL_DIR
    exit 1
}

Write-Host "OK: CDK re-bootstrapped with trust" -ForegroundColor Green

# Return to original directory
Set-Location $ORIGINAL_DIR

# ===========================================
# FINAL OUTPUT
# ===========================================
Write-Host "`n========================================" -ForegroundColor Green
Write-Host "  Day 0 Bootstrap Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Add these to GitHub Repository Settings:" -ForegroundColor Cyan
Write-Host ""
Write-Host "SECRETS (Settings > Secrets and variables > Actions > Secrets):"
Write-Host "  AWS_ROLE_ARN = $ROLE_ARN" -ForegroundColor Yellow
Write-Host ""
Write-Host "VARIABLES (Settings > Secrets and variables > Actions > Variables):"
Write-Host "  AWS_REGION = $AWS_REGION" -ForegroundColor Yellow
Write-Host "  AWS_ACCOUNT_ID = $AWS_ACCOUNT_ID" -ForegroundColor Yellow
Write-Host ""
Write-Host "Database password (save securely):"
Write-Host "  DB_PASSWORD = $DB_PASSWORD" -ForegroundColor Yellow
Write-Host ""
Write-Host "Next: Push to main branch to trigger Day 1 pipeline" -ForegroundColor Green