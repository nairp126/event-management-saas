#!/usr/bin/env python3
"""
Event Management SaaS CDK Application

This CDK app deploys a multi-tenant Event Management and QR Attendance SaaS
platform with the following components:
- Multi-AZ VPC with public, private, and database subnets
- Cognito for authentication and authorization
- RDS PostgreSQL for primary data storage
- ElastiCache Redis for caching and rate limiting
- S3 buckets for static assets, tickets, and reports
- EC2 Auto Scaling Group with Application Load Balancer
- SQS for async job processing
- SES for email delivery
- CloudWatch for monitoring and alerting
"""

import os
#from constructs import Construct
from aws_cdk import (
    App,
    Stack,
    Environment,
    Tags,
    CfnOutput,
    Duration,
    RemovalPolicy,
    aws_ec2 as ec2,
    aws_ecs as ecs,
    aws_ecs_patterns as ecs_patterns,
    aws_rds as rds,
    aws_elasticache as elasticache,
    aws_s3 as s3,
    aws_s3_deployment as s3_deployment,
    aws_cloudfront as cloudfront,
    aws_cognito as cognito,
    aws_sqs as sqs,
    aws_ses as ses,
    aws_sns as sns,
    aws_iam as iam,
    aws_secretsmanager as secretsmanager,
    aws_ssm as ssm,
    aws_cloudwatch as cloudwatch,
    aws_logs as logs,
    aws_elasticloadbalancingv2 as elbv2,
    aws_autoscaling as autoscaling
)

from config.environments import get_environment_config, get_current_environment
from config.constants import APP_NAME

# Import stacks
from stacks.network_stack import NetworkStack
from stacks.identity_stack import IdentityStack
from stacks.storage_stack import StorageStack
from stacks.data_stack import DataStack
from stacks.compute_stack import ComputeStack
from stacks.messaging_stack import MessagingStack
from stacks.monitoring_stack import MonitoringStack
from stacks.github_oidc_stack import GitHubOIDCStack

def main():
    """Main CDK application entry point."""
    
    # Initialize CDK app
    app = App()
    
    # Get environment configuration
    env_name = get_current_environment()
    env_config = get_environment_config(env_name)
    
    # CDK environment (account + region)
    cdk_env = Environment(
        account=env_config.account,
        region=env_config.region
    )
    
    # Common stack properties
    stack_props = {
        "env": cdk_env,
        "env_name": env_name,
        "env_config": env_config,
        "tags": env_config.tags
    }
    
    # Create stacks in dependency order
    
    # 0. GitHub OIDC Stack (deploy first, independently)
    # UPDATE THESE VALUES with your GitHub organization and repository
    github_oidc_stack = GitHubOIDCStack(
        app,
        f"{APP_NAME}-github-oidc",
        github_org="nairp126",  # e.g., "nairp"
        github_repo="event-management-saas",
        allowed_branches=["main", "develop"],
        env=cdk_env
    )
    
    # 1. Network Stack - VPC, subnets, security groups
    network_stack = NetworkStack(
        app,
        f"{APP_NAME}-network-{env_name}",
        **stack_props
    )
    
    # 2. Identity Stack - Cognito User Pools
    identity_stack = IdentityStack(
        app,
        f"{APP_NAME}-identity-{env_name}",
        **stack_props
    )
    
    # 3. Storage Stack - S3 buckets
    storage_stack = StorageStack(
        app,
        f"{APP_NAME}-storage-{env_name}",
        **stack_props
    )
    
    # 4. Data Stack - RDS, ElastiCache
    data_stack = DataStack(
        app,
        f"{APP_NAME}-data-{env_name}",
        vpc=network_stack.vpc,
        database_security_group=network_stack.database_security_group,
        **stack_props
    )
    
    # 5. Messaging Stack - SQS, SES, SNS
    messaging_stack = MessagingStack(
        app,
        f"{APP_NAME}-messaging-{env_name}",
        **stack_props
    )
    
    # 6. Compute Stack - EC2, ALB, Auto Scaling
    compute_stack = ComputeStack(
        app,
        f"{APP_NAME}-compute-{env_name}",
        vpc=network_stack.vpc,
        alb_security_group=network_stack.alb_security_group,
        app_security_group=network_stack.app_security_group,
        database=data_stack.database,
        database_credentials=data_stack.database_credentials,
        redis_cluster=data_stack.redis_cluster,
        static_bucket=storage_stack.static_bucket,
        tickets_bucket=storage_stack.tickets_bucket,
        user_pool=identity_stack.user_pool,
        user_pool_client=identity_stack.user_pool_client,
        internal_api_key_secret=identity_stack.internal_api_key_secret,
        ticket_queue=messaging_stack.ticket_queue,
        **stack_props
    )
    
    # 7. Monitoring Stack - CloudWatch, X-Ray
    monitoring_stack = MonitoringStack(
        app,
        f"{APP_NAME}-monitoring-{env_name}",
        alb=compute_stack.alb,
        target_group=compute_stack.target_group,
        auto_scaling_group=compute_stack.auto_scaling_group,
        database=data_stack.database,
        redis_cluster=data_stack.redis_cluster,
        ticket_queue=messaging_stack.ticket_queue,
        **stack_props
    )
    
    # Add dependencies
    identity_stack.add_dependency(network_stack)
    storage_stack.add_dependency(network_stack)
    data_stack.add_dependency(network_stack)
    messaging_stack.add_dependency(network_stack)
    compute_stack.add_dependency(data_stack)
    compute_stack.add_dependency(storage_stack)
    compute_stack.add_dependency(identity_stack)
    compute_stack.add_dependency(messaging_stack)
    monitoring_stack.add_dependency(compute_stack)
    
    # Apply tags to all stacks
    for stack in [network_stack, identity_stack, storage_stack, data_stack, 
                  messaging_stack, compute_stack, monitoring_stack]:
        for key, value in env_config.tags.items():
            Tags.of(stack).add(key, value)
    
    # Synthesize the app
    app.synth()

if __name__ == "__main__":
    main()
