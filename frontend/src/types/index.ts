// src/types/index.ts - Main Type Definitions

// Base types
export interface BaseModel {
  id: string;
  created_at: string;
  updated_at: string;
  is_active: boolean;
}

export type JSONPrimitive = string | number | boolean | null;
export type JSONValue = JSONPrimitive | JSONPrimitive[] | { [key: string]: JSONValue };

// User and Organization Types
export interface User extends BaseModel {
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone?: string;
  avatar_url?: string;
  is_verified: boolean;
  last_login?: string;
  timezone: string;
  language: string;
  cognito_id: string;
  job_title?: string;
  bio?: string;
  role?: UserRole;
  organizations: OrganizationUser[];
}

export interface Organization extends BaseModel {
  name: string;
  slug: string;
  description?: string;
  logo_url?: string;
  website?: string;
  phone?: string;
  address?: Address;
  subscription_tier: SubscriptionTier;
  usage_limits: UsageLimits;
  settings: OrganizationSettings;
  users: OrganizationUser[];
}

export interface OrganizationUser extends BaseModel {
  user_id: string;
  organization_id: string;
  role: UserRole;
  permissions: Permission[];
  invited_by?: string;
  invited_at?: string;
  joined_at?: string;
  status: InvitationStatus;
  user?: User;
}

export type UserRole = "owner" | "admin" | "manager" | "staff" | "user";
export type InvitationStatus = "pending" | "accepted" | "expired" | "revoked";

export interface Permission {
  resource: string;
  actions: string[];
}

// Event Types
export interface Event extends BaseModel {
  organization_id: string;
  title: string;
  slug: string;
  description?: string;
  event_type: EventType;
  status: EventStatus;
  start_datetime: string;
  end_datetime: string;
  timezone: string;
  location?: Location;
  capacity?: number;
  registration_required: boolean;
  approval_required: boolean;
  allow_guests: boolean;
  is_public: boolean;
  settings: EventSettings;
  cover_image_url?: string;
  created_by: string;
  attendees_count?: number;
  checked_in_count?: number;
  attendees?: Attendee[];
  agenda?: AgendaItem[];
  speakers?: Speaker[];
  banner_image_url?: string;
  thumbnail_image_url?: string;
  tags?: string[];
}

export interface AgendaItem {
  title: string;
  description?: string;
  start_time: string;
  end_time: string;
  location?: string;
  speaker_ids?: string[];
}

export interface Speaker {
  name: string;
  bio?: string;
  company?: string;
  job_title?: string;
  avatar_url?: string;
  social_links?: Record<string, string>;
}

export type EventType =
  | "conference"
  | "workshop"
  | "meetup"
  | "webinar"
  | "training"
  | "other";
export type EventStatus =
  | "draft"
  | "published"
  | "active"
  | "completed"
  | "cancelled";

export interface Location {
  name?: string;
  address_line1?: string;
  address_line2?: string;
  city?: string;
  state?: string;
  postal_code?: string;
  country?: string;
  latitude?: number;
  longitude?: number;
  is_virtual: boolean;
  virtual_url?: string;
  virtual_platform?: string;
}

export interface EventSettings {
  registration_deadline?: string;
  cancellation_deadline?: string;
  reminder_emails: boolean;
  confirmation_email: boolean;
  custom_fields: CustomField[];
  check_in_enabled: boolean;
  check_out_enabled: boolean;
  qr_code_required: boolean;
}

// Attendee Types
export interface Attendee extends BaseModel {
  event_id: string;
  user_id?: string;
  first_name: string;
  last_name: string;
  email: string;
  phone?: string;
  registration_data?: Record<string, JSONValue>;
  status: AttendeeStatus;
  registered_at: string;
  approved_at?: string;
  approved_by?: string;
  checked_in_at?: string;
  checked_out_at?: string;
  check_in_time?: string;
  check_out_time?: string;
  custom_fields?: Record<string, JSONValue>;
  ticket?: Ticket;
  attendance_records?: AttendanceRecord[];
  event_title?: string;
}

export interface AttendeeCreate {
  first_name: string;
  last_name: string;
  email: string;
  phone?: string;
  company?: string;
  job_title?: string;
  custom_fields?: Record<string, JSONValue>;
  dietary_requirements?: string;
  accessibility_requirements?: string;
  special_requests?: string;
  email_notifications_enabled?: boolean;
  sms_notifications_enabled?: boolean;
  registration_source?: string;
  referrer?: string;
}

export type AttendeeUpdate = Partial<AttendeeCreate> & {
  registration_status?: string;
  attendance_status?: string;
  notes?: string;
  tags?: string[];
};

export interface BulkAttendeeResponse {
  total_processed: number;
  successful_count: number;
  failed_count: number;
  skipped_count: number;
  updated_count: number;
  successful: Attendee[];
  failed: Array<{ email?: string; error: string; data?: unknown }>;
  skipped: Array<{ email?: string; reason: string }>;
  processing_time_ms: number;
}

