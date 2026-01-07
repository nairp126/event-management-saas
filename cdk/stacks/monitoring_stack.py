"""
Monitoring Stack - CloudWatch Monitoring and Alerting

This stack creates:
- CloudWatch dashboards for system monitoring
- CloudWatch alarms for critical metrics
- Log groups for application and infrastructure logs
- SNS topics for alerting
- Custom metrics and composite alarms
"""

"""
Monitoring Stack - CloudWatch Monitoring and Alerting (CDK v2 compatible)

This file is a fixed version of your MonitoringStack that:
- Accepts target_group as a constructor parameter (so TargetGroup metrics can be used)
- Replaces deprecated/removed helper metric calls with explicit cloudwatch.Metric or the new .metrics.* helpers
- Avoids forwarding unknown kwargs into super().__init__
- Keeps your existing functionality (ALB and TargetGroup alarms, ASG, RDS, Redis, SQS alarms, dashboard, SNS topics)

Notes:
- Some CloudWatch metrics for ASG CPU historically used helper methods; the safe cross-version approach is to create explicit Metrics where possible.
- You may want to refine ASG CPU aggregation later (e.g., MetricMath) depending on how you want to aggregate per-instance CPU.
"""

import aws_cdk as cdk
from aws_cdk import (
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    aws_logs as logs,
    aws_sns as sns,
    aws_sns_subscriptions as subscriptions,
    aws_elasticloadbalancingv2 as elbv2,
    aws_autoscaling as autoscaling,
    aws_rds as rds,
    aws_sqs as sqs,
    Duration,
)
from constructs import Construct
from .base_stack import BaseStack


