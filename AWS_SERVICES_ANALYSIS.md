# AWS Services Analysis - Event Management SaaS

## Overview
This document provides a comprehensive analysis of AWS services used in the CDK stacks, their purposes, interactions, and alternatives.

---

## Services by Stack

### 1. Network Stack (network_stack.py)

#### AWS Services Used:
- **VPC (Virtual Private Cloud)**
  - **Why**: Isolated network environment for all resources
  - **Purpose**: Creates private network with public, private, and isolated subnets
  - **Configuration**: Multi-AZ deployment (2 availability zones), DNS support
  
- **Security Groups**
  - **Why**: Stateful firewall rules for network traffic
  - **Purpose**: 
    - ALB Security Group: Allows HTTP/HTTPS from internet
    - App Security Group: Allows traffic from ALB only
    - Database Security Group: Allows PostgreSQL/Redis from app servers only
  - **Security Model**: Least-privilege access (only required ports)

#### How They Work Together:
- VPC provides network isolation
- Security groups enforce network-level access control
- Subnets provide network segmentation (public/private/isolated)

#### Alternatives:
- **Alternative to VPC**: 
  - *AWS Outposts* (on-premises AWS)
  - *Third-party VPN solutions* (less integrated)
  - *Direct internet deployment* (not recommended for production)
  
- **Alternative to Security Groups**:
  - *Network ACLs* (stateless, subnet-level)
  - *AWS WAF* (application-layer protection)
  - *Third-party firewalls* (Palo Alto, Fortinet)

---

### 2. Compute Stack (compute_stack.py)

#### AWS Services Used:

- **EC2 (Elastic Compute Cloud)**
  - **Why**: Virtual servers to run application
  - **Purpose**: Hosts FastAPI application, Nginx reverse proxy
  - **Configuration**: Amazon Linux 2023, auto-scaling enabled

- **Application Load Balancer (ALB)**
  - **Why**: Distributes traffic, handles SSL termination, health checks
  - **Purpose**: 
    - Routes HTTP/HTTPS traffic to EC2 instances
    - Performs health checks on `/health` endpoint
    - Enables high availability (survives instance failures)
  - **Features**: HTTP to HTTPS redirect, sticky sessions

- **Auto Scaling Group (ASG)**
  - **Why**: Automatically adjusts capacity based on demand
  - **Purpose**: 
    - Scales EC2 instances based on CPU utilization (target: 70%)
    - Scales based on request count
    - Maintains minimum/desired/maximum capacity
  - **Scaling Policies**: 
    - CPU-based target tracking
    - Request count-based step scaling

- **Launch Template**
  - **Why**: Defines EC2 instance configuration
  - **Purpose**: AMI, instance type, security groups, user data script
  - **Features**: Encrypted EBS volumes, IMDSv2 required

- **Target Group**
  - **Why**: Routes traffic from ALB to healthy instances
  - **Purpose**: Health checks, load distribution, deregistration delay

- **IAM Roles & Instance Profiles**
  - **Why**: Grant EC2 permissions to access other AWS services
  - **Permissions**: S3, SQS, Secrets Manager, Parameter Store, CloudWatch, SES

#### How They Work Together:
```
Internet → ALB → Target Group → EC2 Instances (ASG)
                ↓
          Health Checks
                ↓
          Auto Scaling (CPU/Request-based)
```

#### Alternatives:
- **Alternative to EC2**:
  - *AWS ECS/Fargate* (containerized, no server management)
  - *AWS Lambda* (serverless, event-driven)
  - *AWS Elastic Beanstalk* (platform-as-a-service)
  - *AWS App Runner* (containerized, fully managed)
  - *Kubernetes (EKS)* (container orchestration)

- **Alternative to ALB**:
  - *Network Load Balancer (NLB)* (layer 4, lower latency)
  - *Classic Load Balancer (CLB)* (legacy, not recommended)
  - *AWS CloudFront* (global CDN, can front ALB)
  - *Third-party (Nginx, HAProxy)*

