# Complete AWS Cleanup Script
# Run this to ensure all resources are deleted and billing stops.

$ErrorActionPreference = "Continue"

Write-Host "============================" -ForegroundColor Green
Write-Host "  COMPLETE AWS CLEANUP" -ForegroundColor Green
Write-Host "============================" -ForegroundColor Green

# 1. Verify CDK Stacks are Destroyed
Write-Host "`n[1/5] Checking CDK Stacks..." -ForegroundColor Yellow
$stacks = aws cloudformation list-stacks --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE ROLLBACK_COMPLETE --query "StackSummaries[?starts_with(StackName, 'attendance-saas')].StackName" --output text 2>$null

if ($stacks) {
    Write-Host "  Found active stacks: $stacks" -ForegroundColor Red
    Write-Host "  Running cdk destroy..." -ForegroundColor Yellow
    Set-Location "$PSScriptRoot/../cdk"
    cdk destroy --all --force
} else {
    Write-Host "  All application stacks are destroyed." -ForegroundColor Green
}

# 2. Delete CDK Bootstrap Stack
Write-Host "`n[2/5] Deleting CDK Bootstrap Stack..." -ForegroundColor Yellow
$bootstrap = aws cloudformation describe-stacks --stack-name CDKToolkit --query "Stacks[0].StackStatus" --output text 2>$null
if ($bootstrap -eq "CREATE_COMPLETE" -or $bootstrap -eq "UPDATE_COMPLETE") {
    # Empty assets bucket first
    $bucket = aws cloudformation describe-stacks --stack-name CDKToolkit --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" --output text 2>$null
    if ($bucket) {
        Write-Host "  Emptying assets bucket: $bucket"
        aws s3 rm s3://$bucket --recursive
    }
    
    aws cloudformation delete-stack --stack-name CDKToolkit
    Write-Host "  Triggered deletion of CDKToolkit stack." -ForegroundColor Green
} else {
    Write-Host "  CDKToolkit stack not found." -ForegroundColor Green
}

# 3. Delete Secrets
Write-Host "`n[3/5] Deleting Secrets..." -ForegroundColor Yellow
$secrets = @(
    "/attendance-saas/dev/database/credentials",
    "/attendance-saas/prod/database/credentials",
    "/attendance-saas/prod/app/secrets"
)

foreach ($secret in $secrets) {
    Write-Host "  Deleting $secret..."
    aws secretsmanager delete-secret --secret-id $secret --force-delete-without-recovery --no-cli-pager 2>$null
}

# 4. Delete Log Groups
Write-Host "`n[4/5] Deleting Log Groups..." -ForegroundColor Yellow
$logGroups = aws logs describe-log-groups --query "logGroups[?starts_with(logGroupName, '/aws/')].logGroupName" --output text --no-cli-pager 2>$null

# Filter for our app logs
$appLogs = $logGroups -split "`t" | Where-Object { $_ -match "attendance-saas" }

foreach ($logGroup in $appLogs) {
    if ($logGroup) {
        Write-Host "  Deleting Log Group: $logGroup"
        aws logs delete-log-group --log-group-name $logGroup --no-cli-pager
    }
}

# 5. Check for Residual S3 Buckets
Write-Host "`n[5/5] Checking for residual S3 buckets..." -ForegroundColor Yellow
$buckets = aws s3 ls --query "Buckets[?starts_with(Name, 'attendance-saas')].Name" --output text 2>$null
if ($buckets) {
    $buckets = $buckets -split "`t"
    foreach ($bucket in $buckets) {
        if ($bucket) {
            Write-Host "  Emptying and deleting: $bucket" -ForegroundColor Red
            aws s3 rm s3://$bucket --recursive
            aws s3 rb s3://$bucket
        }
    }
} else {
    Write-Host "  No residual buckets found." -ForegroundColor Green
}

Write-Host "`n============================" -ForegroundColor Green
Write-Host "  CLEANUP COMPLETE" -ForegroundColor Green
Write-Host "============================" -ForegroundColor Green
