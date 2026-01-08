"""
AWS Secrets Manager Client for Runtime Secret Retrieval

This module provides utilities for fetching secrets from AWS Secrets Manager
at runtime, avoiding the need for .env files in the repository.

Usage in FastAPI settings:
    from app.config.aws_secrets import get_database_credentials, get_app_secrets
    
    db_creds = get_database_credentials()
    app_secrets = get_app_secrets()
"""

import json
import logging
from functools import lru_cache
from typing import Any, Optional

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def get_secret(secret_name: str, region_name: str = "ap-south-1") -> dict[str, Any]:
    """
    Retrieve a secret from AWS Secrets Manager.
    
    Args:
        secret_name: The name/ARN of the secret
        region_name: AWS region
    
    Returns:
        Dictionary containing the secret key-value pairs
    
    Raises:
        ClientError: If secret cannot be retrieved
    """
    client = boto3.client("secretsmanager", region_name=region_name)

    try:
        response = client.get_secret_value(SecretId=secret_name)
        
        # Parse the secret string as JSON
        if "SecretString" in response:
            return json.loads(response["SecretString"])
        else:
            # Binary secrets (unlikely for our use case)
            import base64
            return json.loads(base64.b64decode(response["SecretBinary"]))
            
    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        if error_code == "ResourceNotFoundException":
            logger.error(f"Secret '{secret_name}' not found")
        elif error_code == "InvalidRequestException":
            logger.error(f"Invalid request for secret '{secret_name}'")
        elif error_code == "InvalidParameterException":
            logger.error(f"Invalid parameter for secret '{secret_name}'")
        elif error_code == "DecryptionFailure":
            logger.error(f"Cannot decrypt secret '{secret_name}' - check KMS permissions")
        elif error_code == "InternalServiceError":
            logger.error("Internal service error from Secrets Manager")
        raise


@lru_cache(maxsize=1)
def get_database_credentials(
    app_name: str = "attendance-saas",
    env_name: str = "prod",
    region: str = "ap-south-1"
) -> dict[str, str]:
    """
    Get database credentials from Secrets Manager.
    
    Returns:
        Dictionary with keys: username, password, host, port, database
    
    Example:
        creds = get_database_credentials()
        DATABASE_URL = f"postgresql://{creds['username']}:{creds['password']}@{creds['host']}:{creds['port']}/{creds['database']}"
    """
    secret_name = f"/{app_name}/{env_name}/database/credentials"
    return get_secret(secret_name, region)


@lru_cache(maxsize=1)
def get_app_secrets(
    app_name: str = "attendance-saas",
    env_name: str = "prod",
    region: str = "ap-south-1"
) -> dict[str, str]:
    """
    Get application secrets from Secrets Manager.
    
    Returns:
        Dictionary with keys: jwt_secret, api_key
    """
    secret_name = f"/{app_name}/{env_name}/app/secrets"
    return get_secret(secret_name, region)


def build_database_url(
    app_name: str = "attendance-saas",
    env_name: str = "prod",
    region: str = "ap-south-1"
) -> str:
    """
    Build a complete PostgreSQL connection URL from secrets.
    
    Returns:
        PostgreSQL connection URL string
    """
    creds = get_database_credentials(app_name, env_name, region)
    return (
        f"postgresql://{creds['username']}:{creds['password']}"
        f"@{creds['host']}:{creds['port']}/{creds['database']}"
    )


def build_async_database_url(
    app_name: str = "attendance-saas",
    env_name: str = "prod",
    region: str = "ap-south-1"
) -> str:
    """
    Build an async PostgreSQL connection URL from secrets.
    
    Returns:
        Async PostgreSQL connection URL string (for asyncpg)
    """
    creds = get_database_credentials(app_name, env_name, region)
    return (
        f"postgresql+asyncpg://{creds['username']}:{creds['password']}"
        f"@{creds['host']}:{creds['port']}/{creds['database']}"
    )


# ===========================================
# Usage Example in settings.py
# ===========================================
"""
# In app/config/settings.py:

import os
from app.config.aws_secrets import get_database_credentials, get_app_secrets, build_database_url

# Determine environment
ENVIRONMENT = os.getenv("ENVIRONMENT", "prod")
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
APP_NAME = os.getenv("APP_NAME", "attendance-saas")

# Load secrets based on environment
if ENVIRONMENT in ["prod", "staging"]:
    # In AWS - use Secrets Manager
    db_creds = get_database_credentials(APP_NAME, ENVIRONMENT, AWS_REGION)
    app_secrets = get_app_secrets(APP_NAME, ENVIRONMENT, AWS_REGION)
    
    DATABASE_URL = build_database_url(APP_NAME, ENVIRONMENT, AWS_REGION)
    JWT_SECRET = app_secrets["jwt_secret"]
    API_KEY = app_secrets["api_key"]
else:
    # Local development - use .env
    from dotenv import load_dotenv
    load_dotenv()
    
    DATABASE_URL = os.getenv("DATABASE_URL")
    JWT_SECRET = os.getenv("JWT_SECRET")
    API_KEY = os.getenv("API_KEY")
"""
