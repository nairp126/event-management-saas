// src/components/layout/Sidebar.tsx
import React from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useAuth, usePermissions } from "@/contexts/AuthContext";
import {
  HomeIcon,
  CalendarDaysIcon,
  QrCodeIcon,
  ChartBarIcon,
  CogIcon,
  XMarkIcon,
  UserIcon,
} from "@heroicons/react/24/outline";
import { OrganizationSwitcher } from "./OrganizationSwitcher";

interface SidebarProps {
  onClose?: () => void;
}

interface NavigationItem {
  name: string;
  href: string;
  icon: React.ComponentType<any>;
  permissions?: string[];
  roles?: string[];
}

export const Sidebar: React.FC<SidebarProps> = ({ onClose }) => {
  const { user } = useAuth();
  const { hasPermission, hasRole } = usePermissions();
  const location = useLocation();

  const navigation: NavigationItem[] = [
    { name: "Dashboard", href: "/dashboard", icon: HomeIcon },
    { name: "Events", href: "/events", icon: CalendarDaysIcon },
    {
      name: "QR Scanner",
      href: "/scanner",
      icon: QrCodeIcon,
      permissions: ["tickets:scan"],
    },
    {
      name: "Reports",
      href: "/reports",
      icon: ChartBarIcon,
      permissions: ["reports:view"],
    },
    {
      name: "Settings",
      href: "/settings",
      icon: CogIcon,
      roles: ["owner", "admin"],
    },
    { name: "Profile", href: "/profile", icon: UserIcon },
  ];

  const filteredNavigation = navigation.filter((item) => {
    if (item.permissions) {
      return item.permissions.every((permission) => {
        const [resource, action] = permission.split(":");
        return hasPermission(resource, action);
      });
    }
    if (item.roles) {
      return item.roles.some((role) => hasRole(role));
    }
    return true;
  });

  return (
    <div className="flex grow flex-col gap-y-5 overflow-y-auto bg-white px-6 pb-2 shadow-lg">
      {/* Close button for mobile */}
      {onClose && (
        <div className="flex h-16 shrink-0 items-center justify-between">
          <div className="flex items-center">
            <img className="h-8 w-auto" src="/logo.png" alt="EventMaster" />
            <span className="ml-3 text-xl font-bold text-blue-600">
              EventMaster
            </span>
          </div>
          <button
            type="button"
            className="-m-2.5 p-2.5 text-gray-700 lg:hidden"
            onClick={onClose}
          >
            <XMarkIcon className="h-6 w-6" />
          </button>
        </div>
      )}

      {/* Logo for desktop */}
      {!onClose && (
        <div className="flex h-16 shrink-0 items-center">
          <img className="h-8 w-auto" src="/logo.png" alt="EventMaster" />
          <span className="ml-3 text-xl font-bold text-blue-600">
            EventMaster
          </span>
        </div>
      )}

      {/* Organization Switcher */}
      <OrganizationSwitcher />

      {/* Navigation */}
      <nav className="flex flex-1 flex-col">
        <ul className="flex flex-1 flex-col gap-y-7">
          <li>
            <ul className="-mx-2 space-y-1">
              {filteredNavigation.map((item) => {
                const isActive = location.pathname.startsWith(item.href);
                return (
                  <li key={item.name}>
                    <NavLink
                      to={item.href}
                      className={`group flex gap-x-3 rounded-md p-2 text-sm leading-6 font-semibold ${
                        isActive
                          ? "bg-blue-50 text-blue-600"
                          : "text-gray-700 hover:text-blue-600 hover:bg-gray-50"
                      }`}
                      onClick={onClose}
                    >
                      <item.icon
                        className={`h-6 w-6 shrink-0 ${
                          isActive
                            ? "text-blue-600"
                            : "text-gray-400 group-hover:text-blue-600"
                        }`}
                      />
                      {item.name}
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </li>

          {/* User info */}
          <li className="-mx-6 mt-auto">
            <div className="flex items-center gap-x-4 px-6 py-3 text-sm font-semibold leading-6 text-gray-900">
              <img
                className="h-8 w-8 rounded-full bg-gray-50"
                src={
                  user?.avatar_url ||
                  `https://ui-avatars.com/api/?name=${user?.full_name}&background=3b82f6&color=ffffff`
                }
                alt={user?.full_name}
              />
              <span className="sr-only">Your profile</span>
              <span>{user?.full_name}</span>
            </div>
          </li>
        </ul>
      </nav>
    </div>
  );
};
