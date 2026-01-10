# Frontend Feature & Architecture Guide

## Event Management SaaS - Frontend Documentation

---

## Overview

The frontend is a **React 18** single-page application (SPA) providing a responsive, multi-tenant event management interface. It uses AWS Cognito for authentication, TanStack Query for server state management, and Tailwind CSS for styling.

### Technology Stack

| Component | Technology |
|-----------|------------|
| Framework | React 18.2 + TypeScript |
| Build Tool | Create React App / Vite |
| Routing | React Router 6 |
| State Management | TanStack Query (React Query) + React Context |
| HTTP Client | Axios |
| Auth SDK | amazon-cognito-identity-js |
| Styling | Tailwind CSS |
| Forms | React Hook Form + Zod |
| Notifications | react-hot-toast |

---

## Feature Map

### User-Facing Features by Module

| Feature | Path | Description |
|---------|------|-------------|
| **Authentication** |||
| Login | `/auth/login` | Email/password authentication via Cognito |
| Register | `/auth/register` | New user registration with email verification |
| Forgot Password | `/auth/forgot-password` | Request password reset email |
| Reset Password | `/auth/reset-password` | Set new password with verification code |
| Confirm Email | `/auth/confirm-email` | Verify email with confirmation code |
| **Dashboard** |||
| Overview | `/dashboard` | Stats cards, recent events, activity feed |
| **Events** |||
| Event List | `/events` | Paginated list with filters, search, status tabs |
| Create Event | `/events/create` | Multi-step form for new events |
| Edit Event | `/events/:id/edit` | Update event details, settings |
| Event Details | `/events/:id` | Full event view with tabs for attendees, tickets |
| **Attendees** |||
| Attendee List | `/attendees` | Cross-event attendee management |
| Attendee Details | `/attendees/:id` | Individual attendee profile and history |
| **Attendance** |||
| QR Scanner | `/scanner` | Camera-based QR code scanning for check-in |
| Check-in Mode | `/scanner?mode=checkin` | Rapid scan mode for entry |
| Check-out Mode | `/scanner?mode=checkout` | Scan mode for exit tracking |
| **Tickets** |||
| Ticket Management | `/tickets` | View, generate, deliver tickets |
| **Reports** |||
| Analytics Dashboard | `/reports` | Attendance analytics, registration trends |
| Export Reports | `/reports/export` | Generate PDF/CSV exports |
| **Settings** |||
| Profile | `/profile` | User profile management |
| Organization Settings | `/settings` | Org settings, branding, team |
| **Public** |||
| Event Page | `/events/:slug` | Public event registration page |
| Registration Form | `/events/:slug/register` | Guest registration (no auth) |

---

## Component Architecture

### Directory Structure

```
src/
├── components/           # Reusable UI components
│   ├── charts/          # Chart components (analytics)
│   ├── dashboard/       # Dashboard-specific widgets
│   ├── forms/           # Form components
│   ├── layout/          # Layout components (Sidebar, Header)
│   ├── modals/          # Modal dialogs
│   ├── routing/         # Route guards, protected routes
│   └── ui/              # Base UI components (Button, Input, Card)
├── contexts/            # React Context providers
│   ├── AuthContext.tsx  # Authentication state & Cognito
│   └── LoadingContext.tsx
├── hooks/               # Custom React hooks
│   ├── useEvents.ts     # Event CRUD with React Query
│   ├── useAttendees.ts  # Attendee management
│   ├── useTickets.ts    # Ticket operations
│   └── ...              # Other domain hooks
├── pages/               # Page components (routes)
│   ├── auth/            # Authentication pages
│   ├── dashboard/       # Dashboard page
│   ├── events/          # Event pages
│   ├── scanner/         # QR scanner page
│   └── ...
├── services/            # API service layer
│   ├── api.ts           # Axios client configuration
│   ├── eventService.ts  # Event API calls
│   ├── userService.ts   # User API calls
│   └── ...
├── types/               # TypeScript type definitions
└── utils/               # Utility functions
```

---

## State Management

### Architecture Pattern

