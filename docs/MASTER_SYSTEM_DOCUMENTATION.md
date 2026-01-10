# Master System Documentation

## Event Management SaaS - Source of Truth

**Version:** 1.0  
**Last Updated:** January 2026  
**Audience:** Engineering Team, DevOps, New Hires

---

# Table of Contents

1. [Executive Summary](#executive-summary)
2. [End User Guide](#end-user-guide)
3. [System Architecture](#system-architecture)
4. [The Life of a Packet](#the-life-of-a-packet)
5. [Developer Onboarding Guide](#developer-onboarding-guide)
6. [Reference Documentation](#reference-documentation)

---

# Executive Summary

## What Is This SaaS?

**Event Management SaaS** is a cloud-native, multi-tenant platform designed for organizations to manage events, track attendance via QR codes, and generate comprehensive analytics reports. Built on AWS infrastructure with a React frontend and FastAPI backend, it provides enterprise-grade scalability, security, and reliability.

## Core Value Proposition

| Capability | Description |
|------------|-------------|
| **Multi-Tenant Architecture** | Organizations operate in isolated environments with role-based access control |
| **QR-Based Attendance** | Real-time check-in/check-out with mobile-friendly QR scanning |
| **Comprehensive Analytics** | Attendance trends, registration metrics, exportable reports |
| **Enterprise Authentication** | AWS Cognito integration with MFA, SSO-ready |
| **Scalable Infrastructure** | Auto-scaling EC2, managed databases, CDN delivery |

## Key Features

### Event Management
- Create, publish, and manage events with customizable settings
- Multi-day and recurring event support
- Capacity limits with waitlist management
- Public registration pages for guest sign-ups
- Event duplication for series management

### Attendee Management
- Individual and bulk attendee registration
- CSV/Excel import for mass onboarding
- Attendee status tracking (pending, confirmed, waitlist, no-show)
- Communication via email (invitations, reminders, updates)
- Custom fields for attendee data collection

### Attendance Tracking
- Real-time QR code scanning for check-in/check-out
- Multiple check-in stations support
- Offline-capable scanning (sync when online)
- Location-based check-in logging
- Live attendance dashboard during events

### Ticketing System
- Unique QR code generation per attendee
- Ticket templates with organization branding
- PDF ticket generation and email delivery
- Ticket validation with anti-fraud protection
- Scan logging with timestamps and locations

### Reporting & Analytics
- Dashboard with key metrics (registrations, attendance rates)
- Event-specific analytics (hourly check-ins, peak times)
- Exportable reports (PDF, CSV, Excel)
- Scheduled report generation
- Organization-wide trend analysis

### Organization Management
- Multi-organization support per user
- Role hierarchy: Owner → Admin → Manager → Staff → User
- Fine-grained permissions system
- Team invitation and management
- Organization branding and settings

---

# End User Guide

## Who Uses This Platform?

| User Role | Use Cases |
|-----------|-----------|
| **Event Organizers** | Create events, manage registrations, track attendance |
| **Check-in Staff** | Scan QR codes at venue entrances, verify attendees |
| **Administrators** | Manage organization settings, users, and permissions |
| **Attendees** | Register for events, receive tickets, check-in with QR |
| **Analysts** | Generate reports, analyze attendance trends |

## What Can End Users Do?

### As an Event Organizer

1. **Create Events**
   - Define event details (title, date, time, location)
   - Set capacity limits and registration deadlines
   - Configure check-in/check-out requirements
   - Create public registration pages

2. **Manage Attendees**
   - View registration list with status filters
   - Approve or reject pending registrations
   - Import attendees from spreadsheets
   - Send bulk email communications

3. **Generate Tickets**
   - Auto-generate QR codes for approved attendees
   - Customize ticket templates with branding
   - Email tickets to attendees
   - Regenerate lost or expired tickets

4. **Track Attendance**
   - View real-time attendance during events
   - Review check-in/check-out logs
   - Identify no-shows and late arrivals
   - Export attendance data post-event

5. **Analyze Results**
   - View registration trends over time
   - Compare attendance across events
   - Generate post-event summary reports
   - Share reports with stakeholders

### As Check-in Staff

1. **Scan Attendees**
   - Open QR Scanner on mobile device
   - Scan attendee's QR code (camera or upload)
   - View instant validation result
   - See attendee name and photo

2. **Handle Edge Cases**
   - Search attendees by name/email if QR fails
   - Manual check-in for walk-ins
   - View attendee details before check-in
   - Log notes for special situations

3. **Monitor Progress**
   - View live attendance count
   - See recent check-ins feed
   - Check remaining capacity

### As an Attendee

1. **Register for Events**
   - Browse public events (if enabled)
   - Fill registration form with required details
   - Receive confirmation email
   - Wait for approval (if required)

2. **Receive Tickets**
   - Get ticket via email with QR code
   - Download PDF ticket for printing
   - Save QR to mobile wallet (future)

3. **Attend Events**
   - Present QR code at entrance
   - Staff scans for instant check-in
   - Check-out on exit (if enabled)

---

# System Architecture

## High-Level Overview

The system follows a three-tier architecture deployed on AWS:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              PRESENTATION                                │
│                                                                          │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐      │
│  │   CloudFront    │◄───│  S3 (Static)    │    │  React SPA      │      │
│  │      CDN        │    │  CSS/JS/HTML    │    │  (Browser)      │      │
│  └────────┬────────┘    └─────────────────┘    └────────┬────────┘      │
│           │                                             │                │
└───────────┼─────────────────────────────────────────────┼────────────────┘
            │                                             │
            │  Static Assets                   API Calls (HTTPS)
            │                                             │
┌───────────┼─────────────────────────────────────────────┼────────────────┐
│           │                APPLICATION                  ▼                │
│           │                                                              │
│  ┌────────▼────────┐    ┌─────────────────┐    ┌─────────────────┐      │
│  │      ALB        │───▶│  EC2 Instances  │───▶│   FastAPI       │      │
│  │ (Load Balancer) │    │  (Auto Scaling) │    │   Backend       │      │
│  └─────────────────┘    └────────┬────────┘    └────────┬────────┘      │
│                                  │                      │                │
└──────────────────────────────────┼──────────────────────┼────────────────┘
                                   │                      │
                    IAM Roles (boto3)                     │ SQLAlchemy ORM
                                   │                      │
┌──────────────────────────────────┼──────────────────────┼────────────────┐
│                              DATA                       ▼                │
│                                                                          │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐      │
│  │  S3 (Tickets)   │    │  RDS PostgreSQL │    │ ElastiCache     │      │
│  │  S3 (Reports)   │    │  (Primary DB)   │    │ (Redis)         │      │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘      │
│                                                                          │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐      │
│  │  SQS Queues     │    │  SES Email      │    │ Cognito         │      │
│  │  (Async Jobs)   │    │  (Notifications)│    │ (Auth)          │      │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘      │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

## Infrastructure Stack Hierarchy

The AWS infrastructure is deployed via **AWS CDK** in the following order:

```mermaid
graph TD
    subgraph "Foundation Layer"
        OIDC[GitHub OIDC Stack]
        NET[Network Stack]
    end
    
    subgraph "Services Layer"
        ID[Identity Stack]
        STOR[Storage Stack]
        DATA[Data Stack]
        MSG[Messaging Stack]
    end
    
    subgraph "Application Layer"
        COMP[Compute Stack]
    end
    
    subgraph "Observability Layer"
        MON[Monitoring Stack]
    end
    
    NET --> ID
    NET --> STOR
    NET --> DATA
    NET --> MSG
    
    ID --> COMP
    STOR --> COMP
    DATA --> COMP
    MSG --> COMP
    
    COMP --> MON
    DATA --> MON
    MSG --> MON
    
    OIDC -.-> COMP
```

## AWS Services Inventory

| Layer | Service | Purpose |
|-------|---------|---------|
| **Network** | VPC, Subnets, Security Groups | Isolated network with 3-tier architecture |
| **CDN** | CloudFront | Global static asset delivery |
| **Compute** | EC2 + Auto Scaling + ALB | Application hosting with load balancing |
| **Database** | RDS PostgreSQL | Primary relational data store |
| **Cache** | ElastiCache Redis | Session storage, rate limiting |
| **Storage** | S3 (3 buckets) | Static assets, tickets, reports |
| **Auth** | Cognito User Pool | User authentication with MFA |
| **Email** | SES | Transactional email delivery |
| **Messaging** | SQS (5 queues) | Async job processing |
| **Notifications** | SNS (3 topics) | System alerts, user notifications |
| **Monitoring** | CloudWatch | Logs, metrics, alarms, dashboards |
| **CI/CD** | CodeDeploy | Rolling deployments to EC2 |
| **Secrets** | Secrets Manager + SSM | Database credentials, config |

---

# The Life of a Packet

This section describes the complete journey of a user request through the system, from opening the application to writing data to the database.

## Scenario: User Opens the App and Creates an Event

### Phase 1: Loading the Application

**User Action:** Opens browser, navigates to `https://app.example.com`

```
1. BROWSER → DNS
   Browser resolves app.example.com
   Route 53 returns CloudFront distribution domain

2. BROWSER → CLOUDFRONT
   GET / HTTP/2
   CloudFront checks edge cache for index.html
   
3. CLOUDFRONT → S3 (if cache miss)
   Origin Access Control authenticates request
   S3 returns index.html, React bundle (main.js), CSS
   CloudFront caches and returns to browser

4. BROWSER RENDERS
   React app initializes
   App.tsx mounts, React Router evaluates path
   If path is / → redirect to /dashboard (protected route)

5. AUTH CHECK (ProtectedRoute component)
   AuthContext.checkAuth() called
   Reads Cognito session from browser storage
   If valid session → allow route
   If no session → redirect to /auth/login
```

**Files Touched:**
- `CloudFront Distribution` → `S3 Static Bucket`
- `frontend/public/index.html`
- `frontend/src/index.tsx` → `App.tsx`
- `frontend/src/contexts/AuthContext.tsx` (checkAuth)
- `frontend/src/components/routing/ProtectedRoute.tsx`

---

### Phase 2: User Logs In

**User Action:** Enters email/password on login form

```
6. LOGIN FORM SUBMIT
   Login.tsx captures credentials
   Calls useAuth().login(email, password)
   
7. COGNITO SDK
   AuthContext creates CognitoUser
   cognitoUser.authenticateUser() called
   HTTPS request to Cognito endpoint
   
8. COGNITO SERVICE
   Validates credentials against User Pool
   Returns JWT tokens (id, access, refresh)
   
9. TOKEN STORAGE
   AuthContext stores tokens in localStorage
   Sets user state in React context
   Syncs token to localStorage for API client

10. NAVIGATION
    React Router redirects to /dashboard
    Components re-render with authenticated state
```

**Files Touched:**
- `frontend/src/pages/auth/Login.tsx`
- `frontend/src/contexts/AuthContext.tsx` (login)
- AWS Cognito User Pool (cloud service)
- Browser localStorage

---

### Phase 3: Dashboard Loads

**User Action:** Lands on dashboard, sees loading state, then data

```
11. DASHBOARD COMPONENT MOUNTS
    Dashboard.tsx renders
    useEvents() hook called (React Query)
    
12. REACT QUERY → API CLIENT
    Query triggers eventService.getEvents()
    apiClient.get("/events") called
    
13. AXIOS INTERCEPTOR
    Request interceptor reads token from localStorage
    Injects Authorization: Bearer {token}
    
14. HTTPS TO ALB
    Request: GET https://api.example.com/api/v1/events
    TLS termination at ALB
    ALB health-checks target group
    Routes to healthy EC2 instance

15. EC2 → NGINX → UVICORN
    Nginx reverse proxy receives request
    Forwards to Uvicorn on port 8000
    
16. FASTAPI MIDDLEWARE
    CORS middleware validates origin
    Request timing middleware starts
    Rate limiter checks Redis
    
17. JWT VALIDATION
    get_current_user dependency executes
    Validates JWT signature against Cognito JWKS
    Extracts user claims (sub, email, permissions)
    
18. ROUTE HANDLER
    events.py::get_events() executes
    Calls EventService.get_events(filters, user)
    
19. DATABASE QUERY
    SQLAlchemy ORM builds query
    Filters by organization_id (multi-tenancy)
    Connection from connection pool
    Query: SELECT * FROM events WHERE org_id = ?
    
20. POSTGRES EXECUTES
    RDS PostgreSQL processes query
    Returns result set
    
21. RESPONSE SERIALIZATION
    EventService returns list of Event models
    FastAPI validates against EventResponse schema
    JSON serialization
    
22. RESPONSE JOURNEY BACK
    FastAPI → Uvicorn → Nginx → EC2 → ALB → Browser
    
23. REACT QUERY CACHES
    Response stored in query cache
    Components re-render with data
    Dashboard shows event cards
```

**Files Touched:**
- `frontend/src/pages/dashboard/Dashboard.tsx`
- `frontend/src/hooks/useEvents.ts`
- `frontend/src/services/eventService.ts`
- `frontend/src/services/api.ts`
- ALB → EC2 → Nginx → `backend/app/main.py`
- `backend/app/core/auth.py` (JWT validation)
- `backend/app/api/api_v1/endpoints/events.py`
- `backend/app/services/event.py`
- `backend/app/models/event.py`
- RDS PostgreSQL

---

### Phase 4: User Creates an Event

**User Action:** Clicks "Create Event", fills form, submits

```
24. NAVIGATION
    User clicks "Create Event" button
    React Router navigates to /events/create
    
25. FORM RENDER
    CreateEvent.tsx renders multi-step form
    React Hook Form manages state
    Zod validates on blur
    
26. FORM SUBMIT
    User clicks "Create"
    useCreateEvent().mutate(formData) called
    
27. API REQUEST
    eventService.createEvent(data)
    POST /api/v1/events with JSON body
    
28. BACKEND PROCESSING
    Same middleware chain as GET
    create_event() handler validates EventCreate schema
    EventService.create_event() executes
    
29. DATABASE WRITE
    SQLAlchemy creates Event model instance
    db.add(event)
    db.commit()
    INSERT INTO events (...) VALUES (...)
    PostgreSQL writes to WAL, commits
    
30. BACKGROUND TASKS
    FastAPI BackgroundTasks triggered
    If notify_on_create → queue email job
    SQS message sent to email queue
    
31. SUCCESS RESPONSE
    201 Created with event JSON
    
32. CACHE INVALIDATION
    React Query invalidates ["events"] queryKey
    Dashboard will refetch on next view
    
33. UI UPDATE
    Toast: "Event created successfully!"
    Redirect to /events/{new_id}
```

**Files Touched:**
- `frontend/src/pages/events/CreateEvent.tsx`
- `frontend/src/hooks/useEvents.ts` (useCreateEvent)
- `frontend/src/services/eventService.ts`
- `backend/app/api/api_v1/endpoints/events.py`
- `backend/app/services/event.py`
- `backend/app/models/event.py`
- RDS PostgreSQL (INSERT)
- SQS Email Queue (if notifications enabled)

---

### Phase 5: Email Notification Sent

**User Action:** None (background process)

```
34. SQS MESSAGE RECEIVED
    EC2 worker polls email queue
    Receives message with event details
    
35. EMAIL SERVICE
    EmailService.send_event_notification() called
    Renders Jinja2 template with event data
    
36. SES API CALL
    boto3 SES client sends email
    PUT /v2/email/outbound-emails
    
37. EMAIL DELIVERY
    SES queues for delivery
    SMTP to recipient's mail server
    User receives "New Event Created" email
```

**Files Touched:**
- SQS Email Queue
- `backend/app/services/email.py`
- AWS SES (cloud service)

---

## Complete Request Flow Diagram

```mermaid
sequenceDiagram
    participant U as User Browser
    participant CF as CloudFront
    participant S3 as S3 Static
    participant ALB as Load Balancer
    participant EC2 as EC2/FastAPI
    participant PG as PostgreSQL
    participant COG as Cognito
    participant SES as SES Email
    
    U->>CF: GET / (initial load)
    CF->>S3: Fetch static assets
    S3-->>CF: HTML, JS, CSS
    CF-->>U: React app bundle
    
    U->>COG: Login (email, password)
    COG-->>U: JWT tokens
    
    U->>ALB: GET /api/v1/events (+ Bearer token)
    ALB->>EC2: Route to instance
    EC2->>COG: Validate JWT (JWKS)
    EC2->>PG: SELECT FROM events
    PG-->>EC2: Event data
    EC2-->>ALB: JSON response
    ALB-->>U: Events list
    
    U->>ALB: POST /api/v1/events
    ALB->>EC2: Create event request
    EC2->>PG: INSERT INTO events
    PG-->>EC2: New event ID
    EC2->>SES: Queue notification email
    EC2-->>U: 201 Created
```

---

# Developer Onboarding Guide

## Prerequisites

Before starting, ensure you have:

| Tool | Version | Purpose |
|------|---------|---------|
| Node.js | 18+ | Frontend development |
| Python | 3.11+ | Backend development |
| AWS CLI | 2.x | AWS resource management |
| AWS CDK | 2.x | Infrastructure deployment |
| Docker | 20+ | Local database containers |
| Git | 2.x | Version control |
| PostgreSQL client | 15+ | Database access |

## Step 1: Clone Repository

```bash
git clone https://github.com/your-org/event-management-saas.git
cd event-management-saas
```

## Step 2: AWS Account Setup

### 2.1 Configure AWS CLI

```bash
aws configure
# Enter: Access Key, Secret Key, Region (ap-south-1), Output (json)
```

### 2.2 Bootstrap CDK

```bash
cd cdk
npm install
npx cdk bootstrap aws://ACCOUNT_ID/ap-south-1
```

## Step 3: Deploy Infrastructure

### 3.1 Deploy CDK Stacks (In Order)

```bash
# Deploy all stacks for development environment
npx cdk deploy github-oidc
npx cdk deploy network-dev
npx cdk deploy identity-dev storage-dev data-dev messaging-dev --require-approval never
npx cdk deploy compute-dev --require-approval never
npx cdk deploy monitoring-dev --require-approval never
```

### 3.2 Note Stack Outputs

After deployment, record these values from CloudFormation outputs:

| Output | Environment Variable | Source Stack |
|--------|---------------------|--------------|
| UserPoolId | `COGNITO_USER_POOL_ID` | identity-dev |
| UserPoolClientId | `COGNITO_APP_CLIENT_ID` | identity-dev |
| DatabaseEndpoint | `DATABASE_HOST` | data-dev |
| DatabaseSecretArn | (fetch secret) | data-dev |
| RedisEndpoint | `REDIS_HOST` | data-dev |
| LoadBalancerDNS | `REACT_APP_API_URL` | compute-dev |
| StaticBucketName | `S3_STATIC_BUCKET` | storage-dev |

## Step 4: Backend Setup

### 4.1 Create Virtual Environment

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
.\venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 4.2 Configure Environment Variables

Create `backend/.env`:

```env
# Environment
ENVIRONMENT=development
DEBUG=true

# Database
DATABASE_HOST=localhost  # or RDS endpoint
DATABASE_PORT=5432
DATABASE_NAME=attendance_db
DATABASE_USER=postgres
DATABASE_PASSWORD=your_password

# Redis
REDIS_URL=redis://localhost:6379

# AWS
AWS_REGION=ap-south-1
COGNITO_USER_POOL_ID=ap-south-1_xxxxxx
COGNITO_APP_CLIENT_ID=xxxxxxxxxxxxxxxxxx

# S3
S3_STATIC_BUCKET=attendance-saas-dev-static-xxxxx
S3_TICKETS_BUCKET=attendance-saas-dev-tickets-xxxxx

# Email
SES_FROM_EMAIL=noreply@yourdomain.com

# Security
SECRET_KEY=your-secret-key-here
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```

### 4.3 Run Database Migrations

```bash
# Start local PostgreSQL (if not using RDS)
docker run -d --name postgres -p 5432:5432 \
  -e POSTGRES_PASSWORD=password \
  -e POSTGRES_DB=attendance_db \
  postgres:15

# Run Alembic migrations
alembic upgrade head
```

### 4.4 Start Backend Server

```bash
uvicorn app.main:app --reload --port 8000
```

Verify: `http://localhost:8000/health`

## Step 5: Frontend Setup

### 5.1 Install Dependencies

```bash
cd frontend
npm install
```

### 5.2 Configure Environment

Create `frontend/.env`:

```env
REACT_APP_API_URL=http://localhost:8000/api/v1
REACT_APP_COGNITO_USER_POOL_ID=ap-south-1_xxxxxx
REACT_APP_COGNITO_USER_POOL_CLIENT_ID=xxxxxxxxxxxxxxxxxx
REACT_APP_COGNITO_REGION=ap-south-1
```

### 5.3 Start Development Server

```bash
npm start
# Or with Vite
npm run dev
```

Frontend: `http://localhost:3000` (or 5173 for Vite)

## Step 6: Create Test User

### Via AWS Console

1. Go to Cognito → User Pools → Select your pool
2. Users → Create user
3. Enter email, temporary password
4. User will receive email to set permanent password

### Via AWS CLI

```bash
aws cognito-idp admin-create-user \
  --user-pool-id ap-south-1_xxxxxx \
  --username test@example.com \
  --temporary-password TempPass123! \
  --user-attributes Name=email,Value=test@example.com
```

## Step 7: Verify Full Stack

1. Open `http://localhost:3000`
2. Log in with test user credentials
3. Create an event
4. Generate tickets
5. Open QR Scanner
6. View reports

---

# Reference Documentation

## Related Documents

| Document | Path | Contents |
|----------|------|----------|
| **Infrastructure Reference** | [INFRASTRUCTURE_REFERENCE.md](./INFRASTRUCTURE_REFERENCE.md) | CDK stacks, AWS services, config decisions |
| **Backend API Reference** | [BACKEND_API_REFERENCE.md](./BACKEND_API_REFERENCE.md) | API endpoints, data flows, database schema |
| **Frontend Architecture** | [FRONTEND_ARCHITECTURE_GUIDE.md](./FRONTEND_ARCHITECTURE_GUIDE.md) | Features, components, state management |

## Quick Reference

### API Endpoints Summary

| Module | Endpoints | Auth Required |
|--------|-----------|---------------|
| Auth | 13 | Partial |
| Events | 28 | Yes |
| Attendees | 30 | Yes |
| Attendance | 24 | Yes |
| Tickets | 23 | Yes |
| Reports | 35 | Yes |
| Health | 3 | No |

### Environment Variable Checklist

**Backend (Required)**
- [ ] `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`
- [ ] `DATABASE_USER`, `DATABASE_PASSWORD`
- [ ] `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID`
- [ ] `AWS_REGION`
- [ ] `SECRET_KEY`

**Frontend (Required)**
- [ ] `REACT_APP_API_URL`
- [ ] `REACT_APP_COGNITO_USER_POOL_ID`
- [ ] `REACT_APP_COGNITO_USER_POOL_CLIENT_ID`

### Common Issues & Solutions

| Issue | Cause | Solution |
|-------|-------|----------|
| CORS error | Backend CORS config | Add origin to `CORS_ORIGINS` |
| 401 Unauthorized | Token expired/invalid | Check Cognito config, refresh token |
| 500 on create | Missing env vars | Check Pydantic validation errors in logs |
| QR scan fails | Wrong event status | Ensure event is in ACTIVE status |
| Email not sent | SES sandbox mode | Verify sender email in SES |

---

**Document Maintainers:** Engineering Team  
**Review Cycle:** Quarterly  
**Last Reviewed:** January 2026