- **Alternative to ASG**:
  - *Manual scaling* (not recommended)
  - *Spot instances* (cost optimization)
  - *Reserved instances* (cost optimization for steady state)

---

### 3. Data Stack (data_stack.py)

#### AWS Services Used:

- **RDS PostgreSQL**
  - **Why**: Managed relational database
  - **Purpose**: Primary data store for application data
  - **Configuration**:
    - Multi-AZ for production (high availability)
    - Automated backups (7-30 days retention)
    - Read replica for production (read scaling)
    - Performance Insights enabled
    - CloudWatch logs export
  - **Storage**: GP3, auto-scaling storage

- **ElastiCache Redis**
  - **Why**: In-memory caching and session storage
  - **Purpose**: 
    - Cache frequently accessed data
    - Session storage
    - Rate limiting
  - **Configuration**:
    - Production: Replication group (Multi-AZ, automatic failover)
    - Dev/Staging: Single node cluster
    - Encryption at rest and in transit (production)
    - Auth token (production)

- **Secrets Manager**
  - **Why**: Secure storage of database credentials
  - **Purpose**: 
    - Auto-generates database passwords
    - Rotates credentials automatically
    - Secure access via IAM

- **Systems Manager Parameter Store**
  - **Why**: Store configuration values
  - **Purpose**: 
    - Database connection strings (without passwords)
    - Redis endpoints
    - Application configuration
  - **Tier**: Standard (free tier)

#### How They Work Together:
```
Application → RDS (PostgreSQL) ← Primary Database
           ↓
      ElastiCache (Redis) ← Cache Layer
           ↓
    Secrets Manager ← Credentials
           ↓
    Parameter Store ← Configuration
```

#### Alternatives:
- **Alternative to RDS PostgreSQL**:
  - *Amazon Aurora PostgreSQL* (better performance, auto-scaling)
  - *Amazon Aurora Serverless* (auto-scaling, pay-per-use)
  - *Self-managed PostgreSQL on EC2* (more control, more management)
  - *Amazon DynamoDB* (NoSQL, serverless)
  - *Amazon DocumentDB* (MongoDB-compatible)
  - *Third-party databases* (managed externally)

- **Alternative to ElastiCache Redis**:
  - *Amazon MemoryDB for Redis* (durable, persistent)
  - *Self-managed Redis on EC2* (more control)
  - *Amazon ElastiCache Memcached* (simpler, no persistence)
  - *DynamoDB DAX* (DynamoDB accelerator)
  - *Application-level caching* (in-memory cache)

- **Alternative to Secrets Manager**:
  - *AWS Systems Manager Parameter Store* (lower cost, less features)
  - *HashiCorp Vault* (self-hosted, more features)
  - *Environment variables* (not secure, not recommended)
  - *Hardcoded secrets* (never recommended)

---

### 4. Identity Stack (identity_stack.py)

#### AWS Services Used:

- **Amazon Cognito User Pool**
  - **Why**: Managed user authentication and authorization
  - **Purpose**: 
    - User registration and sign-in
    - Email verification
    - Password management (resets, policies)
    - MFA (multi-factor authentication)
    - Custom attributes (tenant_id, user_role, organization_name)
  - **Features**: 
    - Hosted UI
    - OAuth 2.0 / OpenID Connect
    - Account recovery (email-based)
    - Device tracking

- **Amazon Cognito User Pool Client**
  - **Why**: Application-specific configuration
  - **Purpose**: 
    - OAuth flows (authorization code, implicit)
    - Token configuration (access, ID, refresh tokens)
    - Callback/logout URLs
    - Read/write attributes

- **Amazon Cognito Identity Pool**
  - **Why**: Grants AWS resource access to authenticated users
  - **Purpose**: 
    - Maps Cognito users to IAM roles
    - Enables direct AWS service access (S3, etc.)
    - Supports federated identities

