###############################################################
# UPDATE .ENV FROM CDK OUTPUTS
# 
# Run this script AFTER CDK stacks are deployed to update
# the backend .env file with actual AWS resource values.
###############################################################

$ErrorActionPreference = "Stop"
$env:AWS_PAGER = ""

# ===========================================
# CONFIGURATION
# ===========================================
$ENV_FILE = "$PSScriptRoot\..\backend\.env"
$FRONTEND_ENV = "$PSScriptRoot\..\frontend\.env.local"
$AWS_REGION = "ap-south-1"
$ENV_NAME = "dev"
$APP_NAME = "attendance-saas"

Write-Host "========================================" -ForegroundColor Green
Write-Host "  Update .env from CDK Stack Outputs" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

# ===========================================
# STEP 1: Check if stacks exist
# ===========================================
Write-Host "`n[Step 1/5] Checking CDK stacks..." -ForegroundColor Yellow

$stacks = @(
    "$APP_NAME-data-$ENV_NAME",
    "$APP_NAME-storage-$ENV_NAME",
    "$APP_NAME-messaging-$ENV_NAME",
    "$APP_NAME-identity-$ENV_NAME",
    "$APP_NAME-compute-$ENV_NAME"
)

foreach ($stack in $stacks) {
    $status = aws cloudformation describe-stacks --stack-name $stack --query "Stacks[0].StackStatus" --output text 2>$null
    if ($status -eq "CREATE_COMPLETE" -or $status -eq "UPDATE_COMPLETE") {
        Write-Host "  OK: $stack" -ForegroundColor Green
    } else {
        Write-Host "  MISSING: $stack" -ForegroundColor Red
    }
}

# ===========================================
# STEP 2: Fetch values from stacks
# ===========================================
Write-Host "`n[Step 2/5] Fetching CDK outputs..." -ForegroundColor Yellow

# Helper function to get stack output by export name pattern
function Get-StackOutput {
    param($StackName, $ExportContains)
    $query = "Stacks[0].Outputs[?contains(ExportName,``$ExportContains``)].OutputValue | [0]"
    $result = aws cloudformation describe-stacks --stack-name $StackName --query $query --output text --region $AWS_REGION 2>$null
    if ($result -eq "None" -or [string]::IsNullOrWhiteSpace($result)) {
        return $null
    }
    return $result
}

# Data Stack - Database and Redis
# Export names: {env_name}-Database-Endpoint, {env_name}-Redis-Endpoint
$DB_ENDPOINT = Get-StackOutput "$APP_NAME-data-$ENV_NAME" "$ENV_NAME-Database-Endpoint"
$REDIS_ENDPOINT = Get-StackOutput "$APP_NAME-data-$ENV_NAME" "$ENV_NAME-Redis-Endpoint"

# Storage Stack - S3 Buckets and CloudFront
# Export names: {env_name}-StaticBucket-Name, {env_name}-TicketsBucket-Name, etc.
$STATIC_BUCKET = Get-StackOutput "$APP_NAME-storage-$ENV_NAME" "$ENV_NAME-StaticBucket-Name"
$TICKETS_BUCKET = Get-StackOutput "$APP_NAME-storage-$ENV_NAME" "$ENV_NAME-TicketsBucket-Name"
$REPORTS_BUCKET = Get-StackOutput "$APP_NAME-storage-$ENV_NAME" "$ENV_NAME-ReportsBucket-Name"
$CLOUDFRONT_DOMAIN = Get-StackOutput "$APP_NAME-storage-$ENV_NAME" "$ENV_NAME-CloudFront-DomainName"

# Messaging Stack - SQS Queues
# Export names: {env_name}-TicketQueue-URL, {env_name}-EmailQueue-URL, etc.
$TICKET_QUEUE_URL = Get-StackOutput "$APP_NAME-messaging-$ENV_NAME" "$ENV_NAME-TicketQueue-URL"
$EMAIL_QUEUE_URL = Get-StackOutput "$APP_NAME-messaging-$ENV_NAME" "$ENV_NAME-EmailQueue-URL"
$OFFLINE_SYNC_QUEUE_URL = Get-StackOutput "$APP_NAME-messaging-$ENV_NAME" "$ENV_NAME-OfflineSyncQueue-URL"
$SES_CONFIG_SET = Get-StackOutput "$APP_NAME-messaging-$ENV_NAME" "$ENV_NAME-SES-ConfigurationSet"

# Identity Stack - Cognito
# Export names: {env_name}-UserPool-ID, {env_name}-UserPoolClient-ID, etc.
$USER_POOL_ID = Get-StackOutput "$APP_NAME-identity-$ENV_NAME" "$ENV_NAME-UserPool-ID"
$USER_POOL_CLIENT_ID = Get-StackOutput "$APP_NAME-identity-$ENV_NAME" "$ENV_NAME-UserPoolClient-ID"
$USER_POOL_DOMAIN = Get-StackOutput "$APP_NAME-identity-$ENV_NAME" "$ENV_NAME-UserPoolDomain"

# Compute Stack - Load Balancer
# Export names: {env_name}-LoadBalancer-DNS
$ALB_DNS = Get-StackOutput "$APP_NAME-compute-$ENV_NAME" "$ENV_NAME-LoadBalancer-DNS"

