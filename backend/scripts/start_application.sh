#!/bin/bash
set -e

echo "=== Starting application ==="

APP_DIR="/opt/attendance-saas/app"
AWS_REGION="${AWS_REGION:-ap-south-1}"
ENV_NAME="${ENV_NAME:-dev}"

# ALWAYS regenerate .env from AWS to ensure latest configuration
echo "Regenerating .env file from AWS configuration..."


# Fetch from Parameter Store
echo "Fetching from Parameter Store..."
DATABASE_HOST=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/database/host" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "localhost")
DATABASE_PORT=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/database/port" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "5432")
DATABASE_NAME=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/database/name" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "attendance_saas")
REDIS_ENDPOINT=$(aws ssm get-parameter --name "/attendance-saas/${ENV_NAME}/redis/endpoint" --query "Parameter.Value" --output text --region ${AWS_REGION} 2>/dev/null || echo "localhost:6379")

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

# Get AWS account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query "Account" --output text --region ${AWS_REGION} 2>/dev/null || echo "")

# Write environment file
echo "Creating .env file..."
cat > /opt/attendance-saas/.env << ENVEOF
# Environment
ENVIRONMENT=production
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
ENVEOF

chown appuser:appuser /opt/attendance-saas/.env
chmod 600 /opt/attendance-saas/.env
echo ".env file created successfully"

# Show what we're working with for debugging
echo "=== Deployment Debug Info ==="
echo "App directory contents:"
ls -la /opt/attendance-saas/app/ | head -20
echo "Venv bin contents:"
ls -la /opt/attendance-saas/venv/bin/ | head -10

# Update systemd service file to point to the new app location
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

# Reload systemd and start service
systemctl daemon-reload
systemctl enable attendance-saas
systemctl restart attendance-saas

# Give the service a moment to start
sleep 2

# Check if service started
echo "=== Service Status After Start ==="
systemctl status attendance-saas --no-pager || true

echo "=== Application started ==="
