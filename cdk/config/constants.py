"""Application constants and configuration."""

# Application
APP_NAME = "attendance-saas"
APP_VERSION = "1.0.0"

# Networking
VPC_CIDR = "10.0.0.0/16"
PUBLIC_SUBNET_CIDRS = ["10.0.1.0/24", "10.0.2.0/24"]
PRIVATE_SUBNET_CIDRS = ["10.0.10.0/24", "10.0.11.0/24"]
DATABASE_SUBNET_CIDRS = ["10.0.20.0/24", "10.0.21.0/24"]

# Ports
APP_PORT = 8000
POSTGRES_PORT = 5432
REDIS_PORT = 6379

# S3 Bucket Names (will be made unique with account/region)
STATIC_BUCKET_NAME = f"{APP_NAME}-static"
TICKETS_BUCKET_NAME = f"{APP_NAME}-tickets"
REPORTS_BUCKET_NAME = f"{APP_NAME}-reports"

# SQS Queue Names
TICKET_GENERATION_QUEUE = f"{APP_NAME}-ticket-generation"
OFFLINE_SYNC_QUEUE = f"{APP_NAME}-offline-sync"

# Database
DEFAULT_DATABASE_NAME = "attendancesaasdb"

# CloudWatch Log Groups
API_LOG_GROUP = f"/aws/ecs/{APP_NAME}-api"
WORKER_LOG_GROUP = f"/aws/ecs/{APP_NAME}-worker"