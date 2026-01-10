# CI/CD Pipeline Reference Guide

## Event Management SaaS - Deployment Documentation

**Version:** 1.0  
**Last Updated:** January 2026  
**Audience:** DevOps Engineers, Backend Developers

---

## Table of Contents

1. [Pipeline Architecture](#1-pipeline-architecture)
2. [Workflow Breakdown](#2-workflow-breakdown-deploy-cdkyml)
3. [Deployment Logic](#3-deployment-logic-appspecyml)
4. [Configuration Management](#4-configuration-management)
5. [Troubleshooting & Rollbacks](#5-troubleshooting--rollbacks)

---

## 1. Pipeline Architecture

### The "Big Picture"

The CI/CD pipeline follows an **Artifact Strategy** pattern where code is packaged in GitHub Actions, uploaded to S3, and then pulled by EC2 instances via CodeDeploy.

### Visual Flow

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant GH as GitHub
    participant GA as GitHub Actions
    participant S3 as S3 Bucket
    participant CD as CodeDeploy
    participant EC2 as EC2 Instance
    participant SSM as SSM/Secrets
    participant RDS as PostgreSQL
    
    Dev->>GH: git push main
    GH->>GA: Trigger workflow
    
    rect rgb(50, 50, 80)
        Note over GA: BUILD PHASE
        GA->>GA: Checkout code
        GA->>GA: Authenticate via OIDC
        GA->>GA: zip backend/ → artifact.zip
        GA->>S3: Upload artifact.zip
    end
    
    rect rgb(50, 80, 50)
        Note over GA,CD: DEPLOY PHASE
        GA->>CD: create-deployment
        CD->>EC2: Pull artifact from S3
        EC2->>EC2: Extract to /opt/attendance-saas/app
    end
    
    rect rgb(80, 50, 50)
        Note over EC2,RDS: HOOK EXECUTION
        EC2->>EC2: BeforeInstall: stop_application.sh
        EC2->>EC2: AfterInstall: install_dependencies.sh
        EC2->>RDS: alembic upgrade head
        EC2->>SSM: Fetch configuration
        EC2->>EC2: ApplicationStart: start_application.sh
        EC2->>EC2: Generate .env from SSM
        EC2->>EC2: Create systemd service
        EC2->>EC2: systemctl restart
        EC2->>EC2: ValidateService: validate_service.sh
        EC2->>EC2: curl localhost:8000/health
    end
    
    rect rgb(50, 80, 80)
        Note over GA: VERIFICATION
        GA->>EC2: Health check via ALB
        GA-->>Dev: Deployment complete ✓
    end
```

### Why the Artifact Strategy?

| Aspect | Artifact Strategy (S3 + CodeDeploy) | Git Clone on Server |
|--------|-------------------------------------|---------------------|
| **Security** | ✅ No Git credentials on servers | ❌ Requires deploy keys or tokens |
| **Authentication** | ✅ IAM roles (temporary credentials) | ❌ Long-lived credentials stored |
| **Reproducibility** | ✅ Exact artifact version deployed | ❌ May differ if branch updated |
| **Audit Trail** | ✅ S3 versioning + CodeDeploy history | ❌ Manual logging required |
| **Rollback** | ✅ Redeploy previous S3 artifact | ❌ git checkout complexity |
| **Network** | ✅ S3 via VPC endpoint (private) | ❌ GitHub access required |
| **Speed** | ✅ Pre-packaged, fast extraction | ❌ Clone + checkout time |

### Security Benefits

1. **No GitHub Tokens on EC2**: Servers never have access to your Git repository
2. **IAM-Based Access**: EC2 instances use instance roles to access S3
3. **VPC Endpoints**: S3 access stays within AWS network (no internet)
4. **Immutable Artifacts**: Each deployment is a specific zip file (SHA-tagged)
5. **Least Privilege**: CodeDeploy agent only needs S3 read access

---

## 2. Workflow Breakdown (deploy-cdk.yml)

**File:** `.github/workflows/deploy-cdk.yml`

### Trigger Configuration

```yaml
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
```

| Trigger | Action |
|---------|--------|
| **Push to `main`** | Full deployment (CDK + Backend + Verify) |
| **PR to `main`** | CDK Diff only (preview changes, no deploy) |

### Jobs Overview

```mermaid
graph LR
    A[changes] --> B[deploy-infrastructure]
    B --> C[deploy-backend]
    C --> D[verify]
    
    style A fill:#e1f5fe
    style B fill:#fff3e0
    style C fill:#e8f5e9
    style D fill:#fce4ec
```

### Job 1: Detect Changes

**Purpose:** Determine which components need deployment

```yaml
jobs:
  changes:
    outputs:
      cdk: ${{ steps.filter.outputs.cdk }}
      backend: ${{ steps.filter.outputs.backend }}
      frontend: ${{ steps.filter.outputs.frontend }}
```

| Path Pattern | Output Variable | Effect |
|--------------|-----------------|--------|
| `cdk/**` | `cdk: true` | Triggers infrastructure deployment |
| `backend/**` | `backend: true` | Triggers CodeDeploy |
| `frontend/**` | `frontend: true` | (Future: S3 sync) |

---

### Job 2: Deploy Infrastructure

**Purpose:** Deploy AWS infrastructure via CDK

**Condition:** `needs.changes.outputs.cdk == 'true' || github.event_name == 'push'`

#### Steps Breakdown

| Step | Action | Notes |
|------|--------|-------|
| Checkout | `actions/checkout@v4` | Get repository code |
| Setup Python | `actions/setup-python@v5` | Python 3.11 for CDK |
| Cache pip | `actions/cache@v4` | Speed up subsequent runs |
| Setup Node | `actions/setup-node@v4` | Node 20 for CDK CLI |
| Cache npm | `actions/cache@v4` | Cache CDK packages |
| **AWS OIDC Auth** | `aws-actions/configure-aws-credentials@v4` | Federated authentication |
| Install CDK | `npm install -g aws-cdk` | Install CDK CLI |
| Install Python deps | `pip install -r requirements.txt` | CDK constructs |
| CDK Synth | `cdk synth --quiet` | Generate CloudFormation |
| CDK Diff | `cdk diff --all` | PR only: preview changes |
| **CDK Deploy** | `cdk deploy --all` | Push only: deploy stacks |

---

### Job 3: Deploy Backend (CodeDeploy)

**Purpose:** Package and deploy backend application

**Condition:** `needs.changes.outputs.backend == 'true' || github.event_name == 'push'`

#### Steps Breakdown

| Step | Command | Purpose |
|------|---------|---------|
| Checkout | `actions/checkout@v4` | Get backend code |
| AWS Auth | Configure OIDC | Authenticate to AWS |
| Get Bucket | `aws cloudformation describe-stacks` | Fetch S3 bucket name from stack outputs |
| Package | `zip -r backend-$SHA.zip .` | Create deployment artifact |
| Upload S3 | `aws s3 cp *.zip s3://bucket/` | Upload artifact |
| Deploy | `aws deploy create-deployment` | Trigger CodeDeploy |
| Wait | `aws deploy wait deployment-successful` | Block until complete |

#### Package Exclusions

```bash
zip -r ../backend-$SHA.zip . \
  -x "*.pyc" \
  -x "__pycache__/*" \
  -x "*.env" \          # Never include secrets!
  -x "venv/*" \
  -x ".venv/*" \
  -x "*.git*"
```

---

### Job 4: Verify Deployment

**Purpose:** Confirm application is healthy post-deploy

```yaml
verify:
  needs: deploy-backend
  if: github.ref == 'refs/heads/main' && github.event_name == 'push'
```

| Step | Action |
|------|--------|
| Get ALB URL | Fetch load balancer DNS from stack outputs |
| Health Check | `curl -f $ALB_URL/health` |

---

### AWS Authentication (OIDC)

The pipeline uses **OpenID Connect Federation** for secure, credential-free AWS access.

```yaml
permissions:
  id-token: write  # Required for OIDC token
  contents: read

- name: Configure AWS Credentials (OIDC)
  uses: aws-actions/configure-aws-credentials@v4
  with:
    role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
    aws-region: ${{ vars.AWS_REGION }}
    role-session-name: GitHubActions-CDK-Deploy
```

#### How OIDC Works

```mermaid
sequenceDiagram
    participant GH as GitHub Actions
    participant OIDC as GitHub OIDC Provider
    participant STS as AWS STS
    participant IAM as IAM Role
    
    GH->>OIDC: Request OIDC token
    OIDC-->>GH: JWT token (claims: repo, branch, workflow)
    GH->>STS: AssumeRoleWithWebIdentity(JWT, role-arn)
    STS->>IAM: Validate trust policy
    IAM-->>STS: Role allowed for this repo/branch
    STS-->>GH: Temporary credentials (15 min - 1 hour)
    GH->>GH: Use credentials for AWS CLI/SDK
```

#### Benefits Over Static Credentials

| Feature | OIDC | Static Keys |
|---------|------|-------------|
| Credential Rotation | Automatic (per-job) | Manual |
| Blast Radius | Limited to session | Full account access |
| Audit Trail | Each job has unique session | Shared credential |
| Branch Restrictions | Built into trust policy | None |
| Secret Exposure Risk | None (no secrets stored) | High |

---

## 3. Deployment Logic (appspec.yml)

**File:** `backend/appspec.yml`

### File Mapping

```yaml
files:
  - source: /
    destination: /opt/attendance-saas/app
    overwrite: yes
```

| Property | Value | Meaning |
|----------|-------|---------|
| `source` | `/` | Root of extracted zip |
| `destination` | `/opt/attendance-saas/app` | Target directory on EC2 |
| `overwrite` | `yes` | Replace existing files |

---

### Lifecycle Hooks

```yaml
hooks:
  BeforeInstall:
    - location: scripts/stop_application.sh
      timeout: 60
      runas: root
  
  AfterInstall:
    - location: scripts/install_dependencies.sh
      timeout: 300
      runas: root
  
  ApplicationStart:
    - location: scripts/start_application.sh
      timeout: 60
      runas: root
  
  ValidateService:
    - location: scripts/validate_service.sh
      timeout: 120
      runas: root
```

### Hook Execution Order

```mermaid
graph TD
    A[ApplicationStop] --> B[DownloadBundle]
    B --> C[BeforeInstall]
    C --> D[Install - Extract Files]
    D --> E[AfterInstall]
    E --> F[ApplicationStart]
    F --> G[ValidateService]
    
    style C fill:#ffcdd2
    style E fill:#c8e6c9
    style F fill:#bbdefb
    style G fill:#fff9c4
```

---

### Hook Details

#### 1. BeforeInstall: `stop_application.sh`

| Property | Value |
|----------|-------|
| **Timeout** | 60 seconds |
| **Runs As** | root |
| **Purpose** | Gracefully stop the running application |

**Actions:**
```bash
# Check if service is running
if systemctl is-active --quiet attendance-saas; then
    systemctl stop attendance-saas
fi
```

**Why Root?** Requires `systemctl` privileges to stop system services.

---

#### 2. AfterInstall: `install_dependencies.sh`

| Property | Value |
|----------|-------|
| **Timeout** | 300 seconds (5 min) |
| **Runs As** | root |
| **Purpose** | Set up Python environment and run migrations |

**Actions:**

| Step | Command | Purpose |
|------|---------|---------|
| 1 | `mkdir -p /opt/attendance-saas` | Ensure directories exist |
| 2 | `python3 -m venv /opt/attendance-saas/venv` | Create virtual environment |
| 3 | `pip install --upgrade pip` | Update pip |
| 4 | `pip install -r requirements.txt` | Install dependencies |
| 5 | `alembic upgrade head` | Run database migrations |
| 6 | `chown -R appuser:appuser /opt/attendance-saas` | Fix permissions |

**Why Root?** Needs to create directories, modify system files, and set ownership.

> **Note:** Migrations run during deployment, not application start. This ensures database schema is ready before the app starts.

---

#### 3. ApplicationStart: `start_application.sh`

| Property | Value |
|----------|-------|
| **Timeout** | 60 seconds |
| **Runs As** | root |
| **Purpose** | Fetch config, generate .env, start systemd service |

**Actions:**

| Step | Action | Source |
|------|--------|--------|
| 1 | Fetch database host | SSM: `/attendance-saas/dev/database/host` |
| 2 | Fetch database port | SSM: `/attendance-saas/dev/database/port` |
| 3 | Fetch database name | SSM: `/attendance-saas/dev/database/name` |
| 4 | Fetch Redis endpoint | SSM: `/attendance-saas/dev/redis/endpoint` |
| 5 | Fetch Cognito IDs | SSM: `/attendance-saas/dev/cognito/*` |
| 6 | Fetch S3 buckets | SSM: `/attendance-saas/dev/buckets/*` |
| 7 | Fetch DB credentials | Secrets Manager: `/attendance-saas/dev/database/credentials` |
| 8 | **Generate .env file** | Write all values to `/opt/attendance-saas/.env` |
| 9 | Create systemd service | Write `/etc/systemd/system/attendance-saas.service` |
| 10 | `systemctl daemon-reload` | Reload systemd |
| 11 | `systemctl restart attendance-saas` | Start application |

**Why Root?** Requires systemd access and writing to `/etc`.

---

#### 4. ValidateService: `validate_service.sh`

| Property | Value |
|----------|-------|
| **Timeout** | 120 seconds |
| **Runs As** | root |
| **Purpose** | Verify application is healthy |

**Actions:**

| Step | Check | Failure Action |
|------|-------|----------------|
| 1 | `.env` file exists | Log error |
| 2 | `systemctl is-active attendance-saas` | Exit 1 if not running |
| 3 | `curl localhost:8000/health` (10 retries) | Exit 1 if fails |
| 4 | If failed: dump logs, processes, ports | Diagnostic output |

**Why Root?** Needs to read service status and system logs.

---

## 4. Configuration Management

### Secrets Flow

```mermaid
graph LR
    subgraph "GitHub Secrets"
        A[AWS_ROLE_ARN]
    end
    
    subgraph "AWS SSM Parameter Store"
        B1[/database/host]
        B2[/database/port]
        B3[/cognito/user-pool-id]
        B4[/buckets/static/name]
    end
    
    subgraph "AWS Secrets Manager"
        C[/database/credentials]
    end
    
    subgraph "EC2 Instance"
        D[.env file]
        E[Environment Variables]
        F[FastAPI App]
    end
    
    A -->|OIDC Auth| B1
    A -->|OIDC Auth| C
    
    B1 --> D
    B2 --> D
    B3 --> D
    B4 --> D
    C -->|username, password| D
    
    D -->|EnvironmentFile=| E
    E --> F
```

### The .env Generation Process

**Critical Script:** `start_application.sh`

The script fetches **resolved values** from AWS, not literal commands:

```bash
# CORRECT: Fetch and resolve
DATABASE_HOST=$(aws ssm get-parameter \
  --name "/attendance-saas/${ENV_NAME}/database/host" \
  --query "Parameter.Value" \
  --output text \
  --region ${AWS_REGION})

# Write the RESOLVED value
cat > /opt/attendance-saas/.env << ENVEOF
DATABASE_HOST=${DATABASE_HOST}
ENVEOF
```

### Common .env Errors

| Error | Cause | Solution |
|-------|-------|----------|
| `DATABASE_HOST=$(aws ssm...)` in .env | Script wrote command, not result | Ensure script uses `$()` to execute |
| `Pydantic ValidationError` | Empty or missing values | Check SSM parameters exist |
| `password: None` | Secrets Manager fetch failed | Verify secret path and IAM permissions |

### SSM Parameter Paths

| Parameter | Path | Type |
|-----------|------|------|
| Database Host | `/attendance-saas/{env}/database/host` | String |
| Database Port | `/attendance-saas/{env}/database/port` | String |
| Database Name | `/attendance-saas/{env}/database/name` | String |
| Redis Endpoint | `/attendance-saas/{env}/redis/endpoint` | String |
| Cognito User Pool | `/attendance-saas/{env}/cognito/user-pool-id` | String |
| Cognito Client | `/attendance-saas/{env}/cognito/app-client-id` | String |
| S3 Static Bucket | `/attendance-saas/{env}/buckets/static/name` | String |
| S3 Tickets Bucket | `/attendance-saas/{env}/buckets/tickets/name` | String |
| SQS Queue URL | `/attendance-saas/{env}/queues/ticket-generation/url` | String |

### Secrets Manager Paths

| Secret | Path | Keys |
|--------|------|------|
| Database Credentials | `/attendance-saas/{env}/database/credentials` | `username`, `password` |

---

## 5. Troubleshooting & Rollbacks

### Log Locations

| Log | Location | Command |
|-----|----------|---------|
| **CodeDeploy Agent** | `/var/log/aws/codedeploy-agent/` | `cat codedeploy-agent.log` |
| **Deployment Logs** | `/opt/codedeploy-agent/deployment-root/` | Navigate to deployment ID |
| **Hook Stdout** | `/opt/codedeploy-agent/deployment-root/{id}/{group}/logs/` | `cat scripts.log` |
| **Application Logs** | journalctl | `journalctl -u attendance-saas -n 100` |
| **systemd Status** | systemctl | `systemctl status attendance-saas` |

### Checking Deployment Status

```bash
# Find deployment logs directory
cd /opt/codedeploy-agent/deployment-root/

# List recent deployments
ls -lt

# View specific deployment
cat {deployment-id}/{group-id}/logs/scripts.log
```

### Common Failure Modes

#### 1. S3 Access Denied

**Symptom:** CodeDeploy fails on DownloadBundle

**Cause:** EC2 instance role missing S3 permissions

**Solution:**
```bash
# Check instance role
aws sts get-caller-identity

# Verify S3 access
aws s3 ls s3://your-deployment-bucket/
```

**Fix:** Add S3 read permissions to EC2 instance role.

---

#### 2. Pydantic ValidationError

**Symptom:** Application fails to start; validation errors in logs

**Cause:** Missing or malformed environment variables

**Diagnosis:**
```bash
# Check .env content
cat /opt/attendance-saas/.env

# Look for literal strings (should be resolved values)
grep '\$(' /opt/attendance-saas/.env  # Should return nothing
```

**Fix:** Ensure `start_application.sh` properly resolves SSM values.

---

#### 3. Database Connection Failed

**Symptom:** `alembic upgrade head` fails; app can't connect to DB

**Cause:** Security group misconfiguration or wrong credentials

**Diagnosis:**
```bash
# Test database connectivity
psql -h $DATABASE_HOST -U $DATABASE_USER -d $DATABASE_NAME -c "SELECT 1"

# Check security group allows traffic
aws ec2 describe-security-groups --group-ids sg-xxx
```

**Fix:** Ensure EC2 security group can reach RDS security group on port 5432.

---

#### 4. Service Not Starting

**Symptom:** `systemctl status attendance-saas` shows failed

**Diagnosis:**
```bash
# Detailed status
systemctl status attendance-saas -l

# Recent logs
journalctl -u attendance-saas -n 50 --no-pager

# Test manual start
cd /opt/attendance-saas/app
/opt/attendance-saas/venv/bin/python3 -c "from app.main import app"
```

**Common Causes:**
- Missing Python dependencies
- Import errors in application code
- Wrong file paths in systemd service

---

### Rollback Procedure

#### Automatic Rollback (CodeDeploy)

CodeDeploy is configured with automatic rollback on failure:

```yaml
# In CDK compute_stack.py
auto_rollback=codedeploy.AutoRollbackConfig(
    failed_deployment=True,
    stopped_deployment=True
)
```

#### Manual Rollback

1. **Find Previous Deployment ID:**
   ```bash
   aws deploy list-deployments \
     --application-name attendance-saas-dev \
     --deployment-group-name attendance-saas-dev-dg \
     --include-only-statuses Succeeded
   ```

2. **Get Previous Artifact:**
   ```bash
   aws deploy get-deployment --deployment-id d-XXXXXXXXX \
     --query "deploymentInfo.revision.s3Location"
   ```

3. **Redeploy Previous Version:**
   ```bash
   aws deploy create-deployment \
     --application-name attendance-saas-dev \
     --deployment-group-name attendance-saas-dev-dg \
     --s3-location bucket=XXX,key=backend-PREVIOUS_SHA.zip,bundleType=zip
   ```

---

### Health Check Debugging

```bash
# SSH to EC2 instance

# 1. Check service status
systemctl status attendance-saas

# 2. Check if port is listening
ss -tlnp | grep 8000

# 3. Test local health endpoint
curl -v http://localhost:8000/health

# 4. Check application logs
journalctl -u attendance-saas -f

# 5. Test Python imports
cd /opt/attendance-saas/app
/opt/attendance-saas/venv/bin/python3 -c "from app.main import app; print('OK')"
```

---

## Quick Reference

### Environment Variables Required

| Variable | Source | Required |
|----------|--------|----------|
| `ENV_NAME` | Set in user-data or .env | ✅ |
| `AWS_REGION` | Set in user-data | ✅ |
| `DATABASE_HOST` | SSM | ✅ |
| `DATABASE_USER` | Secrets Manager | ✅ |
| `DATABASE_PASSWORD` | Secrets Manager | ✅ |
| `COGNITO_USER_POOL_ID` | SSM | ✅ |

### Key Paths on EC2

| Path | Contents |
|------|----------|
| `/opt/attendance-saas/app` | Deployed application code |
| `/opt/attendance-saas/venv` | Python virtual environment |
| `/opt/attendance-saas/.env` | Environment configuration |
| `/etc/systemd/system/attendance-saas.service` | systemd unit file |
| `/var/log/aws/codedeploy-agent/` | CodeDeploy agent logs |

---

**Document Owner:** DevOps Team  
**Review Cycle:** Per major pipeline change
