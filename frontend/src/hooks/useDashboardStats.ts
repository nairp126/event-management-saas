// src/hooks/useDashboardStats.ts
import { useQuery } from "@tanstack/react-query";
import { dashboardService } from "@/services/dashboardService";
import { DashboardStats } from "@/types";

export const useDashboardStats = (
  period: "today" | "week" | "month" | "quarter" | "year" = "month"
) => {
  return useQuery({
    queryKey: ["dashboard", "stats", period],
    queryFn: () => dashboardService.getDashboardStats(period),
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchInterval: 5 * 60 * 1000, // Refetch every 5 minutes
  });
};
