// src/pages/settings/Settings.tsx
import React, { useState } from "react";
import {
  BuildingOfficeIcon,
  UserGroupIcon,
  ShieldCheckIcon,
  BellIcon,
  PaintBrushIcon,
  PlusIcon,
  TrashIcon,
  EnvelopeIcon,
  CheckCircleIcon,
} from "@heroicons/react/24/outline";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { LoadingSpinner } from "@/components/ui/LoadingSpinner";
import { useAuth } from "@/contexts/AuthContext";
import {
  useOrganization,
  useUpdateOrganization,
  useOrganizationUsers,
  useInviteUser,
  useRemoveUser,
  useUpdateUserRole,
  useOrganizationSettings,
  useUpdateOrganizationSettings,
} from "@/hooks/useOrganization";
import { showToast } from "@/components/ui/Toast";
import type {
  Organization,
  OrganizationUser,
  OrganizationSettings,
  BrandingSettings as BrandingSettingsType,
  NotificationSettings as NotificationSettingsType,
  SecuritySettings as SecuritySettingsType,
  UserRole,
} from "@/types";

type SettingsTab = "general" | "users" | "branding" | "notifications" | "security";

const Settings: React.FC = () => {
  const { currentOrganization, user } = useAuth();
  const [activeTab, setActiveTab] = useState<SettingsTab>("general");
  const [showInviteModal, setShowInviteModal] = useState(false);

  const { data: organization, isLoading: orgLoading } = useOrganization();
  const { data: orgSettings } = useOrganizationSettings();
  const { data: usersData, isLoading: usersLoading, refetch: refetchUsers } = useOrganizationUsers();
  const updateOrg = useUpdateOrganization();
  const updateSettings = useUpdateOrganizationSettings();
  const inviteUser = useInviteUser();
  const removeUser = useRemoveUser();
  const updateUserRole = useUpdateUserRole();

  const tabs = [
    { key: "general", label: "General", icon: BuildingOfficeIcon },
    { key: "users", label: "Team", icon: UserGroupIcon },
    { key: "branding", label: "Branding", icon: PaintBrushIcon },
    { key: "notifications", label: "Notifications", icon: BellIcon },
    { key: "security", label: "Security", icon: ShieldCheckIcon },
  ];

  if (orgLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Settings</h1>
        <p className="text-gray-600 mt-1">
          Manage settings for {currentOrganization?.name}
        </p>
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="flex space-x-8">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key as SettingsTab)}
              className={`flex items-center py-4 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.key
                  ? "border-blue-500 text-blue-600"
                  : "border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300"
              }`}
            >
              <tab.icon className="h-5 w-5 mr-2" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* General Tab */}
      {activeTab === "general" && (
        <GeneralSettings
          organization={organization}
          onUpdate={(data) =>
            updateOrg.mutate({ data })
          }
          isUpdating={updateOrg.isPending}
        />
      )}

      {/* Users Tab */}
      {activeTab === "users" && (
        <TeamSettings
          users={usersData?.items || []}
          isLoading={usersLoading}
          onInvite={() => setShowInviteModal(true)}
          onRemove={(userId) => {
            if (window.confirm("Remove this user from the organization?")) {
              removeUser.mutate({ userId });
            }
          }}
          onUpdateRole={(userId, role) =>
            updateUserRole.mutate({ userId, role })
          }
          currentUserId={user?.id}
        />
      )}

      {/* Branding Tab */}
      {activeTab === "branding" && (
        <BrandingSettings
          settings={orgSettings?.branding}
          onUpdate={(branding) =>
            updateSettings.mutate({ settings: { branding } })
          }
          isUpdating={updateSettings.isPending}
        />
      )}

      {/* Notifications Tab */}
      {activeTab === "notifications" && (
        <NotificationSettings
          settings={orgSettings?.notifications}
          onUpdate={(notifications) =>
            updateSettings.mutate({ settings: { notifications } })
          }
          isUpdating={updateSettings.isPending}
        />
      )}

      {/* Security Tab */}
      {activeTab === "security" && (
        <SecuritySettings
          settings={orgSettings?.security}
          onUpdate={(security) =>
            updateSettings.mutate({ settings: { security } })
          }
          isUpdating={updateSettings.isPending}
        />
      )}

      {/* Invite Modal */}
      {showInviteModal && (
        <InviteUserModal
          onClose={() => setShowInviteModal(false)}
          onInvite={async (data) => {
            await inviteUser.mutateAsync({ data });
            setShowInviteModal(false);
            refetchUsers();
          }}
          isInviting={inviteUser.isPending}
        />
      )}
    </div>
  );
};