- **IAM Roles**
  - **Why**: Define permissions for authenticated users
  - **Purpose**: 
    - Authenticated role (standard users)
    - Admin role (organization admins)
    - S3 access policies

#### How They Work Together:
```
User → Cognito User Pool (authentication)
    ↓
Cognito User Pool Client (OAuth tokens)
    ↓
Cognito Identity Pool (AWS credentials)
    ↓
IAM Roles (AWS resource access)
```

#### Alternatives:
- **Alternative to Cognito**:
  - *AWS IAM Identity Center (SSO)* (enterprise SSO)
  - *Auth0* (third-party, more features)
  - *Okta* (enterprise identity provider)
  - *Self-built authentication* (more control, more complexity)
  - *Firebase Auth* (Google ecosystem)
  - *Azure AD B2C* (Microsoft ecosystem)

- **Alternative to Cognito Identity Pool**:
  - *AWS STS (Security Token Service)* (manual token management)
  - *Application-level authorization* (no direct AWS access)
  - *API Gateway authorizers* (for API-only access)

---

### 5. Storage Stack (storage_stack.py)

#### AWS Services Used:

- **S3 (Simple Storage Service)**
  - **Why**: Object storage for files and assets
  - **Buckets**:
    1. **Static Assets Bucket**: Images, CSS, JS files
    2. **Tickets Bucket**: Generated tickets, QR codes, PDFs
    3. **Reports Bucket**: Data exports, analytics reports
  - **Features**:
    - Versioning (production)
    - Lifecycle policies (IA → Glacier → Deep Archive)
    - Encryption (S3-managed or KMS)
    - CORS configuration
    - Block public access

- **CloudFront**
  - **Why**: Global CDN for static content
  - **Purpose**: 
    - Caches static assets globally
    - Reduces latency
    - Reduces origin load (S3)
  - **Features**:
    - Origin Access Identity (OAI) for S3
    - HTTP/2 and HTTP/3 support
    - Custom error pages (SPA support)
    - Geographic restrictions (optional)

#### How They Work Together:
```
Users → CloudFront (CDN cache)
       ↓ (cache miss)
    S3 Buckets (origin)
       ↓
    Lifecycle Policies (cost optimization)
```

#### Alternatives:
- **Alternative to S3**:
  - *Amazon EFS* (network file system, shared access)
  - *Amazon EBS* (block storage, attached to EC2)
  - *Google Cloud Storage* (multi-cloud)
  - *Azure Blob Storage* (multi-cloud)
  - *Self-hosted storage* (MinIO, Ceph)

- **Alternative to CloudFront**:
  - *Amazon CloudFront* (no direct alternative, AWS-specific)
  - *Cloudflare* (third-party CDN, more features)
  - *Fastly* (third-party CDN, edge computing)
  - *Akamai* (enterprise CDN)
  - *No CDN* (direct S3 access, higher latency)

---

### 6. Messaging Stack (messaging_stack.py)

#### AWS Services Used:

- **SQS (Simple Queue Service)**
  - **Why**: Asynchronous message queuing
  - **Queues**:
    1. **Ticket Generation Queue**: Async ticket/QR code generation
    2. **Email Queue**: Async email sending
    3. **Offline Sync Queue**: Offline data synchronization
    4. **Reports Queue**: Report generation jobs
    5. **Notification Queue**: In-app notifications
    6. **Dead Letter Queue (DLQ)**: Failed messages
  - **Features**:
    - Long polling (20 seconds)
    - Visibility timeout
    - Dead letter queues
    - KMS encryption
    - Message retention (2-14 days)

- **SNS (Simple Notification Service)**
  - **Why**: Pub/sub messaging and notifications
  - **Topics**:
    1. **System Alerts Topic**: Monitoring alerts
    2. **User Notifications Topic**: User-facing notifications
    3. **Event Updates Topic**: Real-time event updates
  - **Features**:
    - Fan-out pattern (SNS → multiple SQS queues)
    - Email subscriptions
    - Message filtering

