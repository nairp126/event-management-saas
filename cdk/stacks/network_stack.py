"""Network infrastructure stack."""

from constructs import Construct
from aws_cdk import (
    Stack,
    aws_ec2 as ec2,
    aws_logs as logs,
    CfnOutput,
    RemovalPolicy
)
from config.environments import EnvironmentConfig
from config.constants import VPC_CIDR, PUBLIC_SUBNET_CIDRS, PRIVATE_SUBNET_CIDRS, DATABASE_SUBNET_CIDRS
from .base_stack import BaseStack


class NetworkStack(BaseStack):
    """Creates VPC, subnets, NAT gateways, and security groups."""
    
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        env_name: str,
        env_config: EnvironmentConfig,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, env_name, env_config, **kwargs)
        
        # Create VPC
        self.vpc = self._create_vpc()
        
        # Create security groups
        self.alb_security_group = self._create_alb_security_group()
        self.app_security_group = self._create_app_security_group()
        self.database_security_group = self._create_database_security_group()
        
        # Create VPC endpoints for private subnet access to AWS services
        self._create_vpc_endpoints()
        
        # Create outputs
        self._create_outputs()
    
    def _create_vpc(self) -> ec2.Vpc:
        """Create VPC with public, private, and database subnets."""
        return ec2.Vpc(
            self,
            "VPC",
            ip_addresses=ec2.IpAddresses.cidr(VPC_CIDR),
            max_azs=2,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Database",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24
                )
            ],
            enable_dns_hostnames=True,
            enable_dns_support=True,
            # VPC Flow Logs for security audit
            flow_logs={
                "flowlog": ec2.FlowLogOptions(
                    destination=ec2.FlowLogDestination.to_cloud_watch_logs(
                        logs.LogGroup(
                            self,
                            "VPCFlowLogsGroup",
                            log_group_name=f"/aws/vpc/attendance-saas-{self.env_name}/flow-logs",
                            retention=logs.RetentionDays.ONE_MONTH,
                            removal_policy=RemovalPolicy.DESTROY
                        )
                    ),
                    traffic_type=ec2.FlowLogTrafficType.ALL
                )
            }
        )
    
    def _create_alb_security_group(self) -> ec2.SecurityGroup:
        """Create security group for Application Load Balancer."""
        sg = ec2.SecurityGroup(
            self,
            "ALBSecurityGroup",
            vpc=self.vpc,
            description="Security group for Application Load Balancer",
            allow_all_outbound=True
        )
        
        # Allow HTTP and HTTPS traffic
        sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(80),
            description="Allow HTTP traffic"
        )
        sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(443),
            description="Allow HTTPS traffic"
        )
        
        return sg
    
    def _create_app_security_group(self) -> ec2.SecurityGroup:
        """Create security group for application servers."""
        sg = ec2.SecurityGroup(
            self,
            "AppSecurityGroup",
            vpc=self.vpc,
            description="Security group for application servers",
            allow_all_outbound=True
        )
        
        # Allow traffic from ALB
        sg.add_ingress_rule(
            peer=ec2.Peer.security_group_id(self.alb_security_group.security_group_id),
            connection=ec2.Port.tcp(8000),
            description="Allow traffic from ALB"
        )
        
        return sg
    
    def _create_database_security_group(self) -> ec2.SecurityGroup:
        """Create security group for database servers."""
        sg = ec2.SecurityGroup(
            self,
            "DatabaseSecurityGroup",
            vpc=self.vpc,
            description="Security group for database servers",
            allow_all_outbound=False
        )
        
        # Allow PostgreSQL traffic from app servers
        sg.add_ingress_rule(
            peer=ec2.Peer.security_group_id(self.app_security_group.security_group_id),
            connection=ec2.Port.tcp(5432),
            description="Allow PostgreSQL from app servers"
        )
        
        # Allow Redis traffic from app servers
        sg.add_ingress_rule(
            peer=ec2.Peer.security_group_id(self.app_security_group.security_group_id),
            connection=ec2.Port.tcp(6379),
            description="Allow Redis from app servers"
        )
        
        return sg
    
    def _create_outputs(self) -> None:
        """Create CloudFormation outputs."""
        self.create_output("VPCId", self.vpc.vpc_id)
        self.create_output("ALBSecurityGroupId", self.alb_security_group.security_group_id)
        self.create_output("AppSecurityGroupId", self.app_security_group.security_group_id)
        self.create_output("DatabaseSecurityGroupId", self.database_security_group.security_group_id)

    def _create_vpc_endpoints(self) -> None:
        """Create VPC endpoints for private subnet access to AWS services."""
        
        # Gateway endpoint for S3 (free, no hourly charge)
        self.s3_endpoint = self.vpc.add_gateway_endpoint(
            "S3Endpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3,
            subnets=[ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)]
        )
        
        # Interface endpoint for Secrets Manager
        self.secrets_manager_endpoint = self.vpc.add_interface_endpoint(
            "SecretsManagerEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            private_dns_enabled=True
        )
        
        # Interface endpoint for SSM (for Parameter Store)
        self.ssm_endpoint = self.vpc.add_interface_endpoint(
            "SSMEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.SSM,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            private_dns_enabled=True
        )
        
        # Interface endpoint for SQS
        self.sqs_endpoint = self.vpc.add_interface_endpoint(
            "SQSEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.SQS,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            private_dns_enabled=True
        )
        
        # Interface endpoint for CloudWatch Logs
        self.cloudwatch_logs_endpoint = self.vpc.add_interface_endpoint(
            "CloudWatchLogsEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.CLOUDWATCH_LOGS,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            private_dns_enabled=True
        )