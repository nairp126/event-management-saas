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
    // The backend returns the UserProfile directly, not wrapped in { success: true, data: ... }
    // We cast to unknown first because apiClient types are misleading here
    const response = (await apiClient.get<any>(`${this.basePath}/me`)) as any;
    
    // Check for error response (FastAPI conventions)
    if (response?.detail || response?.error) {
      throw new Error(response.detail || response.error || "Failed to fetch current user");
    }

    // Backend returns a flat UserProfile object with keys like id, email, organizations, etc.
    const userProfile = response;

    // Map backend UserProfile to frontend CurrentUserResponse
    // We default to the first organization if available
    const currentOrg = userProfile.organizations?.[0]?.organization || null;
    const permissions = userProfile.organizations?.[0]?.permissions || [];

    // Construct the user object from the profile (excluding organizations to keep it clean)
    const { organizations, ...userData } = userProfile;

    return {
      user: { ...userData, organizations: userProfile.organizations || [] },
      current_organization: currentOrg,
      permissions: permissions
    };
  }

  async updateProfile(data: Partial<User>): Promise<User> {
    const response = (await apiClient.patch<any>(`${this.basePath}/me`, data)) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to update profile");
    }
    return response as User;
  }

  async switchOrganization(
    organizationId: string
  ): Promise<CurrentUserResponse> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/switch-organization`,
      { organization_id: organizationId }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to switch organization");
    }

    // Map backend UserProfile to frontend CurrentUserResponse
    const userProfile = response;
    const currentOrg = userProfile.organizations?.[0]?.organization || null;
    const permissions = userProfile.organizations?.[0]?.permissions || [];
    const { organizations, ...userData } = userProfile;

    return {
      user: { ...userData, organizations: userProfile.organizations || [] },
      current_organization: currentOrg,
      permissions: permissions
    };
  }

  async getOrganizationUsers(
    params?: SearchParams
  ): Promise<PaginatedResponse<OrganizationUser>> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/organization/users`,
      { params }
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch organization users");
    }
    return response as PaginatedResponse<OrganizationUser>;
  }

  async getOrganizationUser(userId: string): Promise<OrganizationUser> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/organization/users/${userId}`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch user");
    }
    return response as OrganizationUser;
  }

  async inviteUser(data: InviteUserData): Promise<OrganizationUser> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/organization/users`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to invite user");
    }
    return response as OrganizationUser;
  }

  async bulkInviteUsers(
    data: BulkInviteData
  ): Promise<BulkInviteResult> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/organization/users/bulk-invite`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to send bulk invitations");
    }
    return response as BulkInviteResult;
  }

  async updateUserRole(
    userId: string,
    data: UpdateUserRoleData
  ): Promise<OrganizationUser> {
    const response = (await apiClient.patch<any>(
      `${this.basePath}/organization/users/${userId}/role`,
      data
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to update user role");
    }
    return response as OrganizationUser;
  }

  async removeUser(userId: string): Promise<void> {
    const response = (await apiClient.delete(`${this.basePath}/organization/users/${userId}`)) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to remove user");
    }
  }

  async resendInvitation(userId: string): Promise<void> {
    const response = (await apiClient.post<any>(
      `${this.basePath}/organization/users/${userId}/resend-invitation`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to resend invitation");
    }
  }

  async getUserActivity(userId?: string, days: number = 30): Promise<UserActivity[]> {
    const params = { days, user_id: userId };
    const response = (await apiClient.get<any>(`${this.basePath}/activity`, {
      params,
    })) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch user activity");
    }
    return response as UserActivity[];
  }

  async getOrganizationStats(): Promise<OrganizationStats> {
    const response = (await apiClient.get<any>(
      `${this.basePath}/organization/stats`
    )) as any;
    if (response?.detail) {
      throw new Error(response.detail || "Failed to fetch organization stats");
    }
    return response as OrganizationStats;
  }

  async exportUsers(format: "csv" | "xlsx" = "csv"): Promise<void> {
    await apiClient.downloadFile(
      `${this.basePath}/organization/users/export?format=${format}`,
      `users.${format}`
    );
  }
}

export const userService = new UserService();
