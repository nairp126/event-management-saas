// src/services/reportService.ts
import { apiClient } from "./api";

export type ReportFormat = "pdf" | "csv" | "xlsx";
export type ReportType = "attendance" | "registration" | "summary" | "custom";
export type AnalyticsMetric =
  | "registrations"
  | "attendance"
  | "check_ins"
  | "no_shows"
  | "revenue";

interface TimeRange {
  start: string;
  end: string;
}

interface DashboardAnalytics {
  organization_id: string;
  period: string;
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
  trends: Array<{
    date: string;
    events: number;
    registrations: number;
    check_ins: number;
  }>;
}

interface AnalyticsRequest {
  organization_id: string;
  metrics: AnalyticsMetric[];
  time_range: TimeRange;
  group_by?: "day" | "week" | "month";
  event_ids?: string[];
}

interface AnalyticsResponse {
  metrics: Record<string, number>;
  series: Array<{
    date: string;
    values: Record<string, number>;
  }>;
}

interface ReportGenerationRequest {
  format: ReportFormat;
  include_charts?: boolean;
  include_details?: boolean;
  filters?: Record<string, any>;
}

interface Report {
  id: string;
  title: string;
  type: ReportType;
  status: "pending" | "processing" | "completed" | "failed";
  format: ReportFormat;
  download_url?: string;
  created_at: string;
  completed_at?: string;
  error?: string;
}

interface CustomReportRequest {
  organization_id: string;
  title: string;
  metrics: AnalyticsMetric[];
  time_range: TimeRange;
  format: ReportFormat;
  filters?: Record<string, any>;
}

class ReportService {
  private readonly basePath = "/reports";

  async getDashboardAnalytics(
    organizationId: string,
    period: "today" | "week" | "month" | "quarter" | "year" = "month"
  ): Promise<DashboardAnalytics> {
    const response = await apiClient.get<DashboardAnalytics>(
      `${this.basePath}/dashboard/${organizationId}`,
      { params: { period } }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch dashboard analytics");
    }
    return response.data;
  }

  async getAnalytics(request: AnalyticsRequest): Promise<AnalyticsResponse> {
    const response = await apiClient.post<AnalyticsResponse>(
      `${this.basePath}/analytics`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch analytics");
    }
    return response.data;
  }

  async generateEventAttendanceReport(
    eventId: string,
    request: ReportGenerationRequest
  ): Promise<{ report_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/events/${eventId}/attendance`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate attendance report");
    }
    return response.data;
  }

  async generateEventRegistrationReport(
    eventId: string,
    request: ReportGenerationRequest & { status_filter?: string }
  ): Promise<{ report_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/events/${eventId}/registration`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate registration report");
    }
    return response.data;
  }

  async generateEventSummaryReport(
    eventId: string,
    format: ReportFormat = "pdf"
  ): Promise<{ report_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/events/${eventId}/summary`,
      { format }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate event summary report");
    }
    return response.data;
  }

  async generateOrganizationEventsReport(
    organizationId: string,
    params: {
      start_date?: string;
      end_date?: string;
      format?: ReportFormat;
    }
  ): Promise<{ report_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/organizations/${organizationId}/events`,
      params
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate organization events report");
    }
    return response.data;
  }

  async generateCustomReport(
    request: CustomReportRequest
  ): Promise<{ report_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/custom`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate custom report");
    }
    return response.data;
  }

  async getReportStatus(reportId: string): Promise<Report> {
    const response = await apiClient.get<Report>(
      `${this.basePath}/${reportId}/status`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch report status");
    }
    return response.data;
  }

  async listReports(
    organizationId: string,
    params?: { type?: ReportType; skip?: number; limit?: number }
  ): Promise<{ items: Report[]; total: number }> {
    const response = await apiClient.get<any>(
      `${this.basePath}/organization/${organizationId}`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to list reports");
    }
    return response.data;
  }

  async deleteReport(reportId: string): Promise<void> {
    const response = await apiClient.delete(`${this.basePath}/${reportId}`);
    if (!response.success) {
      throw new Error("Failed to delete report");
    }
  }

  async downloadReport(reportId: string, filename?: string): Promise<void> {
    const report = await this.getReportStatus(reportId);
    if (report.status !== "completed" || !report.download_url) {
      throw new Error("Report is not ready for download");
    }
    await apiClient.downloadFile(
      report.download_url,
      filename || `report-${reportId}.${report.format}`
    );
  }

  async emailReport(
    reportId: string,
    recipientEmails: string[],
    customMessage?: string
  ): Promise<{ sent: boolean }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/${reportId}/email`,
      {
        recipient_emails: recipientEmails,
        custom_message: customMessage,
      }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to email report");
    }
    return response.data;
  }

  async scheduleReport(config: {
    report_type: ReportType;
    organization_id: string;
    schedule: "daily" | "weekly" | "monthly";
    recipients: string[];
    format: ReportFormat;
  }): Promise<{ schedule_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/schedule`,
      config
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to schedule report");
    }
    return response.data;
  }
}

export const reportService = new ReportService();
