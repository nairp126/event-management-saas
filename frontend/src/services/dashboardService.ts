// src/services/dashboardService.ts
import { DashboardStats, TrendData } from "@/types";
import { apiClient } from "./api";

class DashboardService {
  private readonly basePath = "/dashboard";

  async getDashboardStats(
    period: "today" | "week" | "month" | "quarter" | "year" = "month"
  ): Promise<DashboardStats> {
    const response = await apiClient.get<DashboardStats>(
      `${this.basePath}/stats`,
      {
        params: { period },
      }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch dashboard stats");
    }
    return response.data;
  }

  async getTrendData(period: string, metric: string): Promise<TrendData[]> {
    const response = await apiClient.get<TrendData[]>(
      `${this.basePath}/trends`,
      {
        params: { period, metric },
      }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch trend data");
    }
    return response.data;
  }

  async getRecentActivity(limit: number = 10): Promise<any[]> {
    const response = await apiClient.get<any[]>(`${this.basePath}/activity`, {
      params: { limit },
    });
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch recent activity");
    }
    return response.data;
  }
}

export const dashboardService = new DashboardService();
