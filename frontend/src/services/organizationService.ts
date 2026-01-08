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
    const response = await apiClient.get<Organization>(
      `${this.basePath}/${organizationId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch organization");
    }
    return response.data;
  }

  async updateOrganization(
    organizationId: string,
    data: Partial<Organization>
  ): Promise<Organization> {
    const response = await apiClient.patch<Organization>(
      `${this.basePath}/${organizationId}`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to update organization");
    }
    return response.data;
  }

  async getOrganizationUsers(
    organizationId: string,
    params?: SearchParams & { role?: string; status?: string }
  ): Promise<PaginatedResponse<OrganizationUser>> {
    const response = await apiClient.get<PaginatedResponse<OrganizationUser>>(
      `${this.basePath}/${organizationId}/users`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch organization users");
    }
    return response.data;
  }

  async addUserToOrganization(
    organizationId: string,
    data: UserInvitation
  ): Promise<OrganizationUser> {
    const response = await apiClient.post<OrganizationUser>(
      `${this.basePath}/${organizationId}/users`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to add user to organization");
    }
    return response.data;
  }

  async inviteUser(
    organizationId: string,
    data: UserInvitation
  ): Promise<{ success: boolean; message: string }> {
    const response = await apiClient.post<any>(
      `${this.basePath}/${organizationId}/invite`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to invite user");
    }
    return response.data;
  }

  async bulkInviteUsers(
    organizationId: string,
    users: UserInvitation[],
    sendEmail: boolean = true
  ): Promise<BulkInviteResult> {
    const response = await apiClient.post<BulkInviteResult>(
      `${this.basePath}/${organizationId}/bulk-invite`,
      { users, send_email: sendEmail }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to send bulk invitations");
    }
    return response.data;
  }

  async updateUserRole(
    organizationId: string,
    userId: string,
    data: { role: string; permissions?: string[] }
  ): Promise<OrganizationUser> {
    const response = await apiClient.patch<OrganizationUser>(
      `${this.basePath}/${organizationId}/users/${userId}`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to update user role");
    }
    return response.data;
  }

  async removeUserFromOrganization(
    organizationId: string,
    userId: string
  ): Promise<void> {
    const response = await apiClient.delete(
      `${this.basePath}/${organizationId}/users/${userId}`
    );
    if (!response.success) {
      throw new Error("Failed to remove user from organization");
    }
  }

  async getOrganizationStats(organizationId: string): Promise<OrganizationStats> {
    const response = await apiClient.get<OrganizationStats>(
      `${this.basePath}/${organizationId}/stats`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch organization stats");
    }
    return response.data;
  }

  async getOrganizationSettings(
    organizationId: string
  ): Promise<OrganizationSettings> {
    const response = await apiClient.get<OrganizationSettings>(
      `${this.basePath}/${organizationId}/settings`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch organization settings");
    }
    return response.data;
  }

  async updateOrganizationSettings(
    organizationId: string,
    settings: Partial<OrganizationSettings>
  ): Promise<OrganizationSettings> {
    const response = await apiClient.patch<OrganizationSettings>(
      `${this.basePath}/${organizationId}/settings`,
      settings
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to update organization settings");
    }
    return response.data;
  }

  async getInvitations(
    organizationId: string,
    params?: { status?: string }
  ): Promise<PaginatedResponse<any>> {
    const response = await apiClient.get<PaginatedResponse<any>>(
      `${this.basePath}/${organizationId}/invitations`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch invitations");
    }
    return response.data;
  }

  async cancelInvitation(
    organizationId: string,
    invitationId: string
  ): Promise<void> {
    const response = await apiClient.delete(
      `${this.basePath}/${organizationId}/invitations/${invitationId}`
    );
    if (!response.success) {
      throw new Error("Failed to cancel invitation");
    }
  }

  async resendInvitation(
    organizationId: string,
    invitationId: string
  ): Promise<void> {
    const response = await apiClient.post(
      `${this.basePath}/${organizationId}/invitations/${invitationId}/resend`
    );
    if (!response.success) {
      throw new Error("Failed to resend invitation");
    }
  }
}

export const organizationService = new OrganizationService();
