// src/services/ticketService.ts
import { Ticket, PaginatedResponse } from "@/types";
import { apiClient } from "./api";

interface TicketCreate {
  attendee_id: string;
  event_id: string;
  ticket_type?: "standard" | "vip" | "staff" | "speaker" | "sponsor";
  access_level?: string;
  template_id?: string;
}

interface BulkTicketRequest {
  event_id: string;
  attendee_ids: string[];
  ticket_type?: string;
  send_email?: boolean;
}

interface TicketValidationResult {
  valid: boolean;
  ticket?: Ticket;
  attendee_name?: string;
  event_title?: string;
  status?: string;
  message: string;
  already_used?: boolean;
}

interface QRCodeRequest {
  size?: number;
  format?: "png" | "svg";
  include_logo?: boolean;
}

interface TicketDeliveryRequest {
  ticket_ids: string[];
  method: "email" | "sms" | "download";
  recipient_email?: string;
  recipient_phone?: string;
  custom_message?: string;
}

interface TicketStats {
  total_tickets: number;
  active_tickets: number;
  used_tickets: number;
  delivered_tickets: number;
  pending_delivery: number;
}

interface TicketTemplate {
  id: string;
  name: string;
  design: Record<string, any>;
  organization_id: string;
  is_default: boolean;
}

class TicketService {
  private readonly basePath = "/tickets";

  async generateTicket(data: TicketCreate): Promise<Ticket> {
    const response = await apiClient.post<Ticket>(
      `${this.basePath}/generate`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate ticket");
    }
    return response.data;
  }

  async getTicket(ticketId: string): Promise<Ticket> {
    const response = await apiClient.get<Ticket>(
      `${this.basePath}/${ticketId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch ticket");
    }
    return response.data;
  }

  async bulkGenerateTickets(
    request: BulkTicketRequest
  ): Promise<{ successful: number; failed: number; tickets: Ticket[] }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/bulk-generate`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate tickets in bulk");
    }
    return response.data;
  }

  async validateTicket(qrData: string): Promise<TicketValidationResult> {
    const response = await apiClient.post<TicketValidationResult>(
      `${this.basePath}/validate`,
      { qr_data: qrData }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to validate ticket");
    }
    return response.data;
  }

  async deactivateTicket(
    ticketId: string,
    reason: string
  ): Promise<Ticket> {
    const response = await apiClient.post<Ticket>(
      `${this.basePath}/${ticketId}/deactivate`,
      { reason }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to deactivate ticket");
    }
    return response.data;
  }

  async getEventTickets(
    eventId: string,
    params?: { status?: string; skip?: number; limit?: number }
  ): Promise<PaginatedResponse<Ticket>> {
    const response = await apiClient.get<PaginatedResponse<Ticket>>(
      `${this.basePath}/event/${eventId}`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch event tickets");
    }
    return response.data;
  }

  async getEventTicketStats(eventId: string): Promise<TicketStats> {
    const response = await apiClient.get<TicketStats>(
      `${this.basePath}/event/${eventId}/stats`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch ticket stats");
    }
    return response.data;
  }

  async generateQRCode(
    ticketId: string,
    options?: QRCodeRequest
  ): Promise<{ qr_code_url: string; qr_code_data: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/${ticketId}/qr`,
      options || {}
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to generate QR code");
    }
    return response.data;
  }

  async deliverTickets(
    request: TicketDeliveryRequest
  ): Promise<{ delivered: number; failed: number; delivery_id: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/deliver`,
      request
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to deliver tickets");
    }
    return response.data;
  }

  async getTemplates(
    organizationId: string
  ): Promise<TicketTemplate[]> {
    const response = await apiClient.get<TicketTemplate[]>(
      `${this.basePath}/templates/${organizationId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch ticket templates");
    }
    return response.data;
  }

  async createTemplate(
    data: Omit<TicketTemplate, "id">
  ): Promise<TicketTemplate> {
    const response = await apiClient.post<TicketTemplate>(
      `${this.basePath}/templates`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to create ticket template");
    }
    return response.data;
  }

  async exportTickets(
    eventId: string,
    format: "pdf" | "csv" | "xlsx"
  ): Promise<void> {
    await apiClient.downloadFile(
      `${this.basePath}/event/${eventId}/export?format=${format}`,
      `tickets-${eventId}.${format}`
    );
  }

  async getTicketByAttendee(attendeeId: string): Promise<Ticket | null> {
    try {
      const response = await apiClient.get<Ticket>(
        `${this.basePath}/attendee/${attendeeId}`
      );
      if (!response.success || !response.data) {
        return null;
      }
      return response.data;
    } catch {
      return null;
    }
  }
}

export const ticketService = new TicketService();