- **SES (Simple Email Service)**
  - **Why**: Transactional email sending
  - **Purpose**: 
    - Welcome emails
    - Ticket emails
    - Password reset emails
  - **Features**:
    - Configuration sets (bounce/complaint tracking)
    - Email templates
    - CloudWatch event destinations
    - Reputation monitoring

- **CloudWatch Alarms**
  - **Why**: Monitor queue health
  - **Purpose**: Alert on DLQ messages, high queue depth

#### How They Work Together:
```
Application → SQS Queue → Worker Process
                    ↓ (failure)
              Dead Letter Queue
                    ↓
              CloudWatch Alarm → SNS Topic → Email

Application → SNS Topic → SQS Queue → Worker
                       ↓
                   Email Subscribers
```

#### Alternatives:
- **Alternative to SQS**:
  - *Amazon MQ* (RabbitMQ, ActiveMQ)
  - *Apache Kafka (Amazon MSK)* (high throughput, streaming)
  - *Redis Pub/Sub* (simple, in-memory)
  - *RabbitMQ (self-hosted)*
  - *Database-based queues* (polling, not recommended)

- **Alternative to SNS**:
  - *Amazon EventBridge* (event-driven architecture)
  - *Apache Kafka (MSK)* (streaming events)
  - *Third-party (PubNub, Pusher)*
  - *WebSockets (API Gateway)* (real-time)

- **Alternative to SES**:
  - *SendGrid* (third-party, more features)
  - *Mailgun* (third-party, developer-friendly)
  - *Postmark* (transactional email specialist)
  - *SMTP server (self-hosted)* (not recommended)
  - *Twilio SendGrid*

---

### 7. Monitoring Stack (monitoring_stack.py)

#### AWS Services Used:

- **CloudWatch Logs**
  - **Why**: Centralized log storage and analysis
  - **Log Groups**:
    - Application logs
    - Nginx access/error logs
    - System logs
    - Lambda logs
  - **Features**:
    - Retention policies (1 week to 3 months)
    - Log insights (querying)

- **CloudWatch Metrics**
  - **Why**: System and application metrics
  - **Metrics Tracked**:
    - ALB: Request count, 4XX/5XX errors, response time
    - ASG: CPU utilization, instance count
    - RDS: CPU, connections, storage, latency
    - Redis: CPU, memory utilization
    - SQS: Queue depth, message age
    - Custom business metrics

- **CloudWatch Alarms**
  - **Why**: Automated alerting on metric thresholds
  - **Alarms**:
    - Critical: 5XX errors, database storage, instance health
    - Warning: High CPU, high queue depth, response time
  - **Actions**: SNS notifications

- **CloudWatch Dashboard**
  - **Why**: Visual monitoring and observability
  - **Purpose**: Single pane of glass for system health
  - **Widgets**: ALB, ASG, Database, SQS, Custom metrics

- **SNS Topics (for alerting)**
  - **Why**: Alert distribution
  - **Topics**: Critical, Warning, Info alerts

#### How They Work Together:
```
Resources → CloudWatch Metrics
         ↓
    CloudWatch Alarms (thresholds)
         ↓
    SNS Topics (notifications)
         ↓
    Email / Other Subscribers

Resources → CloudWatch Logs
         ↓
    CloudWatch Logs Insights (querying)

CloudWatch Dashboard (visualization)
```

#### Alternatives:
- **Alternative to CloudWatch**:
  - *Datadog* (third-party, more features)
  - *New Relic* (APM + monitoring)
  - *Prometheus + Grafana* (self-hosted, open-source)
  - *Splunk* (enterprise log analytics)
  - *Elastic Stack (ELK)* (self-hosted)
  - *Azure Monitor* (multi-cloud)
  - *Google Cloud Operations* (multi-cloud)

- **Alternative to CloudWatch Alarms**:
  - *PagerDuty* (incident management)
  - *Opsgenie* (alerting and on-call)
  - *Custom webhooks* (integrate with any system)

