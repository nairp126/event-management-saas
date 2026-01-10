# Backend Logic & API Reference

## Event Management SaaS - Backend Documentation

---

## Overview

The backend is a **FastAPI** application providing REST APIs for multi-tenant event management, QR-based attendance tracking, and comprehensive reporting. It integrates with AWS services for authentication (Cognito), storage (S3), email (SES), and messaging (SQS).

### Technology Stack

| Component | Technology |
|-----------|------------|
| Framework | FastAPI 0.100+ |
| Database | PostgreSQL 15 (via SQLAlchemy ORM) |
| Cache | Redis 7 |
| Authentication | AWS Cognito + JWT |
| File Storage | AWS S3 |
| Email | AWS SES |
| Background Jobs | FastAPI BackgroundTasks |
| API Documentation | OpenAPI/Swagger |

---

## API Catalog

### Endpoint Summary by Function

| Group | Prefix | Endpoints | Description |
|-------|--------|-----------|-------------|
| **Auth** | `/api/v1/auth` | 13 | Authentication, JWT tokens, password management |
| **Users** | `/api/v1/users` | 29 | User profiles, organization membership, invitations |
| **Events** | `/api/v1/events` | 28 | Event CRUD, publishing, analytics |
| **Attendees** | `/api/v1/attendees` | 30 | Registration, bulk import, status management |
| **Attendance** | `/api/v1/attendance` | 24 | Check-in/out, real-time tracking, WebSocket |
| **Tickets** | `/api/v1/tickets` | 23 | QR generation, validation, PDF delivery |
| **Reports** | `/api/v1/reports` | 35 | Analytics, exports, scheduled reports |
| **Organizations** | `/api/v1/organizations` | 15+ | Multi-tenant organization management |
| **Health** | `/api/v1/health` | 3 | Service health, database connectivity |

---

## Major Endpoint Data Flows

### 1. Authentication Flow

#### `POST /api/v1/auth/login`

**Trigger:** User submits login form with email/password

**Data Flow:**
```
┌─────────────┐    ┌──────────────┐    ┌──────────────┐    ┌─────────────┐
│   Request   │───>│  Auth Router │───>│ Auth Service │───>│   Cognito   │
│ UserLogin   │    │   (login)    │    │ authenticate │    │  InitAuth   │
└─────────────┘    └──────────────┘    └──────────────┘    └─────────────┘
                          │                    │
                          │                    ▼
                          │            ┌──────────────┐
                          │            │   Database   │
                          │            │  (get_user)  │
                          │            └──────────────┘
                          │                    │
                          ▼                    ▼
                   ┌──────────────┐    ┌──────────────┐
                   │  JWT Token   │<───│  User Model  │
                   │   Response   │    │ + Org Perms  │
                   └──────────────┘    └──────────────┘
```

**Service Layer:** `AuthService.authenticate_user()` → `AuthService.create_user_tokens()`

---

### 2. Event Creation Flow

#### `POST /api/v1/events`

**Trigger:** User clicks "Create Event" and submits form

**Data Flow:**
```
Request (EventCreate) 
    → Auth Middleware (JWT validation)
    → Permission Check (require_permissions["events:create"])
    → Event Router (create_event)
    → EventService.create_event()
    → Database INSERT (events table)
    → Background Task (notify attendees if applicable)
    → Response (EventResponse)
```

**Code Path:**
1. `endpoints/events.py::create_event()`
2. `core/auth.py::require_permissions()` - validates JWT and permissions
3. `services/event.py::EventService.create_event()`
4. `models/event.py::Event` - SQLAlchemy ORM insert
5. Returns `EventResponse` schema

---

### 3. Check-in Flow (QR Scan)

#### `POST /api/v1/attendance/checkin`

**Trigger:** Staff scans attendee's QR code ticket

**Data Flow:**
```
Request (AttendanceRecordCreate with ticket_hash)
    → Auth Middleware
    → Attendance Router (check_in_attendee)
    → TicketService.validate_ticket()
        → Verify security_hash matches
        → Check ticket.is_active
        → Check event is active
    → AttendanceService.check_in()
        → Create AttendanceRecord
        → Update Attendee.attendance_status = "checked_in"
    → Response (AttendanceResponse)
```

