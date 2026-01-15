// src/services/attendanceService.ts
import { AttendanceRecord, Attendee, PaginatedResponse } from "@/types";
import { apiClient } from "./api";

interface CheckInData {
  attendee_id: string;
  event_id: string;
  location?: string;
  notes?: string;
  method?: "qr_scan" | "manual" | "bulk";
}

interface CheckOutData {
  attendee_id: string;
  event_id: string;
  location?: string;
  notes?: string;
}

interface BulkCheckInData {
  event_id: string;
  attendee_ids: string[];
  location?: string;
  notes?: string;
}

interface BulkCheckOutData {
  event_id: string;
  attendee_ids: string[];
  location?: string;
  notes?: string;
}

interface AttendanceStats {
  total_registered: number;
  total_checked_in: number;
  total_checked_out: number;
  currently_present: number;
  attendance_rate: number;
  peak_attendance: number;
  peak_attendance_time?: string;
  average_duration_minutes: number;
}

interface AttendanceBreakdown {
  by_hour: Array<{ hour: string; count: number }>;
  by_status: { checked_in: number; checked_out: number; not_checked_in: number };
  by_method: { qr_scan: number; manual: number; bulk: number };
}

interface RealTimeAttendance {
  event_id: string;
  currently_present: number;
  total_checked_in: number;
  last_updated: string;
  recent_activity: Array<{
    attendee_name: string;
    action: "check_in" | "check_out";
    timestamp: string;
  }>;
}

interface AttendanceReportRequest {
  event_id: string;
  format: "pdf" | "csv" | "xlsx";
  include_details: boolean;
  date_range?: { start: string; end: string };
}

class AttendanceService {
  private readonly basePath = "/attendance";

  async checkIn(data: CheckInData): Promise<AttendanceRecord> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/check-in`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to check in attendee");
    }
    return response as AttendanceRecord;
  }

  async checkOut(data: CheckOutData): Promise<AttendanceRecord> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/check-out`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to check out attendee");
    }
    return response as AttendanceRecord;
  }

  async bulkCheckIn(
    data: BulkCheckInData
  ): Promise<{ successful_count: number; failed_count: number; results: any[] }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/bulk-check-in`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to perform bulk check-in");
    }
    return response as { successful_count: number; failed_count: number; results: any[] };
  }

  async bulkCheckOut(
    data: BulkCheckOutData
  ): Promise<{ successful_count: number; failed_count: number; results: any[] }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/bulk-check-out`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to perform bulk check-out");
    }
    return response as { successful_count: number; failed_count: number; results: any[] };
  }

  async getAttendanceStats(eventId: string): Promise<AttendanceStats> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/stats/${eventId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch attendance stats");
    }
    return response as AttendanceStats;
  }

  async getAttendanceBreakdown(eventId: string): Promise<AttendanceBreakdown> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/breakdown/${eventId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch attendance breakdown");
    }
    return response as AttendanceBreakdown;
  }

  async getRealTimeAttendance(eventId: string): Promise<RealTimeAttendance> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/realtime/${eventId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch real-time attendance");
    }
    return response as RealTimeAttendance;
  }

  async getAttendanceRecords(
    eventId: string,
    params?: { status?: string; skip?: number; limit?: number }
  ): Promise<PaginatedResponse<AttendanceRecord>> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/records/${eventId}`,
      { params }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch attendance records");
    }
    return response as PaginatedResponse<AttendanceRecord>;
  }

  async getAttendeeHistory(
    attendeeId: string
  ): Promise<AttendanceRecord[]> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/history/${attendeeId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch attendee history");
    }
    return response as AttendanceRecord[];
  }

  async validateTicketForCheckin(
    qrData: string
  ): Promise<{
    valid: boolean;
    attendee?: Attendee;
    event_id?: string;
    message: string;
    already_checked_in?: boolean;
  }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/validate`,
      { qr_data: qrData }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to validate ticket");
    }
    return response as any;
  }

  async generateAttendanceReport(
    request: AttendanceReportRequest
  ): Promise<{ report_id: string; status: string }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/reports/generate`,
      request
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to generate attendance report");
    }
    return response as { report_id: string; status: string };
  }

  async getReportStatus(
    reportId: string
  ): Promise<{ status: string; download_url?: string; error?: string }> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/reports/${reportId}/status`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch report status");
    }
    return response as { status: string; download_url?: string; error?: string };
  }
}

export const attendanceService = new AttendanceService();