---

## Service Interactions & Architecture Flow

### High-Level Architecture Flow:

```
Internet Users
    ↓
CloudFront (CDN) - Static Assets
    ↓
Application Load Balancer (ALB)
    ↓
Auto Scaling Group (ASG) → EC2 Instances
    ↓
Application (FastAPI)
    ↓
├── RDS PostgreSQL (Primary Database)
├── ElastiCache Redis (Cache)
├── S3 Buckets (File Storage)
├── SQS Queues (Async Processing)
└── SES (Email Sending)
```

### Authentication Flow:

```
User → Cognito User Pool (Sign In)
    ↓
Cognito User Pool Client (OAuth Tokens)
    ↓
Application (Validates Tokens)
    ↓
Cognito Identity Pool (AWS Credentials)
    ↓
IAM Roles (S3 Access)
```

### Async Processing Flow:

```
API Request → SQS Queue
           ↓
      Worker Process (EC2/Lambda)
           ↓
      Generate Ticket → S3
           ↓
      Send Email via SES
```

### Monitoring Flow:

```
All Services → CloudWatch Metrics/Logs
           ↓
      CloudWatch Alarms
           ↓
      SNS Topics
           ↓
      Email / Dashboards
```

---

## Key Design Decisions & Rationale

### 1. **Why EC2 instead of Containers/Serverless?**
- **EC2**: More control, easier to debug, familiar operations
- **Alternative**: ECS/Fargate (better for containers), Lambda (better for serverless)

### 2. **Why Multi-AZ for Production?**
- **High Availability**: Survives single AZ failure
- **Database**: RDS Multi-AZ with automatic failover
- **Redis**: Replication group with automatic failover

### 3. **Why Separate Queues?**
- **Separation of Concerns**: Different processing times, retry policies
- **Scalability**: Scale workers independently per queue
- **Priority**: Some jobs are more critical than others

### 4. **Why S3 + CloudFront?**
- **S3**: Durable, scalable object storage
- **CloudFront**: Global CDN reduces latency and origin load
- **Cost**: Pay only for what you use

### 5. **Why Cognito?**
- **Managed**: No infrastructure to manage
- **Security**: Industry-standard OAuth/OIDC
- **Integration**: Seamless AWS service integration

---

## Cost Optimization Strategies

1. **S3 Lifecycle Policies**: Auto-transition to cheaper storage classes (IA → Glacier)
2. **Reserved Instances**: For steady-state EC2/RDS workloads
3. **Spot Instances**: For non-critical workloads
4. **Auto Scaling**: Pay only for what you need
5. **CloudFront**: Reduces S3 data transfer costs
6. **Parameter Store (Standard)**: Free tier for configuration
7. **Multi-AZ**: Only in production (dev/staging use single-AZ)

---

## Security Best Practices Implemented

1. **Network Isolation**: VPC with private subnets
2. **Security Groups**: Least-privilege access
3. **Encryption**: 
   - S3: Encryption at rest
   - RDS: Encryption at rest and in transit
   - Redis: Encryption at rest and in transit (production)
   - SQS: KMS encryption
4. **Secrets Management**: Secrets Manager (not hardcoded)
5. **IAM Roles**: Least-privilege permissions
6. **IMDSv2**: Required on EC2 (prevents SSRF)
7. **HTTPS Only**: ALB redirects HTTP to HTTPS (production)

---

## Summary

This architecture uses **15+ AWS services** working together to create a scalable, secure, and monitored event management SaaS platform. The design follows AWS best practices for:

- **High Availability**: Multi-AZ, Auto Scaling, Load Balancing
- **Security**: Encryption, IAM, VPC isolation
- **Scalability**: Auto Scaling, Queue-based processing
- **Observability**: CloudWatch monitoring and alerting
- **Cost Optimization**: Lifecycle policies, right-sizing

Each service has viable alternatives depending on your specific requirements, budget, and expertise level.

