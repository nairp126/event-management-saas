import {
  User,
  Organization,
  OrganizationUser,
  PaginatedResponse,
  SearchParams,
  Permission,
  UserActivity,
  OrganizationStats,
  BulkInviteResult,
} from "@/types";
import { apiClient } from "./api";

interface CurrentUserResponse {
  user: User;
  current_organization: Organization;
  permissions: Permission[];
}

interface InviteUserData {
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  permissions?: Permission[];
}

interface BulkInviteData {
  users: InviteUserData[];
  send_email: boolean;
}

interface UpdateUserRoleData {
  role: string;
  permissions: Permission[];
}

class UserService {
  private readonly basePath = "/users";

  async getCurrentUser(): Promise<CurrentUserResponse> {
    const response = await apiClient.get<CurrentUserResponse>(
      `${this.basePath}/me`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch current user");
    }
    return response.data;
  }

  async updateProfile(data: Partial<User>): Promise<User> {
    const response = await apiClient.patch<User>(`${this.basePath}/me`, data);
    if (!response.success || !response.data) {
      throw new Error("Failed to update profile");
    }
    return response.data;
  }

  async switchOrganization(
    organizationId: string
  ): Promise<CurrentUserResponse> {
    const response = await apiClient.post<CurrentUserResponse>(
      `${this.basePath}/switch-organization`,
      { organization_id: organizationId }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to switch organization");
    }
    return response.data;
  }

  async getOrganizationUsers(
    params?: SearchParams
  ): Promise<PaginatedResponse<OrganizationUser>> {
    const response = await apiClient.get<PaginatedResponse<OrganizationUser>>(
      `${this.basePath}/organization/users`,
      { params }
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch organization users");
    }
    return response.data;
  }

  async getOrganizationUser(userId: string): Promise<OrganizationUser> {
    const response = await apiClient.get<OrganizationUser>(
      `${this.basePath}/organization/users/${userId}`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch user");
    }
    return response.data;
  }

  async inviteUser(data: InviteUserData): Promise<OrganizationUser> {
    const response = await apiClient.post<OrganizationUser>(
      `${this.basePath}/organization/users`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to invite user");
    }
    return response.data;
  }

  async bulkInviteUsers(
    data: BulkInviteData
  ): Promise<BulkInviteResult> {
    const response = await apiClient.post<BulkInviteResult>(
      `${this.basePath}/organization/users/bulk-invite`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to send bulk invitations");
    }
    return response.data;
  }

  async updateUserRole(
    userId: string,
    data: UpdateUserRoleData
  ): Promise<OrganizationUser> {
    const response = await apiClient.patch<OrganizationUser>(
      `${this.basePath}/organization/users/${userId}/role`,
      data
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to update user role");
    }
    return response.data;
  }

  async removeUser(userId: string): Promise<void> {
    const response = await apiClient.delete(
      `${this.basePath}/organization/users/${userId}`
    );
    if (!response.success) {
      throw new Error("Failed to remove user");
    }
  }

  async resendInvitation(userId: string): Promise<void> {
    const response = await apiClient.post(
      `${this.basePath}/organization/users/${userId}/resend-invitation`
    );
    if (!response.success) {
      throw new Error("Failed to resend invitation");
    }
  }

  async getUserActivity(userId?: string, days: number = 30): Promise<UserActivity[]> {
    const params = { days, user_id: userId };
    const response = await apiClient.get<UserActivity[]>(`${this.basePath}/activity`, {
      params,
    });
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch user activity");
    }
    return response.data;
  }

  async getOrganizationStats(): Promise<OrganizationStats> {
    const response = await apiClient.get<OrganizationStats>(
      `${this.basePath}/organization/stats`
    );
    if (!response.success || !response.data) {
      throw new Error("Failed to fetch organization stats");
    }
    return response.data;
  }

  async exportUsers(format: "csv" | "xlsx" = "csv"): Promise<void> {
    await apiClient.downloadFile(
      `${this.basePath}/organization/users/export?format=${format}`,
      `users.${format}`
    );
  }
}

export const userService = new UserService();
