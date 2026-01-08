// src/hooks/useUsers.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { userService } from "@/services/userService";
import { showToast } from "@/components/ui/Toast";
import { User, Permission } from "@/types";

export const useCurrentUser = () => {
  return useQuery({
    queryKey: ["user", "me"],
    queryFn: () => userService.getCurrentUser(),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useUpdateProfile = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: Partial<User>) => userService.updateProfile(data),
    onSuccess: (updatedUser) => {
      queryClient.setQueryData(["user", "me"], (oldData: any) => ({
        ...oldData,
        user: updatedUser,
      }));
      queryClient.invalidateQueries({ queryKey: ["user", "me"] });
      showToast.success("Profile updated successfully!");
    },
    onError: () => {
      showToast.error("Failed to update profile");
    },
  });
};

export const useUserActivity = (userId?: string, days: number = 30) => {
  return useQuery({
    queryKey: ["user", "activity", userId, days],
    queryFn: () => userService.getUserActivity(userId, days),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};

export const useOrganizationUsersManagement = (
  params?: { search?: string; role?: string; status?: string; page?: number; per_page?: number }
) => {
  return useQuery({
    queryKey: ["organization", "users", params],
    queryFn: () => userService.getOrganizationUsers(params),
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useOrganizationUser = (userId: string) => {
  return useQuery({
    queryKey: ["organization", "users", userId],
    queryFn: () => userService.getOrganizationUser(userId),
    enabled: !!userId,
    staleTime: 2 * 60 * 1000, // 2 minutes
  });
};

export const useInviteOrganizationUser = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      email: string;
      first_name: string;
      last_name: string;
      role: string;
      permissions?: Permission[];
    }) => userService.inviteUser(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organization", "users"] });
      showToast.success("User invited successfully!");
    },
    onError: () => {
      showToast.error("Failed to invite user");
    },
  });
};

export const useBulkInviteUsers = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: {
      users: Array<{
        email: string;
        first_name: string;
        last_name: string;
        role: string;
      }>;
      send_email: boolean;
    }) => userService.bulkInviteUsers(data),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["organization", "users"] });
      showToast.success(
        `Invited ${result.successful} users (${result.failed} failed)`
      );
    },
    onError: () => {
      showToast.error("Failed to send bulk invitations");
    },
  });
};

export const useUpdateUserRole = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      userId,
      role,
      permissions,
    }: {
      userId: string;
      role: string;
      permissions: Permission[];
    }) => userService.updateUserRole(userId, { role, permissions }),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ["organization", "users"] });
      queryClient.invalidateQueries({
        queryKey: ["organization", "users", variables.userId],
      });
      showToast.success("User role updated successfully!");
    },
    onError: () => {
      showToast.error("Failed to update user role");
    },
  });
};

export const useRemoveOrganizationUser = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (userId: string) => userService.removeUser(userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organization", "users"] });
      showToast.success("User removed from organization");
    },
    onError: () => {
      showToast.error("Failed to remove user");
    },
  });
};

export const useResendInvitation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (userId: string) => userService.resendInvitation(userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["organization", "users"] });
      showToast.success("Invitation resent successfully!");
    },
    onError: () => {
      showToast.error("Failed to resend invitation");
    },
  });
};

export const useExportUsers = () => {
  return useMutation({
    mutationFn: (format: "csv" | "xlsx" = "csv") => userService.exportUsers(format),
    onSuccess: () => {
      showToast.success("Users exported successfully!");
    },
    onError: () => {
      showToast.error("Failed to export users");
    },
  });
};

export const useOrganizationStatsFromUsers = () => {
  return useQuery({
    queryKey: ["organization", "stats"],
    queryFn: () => userService.getOrganizationStats(),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
};
