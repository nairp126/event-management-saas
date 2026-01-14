"""Environment-specific configuration for CDK stacks."""

from dataclasses import dataclass
from typing import Dict, Any
import os

@dataclass
class EnvironmentConfig:
    """Configuration for a specific environment."""
    account: str
    region: str
    
    # Compute
    ec2_instance_type: str = "t3.medium"
    ec2_min_capacity: int = 2
    ec2_desired_capacity: int = 3
    ec2_max_capacity: int = 6
    
    # Database
    rds_instance_class: str = "db.t3.medium"
    rds_allocated_storage: int = 100
    rds_backup_retention_days: int = 7
    redis_node_type: str = "cache.t3.small"
    
    # Storage
    s3_lifecycle_days: int = 365
    
    # Security
    enable_deletion_protection: bool = True
    
    # Monitoring
    enable_detailed_monitoring: bool = True
    
    # Tags
    tags: Dict[str, str] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = {
                "Project": "AttendanceSaaS",
                "Environment": self.get_env_name(),
                "ManagedBy": "CDK"
            }
    
    def get_env_name(self) -> str:
        """Get environment name from account ID."""
        env_mapping = {
            "111111111111": "dev",
            "222222222222": "prod"
        }
        return env_mapping.get(self.account, "unknown")

# Environment configurations
ENVIRONMENTS = {
    "dev": EnvironmentConfig(
        account="115795545064",
        #account="120569617989",

        region="ap-south-1",
        ec2_instance_type="t3.small",
        ec2_min_capacity=1,
        ec2_desired_capacity=2,
        ec2_max_capacity=4,
        rds_instance_class="t3.micro",
        rds_allocated_storage=20,
        rds_backup_retention_days=1,
        redis_node_type="cache.t3.micro",
        enable_deletion_protection=False,
        enable_detailed_monitoring=False
    ),
    "staging": EnvironmentConfig(
        account="111111111111",
        region="us-east-1",
        ec2_instance_type="t3.medium",
        rds_instance_class="db.t3.small"
    ),
    "prod": EnvironmentConfig(
        account="222222222222",
        region="us-east-1",
        ec2_instance_type="t3.large",
        ec2_min_capacity=3,
        ec2_desired_capacity=6,
        ec2_max_capacity=12,
        rds_instance_class="db.t3.large",
        rds_allocated_storage=500,
        rds_backup_retention_days=30,
        redis_node_type="cache.t3.medium"
    )
}

def get_environment_config(env_name: str) -> EnvironmentConfig:
    """Get configuration for specified environment."""
    if env_name not in ENVIRONMENTS:
        raise ValueError(f"Unknown environment: {env_name}")
    return ENVIRONMENTS[env_name]

def get_current_environment() -> str:
    """Get current environment from CDK context or environment variable."""
    return os.environ.get("CDK_ENV", "dev")