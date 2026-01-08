# Complete Local Setup Script for Event Management SaaS
# Run this in PowerShell as Administrator

Write-Host "=====================================" -ForegroundColor Cyan
Write-Host "Event Management SaaS - Local Setup" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Check Prerequisites
Write-Host "Step 1: Checking Prerequisites..." -ForegroundColor Yellow
Write-Host ""

$prerequisites = @{
    "Python" = { python --version 2>&1 }
    "Node.js" = { node --version 2>&1 }
    "Docker" = { docker --version 2>&1 }
    "Git" = { git --version 2>&1 }
}

$missingPrereqs = @()
foreach ($tool in $prerequisites.Keys) {
    try {
        $version = & $prerequisites[$tool]
        Write-Host "✅ $tool installed: $version" -ForegroundColor Green
    } catch {
        Write-Host "❌ $tool not found" -ForegroundColor Red
        $missingPrereqs += $tool
    }
}

if ($missingPrereqs.Count -gt 0) {
    Write-Host ""
    Write-Host "Missing prerequisites: $($missingPrereqs -join ', ')" -ForegroundColor Red
    Write-Host "Please install missing tools before continuing." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Step 2: Setting Up Development Environment..." -ForegroundColor Yellow
Write-Host ""

# Get project root directory
$projectRoot = Get-Location
$backendPath = Join-Path $projectRoot "event-management-saas\backend"
$frontendPath = Join-Path $projectRoot "event-management-saas\frontend"

# Create directories if they don't exist
if (-not (Test-Path $backendPath)) {
    Write-Host "❌ Backend directory not found at: $backendPath" -ForegroundColor Red
    Write-Host "Please run this script from your project root directory." -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $frontendPath)) {
    Write-Host "❌ Frontend directory not found at: $frontendPath" -ForegroundColor Red
    Write-Host "Please run this script from your project root directory." -ForegroundColor Red
    exit 1
}

# Step 3: Set Up Docker Services
Write-Host "Step 3: Starting Docker Services (PostgreSQL & Redis)..." -ForegroundColor Yellow
Write-Host ""

# Create docker-compose.yml if it doesn't exist
$dockerComposePath = Join-Path $projectRoot "docker-compose.yml"
if (-not (Test-Path $dockerComposePath)) {
    Write-Host "Creating docker-compose.yml..." -ForegroundColor Cyan
    
    $dockerComposeContent = @"
version: '3.8'

services:
  postgres:
    image: postgres:15
    container_name: eventmaster-postgres
    environment:
      POSTGRES_DB: eventmaster_dev
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: devpassword
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 10s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    container_name: eventmaster-redis
    ports:
      - "6379:6379"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  postgres_data:
"@
    
    $dockerComposeContent | Out-File -FilePath $dockerComposePath -Encoding UTF8
    Write-Host "✅ Created docker-compose.yml" -ForegroundColor Green
}

# Start Docker services
Write-Host "Starting Docker containers..." -ForegroundColor Cyan
docker-compose up -d

# Wait for services to be ready
Write-Host "Waiting for services to be ready..." -ForegroundColor Cyan
Start-Sleep -Seconds 10

# Check if services are running
$postgresRunning = docker ps --filter "name=eventmaster-postgres" --filter "status=running" --quiet
$redisRunning = docker ps --filter "name=eventmaster-redis" --filter "status=running" --quiet