export type AttendeeStatus =
  | "pending"
  | "registered"
  | "approved"
  | "rejected"
  | "cancelled"
  | "waitlisted"
  | "checked_in"
  | "checked_out"
  | "no_show";

// Ticket Types
export interface Ticket extends BaseModel {
  attendee_id: string;
  event_id: string;
  ticket_number: string;
  qr_code_data: string;
  security_hash: string;
  ticket_type: TicketType;
  access_level: string;
  is_used: boolean;
  used_at?: string;
  used_by?: string;
  delivery_method: DeliveryMethod;
  delivered_at?: string;
  template_data?: Record<string, JSONValue>;
  status: string;
  attendee?: Attendee;
}

export type TicketType = "standard" | "vip" | "staff" | "speaker" | "sponsor";
export type DeliveryMethod = "email" | "sms" | "download" | "print";

// Attendance Types
export interface AttendanceRecord extends BaseModel {
  attendee_id: string;
  event_id: string;
  action_type: AttendanceAction;
  timestamp: string;
  location?: string;
  notes?: string;
  recorded_by?: string;
  method: AttendanceMethod;
  device_info?: DeviceInfo;
}

export type AttendanceAction = "check_in" | "check_out";
export type AttendanceMethod = "qr_scan" | "manual" | "bulk" | "api";

export interface DeviceInfo {
  user_agent?: string;
  ip_address?: string;
  location?: string;
}

// Form Types
export interface CustomField {
  id: string;
  name: string;
  label: string;
  type: FieldType;
  required: boolean;
  options?: string[];
  placeholder?: string;
  help_text?: string;
  validation?: FieldValidation;
  order: number;
}

export type FieldType =
  | "text"
  | "email"
  | "phone"
  | "number"
  | "select"
  | "multiselect"
  | "textarea"
  | "checkbox"
  | "date"
  | "time";

export interface FieldValidation {
  min_length?: number;
  max_length?: number;
  pattern?: string;
  min_value?: number;
  max_value?: number;
}

// Subscription Types
export type SubscriptionTier =
  | "free"
  | "starter"
  | "professional"
  | "enterprise";

export interface UsageLimits {
  monthly_events: number;
  monthly_attendees: number;
  storage_gb: number;
  team_members: number;
  custom_branding: boolean;
  api_access: boolean;
  advanced_analytics: boolean;
}

export interface OrganizationStats {
  total_events: number;
  total_attendees: number;
  active_events: number;
  upcoming_events: number;
  storage_used: number;
  storage_limit: number;
}

export interface UserActivity {
  id: string;
  user_id: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details?: Record<string, JSONValue>;
  ip_address?: string;
  user_agent?: string;
  created_at: string;
}

export interface OrganizationSettings {
  branding: BrandingSettings;
  notifications: NotificationSettings;
  security: SecuritySettings;
  integrations: IntegrationSettings;
}

export interface BrandingSettings {
  primary_color?: string;
  secondary_color?: string;
  logo_url?: string;
  custom_domain?: string;
  email_template?: string;
  ticket_template?: string;
}

export interface NotificationSettings {
  email_notifications: boolean;
  sms_notifications: boolean;
  push_notifications: boolean;
  reminder_hours: number[];
  weekly_digest: boolean;
  event_reminders: boolean;
  registration_notifications: boolean;
}

export interface SecuritySettings {
  two_factor_required: boolean;
  password_policy: PasswordPolicy;
  session_timeout: number;
  ip_whitelist?: string[];
  allowed_domains?: string[];
}

export interface PasswordPolicy {
  min_length: number;
  require_uppercase: boolean;
  require_lowercase: boolean;
  require_numbers: boolean;
  require_symbols: boolean;
  max_age_days?: number;
}

export interface IntegrationSettings {
  google_calendar: boolean;
  outlook_calendar: boolean;
  zoom_integration: boolean;
  slack_notifications: boolean;
  webhooks: Webhook[];
}

export interface Webhook {
  id: string;
  name: string;
  url: string;
  events: string[];
  is_active: boolean;
  secret?: string;
}

// Address Type
export interface Address {
  line1: string;
  line2?: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
}

// API Response Types
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface APIError {
  detail: string;
  code?: string;
  field?: string;
}

export interface APIResponse<T = unknown> {
  data?: T;
  message?: string;
  errors?: APIError[];
  success: boolean;
}

// Analytics Types
export interface EventAnalytics {
  event_id: string;
  registration_stats: RegistrationStats;
  attendance_stats: AttendanceStats;
  demographic_data: DemographicData;
  timeline_data: TimelineData[];
}

export interface RegistrationStats {
  total_registered: number;
  total_approved: number;
  total_rejected: number;
  total_cancelled: number;
  registration_rate: number;
  approval_rate: number;
}

export interface AttendanceStats {
  total_checked_in: number;
  total_checked_out: number;
  attendance_rate: number;
  peak_attendance: number;
  peak_attendance_time: string;
  average_session_duration: number;
}

