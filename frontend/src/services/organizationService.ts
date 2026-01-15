// src/services/organizationService.ts
import { Organization, OrganizationUser, PaginatedResponse, SearchParams } from "@/types";
import { apiClient } from "./api";

interface OrganizationStats {
  total_events: number;
  total_attendees: number;
  total_users: number;
  active_events: number;
  monthly_registrations: number;
}

interface OrganizationSettings {
  branding: {
    primary_color?: string;
    secondary_color?: string;
    logo_url?: string;
    custom_domain?: string;
  };
  notifications: {
    email_notifications: boolean;
    sms_notifications: boolean;
    reminder_hours: number[];
  };
  security: {
    two_factor_required: boolean;
    session_timeout: number;
  };
}

interface UserInvitation {
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  permissions?: string[];
}

interface BulkInviteResult {
  successful: number;
  failed: number;
  errors: Array<{ email: string; error: string }>;
}

class OrganizationService {
  private readonly basePath = "/organizations";

  async getOrganization(organizationId: string): Promise<Organization> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/${organizationId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch organization");
    }
    return response as Organization;
  }

  async updateOrganization(
    organizationId: string,
    data: Partial<Organization>
  ): Promise<Organization> {
    const response = (await apiClient.patch<any>(
      `${this.basePath}/${organizationId}`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to update organization");
    }
    return response as Organization;
  }

  async getOrganizationUsers(
    organizationId: string,
    params?: SearchParams & { role?: string; status?: string }
  ): Promise<PaginatedResponse<OrganizationUser>> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/${organizationId}/users`,
      { params }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch organization users");
    }
    return response as PaginatedResponse<OrganizationUser>;
  }

  async addUserToOrganization(
    organizationId: string,
    data: UserInvitation
  ): Promise<OrganizationUser> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/${organizationId}/users`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to add user to organization");
    }
    return response as OrganizationUser;
  }

  async inviteUser(
    organizationId: string,
    data: UserInvitation
  ): Promise<{ success: boolean; message: string }> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/${organizationId}/invite`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to invite user");
    }
    return response as any;
  }

  async bulkInviteUsers(
    organizationId: string,
    users: UserInvitation[],
    sendEmail: boolean = true
  ): Promise<BulkInviteResult> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/${organizationId}/bulk-invite`,
      { users, send_email: sendEmail }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to send bulk invitations");
    }
    return response as BulkInviteResult;
  }

  async updateUserRole(
    organizationId: string,
    userId: string,
    data: { role: string; permissions?: string[] }
  ): Promise<OrganizationUser> {
    const response = (await apiClient.patch<any>(
      `${this.basePath}/${organizationId}/users/${userId}`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to update user role");
    }
    return response as OrganizationUser;
  }

  async removeUserFromOrganization(
    organizationId: string,
    userId: string
  ): Promise<void> {
    const response = (await apiClient.delete(
      `${this.basePath}/${organizationId}/users/${userId}`
    )) as any;
    if (response?.detail) {
       throw new Error(response.detail || "Failed to remove user from organization");
    }
  }

  async getOrganizationStats(organizationId: string): Promise<OrganizationStats> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/${organizationId}/stats`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch organization stats");
    }
    return response as OrganizationStats;
  }

  async getOrganizationSettings(
    organizationId: string
  ): Promise<OrganizationSettings> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/${organizationId}/settings`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch organization settings");
    }
    return response as OrganizationSettings;
  }

  async updateOrganizationSettings(
    organizationId: string,
    settings: Partial<OrganizationSettings>
  ): Promise<OrganizationSettings> {
    const response = (await apiClient.patch<any>(
      `${this.basePath}/${organizationId}/settings`,
      settings
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to update organization settings");
    }
    return response as OrganizationSettings;
  }

  async getInvitations(
    organizationId: string,
    params?: { status?: string }
  ): Promise<PaginatedResponse<any>> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/${organizationId}/invitations`,
      { params }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch invitations");
    }
    return response as PaginatedResponse<any>;
  }

  async cancelInvitation(
    organizationId: string,
    invitationId: string
  ): Promise<void> {
    const response = (await apiClient.delete(
      `${this.basePath}/${organizationId}/invitations/${invitationId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to cancel invitation");
    }
  }

  async resendInvitation(
    organizationId: string,
    invitationId: string
  ): Promise<void> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/${organizationId}/invitations/${invitationId}/resend`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to resend invitation");
    }
  }
}

export const organizationService = new OrganizationService();
