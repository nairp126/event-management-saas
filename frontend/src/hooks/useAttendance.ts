// src/hooks/useAttendance.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { attendanceService } from "@/services/attendanceService";
import { showToast } from "@/components/ui/Toast";

export const useAttendanceStats = (eventId: string) => {
  return useQuery({
    queryKey: ["attendance", eventId, "stats"],
    queryFn: () => attendanceService.getAttendanceStats(eventId),
    enabled: !!eventId,
    staleTime: 30 * 1000, // 30 seconds - refresh more frequently for live events
    refetchInterval: 60 * 1000, // Auto-refresh every minute
  });
};

export const useAttendanceBreakdown = (eventId: string) => {
  return useQuery({
    queryKey: ["attendance", eventId, "breakdown"],
    queryFn: () => attendanceService.getAttendanceBreakdown(eventId),
    enabled: !!eventId,
    staleTime: 60 * 1000, // 1 minute
  });
};

export const useRealTimeAttendance = (eventId: string, enabled: boolean = true) => {
  return useQuery({
    queryKey: ["attendance", eventId, "realtime"],
    queryFn: () => attendanceService.getRealTimeAttendance(eventId),
    enabled: !!eventId && enabled,
    staleTime: 10 * 1000, // 10 seconds
    refetchInterval: 15 * 1000, // Auto-refresh every 15 seconds
  });
};

export const useAttendanceRecords = (
  eventId: string,
  params?: { status?: string; skip?: number; limit?: number }
) => {
  return useQuery({
    queryKey: ["attendance", eventId, "records", params],
    queryFn: () => attendanceService.getAttendanceRecords(eventId, params),
    enabled: !!eventId,
    staleTime: 30 * 1000, // 30 seconds
  });
};

export const useCheckIn = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      attendee_id: string;
      event_id: string;
      location?: string;
      notes?: string;
      method?: "qr_scan" | "manual" | "bulk";
    }) => attendanceService.checkIn(data),
    onSuccess: (record) => {
      queryClient.invalidateQueries({
        queryKey: ["attendance", record.event_id],
      });
      queryClient.invalidateQueries({
        queryKey: ["events", record.event_id, "attendees"],
      });
      showToast.success("Check-in successful!");
    },
    onError: () => {
      showToast.error("Failed to check in attendee");
    },
  });
};

export const useCheckOut = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      attendee_id: string;
      event_id: string;
      location?: string;
      notes?: string;
    }) => attendanceService.checkOut(data),
    onSuccess: (record) => {
      queryClient.invalidateQueries({
        queryKey: ["attendance", record.event_id],
      });
      queryClient.invalidateQueries({
        queryKey: ["events", record.event_id, "attendees"],
      });
      showToast.success("Check-out successful!");
    },
    onError: () => {
      showToast.error("Failed to check out attendee");
    },
  });
};

export const useBulkCheckInAttendance = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      event_id: string;
      attendee_ids: string[];
      location?: string;
      notes?: string;
    }) => attendanceService.bulkCheckIn(data),
    onSuccess: (result, variables) => {
      queryClient.invalidateQueries({
        queryKey: ["attendance", variables.event_id],
      });
      queryClient.invalidateQueries({
        queryKey: ["events", variables.event_id, "attendees"],
      });
      showToast.success(
        `Checked in ${result.successful_count} attendees (${result.failed_count} failed)`
      );
    },
    onError: () => {
      showToast.error("Bulk check-in failed");
    },
  });
};

export const useBulkCheckOut = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      event_id: string;
      attendee_ids: string[];
      location?: string;
      notes?: string;
    }) => attendanceService.bulkCheckOut(data),
    onSuccess: (result, variables) => {
      queryClient.invalidateQueries({
        queryKey: ["attendance", variables.event_id],
      });
      queryClient.invalidateQueries({
        queryKey: ["events", variables.event_id, "attendees"],
      });
      showToast.success(
        `Checked out ${result.successful_count} attendees (${result.failed_count} failed)`
      );
    },
    onError: () => {
      showToast.error("Bulk check-out failed");
    },
  });
};

export const useValidateTicket = () => {
  return useMutation({
    mutationFn: (qrData: string) => attendanceService.validateTicketForCheckin(qrData),
    onError: () => {
      showToast.error("Failed to validate ticket");
    },
  });
};

export const useAttendeeHistory = (attendeeId: string) => {
  return useQuery({
    queryKey: ["attendance", "history", attendeeId],
    queryFn: () => attendanceService.getAttendeeHistory(attendeeId),
    enabled: !!attendeeId,
    staleTime: 60 * 1000, // 1 minute
  });
};

export const useGenerateAttendanceReport = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (request: {
      event_id: string;
      format: "pdf" | "csv" | "xlsx";
      include_details: boolean;
      date_range?: { start: string; end: string };
    }) => attendanceService.generateAttendanceReport(request),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      showToast.success("Report generation started");
    },
    onError: () => {
      showToast.error("Failed to generate report");
    },
  });
};
