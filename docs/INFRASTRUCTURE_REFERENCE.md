# Infrastructure Reference Manual

## Event Management SaaS - AWS Architecture

---

## High-Level Architecture Overview

The infrastructure follows a **layered, multi-tier architecture** designed for high availability, security, and scalability. It deploys as 8 interconnected CloudFormation stacks through AWS CDK.

### System Topology

```mermaid
flowchart TB
    subgraph Internet
        Users[Users/Browsers]
        GitHub[GitHub Actions]
    end
    
    subgraph AWS["AWS Cloud (ap-south-1)"]
        subgraph Public["Public Subnets"]
            ALB[Application Load Balancer]
            NAT[NAT Gateway]
        end
        
        subgraph Private["Private Subnets"]
            ASG[Auto Scaling Group]
            EC2[EC2 Instances]
        end
        
        subgraph Database["Isolated Subnets"]
            RDS[(PostgreSQL RDS)]
            Redis[(ElastiCache Redis)]
        end
        
        subgraph Services["AWS Services"]
            Cognito[Cognito User Pool]
            S3Static[S3 Static Assets]
            S3Tickets[S3 Tickets]
            S3Reports[S3 Reports]
            CloudFront[CloudFront CDN]
            SQS[SQS Queues]
            SES[SES Email]
            SNS[SNS Topics]
        end
        
        subgraph Monitoring
            CW[CloudWatch]
            Logs[Log Groups]
            Alarms[Alarms]
        end
        
        subgraph CICD["CI/CD"]
            CodeDeploy[CodeDeploy]
            OIDC[GitHub OIDC]
        end
    end
    
    Users --> CloudFront
    Users --> ALB
    GitHub --> OIDC --> CodeDeploy
    ALB --> EC2
    EC2 --> RDS
    EC2 --> Redis
    EC2 --> S3Tickets
    EC2 --> SQS
    EC2 --> SES
    CloudFront --> S3Static
    EC2 --> Cognito
    EC2 --> CW
```

### Deployment Order

```
1. github-oidc (independent)
2. network-{env}
3. identity-{env}, storage-{env}, data-{env}, messaging-{env} (parallel after network)
4. compute-{env} (depends on all above)
5. monitoring-{env} (depends on compute)
```

---

## Stack Breakdown

### 1. Network Stack (`network_stack.py`)

**Purpose:** Foundation layer providing VPC networking, subnets, security groups, and VPC endpoints for secure AWS service access.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| VPC | `ec2.Vpc` | Multi-AZ VPC with CIDR-defined networking |
| Subnets | Public, Private, Isolated | 3-tier network architecture |
| NAT Gateway | Managed NAT | Outbound internet for private subnets |
| Security Groups | ALB, App, Database | Network-level access control |
| CloudWatch Logs | Flow Logs | VPC traffic auditing |
| VPC Endpoints | S3, SSM, SQS, SecretsManager, CloudWatchLogs | Private access to AWS services |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **max_azs** | 2 | Balance between HA and cost |
| **Subnet Types** | Public, Private, Isolated | Public for ALB, Private for compute, Isolated for databases |
| **S3 Endpoint** | Gateway | Free, no hourly charge |
| **Interface Endpoints** | SSM, SecretsManager, SQS, CloudWatch | Keeps traffic within AWS, improves security |
| **Database SG Outbound** | Disabled | Databases should not initiate connections |

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| VPCId | `{env}-VPC-Id` | VPC identifier |
| ALBSecurityGroupId | `{env}-ALB-SG-Id` | Security group for load balancer |
| AppSecurityGroupId | `{env}-App-SG-Id` | Security group for EC2 instances |
| DatabaseSecurityGroupId | `{env}-Database-SG-Id` | Security group for RDS/Redis |

---

### 2. Identity Stack (`identity_stack.py`)

**Purpose:** Authentication and authorization using AWS Cognito for user management with multi-tenancy support.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| Cognito User Pool | `cognito.UserPool` | User directory with email/password auth |
| Cognito User Pool Client | `UserPoolClient` | Application access to user pool |
| Cognito Identity Pool | `CfnIdentityPool` | Federated identities for AWS resource access |
| IAM Roles | Authenticated, Admin | Role-based AWS access for authenticated users |
| SSM Parameter Store | StringParameter | Store Cognito IDs for backend consumption |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **MFA** | Optional (dev), Required (prod) | Security balance |
| **Password Policy** | Symbols required in prod | Stronger production security |
| **Custom Attributes** | tenant_id, user_role, organization_name | Multi-tenancy support |
| **OAuth Flows** | Authorization Code, Implicit | Support web and mobile apps |
| **Deletion Protection** | Environment-based | Protect prod from accidental deletion |

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| UserPoolId | `{env}-UserPool-ID` | Cognito User Pool ID |
| UserPoolClientId | `{env}-UserPoolClient-ID` | Application client ID |
| IdentityPoolId | `{env}-IdentityPool-ID` | Federated identity pool ID |
| UserPoolDomain | `{env}-UserPoolDomain` | Hosted UI domain |

