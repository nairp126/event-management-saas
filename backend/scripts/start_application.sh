#!/bin/bash
set -e

echo "=============================================="
echo "=== Starting Application Deployment ==="
echo "=============================================="
echo "Timestamp: $(date)"
echo "Hostname: $(hostname)"
echo "User: $(whoami)"

APP_DIR="/opt/attendance-saas/app"
AWS_REGION="${AWS_REGION:-ap-south-1}"
ENV_NAME="${ENV_NAME:-dev}"

echo ""
echo "=== Configuration ==="
echo "APP_DIR: $APP_DIR"
echo "AWS_REGION: $AWS_REGION"
echo "ENV_NAME: $ENV_NAME"

# ALWAYS regenerate .env from AWS to ensure latest configuration
echo ""
echo "=== Fetching Configuration from AWS ==="

# Fetch from Parameter Store
echo "Fetching from Parameter Store..."
DATABASE_HOST=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/database/host" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "localhost")
DATABASE_PORT=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/database/port" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "5432")
DATABASE_NAME=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/database/name" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "attendance_saas")
REDIS_ENDPOINT=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/redis/endpoint" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "localhost:6379")

echo "  DATABASE_HOST: $DATABASE_HOST"
echo "  DATABASE_PORT: $DATABASE_PORT"
echo "  DATABASE_NAME: $DATABASE_NAME"
echo "  REDIS_ENDPOINT: $REDIS_ENDPOINT"

# Fetch S3 bucket names
S3_STATIC_BUCKET=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/buckets/static/name" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "")
S3_TICKETS_BUCKET=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/buckets/tickets/name" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "")

# Fetch Cognito config
COGNITO_USER_POOL_ID=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/cognito/user-pool-id" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "")
COGNITO_APP_CLIENT_ID=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/cognito/app-client-id" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "")

# Fetch SQS queue URL
SQS_TICKET_QUEUE_URL=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/queues/ticket-generation/url" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "")

# Fetch database credentials from Secrets Manager
echo "Fetching database credentials from Secrets Manager..."
DB_SECRET=$(aws secretsmanager get-secret-value --secret-id "/attendance-saas/${ENV_NAME}/database/credentials" --query "SecretString" --output text --region ${AWS_REGION} 2>/dev/null || echo "{}")
DATABASE_USER=$(echo "$DB_SECRET" | python3 -c "import sys, json; print(json.load(sys.stdin).get('username', 'postgres'))" 2>/dev/null || echo "postgres")
DATABASE_PASSWORD=$(echo "$DB_SECRET" | python3 -c "import sys, json; print(json.load(sys.stdin).get('password', ''))" 2>/dev/null || echo "")

echo "  DATABASE_USER: $DATABASE_USER"
echo "  DATABASE_PASSWORD: [HIDDEN - length: ${#DATABASE_PASSWORD}]"

# Get AWS account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query "Account" --output text --region ${AWS_REGION} 2>/dev/null || echo "")

# Fetch INTERNAL_API_KEY from Secrets Manager
echo "Fetching internal API key..."
INTERNAL_API_KEY=$(aws secretsmanager get-secret-value --secret-id "/attendance-saas/${ENV_NAME}/internal-api-key" --query "SecretString" --output text --region ${AWS_REGION} 2>/dev/null || echo "")
echo "  INTERNAL_API_KEY: [HIDDEN - length: ${#INTERNAL_API_KEY}]"

# Write environment file
echo ""
echo "=== Creating .env file ==="
cat > /opt/attendance-saas/.env << ENVEOF
# Environment - MUST match the SSM/Secrets path prefix (dev, staging, production)
ENVIRONMENT=${ENV_NAME}
DEBUG=false

# AWS Configuration
AWS_REGION=${AWS_REGION}
AWS_ACCOUNT_ID=${AWS_ACCOUNT_ID}

# Database Configuration
DATABASE_HOST=${DATABASE_HOST}
DATABASE_PORT=${DATABASE_PORT}
DATABASE_NAME=${DATABASE_NAME}
DATABASE_USER=${DATABASE_USER}
DATABASE_PASSWORD=${DATABASE_PASSWORD}

# Redis Configuration
REDIS_URL=redis://${REDIS_ENDPOINT}

# S3 Buckets
S3_STATIC_BUCKET=${S3_STATIC_BUCKET}
S3_TICKETS_BUCKET=${S3_TICKETS_BUCKET}

# SQS Queues
SQS_TICKET_QUEUE_URL=${SQS_TICKET_QUEUE_URL}

# Cognito
COGNITO_USER_POOL_ID=${COGNITO_USER_POOL_ID}
COGNITO_APP_CLIENT_ID=${COGNITO_APP_CLIENT_ID}
COGNITO_REGION=${AWS_REGION}

# CORS Configuration
CORS_ORIGINS=["http://localhost:3000", "http://localhost:3001", "http://localhost:5173"]

# Internal API Configuration (for Lambda-to-Backend communication)
INTERNAL_API_KEY=${INTERNAL_API_KEY}
ENVEOF

chown appuser:appuser /opt/attendance-saas/.env
chmod 600 /opt/attendance-saas/.env
echo ".env file created at /opt/attendance-saas/.env"

# Verify .env content (hide passwords)
echo ""
echo "=== .env file content (passwords hidden) ==="
grep -v PASSWORD /opt/attendance-saas/.env || true

echo ""
echo "=== Directory Structure ==="
echo "App directory (/opt/attendance-saas/app):"
ls -la /opt/attendance-saas/app/ 2>/dev/null | head -20 || echo "Directory not found!"
echo ""
echo "Venv bin (/opt/attendance-saas/venv/bin):"
ls -la /opt/attendance-saas/venv/bin/ 2>/dev/null | head -10 || echo "Venv not found!"

echo ""
echo "=== Python Environment Check ==="
echo "Python version:"
/opt/attendance-saas/venv/bin/python3 --version 2>&1 || echo "Python not found in venv!"
echo ""
echo "Testing Python import of app module:"
cd /opt/attendance-saas/app
/opt/attendance-saas/venv/bin/python3 -c "import app; print('SUCCESS: app module imported')" 2>&1 || echo "FAILED to import app module!"

echo ""
echo "=== Creating systemd service ==="
cat > /etc/systemd/system/attendance-saas.service << 'EOF'
[Unit]
Description=Attendance SaaS Application
After=network.target

[Service]
Type=exec
User=appuser
Group=appuser
WorkingDirectory=/opt/attendance-saas/app
Environment=PATH=/opt/attendance-saas/venv/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONPATH=/opt/attendance-saas/app
EnvironmentFile=/opt/attendance-saas/.env
ExecStart=/opt/attendance-saas/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=10

# Logging
StandardOutput=journal
StandardError=journal
SyslogIdentifier=attendance-saas

# Security
NoNewPrivileges=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF

echo "systemd service file created"

# Reload systemd and start service
echo ""
echo "=== Starting Service ==="
systemctl daemon-reload
systemctl enable attendance-saas
systemctl restart attendance-saas

# Give the service a moment to start
sleep 3

# Check if service started
echo ""
echo "=== Service Status After Start ==="
systemctl status attendance-saas --no-pager || true

echo ""
echo "=== Initial Journal Logs ==="
journalctl -u attendance-saas -n 30 --no-pager || true

echo ""
echo "=============================================="
echo "=== Application Start Script Completed ==="
echo "=============================================="
