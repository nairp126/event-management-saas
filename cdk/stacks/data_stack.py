"""
Data Stack - RDS PostgreSQL and ElastiCache Redis

This stack creates:
- RDS PostgreSQL instance with Multi-AZ for production
- ElastiCache Redis cluster for caching and sessions
- Database subnet group
- Parameter groups for optimal configuration
- Secrets Manager for database credentials
- Automated backups and monitoring
"""
import json
import aws_cdk as cdk
from aws_cdk import (
    aws_rds as rds,
    aws_elasticache as elasticache,
    aws_ec2 as ec2,
    aws_secretsmanager as secretsmanager,
    aws_ssm as ssm,
    aws_logs as logs,
    RemovalPolicy,
)
from constructs import Construct
from config.constants import DEFAULT_DATABASE_NAME, POSTGRES_PORT, REDIS_PORT


class DataStack(cdk.Stack):
    """Stack for database services - RDS PostgreSQL and ElastiCache Redis."""

    def __init__(self, scope: Construct, construct_id: str, 
                 vpc: ec2.Vpc, database_security_group: ec2.SecurityGroup,
                 env_name: str, env_config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.vpc = vpc
        self.database_security_group = database_security_group
        self.env_name = env_name
        self.env_config = env_config

        # Create database credentials
        self._create_database_credentials()
        
        # Create RDS PostgreSQL
        self._create_rds_postgresql()
        
        # Create ElastiCache Redis
        self._create_elasticache_redis()
        
        # Store connection details in Parameter Store
        self._create_parameter_store_values()

        # Export values
        self._create_exports()

    def _create_database_credentials(self) -> None:
        """Create database credentials in Secrets Manager."""
        
        # PostgreSQL credentials
        self.database_credentials = secretsmanager.Secret(
            self, "DatabaseCredentials",
            secret_name=f"/attendance-saas/{self.env_name}/database/credentials",
            description=f"PostgreSQL credentials for {self.env_name} environment",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                secret_string_template=json.dumps({"username": "postgres"}),
                generate_string_key="password",
                password_length=32,
                exclude_characters=" %+~`#$&*()|[]{}:;<>?!'/\"\\@",
                include_space=False
            )
        )

        # Redis auth token (for production)
        if self.env_name == "prod":
            self.redis_credentials = secretsmanager.Secret(
                self, "RedisCredentials",
                secret_name=f"/attendance-saas/{self.env_name}/redis/credentials",
                description=f"Redis auth token for {self.env_name} environment",
                generate_secret_string=secretsmanager.SecretStringGenerator(
                    password_length=64,
                    exclude_characters=" %+~`#$&*()|[]{}:;<>?!'/\"\\@=",
                    include_space=False,
                    secret_string_template='{"auth_token": ""}',
                    generate_string_key="auth_token"
                )
            )

    def _create_rds_postgresql(self) -> None:
        """Create RDS PostgreSQL instance."""
        
        # Create DB subnet group
        db_subnet_group = rds.SubnetGroup(
            self, "DatabaseSubnetGroup",
            description=f"Subnet group for PostgreSQL database - {self.env_name}",
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            removal_policy=RemovalPolicy.DESTROY
        )

        # Create custom parameter group
        parameter_group = rds.ParameterGroup(
            self, "DatabaseParameterGroup",
            engine=rds.DatabaseInstanceEngine.postgres(
               version=rds.PostgresEngineVersion.of("15.12", "15")
            ),
            description=f"Custom parameter group for PostgreSQL - {self.env_name}",
            parameters={
                # Connection settings
                "max_connections": "200" if self.env_name == "prod" else "100",
                
                # Memory settings
                "shared_preload_libraries": "pg_stat_statements",
                #"effective_cache_size": "75% of RAM",
                "effective_cache_size": "3072",

                # Logging settings
                "log_statement": "all" if self.env_name == "dev" else "ddl",
                "log_min_duration_statement": "1000",  # Log slow queries > 1s
                
                # Performance settings
                "random_page_cost": "1.1",  # For SSD storage
                "work_mem": "4096",  # in KB → 4MB
                
                # Replication settings (for prod)
               # "wal_level": "replica",
                "max_wal_senders": "5",
                "wal_keep_size": "512"  # new param in PG 13+, replaces wal_keep_segments
            }
        )

        # Create option group (if needed for extensions)
        option_group = rds.OptionGroup(
            self, "DatabaseOptionGroup",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.of("15.12", "15")
            ),
            configurations=[],
            description=f"Option group for PostgreSQL extensions - {self.env_name}"
        )

        # Database instance configuration
        instance_props = {
            "instance_identifier": f"attendance-saas-{self.env_name}",
            "engine": rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.of("15.12", "15")
            ),
            "instance_type": ec2.InstanceType(self.env_config.rds_instance_class),
            
            # Storage configuration
            "allocated_storage": self.env_config.rds_allocated_storage,
            "storage_type": rds.StorageType.GP3,
            "storage_encrypted": True,
            "max_allocated_storage": self.env_config.rds_allocated_storage * 2,  # Auto-scaling
            
            # Network configuration
            "vpc": self.vpc,
            "subnet_group": db_subnet_group,
            "security_groups": [self.database_security_group],
            
            # Database configuration
            "database_name": DEFAULT_DATABASE_NAME,
            "port": POSTGRES_PORT,
            "credentials": rds.Credentials.from_secret(self.database_credentials),
            
            # Parameter and option groups
            "parameter_group": parameter_group,
            "option_group": option_group,
            
            # Backup configuration
            "backup_retention": cdk.Duration.days(self.env_config.rds_backup_retention_days),
            
            "preferred_maintenance_window": "sun:04:00-sun:05:00",  # UTC
            
            # Monitoring
            "monitoring_interval": cdk.Duration.seconds(60) if self.env_config.enable_detailed_monitoring else None,
            "enable_performance_insights": self.env_config.enable_detailed_monitoring,
            "performance_insight_retention": rds.PerformanceInsightRetention.DEFAULT if self.env_config.enable_detailed_monitoring else None,
            
            # Logging
            "cloudwatch_logs_exports": ["postgresql"],
            "cloudwatch_logs_retention": logs.RetentionDays.ONE_MONTH,
            
            # Deletion protection
            "deletion_protection": self.env_config.enable_deletion_protection,
            "delete_automated_backups": not self.env_config.enable_deletion_protection,
            
            # Multi-AZ for production
            "multi_az": self.env_name == "prod",
            
            # Auto minor version upgrade
            "auto_minor_version_upgrade": True,
            
            # Removal policy
            "removal_policy": RemovalPolicy.SNAPSHOT if self.env_config.enable_deletion_protection else RemovalPolicy.DESTROY
        }

        # Create the database instance
        self.database = rds.DatabaseInstance(self, "Database", **instance_props)

        # Create read replica for production
        if self.env_name == "prod":
            self.read_replica = rds.DatabaseInstanceReadReplica(
                self, "DatabaseReadReplica",
                source_database_instance=self.database,
                instance_identifier=f"attendance-saas-{self.env_name}-read-replica",
                instance_type=ec2.InstanceType(self.env_config.rds_instance_class),
                vpc=self.vpc,
                security_groups=[self.database_security_group],
                multi_az=False,  # Read replicas don't need Multi-AZ
                auto_minor_version_upgrade=True,
                deletion_protection=self.env_config.enable_deletion_protection,
                removal_policy=RemovalPolicy.SNAPSHOT  # Preserve data for production replicas
            )

    def _create_elasticache_redis(self) -> None:
        """Create ElastiCache Redis cluster."""
        
        private_subnets = self.vpc.select_subnets(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)
        # Create cache subnet group
        cache_subnet_group = elasticache.CfnSubnetGroup(
            self, "CacheSubnetGroup",
            cache_subnet_group_name=f"attendance-saas-{self.env_name}-cache-subnet",
            description=f"Subnet group for Redis cache - {self.env_name}",
            

            subnet_ids=[subnet.subnet_id for subnet in private_subnets.subnets]
        )
        redis_params = {
            "maxmemory-policy": "allkeys-lru",
            "timeout": "300",
            "tcp-keepalive": "300",
            # single space disables persistence (valid for ElastiCache)
           # "save": " " if self.env_name == "dev" else "900 1 300 10 60 10000"
        }

        # Only add persistence rules for non-dev (avoids empty-string errors)
        if self.env_name != "dev":
            redis_params["save"] = "900 1 300 10 60 10000"  # example persistence rules

        # Create parameter group for Redis
        redis_parameter_group = elasticache.CfnParameterGroup(
            self, "RedisParameterGroup",
            cache_parameter_group_family="redis7",
            description=f"Parameter group for Redis - {self.env_name}",
            properties=redis_params
        )

        # Redis configuration based on environment
        if self.env_name == "prod":
            # Production: Redis cluster with replication
            self.redis_replication_group = elasticache.CfnReplicationGroup(
                self, "RedisReplicationGroup",
                replication_group_id=f"attendance-saas-{self.env_name}",
                description=f"Redis replication group for {self.env_name}",
                
                # Node configuration
                node_type=self.env_config.redis_node_type,
                num_cache_clusters=2,  # Primary + 1 replica
                
                # Network configuration
                cache_subnet_group_name=cache_subnet_group.ref,
                security_group_ids=[self.database_security_group.security_group_id],
                port=REDIS_PORT,
                
                # Parameter group
                cache_parameter_group_name=redis_parameter_group.ref,
                
                # Security
                at_rest_encryption_enabled=True,
                transit_encryption_enabled=True,
                auth_token=self.redis_credentials.secret_value_from_json("auth_token").unsafe_unwrap(),
                
                # Backup
                snapshot_retention_limit=7,
                snapshot_window="03:00-05:00",  # UTC
                preferred_maintenance_window="sun:05:00-sun:07:00",  # UTC
                
                # Automatic failover
                automatic_failover_enabled=True,
                multi_az_enabled=True,
                
                # Logging
                log_delivery_configurations=[
                    elasticache.CfnReplicationGroup.LogDeliveryConfigurationRequestProperty(
                        destination_type="cloudwatch-logs",
                        destination_details=elasticache.CfnReplicationGroup.DestinationDetailsProperty(
                            cloud_watch_logs_details=elasticache.CfnReplicationGroup.CloudWatchLogsDestinationDetailsProperty(
                                log_group=f"/aws/elasticache/redis/{self.env_name}"
                            )
                        ),
                        log_format="text",
                        log_type="slow-log"
                    )
                ]
            )
            
            self.redis_cluster = self.redis_replication_group
            
        else:
            # Development/Staging: Single Redis instance
            self.redis_cache_cluster = elasticache.CfnCacheCluster(
                self, "RedisCacheCluster",
                
                engine="redis",
                engine_version="7.0",
                cache_node_type=self.env_config.redis_node_type,
                num_cache_nodes=1,
                
                # Network configuration
                cache_subnet_group_name=cache_subnet_group.ref,
                vpc_security_group_ids=[self.database_security_group.security_group_id],
                port=REDIS_PORT,
                
                # Parameter group
                cache_parameter_group_name=redis_parameter_group.ref,
                
                # Maintenance
                preferred_maintenance_window="sun:05:00-sun:07:00",  # UTC
                
                # Auto minor version upgrade
                auto_minor_version_upgrade=True
            )
            
            self.redis_cluster = self.redis_cache_cluster

    def _create_parameter_store_values(self) -> None:
        """Store database connection details in Systems Manager Parameter Store."""
        
        # Database connection string (without password)
        database_url_template = f"postgresql://postgres:{{password}}@{self.database.instance_endpoint.hostname}:{POSTGRES_PORT}/{DEFAULT_DATABASE_NAME}"
        
        ssm.StringParameter(
            self, "DatabaseHostParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/database/host",
            string_value=self.database.instance_endpoint.hostname,
            description="Database hostname",
            tier=ssm.ParameterTier.STANDARD
        )

        ssm.StringParameter(
            self, "DatabasePortParameter", 
            parameter_name=f"/attendance-saas/{self.env_name}/database/port",
            string_value=str(POSTGRES_PORT),
            description="Database port",
            tier=ssm.ParameterTier.STANDARD
        )

        ssm.StringParameter(
            self, "DatabaseNameParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/database/name",
            string_value=DEFAULT_DATABASE_NAME,
            description="Database name",
            tier=ssm.ParameterTier.STANDARD
        )

        ssm.StringParameter(
            self, "DatabaseUrlTemplateParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/database/url-template",
            string_value=database_url_template,
            description="Database URL template (replace {password} with actual password)",
            tier=ssm.ParameterTier.STANDARD
        )

        # Redis connection details
        if hasattr(self, 'redis_replication_group'):
            redis_endpoint = f"{self.redis_replication_group.attr_primary_end_point_address}:{REDIS_PORT}"
        else:
            redis_endpoint = f"{self.redis_cache_cluster.attr_redis_endpoint_address}:{REDIS_PORT}"

        ssm.StringParameter(
            self, "RedisEndpointParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/redis/endpoint",
            string_value=redis_endpoint,
            description="Redis endpoint",
            tier=ssm.ParameterTier.STANDARD
        )

    def _create_exports(self) -> None:
        """Export values for use in other stacks."""
        
        # Database outputs
        cdk.CfnOutput(
            self, "DatabaseEndpoint",
            value=self.database.instance_endpoint.hostname,
            export_name=f"{self.env_name}-Database-Endpoint",
            description="RDS PostgreSQL endpoint"
        )

        cdk.CfnOutput(
            self, "DatabasePort",
            value=str(self.database.instance_endpoint.port),
            export_name=f"{self.env_name}-Database-Port",
            description="RDS PostgreSQL port"
        )

        cdk.CfnOutput(
            self, "DatabaseSecretArn",
            value=self.database_credentials.secret_arn,
            export_name=f"{self.env_name}-Database-SecretArn",
            description="Database credentials secret ARN"
        )

        # Redis outputs
        if hasattr(self, 'redis_replication_group'):
            cdk.CfnOutput(
                self, "RedisEndpoint",
                value=self.redis_replication_group.attr_primary_end_point_address,
                export_name=f"{self.env_name}-Redis-Endpoint",
                description="ElastiCache Redis primary endpoint"
            )
            
            cdk.CfnOutput(
                self, "RedisReaderEndpoint", 
                value=self.redis_replication_group.attr_reader_end_point_address,
                export_name=f"{self.env_name}-Redis-ReaderEndpoint",
                description="ElastiCache Redis reader endpoint"
            )
        else:
            cdk.CfnOutput(
                self, "RedisEndpoint",
                value=self.redis_cache_cluster.attr_redis_endpoint_address,
                export_name=f"{self.env_name}-Redis-Endpoint", 
                description="ElastiCache Redis endpoint"
            )

        cdk.CfnOutput(
            self, "RedisPort",
            value=str(REDIS_PORT),
            export_name=f"{self.env_name}-Redis-Port",
            description="ElastiCache Redis port"
        )