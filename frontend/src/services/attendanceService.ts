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
    const response = await apiClient.post<AttendanceRecord>(
      `${this.basePath}/check-in`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to check in attendee");
    }
    return response.data;
  }

  async checkOut(data: CheckOutData): Promise<AttendanceRecord> {
    const response = await apiClient.post<AttendanceRecord>(
      `${this.basePath}/check-out`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to check out attendee");
    }
    return response.data;
  }

  async bulkCheckIn(
    data: BulkCheckInData
  ): Promise<{ successful_count: number; failed_count: number; results: any[] }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/bulk-check-in`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to perform bulk check-in");
    }
    return response.data;
  }

  async bulkCheckOut(
    data: BulkCheckOutData
  ): Promise<{ successful_count: number; failed_count: number; results: any[] }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/bulk-check-out`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to perform bulk check-out");
    }
    return response.data;
  }

  async getAttendanceStats(eventId: string): Promise<AttendanceStats> {
    const response = await apiClient.get<AttendanceStats>(
      `${this.basePath}/stats/${eventId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch attendance stats");
    }
    return response.data;
  }

  async getAttendanceBreakdown(eventId: string): Promise<AttendanceBreakdown> {
    const response = await apiClient.get<AttendanceBreakdown>(
      `${this.basePath}/breakdown/${eventId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch attendance breakdown");
    }
    return response.data;
  }

  async getRealTimeAttendance(eventId: string): Promise<RealTimeAttendance> {
    const response = await apiClient.get<RealTimeAttendance>(
      `${this.basePath}/realtime/${eventId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch real-time attendance");
    }
    return response.data;
  }

  async getAttendanceRecords(
    eventId: string,
    params?: { status?: string; skip?: number; limit?: number }
  ): Promise<PaginatedResponse<AttendanceRecord>> {
    const response = await apiClient.get<PaginatedResponse<AttendanceRecord>>(
      `${this.basePath}/records/${eventId}`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch attendance records");
    }
    return response.data;
  }

  async getAttendeeHistory(
    attendeeId: string
  ): Promise<AttendanceRecord[]> {
    const response = await apiClient.get<AttendanceRecord[]>(
      `${this.basePath}/history/${attendeeId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch attendee history");
    }
    return response.data;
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
    const response = await apiClient.post<any>(
      `${this.basePath}/validate`,
      { qr_data: qrData }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to validate ticket");
    }
    return response.data;
  }

  async generateAttendanceReport(
    request: AttendanceReportRequest
  ): Promise<{ report_id: string; status: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/reports/generate`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate attendance report");
    }
    return response.data;
  }

  async getReportStatus(
    reportId: string
  ): Promise<{ status: string; download_url?: string; error?: string }> {
    const response = await apiClient.get<any>(
      `${this.basePath}/reports/${reportId}/status`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch report status");
    }
    return response.data;
  }
}

export const attendanceService = new AttendanceService();