// General Settings Component
interface GeneralSettingsProps {
  organization: Organization | undefined;
  onUpdate: (data: Partial<Organization>) => void;
  isUpdating: boolean;
}

const GeneralSettings: React.FC<GeneralSettingsProps> = ({ organization, onUpdate, isUpdating }) => {
  const [formData, setFormData] = useState({
    name: organization?.name || "",
    description: organization?.description || "",
    website: organization?.website || "",
    // contact_email removed as it does not exist on Organization type
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onUpdate(formData);
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Organization Details</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Organization Name
            </label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) =>
                setFormData({ ...formData, name: e.target.value })
              }
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Description
            </label>
            <textarea
              value={formData.description}
              onChange={(e) =>
                setFormData({ ...formData, description: e.target.value })
              }
              rows={3}
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Website
            </label>
            <input
              type="url"
              value={formData.website}
              onChange={(e) =>
                setFormData({ ...formData, website: e.target.value })
              }
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>
          <div className="pt-4">
            <Button type="submit" disabled={isUpdating}>
              {isUpdating ? (
                <>
                  <LoadingSpinner size="sm" className="mr-2" />
                  Saving...
                </>
              ) : (
                "Save Changes"
              )}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
};

// Team Settings Component
interface TeamSettingsProps {
  users: OrganizationUser[];
  isLoading: boolean;
  onInvite: () => void;
  onRemove: (userId: string) => void;
  onUpdateRole: (userId: string, role: UserRole) => void;
  currentUserId?: string;
}