class MonitoringStack(BaseStack):
    """Stack for monitoring, logging, and alerting."""

    def __init__(self, scope: Construct, construct_id: str,
                 alb: elbv2.ApplicationLoadBalancer,
                 target_group: elbv2.ApplicationTargetGroup,
                 auto_scaling_group: autoscaling.AutoScalingGroup,
                 database: rds.DatabaseInstance,
                 redis_cluster,
                 ticket_queue: sqs.Queue,
                 env_name: str, env_config, **kwargs) -> None:
        # Do NOT pass alb/target_group/autoscaling etc into super().__init__()
        super().__init__(scope, construct_id, env_name, env_config, **kwargs)

        # store references
        self.alb = alb
        self.target_group = target_group
        self.auto_scaling_group = auto_scaling_group
        self.database = database
        self.redis_cluster = redis_cluster
        self.ticket_queue = ticket_queue

        # Create log groups
        self._create_log_groups()

        # Create SNS topics for alerting
        self._create_alerting_topics()

        # Create CloudWatch alarms
        self._create_cloudwatch_alarms()

        # Create CloudWatch dashboard
        self._create_dashboard()

        # Export values
        self._create_exports()

    def _create_log_groups(self) -> None:
        """Create CloudWatch log groups for different components."""
        retention_dev = logs.RetentionDays.ONE_MONTH
        retention_prod = logs.RetentionDays.THREE_MONTHS

        self.app_log_group = logs.LogGroup(
            self, "ApplicationLogGroup",
            #log_group_name=f"/aws/ec2/attendance-saas-{self.env_name}/application",
            retention=retention_dev if self.env_name == "dev" else retention_prod,
            removal_policy=cdk.RemovalPolicy.DESTROY if self.env_name == "dev" else cdk.RemovalPolicy.RETAIN
        )

        self.nginx_access_log_group = logs.LogGroup(
            self, "NginxAccessLogGroup",
            #log_group_name=f"/aws/ec2/attendance-saas-{self.env_name}/nginx-access",
            retention=logs.RetentionDays.ONE_WEEK if self.env_name == "dev" else logs.RetentionDays.ONE_MONTH,
            removal_policy=cdk.RemovalPolicy.DESTROY if self.env_name == "dev" else cdk.RemovalPolicy.RETAIN
        )

        self.nginx_error_log_group = logs.LogGroup(
            self, "NginxErrorLogGroup",
            #log_group_name=f"/aws/ec2/attendance-saas-{self.env_name}/nginx-error",
            retention=logs.RetentionDays.ONE_MONTH if self.env_name == "dev" else logs.RetentionDays.THREE_MONTHS,
            removal_policy=cdk.RemovalPolicy.DESTROY if self.env_name == "dev" else cdk.RemovalPolicy.RETAIN
        )

        self.system_log_group = logs.LogGroup(
            self, "SystemLogGroup",
            #log_group_name=f"/aws/ec2/attendance-saas-{self.env_name}/system",
            retention=logs.RetentionDays.ONE_WEEK if self.env_name == "dev" else logs.RetentionDays.ONE_MONTH,
            removal_policy=cdk.RemovalPolicy.DESTROY if self.env_name == "dev" else cdk.RemovalPolicy.RETAIN
        )

        self.lambda_log_group = logs.LogGroup(
            self, "LambdaLogGroup",
            #log_group_name=f"/aws/lambda/attendance-saas-{self.env_name}",
            retention=logs.RetentionDays.TWO_WEEKS if self.env_name == "dev" else logs.RetentionDays.ONE_MONTH,
            removal_policy=cdk.RemovalPolicy.DESTROY if self.env_name == "dev" else cdk.RemovalPolicy.RETAIN
        )

    def _create_alerting_topics(self) -> None:
        """Create SNS topics for different types of alerts."""
        self.critical_alerts_topic = sns.Topic(
            self, "CriticalAlertsTopic",
            topic_name=f"attendance-saas-{self.env_name}-critical-alerts",
            display_name="Critical Alerts - Immediate Attention Required"
        )

        self.warning_alerts_topic = sns.Topic(
            self, "WarningAlertsTopic",
            topic_name=f"attendance-saas-{self.env_name}-warning-alerts",
            display_name="Warning Alerts - Attention Needed"
        )

        self.info_alerts_topic = sns.Topic(
            self, "InfoAlertsTopic",
            topic_name=f"attendance-saas-{self.env_name}-info-alerts",
            display_name="Info Alerts - General Notifications"
        )

        if self.env_name == "prod":
            self.critical_alerts_topic.add_subscription(
                subscriptions.EmailSubscription("admin@yourdomain.com")
            )
            self.warning_alerts_topic.add_subscription(
                subscriptions.EmailSubscription("devops@yourdomain.com")
            )

    def _create_cloudwatch_alarms(self) -> None:
        """Create CloudWatch alarms for monitoring critical metrics."""
        self._create_alb_alarms()
        self._create_asg_alarms()
        self._create_database_alarms()
        self._create_redis_alarms()
        self._create_sqs_alarms()
        self._create_composite_alarms()

    def _create_alb_alarms(self) -> None:
        """Create alarms for Application Load Balancer metrics."""
        # ALB 4XX (client errors) - use AWS/ApplicationELB namespace
        alb_4xx_metric = cloudwatch.Metric(
            namespace="AWS/ApplicationELB",
            metric_name="HTTPCode_ELB_4XX_Count",
            dimensions_map={"LoadBalancer": self.alb.load_balancer_full_name},
            period=Duration.minutes(5),
            statistic="Sum"
        )

        alb_4xx_alarm = cloudwatch.Alarm(
            self, "ALB4XXErrorAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-alb-4xx-errors",
            alarm_description="High rate of 4XX errors from ALB",
            metric=alb_4xx_metric,
            threshold=20,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        alb_4xx_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

        # Target group 5XX (backend/server errors)
        target_5xx_metric = self.target_group.metrics.http_code_target(
            code=elbv2.HttpCodeTarget.TARGET_5XX_COUNT,
            period=Duration.minutes(5),
            statistic="Sum"
        )

        self.alb_5xx_alarm = cloudwatch.Alarm(
            self, "ALB5XXErrorAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-alb-5xx-errors",
            alarm_description="High rate of 5XX errors from targets",
            metric=target_5xx_metric,
            threshold=5,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        self.alb_5xx_alarm.add_alarm_action(cw_actions.SnsAction(self.critical_alerts_topic))

        # Response time (use target group response time metric)
        target_response_time_metric = self.target_group.metrics.target_response_time(
            period=Duration.minutes(5),
            statistic=cloudwatch.Stats.AVERAGE
        )

        alb_response_time_alarm = cloudwatch.Alarm(
            self, "ALBResponseTimeAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-alb-response-time",
            alarm_description="High response time from targets",
            metric=target_response_time_metric,
            threshold=2.0,  # seconds
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        alb_response_time_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

    def _create_asg_alarms(self) -> None:
        """Create alarms for Auto Scaling Group metrics."""
        # CPU utilization: create an EC2 aggregate metric for CPU across the ASG
        # Note: Depending on your aggregation preference you may want MetricMath.
        asg_cpu_metric = cloudwatch.Metric(
            namespace="AWS/EC2",
            metric_name="CPUUtilization",
            dimensions_map={"AutoScalingGroupName": self.auto_scaling_group.auto_scaling_group_name},
            statistic=cloudwatch.Stats.AVERAGE,
            period=Duration.minutes(5)
        )

        asg_cpu_alarm = cloudwatch.Alarm(
            self, "ASGCPUAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-asg-cpu-high",
            alarm_description="High CPU utilization in Auto Scaling Group",
            metric=asg_cpu_metric,
            threshold=90,
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        asg_cpu_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

        # Instance health custom metric
        instance_health_metric = cloudwatch.Metric(
            namespace="AttendanceSaaS/HealthChecks",
            metric_name="FailedHealthChecks",
            dimensions_map={"Environment": self.env_name},
            statistic=cloudwatch.Stats.SUM,
            period=Duration.minutes(5)
        )

        self.instance_health_alarm = cloudwatch.Alarm(
            self, "InstanceHealthAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-instance-health",
            alarm_description="Instance health check failures",
            metric=instance_health_metric,
            threshold=2,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        self.instance_health_alarm.add_alarm_action(cw_actions.SnsAction(self.critical_alerts_topic))

    def _create_database_alarms(self) -> None:
        """Create alarms for RDS database metrics."""
        db_cpu = self.database.metric_cpu_utilization(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(5))
        self.db_cpu_alarm = cloudwatch.Alarm(
            self, "DatabaseCPUAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-db-cpu-high",
            alarm_description="High CPU utilization on RDS database",
            metric=db_cpu,
            threshold=85,
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        self.db_cpu_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

        db_connections = self.database.metric_database_connections(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(5))
        db_connections_alarm = cloudwatch.Alarm(
            self, "DatabaseConnectionsAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-db-connections-high",
            alarm_description="High number of database connections",
            metric=db_connections,
            threshold=80,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        db_connections_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

        db_storage = self.database.metric_free_storage_space(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(15))
        db_storage_alarm = cloudwatch.Alarm(
            self, "DatabaseStorageAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-db-storage-low",
            alarm_description="Low free storage space on RDS database",
            metric=db_storage,
            threshold=2_000_000_000,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.LESS_THAN_THRESHOLD
        )
        db_storage_alarm.add_alarm_action(cw_actions.SnsAction(self.critical_alerts_topic))

        db_read_latency = self.database.metric(
            metric_name="ReadLatency",
            statistic=cloudwatch.Stats.AVERAGE,
            period=Duration.minutes(5)
        )

        db_read_latency_alarm = cloudwatch.Alarm(
            self, "DatabaseReadLatencyAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-db-read-latency-high",
            alarm_description="High read latency on RDS database",
            metric=db_read_latency,
            threshold=0.5,  # 500ms
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )

        db_read_latency_alarm.add_alarm_action(
            cw_actions.SnsAction(self.warning_alerts_topic)
        )

    def _create_redis_alarms(self) -> None:
        """Create alarms for Redis/ElastiCache metrics."""
        cache_cluster_id = None
        # try to determine a sensible CacheClusterId value
        if hasattr(self.redis_cluster, 'attr_redis_endpoint_address'):
            cache_cluster_id = f"attendance-saas-{self.env_name}"
        else:
            cache_cluster_id = f"attendance-saas-{self.env_name}-001"

        redis_cpu_metric = cloudwatch.Metric(
            namespace="AWS/ElastiCache",
            metric_name="CPUUtilization",
            dimensions_map={"CacheClusterId": cache_cluster_id},
            statistic=cloudwatch.Stats.AVERAGE,
            period=Duration.minutes(5)
        )
        redis_cpu_alarm = cloudwatch.Alarm(
            self, "RedisCPUAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-redis-cpu-high",
            alarm_description="High CPU utilization on Redis cluster",
            metric=redis_cpu_metric,
            threshold=80,
            evaluation_periods=3,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        redis_cpu_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

        redis_memory_metric = cloudwatch.Metric(
            namespace="AWS/ElastiCache",
            metric_name="DatabaseMemoryUsagePercentage",
            dimensions_map={"CacheClusterId": cache_cluster_id},
            statistic=cloudwatch.Stats.AVERAGE,
            period=Duration.minutes(5)
        )
        redis_memory_alarm = cloudwatch.Alarm(
            self, "RedisMemoryAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-redis-memory-high",
            alarm_description="High memory utilization on Redis cluster",
            metric=redis_memory_metric,
            threshold=85,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        redis_memory_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

    def _create_sqs_alarms(self) -> None:
        """Create alarms for SQS queue metrics."""
        queue_depth_metric = self.ticket_queue.metric_approximate_number_of_messages_visible(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(5))
        queue_depth_alarm = cloudwatch.Alarm(
            self, "QueueDepthAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-queue-depth-high",
            alarm_description="High number of messages in ticket generation queue",
            metric=queue_depth_metric,
            threshold=50,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        queue_depth_alarm.add_alarm_action(cw_actions.SnsAction(self.warning_alerts_topic))

        queue_age_metric = self.ticket_queue.metric_approximate_age_of_oldest_message(statistic=cloudwatch.Stats.MAXIMUM, period=Duration.minutes(5))
        queue_age_alarm = cloudwatch.Alarm(
            self, "QueueAgeAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-queue-age-high",
            alarm_description="Old messages in ticket generation queue",
            metric=queue_age_metric,
            threshold=1800,
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING
        )
        queue_age_alarm.add_alarm_action(cw_actions.SnsAction(self.critical_alerts_topic))
   
    def _create_composite_alarms(self) -> None:
        """Create composite alarms for complex alerting logic."""
        app_health_composite = cloudwatch.CompositeAlarm(
            self, "ApplicationHealthComposite",
            alarm_rule=cloudwatch.AlarmRule.any_of(
                cloudwatch.AlarmRule.from_alarm(self.alb_5xx_alarm, cloudwatch.AlarmState.ALARM),
                cloudwatch.AlarmRule.from_alarm(self.db_cpu_alarm, cloudwatch.AlarmState.ALARM),
                cloudwatch.AlarmRule.from_alarm(self.instance_health_alarm, cloudwatch.AlarmState.ALARM)
            )
        )
        app_health_composite.add_alarm_action(cw_actions.SnsAction(self.critical_alerts_topic))

    def _create_dashboard(self) -> None:
        """Create CloudWatch dashboard for monitoring."""
        self.dashboard = cloudwatch.Dashboard(
            self, "MonitoringDashboard",
            dashboard_name=f"AttendanceSaaS-{self.env_name}-Dashboard"
        )

        # ALB / TargetGroup metrics for widgets
        alb_request_metric = cloudwatch.Metric(
            namespace="AWS/ApplicationELB",
            metric_name="RequestCount",
            dimensions_map={"LoadBalancer": self.alb.load_balancer_full_name},
            statistic=cloudwatch.Stats.SUM,
            period=Duration.minutes(5)
        )

        target_request_per_target = self.target_group.metrics.request_count_per_target(
            period=Duration.minutes(5),
            statistic=cloudwatch.Stats.SUM
        )

        alb_client_error_metric = cloudwatch.Metric(
            namespace="AWS/ApplicationELB",
            metric_name="HTTPCode_ELB_4XX_Count",
            dimensions_map={"LoadBalancer": self.alb.load_balancer_full_name},
            statistic=cloudwatch.Stats.SUM,
            period=Duration.minutes(5)
        )

        target_5xx_metric = self.target_group.metrics.http_code_target(
            code=elbv2.HttpCodeTarget.TARGET_5XX_COUNT,
            period=Duration.minutes(5),
            statistic=cloudwatch.Stats.SUM
        )

        target_response_time_metric = self.target_group.metrics.target_response_time(
            period=Duration.minutes(5),
            statistic=cloudwatch.Stats.AVERAGE
        )

        alb_widget = cloudwatch.GraphWidget(
            title="Application Load Balancer Metrics",
            left=[alb_request_metric, target_response_time_metric],
            right=[alb_client_error_metric, target_5xx_metric],
            width=12,
            height=6
        )

        asg_widget = cloudwatch.GraphWidget(
            title="Auto Scaling Group Metrics",
            left=[
                cloudwatch.Metric(
                    namespace="AWS/EC2",
                    metric_name="CPUUtilization",
                    dimensions_map={"AutoScalingGroupName": self.auto_scaling_group.auto_scaling_group_name},
                    statistic=cloudwatch.Stats.AVERAGE,
                    period=Duration.minutes(5)
                )
            ],
            right=[
                cloudwatch.Metric(
                    namespace="AWS/AutoScaling",
                    metric_name="GroupDesiredCapacity",
                    dimensions_map={"AutoScalingGroupName": self.auto_scaling_group.auto_scaling_group_name},
                    statistic=cloudwatch.Stats.AVERAGE,
                    period=Duration.minutes(5)
                ),
                cloudwatch.Metric(
                    namespace="AWS/AutoScaling",
                    metric_name="GroupInServiceInstances",
                    dimensions_map={"AutoScalingGroupName": self.auto_scaling_group.auto_scaling_group_name},
                    statistic=cloudwatch.Stats.AVERAGE,
                    period=Duration.minutes(5)
                )
            ],
            width=12,
            height=6
        )

        # RDS metrics manually using CloudWatch Metric
        db_read_latency_metric = cloudwatch.Metric(
            namespace="AWS/RDS",
            metric_name="ReadLatency",
            dimensions_map={"DBInstanceIdentifier": self.database.instance_identifier},
            statistic=cloudwatch.Stats.AVERAGE,
            period=Duration.minutes(5)
        )

        db_write_latency_metric = cloudwatch.Metric(
            namespace="AWS/RDS",
            metric_name="WriteLatency",
            dimensions_map={"DBInstanceIdentifier": self.database.instance_identifier},
            statistic=cloudwatch.Stats.AVERAGE,
            period=Duration.minutes(5)
        )

        database_widget = cloudwatch.GraphWidget(
            title="Database Metrics",
            left=[
                self.database.metric_cpu_utilization(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(5)),
                self.database.metric_database_connections(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(5))
            ],
            right=[
                db_read_latency_metric,
                db_write_latency_metric
            ],
            width=12,
            height=6
        )

        sqs_widget = cloudwatch.GraphWidget(
            title="SQS Queue Metrics",
            left=[self.ticket_queue.metric_approximate_number_of_messages_visible(statistic=cloudwatch.Stats.AVERAGE, period=Duration.minutes(5))],
            right=[self.ticket_queue.metric_approximate_age_of_oldest_message(statistic=cloudwatch.Stats.MAXIMUM, period=Duration.minutes(5))],
            width=12,
            height=6
        )

        app_metrics_widget = cloudwatch.GraphWidget(
            title="Application Custom Metrics",
            left=[
                cloudwatch.Metric(namespace="AttendanceSaaS/Business", metric_name="TicketsGenerated", dimensions_map={"Environment": self.env_name}, statistic=cloudwatch.Stats.SUM, period=Duration.minutes(15)),
                cloudwatch.Metric(namespace="AttendanceSaaS/Business", metric_name="EventsCreated", dimensions_map={"Environment": self.env_name}, statistic=cloudwatch.Stats.SUM, period=Duration.minutes(15))
            ],
            right=[
                cloudwatch.Metric(namespace="AttendanceSaaS/Business", metric_name="ActiveUsers", dimensions_map={"Environment": self.env_name}, statistic=cloudwatch.Stats.MAXIMUM, period=Duration.minutes(15))
            ],
            width=12,
            height=6
        )

        info_widget = cloudwatch.TextWidget(
            markdown=f"""# Attendance SaaS Monitoring Dashboard - {self.env_name.upper()}

    ## Key Metrics to Watch:
    - **ALB Response Time**: Should be < 2 seconds
    - **5XX Errors**: Should be close to 0
    - **CPU Utilization**: Should be < 80% sustained
    - **Database Connections**: Monitor for connection leaks
    - **Queue Depth**: High values indicate processing delays

    ## Alert Thresholds:
    - Critical alerts go to: {self.critical_alerts_topic.topic_name}
    - Warning alerts go to: {self.warning_alerts_topic.topic_name}

    ## Environment: {self.env_name}
    """,
            width=24,
            height=4
        )

        self.dashboard.add_widgets(
            info_widget,
            alb_widget,
            asg_widget,
            database_widget,
            sqs_widget,
            app_metrics_widget
        )
    def _create_exports(self) -> None:
        """Export values for use in other stacks or external tools."""
        self.create_output(
            "DashboardURL",
            f"https://{self.region}.console.aws.amazon.com/cloudwatch/home?region={self.region}#dashboards:name={self.dashboard.dashboard_name}",
            "CloudWatch Dashboard URL"
        )

        self.create_output(
            "CriticalAlertsTopicArn",
            self.critical_alerts_topic.topic_arn,
            "Critical alerts SNS topic ARN"
        )

        self.create_output(
            "WarningAlertsTopicArn",
            self.warning_alerts_topic.topic_arn,
            "Warning alerts SNS topic ARN"
        )

        self.create_output(
            "ApplicationLogGroupName",
            self.app_log_group.log_group_name,
            "Application log group name"
        )
