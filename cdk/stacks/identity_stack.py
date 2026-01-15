"""
Identity Stack - AWS Cognito Authentication (fixed)

This stack creates:
- Cognito User Pool for user management
- Cognito User Pool Client for application access
- Identity Pool for AWS resource access
- Custom attributes for multi-tenancy
- Password policy and MFA configuration

This file is a corrected version of the user's original `identity_stack.py`.
Fixes applied:
- Removed incorrect use of `StandardAttribute.EMAIL` constants (they don't exist).
- Used `cognito.StandardAttributes` for user pool standard attributes.
- Used `cognito.ClientAttributes().with_standard_attributes(...).with_custom_attributes(...)` for read/write attributes on the client.
- Kept all original features and options intact.
"""

from multiprocessing import Value
import aws_cdk as cdk
from aws_cdk import CfnJson,Stack,Fn
from aws_cdk import (
    aws_cognito as cognito,
    aws_iam as iam,
    aws_ssm as ssm,
    aws_lambda as lambda_,
    aws_secretsmanager as secretsmanager,
)
from constructs import Construct


class IdentityStack(cdk.Stack):
    """Stack for Cognito authentication and authorization."""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, env_config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.env_name = env_name
        self.env_config = env_config

        # Create Lambda Triggers
        self._create_lambda_triggers()

        # Create User Pool
        self._create_user_pool()

        # Create User Pool Client
        self._create_user_pool_client()

        # Create Identity Pool
        self._create_identity_pool()

        # Create IAM Roles for authenticated/unauthenticated users
        self._create_iam_roles()

        # Export values
        self._create_exports()

    def _create_lambda_triggers(self) -> None:
        """Create Lambda triggers for Cognito."""
        
        # Create INTERNAL_API_KEY secret
        self.internal_api_key_secret = secretsmanager.Secret(
            self, "InternalApiKeySecret",
            secret_name=f"/attendance-saas/{self.env_name}/internal-api-key",
            description="Internal API key for Lambda-to-Backend communication",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                exclude_punctuation=True,
                include_space=False,
                password_length=32
            )
        )
        
        # Post Confirmation Lambda
        # Note: Lambda fetches ALB_DNS from SSM at runtime to avoid circular dependency
        self.post_confirmation_lambda = lambda_.Function(
            self, "PostConfirmationLambda",
            runtime=lambda_.Runtime.PYTHON_3_9,
            handler="index.handler",
            code=lambda_.Code.from_asset("lambda/post_confirmation"),
            timeout=cdk.Duration.seconds(30),
            environment={
                "ALB_DNS_SSM_PATH": f"/attendance-saas/{self.env_name}/alb/dns",
                "INTERNAL_API_KEY_SECRET_ARN": self.internal_api_key_secret.secret_arn,
                "PROTOCOL": "http",
                "AWS_REGION_OVERRIDE": self.region  # For SSM lookup
            }
        )
        
        # Grant Lambda permission to read the secret
        self.internal_api_key_secret.grant_read(self.post_confirmation_lambda)
        
        # Grant Lambda permission to read SSM parameter (for ALB DNS lookup)
        self.post_confirmation_lambda.add_to_role_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=["ssm:GetParameter"],
                resources=[f"arn:aws:ssm:{self.region}:{self.account}:parameter/attendance-saas/{self.env_name}/alb/dns"]
            )
        )
        
        # Store secret ARN in SSM for backend (start_application.sh)
        ssm.StringParameter(
            self, "InternalApiKeySecretArn",
            parameter_name=f"/attendance-saas/{self.env_name}/internal-api-key-arn",
            string_value=self.internal_api_key_secret.secret_arn,
            description="ARN of the internal API key secret"
        )

    def _create_user_pool(self) -> None:
        """Create Cognito User Pool with custom configuration."""

        # Password policy based on environment
        password_policy = cognito.PasswordPolicy(
            min_length=8,
            require_lowercase=True,
            require_uppercase=True,
            require_digits=True,
            require_symbols=True if self.env_name == "prod" else False
        )

        # MFA configuration
        mfa_config = cognito.Mfa.REQUIRED if self.env_name == "prod" else cognito.Mfa.OPTIONAL

        self.user_pool = cognito.UserPool(
            self, "UserPool",
            user_pool_name=f"attendance-saas-{self.env_name}",

            # Sign-in configuration
            sign_in_aliases=cognito.SignInAliases(
                email=True,
                username=True
            ),

            # Auto-verified attributes
            auto_verify=cognito.AutoVerifiedAttrs(
                email=True
            ),

            # Password policy
            password_policy=password_policy,

            # MFA configuration
            mfa=mfa_config,
            mfa_second_factor=cognito.MfaSecondFactor(
                sms=True,
                otp=True
            ),

            # Account recovery
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,

            # Self sign-up
            self_sign_up_enabled=True,

            # User verification
            user_verification=cognito.UserVerificationConfig(
                email_subject="Verify your email for Attendance SaaS",
                email_body="Hello {username}, Your verification code is {####}",
                email_style=cognito.VerificationEmailStyle.CODE
            ),

            # User invitation
            user_invitation=cognito.UserInvitationConfig(
                email_subject="Welcome to Attendance SaaS",
                email_body="Hello {username}, you have been invited to join Attendance SaaS. Your temporary password is {####}",
                sms_message="Hello {username}, Your temporary password is {####}"
            ),

            # Standard attributes (required / mutable settings)
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
                given_name=cognito.StandardAttribute(required=True, mutable=True),
                family_name=cognito.StandardAttribute(required=True, mutable=True),
                phone_number=cognito.StandardAttribute(required=False, mutable=True)
            ),

            # Custom attributes for multi-tenancy
            custom_attributes={
                "tenant_id": cognito.StringAttribute(
                    min_len=1,
                    max_len=50,
                    mutable=True
                ),
                "user_role": cognito.StringAttribute(
                    min_len=1,
                    max_len=50,
                    mutable=True
                ),
                "organization_name": cognito.StringAttribute(
                    min_len=1,
                    max_len=100,
                    mutable=True
                ),
                "subscription_tier": cognito.StringAttribute(
                    min_len=1,
                    max_len=20,
                    mutable=True
                )
            },

            # Lambda triggers (if needed for custom logic)
            lambda_triggers=cognito.UserPoolTriggers(
                # pre_sign_up=pre_signup_lambda,  # Uncomment when lambda is created
                post_confirmation=self.post_confirmation_lambda
            ),

            # Device tracking
            device_tracking=cognito.DeviceTracking(
                challenge_required_on_new_device=True,
                device_only_remembered_on_user_prompt=False
            ),

            # Deletion protection for production
            deletion_protection=self.env_config.enable_deletion_protection,

            # Advanced security features (for production)
            advanced_security_mode=cognito.AdvancedSecurityMode.ENFORCED if self.env_name == "prod" else cognito.AdvancedSecurityMode.OFF
        )

        # Add domain for Cognito hosted UI
        # Keep domain prefix under 63 chars
        domain_prefix = f"attendance-saas-{self.env_name}-{self.account}"[:63]
        self.user_pool_domain = self.user_pool.add_domain(
            "UserPoolDomain",
            cognito_domain=cognito.CognitoDomainOptions(
                domain_prefix=domain_prefix
            )
        )

    def _create_user_pool_client(self) -> None:
        """Create User Pool Client for application access."""

        # OAuth configuration
        oauth_flows = cognito.OAuthFlows(
            authorization_code_grant=True,
            implicit_code_grant=True
        )

        oauth_scopes = [
            cognito.OAuthScope.EMAIL,
            cognito.OAuthScope.OPENID,
            cognito.OAuthScope.PROFILE,
            cognito.OAuthScope.COGNITO_ADMIN
        ]

        # Callback URLs (update these with your actual frontend URLs)
        callback_urls = [
            "http://localhost:3000/auth/callback",  # Development
            f"https://app-{self.env_name}.yourdomain.com/auth/callback"  # Production (update domain)
        ]

        logout_urls = [
            "http://localhost:3000/auth/logout",  # Development
            f"https://app-{self.env_name}.yourdomain.com/auth/logout"  # Production (update domain)
        ]

        # Build ClientAttributes for read/write access using the fluent helpers
        client_read_attrs = cognito.ClientAttributes() \
            .with_standard_attributes(
                email=True,
                email_verified=True,
                given_name=True,
                family_name=True,
                phone_number=True
            ) \
            .with_custom_attributes(
                "tenant_id",
                "user_role",
                "organization_name",
                "subscription_tier"
            )

        client_write_attrs = cognito.ClientAttributes() \
            .with_standard_attributes(
                email=True,
                given_name=True,
                family_name=True,
                phone_number=True
            ) \
            .with_custom_attributes(
                "tenant_id",
                "user_role",
                "organization_name",
                "subscription_tier"
            )

        self.user_pool_client = self.user_pool.add_client(
            "UserPoolClient",
            user_pool_client_name=f"attendance-saas-client-{self.env_name}",

            # Authentication flows
            auth_flows=cognito.AuthFlow(
                user_password=True,
                user_srp=True,
                custom=True,
                admin_user_password=True
            ),

            # OAuth configuration
            o_auth=cognito.OAuthSettings(
                flows=oauth_flows,
                scopes=oauth_scopes,
                callback_urls=callback_urls,
                logout_urls=logout_urls
            ),

            # Token configuration
            access_token_validity=cdk.Duration.hours(1),
            id_token_validity=cdk.Duration.hours(1),
            refresh_token_validity=cdk.Duration.days(30),

            # Prevent user existence errors (security best practice)
            prevent_user_existence_errors=True,

            # Enable token revocation
            enable_token_revocation=True,

            # Read/write attributes
            read_attributes=client_read_attrs,
            write_attributes=client_write_attrs
        )

    def _create_identity_pool(self) -> None:
        """Create Cognito Identity Pool for AWS resource access."""

        self.identity_pool = cognito.CfnIdentityPool(
            self, "IdentityPool",
            identity_pool_name=f"AttendanceSaaS_{self.env_name}",
            allow_unauthenticated_identities=False,  # Require authentication

            # Identity providers
            cognito_identity_providers=[
                cognito.CfnIdentityPool.CognitoIdentityProviderProperty(
                    client_id=self.user_pool_client.user_pool_client_id,
                    provider_name=self.user_pool.user_pool_provider_name,
                    server_side_token_check=False
                )
            ],

            # Supported login providers (for social login if needed)
            supported_login_providers={
                # "graph.facebook.com": "your_facebook_app_id",
                # "accounts.google.com": "your_google_client_id"
            }
        )

    def _create_iam_roles(self) -> None:
        """Create IAM roles for authenticated users."""

        # Authenticated role - users who have signed in
        self.authenticated_role = iam.Role(
            self, "AuthenticatedRole",
            role_name=f"AttendanceSaaS-{self.env_name}-AuthenticatedRole",
            assumed_by=iam.FederatedPrincipal(
                "cognito-identity.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "cognito-identity.amazonaws.com:aud": self.identity_pool.ref
                    },
                    "ForAnyValue:StringLike": {
                        "cognito-identity.amazonaws.com:amr": "authenticated"
                    }
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity"
            ),
            description="Role for authenticated users of Attendance SaaS"
        )

        # Add policies for authenticated users
        self.authenticated_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "s3:GetObject",
                    "s3:PutObject",
                    "s3:DeleteObject"
                ],
                resources=[
                    f"arn:aws:s3:::attendance-saas-*-{self.env_name}/users/${{cognito-identity.amazonaws.com:sub}}/*"
                ]
            )
        )

        # Admin role - for organization admins
        self.admin_role = iam.Role(
            self, "AdminRole",
            role_name=f"AttendanceSaaS-{self.env_name}-AdminRole",
            assumed_by=iam.FederatedPrincipal(
                "cognito-identity.amazonaws.com",
                conditions={
                    "StringEquals": {
                        "cognito-identity.amazonaws.com:aud": self.identity_pool.ref
                    },
                    "ForAnyValue:StringLike": {
                        "cognito-identity.amazonaws.com:amr": "authenticated"
                    }
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity"
            ),
            description="Role for admin users of Attendance SaaS"
        )

        # Add broader permissions for admin users
        self.admin_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "s3:GetObject",
                    "s3:PutObject",
                    "s3:DeleteObject",
                    "s3:ListBucket"
                ],
                resources=[
                    f"arn:aws:s3:::attendance-saas-*-{self.env_name}",
                    f"arn:aws:s3:::attendance-saas-*-{self.env_name}/*"
                ]
            )
        )

        # Simple role attachment without complex role mappings (recommended)
        cognito.CfnIdentityPoolRoleAttachment(
            self, "IdentityPoolRoleAttachment",
            identity_pool_id=self.identity_pool.ref,
            roles={
                "authenticated": self.authenticated_role.role_arn
            }
            # Note: Removed role_mappings for simplicity
            # Handle role-based permissions in your application code
        )



    def _create_exports(self) -> None:
        """Export values for use in other stacks."""

        # User Pool ID
        cdk.CfnOutput(
            self, "UserPoolId",
            value=self.user_pool.user_pool_id,
            export_name=f"{self.env_name}-UserPool-ID",
            description="Cognito User Pool ID"
        )

        # User Pool Client ID
        cdk.CfnOutput(
            self, "UserPoolClientId",
            value=self.user_pool_client.user_pool_client_id,
            export_name=f"{self.env_name}-UserPoolClient-ID",
            description="Cognito User Pool Client ID"
        )

        # Identity Pool ID
        cdk.CfnOutput(
            self, "IdentityPoolId",
            value=self.identity_pool.ref,
            export_name=f"{self.env_name}-IdentityPool-ID",
            description="Cognito Identity Pool ID"
        )

        # User Pool Domain
        cdk.CfnOutput(
            self, "UserPoolDomain",
            value=self.user_pool_domain.domain_name,
            export_name=f"{self.env_name}-UserPoolDomain",
            description="Cognito User Pool Domain"
        )


        # User Pool ARN
        cdk.CfnOutput(
            self, "UserPoolArn",
            value=self.user_pool.user_pool_arn,
            export_name=f"{self.env_name}-UserPool-ARN",
            description="Cognito User Pool ARN"
        )

        # ============================================================
        # SSM Parameters for deployment script (start_application.sh)
        # These are fetched by the EC2 instance during startup
        # ============================================================
        
        # Store User Pool ID in SSM Parameter Store
        ssm.StringParameter(
            self, "UserPoolIdParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/cognito/user-pool-id",
            string_value=self.user_pool.user_pool_id,
            description="Cognito User Pool ID for backend authentication"
        )

        # Store User Pool Client ID in SSM Parameter Store
        ssm.StringParameter(
            self, "UserPoolClientIdParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/cognito/app-client-id",
            string_value=self.user_pool_client.user_pool_client_id,
            description="Cognito User Pool Client ID for backend authentication"
        )