```
┌─────────────────────────────────────────────────────────────────┐
│                        React Components                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────┐          ┌─────────────────────────────┐   │
│  │  React Context  │          │      TanStack Query         │   │
│  │  (Auth State)   │          │    (Server State Cache)     │   │
│  └────────┬────────┘          └──────────────┬──────────────┘   │
│           │                                  │                   │
│  ┌────────▼────────┐          ┌──────────────▼──────────────┐   │
│  │  AuthContext    │          │     Custom Hooks            │   │
│  │  - user         │          │  - useEvents, useAttendees  │   │
│  │  - isLoading    │          │  - useTickets, useReports   │   │
│  │  - login()      │          │  - useQRScanner             │   │
│  │  - logout()     │          └──────────────┬──────────────┘   │
│  └─────────────────┘                         │                   │
│                                              │                   │
│                               ┌──────────────▼──────────────┐   │
│                               │      Services Layer         │   │
│                               │  - eventService             │   │
│                               │  - attendanceService        │   │
│                               │  - ticketService            │   │
│                               └──────────────┬──────────────┘   │
│                                              │                   │
│                               ┌──────────────▼──────────────┐   │
│                               │       ApiClient (Axios)     │   │
│                               │  - Auth token injection     │   │
│                               │  - Error handling           │   │
│                               └─────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### Auth State (React Context)

**File:** `contexts/AuthContext.tsx`

```typescript
interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  permissions: string[];
  currentOrganization: Organization | null;
  
  // Actions
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  register: (email, password, firstName, lastName) => Promise<void>;
  forgotPassword: (email: string) => Promise<void>;
  resetPassword: (email, code, newPassword) => Promise<void>;
  refreshToken: () => Promise<void>;
  switchOrganization: (orgId: string) => Promise<void>;
}
```

**SDK:** Uses `amazon-cognito-identity-js` directly for Cognito operations.

---

### Server State (TanStack Query)

**Pattern:** Custom hooks wrapping service methods with React Query.

```typescript
// Example: useEvents hook
export const useEvents = (params?: EventFilters) => {
  return useQuery({
    queryKey: ["events", params],
    queryFn: () => eventService.getEvents(params),
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useCreateEvent = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => eventService.createEvent(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
    },
  });
};
```

**Benefits:**
- Automatic caching and refetching
- Optimistic updates
- Loading/error states built-in
- Query invalidation for cache coherence

---

## Services / API Layer

### HTTP Client Configuration

**File:** `services/api.ts`

```typescript
class ApiClient {
  private client: AxiosInstance;
  
  constructor() {
    this.client = axios.create({
      baseURL: process.env.REACT_APP_API_URL,
      timeout: 30000,
      headers: { "Content-Type": "application/json" },
    });
    this.setupInterceptors();
  }
}
```

**Interceptors:**

| Interceptor | Purpose |
|-------------|---------|
| **Request** | Inject `Authorization: Bearer {token}` from localStorage |
| **Response** | Handle error codes (401 → redirect, 422 → show validation) |

### Service Classes

| Service | Backend API Prefix | Key Methods |
|---------|-------------------|-------------|
| `eventService` | `/events` | getEvents, createEvent, publishEvent, cancelEvent |
| `attendanceService` | `/attendance` | checkIn, checkOut, validateTicket |
| `ticketService` | `/tickets` | generateTicket, validateQR, bulkGenerate |
| `reportService` | `/reports` | getAnalytics, exportReport |
| `userService` | `/users` | getProfile, updateProfile, getOrganizations |
| `organizationService` | `/organizations` | getOrg, updateSettings, inviteUser |
| `dashboardService` | `/` | getDashboardStats |

---

## Key User Flows

### 1. Login Flow

**User Action:** User enters email/password on login page

**Files Touched:**
```
pages/auth/Login.tsx
    ↓ (calls)
contexts/AuthContext.tsx::login()
    ↓ (uses Cognito SDK)
amazon-cognito-identity-js::authenticateUser()
    ↓ (on success)
AuthContext sets user state + stores token in localStorage
    ↓ (triggers)
React Router redirect to /dashboard
```

**Sequence:**
1. `Login.tsx` renders form, captures credentials
2. Form submit calls `useAuth().login(email, password)`
3. `AuthContext.login()` creates CognitoUser and AuthenticationDetails
4. Calls `cognitoUser.authenticateUser()` with callbacks
5. On success: extracts JWT from session, stores in localStorage
6. Updates `user` state in context
7. React Router's `ProtectedRoute` allows access to `/dashboard`

**Backend APIs:** None (direct Cognito SDK)

---

### 2. Event Creation Flow

**User Action:** User clicks "Create Event" and fills form

**Files Touched:**
```
pages/events/Events.tsx
    ↓ (navigation)
pages/events/CreateEvent.tsx
    ↓ (form submit)
hooks/useEvents.ts::useCreateEvent()
    ↓ (mutationFn)
services/eventService.ts::createEvent()
    ↓ (HTTP POST)
services/api.ts::post()
    ↓ (Axios)
Backend: POST /api/v1/events
```

**Sequence:**
1. User navigates to `/events/create`
2. `CreateEvent.tsx` renders multi-step form
3. User fills: title, dates, location, settings
4. Submit calls `useCreateEvent().mutate(formData)`
5. `eventService.createEvent()` sends POST to `/events`
6. Backend creates event, returns EventResponse
7. React Query invalidates `["events"]` query cache
8. Toast notification shows success
9. Redirect to `/events/:newEventId`

**Backend APIs:** `POST /api/v1/events`

---

### 3. QR Check-in Flow

**User Action:** Staff scans attendee's QR code at event entrance

**Files Touched:**
```
pages/scanner/QRScanner.tsx
    ↓ (camera scan)
hooks/useQRScanner.ts::scanQRCode()
    ↓ (calls)