Write-Host "  OK: Fetched all outputs" -ForegroundColor Green

# ===========================================
# STEP 3: Display values
# ===========================================
Write-Host "`n[Step 3/5] Values found:" -ForegroundColor Yellow

$backendValues = [ordered]@{
    "DATABASE_HOST" = $DB_ENDPOINT
    "REDIS_URL" = $REDIS_ENDPOINT
    "S3_STATIC_BUCKET" = $STATIC_BUCKET
    "S3_TICKETS_BUCKET" = $TICKETS_BUCKET
    "S3_REPORTS_BUCKET" = $REPORTS_BUCKET
    "CLOUDFRONT_DOMAIN" = $CLOUDFRONT_DOMAIN
    "SQS_TICKET_QUEUE_URL" = $TICKET_QUEUE_URL
    "SQS_EMAIL_QUEUE_URL" = $EMAIL_QUEUE_URL
    "SQS_OFFLINE_SYNC_QUEUE_URL" = $OFFLINE_SYNC_QUEUE_URL
    "COGNITO_USER_POOL_ID" = $USER_POOL_ID
    "COGNITO_APP_CLIENT_ID" = $USER_POOL_CLIENT_ID
    "COGNITO_DOMAIN" = $USER_POOL_DOMAIN
    "COGNITO_REGION" = $AWS_REGION
    "SES_CONFIGURATION_SET" = $SES_CONFIG_SET
}

foreach ($key in $backendValues.Keys) {
    $value = $backendValues[$key]
    if ($value) {
        Write-Host "  $key = $value" -ForegroundColor Cyan
    } else {
        Write-Host "  $key = (not found)" -ForegroundColor DarkGray
    }
}

# ===========================================
# STEP 4: Update Backend .env file
# ===========================================
Write-Host "`n[Step 4/5] Updating backend .env file..." -ForegroundColor Yellow

if (-not (Test-Path $ENV_FILE)) {
    Write-Host "  ERROR: .env file not found at $ENV_FILE" -ForegroundColor Red
    exit 1
}

$envContent = Get-Content $ENV_FILE -Raw

foreach ($key in $backendValues.Keys) {
    $value = $backendValues[$key]
    if ($value) {
        # Replace existing value
        if ($envContent -match "(?m)^$key=.*$") {
            $envContent = $envContent -replace "(?m)^$key=.*$", "$key=$value"
        }
    }
}

$envContent | Set-Content $ENV_FILE -NoNewline
Write-Host "  OK: Updated $ENV_FILE" -ForegroundColor Green

# ===========================================
# STEP 5: Update Frontend .env.local file
# ===========================================
Write-Host "`n[Step 5/5] Updating frontend .env.local..." -ForegroundColor Yellow

$frontendValues = [ordered]@{
    "REACT_APP_API_URL" = if ($ALB_DNS) { "http://$ALB_DNS/api/v1" } else { $null }
    "REACT_APP_WS_URL" = if ($ALB_DNS) { "ws://$ALB_DNS/ws" } else { $null }
    "REACT_APP_AWS_REGION" = $AWS_REGION
    "REACT_APP_COGNITO_USER_POOL_ID" = $USER_POOL_ID
    "REACT_APP_COGNITO_USER_POOL_CLIENT_ID" = $USER_POOL_CLIENT_ID
}

if (Test-Path $FRONTEND_ENV) {
    $frontendContent = Get-Content $FRONTEND_ENV -Raw
    
    foreach ($key in $frontendValues.Keys) {
        $value = $frontendValues[$key]
        if ($value) {
            if ($frontendContent -match "(?m)^$key=.*$") {
                $frontendContent = $frontendContent -replace "(?m)^$key=.*$", "$key=$value"
            }
        }
    }
    
    $frontendContent | Set-Content $FRONTEND_ENV -NoNewline
    Write-Host "  OK: Updated $FRONTEND_ENV" -ForegroundColor Green
} else {
    Write-Host "  WARNING: $FRONTEND_ENV not found, creating it..." -ForegroundColor Yellow
    $frontendContent = ""
    foreach ($key in $frontendValues.Keys) {
        $value = $frontendValues[$key]
        if ($value) {
            $frontendContent += "$key=$value`n"
        }
    }
    $frontendContent | Set-Content $FRONTEND_ENV
    Write-Host "  OK: Created $FRONTEND_ENV" -ForegroundColor Green
}

# ===========================================
# FINAL OUTPUT
# ===========================================
Write-Host "`n========================================" -ForegroundColor Green
Write-Host "  Environment Update Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Backend .env updated with:" -ForegroundColor Cyan
$backendValues.Keys | Where-Object { $backendValues[$_] } | ForEach-Object { Write-Host "  - $_" }
Write-Host ""
Write-Host "Frontend .env.local updated with:" -ForegroundColor Cyan
$frontendValues.Keys | Where-Object { $frontendValues[$_] } | ForEach-Object { Write-Host "  - $_" }
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. Review backend:  notepad $ENV_FILE"
Write-Host "  2. Review frontend: notepad $FRONTEND_ENV"
Write-Host "  3. Restart services"