---

### 3. Storage Stack (`storage_stack.py`)

**Purpose:** Object storage for static assets, generated tickets, and reports with CDN acceleration.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| S3 | Static Bucket | Website files, images, CSS/JS |
| S3 | Tickets Bucket | Generated QR codes, PDF tickets |
| S3 | Reports Bucket | Analytics exports, data reports |
| CloudFront | Distribution | Global CDN for static assets |
| CloudFront OAI | OriginAccessIdentity | Secure S3-to-CloudFront access |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **Public Access** | All buckets BLOCKED | Security - access only via CloudFront/presigned URLs |
| **Static Bucket Encryption** | S3-Managed | Cost-effective for public content |
| **Tickets/Reports Encryption** | KMS-Managed | Sensitive data requires stronger encryption |
| **Versioning** | Enabled for tickets, prod-only for others | Tickets are important documents |
| **Lifecycle Rules** | Transition to IA (30d), Glacier (90-365d) | Cost optimization |
| **CloudFront Price Class** | 100 (dev), ALL (prod) | Cost vs global reach trade-off |

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| StaticBucketName | `{env}-StaticBucket-Name` | Static assets bucket name |
| TicketsBucketName | `{env}-TicketsBucket-Name` | Tickets bucket name |
| ReportsBucketName | `{env}-ReportsBucket-Name` | Reports bucket name |
| CloudFrontDomainName | `{env}-CloudFront-DomainName` | CDN distribution domain |

---

### 4. Data Stack (`data_stack.py`)

**Purpose:** Persistent data layer with PostgreSQL for primary storage and Redis for caching/sessions.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| RDS | PostgreSQL 15 | Primary relational database |
| RDS Read Replica | DatabaseInstanceReadReplica | Read scaling (prod only) |
| ElastiCache | Redis 7 | Session storage, caching, rate limiting |
| Secrets Manager | Secret | Generate and store database credentials |
| SSM Parameter Store | StringParameter | Store connection details |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **Multi-AZ RDS** | Prod only | HA with automatic failover |
| **Storage Type** | GP3 | Better IOPS/cost ratio than GP2 |
| **Storage Encryption** | Enabled | Data-at-rest security |
| **Auto-scaling Storage** | 2x initial | Handle growth without manual intervention |
| **Redis Replication** | Prod: 2 nodes, Dev: 1 node | HA for production |
| **Redis Auth** | Prod only | Additional security layer |
| **Backup Retention** | Environment-based | 7 days (dev) to 30 days (prod) |
| **Performance Insights** | Environment-based | Detailed monitoring for prod |

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| DatabaseEndpoint | `{env}-Database-Endpoint` | RDS hostname |
| DatabasePort | `{env}-Database-Port` | RDS port (5432) |
| DatabaseSecretArn | `{env}-Database-SecretArn` | Secrets Manager ARN |
| RedisEndpoint | `{env}-Redis-Endpoint` | Redis hostname |

---

### 5. Messaging Stack (`messaging_stack.py`)

**Purpose:** Asynchronous processing with SQS queues, email delivery with SES, and pub/sub notifications with SNS.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| SQS | Ticket Queue | Async ticket generation jobs |
| SQS | Email Queue | Email sending jobs |
| SQS | Offline Sync Queue | Mobile offline data sync |
| SQS | Reports Queue | Report generation jobs |
| SQS | Notification Queue | In-app notifications |
| SQS | Dead Letter Queue | Failed message storage |
| SNS | System Alerts Topic | Infrastructure alerts |
| SNS | User Notifications Topic | User-facing notifications |
| SNS | Event Updates Topic | Real-time event changes |
| SES | Configuration Set | Email delivery tracking |
| SES | Templates | Welcome, Ticket, Password Reset emails |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **Queue Encryption** | KMS-Managed | Secure message content |
| **Visibility Timeouts** | 5-45 mins (varies by queue) | Match expected processing time |
| **DLQ Max Receive** | 2-5 retries | Balance reliability vs resource usage |
| **Long Polling** | 20 seconds | Reduce API calls, faster processing |
| **SNS Encryption** | KMS (prod only) | Sensitive notifications |
| **SES TLS** | Required | Secure email transport |

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| TicketQueueUrl | `{env}-TicketQueue-URL` | Ticket generation queue URL |
| EmailQueueUrl | `{env}-EmailQueue-URL` | Email queue URL |
| SystemAlertsTopicArn | `{env}-SystemAlerts-TopicArn` | Alerts SNS topic |
| SESConfigurationSetName | `{env}-SES-ConfigurationSet` | SES config set name |

