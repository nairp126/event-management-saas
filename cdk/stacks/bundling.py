"""
S3 Asset Bundling Utilities

Provides Docker bundling configurations for Python assets
that require C-library compilation (e.g., psycopg2).
"""

from aws_cdk import (
    BundlingOptions,
    BundlingOutput,
    DockerImage,
    aws_s3_assets as s3_assets,
)
from constructs import Construct


def create_python_asset_with_docker(
    scope: Construct,
    id: str,
    path: str,
    python_version: str = "3.11"
) -> s3_assets.Asset:
    """
    Create S3 asset with Docker bundling for Python with C-libraries.
    
    Uses AWS SAM build image which includes:
    - gcc, make, libpq-dev (for psycopg2)
    - All standard build tools
    
    Args:
        scope: CDK construct scope
        id: Construct ID
        path: Path to Python source directory
        python_version: Python version (3.9, 3.10, 3.11, 3.12)
    
    Returns:
        S3 Asset with bundled Python dependencies
    """
    
    return s3_assets.Asset(
        scope, id,
        path=path,
        bundling=BundlingOptions(
            # AWS SAM build image has all build tools pre-installed
            image=DockerImage.from_registry(
                f"public.ecr.aws/sam/build-python{python_version}:latest"
            ),
            command=[
                "bash", "-c",
                # Install dependencies to /asset-output
                "pip install -r requirements.txt -t /asset-output && "
                # Copy source code
                "cp -r . /asset-output && "
                # Remove unnecessary files
                "find /asset-output -type d -name '__pycache__' -exec rm -rf {} + && "
                "find /asset-output -type f -name '*.pyc' -delete"
            ],
            # Run as root for package installation
            user="root",
            # Output is a directory
            output_type=BundlingOutput.NOT_ARCHIVED
        )
    )


def create_backend_asset(scope: Construct, backend_path: str) -> s3_assets.Asset:
    """
    Create bundled asset for the FastAPI backend.
    
    Specifically handles:
    - psycopg2-binary or psycopg[binary] compilation
    - asyncpg for async PostgreSQL
    - redis client
    - All other Python dependencies
    
    Args:
        scope: CDK construct scope
        backend_path: Path to backend directory (e.g., "../backend")
    
    Returns:
        S3 Asset with fully bundled backend
    """
    
    return s3_assets.Asset(
        scope, "BackendAsset",
        path=backend_path,
        bundling=BundlingOptions(
            image=DockerImage.from_registry(
                "public.ecr.aws/sam/build-python3.11:latest"
            ),
            command=[
                "bash", "-c",
                # Install with compilation for C-libraries
                "pip install --no-cache-dir -r requirements.txt -t /asset-output && "
                # Copy application code
                "cp -r app /asset-output/app && "
                "cp -r alembic /asset-output/alembic 2>/dev/null || true && "
                "cp alembic.ini /asset-output/ 2>/dev/null || true && "
                "cp main.py /asset-output/ 2>/dev/null || true && "
                # Create startup script
                "echo '#!/bin/bash' > /asset-output/start.sh && "
                "echo 'cd /opt/app && uvicorn main:app --host 0.0.0.0 --port 8000' >> /asset-output/start.sh && "
                "chmod +x /asset-output/start.sh"
            ],
            user="root",
            output_type=BundlingOutput.NOT_ARCHIVED
        )
    )


# Example usage in compute_stack.py:
#
# from .bundling import create_backend_asset
#
# backend_asset = create_backend_asset(self, "../backend")
#
# # Use in UserData to download and extract
# user_data.add_commands(
#     f"aws s3 cp s3://{backend_asset.s3_bucket_name}/{backend_asset.s3_object_key} /tmp/backend.zip",
#     "unzip /tmp/backend.zip -d /opt/app"
# )
