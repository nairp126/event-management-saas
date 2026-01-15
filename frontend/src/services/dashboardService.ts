// src/services/dashboardService.ts
import { DashboardStats, TrendData } from "@/types";
import { apiClient } from "./api";

class DashboardService {
  private readonly basePath = "/dashboard";

  async getDashboardStats(
    organizationId: string,
    period: "today" | "week" | "month" | "quarter" | "year" = "month"
  ): Promise<DashboardStats> {
    if (!organizationId) {
        throw new Error("Organization ID is required");
    }
    
    // Call the correct backend endpoint: /api/v1/reports/dashboard/{organization_id}
    const response = (await apiClient.get<any>(
      `/reports/dashboard/${organizationId}`,
      {
        params: { period },
      }
    )) as any;

    if (response?.detail || response?.error) {
      throw new Error(response.detail || response.error || "Failed to fetch dashboard stats");
    }

    const backendData = response as any;

    // Map backend flat structure to frontend nested structure
    return {
      organization_id: organizationId,
      period: period,
      events: {
        total: backendData.total_events || 0,
        active: backendData.active_events || 0,
        completed: backendData.completed_events || 0,
        upcoming: backendData.upcoming_events || 0,
      },
      attendees: {
        total: backendData.total_attendees || 0,
        new_this_period: backendData.total_registrations_today || 0, // Using today as proxy or need better field
        check_in_rate: backendData.total_attendees > 0 
            ? ((backendData.total_checked_in || 0) / backendData.total_attendees) * 100 
            : 0,
        no_shows: (backendData.total_attendees || 0) - (backendData.total_checked_in || 0),
      },
      engagement: {
        average_attendance_rate: backendData.average_attendance_rate || 0,
        repeat_attendee_rate: 0, // Not provided by backend yet
        registration_conversion: 0, // Not provided by backend yet
      },
      trends: backendData.registration_trend || [] // Map trends if available
    };
  }

  async getTrendData(period: string, metric: string): Promise<TrendData[]> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/trends`,
      {
        params: { period, metric },
      }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch trend data");
    }
    return response as TrendData[];
  }

  async getRecentActivity(limit: number = 10): Promise<any[]> {
    const response = (await apiClient.get<any[]>(`${this.basePath}/activity`, {
      params: { limit },
    })) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch recent activity");
    }
    return response as any[];
  }
}

export const dashboardService = new DashboardService();
