###############################################################
# UPDATE .ENV FROM CDK OUTPUTS
# 
# Run this script AFTER CDK stacks are deployed to update
# the backend .env file with actual AWS resource values.
###############################################################

$ErrorActionPreference = "Stop"

# ===========================================
# CONFIGURATION
# ===========================================
$ENV_FILE = "$PSScriptRoot\..\backend\.env"
$AWS_REGION = "ap-south-1"
$ENV_NAME = "dev"
$APP_NAME = "attendance-saas"

Write-Host "========================================" -ForegroundColor Green
Write-Host "  Update .env from CDK Stack Outputs" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

# ===========================================
# STEP 1: Check if stacks exist
# ===========================================
Write-Host "`n[Step 1/4] Checking CDK stacks..." -ForegroundColor Yellow

$stacks = @(
    "$APP_NAME-data-$ENV_NAME",
    "$APP_NAME-storage-$ENV_NAME",
    "$APP_NAME-messaging-$ENV_NAME",
    "$APP_NAME-identity-$ENV_NAME"
)

foreach ($stack in $stacks) {
    $status = aws cloudformation describe-stacks --stack-name $stack --query "Stacks[0].StackStatus" --output text 2>$null
    if ($status -eq "CREATE_COMPLETE" -or $status -eq "UPDATE_COMPLETE") {
        Write-Host "  ✓ $stack - $status" -ForegroundColor Green
    } else {
        Write-Host "  ✗ $stack - Not found or not ready" -ForegroundColor Red
        Write-Host "Deploy CDK stacks first: cdk deploy --all" -ForegroundColor Yellow
        exit 1
    }
}

# ===========================================
# STEP 2: Fetch values from stacks
# ===========================================
Write-Host "`n[Step 2/4] Fetching CDK outputs..." -ForegroundColor Yellow

# Database
$DB_ENDPOINT = aws cloudformation describe-stacks --stack-name "$APP_NAME-data-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'Database-Endpoint')].OutputValue" --output text --region $AWS_REGION
$REDIS_ENDPOINT = aws cloudformation describe-stacks --stack-name "$APP_NAME-data-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'Redis-Endpoint')].OutputValue" --output text --region $AWS_REGION

# Storage
$STATIC_BUCKET = aws cloudformation describe-stacks --stack-name "$APP_NAME-storage-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'StaticBucket-Name')].OutputValue" --output text --region $AWS_REGION
$TICKETS_BUCKET = aws cloudformation describe-stacks --stack-name "$APP_NAME-storage-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'TicketsBucket-Name')].OutputValue" --output text --region $AWS_REGION
$REPORTS_BUCKET = aws cloudformation describe-stacks --stack-name "$APP_NAME-storage-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'ReportsBucket-Name')].OutputValue" --output text --region $AWS_REGION
$CLOUDFRONT_DOMAIN = aws cloudformation describe-stacks --stack-name "$APP_NAME-storage-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'CloudFront-DomainName')].OutputValue" --output text --region $AWS_REGION

# Messaging (SQS)
$TICKET_QUEUE_URL = aws cloudformation describe-stacks --stack-name "$APP_NAME-messaging-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'TicketQueue-URL')].OutputValue" --output text --region $AWS_REGION
$EMAIL_QUEUE_URL = aws cloudformation describe-stacks --stack-name "$APP_NAME-messaging-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'EmailQueue-URL')].OutputValue" --output text --region $AWS_REGION
$OFFLINE_SYNC_QUEUE_URL = aws cloudformation describe-stacks --stack-name "$APP_NAME-messaging-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'OfflineSyncQueue-URL')].OutputValue" --output text --region $AWS_REGION