if ($postgresRunning -and $redisRunning) {
    Write-Host "✅ PostgreSQL and Redis are running" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to start Docker services" -ForegroundColor Red
    Write-Host "Please check Docker Desktop is running and try again." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Step 4: Setting Up Backend..." -ForegroundColor Yellow
Write-Host ""

# Navigate to backend directory
Set-Location $backendPath

# Create virtual environment if it doesn't exist
if (-not (Test-Path "venv")) {
    Write-Host "Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv venv
    Write-Host "✅ Virtual environment created" -ForegroundColor Green
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Cyan
& "venv\Scripts\Activate.ps1"

# Upgrade pip
Write-Host "Upgrading pip..." -ForegroundColor Cyan
python -m pip install --upgrade pip --quiet

# Install dependencies
Write-Host "Installing backend dependencies..." -ForegroundColor Cyan
if (Test-Path "requirements.txt") {
    pip install -r requirements.txt --quiet
    Write-Host "✅ Backend dependencies installed" -ForegroundColor Green
} else {
    Write-Host "❌ requirements.txt not found" -ForegroundColor Red
    exit 1
}

# Create .env file if it doesn't exist
$envPath = Join-Path $backendPath ".env"
if (-not (Test-Path $envPath)) {
    Write-Host "Creating .env file..." -ForegroundColor Cyan
    
    $envContent = @"
# Application Configuration
DEBUG=True
SECRET_KEY=your-super-secret-key-change-in-production-$(Get-Random)
API_V1_PREFIX=/api/v1
PROJECT_NAME=EventMaster

# Database Configuration
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_USER=postgres
DATABASE_PASSWORD=devpassword
DATABASE_NAME=eventmaster_dev
DATABASE_URL=postgresql://postgres:devpassword@localhost:5432/eventmaster_dev

# Redis Configuration
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_URL=redis://localhost:6379

# AWS Configuration (Local Development - Not Required)
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=test-key
AWS_SECRET_ACCESS_KEY=test-secret

# S3 Buckets (Local Development)
S3_STATIC_BUCKET=eventmaster-static-local
S3_TICKETS_BUCKET=eventmaster-tickets-local
S3_REPORTS_BUCKET=eventmaster-reports-local

# Cognito Configuration (Local Development - Mock)
COGNITO_USER_POOL_ID=local-pool
COGNITO_APP_CLIENT_ID=local-client
COGNITO_REGION=us-east-1

# Email Configuration (Local Development)
SES_FROM_EMAIL=noreply@localhost
EMAIL_ENABLED=False

# JWT Configuration
JWT_SECRET_KEY=jwt-secret-key-$(Get-Random)
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# CORS Configuration
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# Application Settings
ITEMS_PER_PAGE=20
MAX_UPLOAD_SIZE=10485760
ALLOWED_EXTENSIONS=.jpg,.jpeg,.png,.pdf,.csv,.xlsx
"@
    
    $envContent | Out-File -FilePath $envPath -Encoding UTF8
    Write-Host "✅ Created .env file" -ForegroundColor Green
}

# Initialize database
Write-Host "Initializing database..." -ForegroundColor Cyan
try {
    python -c @"
from app.db.session import engine, Base
from app.models import user, event, ticket

print('Creating database tables...')
Base.metadata.create_all(bind=engine)
print('✅ Database tables created successfully')
"@
    Write-Host "✅ Database initialized" -ForegroundColor Green
} catch {
    Write-Host "⚠️ Database initialization had issues, but continuing..." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Step 5: Setting Up Frontend..." -ForegroundColor Yellow
Write-Host ""

# Navigate to frontend directory
Set-Location $frontendPath

# Create .env.local file if it doesn't exist
$frontendEnvPath = Join-Path $frontendPath ".env.local"
if (-not (Test-Path $frontendEnvPath)) {
    Write-Host "Creating frontend .env.local file..." -ForegroundColor Cyan
    
    $frontendEnvContent = @"
# Backend API Configuration
REACT_APP_API_URL=http://localhost:8000/api/v1
REACT_APP_WS_URL=ws://localhost:8000/ws

# AWS Cognito Configuration (Local Development - Mock)
REACT_APP_AWS_REGION=us-east-1
REACT_APP_COGNITO_USER_POOL_ID=local-pool
REACT_APP_COGNITO_USER_POOL_CLIENT_ID=local-client

# App Configuration
REACT_APP_APP_NAME=EventMaster
REACT_APP_VERSION=1.0.0
REACT_APP_ENVIRONMENT=development

# Feature Flags
REACT_APP_ENABLE_ANALYTICS=false
REACT_APP_ENABLE_OFFLINE_MODE=true
REACT_APP_ENABLE_QR_SCANNER=true
REACT_APP_ENABLE_PUSH_NOTIFICATIONS=false

# Development Settings
REACT_APP_DEBUG=true
"@
    
    $frontendEnvContent | Out-File -FilePath $frontendEnvPath -Encoding UTF8
    Write-Host "✅ Created frontend .env.local file" -ForegroundColor Green
}

# Install frontend dependencies
Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
if (Test-Path "package.json") {
    npm install
    Write-Host "✅ Frontend dependencies installed" -ForegroundColor Green
} else {
    Write-Host "❌ package.json not found" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "=====================================" -ForegroundColor Green
Write-Host "✅ Setup Complete!" -ForegroundColor Green
Write-Host "=====================================" -ForegroundColor Green
Write-Host ""

Write-Host "To start the application:" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. Start Backend API (in a new terminal):" -ForegroundColor Yellow
Write-Host "   cd $backendPath" -ForegroundColor White
Write-Host "   venv\Scripts\activate" -ForegroundColor White
Write-Host "   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000" -ForegroundColor White
Write-Host ""
Write-Host "2. Start Frontend (in another new terminal):" -ForegroundColor Yellow
Write-Host "   cd $frontendPath" -ForegroundColor White
Write-Host "   npm start" -ForegroundColor White
Write-Host ""
Write-Host "3. Access the application:" -ForegroundColor Yellow
Write-Host "   Frontend:  http://localhost:3000" -ForegroundColor White
Write-Host "   Backend:   http://localhost:8000" -ForegroundColor White
Write-Host "   API Docs:  http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "4. Default test credentials:" -ForegroundColor Yellow
Write-Host "   Email: admin@example.com" -ForegroundColor White
Write-Host "   Password: Admin@123" -ForegroundColor White
Write-Host ""

# Return to project root
Set-Location $projectRoot

Write-Host "Press any key to continue..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")