"""
GitHub OIDC Stack for CI/CD Integration

This stack creates:
- OpenID Connect (OIDC) Identity Provider for GitHub Actions
- IAM Role with WebIdentity principal for secure deployments
- Hardened conditions to restrict access to specific repo/branch
"""

import aws_cdk as cdk
from aws_cdk import (
    Stack,
    aws_iam as iam,
    CfnOutput,
    Duration,
)
from constructs import Construct


class GitHubOIDCStack(Stack):
    """Creates GitHub OIDC provider and deployment role for CI/CD."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        github_org: str,
        github_repo: str,
        allowed_branches: list[str] = None,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.github_org = github_org
        self.github_repo = github_repo
        self.allowed_branches = allowed_branches or ["main", "develop"]

        # Create OIDC Provider
        self._create_oidc_provider()

        # Create Deploy Role
        self._create_deploy_role()

        # Create outputs
        self._create_outputs()

    def _create_oidc_provider(self) -> None:
        """Create GitHub OIDC Identity Provider."""
        
        # GitHub's OIDC thumbprint (may change - check GitHub docs)
        github_thumbprint = "6938fd4d98bab03faadb97b34396831e3780aea1"

        self.oidc_provider = iam.OpenIdConnectProvider(
            self, "GitHubOIDCProvider",
            url="https://token.actions.githubusercontent.com",
            client_ids=["sts.amazonaws.com"],
            thumbprints=[github_thumbprint]
        )

    def _create_deploy_role(self) -> None:
        """Create IAM Role with WebIdentity principal."""

        # Build condition for branch restrictions
        branch_conditions = [
            f"repo:{self.github_org}/{self.github_repo}:ref:refs/heads/{branch}"
            for branch in self.allowed_branches
        ]

        # Also allow pull request events for testing
        branch_conditions.append(
            f"repo:{self.github_org}/{self.github_repo}:pull_request"
        )
        
        # Allow GitHub environments (workflow uses 'environment: production')
        branch_conditions.append(
            f"repo:{self.github_org}/{self.github_repo}:environment:production"
        )
        branch_conditions.append(
            f"repo:{self.github_org}/{self.github_repo}:environment:staging"
        )
        branch_conditions.append(
            f"repo:{self.github_org}/{self.github_repo}:environment:dev"
        )

        self.deploy_role = iam.Role(
            self, "GitHubActionsDeployRole",
            role_name=f"GitHubActions-{self.github_repo}-Deploy",
            assumed_by=iam.WebIdentityPrincipal(
                self.oidc_provider.open_id_connect_provider_arn,
                conditions={
                    # Verify the audience is AWS STS
                    "StringEquals": {
                        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
                    },
                    # Restrict to specific repo and branches
                    "StringLike": {
                        "token.actions.githubusercontent.com:sub": branch_conditions
                    }
                }
            ),
            description=f"Role for GitHub Actions to deploy {self.github_repo}",
            max_session_duration=Duration.hours(1)
        )

        # Add CDK deployment permissions
        # Option 1: Full admin (for dev - NOT recommended for prod)
        # self.deploy_role.add_managed_policy(
        #     iam.ManagedPolicy.from_aws_managed_policy_name("AdministratorAccess")
        # )

        # Option 2: CDK-specific permissions (recommended)
        self._add_cdk_deploy_permissions()

    def _add_cdk_deploy_permissions(self) -> None:
        """Add least-privilege permissions for CDK deployment."""

        # CloudFormation permissions
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="CloudFormationPermissions",
                effect=iam.Effect.ALLOW,
                actions=[
                    "cloudformation:*"
                ],
                resources=["*"]
            )
        )

        # S3 permissions for CDK assets
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="S3AssetPermissions",
                effect=iam.Effect.ALLOW,
                actions=[
                    "s3:*"
                ],
                resources=[
                    f"arn:aws:s3:::cdk-*-assets-{self.account}-{self.region}",
                    f"arn:aws:s3:::cdk-*-assets-{self.account}-{self.region}/*"
                ]
            )
        )

        # SSM for CDK bootstrap version
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="SSMBootstrapVersion",
                effect=iam.Effect.ALLOW,
                actions=[
                    "ssm:GetParameter"
                ],
                resources=[
                    f"arn:aws:ssm:{self.region}:{self.account}:parameter/cdk-bootstrap/*"
                ]
            )
        )

        # IAM PassRole for CloudFormation execution role
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="IAMPassRole",
                effect=iam.Effect.ALLOW,
                actions=[
                    "iam:PassRole"
                ],
                resources=[
                    f"arn:aws:iam::{self.account}:role/cdk-*"
                ]
            )
        )

        # ECR for Docker assets
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="ECRPermissions",
                effect=iam.Effect.ALLOW,
                actions=[
                    "ecr:*"
                ],
                resources=["*"]
            )
        )

        # STS for assume role
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="STSAssumeRole",
                effect=iam.Effect.ALLOW,
                actions=[
                    "sts:AssumeRole"
                ],
                resources=[
                    f"arn:aws:iam::{self.account}:role/cdk-*"
                ]
            )
        )
        
        # CodeDeploy permissions for CI/CD
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="CodeDeployPermissions",
                effect=iam.Effect.ALLOW,
                actions=[
                    "codedeploy:CreateDeployment",
                    "codedeploy:GetDeployment",
                    "codedeploy:GetDeploymentConfig",
                    "codedeploy:GetApplicationRevision",
                    "codedeploy:RegisterApplicationRevision",
                    "codedeploy:GetApplication",
                    "codedeploy:GetDeploymentGroup"
                ],
                resources=[
                    f"arn:aws:codedeploy:{self.region}:{self.account}:application:attendance-saas-*",
                    f"arn:aws:codedeploy:{self.region}:{self.account}:deploymentgroup:attendance-saas-*/*",
                    f"arn:aws:codedeploy:{self.region}:{self.account}:deploymentconfig:*"
                ]
            )
        )
        
        # S3 permissions for deployment artifacts
        self.deploy_role.add_to_policy(
            iam.PolicyStatement(
                sid="DeploymentBucketPermissions",
                effect=iam.Effect.ALLOW,
                actions=[
                    "s3:PutObject",
                    "s3:GetObject",
                    "s3:ListBucket"
                ],
                resources=[
                    f"arn:aws:s3:::attendance-saas-deployments-{self.account}-*",
                    f"arn:aws:s3:::attendance-saas-deployments-{self.account}-*/*"
                ]
            )
        )

    def _create_outputs(self) -> None:
        """Create CloudFormation outputs."""

        CfnOutput(
            self, "OIDCProviderArn",
            value=self.oidc_provider.open_id_connect_provider_arn,
            description="GitHub OIDC Provider ARN",
            export_name=f"{self.stack_name}-OIDCProviderArn"
        )

        CfnOutput(
            self, "DeployRoleArn",
            value=self.deploy_role.role_arn,
            description="GitHub Actions Deploy Role ARN (use as AWS_ROLE_ARN secret)",
            export_name=f"{self.stack_name}-DeployRoleArn"
        )

        CfnOutput(
            self, "BootstrapCommand",
            value=f"cdk bootstrap aws://{self.account}/{self.region} "
                  f"--trust {self.deploy_role.role_arn} "
                  f"--trust-for-lookup {self.deploy_role.role_arn} "
                  f"--cloudformation-execution-policies arn:aws:iam::aws:policy/AdministratorAccess",
            description="Run this command after deploying this stack"
        )
