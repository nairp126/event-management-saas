// src/hooks/useOrganization.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { organizationService } from "@/services/organizationService";
import { showToast } from "@/components/ui/Toast";
import { useAuth } from "@/contexts/AuthContext";
import type { Organization, OrganizationSettings } from "@/types";

export const useOrganization = (organizationId?: string) => {
  const { currentOrganization } = useAuth();
  const orgId = organizationId || currentOrganization?.id;

  return useQuery({
    queryKey: ["organization", orgId],
    queryFn: () => organizationService.getOrganization(orgId!),
    enabled: !!orgId,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useUpdateOrganization = () => {
  const queryClient = useQueryClient();
  const { currentOrganization } = useAuth();

  return useMutation({
    mutationFn: ({ organizationId, data }: { organizationId?: string; data: Partial<Organization> }) => {
      const orgId = organizationId || currentOrganization?.id;
      if (!orgId) throw new Error("No organization ID");
      return organizationService.updateOrganization(orgId, data);
    },
    onSuccess: (updatedOrg) => {
      queryClient.invalidateQueries({ queryKey: ["organization", updatedOrg.id] });
      showToast.success("Organization updated successfully!");
    },
    onError: () => {
      showToast.error("Failed to update organization");
    },
  });
};

export const useOrganizationUsers = (
  organizationId?: string,
  params?: { search?: string; role?: string; page?: number; per_page?: number }
) => {
  const { currentOrganization } = useAuth();
  const orgId = organizationId || currentOrganization?.id;

  return useQuery({
    queryKey: ["organization", orgId, "users", params],
    queryFn: () => organizationService.getOrganizationUsers(orgId!, params),
    enabled: !!orgId,
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useInviteUser = () => {
  const queryClient = useQueryClient();
  const { currentOrganization } = useAuth();

  return useMutation({
    mutationFn: ({
      organizationId,
      data,
    }: {
      organizationId?: string;
      data: { email: string; first_name: string; last_name: string; role: string };
    }) => {
      const orgId = organizationId || currentOrganization?.id;
      if (!orgId) throw new Error("No organization ID");
      return organizationService.inviteUser(orgId, data);
    },
    onSuccess: (_, variables) => {
      const orgId = variables.organizationId || currentOrganization?.id;
      queryClient.invalidateQueries({ queryKey: ["organization", orgId, "users"] });
      queryClient.invalidateQueries({ queryKey: ["organization", orgId, "invitations"] });
      showToast.success("Invitation sent successfully!");
    },
    onError: () => {
      showToast.error("Failed to send invitation");
    },
  });
};

export const useRemoveUser = () => {
  const queryClient = useQueryClient();
  const { currentOrganization } = useAuth();

  return useMutation({
    mutationFn: ({
      organizationId,
      userId,
    }: {
      organizationId?: string;
      userId: string;
    }) => {
      const orgId = organizationId || currentOrganization?.id;
      if (!orgId) throw new Error("No organization ID");
      return organizationService.removeUserFromOrganization(orgId, userId);
    },
    onSuccess: (_, variables) => {
      const orgId = variables.organizationId || currentOrganization?.id;
      queryClient.invalidateQueries({ queryKey: ["organization", orgId, "users"] });
      showToast.success("User removed from organization");
    },
    onError: () => {
      showToast.error("Failed to remove user");
    },
  });
};

export const useUpdateUserRole = () => {
  const queryClient = useQueryClient();
  const { currentOrganization } = useAuth();

  return useMutation({
    mutationFn: ({
      organizationId,
      userId,
      role,
      permissions,
    }: {
      organizationId?: string;
      userId: string;
      role: string;
      permissions?: string[];
    }) => {
      const orgId = organizationId || currentOrganization?.id;
      if (!orgId) throw new Error("No organization ID");
      return organizationService.updateUserRole(orgId, userId, { role, permissions });
    },
    onSuccess: (_, variables) => {
      const orgId = variables.organizationId || currentOrganization?.id;
      queryClient.invalidateQueries({ queryKey: ["organization", orgId, "users"] });
      showToast.success("User role updated successfully!");
    },
    onError: () => {
      showToast.error("Failed to update user role");
    },
  });
};

export const useOrganizationStats = (organizationId?: string) => {
  const { currentOrganization } = useAuth();
  const orgId = organizationId || currentOrganization?.id;

  return useQuery({
    queryKey: ["organization", orgId, "stats"],
    queryFn: () => organizationService.getOrganizationStats(orgId!),
    enabled: !!orgId,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useOrganizationSettings = (organizationId?: string) => {
  const { currentOrganization } = useAuth();
  const orgId = organizationId || currentOrganization?.id;

  return useQuery({
    queryKey: ["organization", orgId, "settings"],
    queryFn: () => organizationService.getOrganizationSettings(orgId!),
    enabled: !!orgId,
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useUpdateOrganizationSettings = () => {
  const queryClient = useQueryClient();
  const { currentOrganization } = useAuth();

  return useMutation({
    mutationFn: ({
      organizationId,
      settings,
    }: {
      organizationId?: string;
      settings: Partial<OrganizationSettings>;
    }) => {
      const orgId = organizationId || currentOrganization?.id;
      if (!orgId) throw new Error("No organization ID");
      return organizationService.updateOrganizationSettings(orgId, settings);
    },
    onSuccess: (_, variables) => {
      const orgId = variables.organizationId || currentOrganization?.id;
      queryClient.invalidateQueries({ queryKey: ["organization", orgId, "settings"] });
      showToast.success("Settings updated successfully!");
    },
    onError: () => {
      showToast.error("Failed to update settings");
    },
  });
};
