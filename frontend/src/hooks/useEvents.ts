// src/hooks/useEvents.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { eventService, CreateEventData, UpdateEventData } from "@/services/eventService";
import { Event, EventFilters, SearchParams } from "@/types";
import { showToast } from "@/components/ui/Toast";

export const useEvents = (params?: EventFilters & SearchParams) => {
  return useQuery({
    queryKey: ["events", params],
    queryFn: () => eventService.getEvents(params),
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useEvent = (eventId: string) => {
  return useQuery({
    queryKey: ["events", eventId],
    queryFn: () => eventService.getEvent(eventId),
    enabled: !!eventId,
  });
};

export const useCreateEvent = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: CreateEventData) => eventService.createEvent(data),
    onSuccess: (newEvent) => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      showToast.success("Event created successfully!");
    },
    onError: (error) => {
      showToast.error("Failed to create event");
    },
  });
};

export const useUpdateEvent = (eventId: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: UpdateEventData) => eventService.updateEvent(eventId, data),
    onSuccess: (updatedEvent) => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.setQueryData(["events", eventId], updatedEvent);
      showToast.success("Event updated successfully!");
    },
    onError: (error) => {
      showToast.error("Failed to update event");
    },
  });
};

export const useDeleteEvent = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (eventId: string) => eventService.deleteEvent(eventId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      showToast.success("Event deleted successfully!");
    },
    onError: (error) => {
      showToast.error("Failed to delete event");
    },
  });
};