**Validation Checks:**
- Ticket exists and is active
- Event is in ACTIVE status
- Attendee not already checked in
- Check-in window is open

---

### 4. Report Generation Flow

#### `POST /api/v1/reports/events/{event_id}/attendance`

**Trigger:** User requests attendance report download

**Data Flow:**
```
Request (ReportGenerationRequest)
    → Auth Middleware
    → Reports Router (generate_event_attendance_report)
    → ReportService.generate_attendance_report()
        → Query AttendanceRecords + Attendees
        → Format data (CSV/PDF/Excel)
        → FileService.upload_file() → S3
    → Background: EmailService.send_report_email()
    → Response (ReportResponse with download_url)
```

**AWS Integration:**
- S3: Report file storage
- SES: Email notification with download link

---

## AWS Integrations

### Service Files with boto3

| File | AWS Service | Operations |
|------|-------------|------------|
| `services/file.py` | **S3** | Upload, presigned URLs, thumbnails, delete |
| `services/email.py` | **SES** | Send templated emails, verify addresses |
| `services/auth.py` | **Cognito** | User registration, authentication |

---

### FileService (S3 Integration)

**File:** `app/services/file.py`

```python
import boto3
self.s3_client = boto3.client('s3', region_name=settings.AWS_REGION)
```

| Method | S3 Operation | Purpose |
|--------|--------------|---------|
| `upload_file()` | `put_object` | Upload files with metadata |
| `generate_presigned_url()` | `generate_presigned_url` | Secure download links |
| `delete_file()` | `delete_object` | Remove files |
| `get_file_info()` | `head_object` | Get file metadata |
| `list_organization_files()` | `list_objects_v2` | List bucket contents |
| `_create_thumbnail()` | `put_object` | Upload image thumbnails |

**Example Usage:**
```python
# Generate presigned URL for ticket download
file_service = FileService()
url = file_service.generate_presigned_url(
    s3_key="tickets/event-123/ticket-456.pdf",
    expiration=3600  # 1 hour
)
```

---

### EmailService (SES Integration)

**File:** `app/services/email.py`

```python
import boto3
self.ses_client = boto3.client('ses', region_name=settings.AWS_REGION)
```

| Method | SES Operation | Purpose |
|--------|---------------|---------|
| `send_email()` | `send_email` | Send HTML/text emails |
| `verify_email_address()` | `verify_email_identity` | Verify sender identity |
| `get_sending_statistics()` | `get_send_statistics` | Monitor delivery stats |
| `check_sending_quota()` | `get_send_quota` | Check rate limits |
| `create_email_template()` | `create_template` | Create reusable templates |

**Email Types Supported:**
- Welcome emails (`send_welcome_email`)
- Event invitations (`send_event_invitation`)
- Ticket delivery (`send_ticket_email`)
- Event reminders (`send_event_reminder`)
- Registration confirmation (`send_registration_confirmation`)
- Password reset (`send_password_reset`)
- User invitation (`send_user_invitation`)
- Report delivery (`send_report_email`)

---

### AuthService (Cognito Integration)

**File:** `app/services/auth.py`

```python
import boto3
self.cognito_client = boto3.client('cognito-idp', region_name=settings.COGNITO_REGION)
```

| Method | Cognito Operation | Purpose |
|--------|-------------------|---------|
| `register_user_with_cognito()` | `sign_up` | Register new users |
| `_authenticate_with_cognito()` | `initiate_auth` | Validate credentials |
| Password reset | `forgot_password` | Initiate reset flow |
| Confirm reset | `confirm_forgot_password` | Complete reset |

---

## Database Schema (ORM)

### Entity Relationship Diagram