# Identity (Cognito)
$USER_POOL_ID = aws cloudformation describe-stacks --stack-name "$APP_NAME-identity-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'UserPool-ID')].OutputValue" --output text --region $AWS_REGION
$USER_POOL_CLIENT_ID = aws cloudformation describe-stacks --stack-name "$APP_NAME-identity-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'UserPoolClient-ID')].OutputValue" --output text --region $AWS_REGION
$USER_POOL_DOMAIN = aws cloudformation describe-stacks --stack-name "$APP_NAME-identity-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'UserPoolDomain')].OutputValue" --output text --region $AWS_REGION

Write-Host "  ✓ Fetched all outputs" -ForegroundColor Green

# ===========================================
# STEP 3: Display values
# ===========================================
Write-Host "`n[Step 3/4] Values to update:" -ForegroundColor Yellow

$values = @{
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
}

foreach ($key in $values.Keys) {
    if ($values[$key] -and $values[$key] -ne "None" -and $values[$key] -ne "") {
        Write-Host "  $key = $($values[$key])" -ForegroundColor Cyan
    } else {
        Write-Host "  $key = (not found)" -ForegroundColor DarkGray
    }
}

# ===========================================
# STEP 4: Update .env file
# ===========================================
Write-Host "`n[Step 4/4] Updating .env file..." -ForegroundColor Yellow

$envContent = Get-Content $ENV_FILE -Raw

foreach ($key in $values.Keys) {
    $value = $values[$key]
    if ($value -and $value -ne "None" -and $value -ne "") {
        # Replace existing value or add if not present
        if ($envContent -match "(?m)^$key=.*$") {
            $envContent = $envContent -replace "(?m)^$key=.*$", "$key=$value"
        }
    }
}

$envContent | Set-Content $ENV_FILE -NoNewline

Write-Host "  ✓ Updated $ENV_FILE" -ForegroundColor Green

# ===========================================
# FINAL OUTPUT
# ===========================================
Write-Host "`n========================================" -ForegroundColor Green
Write-Host "  .env Update Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. Review: notepad $ENV_FILE"
Write-Host "  2. Restart backend: uvicorn main:app --reload"
Write-Host ""

# ===========================================
# STEP 5: Update Frontend .env.local
# ===========================================
Write-Host "[Step 5/5] Updating frontend .env.local..." -ForegroundColor Yellow

$FRONTEND_ENV = "$PSScriptRoot\..\frontend\.env.local"

# Get ALB URL for API endpoint
$ALB_DNS = aws cloudformation describe-stacks --stack-name "$APP_NAME-compute-$ENV_NAME" --query "Stacks[0].Outputs[?contains(ExportName,'LoadBalancer-DNS')].OutputValue" --output text --region $AWS_REGION

$frontendValues = @{
    "REACT_APP_API_URL" = "http://$ALB_DNS/api/v1"
    "REACT_APP_WS_URL" = "ws://$ALB_DNS/ws"
    "REACT_APP_AWS_REGION" = $AWS_REGION
    "REACT_APP_COGNITO_USER_POOL_ID" = $USER_POOL_ID
    "REACT_APP_COGNITO_USER_POOL_CLIENT_ID" = $USER_POOL_CLIENT_ID
}

if (Test-Path $FRONTEND_ENV) {
    $frontendContent = Get-Content $FRONTEND_ENV -Raw
    
    foreach ($key in $frontendValues.Keys) {
        $value = $frontendValues[$key]
        if ($value -and $value -ne "None" -and $value -ne "" -and $value -notlike "http://") {
            if ($frontendContent -match "(?m)^$key=.*$") {
                $frontendContent = $frontendContent -replace "(?m)^$key=.*$", "$key=$value"
            }
        }
    }
    
    $frontendContent | Set-Content $FRONTEND_ENV -NoNewline
    Write-Host "  ✓ Updated frontend\.env.local" -ForegroundColor Green
} else {
    Write-Host "  ⚠ frontend\.env.local not found" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Frontend values:" -ForegroundColor Cyan
foreach ($key in $frontendValues.Keys) {
    Write-Host "  $key = $($frontendValues[$key])"
}