const TeamSettings: React.FC<TeamSettingsProps> = ({ users, isLoading, onInvite, onRemove, onUpdateRole, currentUserId }) => {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>Team Members</CardTitle>
          <Button onClick={onInvite}>
            <PlusIcon className="h-4 w-4 mr-2" />
            Invite User
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="flex justify-center py-8">
            <LoadingSpinner />
          </div>
        ) : users.length > 0 ? (
          <div className="divide-y divide-gray-200">
            {users.map((orgUser) => {
              const user = orgUser.user || { first_name: "", last_name: "", email: "" };
              return (
                <div
                  key={orgUser.id}
                  className="py-4 flex items-center justify-between"
                >
                  <div className="flex items-center">
                    <div className="h-10 w-10 bg-gray-200 rounded-full flex items-center justify-center mr-3">
                      <span className="text-sm font-medium text-gray-600">
                        {user.first_name?.[0]}
                        {user.last_name?.[0]}
                      </span>
                    </div>
                    <div>
                      <p className="font-medium text-gray-900">
                        {user.first_name} {user.last_name}
                        {orgUser.user_id === currentUserId && (
                          <span className="ml-2 text-xs text-gray-500">(You)</span>
                        )}
                      </p>
                      <p className="text-sm text-gray-500">{user.email}</p>
                    </div>
                  </div>
                  <div className="flex items-center space-x-3">
                    <select
                      value={orgUser.role}
                      onChange={(e) => onUpdateRole(orgUser.id, e.target.value as UserRole)}
                      disabled={orgUser.user_id === currentUserId}
                      className="px-3 py-1.5 text-sm border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    >
                      <option value="owner">Owner</option>
                      <option value="admin">Admin</option>
                      <option value="manager">Manager</option>
                      <option value="staff">Staff</option>
                    </select>
                    {orgUser.user_id !== currentUserId && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => onRemove(orgUser.id)}
                        className="text-red-600 hover:bg-red-50"
                      >
                        <TrashIcon className="h-4 w-4" />
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-center py-8 text-gray-500">No team members yet</p>
        )}
      </CardContent>
    </Card>
  );
};

// Branding Settings Component - Unchanged
interface BrandingSettingsPropsLocal {
  settings?: BrandingSettingsType;
  onUpdate: (data: BrandingSettingsType) => void;
  isUpdating: boolean;
}

const BrandingSettings: React.FC<BrandingSettingsPropsLocal> = ({ settings, onUpdate, isUpdating }) => {
  const [formData, setFormData] = useState({
    primary_color: settings?.primary_color || "#3B82F6",
    secondary_color: settings?.secondary_color || "#1E40AF",
    logo_url: settings?.logo_url || "",
    custom_domain: settings?.custom_domain || "",
    email_template: settings?.email_template || undefined,
    ticket_template: settings?.ticket_template || undefined,
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Branding</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Primary Color
            </label>
            <div className="flex items-center space-x-2">
              <input
                type="color"
                value={formData.primary_color}
                onChange={(e) =>
                  setFormData({ ...formData, primary_color: e.target.value })
                }
                className="h-10 w-10 rounded border border-gray-300"
              />
              <input
                type="text"
                value={formData.primary_color}
                onChange={(e) =>
                  setFormData({ ...formData, primary_color: e.target.value })
                }
                className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Secondary Color
            </label>
            <div className="flex items-center space-x-2">
              <input
                type="color"
                value={formData.secondary_color}
                onChange={(e) =>
                  setFormData({ ...formData, secondary_color: e.target.value })
                }
                className="h-10 w-10 rounded border border-gray-300"
              />
              <input
                type="text"
                value={formData.secondary_color}
                onChange={(e) =>
                  setFormData({ ...formData, secondary_color: e.target.value })
                }
                className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
          </div>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Logo URL
          </label>
          <input
            type="url"
            value={formData.logo_url}
            onChange={(e) =>
              setFormData({ ...formData, logo_url: e.target.value })
            }
            placeholder="https://example.com/logo.png"
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Custom Domain
          </label>
          <input
            type="text"
            value={formData.custom_domain}
            onChange={(e) =>
              setFormData({ ...formData, custom_domain: e.target.value })
            }
            placeholder="events.yourcompany.com"
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          />
        </div>
        <div className="pt-4">
          <Button onClick={() => onUpdate(formData)} disabled={isUpdating}>
            {isUpdating ? (
              <>
                <LoadingSpinner size="sm" className="mr-2" />
                Saving...
              </>
            ) : (
              "Save Branding"
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};

// Notification Settings Component
interface NotificationSettingsPropsLocal {
  settings?: Partial<NotificationSettingsType>;
  onUpdate: (data: NotificationSettingsType) => void;
  isUpdating: boolean;
}

const NotificationSettings: React.FC<NotificationSettingsPropsLocal> = ({ settings, onUpdate, isUpdating }) => {
  // Debug: Ensure explicit type
  const [formData, setFormData] = useState<NotificationSettingsType>({
    email_notifications: settings?.email_notifications ?? true,
    sms_notifications: settings?.sms_notifications ?? false,
    reminder_hours: settings?.reminder_hours || [24, 1],
    push_notifications: settings?.push_notifications ?? false,
    weekly_digest: settings?.weekly_digest ?? true,
    event_reminders: settings?.event_reminders ?? true,
    registration_notifications: settings?.registration_notifications ?? true,
  });

  const handleChange = (key: keyof NotificationSettingsType, value: any) => {
    setFormData(prev => ({ ...prev, [key]: value }));
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Notification Preferences</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Email */}
        <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
          <div>
            <span className="font-medium text-gray-900">Email Notifications</span>
            <p className="text-sm text-gray-500">
              Send email reminders and confirmations
            </p>
          </div>
          <input
            type="checkbox"
            checked={formData.email_notifications}
            onChange={(e) => handleChange('email_notifications', e.target.checked)}
            className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
          />
        </label>

        {/* SMS */}
        <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
          <div>
            <span className="font-medium text-gray-900">SMS Notifications</span>
            <p className="text-sm text-gray-500">Send SMS reminders (additional charges may apply)</p>
          </div>
          <input
            type="checkbox"
            checked={formData.sms_notifications}
            onChange={(e) => handleChange('sms_notifications', e.target.checked)}
            className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
          />
        </label>

        <div className="pt-4">
          <Button onClick={() => onUpdate(formData as NotificationSettingsType)} disabled={isUpdating}>
            {isUpdating ? (
              <>
                <LoadingSpinner size="sm" className="mr-2" />
                Saving...
              </>
            ) : (
              "Save Preferences"
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};

// Security Settings Component
interface SecuritySettingsPropsLocal {
  settings?: Partial<SecuritySettingsType>;
  onUpdate: (data: SecuritySettingsType) => void;
  isUpdating: boolean;
}

const SecuritySettings: React.FC<SecuritySettingsPropsLocal> = ({ settings, onUpdate, isUpdating }) => {
  const [formData, setFormData] = useState<SecuritySettingsType>({
    two_factor_required: settings?.two_factor_required ?? false,
    session_timeout: settings?.session_timeout || 60,
    password_policy: settings?.password_policy || {
      min_length: 8,
      require_uppercase: true,
      require_lowercase: true,
      require_numbers: true,
      require_symbols: true,
    },
    ip_whitelist: settings?.ip_whitelist,
    allowed_domains: settings?.allowed_domains,
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>Security Settings</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <label className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
          <div>
            <span className="font-medium text-gray-900">
              Require Two-Factor Authentication
            </span>
            <p className="text-sm text-gray-500">
              All team members must use 2FA
            </p>
          </div>
          <input
            type="checkbox"
            checked={formData.two_factor_required}
            onChange={(e) =>
              setFormData({ ...formData, two_factor_required: e.target.checked })
            }
            className="h-5 w-5 text-blue-600 focus:ring-blue-500 rounded"
          />
        </label>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Session Timeout (minutes)
          </label>
          <select
            value={formData.session_timeout}
            onChange={(e) =>
              setFormData({ ...formData, session_timeout: Number(e.target.value) })
            }
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          >
            <option value={30}>30 minutes</option>
            <option value={60}>1 hour</option>
            <option value={120}>2 hours</option>
            <option value={480}>8 hours</option>
            <option value={1440}>24 hours</option>
          </select>
        </div>

        <div className="pt-4">
          <Button onClick={() => onUpdate(formData)} disabled={isUpdating}>
            {isUpdating ? (
              <>
                <LoadingSpinner size="sm" className="mr-2" />
                Saving...
              </>
            ) : (
              "Save Security Settings"
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
};

// Invite User Modal
interface InviteUserData {
  email: string;
  first_name: string;
  last_name: string;
  role: UserRole;
}

interface InviteUserModalProps {
  onClose: () => void;
  onInvite: (data: InviteUserData) => Promise<void>;
  isInviting: boolean;
}

const InviteUserModal: React.FC<InviteUserModalProps> = ({ onClose, onInvite, isInviting }) => {
  const [formData, setFormData] = useState<InviteUserData>({
    email: "",
    first_name: "",
    last_name: "",
    role: "staff",
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onInvite(formData);
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl max-w-md w-full mx-4">
        <div className="p-6">
          <h2 className="text-xl font-bold text-gray-900 mb-4">Invite Team Member</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  First Name
                </label>
                <input
                  type="text"
                  required
                  value={formData.first_name}
                  onChange={(e) =>
                    setFormData({ ...formData, first_name: e.target.value })
                  }
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Last Name
                </label>
                <input
                  type="text"
                  required
                  value={formData.last_name}
                  onChange={(e) =>
                    setFormData({ ...formData, last_name: e.target.value })
                  }
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Email
              </label>
              <input
                type="email"
                required
                value={formData.email}
                onChange={(e) =>
                  setFormData({ ...formData, email: e.target.value })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Role
              </label>
              <select
                value={formData.role}
                onChange={(e) =>
                  setFormData({ ...formData, role: e.target.value as UserRole })
                }
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              >
                <option value="admin">Admin</option>
                <option value="manager">Manager</option>
                <option value="staff">Staff</option>
              </select>
            </div>
            <div className="flex justify-end space-x-3 pt-4">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" disabled={isInviting}>
                {isInviting ? (
                  <>
                    <LoadingSpinner size="sm" className="mr-2" />
                    Inviting...
                  </>
                ) : (
                  <>
                    <EnvelopeIcon className="h-4 w-4 mr-2" />
                    Send Invitation
                  </>
                )}
              </Button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};
export default Settings;
