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
    const response = (await apiClient.post<any>(
      `${this.basePath}/generate`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to generate ticket");
    }
    return response as Ticket;
  }

  async getTicket(ticketId: string): Promise<Ticket> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/${ticketId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch ticket");
    }
    return response as Ticket;
  }

  async bulkGenerateTickets(
    request: BulkTicketRequest
  ): Promise<{ successful: number; failed: number; tickets: Ticket[] }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/bulk-generate`,
      request
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to generate tickets in bulk");
    }
    return response as { successful: number; failed: number; tickets: Ticket[] };
  }

  async validateTicket(qrData: string): Promise<TicketValidationResult> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/validate`,
      { qr_data: qrData }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to validate ticket");
    }
    return response as TicketValidationResult;
  }

  async deactivateTicket(
    ticketId: string,
    reason: string
  ): Promise<Ticket> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/${ticketId}/deactivate`,
      { reason }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to deactivate ticket");
    }
    return response as Ticket;
  }

  async getEventTickets(
    eventId: string,
    params?: { status?: string; skip?: number; limit?: number }
  ): Promise<PaginatedResponse<Ticket>> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/event/${eventId}`,
      { params }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch event tickets");
    }
    return response as PaginatedResponse<Ticket>;
  }

  async getEventTicketStats(eventId: string): Promise<TicketStats> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/event/${eventId}/stats`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch ticket stats");
    }
    return response as TicketStats;
  }

  async generateQRCode(
    ticketId: string,
    options?: QRCodeRequest
  ): Promise<{ qr_code_url: string; qr_code_data: string }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/${ticketId}/qr`,
      options || {}
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to generate QR code");
    }
    return response as { qr_code_url: string; qr_code_data: string };
  }

  async deliverTickets(
    request: TicketDeliveryRequest
  ): Promise<{ delivered: number; failed: number; delivery_id: string }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/deliver`,
      request
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to deliver tickets");
    }
    return response as { delivered: number; failed: number; delivery_id: string };
  }

  async getTemplates(
    organizationId: string
  ): Promise<TicketTemplate[]> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/templates/${organizationId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch ticket templates");
    }
    return response as TicketTemplate[];
  }

  async createTemplate(
    data: Omit<TicketTemplate, "id">
  ): Promise<TicketTemplate> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/templates`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to create ticket template");
    }
    return response as TicketTemplate;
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
      const response = (await apiClient.get<any>(
        `${this.basePath}/attendee/${attendeeId}`
      )) as any;
      if (response?.detail) {
        return null;
      }
      return response as Ticket;
    } catch {
      return null;
    }
  }
}

export const ticketService = new TicketService();
