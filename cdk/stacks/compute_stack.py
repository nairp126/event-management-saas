"""
Compute Stack - EC2, Auto Scaling, and Application Load Balancer

This stack creates:
- Application Load Balancer for high availability
- Auto Scaling Group with EC2 instances
- Launch Template with user data for application setup
- Target Groups for health checks
- CloudWatch scaling policies
- IAM roles and instance profiles
"""

import aws_cdk as cdk
from aws_cdk import (
    aws_ec2 as ec2,
    aws_elasticloadbalancingv2 as elbv2,
    aws_autoscaling as autoscaling,
    aws_iam as iam,
    aws_logs as logs,
    aws_s3 as s3,
    aws_rds as rds,
    aws_elasticache as elasticache,
    aws_cognito as cognito,
    aws_sqs as sqs,
    aws_ssm as ssm,
    aws_secretsmanager as secretsmanager,
    aws_codedeploy as codedeploy,
    Duration,
    RemovalPolicy,
)
from constructs import Construct
from config.constants import APP_PORT


class ComputeStack(cdk.Stack):
    """Stack for compute infrastructure - ALB, Auto Scaling, EC2."""

    def __init__(self, scope: Construct, construct_id: str,
                 vpc: ec2.Vpc,
                 alb_security_group: ec2.SecurityGroup,
                 app_security_group: ec2.SecurityGroup,
                 database: rds.DatabaseInstance,
                 database_credentials: secretsmanager.Secret,
                 redis_cluster,
                 static_bucket: s3.Bucket,
                 tickets_bucket: s3.Bucket,
                 user_pool: cognito.UserPool,
                 user_pool_client: cognito.UserPoolClient,
                 internal_api_key_secret: secretsmanager.ISecret,
                 ticket_queue: sqs.Queue,
                 env_name: str, env_config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.vpc = vpc
        self.alb_security_group = alb_security_group
        self.app_security_group = app_security_group
        self.database = database
        self.database_credentials = database_credentials
        self.redis_cluster = redis_cluster
        self.static_bucket = static_bucket
        self.tickets_bucket = tickets_bucket
        self.user_pool = user_pool
        self.user_pool_client = user_pool_client
        self.internal_api_key_secret = internal_api_key_secret
        self.ticket_queue = ticket_queue
        self.env_name = env_name
        self.env_config = env_config

        # Create IAM roles
        self._create_iam_roles()
        
        # Create Application Load Balancer
        self._create_application_load_balancer()
        
        # Create Launch Template
        self._create_launch_template()
        
        # Create Auto Scaling Group
        self._create_auto_scaling_group()
        
        # Create scaling policies
        self._create_scaling_policies()
        
        # Create CodeDeploy for CI/CD
        self._create_codedeploy()

        # Export values
        self._create_exports()

    def _create_iam_roles(self) -> None:
        """Create IAM roles for EC2 instances."""
        
        # EC2 Instance Role
        self.instance_role = iam.Role(
            self, "InstanceRole",
            role_name=f"AttendanceSaaS-{self.env_name}-EC2Role",
            assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"),
            description="IAM role for Attendance SaaS EC2 instances",
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("CloudWatchAgentServerPolicy"),
                iam.ManagedPolicy.from_aws_managed_policy_name("AmazonSSMManagedInstanceCore")
            ]
        )

        # Use CDK grants for type-safe S3 access (includes KMS permissions)
        self.static_bucket.grant_read_write(self.instance_role)
        self.tickets_bucket.grant_read_write(self.instance_role)

        # Use CDK grants for type-safe SQS access (includes KMS permissions)
        self.ticket_queue.grant_consume_messages(self.instance_role)
        self.ticket_queue.grant_send_messages(self.instance_role)

        # Use CDK grants for type-safe Secrets Manager access
        self.database_credentials.grant_read(self.instance_role)
        
        # Grant KMS decrypt if the secret uses a CMK
        if self.database_credentials.encryption_key:
            self.database_credentials.encryption_key.grant_decrypt(self.instance_role)

        self.instance_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    # Parameter Store permissions
                    "ssm:GetParameter",
                    "ssm:GetParameters",
                    "ssm:GetParametersByPath"
                ],
                resources=[
                    f"arn:aws:ssm:{self.region}:{self.account}:parameter/attendance-saas/{self.env_name}/*"
                ]
            )
        )

        self.instance_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    # CloudWatch Logs permissions
                    "logs:CreateLogGroup",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents",
                    "logs:DescribeLogGroups",
                    "logs:DescribeLogStreams"
                ],
                resources=[
                    f"arn:aws:logs:{self.region}:{self.account}:log-group:/aws/ec2/attendance-saas-{self.env_name}*"
                ]
            )
        )

        # Grant permissions to EC2 role for Cognito User Pool access
        if self.user_pool:
            # Explicitly add policy to role to ensure permissions are effective
            self.instance_role.add_to_policy(
                iam.PolicyStatement(
                    effect=iam.Effect.ALLOW,
                    actions=[ "cognito-idp:AdminGetUser", "cognito-idp:AdminUpdateUserAttributes", "cognito-idp:DescribeUserPool", "cognito-idp:ListUsers" ],
                    resources=[self.user_pool.user_pool_arn]
                )
            )
        
        # SES permissions for sending emails (scoped to account)
        self.instance_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "ses:SendEmail",
                    "ses:SendTemplatedEmail",
                    "ses:SendRawEmail"
                ],
                resources=[
                    f"arn:aws:ses:{self.region}:{self.account}:identity/*"
                ]
            )
        )

        # Grant permission to read INTERNAL_API_KEY secret
        self.internal_api_key_secret.grant_read(self.instance_role)

        # Create instance profile
        self.instance_profile = iam.InstanceProfile(
            self, "InstanceProfile",
            instance_profile_name=f"AttendanceSaaS-{self.env_name}-InstanceProfile",
            role=self.instance_role
        )

    def _create_application_load_balancer(self) -> None:
        """Create Application Load Balancer."""
        
        self.alb = elbv2.ApplicationLoadBalancer(
            self, "ApplicationLoadBalancer",
            load_balancer_name=f"attendance-saas-{self.env_name}-alb",
            vpc=self.vpc,
            internet_facing=True,
            security_group=self.alb_security_group,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            
            # Enable deletion protection for production
            deletion_protection=self.env_config.enable_deletion_protection,
            
            # Enable access logs (optional)
            # access_logs_bucket=access_logs_bucket,  # Create if needed
            # access_logs_prefix=f"alb-logs/{self.env_name}/"
        )

        # Create target group for the application
        self.target_group = elbv2.ApplicationTargetGroup(
            self, "ApplicationTargetGroup",
            target_group_name=f"attendance-saas-{self.env_name}-tg",
            port=APP_PORT,
            protocol=elbv2.ApplicationProtocol.HTTP,
            vpc=self.vpc,
            target_type=elbv2.TargetType.INSTANCE,
            
            # Health check configuration
            health_check=elbv2.HealthCheck(
                enabled=True,
                healthy_threshold_count=2,
                unhealthy_threshold_count=5,
                timeout=Duration.seconds(10),
                interval=Duration.seconds(30),
                path="/health",  # Health check endpoint in your app
                protocol=elbv2.Protocol.HTTP,
                port=str(APP_PORT)
            ),
            
            # Target group attributes
            deregistration_delay=Duration.seconds(300),  # 5 minutes
            stickiness_cookie_duration=Duration.hours(1),
            stickiness_cookie_name="Myappcookie"
        )

        # HTTP Listener (redirect to HTTPS in production)
        http_listener = self.alb.add_listener(
            "HTTPListener",
            port=80,
            protocol=elbv2.ApplicationProtocol.HTTP,
            default_action=elbv2.ListenerAction.redirect(
                protocol="HTTPS",
                port="443",
                permanent=True
            ) if self.env_name == "prod" else elbv2.ListenerAction.forward([self.target_group])
        )

        # HTTPS Listener (for production, you'll need to add SSL certificate)
        if self.env_name == "prod":
            # Note: You'll need to create an SSL certificate first
            # certificate = certificatemanager.Certificate.from_certificate_arn(
            #     self, "SSLCertificate",
            #     certificate_arn="arn:aws:acm:region:account:certificate/certificate-id"
            # )
            
            https_listener = self.alb.add_listener(
                "HTTPSListener",
                port=443,
                protocol=elbv2.ApplicationProtocol.HTTPS,
                # certificates=[certificate],  # Uncomment when certificate is available
                default_action=elbv2.ListenerAction.forward([self.target_group])
            )

    def _create_launch_template(self) -> None:
        """Create EC2 Launch Template with user data script."""
        
        # Create user data script for application setup
        user_data_script = self._create_user_data_script()
        
        # Get the latest Amazon Linux 2023 AMI
        amzn_linux = ec2.MachineImage.latest_amazon_linux2023(
            edition=ec2.AmazonLinuxEdition.STANDARD,
            cpu_type=ec2.AmazonLinuxCpuType.X86_64
        )

        self.launch_template = ec2.LaunchTemplate(
            self, "LaunchTemplate",
            launch_template_name=f"attendance-saas-{self.env_name}-lt",
            
            # Instance configuration
            instance_type=ec2.InstanceType(self.env_config.ec2_instance_type),
            machine_image=amzn_linux,
            security_group=self.app_security_group,
            
            # IAM configuration
            role=self.instance_role,
            
            # User data
            user_data=ec2.UserData.custom(user_data_script),
            
            # Block device mapping
            block_devices=[
                ec2.BlockDevice(
                    device_name="/dev/xvda",
                    volume=ec2.BlockDeviceVolume.ebs(
                        volume_type=ec2.EbsDeviceVolumeType.GP3,
                        volume_size=20,  # 20 GB root volume
                        encrypted=True,
                        delete_on_termination=True
                    )
                )
            ],
            
            # Enable detailed monitoring for production
            detailed_monitoring=self.env_config.enable_detailed_monitoring,
            
            # Require IMDSv2 for security
            require_imdsv2=True
        )

    def _create_user_data_script(self) -> str:
        """Create user data script for EC2 instance initialization."""
        
        return f"""#!/bin/bash
set -e

# Update system
dnf update -y

# Install required packages
dnf install -y python3 python3-pip git docker nginx

# Install Node.js (for any frontend build processes)
curl -fsSL https://rpm.nodesource.com/setup_18.x | bash -
dnf install -y nodejs

# Install AWS CLI v2
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
./aws/install
rm -rf aws awscliv2.zip

# Install CloudWatch agent
wget https://s3.amazonaws.com/amazoncloudwatch-agent/amazon_linux/amd64/latest/amazon-cloudwatch-agent.rpm
rpm -U ./amazon-cloudwatch-agent.rpm

# Install CodeDeploy agent
echo "Installing CodeDeploy agent..."
dnf install -y ruby wget
cd /home
wget https://aws-codedeploy-{self.region}.s3.{self.region}.amazonaws.com/latest/install
chmod +x ./install
./install auto
systemctl enable codedeploy-agent
systemctl start codedeploy-agent
cd -

# Create application user
useradd -m -s /bin/bash appuser
mkdir -p /opt/attendance-saas
chown appuser:appuser /opt/attendance-saas

# Create application directories
mkdir -p /opt/attendance-saas/{{logs,uploads,temp}}
mkdir -p /var/log/attendance-saas
chown -R appuser:appuser /opt/attendance-saas /var/log/attendance-saas

# Create Python virtual environment
su - appuser -c "python3 -m venv /opt/attendance-saas/venv"

# Install Python dependencies (placeholder - you'll update this)
su - appuser -c "/opt/attendance-saas/venv/bin/pip install fastapi uvicorn sqlalchemy psycopg2-binary redis boto3 python-multipart alembic"

# ===== Fetch configuration from AWS =====
echo "Fetching configuration from Parameter Store..."

# Database configuration from Parameter Store
DATABASE_HOST=$(aws ssm get-parameter --name "/attendance-saas/{self.env_name}/database/host" --query "Parameter.Value" --output text --region {self.region})
DATABASE_PORT=$(aws ssm get-parameter --name "/attendance-saas/{self.env_name}/database/port" --query "Parameter.Value" --output text --region {self.region})
DATABASE_NAME=$(aws ssm get-parameter --name "/attendance-saas/{self.env_name}/database/name" --query "Parameter.Value" --output text --region {self.region})

# Redis configuration
REDIS_ENDPOINT=$(aws ssm get-parameter --name "/attendance-saas/{self.env_name}/redis/endpoint" --query "Parameter.Value" --output text --region {self.region})

# SQS configuration (may not exist yet)
TICKET_QUEUE_URL=$(aws ssm get-parameter --name "/attendance-saas/{self.env_name}/queues/ticket-generation/url" --query "Parameter.Value" --output text --region {self.region} 2>/dev/null || echo "")

# Database credentials from Secrets Manager
echo "Fetching database credentials from Secrets Manager..."
DB_SECRET=$(aws secretsmanager get-secret-value --secret-id "/attendance-saas/{self.env_name}/database/credentials" --query "SecretString" --output text --region {self.region})
DATABASE_USER=$(echo "$DB_SECRET" | python3 -c "import sys, json; print(json.load(sys.stdin).get('username', 'postgres'))")
DATABASE_PASSWORD=$(echo "$DB_SECRET" | python3 -c "import sys, json; print(json.load(sys.stdin).get('password', ''))")

# Log fetched values (redacted for security)
echo "DATABASE_HOST: ${{DATABASE_HOST:0:30}}..."
echo "DATABASE_PORT: $DATABASE_PORT"
echo "DATABASE_NAME: $DATABASE_NAME"
echo "DATABASE_USER: $DATABASE_USER"
echo "REDIS_ENDPOINT: ${{REDIS_ENDPOINT:0:30}}..."

# Internal API Key from Secrets Manager
echo "Fetching Internal API Key..."
INTERNAL_API_KEY=$(aws secretsmanager get-secret-value --secret-id "/attendance-saas/{self.env_name}/internal-api-key" --query "SecretString" --output text --region {self.region})


# ===== Create environment file with fetched values =====
cat > /opt/attendance-saas/.env << EOF
# Environment
NODE_ENV={self.env_name}
ENVIRONMENT={self.env_name}

# AWS Configuration
AWS_REGION={self.region}
AWS_ACCOUNT_ID={self.account}

# Database Configuration
DATABASE_HOST=$DATABASE_HOST
DATABASE_PORT=$DATABASE_PORT
DATABASE_NAME=$DATABASE_NAME
DATABASE_USER=$DATABASE_USER
DATABASE_PASSWORD=$DATABASE_PASSWORD

# Redis Configuration
REDIS_URL=redis://$REDIS_ENDPOINT

# S3 Buckets
S3_STATIC_BUCKET={self.static_bucket.bucket_name}
S3_TICKETS_BUCKET={self.tickets_bucket.bucket_name}

# SQS Queues
SQS_TICKET_QUEUE_URL=$TICKET_QUEUE_URL

# Cognito
COGNITO_USER_POOL_ID={self.user_pool.user_pool_id}
COGNITO_APP_CLIENT_ID={self.user_pool_client.user_pool_client_id}
COGNITO_REGION={self.region}

# CORS Configuration
CORS_ORIGINS=["http://localhost:3000", "http://localhost:3001", "http://localhost:5173"]

# Internal API Configuration
INTERNAL_API_KEY=$INTERNAL_API_KEY
EOF

chown appuser:appuser /opt/attendance-saas/.env
chmod 600 /opt/attendance-saas/.env

echo "Environment file created successfully"

# Create application service file
cat > /etc/systemd/system/attendance-saas.service << 'EOF'
[Unit]
Description=Attendance SaaS Application
After=network.target

[Service]
Type=exec
User=appuser
Group=appuser
WorkingDirectory=/opt/attendance-saas
Environment=PATH=/opt/attendance-saas/venv/bin
EnvironmentFile=/opt/attendance-saas/.env
ExecStart=/opt/attendance-saas/venv/bin/uvicorn main:app --host 0.0.0.0 --port {APP_PORT} --workers 4
Restart=always
RestartSec=10

# Logging
StandardOutput=journal
StandardError=journal
SyslogIdentifier=attendance-saas

# Security
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/opt/attendance-saas /var/log/attendance-saas

[Install]
WantedBy=multi-user.target
EOF

# Configure Nginx as reverse proxy
cat > /etc/nginx/conf.d/attendance-saas.conf << 'EOF'
upstream app {{
    server 127.0.0.1:{APP_PORT};
}}

server {{
    listen 80;
    server_name _;
    
    client_max_body_size 10M;
    
    # Health check endpoint
    location /health {{
        proxy_pass http://app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }}
    
    # API endpoints
    location /api/ {{
        proxy_pass http://app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }}
    
    # Static files
    location /static/ {{
        alias /opt/attendance-saas/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }}
    
    # Default location
    location / {{
        proxy_pass http://app;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }}
}}
EOF

# Configure CloudWatch agent
cat > /opt/aws/amazon-cloudwatch-agent/etc/amazon-cloudwatch-agent.json << 'EOF'
{{
    "agent": {{
        "metrics_collection_interval": 60,
        "run_as_user": "root"
    }},
    "logs": {{
        "logs_collected": {{
            "files": {{
                "collect_list": [
                    {{
                        "file_path": "/var/log/attendance-saas/*.log",
                        "log_group_name": "/aws/ec2/attendance-saas-{self.env_name}/application",
                        "log_stream_name": "{{instance_id}}"
                    }},
                    {{
                        "file_path": "/var/log/nginx/error.log",
                        "log_group_name": "/aws/ec2/attendance-saas-{self.env_name}/nginx-error",
                        "log_stream_name": "{{instance_id}}"
                    }},
                    {{
                        "file_path": "/var/log/nginx/access.log",
                        "log_group_name": "/aws/ec2/attendance-saas-{self.env_name}/nginx-access",
                        "log_stream_name": "{{instance_id}}"
                    }}
                ]
            }}
        }}
    }},
    "metrics": {{
        "namespace": "AttendanceSaaS/{self.env_name}",
        "metrics_collected": {{
            "cpu": {{
                "measurement": [
                    "cpu_usage_idle",
                    "cpu_usage_iowait",
                    "cpu_usage_user",
                    "cpu_usage_system"
                ],
                "metrics_collection_interval": 60,
                "totalcpu": false
            }},
            "disk": {{
                "measurement": [
                    "used_percent"
                ],
                "metrics_collection_interval": 60,
                "resources": [
                    "*"
                ]
            }},
            "diskio": {{
                "measurement": [
                    "io_time"
                ],
                "metrics_collection_interval": 60,
                "resources": [
                    "*"
                ]
            }},
            "mem": {{
                "measurement": [
                    "mem_used_percent"
                ],
                "metrics_collection_interval": 60
            }}
        }}
    }}
}}
EOF

# Start services
systemctl enable nginx
systemctl start nginx

systemctl enable attendance-saas
# Note: Don't start the app service yet - we need to deploy the application code first

# Start CloudWatch agent
systemctl enable amazon-cloudwatch-agent
systemctl start amazon-cloudwatch-agent

# Signal CloudFormation that the instance is ready
/opt/aws/bin/cfn-signal -e $? --stack {self.stack_name} --resource AutoScalingGroupASG804C35BE --region {self.region}

echo "EC2 instance setup completed successfully"
"""

    def _create_auto_scaling_group(self) -> None:
        """Create Auto Scaling Group."""
        
        self.auto_scaling_group = autoscaling.AutoScalingGroup(
            self, "AutoScalingGroup",
            auto_scaling_group_name=f"attendance-saas-{self.env_name}-asg",
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            launch_template=self.launch_template,
            
            # Capacity configuration
            min_capacity=self.env_config.ec2_min_capacity,
            desired_capacity=self.env_config.ec2_desired_capacity,
            max_capacity=self.env_config.ec2_max_capacity,
            
            # Health check configuration
            health_check=autoscaling.HealthCheck.elb(grace=Duration.minutes(10)),
            
            
            # Instance refresh configuration
            update_policy=autoscaling.UpdatePolicy.rolling_update(
                min_instances_in_service=1,
                max_batch_size=1,
                pause_time=Duration.minutes(15),
                wait_on_resource_signals=True,
            ),
            # Termination policies
            termination_policies=[
                autoscaling.TerminationPolicy.DEFAULT
            ],
            
            # Enable instance protection for production
            new_instances_protected_from_scale_in=self.env_name == "prod",
            
            # Notifications (can add SNS topic for notifications)
            # notifications=[
            #     autoscaling.NotificationConfiguration(
            #         topic=notification_topic,
            #         scaling_events=autoscaling.ScalingEvents.ALL
            #     )
            # ],
            
            # Signals configuration
            signals=autoscaling.Signals.wait_for_count(
                count=self.env_config.ec2_desired_capacity,
                timeout=Duration.minutes(30)
            )
        )

        # Attach to target group
        self.auto_scaling_group.attach_to_application_target_group(self.target_group)

    def _create_scaling_policies(self) -> None:
        """Create Auto Scaling policies based on CloudWatch metrics."""
        
        # CPU-based target tracking scaling (preferred way)
        self.auto_scaling_group.scale_on_cpu_utilization(
            "CPUTargetTracking",
            target_utilization_percent=70,
            cooldown=Duration.minutes(5)
        )

        # Optional: Request count scaling based on ALB metrics
        self.auto_scaling_group.scale_on_metric(
            "RequestCountScaling",
            metric=self.target_group.metric_request_count_per_target(),
            scaling_steps=[
                autoscaling.ScalingInterval(upper=1000, change=1),
                autoscaling.ScalingInterval(lower=1000, change=2)
            ],
            adjustment_type=autoscaling.AdjustmentType.CHANGE_IN_CAPACITY,
            cooldown=Duration.minutes(3)
        )

    def _create_codedeploy(self) -> None:
        """Create CodeDeploy application and deployment group for CI/CD."""
        
        # Create S3 bucket for deployment artifacts
        self.deployment_bucket = s3.Bucket(
            self, "DeploymentBucket",
            bucket_name=f"attendance-saas-deployments-{self.account}-{self.env_name}",
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="CleanupOldDeployments",
                    expiration=Duration.days(30),
                    enabled=True
                )
            ]
        )
        
        # Grant EC2 instances access to deployment bucket
        self.deployment_bucket.grant_read(self.instance_role)
        
        # Create CodeDeploy Application
        self.codedeploy_app = codedeploy.ServerApplication(
            self, "CodeDeployApplication",
            application_name=f"attendance-saas-{self.env_name}"
        )
        
        # Create CodeDeploy Deployment Group
        self.deployment_group = codedeploy.ServerDeploymentGroup(
            self, "DeploymentGroup",
            application=self.codedeploy_app,
            deployment_group_name=f"attendance-saas-{self.env_name}-dg",
            auto_scaling_groups=[self.auto_scaling_group],
            install_agent=True,
            deployment_config=codedeploy.ServerDeploymentConfig.ONE_AT_A_TIME,
            auto_rollback=codedeploy.AutoRollbackConfig(
                failed_deployment=True,
                stopped_deployment=True
            )
        )

    
    def _create_exports(self) -> None:
        """Export values for use in other stacks."""
        
        # Load Balancer outputs
        cdk.CfnOutput(
            self, "LoadBalancerDNS",
            value=self.alb.load_balancer_dns_name,
            export_name=f"{self.env_name}-LoadBalancer-DNS",
            description="Application Load Balancer DNS name"
        )

        cdk.CfnOutput(
            self, "LoadBalancerArn", 
            value=self.alb.load_balancer_arn,
            export_name=f"{self.env_name}-LoadBalancer-ARN",
            description="Application Load Balancer ARN"
        )

        cdk.CfnOutput(
            self, "TargetGroupArn",
            value=self.target_group.target_group_arn,
            export_name=f"{self.env_name}-TargetGroup-ARN",
            description="Target Group ARN"
        )

        # Auto Scaling Group outputs
        cdk.CfnOutput(
            self, "AutoScalingGroupName",
            value=self.auto_scaling_group.auto_scaling_group_name,
            export_name=f"{self.env_name}-AutoScalingGroup-Name",
            description="Auto Scaling Group name"
        )

        cdk.CfnOutput(
            self, "AutoScalingGroupArn",
            value=self.auto_scaling_group.auto_scaling_group_arn,
            export_name=f"{self.env_name}-AutoScalingGroup-ARN",
            description="Auto Scaling Group ARN"
        )

        # Application URL
        protocol = "https" if self.env_name == "prod" else "http"
        cdk.CfnOutput(
            self, "ApplicationURL",
            value=f"{protocol}://{self.alb.load_balancer_dns_name}",
            export_name=f"{self.env_name}-Application-URL",
            description="Application URL"
        )
        
        # CodeDeploy outputs
        cdk.CfnOutput(
            self, "DeploymentBucketName",
            value=self.deployment_bucket.bucket_name,
            export_name=f"{self.env_name}-DeploymentBucket-Name",
            description="S3 bucket for deployment artifacts"
        )
        
        cdk.CfnOutput(
            self, "CodeDeployApplicationOutput",
            value=self.codedeploy_app.application_name,
            export_name=f"{self.env_name}-CodeDeploy-Application",
            description="CodeDeploy application name"
        )

        # ============================================================
        # SSM Parameters for Lambda/Backend integration
        # ============================================================
        
        # Store ALB DNS in SSM for Lambda to use
        ssm.StringParameter(
            self, "ALBDNSParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/alb/dns",
            string_value=self.alb.load_balancer_dns_name,
            description="ALB DNS name for internal API calls"
        )
        
        cdk.CfnOutput(
            self, "CodeDeployDeploymentGroup",
            value=self.deployment_group.deployment_group_name,
            export_name=f"{self.env_name}-CodeDeploy-DeploymentGroup",
            description="CodeDeploy deployment group name"
        )