---

### 6. Compute Stack (`compute_stack.py`)

**Purpose:** Application hosting with EC2 Auto Scaling, load balancing, and CodeDeploy for CI/CD.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| ALB | ApplicationLoadBalancer | HTTP/HTTPS traffic distribution |
| Target Group | ApplicationTargetGroup | Health checks and routing |
| Auto Scaling | AutoScalingGroup | Elastic compute capacity |
| Launch Template | LaunchTemplate | EC2 instance configuration |
| EC2 | Instances (Amazon Linux 2023) | Application runtime |
| IAM | Instance Role, Instance Profile | AWS service access for EC2 |
| CodeDeploy | Application, DeploymentGroup | CI/CD deployments |
| S3 | Deployment Bucket | Store deployment artifacts |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **ALB Subnets** | Public | Internet-facing load balancer |
| **EC2 Subnets** | Private | Security - not directly accessible |
| **IMDSv2** | Required | Prevent SSRF attacks |
| **EBS Encryption** | Enabled | Secure root volume |
| **Health Check Path** | `/health` | Application-level health verification |
| **Scaling Policy** | CPU Target 70% | Scale before performance degrades |
| **CodeDeploy Config** | ONE_AT_A_TIME | Safe rolling deployments |
| **Auto Rollback** | Enabled | Automatic failure recovery |
| **Instance Protection** | Prod only | Prevent accidental termination |

#### User Data Script Highlights
- Installs Python, Node.js, AWS CLI, CloudWatch Agent, CodeDeploy Agent
- Fetches secrets from Secrets Manager and SSM Parameter Store
- Creates systemd service for the FastAPI application
- Configures Nginx as reverse proxy

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| LoadBalancerDNS | `{env}-LoadBalancer-DNS` | ALB DNS name |
| ApplicationURL | `{env}-Application-URL` | Full application URL |
| AutoScalingGroupName | `{env}-AutoScalingGroup-Name` | ASG name |
| CodeDeployApplication | `{env}-CodeDeploy-Application` | CodeDeploy app name |
| DeploymentBucketName | `{env}-DeploymentBucket-Name` | Artifact bucket |

---

### 7. Monitoring Stack (`monitoring_stack.py`)

**Purpose:** Observability with CloudWatch dashboards, alarms, and log aggregation.

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| CloudWatch | Dashboard | Visual monitoring interface |
| CloudWatch | Alarms | Threshold-based alerting |
| CloudWatch | Composite Alarms | Multi-condition alerting |
| CloudWatch Logs | Log Groups | Centralized logging |
| SNS | Alert Topics | Critical, Warning, Info alerts |

#### Alarms Created

| Alarm | Threshold | Action |
|-------|-----------|--------|
| ALB 4XX Errors | >20 in 5min | Warning |
| ALB 5XX Errors | >5 in 5min | **Critical** |
| Response Time | >2 seconds | Warning |
| ASG CPU High | >90% | Warning |
| DB CPU High | >85% | Warning |
| DB Connections High | >80 | Warning |
| DB Storage Low | <2GB | **Critical** |
| Redis CPU High | >80% | Warning |
| Queue Depth High | >50 messages | Warning |
| Queue Age High | >30 min | **Critical** |

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| DashboardURL | `{env}-Dashboard-URL` | Direct link to CloudWatch dashboard |
| CriticalAlertsTopicArn | `{env}-CriticalAlerts-TopicArn` | Critical alerts SNS |
| ApplicationLogGroupName | `{env}-Application-LogGroup` | App log group name |

---

### 8. GitHub OIDC Stack (`github_oidc_stack.py`)

**Purpose:** Secure CI/CD integration with GitHub Actions using OIDC federation (no long-lived credentials).

#### AWS Services Used

| Service | Resource | Purpose |
|---------|----------|---------|
| IAM | OpenIdConnectProvider | GitHub OIDC federation |
| IAM | Role | WebIdentity assumed role for deployments |

