// src/hooks/useDashboardStats.ts
import { useQuery } from "@tanstack/react-query";
import { dashboardService } from "@/services/dashboardService";
import { DashboardStats } from "@/types";

export const useDashboardStats = (
  organizationId: string | undefined,
  period: "today" | "week" | "month" | "quarter" | "year" = "month"
) => {
  return useQuery({
    queryKey: ["dashboard", "stats", organizationId, period],
    queryFn: () => {
      if (!organizationId) throw new Error("Organization ID is required");
      return dashboardService.getDashboardStats(organizationId, period);
    },
    enabled: !!organizationId,
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchInterval: 5 * 60 * 1000, // Refetch every 5 minutes
  });
};
