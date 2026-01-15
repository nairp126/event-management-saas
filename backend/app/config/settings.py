"""
Application settings and configuration management.

This module handles all application configuration using Pydantic settings
with support for environment variables and AWS Parameter Store.
"""

import os
import secrets
from typing import List, Optional, Union
from functools import lru_cache


from pydantic_settings import BaseSettings
from pydantic import Field, field_validator

import boto3
from botocore.exceptions import ClientError


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    # Application Info
    PROJECT_NAME: str = "Event Management SaaS API"
    PROJECT_DESCRIPTION: str = "Multi-tenant event management and QR attendance tracking platform"
    VERSION: str = "1.0.0"
    
    # Environment
    ENVIRONMENT: str = Field(default="development", env="NODE_ENV")
    DEBUG: bool = Field(default=True, env="DEBUG")
    
    # API Configuration
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    
    # Security
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ALGORITHM: str = "HS256"
    
    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:3001", "http://localhost:5173"],
        env="CORS_ORIGINS"
    )
    ALLOWED_HOSTS: List[str] = Field(default=["*"], env="ALLOWED_HOSTS")
    
    # Database
    DATABASE_URL: Optional[str] = Field(default=None, env="DATABASE_URL")
    DATABASE_HOST: Optional[str] = Field(default=None, env="DATABASE_HOST")
    DATABASE_PORT: int = Field(default=5432, env="DATABASE_PORT")
    DATABASE_USER: Optional[str] = Field(default=None, env="DATABASE_USER")
    DATABASE_PASSWORD: Optional[str] = Field(default=None, env="DATABASE_PASSWORD")
    DATABASE_NAME: Optional[str] = Field(default=None, env="DATABASE_NAME")
    DATABASE_ECHO: bool = False
    
    # Redis
    REDIS_URL: Optional[str] = Field(default=None, env="REDIS_URL")
    REDIS_HOST: Optional[str] = Field(default=None, env="REDIS_HOST")
    REDIS_PORT: int = Field(default=6379, env="REDIS_PORT")
    REDIS_DB: int = Field(default=0, env="REDIS_DB")
    
    # AWS Configuration
    AWS_REGION: str = Field(default="us-east-1", env="AWS_REGION")
    AWS_ACCOUNT_ID: Optional[str] = Field(default=None, env="AWS_ACCOUNT_ID")
    
    # S3 Configuration
    S3_STATIC_BUCKET: Optional[str] = Field(default=None, env="S3_STATIC_BUCKET")
    S3_TICKETS_BUCKET: Optional[str] = Field(default=None, env="S3_TICKETS_BUCKET")
    S3_REPORTS_BUCKET: Optional[str] = Field(default=None, env="S3_REPORTS_BUCKET")
    
    # SQS Configuration
    SQS_TICKET_QUEUE_URL: Optional[str] = Field(default=None, env="SQS_TICKET_QUEUE_URL")
    SQS_EMAIL_QUEUE_URL: Optional[str] = Field(default=None, env="SQS_EMAIL_QUEUE_URL")
    SQS_OFFLINE_SYNC_QUEUE_URL: Optional[str] = Field(default=None, env="SQS_OFFLINE_SYNC_QUEUE_URL")
    
    # SES Configuration
    SES_FROM_EMAIL: str = Field(default="noreply@yourdomain.com", env="SES_FROM_EMAIL")
    SES_CONFIGURATION_SET: Optional[str] = Field(default=None, env="SES_CONFIGURATION_SET")
    
    # Cognito Configuration
    COGNITO_USER_POOL_ID: Optional[str] = Field(default=None, env="COGNITO_USER_POOL_ID")
    COGNITO_APP_CLIENT_ID: Optional[str] = Field(default=None, env="COGNITO_APP_CLIENT_ID")
    COGNITO_REGION: str = Field(default="us-east-1", env="COGNITO_REGION")
    COGNITO_DOMAIN: Optional[str] = Field(default=None, env="COGNITO_DOMAIN")
    
    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = Field(default=100, env="RATE_LIMIT_REQUESTS")
    RATE_LIMIT_WINDOW: int = Field(default=60, env="RATE_LIMIT_WINDOW")  # seconds
    
    # File Upload
    MAX_FILE_SIZE: int = Field(default=10 * 1024 * 1024, env="MAX_FILE_SIZE")  # 10MB
    ALLOWED_FILE_EXTENSIONS: List[str] = Field(
        default=[".jpg", ".jpeg", ".png", ".gif", ".pdf", ".csv"],
        env="ALLOWED_FILE_EXTENSIONS"
    )
    
    # Pagination
    DEFAULT_PAGE_SIZE: int = Field(default=20, env="DEFAULT_PAGE_SIZE")
    MAX_PAGE_SIZE: int = Field(default=100, env="MAX_PAGE_SIZE")
    
    # Logging
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_FORMAT: str = Field(default="JSON", env="LOG_FORMAT")  # JSON or TEXT
    
    # Metrics and Monitoring
    ENABLE_METRICS: bool = Field(default=True, env="ENABLE_METRICS")
    ENABLE_TRACING: bool = Field(default=False, env="ENABLE_TRACING")
    
    # Background Jobs
    CELERY_BROKER_URL: Optional[str] = Field(default=None, env="CELERY_BROKER_URL")
    CELERY_RESULT_BACKEND: Optional[str] = Field(default=None, env="CELERY_RESULT_BACKEND")
    
    # Feature Flags
    ENABLE_OFFLINE_MODE: bool = Field(default=True, env="ENABLE_OFFLINE_MODE")
    ENABLE_EMAIL_NOTIFICATIONS: bool = Field(default=True, env="ENABLE_EMAIL_NOTIFICATIONS")
    ENABLE_SMS_NOTIFICATIONS: bool = Field(default=False, env="ENABLE_SMS_NOTIFICATIONS")
    ENABLE_PUSH_NOTIFICATIONS: bool = Field(default=False, env="ENABLE_PUSH_NOTIFICATIONS")
    
    # Multi-tenancy
    TENANT_ISOLATION_LEVEL: str = Field(default="organization", env="TENANT_ISOLATION_LEVEL")  # organization or database
    
    # Business Logic
    MAX_EVENTS_PER_ORGANIZATION: int = Field(default=100, env="MAX_EVENTS_PER_ORGANIZATION")
    MAX_ATTENDEES_PER_EVENT: int = Field(default=10000, env="MAX_ATTENDEES_PER_EVENT")
    TICKET_EXPIRY_HOURS: int = Field(default=24, env="TICKET_EXPIRY_HOURS")
    
    # Internal Ops
    INTERNAL_API_KEY: str = Field(default="change-me-in-prod", env="INTERNAL_API_KEY")
    
    class Config:
        extra = "allow"
        # Try multiple .env locations: production path first, then relative for local dev
        env_file = ("/opt/attendance-saas/.env", ".env", "../.env")
        case_sensitive = True
        
    @field_validator("CORS_ORIGINS",mode="before")
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, str) and v.startswith("["):
            # Parse JSON array string from environment variable
            import json
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return v
        elif isinstance(v, list):
            return v
        raise ValueError(v)
    
    @field_validator("ALLOWED_HOSTS", mode="before")
    def assemble_allowed_hosts(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    @field_validator("ALLOWED_FILE_EXTENSIONS", mode="before")
    def assemble_file_extensions(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)
    
    def get_database_url(self) -> str:
        """Get database URL, building from components if needed."""
        if self.DATABASE_URL:
            # Ensure we're using psycopg3 driver
            url = self.DATABASE_URL
            if url.startswith("postgresql://"):
                url = url.replace("postgresql://", "postgresql+psycopg://", 1)
            return url
        
        if all([self.DATABASE_HOST, self.DATABASE_USER, self.DATABASE_PASSWORD, self.DATABASE_NAME]):
            return f"postgresql+psycopg://{self.DATABASE_USER}:{self.DATABASE_PASSWORD}@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
        
        # Provide detailed error message about what's missing
        missing = []
        if not self.DATABASE_HOST:
            missing.append("DATABASE_HOST")
        if not self.DATABASE_USER:
            missing.append("DATABASE_USER")
        if not self.DATABASE_PASSWORD:
            missing.append("DATABASE_PASSWORD")
        if not self.DATABASE_NAME:
            missing.append("DATABASE_NAME")
        
        raise ValueError(f"Database configuration is incomplete. Missing: {', '.join(missing)}. "
                        f"Set DATABASE_URL or provide all individual components.")
    
    def get_redis_url(self) -> str:
        """Get Redis URL, building from components if needed."""
        if self.REDIS_URL:
            return self.REDIS_URL
        
        if self.REDIS_HOST:
            return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        
        raise ValueError("Redis configuration is incomplete")
    
    def load_aws_parameters(self) -> None:
        """Load configuration from AWS Parameter Store."""
        if self.ENVIRONMENT in ["production", "staging"]:
            try:
                ssm = boto3.client("ssm", region_name=self.AWS_REGION)
                
                # Define parameter mappings
                parameter_mappings = {
                    f"/attendance-saas/{self.ENVIRONMENT}/database/host": "DATABASE_HOST",
                    f"/attendance-saas/{self.ENVIRONMENT}/database/port": "DATABASE_PORT", 
                    f"/attendance-saas/{self.ENVIRONMENT}/database/name": "DATABASE_NAME",
                    f"/attendance-saas/{self.ENVIRONMENT}/redis/endpoint": "REDIS_HOST",
                    f"/attendance-saas/{self.ENVIRONMENT}/queues/ticket-generation/url": "SQS_TICKET_QUEUE_URL",
                    f"/attendance-saas/{self.ENVIRONMENT}/queues/email/url": "SQS_EMAIL_QUEUE_URL",
                    f"/attendance-saas/{self.ENVIRONMENT}/queues/offline-sync/url": "SQS_OFFLINE_SYNC_QUEUE_URL",
                    f"/attendance-saas/{self.ENVIRONMENT}/ses/configuration-set": "SES_CONFIGURATION_SET",
                }
                
                # Get all parameters at once
                parameter_names = list(parameter_mappings.keys())
                
                try:
                    response = ssm.get_parameters(
                        Names=parameter_names,
                        WithDecryption=True
                    )
                    
                    # Update settings with retrieved parameters
                    for param in response.get("Parameters", []):
                        param_name = param["Name"]
                        param_value = param["Value"]
                        setting_name = parameter_mappings.get(param_name)
                        
                        if setting_name:
                            # Handle special cases
                            if setting_name == "DATABASE_PORT":
                                setattr(self, setting_name, int(param_value))
                            elif setting_name == "REDIS_HOST":
                                # Redis endpoint comes as host:port, extract host
                                setattr(self, setting_name, param_value.split(":")[0])
                                if ":" in param_value:
                                    setattr(self, "REDIS_PORT", int(param_value.split(":")[1]))
                            else:
                                setattr(self, setting_name, param_value)
                    
                    # Handle missing parameters
                    missing_params = [param for param in parameter_names if param not in [p["Name"] for p in response.get("Parameters", [])]]
                    if missing_params:
                        print(f"Warning: Missing parameters in Parameter Store: {missing_params}")
                
                except ClientError as e:
                    print(f"Error loading parameters from Parameter Store: {e}")
                    
            except Exception as e:
                print(f"Failed to initialize AWS clients: {e}")
    
    def load_secrets(self) -> None:
        """Load sensitive configuration from AWS Secrets Manager."""
        if self.ENVIRONMENT in ["production", "staging"]:
            try:
                secrets_client = boto3.client("secretsmanager", region_name=self.AWS_REGION)
                
                # Load database credentials
                try:
                    db_secret_response = secrets_client.get_secret_value(
                        SecretId=f"/attendance-saas/{self.ENVIRONMENT}/database/credentials"
                    )
                    
                    import json
                    db_credentials = json.loads(db_secret_response["SecretString"])
                    
                    self.DATABASE_USER = db_credentials.get("username")
                    self.DATABASE_PASSWORD = db_credentials.get("password")
                    
                except ClientError as e:
                    print(f"Error loading database credentials: {e}")
                
                # Load Redis credentials (for production)
                if self.ENVIRONMENT == "production":
                    try:
                        redis_secret_response = secrets_client.get_secret_value(
                            SecretId=f"/attendance-saas/{self.ENVIRONMENT}/redis/credentials"
                        )
                        
                        redis_credentials = json.loads(redis_secret_response["SecretString"])
                        auth_token = redis_credentials.get("auth_token")
                        
                        if auth_token and self.REDIS_HOST:
                            # Update Redis URL with auth token
                            self.REDIS_URL = f"redis://:{auth_token}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
                            
                    except ClientError as e:
                        print(f"Error loading Redis credentials: {e}")
                
            except Exception as e:
                print(f"Failed to load secrets: {e}")
    
    def setup_celery_urls(self) -> None:
        """Set up Celery broker and result backend URLs."""
        if not self.CELERY_BROKER_URL:
            self.CELERY_BROKER_URL = self.get_redis_url()
        
        if not self.CELERY_RESULT_BACKEND:
            self.CELERY_RESULT_BACKEND = self.get_redis_url()
    
    def validate_configuration(self) -> None:
        """Validate that all required configuration is present."""
        required_for_production = [
            "DATABASE_HOST",
            "DATABASE_USER", 
            "DATABASE_PASSWORD",
            "DATABASE_NAME",
            "REDIS_HOST",
            "S3_STATIC_BUCKET",
            "S3_TICKETS_BUCKET",
            "COGNITO_USER_POOL_ID",
            "COGNITO_APP_CLIENT_ID"
        ]
        
        if self.ENVIRONMENT == "production":
            missing = [attr for attr in required_for_production if not getattr(self, attr)]
            if missing:
                raise ValueError(f"Missing required configuration for production: {missing}")
    
    def get_s3_bucket_names(self) -> dict:
        """Get all S3 bucket names as a dictionary."""
        return {
            "static": self.S3_STATIC_BUCKET,
            "tickets": self.S3_TICKETS_BUCKET,
            "reports": self.S3_REPORTS_BUCKET
        }
    
    def get_sqs_queue_urls(self) -> dict:
        """Get all SQS queue URLs as a dictionary."""
        return {
            "ticket_generation": self.SQS_TICKET_QUEUE_URL,
            "email": self.SQS_EMAIL_QUEUE_URL,
            "offline_sync": self.SQS_OFFLINE_SYNC_QUEUE_URL
        }
    
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.ENVIRONMENT == "development"
    
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.ENVIRONMENT == "production"
    
    def is_testing(self) -> bool:
        """Check if running in testing mode."""
        return self.ENVIRONMENT == "testing"


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached application settings.
    
    This function creates and caches a Settings instance, loading configuration
    from environment variables and AWS services if needed.
    
    Returns:
        Settings: Application settings instance
    """
    settings = Settings()
    
    # Load configuration from AWS services
    try:
        settings.load_aws_parameters()
        settings.load_secrets()
        settings.setup_celery_urls()
        settings.validate_configuration()
    except Exception as e:
        print(f"Warning: Error loading AWS configuration: {e}")
        if settings.is_production():
            raise
    
    return settings


# Global settings instance
settings = get_settings()


# Development helper functions
def print_settings():
    """Print current settings (excluding sensitive information)."""
    settings_dict = settings.dict()
    
    # Mask sensitive fields
    sensitive_fields = [
        "SECRET_KEY", "DATABASE_PASSWORD", "DATABASE_URL", 
        "REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"
    ]
    
    for field in sensitive_fields:
        if field in settings_dict and settings_dict[field]:
            settings_dict[field] = "***MASKED***"
    
    import json
    print(json.dumps(settings_dict, indent=2, default=str))


def validate_aws_connectivity():
    """Validate AWS service connectivity."""
    import boto3
    from botocore.exceptions import ClientError, NoCredentialsError
    
    results = {}
    
    try:
        # Test S3 connectivity
        s3 = boto3.client("s3", region_name=settings.AWS_REGION)
        s3.list_buckets()
        results["s3"] = "✓ Connected"
    except (ClientError, NoCredentialsError) as e:
        results["s3"] = f"✗ Error: {e}"
    
    try:
        # Test SQS connectivity
        sqs = boto3.client("sqs", region_name=settings.AWS_REGION)
        sqs.list_queues()
        results["sqs"] = "✓ Connected"
    except (ClientError, NoCredentialsError) as e:
        results["sqs"] = f"✗ Error: {e}"
    
    try:
        # Test SES connectivity
        ses = boto3.client("ses", region_name=settings.AWS_REGION)
        ses.get_account_sending_enabled()
        results["ses"] = "✓ Connected"
    except (ClientError, NoCredentialsError) as e:
        results["ses"] = f"✗ Error: {e}"
    
    try:
        # Test Cognito connectivity
        cognito = boto3.client("cognito-idp", region_name=settings.COGNITO_REGION)
        if settings.COGNITO_USER_POOL_ID:
            cognito.describe_user_pool(UserPoolId=settings.COGNITO_USER_POOL_ID)
            results["cognito"] = "✓ Connected"
        else:
            results["cognito"] = "⚠ No User Pool ID configured"
    except (ClientError, NoCredentialsError) as e:
        results["cognito"] = f"✗ Error: {e}"
    
    return results


if __name__ == "__main__":
    # CLI for testing configuration
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "print":
            print_settings()
        elif command == "validate":
            try:
                settings.validate_configuration()
                print("✓ Configuration validation passed")
            except ValueError as e:
                print(f"✗ Configuration validation failed: {e}")
        elif command == "test-aws":
            results = validate_aws_connectivity()
            print("AWS Connectivity Test Results:")
            for service, result in results.items():
                print(f"  {service}: {result}")
        else:
            print("Usage: python settings.py [print|validate|test-aws]")
    else:
        print_settings()