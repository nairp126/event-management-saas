// src/hooks/useReports.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { reportService, ReportFormat, ReportType, AnalyticsMetric } from "@/services/reportService";
import { showToast } from "@/components/ui/Toast";
import { useAuth } from "@/contexts/AuthContext";

export const useDashboardAnalytics = (
  period: "today" | "week" | "month" | "quarter" | "year" = "month"
) => {
  const { currentOrganization } = useAuth();

  return useQuery({
    queryKey: ["reports", "dashboard", currentOrganization?.id, period],
    queryFn: () =>
      reportService.getDashboardAnalytics(currentOrganization!.id, period),
    enabled: !!currentOrganization?.id,
    staleTime: 5 * 60 * 1000, // 5 minutes
    refetchInterval: 5 * 60 * 1000, // Refetch every 5 minutes
  });
};

export const useAnalytics = (
  metrics: AnalyticsMetric[],
  timeRange: { start: string; end: string },
  groupBy?: "day" | "week" | "month",
  eventIds?: string[]
) => {
  const { currentOrganization } = useAuth();

  return useQuery({
    queryKey: [
      "reports",
      "analytics",
      currentOrganization?.id,
      metrics,
      timeRange,
      groupBy,
      eventIds,
    ],
    queryFn: () =>
      reportService.getAnalytics({
        organization_id: currentOrganization!.id,
        metrics,
        time_range: timeRange,
        group_by: groupBy,
        event_ids: eventIds,
      }),
    enabled: !!currentOrganization?.id && metrics.length > 0,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useEventAttendanceReport = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      eventId,
      format,
      includeCharts,
      includeDetails,
    }: {
      eventId: string;
      format: ReportFormat;
      includeCharts?: boolean;
      includeDetails?: boolean;
    }) =>
      reportService.generateEventAttendanceReport(eventId, {
        format,
        include_charts: includeCharts,
        include_details: includeDetails,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      showToast.success("Report generation started");
    },
    onError: () => {
      showToast.error("Failed to generate report");
    },
  });
};

export const useEventSummaryReport = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      eventId,
      format,
    }: {
      eventId: string;
      format?: ReportFormat;
    }) => reportService.generateEventSummaryReport(eventId, format),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      showToast.success("Summary report generation started");
    },
    onError: () => {
      showToast.error("Failed to generate summary report");
    },
  });
};

export const useCustomReport = () => {
  const queryClient = useQueryClient();
  const { currentOrganization } = useAuth();

  return useMutation({
    mutationFn: (data: {
      title: string;
      metrics: AnalyticsMetric[];
      time_range: { start: string; end: string };
      format: ReportFormat;
      filters?: Record<string, any>;
    }) =>
      reportService.generateCustomReport({
        ...data,
        organization_id: currentOrganization!.id,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      showToast.success("Custom report generation started");
    },
    onError: () => {
      showToast.error("Failed to generate custom report");
    },
  });
};

export const useReportStatus = (reportId: string, enabled: boolean = true) => {
  return useQuery({
    queryKey: ["reports", reportId, "status"],
    queryFn: () => reportService.getReportStatus(reportId),
    enabled: !!reportId && enabled,
    staleTime: 5 * 1000, // 5 seconds - check frequently while processing
    refetchInterval: (query) => {
      // Stop polling when report is complete or failed
      const data = query.state.data;
      if (data?.status === "completed" || data?.status === "failed") {
        return false;
      }
      return 5 * 1000; // Poll every 5 seconds while processing
    },
  });
};

export const useReportsList = (params?: {
  type?: ReportType;
  skip?: number;
  limit?: number;
}) => {
  const { currentOrganization } = useAuth();

  return useQuery({
    queryKey: ["reports", "list", currentOrganization?.id, params],
    queryFn: () => reportService.listReports(currentOrganization!.id, params),
    enabled: !!currentOrganization?.id,
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useDeleteReport = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (reportId: string) => reportService.deleteReport(reportId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      showToast.success("Report deleted");
    },
    onError: () => {
      showToast.error("Failed to delete report");
    },
  });
};

export const useDownloadReport = () => {
  return useMutation({
    mutationFn: ({
      reportId,
      filename,
    }: {
      reportId: string;
      filename?: string;
    }) => reportService.downloadReport(reportId, filename),
    onSuccess: () => {
      showToast.success("Report downloaded");
    },
    onError: () => {
      showToast.error("Failed to download report");
    },
  });
};

export const useEmailReport = () => {
  return useMutation({
    mutationFn: ({
      reportId,
      recipientEmails,
      customMessage,
    }: {
      reportId: string;
      recipientEmails: string[];
      customMessage?: string;
    }) => reportService.emailReport(reportId, recipientEmails, customMessage),
    onSuccess: () => {
      showToast.success("Report sent via email");
    },
    onError: () => {
      showToast.error("Failed to email report");
    },
  });
};

export const useScheduleReport = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (config: {
      report_type: "attendance" | "registration" | "summary" | "custom";
      organization_id: string;
      schedule: "daily" | "weekly" | "monthly";
      recipients: string[];
      format: ReportFormat;
    }) => reportService.scheduleReport(config),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports", "scheduled"] });
      showToast.success("Report scheduled successfully");
    },
    onError: () => {
      showToast.error("Failed to schedule report");
    },
  });
};