```mermaid
erDiagram
    Organization ||--o{ OrganizationUser : "has members"
    Organization ||--o{ Event : "owns"
    User ||--o{ OrganizationUser : "belongs to"
    Event ||--o{ Attendee : "has registrations"
    Attendee ||--o{ Ticket : "has tickets"
    Attendee ||--o{ AttendanceRecord : "has check-ins"
    Event ||--o{ TicketTemplate : "uses templates"
    Ticket ||--o{ TicketScanLog : "has scan history"
```

---

### Core Models

#### User (`models/user.py`)

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `cognito_user_id` | String(100) | Cognito sub (unique) |
| `email` | String(255) | Email (unique) |
| `first_name` | String(100) | First name |
| `last_name` | String(100) | Last name |
| `phone_number` | String(20) | Phone |
| `is_active` | Boolean | Account status |
| `email_verified` | Boolean | Email verification |
| `last_login_at` | DateTime | Last login timestamp |

**Relationships:**
- `organizations` → Many-to-Many via `OrganizationUser`

**Enums:**
```python
class UserRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    STAFF = "staff"
    USER = "user"
```

---

#### Event (`models/event.py`)

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Foreign key |
| `name` | String(200) | Event title |
| `description` | Text | Event description |
| `event_type` | Enum | Conference, workshop, etc. |
| `status` | Enum | Draft, published, active, etc. |
| `start_datetime` | DateTime | Event start |
| `end_datetime` | DateTime | Event end |
| `venue_name` | String(200) | Location name |
| `max_attendees` | Integer | Capacity |
| `registration_open` | Boolean | Allow registrations |
| `check_in_enabled` | Boolean | Allow check-ins |

**Relationships:**
- `organization` → One Organization
- `attendees` → Many Attendees
- `created_by` → One User

**Enums:**
```python
class EventStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class EventType(str, Enum):
    CONFERENCE = "conference"
    WORKSHOP = "workshop"
    SEMINAR = "seminar"
    MEETING = "meeting"
    TRAINING = "training"
    WEBINAR = "webinar"
    SOCIAL = "social"
    OTHER = "other"
```

---

#### Attendee (`models/attendee.py`)

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `event_id` | UUID | Foreign key |
| `email` | String(255) | Attendee email |
| `first_name` | String(100) | First name |
| `last_name` | String(100) | Last name |
| `registration_status` | Enum | Pending, confirmed, etc. |
| `attendance_status` | Enum | Not attended, checked in, etc. |
| `checked_in_at` | DateTime | Check-in timestamp |
| `checked_out_at` | DateTime | Check-out timestamp |
| `custom_fields` | JSONB | Additional data |

**Relationships:**
- `event` → One Event
- `tickets` → Many Tickets
- `attendance_records` → Many AttendanceRecords

**Enums:**
```python
class RegistrationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    WAITLIST = "waitlist"
    NO_SHOW = "no_show"

class AttendanceStatus(str, Enum):
    NOT_ATTENDED = "not_attended"
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"
    PARTIAL = "partial"
```

---

#### Ticket (`models/ticket.py`)

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID | Primary key |
| `attendee_id` | UUID | Foreign key |
| `ticket_number` | String(50) | Unique ticket number |
| `security_hash` | String(64) | QR code hash |
| `ticket_type` | Enum | General, VIP, etc. |
| `status` | Enum | Active, used, expired |
| `qr_code_url` | String(500) | S3 URL for QR image |
| `is_active` | Boolean | Ticket validity |
| `used_at` | DateTime | When scanned |

**Relationships:**
- `attendee` → One Attendee
- `scan_logs` → Many TicketScanLogs

---

### Key Relationships Summary

| Relationship | Type | Description |
|--------------|------|-------------|
| Organization → Events | One-to-Many | Org owns many events |
| Organization → Users | Many-to-Many | Via OrganizationUser junction |
| Event → Attendees | One-to-Many | Event has many registrations |
| Attendee → Tickets | One-to-Many | Attendee can have multiple tickets |
| Attendee → AttendanceRecords | One-to-Many | Track multiple check-ins/outs |
| User → OrganizationUser | One-to-Many | User can be in multiple orgs |

---

## Environment Variables

