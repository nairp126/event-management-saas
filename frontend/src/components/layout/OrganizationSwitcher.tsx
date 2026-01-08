// src/components/layout/OrganizationSwitcher.tsx
import React, { Fragment } from "react";
import { Menu, Transition } from "@headlessui/react";
import { useAuth } from "@/contexts/AuthContext";
import {
  CheckIcon,
  ChevronUpDownIcon,
  BuildingOfficeIcon,
} from "@heroicons/react/20/solid";
import { showToast } from "@/components/ui/Toast";

export const OrganizationSwitcher: React.FC = () => {
  const { user, currentOrganization, switchOrganization } = useAuth();

  const userOrganizations = user?.organizations || [];

  const handleSwitchOrganization = async (organizationId: string) => {
    if (organizationId === currentOrganization?.id) return;

    try {
      await switchOrganization(organizationId);
    } catch (error) {
      showToast.error("Failed to switch organization");
    }
  };

  if (userOrganizations.length <= 1) {
    return (
      <div className="flex items-center gap-x-3 rounded-lg bg-gray-50 p-3">
        <div className="flex h-10 w-10 flex-none items-center justify-center rounded-lg bg-blue-600">
          <BuildingOfficeIcon className="h-6 w-6 text-white" />
        </div>
        <div className="flex-auto">
          <p className="text-sm font-semibold leading-6 text-gray-900">
            {currentOrganization?.name || "No Organization"}
          </p>
          <p className="text-xs leading-5 text-gray-500">
            {userOrganizations[0]?.role || "Member"}
          </p>
        </div>
      </div>
    );
  }

  return (
    <Menu as="div" className="relative">
      <Menu.Button className="flex w-full items-center gap-x-3 rounded-lg bg-gray-50 p-3 text-left text-sm font-semibold leading-6 text-gray-900 hover:bg-gray-100">
        <div className="flex h-10 w-10 flex-none items-center justify-center rounded-lg bg-blue-600">
          <BuildingOfficeIcon className="h-6 w-6 text-white" />
        </div>
        <div className="flex-auto">
          <p className="text-sm font-semibold leading-6 text-gray-900">
            {currentOrganization?.name || "Select Organization"}
          </p>
          <p className="text-xs leading-5 text-gray-500">
            {userOrganizations.find(
              (org) => org.organization_id === currentOrganization?.id
            )?.role || "Member"}
          </p>
        </div>
        <ChevronUpDownIcon className="h-5 w-5 flex-none text-gray-400" />
      </Menu.Button>

      <Transition
        as={Fragment}
        enter="transition ease-out duration-100"
        enterFrom="transform opacity-0 scale-95"
        enterTo="transform opacity-100 scale-100"
        leave="transition ease-in duration-75"
        leaveFrom="transform opacity-100 scale-100"
        leaveTo="transform opacity-0 scale-95"
      >
        <Menu.Items className="absolute left-0 right-0 z-10 mt-2 origin-top-right rounded-md bg-white py-2 shadow-lg ring-1 ring-gray-900/5 focus:outline-none">
          {userOrganizations.map((orgUser) => (
            <Menu.Item key={orgUser.organization_id}>
              {({ active }) => (
                <button
                  onClick={() =>
                    handleSwitchOrganization(orgUser.organization_id)
                  }
                  className={`${
                    active ? "bg-gray-50" : ""
                  } group flex w-full items-center justify-between px-3 py-2 text-sm`}
                >
                  <div className="flex items-center">
                    <div className="flex h-8 w-8 flex-none items-center justify-center rounded-lg bg-blue-600 mr-3">
                      <BuildingOfficeIcon className="h-4 w-4 text-white" />
                    </div>
                    <div className="text-left">
                      <p className="font-semibold text-gray-900">
                        {/* Organization name would come from a separate call or be included in the user data */}
                        Organization {orgUser.organization_id.slice(0, 8)}
                      </p>
                      <p className="text-xs text-gray-500 capitalize">
                        {orgUser.role}
                      </p>
                    </div>
                  </div>
                  {orgUser.organization_id === currentOrganization?.id && (
                    <CheckIcon className="h-5 w-5 text-blue-600" />
                  )}
                </button>
              )}
            </Menu.Item>
          ))}
        </Menu.Items>
      </Transition>
    </Menu>
  );
};
