// src/hooks/useTickets.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { ticketService } from "@/services/ticketService";
import { showToast } from "@/components/ui/Toast";

export const useTicket = (ticketId: string) => {
  return useQuery({
    queryKey: ["tickets", ticketId],
    queryFn: () => ticketService.getTicket(ticketId),
    enabled: !!ticketId,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useEventTickets = (
  eventId: string,
  params?: { status?: string; skip?: number; limit?: number }
) => {
  return useQuery({
    queryKey: ["tickets", "event", eventId, params],
    queryFn: () => ticketService.getEventTickets(eventId, params),
    enabled: !!eventId,
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useEventTicketStats = (eventId: string) => {
  return useQuery({
    queryKey: ["tickets", "event", eventId, "stats"],
    queryFn: () => ticketService.getEventTicketStats(eventId),
    enabled: !!eventId,
    staleTime: 60 * 1000, // 1 minute
  });
};

export const useGenerateTicket = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      attendee_id: string;
      event_id: string;
      ticket_type?: "standard" | "vip" | "staff" | "speaker" | "sponsor";
      access_level?: string;
    }) => ticketService.generateTicket(data),
    onSuccess: (ticket) => {
      queryClient.invalidateQueries({
        queryKey: ["tickets", "event", ticket.event_id],
      });
      showToast.success("Ticket generated successfully!");
    },
    onError: () => {
      showToast.error("Failed to generate ticket");
    },
  });
};

export const useBulkGenerateTickets = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      event_id: string;
      attendee_ids: string[];
      ticket_type?: string;
      send_email?: boolean;
    }) => ticketService.bulkGenerateTickets(data),
    onSuccess: (result, variables) => {
      queryClient.invalidateQueries({
        queryKey: ["tickets", "event", variables.event_id],
      });
      showToast.success(
        `Generated ${result.successful} tickets (${result.failed} failed)`
      );
    },
    onError: () => {
      showToast.error("Failed to generate tickets");
    },
  });
};

export const useValidateTicket = () => {
  return useMutation({
    mutationFn: (qrData: string) => ticketService.validateTicket(qrData),
    onError: () => {
      showToast.error("Failed to validate ticket");
    },
  });
};

export const useDeactivateTicket = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ ticketId, reason }: { ticketId: string; reason: string }) =>
      ticketService.deactivateTicket(ticketId, reason),
    onSuccess: (ticket) => {
      queryClient.invalidateQueries({
        queryKey: ["tickets", ticket.id],
      });
      queryClient.invalidateQueries({
        queryKey: ["tickets", "event", ticket.event_id],
      });
      showToast.success("Ticket deactivated");
    },
    onError: () => {
      showToast.error("Failed to deactivate ticket");
    },
  });
};

export const useDeliverTickets = () => {
  return useMutation({
    mutationFn: (data: {
      ticket_ids: string[];
      method: "email" | "sms" | "download";
      recipient_email?: string;
      custom_message?: string;
    }) => ticketService.deliverTickets(data),
    onSuccess: (result) => {
      showToast.success(
        `Delivered ${result.delivered} tickets (${result.failed} failed)`
      );
    },
    onError: () => {
      showToast.error("Failed to deliver tickets");
    },
  });
};

export const useTicketTemplates = (organizationId: string) => {
  return useQuery({
    queryKey: ["tickets", "templates", organizationId],
    queryFn: () => ticketService.getTemplates(organizationId),
    enabled: !!organizationId,
    staleTime: 10 * 60 * 1000, // 10 minutes
  });
};

export const useExportTickets = () => {
  return useMutation({
    mutationFn: ({
      eventId,
      format,
    }: {
      eventId: string;
      format: "pdf" | "csv" | "xlsx";
    }) => ticketService.exportTickets(eventId, format),
    onSuccess: () => {
      showToast.success("Tickets exported successfully!");
    },
    onError: () => {
      showToast.error("Failed to export tickets");
    },
  });
};

export const useTicketByAttendee = (attendeeId: string) => {
  return useQuery({
    queryKey: ["tickets", "attendee", attendeeId],
    queryFn: () => ticketService.getTicketByAttendee(attendeeId),
    enabled: !!attendeeId,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};