services/eventService.ts::scanQRCode()
    ↓ (HTTP POST)
Backend: POST /api/v1/attendance/checkin
    ↓ (response)
QRScanner.tsx displays success/failure with attendee info
```

**Sequence:**
1. User navigates to `/scanner`
2. `QRScanner.tsx` initializes camera via browser API
3. Camera detects QR code, extracts data
4. Calls `eventService.scanQRCode(qrData, location)`
5. Backend validates ticket hash, creates AttendanceRecord
6. Returns attendee details and check-in status
7. UI shows success animation with attendee name/photo
8. Scanner resets for next scan

**Backend APIs:** 
- `POST /api/v1/attendance/checkin` (or `/tickets/validate`)

---

### 4. Report Export Flow

**User Action:** User requests attendance report download

**Files Touched:**
```
pages/reports/Reports.tsx
    ↓ (button click)
hooks/useReports.ts::useExportReport()
    ↓ (mutationFn)
services/reportService.ts::exportReport()
    ↓ (Axios with blob response)
services/api.ts::downloadFile()
    ↓ (creates download link)
Browser downloads file
```

**Sequence:**
1. User selects event and format (CSV/PDF)
2. Clicks "Export" button
3. `reportService.exportReport(eventId, options)` sends request
4. Backend generates report, returns file blob
5. `apiClient.downloadFile()` creates temporary URL
6. Browser triggers download via hidden anchor click
7. UI shows completion toast

**Backend APIs:** `GET /api/v1/reports/events/:id/attendance?format=pdf`

---

## Environment Variables

| Variable | Purpose | Example |
|----------|---------|---------|
| `REACT_APP_API_URL` | Backend API base URL | `https://api.example.com/api/v1` |
| `REACT_APP_COGNITO_USER_POOL_ID` | Cognito User Pool | `us-east-1_xxxxx` |
| `REACT_APP_COGNITO_USER_POOL_CLIENT_ID` | Cognito App Client | `abc123...` |
| `REACT_APP_COGNITO_REGION` | AWS Region | `us-east-1` |
| `REACT_APP_S3_BUCKET_URL` | S3 assets URL | `https://bucket.s3.amazonaws.com` |

---

## Custom Hooks Reference

| Hook | Purpose | Backend APIs |
|------|---------|--------------|
| `useAuth()` | Auth state and actions | Cognito SDK |
| `usePermissions()` | RBAC permission checks | None (context) |
| `useEvents()` | Event list with filters | `GET /events` |
| `useEvent(id)` | Single event details | `GET /events/:id` |
| `useCreateEvent()` | Create mutation | `POST /events` |
| `useUpdateEvent(id)` | Update mutation | `PUT /events/:id` |
| `useDeleteEvent()` | Delete mutation | `DELETE /events/:id` |
| `useAttendees(eventId)` | Attendee list | `GET /events/:id/attendees` |
| `useAttendance()` | Check-in/out operations | `POST /attendance/*` |
| `useTickets()` | Ticket generation | `POST /tickets/*` |
| `useQRScanner()` | QR validation | `POST /tickets/validate` |
| `useReports()` | Analytics and exports | `GET /reports/*` |
| `useOrganization()` | Organization management | `GET /organizations/*` |
| `useUsers()` | User management | `GET /users/*` |
| `useDashboardStats()` | Dashboard metrics | `GET /dashboard/stats` |

---

## Component Diagram

```mermaid
graph TD
    subgraph Pages
        Auth[Auth Pages]
        Dashboard[Dashboard]
        Events[Events]
        Scanner[QR Scanner]
        Reports[Reports]
    end
    
    subgraph Contexts
        AuthCtx[AuthContext]
        LoadingCtx[LoadingContext]
    end
    
    subgraph Hooks
        useAuth[useAuth]
        useEvents[useEvents]
        useAttendance[useAttendance]
        useReports[useReports]
    end
    
    subgraph Services
        ApiClient[api.ts]
        EventSvc[eventService]
        AttendSvc[attendanceService]
        ReportSvc[reportService]
    end
    
    subgraph External
        Backend[FastAPI Backend]
        Cognito[AWS Cognito]
    end
    
    Auth --> useAuth --> AuthCtx --> Cognito
    Events --> useEvents --> EventSvc --> ApiClient --> Backend
    Scanner --> useAttendance --> AttendSvc --> ApiClient
    Reports --> useReports --> ReportSvc --> ApiClient
    Dashboard --> useEvents
```

---

## Error Handling

### API Errors

| Status | Handling |
|--------|----------|
| 401 | Redirect to `/auth/login`, clear token |
| 403 | Toast "Access denied" |
| 404 | Toast "Resource not found" |
| 422 | Parse validation errors, show individual toasts |
| 429 | Toast "Too many requests" |
| 500 | Toast "Server error" |
| Network | Toast "Network error" |

### Auth Errors

Cognito errors are caught in `AuthContext` and displayed via toast notifications with user-friendly messages.