### Required for Production

| Variable | Purpose | Example |
|----------|---------|---------|
| **Database** |||
| `DATABASE_HOST` | PostgreSQL hostname | `mydb.rds.amazonaws.com` |
| `DATABASE_PORT` | PostgreSQL port | `5432` |
| `DATABASE_NAME` | Database name | `attendance_db` |
| `DATABASE_USER` | Database username | `postgres` |
| `DATABASE_PASSWORD` | Database password | `***` |
| **AWS** |||
| `AWS_REGION` | AWS region | `us-east-1` |
| `COGNITO_USER_POOL_ID` | Cognito pool ID | `us-east-1_xxxxxx` |
| `COGNITO_APP_CLIENT_ID` | Cognito client | `abc123...` |
| `S3_STATIC_BUCKET` | Static assets bucket | `my-static-bucket` |
| `S3_TICKETS_BUCKET` | Tickets bucket | `my-tickets-bucket` |
| `SES_FROM_EMAIL` | Sender email | `noreply@domain.com` |

### Optional Configuration

| Variable | Default | Purpose |
|----------|---------|---------|
| `SECRET_KEY` | Auto-generated | JWT signing key |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token expiry |
| `CORS_ORIGINS` | `localhost:3000,3001,5173` | Allowed origins |
| `REDIS_URL` | `None` | Redis connection |
| `RATE_LIMIT_REQUESTS` | `100` | Requests per window |
| `RATE_LIMIT_WINDOW` | `60` | Rate limit window (sec) |
| `MAX_FILE_SIZE` | `10485760` | Max upload (10MB) |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `ENABLE_OFFLINE_MODE` | `true` | Offline sync feature |

### Feature Flags

| Variable | Default | Purpose |
|----------|---------|---------|
| `ENABLE_EMAIL_NOTIFICATIONS` | `true` | Send email notifications |
| `ENABLE_SMS_NOTIFICATIONS` | `false` | Send SMS (not implemented) |
| `ENABLE_PUSH_NOTIFICATIONS` | `false` | Push notifications |
| `ENABLE_METRICS` | `true` | CloudWatch metrics |

---

## Request/Response Flow Summary

```
┌──────────────────────────────────────────────────────────────────────┐
│                           CLIENT REQUEST                              │
└───────────────────────────────────┬──────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│  MIDDLEWARE LAYER                                                     │
│  • CORS (CORSMiddleware)                                              │
│  • Request timing                                                     │
│  • Rate limiting                                                      │
└───────────────────────────────────┬──────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│  AUTH DEPENDENCY                                                      │
│  • get_current_user() - JWT validation                                │
│  • require_permissions() - RBAC check                                 │
└───────────────────────────────────┬──────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│  ROUTER LAYER (endpoints/*.py)                                        │
│  • Request validation (Pydantic schemas)                              │
│  • Route to appropriate service                                       │
└───────────────────────────────────┬──────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│  SERVICE LAYER (services/*.py)                                        │
│  • Business logic                                                     │
│  • AWS SDK calls (boto3)                                              │
│  • Database operations                                                │
└───────────────────────────────────┬──────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│  DATA LAYER                                                           │
│  • SQLAlchemy ORM (models/*.py)                                       │
│  • PostgreSQL database                                                │
│  • Redis cache (optional)                                             │
└───────────────────────────────────┬──────────────────────────────────┘
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│  RESPONSE                                                             │
│  • Pydantic response schema validation                                │
│  • JSON serialization                                                 │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Error Handling

The backend uses custom exception handlers for consistent error responses:

| Status Code | Handler | Scenario |
|-------------|---------|----------|
| 400 | `RequestValidationError` | Invalid request data |
| 401 | `UnauthorizedException` | Missing/invalid token |
| 403 | `ForbiddenException` | Insufficient permissions |
| 404 | `NotFoundException` | Resource not found |
| 422 | `ValidationException` | Business rule violation |
| 429 | Rate limiter | Too many requests |
| 500 | `general_exception_handler` | Unhandled server error |