export interface DemographicData {
  by_age: Record<string, number>;
  by_location: Record<string, number>;
  by_department: Record<string, number>;
  by_registration_source: Record<string, number>;
}

export interface TimelineData {
  timestamp: string;
  registrations: number;
  check_ins: number;
  check_outs: number;
  active_attendees: number;
}

// Dashboard Types
export interface DashboardStats {
  organization_id: string;
  period: "today" | "week" | "month" | "quarter" | "year";
  events: {
    total: number;
    active: number;
    completed: number;
    upcoming: number;
  };
  attendees: {
    total: number;
    new_this_period: number;
    check_in_rate: number;
    no_shows: number;
  };
  engagement: {
    average_attendance_rate: number;
    repeat_attendee_rate: number;
    registration_conversion: number;
  };
  trends: TrendData[];
}

export interface TrendData {
  date: string;
  events: number;
  registrations: number;
  check_ins: number;
}

// Filter and Search Types
export interface EventFilters {
  status?: EventStatus[];
  event_type?: EventType[];
  date_from?: string;
  date_to?: string;
  location?: string;
  created_by?: string;
  has_capacity?: boolean;
  is_public?: boolean;
  is_virtual?: boolean;
  upcoming_only?: boolean;
}

export interface AttendeeFilters {
  status?: AttendeeStatus[];
  registration_date_from?: string;
  registration_date_to?: string;
  has_checked_in?: boolean;
  event_id?: string;
  user_id?: string;
}

export interface SearchParams {
  q?: string;
  page?: number;
  per_page?: number;
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

// Form State Types
export interface FormState<T> {
  data: T;
  errors: Record<string, string>;
  isSubmitting: boolean;
  isValid: boolean;
  isDirty: boolean;
}

// QR Scanner Types
export interface QRScanResult {
  text: string;
  timestamp: number;
  format?: string;
}

export interface ScannerConfig {
  aspectRatio?: number;
  fps?: number;
  qrbox?: number;
  disableFlip?: boolean;
  rememberLastUsedCamera?: boolean;
}

// Notification Types
export interface Notification {
  id: string;
  title: string;
  message: string;
  type: "success" | "error" | "warning" | "info";
  timestamp: string;
  read: boolean;
  action_url?: string;
  action_text?: string;
}

// Theme and UI Types
export interface ThemeConfig {
  mode: "light" | "dark" | "system";
  primaryColor: string;
  accentColor: string;
  fontSize: "small" | "medium" | "large";
  compactMode: boolean;
}

// Export/Import Types
export interface ExportOptions {
  format: "csv" | "xlsx" | "pdf";
  fields: string[];
  filters?: Record<string, unknown>;
  date_range?: {
    start: string;
    end: string;
  };
}

export interface ImportResult {
  total_rows: number;
  successful_imports: number;
  failed_imports: number;
  errors: ImportError[];
}

export interface ImportError {
  row: number;
  field?: string;
  message: string;
  value?: any;
}

// WebSocket Types
export interface WebSocketMessage {
  type: string;
  event_id?: string;
  organization_id?: string;
  data: unknown;
  timestamp: string;
}

export interface RealTimeUpdate {
  type: "event_update" | "attendee_update" | "check_in" | "registration";
  event_id: string;
  data: unknown;
}

// Route Types
export interface RouteConfig {
  path: string;
  component: React.ComponentType<unknown>;
  exact?: boolean;
  roles?: UserRole[];
  permissions?: string[];
  title?: string;
  layout?: "default" | "auth" | "public";
}

// Store Types (for Zustand)
export interface AuthState {
  user: User | null;
  currentOrganization: Organization | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  permissions: Permission[];
}

export interface UIState {
  sidebarOpen: boolean;
  theme: ThemeConfig;
  notifications: Notification[];
  loading: boolean;
  error: string | null;
}

export interface BulkInviteResult {
    successful: number;
    failed: number;
    errors: Array<{ email: string; error: string }>;
}

export interface EventState {
  currentEvent: Event | null;
  events: Event[];
  filters: EventFilters;
  searchParams: SearchParams;
}

// Utility Types
export type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

export type Optional<T, K extends keyof T> = Omit<T, K> & Partial<Pick<T, K>>;

export type RequiredBy<T, K extends keyof T> = T & Required<Pick<T, K>>;

// React Hook Types
export interface UseApiOptions {
  enabled?: boolean;
  refetchOnWindowFocus?: boolean;
  staleTime?: number;
  gcTime?: number; // Formerly cacheTime in React Query v4
}

export interface UseMutationOptions<TData, TError, TVariables> {
  onSuccess?: (data: TData, variables: TVariables) => void;
  onError?: (error: TError, variables: TVariables) => void;
  onSettled?: (
    data: TData | undefined,
    error: TError | null,
    variables: TVariables
  ) => void;
}
