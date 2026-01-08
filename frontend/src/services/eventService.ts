import {
  Event,
  EventFilters,
  Attendee,
  AttendeeFilters,
  EventAnalytics,
  ExportOptions,
  PaginatedResponse,
  SearchParams,
  Location,
  EventSettings,
  AttendeeCreate,
  AttendeeUpdate,
  BulkAttendeeResponse,
} from "@/types";
import { apiClient } from "./api";

export interface CreateEventData {
  title: string;
  description?: string;
  event_type: string;
  start_datetime: string;
  end_datetime: string;
  timezone: string;
  location?: Location;
  capacity?: number;
  registration_required: boolean;
  approval_required: boolean;
  allow_guests: boolean;
  is_public: boolean;
  settings: EventSettings;
}

export interface UpdateEventData extends Partial<CreateEventData> {
  status?: string;
}

interface BulkCheckInData {
  attendee_ids: string[];
  location?: string;
  notes?: string;
}

class EventService {
  private readonly basePath = "/events";

  async getEvents(
    params?: EventFilters & SearchParams
  ): Promise<PaginatedResponse<Event>> {
    const response = await apiClient.get<PaginatedResponse<Event>>(
      this.basePath,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch events");
    }
    return response.data;
  }

  async getEvent(eventId: string): Promise<Event> {
    const response = await apiClient.get<Event>(`${this.basePath}/${eventId}`);
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch event");
    }
    return response.data;
  }

  async createEvent(data: CreateEventData): Promise<Event> {
    const response = await apiClient.post<Event>(this.basePath, data);
    if (!response.success || !response.data) {
      throw new Error("Failed to create event");
    }
    return response.data;
  }

  async updateEvent(eventId: string, data: UpdateEventData): Promise<Event> {
    const response = await apiClient.patch<Event>(
      `${this.basePath}/${eventId}`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to update event");
    }
    return response.data;
  }

  async deleteEvent(eventId: string): Promise<void> {
    const response = await apiClient.delete(`${this.basePath}/${eventId}`);
    if (!response.success) {
      throw new Error("Failed to delete event");
    }
  }

  async duplicateEvent(
    eventId: string,
    data: { title: string; start_datetime: string; end_datetime: string }
  ): Promise<Event> {
    const response = await apiClient.post<Event>(
      `${this.basePath}/${eventId}/duplicate`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to duplicate event");
    }
    return response.data;
  }

  async publishEvent(eventId: string): Promise<Event> {
    const response = await apiClient.post<Event>(
      `${this.basePath}/${eventId}/publish`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to publish event");
    }
    return response.data;
  }

  async cancelEvent(eventId: string, reason?: string): Promise<Event> {
    const response = await apiClient.post<Event>(
      `${this.basePath}/${eventId}/cancel`,
      { reason }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to cancel event");
    }
    return response.data;
  }

  async getAttendees(
    eventId: string,
    params?: AttendeeFilters & SearchParams
  ): Promise<PaginatedResponse<Attendee>> {
    const response = await apiClient.get<PaginatedResponse<Attendee>>(
      `${this.basePath}/${eventId}/attendees`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch attendees");
    }
    return response.data;
  }

  async getAttendee(eventId: string, attendeeId: string): Promise<Attendee> {
    const response = await apiClient.get<Attendee>(
      `${this.basePath}/${eventId}/attendees/${attendeeId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch attendee");
    }
    return response.data;
  }

  async addAttendee(eventId: string, data: AttendeeCreate): Promise<Attendee> {
    const response = await apiClient.post<Attendee>(
      `${this.basePath}/${eventId}/attendees`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to add attendee");
    }
    return response.data;
  }

  async updateAttendee(
    eventId: string,
    attendeeId: string,
    data: AttendeeUpdate
  ): Promise<Attendee> {
    const response = await apiClient.patch<Attendee>(
      `${this.basePath}/${eventId}/attendees/${attendeeId}`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to update attendee");
    }
    return response.data;
  }

  async removeAttendee(eventId: string, attendeeId: string): Promise<void> {
    const response = await apiClient.delete(
      `${this.basePath}/${eventId}/attendees/${attendeeId}`
    );
    if (!response.success) {
      throw new Error("Failed to remove attendee");
    }
  }

  async bulkImportAttendees(
    eventId: string,
    file: File,
    onProgress?: (progress: number) => void
  ): Promise<BulkAttendeeResponse> {
    const response = await apiClient.uploadFile<BulkAttendeeResponse>(
      `${this.basePath}/${eventId}/attendees/import`,
      file,
      onProgress
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to import attendees");
    }
    return response.data;
  }

  async bulkCheckIn(eventId: string, data: BulkCheckInData): Promise<any> {
    const response = await apiClient.post<any>(
      `${this.basePath}/${eventId}/check-in/bulk`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to perform bulk check-in");
    }
    return response.data;
  }

  async checkInAttendee(
    eventId: string,
    attendeeId: string,
    data?: { location?: string; notes?: string }
  ): Promise<Attendee> {
    const response = await apiClient.post<Attendee>(
      `${this.basePath}/${eventId}/attendees/${attendeeId}/check-in`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to check in attendee");
    }
    return response.data;
  }

  async checkOutAttendee(
    eventId: string,
    attendeeId: string,
    data?: { location?: string; notes?: string }
  ): Promise<Attendee> {
    const response = await apiClient.post<Attendee>(
      `${this.basePath}/${eventId}/attendees/${attendeeId}/check-out`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to check out attendee");
    }
    return response.data;
  }

  async validateQRCode(
    qrData: string
  ): Promise<{
    valid: boolean;
    attendee?: Attendee;
    event?: Event;
    message: string;
  }> {
    const response = await apiClient.post<any>("/tickets/validate", {
      qr_data: qrData,
    });
    if (!response.success || !response.data) {
      throw new Error("Failed to validate QR code");
    }
    return response.data;
  }

  async scanQRCode(
    qrData: string,
    location?: string
  ): Promise<{ success: boolean; attendee: Attendee; message: string }> {
    const response = await apiClient.post<any>("/tickets/scan", {
      qr_data: qrData,
      location,
    });
    if (!response.success || !response.data) {
      throw new Error("Failed to scan QR code");
    }
    return response.data;
  }

  async getEventAnalytics(
    eventId: string,
    dateRange?: { start: string; end: string }
  ): Promise<EventAnalytics> {
    const response = await apiClient.get<EventAnalytics>(
      `${this.basePath}/${eventId}/analytics`,
      {
        params: dateRange,
      }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch event analytics");
    }
    return response.data;
  }

  async exportAttendees(
    eventId: string,
    options: ExportOptions
  ): Promise<void> {
    const params = new URLSearchParams();
    params.append("format", options.format);
    if (options.fields) {
      params.append("fields", options.fields.join(","));
    }
    if (options.date_range) {
      params.append("start_date", options.date_range.start);
      params.append("end_date", options.date_range.end);
    }

    await apiClient.downloadFile(
      `${this.basePath}/${eventId}/attendees/export?${params.toString()}`,
      `attendees-${eventId}.${options.format}`
    );
  }

  async exportEventReport(
    eventId: string,
    format: "pdf" | "xlsx" = "pdf"
  ): Promise<void> {
    await apiClient.downloadFile(
      `${this.basePath}/${eventId}/report?format=${format}`,
      `event-report-${eventId}.${format}`
    );
  }

  async registerGuest(
    eventSlug: string,
    data: AttendeeCreate
  ): Promise<{ success: boolean; attendee?: Attendee; message: string }> {
    const response = await apiClient.post<any>(
      `/public/events/${eventSlug}/register`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to register for event");
    }
    return response.data;
  }

  async getPublicEvent(eventSlug: string): Promise<Event> {
    const response = await apiClient.get<Event>(`/public/events/${eventSlug}`);
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch public event");
    }
    return response.data;
  }
}

export const eventService = new EventService();
