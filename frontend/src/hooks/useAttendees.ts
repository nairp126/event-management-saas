// src/hooks/useAttendees.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { eventService } from "@/services/eventService";
import { AttendeeFilters, SearchParams } from "@/types";
import { showToast } from "@/components/ui/Toast";

export const useAttendees = (
  eventId: string,
  params?: AttendeeFilters & SearchParams
) => {
  return useQuery({
    queryKey: ["events", eventId, "attendees", params],
    queryFn: () => eventService.getAttendees(eventId, params),
    enabled: !!eventId,
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useAttendee = (eventId: string, attendeeId: string) => {
  return useQuery({
    queryKey: ["events", eventId, "attendees", attendeeId],
    queryFn: () => eventService.getAttendee(eventId, attendeeId),
    enabled: !!eventId && !!attendeeId,
  });
};

export const useCheckInAttendee = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      eventId,
      attendeeId,
      data,
    }: {
      eventId: string;
      attendeeId: string;
      data?: { location?: string; notes?: string };
    }) => eventService.checkInAttendee(eventId, attendeeId, data),
    onSuccess: (attendee) => {
      // Invalidate attendee list
      queryClient.invalidateQueries({
        queryKey: ["events", attendee.event_id, "attendees"],
      });
      // Update specific attendee data
      queryClient.setQueryData(
        ["events", attendee.event_id, "attendees", attendee.id],
        attendee
      );
      showToast.success("Attendee checked in successfully!");
    },
    onError: (error) => {
      showToast.error("Failed to check in attendee");
    },
  });
};

export const useBulkCheckIn = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      eventId,
      data,
    }: {
      eventId: string;
      data: { attendee_ids: string[]; location?: string; notes?: string };
    }) => eventService.bulkCheckIn(eventId, data),
    onSuccess: (result, { eventId }) => {
      queryClient.invalidateQueries({
        queryKey: ["events", eventId, "attendees"],
      });
      showToast.success(
        `Successfully checked in ${result.successful_count || 0} attendees`
      );
    },
    onError: (error) => {
      showToast.error("Bulk check-in failed");
    },
  });
};
