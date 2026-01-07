"""
Storage Stack - S3 Buckets and CloudFront

This stack creates:
- S3 bucket for static assets (website files, images)
- S3 bucket for generated tickets (QR codes, PDFs)
- S3 bucket for reports and exports
- CloudFront distribution for static assets
- Proper bucket policies and CORS configuration
"""

import aws_cdk as cdk
from aws_cdk import (
    aws_s3 as s3,
    aws_s3_deployment as s3_deployment,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_iam as iam,
    RemovalPolicy,
)
from constructs import Construct
from config.constants import STATIC_BUCKET_NAME, TICKETS_BUCKET_NAME, REPORTS_BUCKET_NAME


class StorageStack(cdk.Stack):
    """Stack for S3 storage and CloudFront distribution."""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, env_config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.env_name = env_name
        self.env_config = env_config

        # Create S3 buckets
        self._create_static_assets_bucket()
        self._create_tickets_bucket()
        self._create_reports_bucket()
        
        # Create CloudFront distribution
        self._create_cloudfront_distribution()

        # Export values
        self._create_exports()

    def _create_static_assets_bucket(self) -> None:
        """Create S3 bucket for static assets (images, CSS, JS)."""
        
        # Create unique bucket name
        bucket_name = f"{STATIC_BUCKET_NAME}-{self.account}-{self.env_name}"
        
        self.static_bucket = s3.Bucket(
            self, "StaticAssetsBucket",
            bucket_name=bucket_name,
            
            # Access configuration
            public_read_access=False,  # Will use CloudFront OAC
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            
            # Versioning
            versioned=self.env_name == "prod",
            
            # Lifecycle configuration
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteOldVersions",
                    enabled=True,
                    noncurrent_version_expiration=cdk.Duration.days(30),
                    abort_incomplete_multipart_upload_after=cdk.Duration.days(7)
                ),
                s3.LifecycleRule(
                    id="TransitionToIA",
                    enabled=self.env_name == "prod",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=cdk.Duration.days(30)
                        ),
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=cdk.Duration.days(self.env_config.s3_lifecycle_days)
                        )
                    ]
                )
            ],
            
            # CORS configuration for frontend uploads
            cors=[
                s3.CorsRule(
                    # Restrict origins based on environment
                    allowed_origins=[
                        f"https://{self.env_name}.attendance-saas.com",
                        "https://attendance-saas.com"
                    ] if self.env_name == "prod" else ["*"],
                    allowed_methods=[
                        s3.HttpMethods.GET,
                        s3.HttpMethods.POST,
                        s3.HttpMethods.PUT,
                        s3.HttpMethods.DELETE,
                        s3.HttpMethods.HEAD
                    ],
                    allowed_headers=["*"],
                    exposed_headers=["ETag"],
                    max_age=3000
                )
            ],
            
            # Server access logging
            server_access_logs_bucket=None,  # Can add logging bucket later
            
            # Encryption
            encryption=s3.BucketEncryption.S3_MANAGED,
            
            # Deletion policy
            removal_policy=RemovalPolicy.RETAIN if self.env_config.enable_deletion_protection else RemovalPolicy.DESTROY,
            
            # Notifications (can be used for processing uploaded images)
            notifications_handler_role=None  # Add if needed
        )

        # Add bucket notification for image processing (if needed)
        # self.static_bucket.add_event_notification(
        #     s3.EventType.OBJECT_CREATED,
        #     s3_notifications.LambdaDestination(image_processor_lambda),
        #     s3.NotificationKeyFilter(prefix="uploads/", suffix=".jpg")
        # )

    def _create_tickets_bucket(self) -> None:
        """Create S3 bucket for generated tickets and QR codes."""
        
        bucket_name = f"{TICKETS_BUCKET_NAME}-{self.account}-{self.env_name}"
        
        self.tickets_bucket = s3.Bucket(
            self, "TicketsBucket",
            bucket_name=bucket_name,
            
            # Access configuration
            public_read_access=False,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            
            # Versioning (important for tickets)
            versioned=True,
            
            # Lifecycle configuration
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="ArchiveOldTickets",
                    enabled=True,
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=cdk.Duration.days(90)  # Tickets accessed less after event
                        ),
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=cdk.Duration.days(365)  # Archive after 1 year
                        )
                    ]
                ),
                s3.LifecycleRule(
                    id="CleanupMultipartUploads",
                    enabled=True,
                    abort_incomplete_multipart_upload_after=cdk.Duration.days(1)
                )
            ],
            
            # CORS for presigned URL uploads
            cors=[
                s3.CorsRule(
                    # Restrict origins based on environment
                    allowed_origins=[
                        f"https://{self.env_name}.attendance-saas.com",
                        "https://attendance-saas.com"
                    ] if self.env_name == "prod" else ["*"],
                    allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT, s3.HttpMethods.POST],
                    allowed_headers=["*"],
                    exposed_headers=["ETag"],
                    max_age=3000
                )
            ],
            
            # Encryption with KMS for sensitive ticket data
            encryption=s3.BucketEncryption.KMS_MANAGED,
            
            # Deletion policy
            removal_policy=RemovalPolicy.RETAIN if self.env_config.enable_deletion_protection else RemovalPolicy.DESTROY
        )

        # Add intelligent tiering for cost optimization in prod
        if self.env_name == "prod":
            s3.CfnBucket.IntelligentTieringConfigurationProperty(
                id="EntireBucket",
                status="Enabled",
                optional_fields=["BucketKeyEnabled"]
            )

    def _create_reports_bucket(self) -> None:
        """Create S3 bucket for reports and data exports."""
        
        bucket_name = f"{REPORTS_BUCKET_NAME}-{self.account}-{self.env_name}"
        
        self.reports_bucket = s3.Bucket(
            self, "ReportsBucket", 
            bucket_name=bucket_name,
            
            # Access configuration
            public_read_access=False,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            
            # Versioning
            versioned=self.env_name == "prod",
            
            # Lifecycle configuration - reports have different access patterns
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="TransitionReports",
                    enabled=True,
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=cdk.Duration.days(30)
                        ),
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=cdk.Duration.days(90)
                        ),
                        s3.Transition(
                            storage_class=s3.StorageClass.DEEP_ARCHIVE,
                            transition_after=cdk.Duration.days(365)
                        )
                    ]
                ),
                s3.LifecycleRule(
                    id="ExpireOldReports",
                    enabled=self.env_name != "prod",  # Keep all reports in prod
                    expiration=cdk.Duration.days(1095)  # 3 years for non-prod
                )
            ],
            
            # CORS for report downloads
            cors=[
                s3.CorsRule(
                    # Restrict origins based on environment
                    allowed_origins=[
                        f"https://{self.env_name}.attendance-saas.com",
                        "https://attendance-saas.com"
                    ] if self.env_name == "prod" else ["*"],
                    allowed_methods=[s3.HttpMethods.GET],
                    allowed_headers=["Authorization", "Content-Type"],
                    max_age=3000
                )
            ],
            
            # Encryption
            encryption=s3.BucketEncryption.KMS_MANAGED,
            
            # Deletion policy
            removal_policy=RemovalPolicy.RETAIN if self.env_config.enable_deletion_protection else RemovalPolicy.DESTROY
        )

    def _create_cloudfront_distribution(self) -> None:
        """Create CloudFront distribution for static assets using OAI."""

        # Origin Access Identity for S3
        oai = cloudfront.OriginAccessIdentity(
            self, "StaticAssetsOAI",
            comment=f"OAI for static assets bucket - {self.env_name}"
        )

        # Cache behaviors for different content types
        image_cache_behavior = cloudfront.BehaviorOptions(
            origin=origins.S3Origin(
                self.static_bucket,
                origin_access_identity=oai
            ),
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_OPTIMIZED,
            compress=True,
            allowed_methods=cloudfront.AllowedMethods.ALLOW_GET_HEAD,
        )

        # Default behavior
        default_behavior = cloudfront.BehaviorOptions(
            origin=origins.S3Origin(
                self.static_bucket,
                origin_access_identity=oai
            ),
            viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,  # For API responses
            origin_request_policy=cloudfront.OriginRequestPolicy.CORS_S3_ORIGIN,
            response_headers_policy=cloudfront.ResponseHeadersPolicy.CORS_ALLOW_ALL_ORIGINS,
            compress=True
        )

        self.distribution = cloudfront.Distribution(
            self, "StaticAssetsDistribution",

            # Default behavior
            default_behavior=default_behavior,

            # Additional behaviors for different paths
            additional_behaviors={
                "/images/*": image_cache_behavior,
                "/assets/*": image_cache_behavior,
                "/static/*": image_cache_behavior
            },

            # Distribution configuration
            price_class=cloudfront.PriceClass.PRICE_CLASS_100 if self.env_name != "prod" else cloudfront.PriceClass.PRICE_CLASS_ALL,

            # Geographic restrictions (if needed)
            geo_restriction=cloudfront.GeoRestriction.allowlist("US", "CA") if self.env_name == "dev" else None,

            # HTTP version
            http_version=cloudfront.HttpVersion.HTTP2_AND_3,

            # Default root object
            default_root_object="index.html",

            # Error responses for SPA
            error_responses=[
                cloudfront.ErrorResponse(
                    http_status=403,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=cdk.Duration.minutes(30)
                ),
                cloudfront.ErrorResponse(
                    http_status=404,
                    response_http_status=200,
                    response_page_path="/index.html",
                    ttl=cdk.Duration.minutes(30)
                )
            ],

            # Logging
            enable_logging=self.env_config.enable_detailed_monitoring,
            log_bucket=None,  # Add logging bucket if needed
            log_file_prefix=f"cloudfront-logs/{self.env_name}/",

            # Comment
            comment=f"Attendance SaaS static assets distribution - {self.env_name}"
        )

        # Grant CloudFront access to S3 bucket via OAI
        self.static_bucket.add_to_resource_policy(
            iam.PolicyStatement(
                principals=[iam.CanonicalUserPrincipal(oai.cloud_front_origin_access_identity_s3_canonical_user_id)],
                actions=["s3:GetObject"],
                resources=[f"{self.static_bucket.bucket_arn}/*"]
            )
        )

    def _create_exports(self) -> None:
        """Export values for use in other stacks."""
        
        # S3 Bucket Names
        cdk.CfnOutput(
            self, "StaticBucketName",
            value=self.static_bucket.bucket_name,
            export_name=f"{self.env_name}-StaticBucket-Name",
            description="S3 bucket name for static assets"
        )

        cdk.CfnOutput(
            self, "TicketsBucketName",
            value=self.tickets_bucket.bucket_name,
            export_name=f"{self.env_name}-TicketsBucket-Name",
            description="S3 bucket name for tickets"
        )

        cdk.CfnOutput(
            self, "ReportsBucketName", 
            value=self.reports_bucket.bucket_name,
            export_name=f"{self.env_name}-ReportsBucket-Name",
            description="S3 bucket name for reports"
        )

        # S3 Bucket ARNs
        cdk.CfnOutput(
            self, "StaticBucketArn",
            value=self.static_bucket.bucket_arn,
            export_name=f"{self.env_name}-StaticBucket-ARN"
        )

        cdk.CfnOutput(
            self, "TicketsBucketArn",
            value=self.tickets_bucket.bucket_arn,
            export_name=f"{self.env_name}-TicketsBucket-ARN"
        )

        cdk.CfnOutput(
            self, "ReportsBucketArn",
            value=self.reports_bucket.bucket_arn,
            export_name=f"{self.env_name}-ReportsBucket-ARN"
        )

        # CloudFront Distribution
        cdk.CfnOutput(
            self, "CloudFrontDistributionId",
            value=self.distribution.distribution_id,
            export_name=f"{self.env_name}-CloudFront-DistributionId",
            description="CloudFront distribution ID"
        )

        cdk.CfnOutput(
            self, "CloudFrontDomainName",
            value=self.distribution.distribution_domain_name,
            export_name=f"{self.env_name}-CloudFront-DomainName",
            description="CloudFront distribution domain name"
        )

        cdk.CfnOutput(
            self, "CloudFrontDistributionArn",
            value=f"arn:aws:cloudfront::{self.account}:distribution/{self.distribution.distribution_id}",
            export_name=f"{self.env_name}-CloudFront-ARN"
        )