"""
Messaging Stack - SQS, SES, and SNS Services

This stack creates:
- SQS queues for async job processing (ticket generation, email sending)
- SES configuration for transactional emails
- SNS topics for notifications and alerts
- Dead letter queues for failed message handling
- CloudWatch alarms for queue monitoring
"""

import aws_cdk as cdk
from aws_cdk import (
    aws_sqs as sqs,
    aws_ses as ses,
    aws_sns as sns,
    aws_sns_subscriptions as subscriptions,
    aws_iam as iam,
    aws_ssm as ssm,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    Duration,
    aws_kms as kms,
    Stack,
)
from constructs import Construct
from config.constants import TICKET_GENERATION_QUEUE, OFFLINE_SYNC_QUEUE


class MessagingStack(cdk.Stack):
    """Stack for messaging services - SQS, SES, and SNS."""

    def __init__(self, scope: Construct, construct_id: str, env_name: str, env_config, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.env_name = env_name
        self.env_config = env_config

        # Create SQS queues
        self._create_sqs_queues()
        
        # Create SNS topics
        self._create_sns_topics()
        
        # Configure SES
        self._configure_ses()
        
        # Create CloudWatch alarms
        self._create_cloudwatch_alarms()
        
        # Store configuration in Parameter Store
        self._create_parameter_store_values()

        # Export values
        self._create_exports()

    def _create_kms_key(self) -> kms.Key:
        """Create KMS key for SNS topic encryption."""
        return kms.Key(
            self, "MessagingKey",
            alias=f"alias/attendance-saas-{self.env_name}-messaging",
            description=f"KMS key for messaging services - {self.env_name}",
            enable_key_rotation=True
        )

    def _create_sqs_queues(self) -> None:
        """Create SQS queues for different async processing tasks."""
        self.notification_queue_key = kms.Key(
            self, "NotificationQueueKey",
            enable_key_rotation=True,
        )
        # Dead Letter Queue for failed messages
        self.dead_letter_queue = sqs.Queue(
            self, "DeadLetterQueue",
            queue_name=f"attendance-saas-{self.env_name}-dlq",
            retention_period=Duration.days(14),  # Keep failed messages for 14 days
            visibility_timeout=Duration.seconds(300)
        )

        # Ticket Generation Queue
        self.ticket_queue = sqs.Queue(
            self, "TicketGenerationQueue",
            queue_name=f"{TICKET_GENERATION_QUEUE}-{self.env_name}",
            
            # Message configuration
            visibility_timeout=Duration.seconds(900),  # Time to process ticket generation
            retention_period=Duration.days(4),  # Keep messages for 4 days
            receive_message_wait_time=Duration.seconds(20),  # Long polling
            
            # Dead letter queue configuration
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,  # Retry 3 times before moving to DLQ
                queue=self.dead_letter_queue
            ),
            
            # Encryption
            encryption=sqs.QueueEncryption.KMS_MANAGED,
            
            # Content-based deduplication for FIFO (if needed)
            # fifo=True,  # Uncomment if you need FIFO ordering
            # content_based_deduplication=True
        )

        # Email Queue for sending emails asynchronously
        self.email_queue = sqs.Queue(
            self, "EmailQueue",
            queue_name=f"attendance-saas-{self.env_name}-email",
            
            # Message configuration
            visibility_timeout=Duration.minutes(10),  # Time to send email
            retention_period=Duration.days(4),
            receive_message_wait_time=Duration.seconds(20),
            
            # Dead letter queue configuration
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=5,  # Retry emails more times
                queue=self.dead_letter_queue
            ),
            
            # Encryption
            encryption=sqs.QueueEncryption.KMS_MANAGED
        )

        # Offline Sync Queue for handling offline data synchronization
        self.offline_sync_queue = sqs.Queue(
            self, "OfflineSyncQueue",
            queue_name=f"{OFFLINE_SYNC_QUEUE}-{self.env_name}",
            
            # Message configuration
            visibility_timeout=Duration.minutes(30),  # Sync operations can take longer
            retention_period=Duration.days(7),  # Keep sync data longer
            receive_message_wait_time=Duration.seconds(20),
            
            # Dead letter queue configuration  
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,
                queue=self.dead_letter_queue
            ),
            
            # Encryption
            encryption=sqs.QueueEncryption.KMS_MANAGED
        )

        # Reports Generation Queue
        self.reports_queue = sqs.Queue(
            self, "ReportsQueue",
            queue_name=f"attendance-saas-{self.env_name}-reports",
            
            # Message configuration
            visibility_timeout=Duration.minutes(45),  # Reports can take time to generate
            retention_period=Duration.days(4),
            receive_message_wait_time=Duration.seconds(20),
            
            # Dead letter queue configuration
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=2,  # Reports are resource-intensive, fewer retries
                queue=self.dead_letter_queue
            ),
            
            # Encryption
            encryption=sqs.QueueEncryption.KMS_MANAGED
        )

        # Notification Queue for in-app notifications
        self.notification_queue = sqs.Queue(
            self, "NotificationQueue",
            queue_name=f"attendance-saas-{self.env_name}-notifications",
            visibility_timeout=Duration.minutes(5),
            retention_period=Duration.days(2),
            receive_message_wait_time=Duration.seconds(20),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,
                queue=self.dead_letter_queue
            ),
            encryption=sqs.QueueEncryption.KMS,
            encryption_master_key=self.notification_queue_key   # <--- use CMK
        )
        

    def _create_sns_topics(self) -> None:
        """Create SNS topics for different notification types."""
        
        # Create KMS key for SNS encryption (production)
        sns_key = self._create_kms_key() if self.env_name == "prod" else None
        
        # System Alerts Topic (for monitoring and alerting)
        self.system_alerts_topic = sns.Topic(
            self, "SystemAlertsTopic",
            topic_name=f"attendance-saas-{self.env_name}-system-alerts",
            display_name="System Alerts",
            
            # KMS encryption for production
            master_key=sns_key
        )

        # User Notifications Topic (for user-facing notifications)
        self.user_notifications_topic = sns.Topic(
            self, "UserNotificationsTopic", 
            topic_name=f"attendance-saas-{self.env_name}-user-notifications",
            display_name="User Notifications",
            master_key=sns_key
        )

        # Event Updates Topic (for real-time event updates)
        self.event_updates_topic = sns.Topic(
            self, "EventUpdatesTopic",
            topic_name=f"attendance-saas-{self.env_name}-event-updates", 
            display_name="Event Updates",
            master_key=sns_key
        )

        # Connect SNS topics to SQS queues for fan-out pattern
        self.user_notifications_topic.add_subscription(
            subscriptions.SqsSubscription(
                self.notification_queue,
                raw_message_delivery=True
            )
        )

        # Email subscriptions for system alerts (in production)
        if self.env_name == "prod":
            # Add email subscription for critical alerts
            self.system_alerts_topic.add_subscription(
                subscriptions.EmailSubscription("admin@yourdomain.com")  # Update with real email
            )

    def _configure_ses(self) -> None:
        """Configure SES for transactional emails."""
        
        # Create SES Configuration Set
        self.configuration_set = ses.CfnConfigurationSet(
            self, "SESConfigurationSet",
            name=f"attendance-saas-{self.env_name}",
            reputation_options={
                "reputationMetricsEnabled": True
            },
            delivery_options={
                "tlsPolicy": "REQUIRE"
            }
        )

        # Add event destinations for tracking
        if self.env_config.enable_detailed_monitoring:
            # CloudWatch event destination for bounce/complaint tracking
            self.configuration_set.add_event_destination(
                "CloudWatchDestination",
                destination=ses.EventDestination.cloud_watch_destination([
                    ses.CloudWatchDimension(
                        dimension_name="MessageTag",
                        dimension_value_source=ses.CloudWatchDimensionSource.MESSAGE_TAG,
                        default_dimension_value="default"
                    )
                ]),
                events=[
                    ses.EmailSendingEvent.SEND,
                    ses.EmailSendingEvent.REJECT,
                    ses.EmailSendingEvent.BOUNCE,
                    ses.EmailSendingEvent.COMPLAINT,
                    ses.EmailSendingEvent.DELIVERY
                ],
                enabled=True
            )

        # Create email templates
        self._create_email_templates()

    def _create_email_templates(self) -> None:
        """Create SES email templates for different use cases."""
        
        # Welcome email template
        self.welcome_template = ses.CfnTemplate(
            self, "WelcomeEmailTemplate",
            template={
                "templateName": f"attendance-saas-{self.env_name}-welcome",
                "subjectPart": "Welcome to {{organizationName}} - Your Account is Ready!",
                "textPart": """
        Hello {{firstName}},

        Welcome to {{organizationName}}! Your account has been successfully created.

        Login Details:
        - Email: {{email}}
        - Temporary Password: {{tempPassword}}

        Please log in and change your password at: {{loginUrl}}

        Best regards,
        The Attendance SaaS Team
                        """,
                        "htmlPart": """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Welcome to {{organizationName}}</title>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2563eb;">Welcome to {{organizationName}}!</h2>
                
                <p>Hello {{firstName}},</p>
                
                <p>Your account has been successfully created. Here are your login details:</p>
                
                <div style="background: #f3f4f6; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <strong>Email:</strong> {{email}}<br>
                    <strong>Temporary Password:</strong> {{tempPassword}}
                </div>
                
                <p>
                    <a href="{{loginUrl}}" style="background: #2563eb; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px;">
                        Log In Now
                    </a>
                </p>
                
                <p><strong>Important:</strong> Please change your password after your first login.</p>
                
                <hr style="margin: 30px 0;">
                <p style="font-size: 14px; color: #666;">
                    Best regards,<br>
                    The Attendance SaaS Team
                </p>
            </div>
        </body>
        </html>
                        """
                    }
        )

        # Ticket email template
        self.ticket_template = ses.CfnTemplate(
            self, "TicketEmailTemplate", 
            template={
                "templateName": f"attendance-saas-{self.env_name}-ticket",
                "subjectPart": "Your Ticket for {{eventName}}",
                "textPart": """
Hello {{attendeeName}},

Your ticket for {{eventName}} is ready!

Event Details:
- Event: {{eventName}}
- Date: {{eventDate}}
- Time: {{eventTime}}
- Location: {{eventLocation}}

Your ticket is attached to this email. Please present it at the event entrance.

Ticket ID: {{ticketId}}

See you at the event!

Best regards,
{{organizationName}}
                """,
                "htmlPart": """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Your Ticket for {{eventName}}</title>
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
        <h2 style="color: #2563eb;">Your Ticket is Ready!</h2>
        
        <p>Hello {{attendeeName}},</p>
        
        <p>Your ticket for <strong>{{eventName}}</strong> is ready!</p>
        
        <div style="background: #f3f4f6; padding: 20px; border-radius: 8px; margin: 20px 0;">
            <h3 style="margin-top: 0; color: #1f2937;">Event Details</h3>
            <p><strong>Event:</strong> {{eventName}}</p>
            <p><strong>Date:</strong> {{eventDate}}</p>
            <p><strong>Time:</strong> {{eventTime}}</p>
            <p><strong>Location:</strong> {{eventLocation}}</p>
            <p><strong>Ticket ID:</strong> <code style="background: #e5e7eb; padding: 2px 4px; border-radius: 3px;">{{ticketId}}</code></p>
        </div>
        
        <div style="background: #fef3c7; border: 1px solid #f59e0b; padding: 15px; border-radius: 5px; margin: 20px 0;">
            <p style="margin: 0;"><strong>Important:</strong> Your ticket is attached to this email. Please present it at the event entrance.</p>
        </div>
        
        <p>See you at the event!</p>
        
        <hr style="margin: 30px 0;">
        <p style="font-size: 14px; color: #666;">
            Best regards,<br>
            {{organizationName}}
        </p>
    </div>
</body>
</html>
                """
            }
        )

        # Password reset template
        self.password_reset_template = ses.CfnTemplate(
            self, "PasswordResetTemplate",
            template={
                "templateName": f"attendance-saas-{self.env_name}-password-reset",
                "subjectPart": "Reset Your Password - Attendance SaaS",
                "textPart": """
Hello {{firstName}},

You requested a password reset for your Attendance SaaS account.

Click the link below to reset your password:
{{resetUrl}}

This link will expire in 1 hour.

If you didn't request this password reset, please ignore this email.

Best regards,
The Attendance SaaS Team
                """,
                "htmlPart": """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Reset Your Password</title>
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
        <h2 style="color: #2563eb;">Reset Your Password</h2>
        
        <p>Hello {{firstName}},</p>
        
        <p>You requested a password reset for your Attendance SaaS account.</p>
        
        <p>
            <a href="{{resetUrl}}" style="background: #dc2626; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px;">
                Reset Password
            </a>
        </p>
        
        <p><strong>This link will expire in 1 hour.</strong></p>
        
        <p>If you didn't request this password reset, please ignore this email.</p>
        
        <hr style="margin: 30px 0;">
        <p style="font-size: 14px; color: #666;">
            Best regards,<br>
            The Attendance SaaS Team
        </p>
    </div>
</body>
</html>
                """
            }
        )

    def _create_cloudwatch_alarms(self) -> None:
        """Create CloudWatch alarms for queue monitoring."""
        
        # Alarm for messages in dead letter queue
        dlq_alarm = cloudwatch.Alarm(
            self, "DeadLetterQueueAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-dlq-messages",
            alarm_description="Messages in dead letter queue",
            metric=self.dead_letter_queue.metric_approximate_number_of_messages_visible(),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD
        )

        # Add SNS action to the alarm
        dlq_alarm.add_alarm_action(
            cw_actions.SnsAction(self.system_alerts_topic)
        )

        # Alarm for high queue depth (ticket generation)
        ticket_queue_alarm = cloudwatch.Alarm(
            self, "TicketQueueDepthAlarm",
            alarm_name=f"attendance-saas-{self.env_name}-ticket-queue-depth",
            alarm_description="High number of pending ticket generation jobs",
            metric=self.ticket_queue.metric_approximate_number_of_messages_visible(),
            threshold=100,  # Alert when more than 100 tickets pending
            evaluation_periods=2,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )

        ticket_queue_alarm.add_alarm_action(
            cw_actions.SnsAction(self.system_alerts_topic)
        )

    def _create_parameter_store_values(self) -> None:
        """Store messaging configuration in Systems Manager Parameter Store."""
        
        # Queue URLs
        ssm.StringParameter(
            self, "TicketQueueUrlParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/queues/ticket-generation/url",
            string_value=self.ticket_queue.queue_url,
            description="Ticket generation queue URL"
        )

        ssm.StringParameter(
            self, "EmailQueueUrlParameter", 
            parameter_name=f"/attendance-saas/{self.env_name}/queues/email/url",
            string_value=self.email_queue.queue_url,
            description="Email queue URL"
        )

        ssm.StringParameter(
            self, "OfflineSyncQueueUrlParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/queues/offline-sync/url", 
            string_value=self.offline_sync_queue.queue_url,
            description="Offline sync queue URL"
        )

        # SNS Topic ARNs
        ssm.StringParameter(
            self, "SystemAlertsTopicParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/sns/system-alerts/arn",
            string_value=self.system_alerts_topic.topic_arn,
            description="System alerts SNS topic ARN"
        )

        ssm.StringParameter(
            self, "UserNotificationsTopicParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/sns/user-notifications/arn",
            string_value=self.user_notifications_topic.topic_arn,
            description="User notifications SNS topic ARN"
        )

        # SES Configuration Set
        ssm.StringParameter(
            self, "SESConfigurationSetParameter",
            parameter_name=f"/attendance-saas/{self.env_name}/ses/configuration-set",
            string_value=self.configuration_set.name,
            description="SES configuration set name"
        )

    def _create_exports(self) -> None:
        """Export values for use in other stacks."""
        
        # Queue URLs
        cdk.CfnOutput(
            self, "TicketQueueUrl",
            value=self.ticket_queue.queue_url,
            export_name=f"{self.env_name}-TicketQueue-URL",
            description="Ticket generation queue URL"
        )

        cdk.CfnOutput(
            self, "EmailQueueUrl",
            value=self.email_queue.queue_url, 
            export_name=f"{self.env_name}-EmailQueue-URL",
            description="Email queue URL"
        )

        cdk.CfnOutput(
            self, "OfflineSyncQueueUrl",
            value=self.offline_sync_queue.queue_url,
            export_name=f"{self.env_name}-OfflineSyncQueue-URL",
            description="Offline sync queue URL"
        )

        # Queue ARNs
        cdk.CfnOutput(
            self, "TicketQueueArn",
            value=self.ticket_queue.queue_arn,
            export_name=f"{self.env_name}-TicketQueue-ARN",
            description="Ticket generation queue ARN"
        )

        # SNS Topic ARNs
        cdk.CfnOutput(
            self, "SystemAlertsTopicArn",
            value=self.system_alerts_topic.topic_arn,
            export_name=f"{self.env_name}-SystemAlerts-TopicArn",
            description="System alerts SNS topic ARN"
        )

        cdk.CfnOutput(
            self, "UserNotificationsTopicArn", 
            value=self.user_notifications_topic.topic_arn,
            export_name=f"{self.env_name}-UserNotifications-TopicArn",
            description="User notifications SNS topic ARN"
        )

        # SES Configuration Set
        cdk.CfnOutput(
            self, "SESConfigurationSetName",
            value=self.configuration_set.name,
            export_name=f"{self.env_name}-SES-ConfigurationSet",
            description="SES configuration set name"
        )