#### Configuration Decisions

| Config | Setting | Rationale |
|--------|---------|-----------|
| **OIDC Audience** | sts.amazonaws.com | Standard AWS STS audience |
| **Branch Restrictions** | main, develop | Only deploy from approved branches |
| **Environment Restrictions** | production, staging, dev | Support GitHub environments |
| **Max Session Duration** | 1 hour | Limit exposure window |
| **Permissions** | Least-privilege for CDK | No AdministratorAccess |

#### IAM Permissions Granted

- CloudFormation: Full (required for CDK)
- S3: CDK asset buckets + deployment bucket
- SSM: CDK bootstrap parameters
- IAM: PassRole for CDK execution role
- ECR: Docker image management
- CodeDeploy: Deployment operations

#### Outputs

| Output | Export Name | Description |
|--------|-------------|-------------|
| OIDCProviderArn | `{stack}-OIDCProviderArn` | Provider ARN |
| DeployRoleArn | `{stack}-DeployRoleArn` | Role ARN for GitHub Actions |
| BootstrapCommand | - | CDK bootstrap command with trust |

---

## Cross-Stack Dependencies

```mermaid
graph TD
    N[Network Stack] --> D[Data Stack]
    N --> C[Compute Stack]
    N --> I[Identity Stack]
    N --> S[Storage Stack]
    N --> M[Messaging Stack]
    
    D --> C
    I --> C
    S --> C
    M --> C
    
    C --> Mon[Monitoring Stack]
    D --> Mon
    M --> Mon
    
    G[GitHub OIDC] -.-> C
    
    subgraph "Shared Resources"
        D -->|database, credentials, redis| C
        I -->|user_pool, client| C
        S -->|static_bucket, tickets_bucket| C
        M -->|ticket_queue| C
        N -->|vpc, security_groups| D
        N -->|vpc, security_groups| C
    end
```

### Dependency Flow

| From Stack | To Stack | Resources Passed |
|------------|----------|------------------|
| **Network** → Data | `vpc`, `database_security_group` |
| **Network** → Compute | `vpc`, `alb_security_group`, `app_security_group` |
| **Data** → Compute | `database`, `database_credentials`, `redis_cluster` |
| **Identity** → Compute | `user_pool`, `user_pool_client` |
| **Storage** → Compute | `static_bucket`, `tickets_bucket` |
| **Messaging** → Compute | `ticket_queue` |
| **Compute** → Monitoring | `alb`, `target_group`, `auto_scaling_group` |
| **Data** → Monitoring | `database`, `redis_cluster` |
| **Messaging** → Monitoring | `ticket_queue` |

---

## Environment Configuration

The infrastructure uses environment-based configuration (`dev`, `staging`, `prod`) defined in `config/environments.py`:

| Setting | Dev | Staging | Prod |
|---------|-----|---------|------|
| **EC2 Instance Type** | t3.small | t3.medium | t3.large |
| **EC2 Min/Desired/Max** | 1/1/2 | 1/2/4 | 2/4/10 |
| **RDS Instance Class** | db.t3.micro | db.t3.small | db.r5.large |
| **RDS Multi-AZ** | No | No | Yes |
| **Redis Node Type** | cache.t3.micro | cache.t3.small | cache.r5.large |
| **Deletion Protection** | No | No | Yes |
| **Detailed Monitoring** | No | Yes | Yes |
| **CloudFront Price Class** | 100 | 100 | ALL |

---

## Cost Optimization Strategies

1. **VPC Endpoints**: Gateway endpoint for S3 (free), interface endpoints for reduced NAT costs
2. **Single NAT Gateway** (dev): Multi-AZ NAT is expensive
3. **Spot Instances**: Consider for non-prod ASG
4. **S3 Lifecycle Rules**: Auto-transition to cheaper storage classes
5. **Reserved Instances**: For prod RDS and Redis with predictable workloads
6. **CloudFront Price Class 100**: Limit edge locations in dev

---

## Security Highlights

| Layer | Security Measure |
|-------|------------------|
| **Network** | VPC isolation, security groups, VPC Flow Logs |
| **Compute** | IMDSv2 required, encrypted EBS, private subnets |
| **Database** | Encryption at rest, isolated subnets, no public access |
| **Secrets** | Secrets Manager with auto-rotation capability |
| **IAM** | Least-privilege, CDK grants for type-safe permissions |
| **CICD** | OIDC federation (no stored credentials) |
| **Encryption** | KMS-managed for sensitive data, S3-managed for static |
