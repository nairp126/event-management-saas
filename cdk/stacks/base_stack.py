"""Base stack class with common functionality."""

from constructs import Construct
from aws_cdk import (
    Stack,
    CfnOutput,
    Tags
)
from config.environments import EnvironmentConfig
from config.constants import APP_NAME


class BaseStack(Stack):
    """Base stack class that provides common functionality for all stacks."""
    
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        env_name: str,
        env_config: EnvironmentConfig,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        
        self.env_name = env_name
        self.env_config = env_config
        
        # Apply common tags
        self._apply_common_tags()
    
    def _apply_common_tags(self) -> None:
        """Apply common tags to all resources in this stack."""
        common_tags = {
            "Project": APP_NAME,
            "Environment": self.env_name,
            "ManagedBy": "CDK",
            "Stack": self.stack_name
        }
        
        # Add environment-specific tags
        if self.env_config.tags:
            common_tags.update(self.env_config.tags)
        
        # Apply tags to the entire stack
        for key, value in common_tags.items():
            Tags.of(self).add(key, value)
    
    def create_output(self, key: str, value: str, description: str = None) -> CfnOutput:
        """Create a CloudFormation output with consistent naming."""
        output_id = f"{key}Output"
        
        if description is None:
            description = f"{key} for {self.stack_name}"
        
        return CfnOutput(
            self,
            output_id,
            value=value,
            description=description,
            export_name=f"{self.stack_name}-{key}"
        )
    
    def get_resource_name(self, resource_type: str) -> str:
        """Generate a consistent resource name."""
        return f"{APP_NAME}-{resource_type}-{self.env_name}"
    
    def get_parameter_name(self, parameter_name: str) -> str:
        """Generate a consistent parameter name for SSM."""
        return f"/{APP_NAME}/{self.env_name}/{parameter_name}"
    
    def get_secret_name(self, secret_name: str) -> str:
        """Generate a consistent secret name for Secrets Manager."""
        return f"/{APP_NAME}/{self.env_name}/{secret_name}"